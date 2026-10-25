"""Asia-Pacific local-market bond REFERENCE data from official registries and exchanges (lane B2, bond coverage).

What bonds exist for the Cockpit's Asia-Pacific companies and their terms (ISIN / local code, issuer, coupon, maturity,
currency, amount). Prices are never taken from these sources (TradingView / IBKR only); each source's meta records
whether the registry publishes prices at all, so the owner can decide later.

One fetcher per market, each writing data/bond_sources/<market>.json:
  {"meta": {source, urls, generated, as_of, n, n_companies, licence, prices_published, notes, ...},
   "rows": [{isin, local_code, issuer, issuer_key, ck, coupon, maturity, ccy, amount, amount_ccy, type, flags, desc,
             price: None}]}
Live bonds only (maturity after as_of, or perpetual; outstanding > 0 when the source states it).

Markets
  taiwan  TPEx OpenAPI bond_ISSBD{2..10}_data (issue registry of every TPEx-registered bond: financial, corporate,
          convertible, overseas CB, Formosa) + tpex_international_bond_issue_{org,investor} (Formosa bonds with ISIN).
          Join: IssuerCode = Taiwan stock code; bank / insurer / broker subsidiaries -> listed parent (TW_PARENT).
          ISIN: TW000 + local code (right-padded to 6 with 0) + check digit (verified on isin.twse.com.tw).
  india   Bond Central (SEBI-mandated central corporate-bond database, OBPP Association; api.bondcentral.in, public
          JSON, no key). Join: bond ISIN chars 1-7 (INE + 4-char issuer code) = the company's equity ISIN chars 1-7;
          equity ISINs from the TradingView scanner (column "isin").
  (china / hongkong / japan / korea / singapore / australia: see MARKETS and the lane state file.)

Politeness: <= 1 request/s per host, retries with backoff, raw responses cached per day under
state/bond_coverage/apac_cache/<market>/ so an interrupted crawl resumes where it stopped.

Run:   python3 pipeline/apac_bonds.py taiwan            (or: india, all; --offline = cache only, no network)
       --out-dir data/bond_sources_staged = the weekly job (pipeline/apac_weekly_job.sh, lane S1): refreshed files
       wait there until pipeline/bond_promote.py passes them through the no-loss QA gate into data/bond_sources/.
Tests: python3 -m pytest -q tests/test_apac_bonds.py     (offline, recorded fixtures in tests/fixtures/apac/)
"""
import argparse
import collections
import datetime as dt
import gzip
import html
import http.client
import json
import os
import re
import ssl
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COCKPIT = ROOT.parent / "sp500-dashboard"
OUT_DIR = ROOT / "data" / "bond_sources"
CACHE_DIR = ROOT / "state" / "bond_coverage" / "apac_cache"

try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:  # pragma: no cover - certifi is installed on the platform Python
    _CTX = ssl.create_default_context()

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/129.0 Safari/537.36")
ROW_KEYS = ("isin", "local_code", "issuer", "issuer_key", "ck", "coupon", "maturity", "ccy", "amount", "amount_ccy",
            "type", "flags", "desc", "price")


def log(msg):
    print(f"{dt.datetime.now():%H:%M:%S} {msg}", flush=True)


# ---------------------------------------------------------------- HTTP (polite) ----------------------------------

class Blocked(RuntimeError):
    """the host refused us (403 / bot wall / captcha): stop and record, never work around it"""


# hosts that slow down under load get a longer gap (SSE drips large answers after a few hundred pages)
HOST_GAP = {"query.sse.com.cn": 3.0}


class Http:
    """urllib with a per-host minimum gap, retries and gzip. One instance per run."""

    def __init__(self, gap=1.1, retries=4):
        self.gap, self.retries, self.last = gap, retries, {}
        self.calls = collections.Counter()
        self._mu = threading.Lock()

    def _wait(self, host):
        """reserve the host's next slot (thread-safe: two workers on one host still get >= gap between calls)"""
        with self._mu:
            now = time.time()
            slot = max(now, self.last.get(host, 0) + HOST_GAP.get(host, self.gap))
            self.last[host] = slot
            self.calls[host] += 1
        if slot > now:
            time.sleep(slot - now)

    def request(self, url, data=None, headers=None, timeout=120, method=None, retries=None):
        host = urllib.parse.urlsplit(url).hostname
        retries = retries or self.retries
        h = {"User-Agent": UA, "Accept": "application/json, text/plain, */*", "Accept-Encoding": "gzip"}
        h.update(headers or {})
        if isinstance(data, dict):
            data = urllib.parse.urlencode(data).encode()
        elif isinstance(data, str):
            data = data.encode()
        err = None
        for attempt in range(retries):
            self._wait(host)
            try:
                req = urllib.request.Request(url, data=data, headers=h, method=method)
                with urllib.request.urlopen(req, context=_CTX, timeout=timeout) as r:
                    b = r.read()
                    if r.headers.get("Content-Encoding") == "gzip":
                        b = gzip.decompress(b)
                    return b
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise Blocked(f"{host}: HTTP {e.code}") from e
                if e.code == 404:
                    raise
                err = e
                wait = 30 if e.code == 429 else 5 * (attempt + 1)
            except (urllib.error.URLError, http.client.IncompleteRead, ConnectionError, TimeoutError, OSError) as e:
                err = e
                wait = 5 * (attempt + 1)
            if attempt + 1 == retries:
                break
            log(f"  {host}: {type(err).__name__} {str(err)[:80]} - retry {attempt + 2}/{retries} in {wait}s")
            time.sleep(wait)
        raise err

    def json(self, url, **kw):
        return json.loads(self.request(url, **kw))


# ---------------------------------------------------------------- cache / output ---------------------------------

def cache_path(market, key):
    return CACHE_DIR / market / f"{key}.json"


def cached(market, key, fetch, offline=False, max_age_h=20):
    """raw source payload, from today's cache when present (resume), else fetch() and store it"""
    p = cache_path(market, key)
    if p.exists():
        try:
            d = json.loads(p.read_text())
            age_h = (time.time() - p.stat().st_mtime) / 3600
            if offline or age_h <= max_age_h:
                return d["data"]
        except (ValueError, KeyError):
            pass
    if offline:
        raise FileNotFoundError(f"offline and no cache for {market}/{key}")
    data = fetch()
    atomic_write(p, {"fetched": dt.datetime.now().isoformat(timespec="seconds"), "data": data})
    return data


def atomic_write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.chmod(tmp, 0o644)                   # mkstemp creates 0600; outputs are read by the build like other data
    os.replace(tmp, path)


def make_row(**kw):
    row = {k: None for k in ROW_KEYS}
    row["flags"] = []
    row.update({k: v for k, v in kw.items() if k in ROW_KEYS})
    return row


def write_market(market, meta, rows, out_dir=OUT_DIR):
    rows = sorted(rows, key=lambda r: (r["ck"] is None, r["ck"] or "", r["issuer"] or "", r["maturity"] or "9999",
                                       r["isin"] or r["local_code"] or ""))
    cks = {r["ck"] for r in rows if r["ck"]}
    meta = {**meta, "n": len(rows), "n_companies": len(cks), "n_matched_rows": sum(1 for r in rows if r["ck"])}
    atomic_write(Path(out_dir) / f"{market}.json", {"meta": meta, "rows": rows})
    log(f"{market}: {len(rows)} live bonds, {sum(1 for r in rows if r['ck'])} joined to {len(cks)} Cockpit companies"
        f" -> {Path(out_dir) / (market + '.json')}")
    return meta


# ---------------------------------------------------------------- helpers ----------------------------------------

def isin_check_digit(body):
    """ISIN check digit (ISO 6166, Luhn over the letters-as-numbers expansion) for an 11-char body"""
    digits = "".join(str(int(c, 36)) for c in body.upper())
    tot = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        tot += n
    return str((10 - tot % 10) % 10)


def valid_isin(s):
    return bool(s) and bool(re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", s)) and isin_check_digit(s[:11]) == s[11]


def ymd(s):
    """'20300323' / '2030-03-23 00:00:00' / '2030/03/23' -> '2030-03-23' (None when empty or not a date)"""
    if not s:
        return None
    m = re.match(r"^\s*(\d{4})[-/]?(\d{2})[-/]?(\d{2})", str(s))
    if not m or m.group(1) in ("0000", "1900"):
        return None
    try:
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    except ValueError:
        return None


def num(s):
    try:
        v = float(str(s).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return v


def is_live(maturity, as_of):
    """live = matures after as_of; a missing maturity counts as perpetual (live)"""
    return maturity is None or maturity > as_of


def load_universe(regions):
    """Cockpit rows of the given regions: [{sym, region, name, mcap, tv}] (rotation.json + tv_symbol_map.json)"""
    rot = json.load(open(COCKPIT / "web" / "data" / "rotation.json"))
    try:
        tvmap = json.load(open(COCKPIT / "data" / "tv_symbol_map.json"))["map"]
    except (OSError, KeyError, ValueError):
        tvmap = {}
    return [{"sym": r["symbol"], "region": r.get("region"), "name": r.get("name"), "mcap": r.get("mcap") or 0,
             "tv": tvmap.get(r["symbol"])} for r in rot["rows"] if r.get("region") in regions]


# ================================================================ TAIWAN ==========================================

TPEX_API = "https://www.tpex.org.tw/openapi/v1/"
# dataset -> bond type. ISSBD1 = central/local government (not companies), ISSBD11 = foreign issuers' Formosa bonds
# (different schema; covered with ISINs by the tpex_international_bond_issue_* lists).
TPEX_SETS = {2: "foreign_financial", 3: "financial", 4: "corporate", 5: "convertible", 6: "overseas_convertible",
             7: "warrant_bond", 8: "overseas_warrant_bond", 9: "overseas_corporate", 10: "formosa"}
TPEX_INTL = ("tpex_international_bond_issue_org", "tpex_international_bond_issue_investor")
TW_CCY = {"1": "TWD", "2": "USD"}          # ISSBD Currency codes (verified: TSMC P20TSMC1 USD 1bn = code 2)
# Unlisted bank / insurer / broker / finance subsidiaries that issue in their own name -> the listed parent
# (wholly or majority owned; financial-holding-company structure). Foreign banks' Taiwan arms -> the group listing.
TW_PARENT = {
    "5836": "2881", "5865": "2881", "000960": "2881",                      # Taipei Fubon Bank, Fubon Life, Fubon Sec.
    "5835": "2882", "5846": "2882",                                        # Cathay United Bank, Cathay Life
    "5847": "2884",                                                        # E.SUN Bank
    "5841": "2891", "2833": "2891",                                        # CTBC Bank, Taiwan Life
    "5843": "2886",                                                        # Mega International Commercial Bank
    "5844": "2892",                                                        # First Commercial Bank
    "5838": "2880", "000930": "2880",                                      # Hua Nan Bank, Hua Nan Securities
    "5852": "2885", "000980": "2885", "5833": "2885",                      # Yuanta Bank, Yuanta Sec., Yuanta Sec. Fin.
    "5854": "5880",                                                        # Taiwan Cooperative Bank
    "5849": "2890", "0009A0": "2890",                                      # Bank SinoPac, SinoPac Securities
    "5848": "2887", "0009B0": "2887", "2893": "2887", "6985": "2887",      # Taishin Bank/Sec., Shin Kong Bank/Life
    "2823": "2883", "2837": "2883", "6008": "2883",                        # KGI Life, KGI Bank, KGI Securities
    "2858": "5871",                                                        # Chailease Finance -> Chailease Holding
    "2048": "2002",                                                        # Dragon Steel -> China Steel
}
TW_PARENT_FOREIGN = {"5872": "HSBA.L", "2807": "STAN.L", "5875": "D05.SI", "000060": "BNP.PA", "000280": "GLE.PA",
                     "000024": "ACA.PA"}


def tw_isin(code):
    """TPEx local bond code -> Taiwan ISIN: TW000 + code right-padded with 0 to 6 chars + check digit
    (B618BN -> TW000B618BN7, F16801 -> TW000F168018, CB 31414 -> TW0003141404; verified on isin.twse.com.tw)"""
    code = (code or "").strip().upper()
    if valid_isin(code):
        return code
    if not re.fullmatch(r"[0-9A-Z]{5,6}", code):
        return None
    body = "TW000" + code.ljust(6, "0")
    return body + isin_check_digit(body)


def fetch_taiwan_raw(http, offline=False):
    sets = {}
    for i in TPEX_SETS:
        sets[i] = cached("taiwan", f"ISSBD{i}", lambda i=i: http.json(f"{TPEX_API}bond_ISSBD{i}_data", timeout=240),
                         offline)
    intl = {}
    for name in TPEX_INTL:
        intl[name] = cached("taiwan", name, lambda name=name: http.json(TPEX_API + name, timeout=240), offline)
    return sets, intl


def tw_code_map(universe):
    """Taiwan stock code -> Cockpit symbol (1303 -> 1303.TW, 6488 -> 6488.TWO)"""
    return {u["sym"].split(".")[0]: u["sym"] for u in universe if u["region"] == "Taiwan"}


def parse_taiwan(sets, intl, universe, as_of, name_matcher=None):
    """rows from the TPEx issue datasets + the international (Formosa) issue lists. name_matcher(issuer_en) ->
    Cockpit symbol or None, for foreign issuers' Formosa bonds (None = leave unjoined)."""
    codes = tw_code_map(universe)
    known = {u["sym"] for u in universe}
    intl_rows = [r for name in TPEX_INTL for r in (intl.get(name) or []) if r.get("BondCode")]
    intl_by = {r["BondCode"]: r for r in intl_rows}
    rows, seen, stats = [], {}, collections.Counter()
    for i in sorted(sets):
        typ = TPEX_SETS.get(i)
        for r in sets[i] or []:
            code = (r.get("IssuerCode") or "").strip()
            if not code or typ is None:
                continue
            stats["records"] += 1
            bond = (r.get("BondCode") or "").strip()
            mat = ymd(r.get("MaturityDate"))
            out = num(r.get("OutstandingAmount"))
            if not is_live(mat, as_of):
                stats["matured"] += 1
                continue
            if out is not None and out <= 0:
                stats["zero_outstanding"] += 1
                continue
            key = bond or f"{code}|{r.get('SeriesNumber')}|{r.get('TrancheNumber')}|{mat}|{i}"
            if key in seen:                       # TSMC's Formosa USD bonds sit in ISSBD4 and ISSBD10
                if typ == "formosa" and "formosa" not in seen[key]["flags"]:
                    seen[key]["flags"].append("formosa")
                stats["dup"] += 1
                continue
            ccy = TW_CCY.get(r.get("Currency") or "")
            if not ccy and bond in intl_by:
                ccy = intl_by[bond].get("CurrencyDenomination") or None
            flags = []
            if not ccy:
                flags.append(f"ccy_code_{r.get('Currency')}")
            ls, om, g = r.get("ListingStatus"), r.get("OfferingMethod"), r.get("Guaranteed")
            short = (r.get("ShortName") or "").strip()
            if ls == "5":
                flags.append("unlisted")
            if ls == "4":
                flags.append("overseas_listed")
            if om == "5" or "私" in short:
                flags.append("private_placement")
            if om == "8":
                flags.append("professional_only")
            if g in ("1", "6"):
                flags.append("bank_guaranteed")
            elif g in ("3", "4"):
                flags.append("secured")
            elif g == "5" and "次" in (r.get("GuaranteeDescription") or ""):
                flags.append("subordinated")
            if mat is None:
                flags.append("perpetual")
            cpn = num(r.get("CouponRate"))
            if r.get("InterestBasis") == "2":
                flags.append("floating_or_zero")
            if typ == "formosa":
                flags.append("formosa")
            ck = codes.get(code)
            if not ck and TW_PARENT.get(code) in codes:
                ck = codes[TW_PARENT[code]]
                flags.append("parent_alias")
            elif not ck and TW_PARENT_FOREIGN.get(code) in known:
                ck = TW_PARENT_FOREIGN[code]
                flags.append("parent_alias")
            isin = bond if valid_isin(bond) else tw_isin(bond)
            if isin and not valid_isin(bond):
                flags.append("isin_derived")
            if bond in intl_by and valid_isin(intl_by[bond].get("ISIN") or ""):
                isin = intl_by[bond]["ISIN"]
                if "isin_derived" in flags:
                    flags.remove("isin_derived")
            row = make_row(
                isin=isin, local_code=bond or None, issuer=(r.get("IssuerName") or "").strip() or None,
                issuer_key=f"TPEX:{code}", ck=ck, coupon=cpn, maturity=mat, ccy=ccy, amount=out,
                amount_ccy=ccy, type=typ, flags=flags,
                desc=" ".join(x for x in (short, f"{r.get('SeriesNumber') or ''}".strip(),
                                          f"{cpn:g}%" if cpn is not None else "", mat or "perp") if x))
            seen[key] = row
            rows.append(row)
    # foreign issuers' Formosa bonds (ISIN given) not already in the issue datasets
    for r in intl_rows:
        bond = r["BondCode"]
        if bond in seen:
            continue
        mat = ymd(r.get("MaturityDate"))
        if not is_live(mat, as_of):
            stats["matured"] += 1
            continue
        issuer = html.unescape(r.get("Issuer") or "").strip()
        m = re.search(r"co_id=([A-Z0-9]+)", r.get("BondDatabase") or "")
        ck = name_matcher(issuer) if name_matcher else None
        flags = ["formosa", "foreign_issuer", "amount_issued"]
        if ck:
            flags.append("name_match")
        isin = (r.get("ISIN") or "").strip() or None
        cpn = num(r.get("Coupon"))
        row = make_row(isin=isin, local_code=bond, issuer=issuer, issuer_key=f"TPEX:{m.group(1)}" if m else None,
                       ck=ck, coupon=cpn, maturity=mat, ccy=r.get("CurrencyDenomination") or None,
                       amount=num(r.get("AmountOfIssuance")), amount_ccy=r.get("CurrencyDenomination") or None,
                       type="formosa", flags=flags,
                       desc=" ".join(x for x in ((r.get("ShortName") or "").strip(),
                                                 f"{cpn:g}%" if cpn is not None else "", mat or "") if x))
        seen[bond] = row
        rows.append(row)
    return rows, stats


def eu_name_matcher():
    """English issuer name -> Cockpit symbol via the shared strict name matcher in eu_bonds (all markets), or None"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import eu_bonds as EU
        uni = EU.load_universe(EU.ALL_REGIONS)
        by_first, stats = EU.make_index(uni), EU.universe_stats(uni)
    except Exception as e:  # pragma: no cover - only when the shared module changes shape
        log(f"  name matcher unavailable ({e}); foreign Formosa issuers stay unjoined")
        return None

    def match(name):
        c, why = EU.match_strict(name, None, uni, by_first, stats)
        return c["sym"] if c and not why else None
    return match


def run_taiwan(http, offline=False, as_of=None, out_dir=OUT_DIR):
    as_of = as_of or dt.date.today().isoformat()
    sets, intl = fetch_taiwan_raw(http, offline)
    universe = load_universe({"Taiwan", "Hong Kong", "UK", "Singapore", "France"})
    rows, stats = parse_taiwan(sets, intl, universe, as_of, eu_name_matcher())
    data_date = next((r.get("Date") for s in sets.values() for r in (s or []) if r.get("Date")), None)
    meta = {
        "source": "TPEx (Taipei Exchange) OpenAPI - bond issue datasets ISSBD2-10 + international bond issue lists",
        "urls": [f"{TPEX_API}bond_ISSBD{i}_data" for i in TPEX_SETS] + [TPEX_API + n for n in TPEX_INTL],
        "generated": dt.datetime.now().isoformat(timespec="seconds"), "as_of": ymd(data_date) or as_of,
        "licence": "Open Government Data License, version 1.0 (data.gov.tw, free reuse with attribution: "
                   "'Taipei Exchange'); TPEx site disclaimer https://www.tpex.org.tw/web/inc/gtsm_disclaimer.php",
        "prices_published": "yes - TPEx OpenAPI also serves bond/CB quotes (bond_cb_daily, "
                            "tpex_international_bond_quotes/_trade); NOT used (prices are TradingView/IBKR only)",
        "join": "IssuerCode = Taiwan stock code -> Cockpit .TW/.TWO; subsidiaries -> listed parent (flag parent_alias);"
                " foreign Formosa issuers by strict English name match (flag name_match)",
        "notes": "ISSBD1 (government) and ISSBD11 (foreign issuers, other schema) skipped; ISIN derived as TW000+code"
                 "+check digit when the source gives none (flag isin_derived). amount = outstanding, in ccy. "
                 "TWSE OpenAPI has no bond issue datasets (corporate bonds are TPEx-registered).",
        "stats": dict(stats),
    }
    return write_market("taiwan", meta, rows, out_dir)


# ================================================================ INDIA ===========================================

BC_API = "https://api.bondcentral.in/"
BC_HEADERS = {"Origin": "https://bondcentral.in", "Referer": "https://bondcentral.in/"}
BC_PAGE = 100


def _bc_page(http, page, size, bad):
    """one Bond Central page. The API answers HTTP 500 for a whole page when one record in it cannot be serialised
    (page 19 at size 100 on 2026-10-14): split that page into smaller pages (100 -> 10 -> 1) and skip only the bad
    record(s), noting them in `bad`."""
    url = f"{BC_API}securities/?page={page}&size={size}"
    try:
        return http.json(url, headers=BC_HEADERS, retries=2 if size > 1 else 1).get("data") or []
    except urllib.error.HTTPError as e:
        if e.code != 500:
            raise
    if size == 1:
        bad.append(page)
        return []
    sub = 10 if size > 10 else 1
    out = []
    for q in range((page - 1) * (size // sub) + 1, page * (size // sub) + 1):
        out += _bc_page(http, q, sub, bad)
    return out


def fetch_india_raw(http, offline=False, log_every=25):
    """every Bond Central security, page by page; each page cached (resume after an interruption)"""
    first = cached("india", "page_0001",
                   lambda: http.json(f"{BC_API}securities/?page=1&size={BC_PAGE}", headers=BC_HEADERS), offline)
    pages = (first.get("pagination_info") or {}).get("total_pages") or 1
    recs, bad = list(first.get("data") or []), []
    for p in range(2, pages + 1):
        b = []
        d = cached("india", f"page_{p:04d}",
                   lambda p=p, b=b: {"data": _bc_page(http, p, BC_PAGE, b), "bad_size1_pages": b}, offline)
        recs += d.get("data") or []
        bad += d.get("bad_size1_pages") or []
        if p % log_every == 0:
            log(f"  india: page {p}/{pages} ({len(recs)} records)")
    if bad:
        log(f"  india: {len(bad)} unreadable record(s) skipped (server 500 at size 1): positions {bad[:20]}")
    first = {**first, "pagination_info": {**(first.get("pagination_info") or {}), "unreadable_records": len(bad)}}
    stats = cached("india", "statistics", lambda: http.json(f"{BC_API}statistics", headers=BC_HEADERS), offline)
    return recs, first.get("pagination_info") or {}, stats


def india_equity_isins(universe, offline=False):
    """Cockpit India symbol -> equity ISIN, from the TradingView scanner (one POST; cached per day)"""
    tv = {u["tv"]: u["sym"] for u in universe if u["region"] == "India" and u["tv"]}

    def fetch():
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import tv_bonds as TV
        got = TV.fetch_symbols(list(tv), columns=("name", "isin"))
        return {tv[k]: v.get("isin") for k, v in got.items() if k in tv and v.get("isin")}
    return cached("india", "equity_isins", fetch, offline)


def in_issuer_prefix(isin):
    """INE040A08344 -> INE040A (NSDL scheme: IN + issuer type E + 4-char issuer code; chars 8-9 = security type)"""
    return isin[:7] if isin and len(isin) == 12 and isin.startswith("INE") else None


def in_amount(d):
    """issue size in INR. Bond Central's 'issue_size_in_crores' is in rupees despite its name (HDFC Bank 3,000 cr
    shows 30000000000; tiny retail NCDs show 1450000); fall back to quantity x face value (quantity is often 0)."""
    v = num(d.get("issue_size_in_crores"))
    if not v:
        q, fv = num(d.get("total_allotment_quantity")), num(d.get("face_value"))
        v = q * fv if q and fv else None
    return v


_CO_SUFFIX = {"LIMITED", "LTD", "THE", "CO", "COMPANY", "CORP", "CORPORATION", "INC", "PLC"}


def norm_co(name):
    """'L&T Finance Ltd.' and 'L&T FINANCE LIMITED' -> 'L AND T FINANCE' (exact-equality key; PRIVATE is kept so an
    unlisted 'X Private Limited' never matches a listed 'X Ltd')"""
    s = (name or "").upper().replace("&", " AND ")
    toks = [t for t in re.split(r"[^A-Z0-9]+", s) if t and t not in _CO_SUFFIX]
    return " ".join(toks)


def unique_name_index(universe, region):
    """normalised company name -> symbol, only names that are unique within the market"""
    idx, dup = {}, set()
    for u in universe:
        if u["region"] != region:
            continue
        k = norm_co(u["name"])
        if not k:
            continue
        if k in idx and idx[k] != u["sym"]:
            dup.add(k)
        idx[k] = u["sym"]
    return {k: v for k, v in idx.items() if k not in dup}


def parse_india(recs, eq_isins, as_of, names=None):
    """names: optional {norm_co(name): symbol} fallback for issuers whose bond ISIN prefix differs from the equity's
    (L&T Finance's bonds sit under the pre-merger subsidiary's issuer code); flagged name_match"""
    names = names or {}
    pre = {}
    for sym, isin in eq_isins.items():
        p = in_issuer_prefix(isin)
        if p:
            pre.setdefault(p, sym)
    rows, seen, stats = [], set(), collections.Counter()
    for rec in recs:
        d = rec.get("data") or {}
        isin = (rec.get("isin") or d.get("isin") or "").strip().upper()
        if not isin or isin in seen:
            stats["dup_or_blank"] += 1
            continue
        seen.add(isin)
        stats["records"] += 1
        mat = ymd(d.get("maturity_date"))
        perp = str(d.get("whether_bonds_are_perpetual_in_nature") or "").strip().lower() in ("yes", "y", "perpetual")
        status = str(d.get("security_status") or "").upper()
        if status and status != "ACTIVE":
            stats["status_" + status.lower()] += 1
            continue
        if perp:
            mat = None
        elif mat is None:
            stats["no_maturity"] += 1
            continue
        if not is_live(mat, as_of):
            stats["matured"] += 1
            continue
        flags = []
        cls = (d.get("security_class") or "").strip()
        conv = str(d.get("convertible_type_a") or "")
        typ = "convertible" if conv.lower().startswith(("fully", "partly", "optionally")) else (
            "debenture" if cls.lower().startswith("debenture") else "bond")
        if (d.get("secured_unsecured") or "").lower() == "secured":
            flags.append("secured")
        tier = f"{d.get('tier_classification') or ''} {d.get('seniority') or ''}".lower()
        if "sub" in tier or "tier" in tier or "at1" in tier:
            flags.append("subordinated")
        if perp:
            flags.append("perpetual")
        if "private" in str(d.get("mode_of_issue") or "").lower():
            flags.append("private_placement")
        listed = [x for x in (d.get("stock_exchanges") or []) if str(x.get("listing_status") or "").lower() == "listed"]
        flags.append("listed" if listed else "unlisted")
        if "fixed" not in str(d.get("interest_type") or "").lower():
            flags.append("floating_or_other")
        p = in_issuer_prefix(isin)
        ck = pre.get(p)
        if not ck and names.get(norm_co(d.get("issuer"))):
            ck = names[norm_co(d.get("issuer"))]
            flags.append("name_match")
        rows.append(make_row(
            isin=isin, local_code=None, issuer=(d.get("issuer") or "").strip() or None, issuer_key=p or isin[:7],
            ck=ck, coupon=num(d.get("coupon_rate")), maturity=mat, ccy="INR", amount=in_amount(d), amount_ccy="INR",
            type=typ, flags=flags, desc=(d.get("security_name") or "").strip() or None))
    return rows, stats


def run_india(http, offline=False, as_of=None, out_dir=OUT_DIR):
    as_of = as_of or dt.date.today().isoformat()
    recs, pinfo, bcstats = fetch_india_raw(http, offline)
    universe = load_universe({"India"})
    eq = india_equity_isins(universe, offline)
    rows, stats = parse_india(recs, eq, as_of, unique_name_index(universe, "India"))
    stats["equity_isins"] = len(eq)
    meta = {
        "source": "Bond Central (SEBI-mandated centralised corporate-bond database, OBPP Association; data from NSE, "
                  "BSE, NSDL, CDSL and CCIL)",
        "urls": [f"{BC_API}securities/?page=N&size={BC_PAGE}", f"{BC_API}statistics", "https://bondcentral.in/"],
        "generated": dt.datetime.now().isoformat(timespec="seconds"), "as_of": as_of,
        "licence": "no licence stated; free public portal (SEBI circular: free of charge); site disclaimer: "
                   "information for investor awareness, OBPP not liable for inaccuracies",
        "prices_published": "no (issue terms and ratings only)",
        "join": "bond ISIN[:7] (INE + issuer code) = equity ISIN[:7]; equity ISINs from the TradingView scanner; "
                "fallback exact normalised issuer name = Cockpit name (flag name_match)",
        "notes": f"portal statistics: {bcstats}; records crawled: {len(recs)} of {pinfo.get('total_records')}. "
                 "amount = issue size in INR (not outstanding). Commercial paper / CDs are not in this database.",
        "stats": dict(stats),
    }
    return write_market("india", meta, rows, out_dir)


# ================================================================ CHINA ===========================================
# CFETS (chinamoney, interbank MTN/CP/financial bonds) is NOT used: its list endpoint demands a bond type, answers
# HTTP 403 after ~2 calls (WAF), and the detail endpoint redacts issuer / ISIN / coupon for the public. Recorded.

SSE_Q = "https://query.sse.com.cn/"
SSE_HDR = {"Referer": "https://www.sse.com.cn/", "Accept": "*/*"}
SSE_BOND_TYPES = {                          # SSE bond-list filter value -> our type
    "可转换公司债券": "convertible",
    "分离交易的可转换公司债券": "convertible_separable",
    "可交换公司债券": "exchangeable",
    "次级债券": "subordinated",
    "普通金融债,政策性金融债": "financial",
    "企业债券,公司债券,新企业债券": "corporate",
    "中小企业私募债券,非公开发行公司债券": "corporate_private",     # largest (~290 pages): last
}
SZSE_API = "https://www.szse.cn/api/report/"
SZSE_HDR = {"Accept": "application/json", "Referer": "https://www.szse.cn/market/product/bond/cb/index.html",
            "X-Request-Type": "ajax", "X-Requested-With": "XMLHttpRequest"}
SZSE_BOND_CATS = {"cpml_zq_gsz": "corporate", "cpml_zq_ints": "corporate_private", "cpml_zq_cxpz": "corporate",
                  "cpml_zq_cjz": "subordinated", "cpml_zq_cpxx": "short_term", "cpml_zq_intskjh": "exchangeable",
                  "cpml_zq_kjhz": "exchangeable"}
PAGE = 100
SSE_BOND_PAGE = 25       # SSE throttles big answers: 25 rows ~1.6 s, 50 rows ~29 s, 100 rows minutes (2026-10-14)


def kv_cache(market, key):
    p = cache_path(market, key)
    try:
        return json.loads(p.read_text())["data"]
    except (OSError, ValueError, KeyError):
        return {}


def kv_save(market, key, data):
    atomic_write(cache_path(market, key), {"fetched": dt.datetime.now().isoformat(timespec="seconds"), "data": data})


def sse_jsonp(http, ep, params):
    q = urllib.parse.urlencode({"jsonCallBack": "jsonpCallback1", **params})
    t = http.request(f"{SSE_Q}{ep}?{q}", headers=SSE_HDR, timeout=180).decode("utf-8", "replace")
    return json.loads(t[t.find("(") + 1:t.rfind(")")])


INCOMPLETE = []          # offline runs: queries whose cached pages stop short (crawl still running / interrupted)


def sse_paged(http, key, ep, params, offline, size=PAGE):
    """every row of one SSE query, page by page (each page cached). Offline, a missing page ends the query early and
    is recorded in INCOMPLETE (so a partial crawl can still be parsed)."""
    rows, p, pages = [], 1, 1
    while p <= pages:
        pp = {**params, "isPagination": "true", "pageHelp.pageSize": str(size), "pageHelp.pageNo": str(p),
              "pageHelp.beginPage": str(p), "pageHelp.cacheSize": "1", "pageHelp.endPage": str(p)}
        try:
            d = cached("china", f"{key}{'' if size == PAGE else f'_s{size}'}_p{p:04d}",
                       lambda pp=pp: sse_jsonp(http, ep, pp), offline)
        except FileNotFoundError:
            INCOMPLETE.append(f"{key}: {p - 1} of {pages} pages")
            break
        pages = int((d.get("pageHelp") or {}).get("pageCount") or 1)
        rows += d.get("result") or []
        p += 1
    return rows


def szse_report(http, catalog, page, extra=None):
    q = urllib.parse.urlencode({"SHOWTYPE": "JSON", "CATALOGID": catalog, "TABKEY": "tab1", "PAGENO": page,
                                **(extra or {})})
    return http.json(f"{SZSE_API}ShowReport/data?{q}", headers=SZSE_HDR, timeout=60)


def szse_paged(http, catalog, offline, extra=None, tag=""):
    rows, p, pages = [], 1, 1
    while p <= pages:
        d = cached("china", f"szse_{catalog}{tag}_p{p:04d}", lambda p=p: szse_report(http, catalog, p, extra), offline)
        tab = d[0] if d else {}
        pages = int((tab.get("metadata") or {}).get("pagecount") or 1)
        rows += tab.get("data") or []
        p += 1
    return rows


def strip_html(s):
    return html.unescape(re.sub(r"<[^>]+>", "", str(s or ""))).replace("\xa0", " ").strip()


def cn_norm(name):
    """issuer / company legal name key: no spaces, half-width brackets, former-name notes dropped"""
    s = (name or "").replace("（", "(").replace("）", ")").replace(" ", "").replace("　", "")
    s = re.sub(r"\((原|曾用名)[^)]*\)", "", s)
    return s.strip()


def cn_abbr(name):
    """stock / bond short-name key: '万  科Ａ' -> '万科'; full-width letters folded; share-class letter dropped"""
    s = unicodedata.normalize("NFKC", name or "").replace(" ", "")
    s = re.sub(r"^\*?ST", "", s)
    return re.sub(r"[AB]$", "", s)


def bond_abbr_core(short):
    """'21万科01' -> '万科', '24国元C1' -> '国元', '23京源EB' -> '京源' (year prefix and series suffix removed)"""
    s = unicodedata.normalize("NFKC", short or "").replace(" ", "")
    s = re.sub(r"^\d{2}", "", s)
    s = re.sub(r"(EB|CB|MTN|SCP|PPN)?[A-Z]{0,2}\d{0,3}[A-Z]?$", "", s)
    return s


def china_companies(http, universe, offline, log_every=200):
    """Cockpit China symbol -> {full, abbr}: SSE company list (main board + STAR), SZSE company profiles (one call per
    Cockpit .SZ company; kv-cached, checkpointed every 50)"""
    out = {}
    for st in ("1", "8"):
        for r in sse_paged(http, f"sse_companies_{st}", "sseQuery/commonQuery.do",
                           {"STOCK_TYPE": st, "REG_PROVINCE": "", "CSRC_CODE": "", "STOCK_CODE": "",
                            "sqlId": "COMMON_SSE_CP_GPJCTPZ_GPLB_GP_L", "COMPANY_STATUS": "2,4,5,7,8",
                            "type": "inParams"}, offline):
            code = (r.get("A_STOCK_CODE") or "").strip()
            if code and code != "-":
                out[f"{code}.SS"] = {"full": r.get("FULL_NAME"), "abbr": r.get("COMPANY_ABBR") or r.get("SEC_NAME_CN")}
    names = kv_cache("china", "szse_company_names")
    todo = [u["sym"] for u in universe if u["sym"].endswith(".SZ") and u["sym"] not in names]
    if todo and not offline:
        log(f"  china: {len(todo)} SZSE company profiles to fetch (~{len(todo) * 1.1 / 60:.0f} min)")
        for i, sym in enumerate(todo, 1):
            try:
                d = http.json(f"{SZSE_API}index/companyGeneralization?secCode={sym.split('.')[0]}",
                              headers={**SZSE_HDR, "Referer": "https://www.szse.cn/certificate/individual/index.html"},
                              timeout=60).get("data") or {}
                names[sym] = {"full": d.get("gsqc"), "abbr": d.get("agjc")}
            except urllib.error.HTTPError as e:
                names[sym] = {"full": None, "abbr": None, "err": e.code}
            if i % 50 == 0:
                kv_save("china", "szse_company_names", names)
            if i % log_every == 0:
                log(f"  china: SZSE profiles {i}/{len(todo)}")
        kv_save("china", "szse_company_names", names)
    out.update({k: v for k, v in names.items() if v.get("full") or v.get("abbr")})
    return out


def szse_cb_list(http, as_of, offline=False, back=10):
    """SZSE convertible bonds outstanding on the latest trading day <= as_of. The 1277 report WITHOUT txtDate pages
    through every CB-day since 2017 (368k rows) - always pass a date; step back over holidays / unpublished days."""
    day = dt.date.fromisoformat(as_of)
    for _ in range(back):
        ds = day.isoformat()
        first = cached("china", f"szse_1277_{ds}_p0001",
                       lambda ds=ds: szse_report(http, "1277", 1, {"txtDate": ds}), offline) if not offline or \
            cache_path("china", f"szse_1277_{ds}_p0001").exists() else None
        n = int(((first or [{}])[0].get("metadata") or {}).get("recordcount") or 0) if first else 0
        if n:
            if n > 2000:
                raise RuntimeError(f"SZSE 1277 returned {n} rows for {ds}: not a one-day list, refusing to page")
            return szse_paged(http, "1277", offline, {"txtDate": ds}, tag=f"_{ds}"), ds
        day -= dt.timedelta(days=1)
    return [], None


def fetch_china_raw(http, universe, offline=False, as_of=None):
    as_of = as_of or dt.date.today().isoformat()
    """two hosts in parallel (one worker each, so each stays at <= 1 request/s)"""
    import concurrent.futures as cf

    def sse_side():
        bonds = {}
        for t in SSE_BOND_TYPES:
            bonds[t] = sse_paged(http, "sse_bonds_" + SSE_BOND_TYPES[t], "sseQuery/commonSoaQuery.do",
                                 {"sqlId": "CP_ZQ_ZQLB", "BOND_CODE": "", "BOND_TYPE": t}, offline,
                                 size=SSE_BOND_PAGE)
            log(f"  china: SSE {SSE_BOND_TYPES[t]} {len(bonds[t])} rows")
        return bonds

    def szse_side():
        lists = {c: szse_paged(http, c, offline) for c in SZSE_BOND_CATS}
        cb, ds = szse_cb_list(http, as_of, offline)
        det = kv_cache("china", "szse_cb_detail")
        for r in cb:
            code = strip_html(r.get("sys_key"))
            # the detail needs the list's date: without it SZSE answers the 2017 snapshot (blank conversion stock)
            if code and not (det.get(code) or {}).get("kzzqdm") and not offline:
                d = szse_report(http, "1277_detail", 1, {"DM": code, "date": ds})
                det[code] = (d[0].get("data") or [{}])[0] if d else {}
        if not offline:
            kv_save("china", "szse_cb_detail", det)
        log(f"  china: SZSE lists {', '.join(f'{c} {len(v)}' for c, v in lists.items())}; CB {len(cb)}")
        return lists, cb, det

    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        f_sse, f_szse = ex.submit(sse_side), ex.submit(szse_side)
        f_names = ex.submit(china_companies, http, universe, offline)
        return f_sse.result(), f_szse.result(), f_names.result()


def parse_china(sse_bonds, szse, companies, universe, as_of):
    known = {u["sym"] for u in universe if u["region"] == "China"}
    full, abbr, dup_abbr = {}, {}, set()
    for sym, v in companies.items():
        if sym not in known:
            continue
        if v.get("full"):
            full[cn_norm(v["full"])] = sym
        a = cn_abbr(v.get("abbr"))
        if a:
            if a in abbr and abbr[a] != sym:
                dup_abbr.add(a)
            abbr[a] = sym
    # 2-character cores ('高科', '明德') are shared by many issuers' bonds: only 3+ characters may join
    abbr = {k: v for k, v in abbr.items() if k not in dup_abbr and len(k) >= 3}
    rows, seen, stats = [], set(), collections.Counter()

    def add(code, **kw):
        if code in seen:
            stats["dup"] += 1
            return
        seen.add(code)
        rows.append(make_row(local_code=code, **kw))

    for t, recs in sse_bonds.items():
        typ = SSE_BOND_TYPES[t]
        for r in recs:
            stats["sse_records"] += 1
            mat = ymd(r.get("END_DATE"))
            if not mat or not is_live(mat, as_of):
                stats["matured"] += 1
                continue
            owner = (r.get("ISSUE_OWNER") or "").strip()
            ck = full.get(cn_norm(owner))
            flags = ["sse"]
            if typ.endswith("_private"):
                flags.append("private_placement")
            cpn = num(r.get("FACE_RATE"))
            add(f"SH:{r.get('BOND_CODE')}", isin=None, issuer=owner or None, issuer_key=f"CN:{cn_norm(owner)}" if owner else None,
                ck=ck, coupon=cpn, maturity=mat, ccy="CNY", amount=num(r.get("ISSUE_VALUE")), amount_ccy="CNY",
                type=typ.replace("_private", ""), flags=flags,
                desc=" ".join(x for x in (r.get("BOND_ABBR"), r.get("BOND_FULL"), f"{cpn:g}%" if cpn is not None else "")
                              if x))
    lists, cb, det = szse
    for cat, recs in lists.items():
        typ = SZSE_BOND_CATS[cat]
        for r in recs:
            stats["szse_records"] += 1
            code = strip_html(r.get("zqdm"))
            mat = ymd(r.get("dqrq"))
            if not mat or not is_live(mat, as_of):
                stats["matured"] += 1
                continue
            short = strip_html(r.get("zqjc"))
            core = bond_abbr_core(short)
            ck = abbr.get(core)
            flags = ["szse"] + (["abbr_match"] if ck else [])
            if typ.endswith("_private"):
                flags.append("private_placement")
            amt = num(r.get("fxlyy") or r.get("fxlwz"))
            cpn = num(r.get("pmll"))
            add(f"SZ:{code}", isin=None, issuer=core or None, issuer_key=f"SZSE:{core}" if core else None, ck=ck,
                coupon=cpn, maturity=mat, ccy="CNY", amount=amt * 1e8 if amt else None, amount_ccy="CNY",
                type=typ.replace("_private", ""), flags=flags,
                desc=" ".join(x for x in (short, f"{cpn:g}%" if cpn is not None else "") if x))
    for r in cb:
        code = strip_html(r.get("sys_key"))
        d = det.get(code) or {}
        stock = (d.get("kzzqdm") or "").strip()
        ck = f"{stock}.SZ" if f"{stock}.SZ" in known else None
        mat = ymd(r.get("kzzzrq") or d.get("kzzzrq"))
        if mat and not is_live(mat, as_of):
            stats["matured"] += 1
            continue
        out = num(r.get("kzsl"))                                        # million CNY outstanding (not converted)
        short = strip_html(r.get("kzjcurl"))
        add(f"SZ:{code}", isin=None, issuer=short or None, issuer_key=f"SZSE:{stock}" if stock else None, ck=ck,
            coupon=None, maturity=mat, ccy="CNY", amount=out * 1e6 if out is not None else None, amount_ccy="CNY",
            type="convertible", flags=["szse", "maturity_is_conversion_end"],
            desc=" ".join(x for x in (short, f"conv {r.get('kzjg')}" if r.get("kzjg") else "") if x))
    return rows, stats


def run_china(http, offline=False, as_of=None, out_dir=OUT_DIR):
    as_of = as_of or dt.date.today().isoformat()
    universe = load_universe({"China"})
    sse_bonds, szse, companies = fetch_china_raw(http, universe, offline, as_of)
    rows, stats = parse_china(sse_bonds, szse, companies, universe, as_of)
    stats["company_names"] = len(companies)
    if INCOMPLETE:
        stats["incomplete"] = list(INCOMPLETE)
    meta = {
        "source": "Shanghai Stock Exchange bond list (query.sse.com.cn CP_ZQ_ZQLB) + Shenzhen Stock Exchange bond "
                  "product lists and convertible-bond list (szse.cn report API); company names from the SSE company "
                  "list and SZSE company profiles",
        "urls": [f"{SSE_Q}sseQuery/commonSoaQuery.do?sqlId=CP_ZQ_ZQLB",
                 f"{SSE_Q}sseQuery/commonQuery.do?sqlId=COMMON_SSE_CP_GPJCTPZ_GPLB_GP_L",
                 f"{SZSE_API}ShowReport/data?SHOWTYPE=JSON&CATALOGID=<cpml_zq_*|1277|1277_detail>",
                 f"{SZSE_API}index/companyGeneralization?secCode=<code>"],
        "generated": dt.datetime.now().isoformat(timespec="seconds"), "as_of": as_of,
        "licence": "exchange websites, no data licence stated (SSE/SZSE site copyright: reproduction for "
                   "non-commercial reference); owner to confirm before publishing derived lists",
        "prices_published": "yes - both exchanges publish bond quotes on their sites; NOT used",
        "join": "SSE: ISSUE_OWNER (issuer legal name) = company full name (SSE list / SZSE profile); SZSE CBs: "
                "conversion stock code; SZSE other bonds: bond short-name core = unique stock short name "
                "(flag abbr_match, lower confidence)",
        "notes": "Interbank market (CFETS: MTN, CP, SCP, financial bonds) is NOT covered: list endpoint 403 (WAF) "
                 "after ~2 calls and details redact issuer/ISIN/coupon. No ISINs (exchange codes in local_code as "
                 "SH:/SZ:). SZSE CB maturity = conversion end date; SZSE CB amount = unconverted outstanding. "
                 "Subsidiary issuers are not mapped to listed parents.",
        "stats": dict(stats),
    }
    return write_market("china", meta, rows, out_dir)


# ================================================================ HONG KONG =======================================

HKEX_PAGE = "https://www.hkex.com.hk/Products/Securities/Debt-Securities/List-Of-Debt-Securities?sc_lang=en"
HKEX_W = "https://www1.hkex.com.hk/hkexwidget/data/"
HKEX_HDR = {"Accept": "*/*", "Referer": "https://www.hkex.com.hk/"}


def hkex_token(http):
    """the public widget token the HKEX page embeds for every visitor's browser (LabCI.getToken)"""
    t = http.request(HKEX_PAGE, headers={"Accept": "text/html"}).decode("utf-8", "replace")
    m = re.search(r'getToken\s*=\s*function\s*\(\)\s*\{(?:\s*//[^\n]*)*\s*return\s+"([^"]{20,})"', t)
    if not m:
        raise Blocked("HKEX: widget token not found on the debt-securities page")
    return m.group(1)


def hkex_jsonp(http, api, token, **params):
    q = urllib.parse.urlencode({"lang": "eng", **params, "qid": int(time.time() * 1000), "callback": "jQuery1"})
    t = http.request(f"{HKEX_W}{api}?token={token}&{q}", headers=HKEX_HDR, timeout=60).decode("utf-8", "replace")
    return json.loads(t[t.find("(") + 1:t.rfind(")")])


def dmy(s):
    """'3 Aug 2035' / '03 Aug 2035' -> '2035-08-03'"""
    try:
        return dt.datetime.strptime((s or "").strip(), "%d %b %Y").date().isoformat()
    except ValueError:
        return None


def fetch_hongkong_raw(http, offline=False, log_every=200):
    token = None if offline else hkex_token(http)
    lst = cached("hongkong", "debtfilter",
                 lambda: hkex_jsonp(http, "getdebtfilter", token, sort=5, order=0, all=1), offline)
    stock = ((lst.get("data") or {}).get("stocklist")) or []
    quotes = kv_cache("hongkong", "quotes")
    todo = [s["sym"] for s in stock if s.get("sym") and s["sym"] not in quotes]
    if todo and not offline:
        log(f"  hongkong: {len(todo)} debt quote records to fetch (~{len(todo) * 1.1 / 60:.0f} min)")
        for i, sym in enumerate(todo, 1):
            try:
                q = hkex_jsonp(http, "getequityquote", token, sym=sym)
                quotes[sym] = ((q.get("data") or {}).get("quote")) or {}
            except urllib.error.HTTPError as e:
                quotes[sym] = {"err": e.code}
            if i % 50 == 0:
                kv_save("hongkong", "quotes", quotes)
            if i % log_every == 0:
                log(f"  hongkong: quotes {i}/{len(todo)}")
        kv_save("hongkong", "quotes", quotes)
    return stock, quotes


HK_COUNTRY = {"Hong Kong": "Hong Kong", "PRC": "China", "China": "China", "Singapore": "Singapore",
              "Japan": "Japan", "Korea": "South Korea", "India": "India", "Australia": "Australia",
              "USA": "United States", "United Kingdom": "United Kingdom", "UK": "United Kingdom"}


def parse_hongkong(stock, quotes, as_of, name_matcher=None):
    rows, stats = [], collections.Counter()
    for s in stock:
        sym = s.get("sym")
        q = quotes.get(sym) or {}
        stats["records"] += 1
        mat = dmy(q.get("expiry_date") or s.get("ma"))
        if mat and not is_live(mat, as_of):
            stats["matured"] += 1
            continue
        issuer = (q.get("issuer_name") or "").strip() or None
        # offshore vehicles (BVI / Cayman / N/A) listed in Hong Kong: treat as Hong Kong issuers
        country = HK_COUNTRY.get((q.get("incorpin") or "").strip()) or "Hong Kong"
        ck = name_matcher(issuer, country) if (name_matcher and issuer) else None
        flags = ["professional_only" if (q.get("product_subtype") or s.get("type")) == "Professional" else "public"]
        if q.get("floating_flag"):
            flags.append("floating")
        if ck:
            flags.append("name_match")
        if mat is None:
            flags.append("perpetual_or_unknown")
        amt = num(q.get("amt_os"))
        cpn = num(q.get("coupon") or s.get("co"))
        isin = (q.get("isin") or "").strip() or None
        rows.append(make_row(
            isin=isin if valid_isin(isin or "") else None, local_code=f"HK:{sym}", issuer=issuer,
            issuer_key=f"HKEX:{issuer}" if issuer else None, ck=ck, coupon=cpn, maturity=mat,
            ccy=q.get("ccy") or s.get("ccy") or None, amount=amt, amount_ccy=q.get("amt_ccy") or s.get("amt_ccy"),
            type="bond", flags=flags, desc=(q.get("nm") or s.get("nm") or "").strip() or None))
    return rows, stats


def eu_name_matcher_country():
    """like eu_name_matcher, but passes the issuer's country to the shared strict matcher"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import eu_bonds as EU
        uni = EU.load_universe(EU.ALL_REGIONS)
        by_first, stats = EU.make_index(uni), EU.universe_stats(uni)
    except Exception as e:  # pragma: no cover
        log(f"  name matcher unavailable ({e})")
        return None

    def match(name, country=None):
        c, why = EU.match_strict(name, country, uni, by_first, stats)
        if c and not why and country in ("China", "Hong Kong") and c["country"] not in ("China", "Hong Kong"):
            return None          # 'New Hope Group' (PRC) is not New Hope Corp (ASX coal)
        return c["sym"] if c and not why else None
    return match


def run_hongkong(http, offline=False, as_of=None, out_dir=OUT_DIR):
    as_of = as_of or dt.date.today().isoformat()
    stock, quotes = fetch_hongkong_raw(http, offline)
    rows, stats = parse_hongkong(stock, quotes, as_of, eu_name_matcher_country())
    meta = {
        "source": "HKEX debt securities list + per-security quote record (the hkexwidget data service behind "
                  "hkex.com.hk's List of Debt Securities page)",
        "urls": [HKEX_PAGE, f"{HKEX_W}getdebtfilter", f"{HKEX_W}getequityquote?sym=<code>"],
        "generated": dt.datetime.now().isoformat(timespec="seconds"), "as_of": as_of,
        "licence": "HKEX website terms of use (hkex.com.hk/Global/Exchange/Terms-of-Use): personal, non-commercial "
                   "use; owner to confirm before publishing derived lists",
        "prices_published": "yes - the same service returns last price / yield (ignored; not stored)",
        "join": "issuer_name (English) -> Cockpit company via the shared strict name matcher (eu_bonds.match_strict, "
                "issuer country from 'incorporated in'); flag name_match",
        "notes": "Uses the public widget token the HKEX page embeds for every visitor. amount = outstanding. Most "
                 "HK-listed debt is Reg S paper of offshore finance vehicles, so many issuers stay unjoined "
                 "(name family / LEI join belongs to the merge step).",
        "stats": dict(stats),
    }
    return write_market("hongkong", meta, rows, out_dir)


# ================================================================ JAPAN ===========================================

JPX_TPBM = "https://www.jpx.co.jp/english/equities/products/tpbm/issues/index.html"
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                       "dec"], 1)}


def parse_tpbm_html(t):
    """listed TOKYO PRO-BOND Market issues: [{listing_date, issuer, issue, code, isins}]"""
    out = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        if len(cells) < 5 or cells[0].lower().startswith("listing"):
            continue
        isins = [x for x in re.findall(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", cells[4]) if valid_isin(x)]
        out.append({"listing_date": cells[0], "issuer": re.sub(r"\s*\*\d+$", "", cells[1]).strip(),
                    "issue": cells[2], "code": cells[3], "isins": isins})
    return out


def parse_issue_terms(text):
    """coupon %, currency, amount and maturity year from a free-text issue name (TPBM style)"""
    cpn = re.search(r"(\d+(?:\.\d+)?)\s*(?:per\s*cent|%)", text or "", re.I)
    yr = re.search(r"due\s+(?:[A-Za-z]+\.?\s+\d{1,2},?\s+)?(\d{4})", text or "", re.I)
    ccy = re.search(r"\b(JPY|USD|EUR|AUD|GBP|CNY|U\.S\.\$|US\$)\s*([\d,\.]+)\s*(billion|million)?", text or "", re.I)
    amount = c = None
    if ccy:
        c = {"U.S.$": "USD", "US$": "USD"}.get(ccy.group(1).upper(), ccy.group(1).upper())
        try:
            amount = float(ccy.group(2).replace(",", ""))
            amount *= {"billion": 1e9, "million": 1e6}.get((ccy.group(3) or "").lower(), 1)
        except ValueError:
            amount = None
    return {"coupon": float(cpn.group(1)) if cpn else None, "year": int(yr.group(1)) if yr else None,
            "ccy": c, "amount": amount}


def run_japan(http, offline=False, as_of=None, out_dir=OUT_DIR):
    as_of = as_of or dt.date.today().isoformat()
    t = cached("japan", "tpbm_issues", lambda: http.request(JPX_TPBM, headers={"Accept": "text/html"}).decode(
        "utf-8", "replace"), offline)
    issues = parse_tpbm_html(t)
    match = eu_name_matcher_country()
    rows, stats = [], collections.Counter()
    for x in issues:
        terms = parse_issue_terms(x["issue"])
        stats["records"] += 1
        if terms["year"] and f"{terms['year']}-12-31" <= as_of:
            stats["matured"] += 1
            continue
        issuer = re.sub(r"\s*\(Former [^)]*\)", "", x["issuer"]).strip()
        ck = match(issuer, "Japan") if match else None
        rows.append(make_row(
            isin=x["isins"][0] if x["isins"] else None, local_code=f"JPX:{x['code']}", issuer=issuer,
            issuer_key=f"JPX:{issuer}", ck=ck, coupon=terms["coupon"], maturity=None, ccy=terms["ccy"],
            amount=terms["amount"], amount_ccy=terms["ccy"], type="bond",
            flags=["professional_only", "maturity_year_only"] + (["name_match"] if ck else []),
            desc=x["issue"] + (f" (due {terms['year']})" if terms["year"] and str(terms["year"]) not in x["issue"]
                               else "")))
    meta = {
        "source": "JPX TOKYO PRO-BOND Market - listed issues page (the only exchange list of Japanese bonds; TSE "
                  "lists no convertible bonds at present)",
        "urls": [JPX_TPBM], "generated": dt.datetime.now().isoformat(timespec="seconds"), "as_of": as_of,
        "licence": "JPX website terms of use (jpx.co.jp: 'Disclaimer/Terms of Use')",
        "prices_published": "no (listing terms only)",
        "join": "issuer English name -> Cockpit via the shared strict matcher (flag name_match)",
        "notes": "Japanese corporate bonds are OTC (JASDEC book-entry) with no free public list: JSDA reference "
                 "prices need JSDA consent (excluded); EDINET bond schedules need an owner API key. Maturity is the "
                 "year in the issue name only (maturity null, flag maturity_year_only).",
        "stats": dict(stats),
    }
    return write_market("japan", meta, rows, out_dir)


# ================================================================ SINGAPORE =======================================

SGX_API = "https://api.sgx.com/securities/v1.1?params=nc,n,type"
# SGX retail-bond short names -> Cockpit company name prefix (Singapore market); None = issuer not listed
SG_ISSUER = {"FPTrea": "Frasers Property", "FirstSponsor": "First Sponsor", "RafflesEd": "Raffles Education",
             "Sunpower": "Sunpower", "Astrea": None, "Temasek": None, "Hyflux": None}


def parse_sgx_name(n):
    """'FPTrea 4.49%270916XB#' -> (FPTrea, 4.49, 2027-09-16); 'FirstSponsor4.85%PCCS#' -> perpetual"""
    n = (n or "").rstrip("#").strip()
    m = re.match(r"([A-Za-z]+)", n)
    cpn = re.search(r"(\d+(?:\.\d+)?)\s*%", n)
    d = re.search(r"(\d{2})(\d{2})(\d{2})(?:XB|[A-Z]*)?$", n)
    mat = None
    if d:
        try:
            mat = dt.date(2000 + int(d.group(1)), int(d.group(2)), int(d.group(3))).isoformat()
        except ValueError:
            mat = None
    return (m.group(1) if m else n), (float(cpn.group(1)) if cpn else None), mat, bool(re.search(r"PCCS|Per", n))


def run_singapore(http, offline=False, as_of=None, out_dir=OUT_DIR):
    as_of = as_of or dt.date.today().isoformat()
    d = cached("singapore", "securities", lambda: http.json(SGX_API, headers={"Origin": "https://www.sgx.com",
                                                                           "Referer": "https://www.sgx.com/"}),
               offline)
    uni = [u for u in load_universe({"Singapore"})]
    rows, stats = [], collections.Counter()
    for p in (d.get("data") or {}).get("prices") or []:
        if p.get("type") != "retailbonds":
            continue
        stats["records"] += 1
        who, cpn, mat, perp = parse_sgx_name(p.get("n"))
        if mat and not is_live(mat, as_of):
            stats["matured"] += 1
            continue
        key = next((k for k in SG_ISSUER if who.startswith(k)), None)
        pref = SG_ISSUER.get(key) if key else None
        ck = next((u["sym"] for u in uni if pref and (u["name"] or "").lower().startswith(pref.lower())), None)
        flags = ["retail"] + (["perpetual"] if perp else []) + (["convertible"] if "cb" in (p.get("n") or "") else [])
        rows.append(make_row(isin=None, local_code=f"SGX:{p.get('nc')}", issuer=key or who, issuer_key=f"SGX:{who}",
                             ck=ck, coupon=cpn, maturity=mat, ccy="SGD", amount=None, amount_ccy=None,
                             type="convertible" if "cb" in (p.get("n") or "") else "bond", flags=flags,
                             desc=p.get("n")))
    meta = {
        "source": "SGX securities service behind sgx.com (type retailbonds); wholesale SGX bonds are not listed there",
        "urls": [SGX_API], "generated": dt.datetime.now().isoformat(timespec="seconds"), "as_of": as_of,
        "licence": "SGX website terms of use; owner to confirm", "prices_published": "yes (ignored)",
        "join": "short-name prefix -> Cockpit Singapore company (hand table SG_ISSUER)",
        "notes": "Only ~15 retail bonds (Astrea PE ABS, Temasek, a few corporates). The thousands of SGX-listed "
                 "wholesale Reg S bonds have no public list (SGX bond pages are JS; no API found without a login). "
                 "No ISINs or amounts in this feed.",
        "stats": dict(stats),
    }
    return write_market("singapore", meta, rows, out_dir)


# ================================================================ CLI =============================================

MARKETS = {"taiwan": run_taiwan, "india": run_india, "china": run_china, "hongkong": run_hongkong,
           "japan": run_japan, "singapore": run_singapore}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("markets", nargs="+", help=f"{', '.join(MARKETS)} or all")
    ap.add_argument("--offline", action="store_true", help="use cached raw payloads only (no network)")
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD (default today)")
    ap.add_argument("--out-dir", default=str(OUT_DIR), help="where <market>.json is written (default "
                    "data/bond_sources; the weekly job uses data/bond_sources_staged)")
    a = ap.parse_args(argv)
    out_dir = Path(a.out_dir)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    names = list(MARKETS) if "all" in a.markets else a.markets
    http, failed = Http(), []
    for m in names:
        if m not in MARKETS:
            ap.error(f"unknown market {m}")
        log(f"== {m}")
        try:
            MARKETS[m](http, offline=a.offline, as_of=a.as_of, out_dir=out_dir)
        except Blocked as e:
            log(f"{m}: BLOCKED - {e} (stopped; recorded, not worked around)")
            failed.append(m)
        except Exception as e:
            log(f"{m}: FAILED - {type(e).__name__}: {e}")
            failed.append(m)
    log(f"requests per host: {dict(http.calls)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
