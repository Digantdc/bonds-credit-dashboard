#!/usr/bin/env python3
"""L4 probe (bond-coverage engagement, Phase 0): can an official LEI join list ALL of a company's bonds?

Path A (GLEIF):  equity ISIN -> issuer LEI -> group LEIs (Level 2 children) -> ISINs mapped to those LEIs
                 (GLEIF ISIN<->LEI) -> which are debt (classified by FIRDS CFI, TradingView bond scanner,
                 OpenFIGI, CUSIP issue-number heuristic).
Path B (FIRDS):  group LEIs -> every EU-traded debt instrument whose FIRDS record names one of those LEIs
                 as issuer (ESMA FIRDS register, Solr endpoint), with CFI, maturity, coupon, amount.

Probe only: public APIs, polite pacing, no bulk downloads. Writes (relative to bonds-dashboard/):
  state/bond_coverage/gleif_probe_cache.json    parsed API answers (resumable checkpoint)
  state/bond_coverage/gleif_probe_results.json  per-company metrics
  state/bond_coverage/gleif_probe.log           progress
Usage:  python3 probes/gleif_probe.py run      (long: run detached with nohup)
        python3 probes/gleif_probe.py report   (markdown tables from the results file)
"""
import json
import os
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "state", "bond_coverage")
COCKPIT = os.path.join(os.path.dirname(ROOT), "sp500-dashboard")
CACHE_F = os.path.join(OUT, "gleif_probe_cache.json")
RESULTS_F = os.path.join(OUT, "gleif_probe_results.json")
LOG_F = os.path.join(OUT, "gleif_probe.log")
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import tv_bonds  # noqa: E402  (shared TV transport; read-only use)

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # pragma: no cover
    CTX = ssl.create_default_context()

TODAY = time.strftime("%Y-%m-%d")
GLEIF = "https://api.gleif.org/api/v1"
FIRDS = "https://registers.esma.europa.eu/solr/esma_registers_firds/select"
FIGI = "https://api.openfigi.com/v3/mapping"
CHILD_CAP = 120          # children whose GLEIF ISIN list is fetched (finance-named first)
ISIN_PAGES = 10          # x200 ISINs per LEI from GLEIF
CLASSIFY_CAP = 3000      # GLEIF ISINs per company sent to FIRDS/TV classification
FIGI_SAMPLE = 30         # unclassified ISINs per company sent to OpenFIGI (optional source)
FIRDS_DOC_PAGES = 15     # x2000 venue-records per LEI chunk

TEST = [  # (Cockpit symbol, TV ticker); last five are the mid-caps chosen for this probe
    ("CRWV", "NASDAQ:CRWV"), ("F", "NYSE:F"), ("ORCL", "NYSE:ORCL"), ("AAPL", "NASDAQ:AAPL"),
    ("CCL", "NYSE:CCL"), ("CHTR", "NASDAQ:CHTR"), ("GOOG", "NASDAQ:GOOG"), ("BRK-B", "NYSE:BRK.B"),
    ("SIE.DE", "XETR:SIE"), ("BMW.DE", "XETR:BMW"), ("OR.PA", "EURONEXT:OR"), ("HSBA.L", "LSE:HSBA"),
    ("BATS.L", "LSE:BATS"), ("NESN.SW", "SIX:NESN"), ("VOLV-B.ST", "OMXSTO:VOLV_B"), ("SAN.MC", "BME:SAN"),
    ("7203.T", "TSE:7203"), ("6501.T", "TSE:6501"), ("9983.T", "TSE:9983"), ("601857.SS", "SSE:601857"),
    ("600519.SS", "SSE:600519"), ("300750.SZ", "SZSE:300750"), ("1398.HK", "HKEX:1398"), ("0005.HK", "HKEX:5"),
    ("HDFCBANK.NS", "NSE:HDFCBANK"), ("LT.NS", "NSE:LT"), ("2330.TW", "TWSE:2330"), ("005930.KS", "KRX:005930"),
    ("005380.KS", "KRX:005380"), ("D05.SI", "SGX:D05"), ("BHP.AX", "ASX:BHP"), ("CNQ.TO", "TSX:CNQ"),
    ("SHOP.TO", "TSX:SHOP"),
    ("CZR", "NASDAQ:CZR"), ("LUMN", "NASDAQ:LUMN"), ("TKA.DE", "XETR:TKA"), ("RNO.PA", "EURONEXT:RNO"),
    ("4005.T", "TSE:4005"),
]
ISO2 = {"United States": "US", "Germany": "DE", "France": "FR", "United Kingdom": "GB", "Switzerland": "CH",
        "Sweden": "SE", "Spain": "ES", "Japan": "JP", "China": "CN", "Hong Kong": "HK", "India": "IN",
        "Taiwan": "TW", "South Korea": "KR", "Singapore": "SG", "Australia": "AU", "Canada": "CA",
        "Netherlands": "NL"}
# other Cockpit lines of the same company (ADRs, A/H shares, dual listings): the comparison takes the best line
ALIASES = {"BRK-B": ["BRK-A"], "0005.HK": ["HSBA.L"], "HSBA.L": ["0005.HK"], "1398.HK": ["601398.SS"],
           "SAN.MC": ["SAN"], "CNQ.TO": ["CNQ"], "7203.T": ["TM"], "2330.TW": ["TSM"], "BATS.L": ["BTI"],
           "SHOP.TO": ["SHOP"], "601857.SS": ["0857.HK"], "GOOG": ["GOOGL"]}
FX_USD = {"USD": 1, "EUR": 1.15, "GBP": 1.33, "CHF": 1.22, "JPY": 0.0067, "CNY": 0.14, "CNH": 0.14, "HKD": 0.128,
          "SGD": 0.77, "AUD": 0.66, "CAD": 0.72, "SEK": 0.105, "NOK": 0.099, "DKK": 0.154, "INR": 0.012,
          "KRW": 0.00072, "TWD": 0.031, "PLN": 0.27, "MXN": 0.054, "HUF": 0.0029, "CZK": 0.046, "ZAR": 0.056,
          "NZD": 0.6, "BRL": 0.18, "TRY": 0.025, "THB": 0.03}
FIGI_CUSIP_SAMPLE = 10   # US/CA ISINs no classifier knew, per company, sent to OpenFIGI to see what they are
FIN_RE = re.compile(r"financ|capital|funding|treasury|credit|bank|issuer|notes|international|holding|"
                    r"\bb\.?v\.?\b|\bn\.?v\.?\b|\bplc\b|invest|receivables|trust", re.I)
BOND_CFI = ("DB", "DC", "DW", "DT", "DM")     # bonds, converts, with-warrants, MTNs, other debt
ABS_CFI = ("DA", "DG")                        # asset-backed / mortgage-backed (SPV issuers)
STRUCT_CFI = ("DS", "DE")                     # structured products (bank certificates)
FIGI_DEBT = {"Corp", "Govt", "Muni", "Mtge", "M-Mkt", "Pfd"}

_lock = threading.RLock()
CACHE = {}
_dirty = [0]


def log(msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(LOG_F, "a") as fh:
        fh.write(line + "\n")


def load_cache():
    global CACHE
    if os.path.exists(CACHE_F):
        with open(CACHE_F) as fh:
            CACHE = json.load(fh)
    for k in ("tv_eq", "lei", "children", "gisins", "firds_lei", "firds_isin", "tv_isin", "figi", "stats"):
        CACHE.setdefault(k, {})


def save_cache(force=False):
    with _lock:
        _dirty[0] += 1
        if not force and _dirty[0] % 20:
            return
        tmp = CACHE_F + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(CACHE, fh, separators=(",", ":"))
        os.replace(tmp, CACHE_F)


class Host:
    """Per-host pacing + counters (requests, errors, 429s, slowest call)."""
    def __init__(self, name, gap):
        self.name, self.gap, self.lock, self.last = name, gap, threading.Lock(), 0.0
        self.n = self.err = self.r429 = 0
        self.slowest = 0.0
        self.codes = {}

    def wait(self):
        with self.lock:
            w = self.last + self.gap - time.time()
            if w > 0:
                time.sleep(w)
            self.last = time.time()
            self.n += 1

    def stats(self):
        return {"requests": self.n, "errors": self.err, "http_429": self.r429, "slowest_s": round(self.slowest, 1),
                "gap_s": self.gap, "http_codes": self.codes}


HOSTS = {"gleif": Host("gleif", 1.1), "esma": Host("esma", 1.0), "figi": Host("figi", 2.6), "tv": Host("tv", 1.0)}


def http_json(host, url, data=None, headers=None, timeout=60):
    h = HOSTS[host]
    hdr = {"User-Agent": "Mozilla/5.0 (bond-coverage probe)", "Accept": "application/json"}
    hdr.update(headers or {})
    for attempt in range(4):
        h.wait()
        t0 = time.time()
        try:
            req = urllib.request.Request(url, data=data, headers=hdr, method="POST" if data else "GET")
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                out = json.load(r)
            h.slowest = max(h.slowest, time.time() - t0)
            return out
        except urllib.error.HTTPError as e:
            h.err += 1
            if e.code == 404:
                return None
            if e.code == 429:
                h.r429 += 1
                log(f"{host} 429 -> sleeping 65s")
                time.sleep(65)
            else:
                h.codes[e.code] = h.codes.get(e.code, 0) + 1
                log(f"{host} HTTP {e.code} after {time.time() - t0:.1f}s (attempt {attempt + 1}) {url[:120]}")
                time.sleep(5 * (attempt + 1))
        except Exception as e:  # timeouts, resets
            h.err += 1
            log(f"{host} {type(e).__name__}: {str(e)[:80]} (attempt {attempt + 1})")
            time.sleep(3 * (attempt + 1))
    return None


# ---------------------------------------------------------------- GLEIF
def gleif(path, params=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    return http_json("gleif", f"{GLEIF}/{path}{q}", headers={"Accept": "application/vnd.api+json"})


def _rec(x):
    e = x["attributes"]["entity"]
    return {"lei": x["id"], "name": e["legalName"]["name"], "status": e.get("status"),
            "country": (e.get("legalAddress") or {}).get("country"), "jur": e.get("jurisdiction")}


def _norm(s):
    s = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())
    s = re.sub(r"\b(class [a-z]|inc|incorporated|corp|corporation|co|company|ltd|limited|plc|ag|sa|se|nv|bv|ab|"
               r"spa|the|holdings?|group|registered|shares?|shs|kk|kabushiki kaisha)\b", " ", s)
    return " ".join(s.split())


def resolve_lei(sym, eq):
    """equity ISIN -> LEI: GLEIF ISIN map, then FIRDS equity record's issuer LEI, then GLEIF name search."""
    if sym in CACHE["lei"]:
        return CACHE["lei"][sym]
    out = {"lei": None, "method": None, "name": None}
    isin = eq.get("isin")
    if isin:
        d = gleif("lei-records", {"filter[isin]": isin, "page[size]": 10})
        recs = [_rec(x) for x in (d or {}).get("data", [])]
        if recs:
            recs.sort(key=lambda r: r["status"] != "ACTIVE")
            out.update(lei=recs[0]["lei"], method="gleif_isin", name=recs[0]["name"])
        if not out["lei"]:
            f = http_json("esma", FIRDS + "?" + urllib.parse.urlencode(
                {"q": f"isin:{isin}", "rows": 5, "wt": "json", "fl": "isin,lei,gnr_full_name"}))
            leis = [x.get("lei") for x in ((f or {}).get("response") or {}).get("docs", []) if x.get("lei")]
            if leis:
                lei = Counter(leis).most_common(1)[0][0]
                r = gleif(f"lei-records/{lei}")
                out.update(lei=lei, method="firds_isin", name=_rec(r["data"])["name"] if r else None)
    if not out["lei"] and eq.get("description"):
        name = re.sub(r"\s+(Class [A-Z]|Registered Shs.*|Ordinary Shares.*|Common Stock.*)$", "",
                      eq["description"]).strip()
        tgt = _norm(name)
        d = gleif("lei-records", {"filter[fulltext]": tgt or name, "page[size]": 25})
        cands = []
        for x in (d or {}).get("data", []):
            r = _rec(x)
            e = x["attributes"]["entity"]
            r["names"] = [r["name"]] + [o.get("name") for o in (e.get("otherNames") or []) +
                                        (e.get("transliteratedOtherNames") or [])]
            cands.append(r)
        iso = ISO2.get(eq.get("country"))

        def score(r):
            hit = any(_norm(n) == tgt for n in r["names"] if n)
            return (hit * 3 + (r["status"] == "ACTIVE") + (r["country"] == iso) * 2, -len(r["name"]))
        if cands:
            best = max(cands, key=score)
            if score(best)[0] >= 5:  # exact normalised name + home country
                out.update(lei=best["lei"], method="gleif_name", name=best["name"])
    with _lock:
        CACHE["lei"][sym] = out
    save_cache()
    return out


def children(lei):
    """Union of GLEIF Level-2 ultimate and direct children: {lei: [name, country]}."""
    if lei in CACHE["children"]:
        return CACHE["children"][lei]
    kids, totals = {}, {}
    for rel in ("ultimate-children", "direct-children"):
        page = 1
        while page <= 10:
            d = gleif(f"lei-records/{lei}/{rel}", {"page[size]": 200, "page[number]": page})
            if not d:
                break
            for x in d.get("data", []):
                r = _rec(x)
                kids[r["lei"]] = [r["name"], r["country"]]
            pg = d["meta"]["pagination"]
            totals[rel] = pg["total"]
            if page >= pg["lastPage"]:
                break
            page += 1
    out = {"kids": kids, "totals": totals}
    with _lock:
        CACHE["children"][lei] = out
    save_cache()
    return out


def gleif_isins(lei):
    if lei in CACHE["gisins"]:
        return CACHE["gisins"][lei]
    isins, total, page = [], 0, 1
    while page <= ISIN_PAGES:
        d = gleif(f"lei-records/{lei}/isins", {"page[size]": 200, "page[number]": page})
        if not d:
            break
        isins += [x["attributes"]["isin"] for x in d.get("data", [])]
        pg = d["meta"]["pagination"]
        total = pg["total"]
        if page >= pg["lastPage"]:
            break
        page += 1
    out = {"total": total, "isins": isins}
    with _lock:
        CACHE["gisins"][lei] = out
    save_cache()
    return out


# ---------------------------------------------------------------- ESMA FIRDS
def _firds_docs(q, fqs, fl, max_pages, sort=False):
    """Venue-records for a query. Unsorted first (Solr's 20 s gateway 504s on sorted big queries); if more
    than one page is needed, restart sorted so paging is stable."""
    docs, start = [], 0
    for _ in range(max_pages):
        params = [("q", q), ("rows", 2000), ("start", start), ("wt", "json"), ("fl", fl)]
        params += [("sort", "id asc")] if sort else []
        params += [("fq", f) for f in fqs]
        d = http_json("esma", FIRDS + "?" + urllib.parse.urlencode(params), timeout=90)
        if not d:
            return docs, False
        resp = d["response"]
        if not sort and resp["numFound"] > 2000:
            return _firds_docs(q, fqs, fl, max_pages, sort=True)
        docs += resp["docs"]
        start += 2000
        if start >= resp["numFound"]:
            return docs, True
    return docs, False


def _slim(x):
    return {"cfi": (x.get("gnr_cfi_code") or "").upper(), "mat": (x.get("bnd_maturity_date") or "")[:10],
            "cpn": x.get("bnd_fixed_rate"), "amt": x.get("bnd_nmnl_value_total"),
            "ccy": x.get("gnr_notional_curr_code"), "lei": x.get("lei"), "name": x.get("gnr_full_name")}


def firds_by_leis(leis):
    """Every debt instrument (CFI D*) whose FIRDS issuer LEI is in `leis`: {isin: slim}."""
    out, complete = {}, True
    leis = sorted(leis)
    for i in range(0, len(leis), 25):
        chunk = leis[i:i + 25]
        key = ",".join(chunk)
        if key not in CACHE["firds_lei"]:
            docs, ok = _firds_docs("lei:(" + " OR ".join(chunk) + ")",
                                   ["type_s:parent", "latest_received_flag:1", "gnr_cfi_code:d*"],
                                   "isin,lei,gnr_cfi_code,bnd_maturity_date,bnd_fixed_rate,bnd_nmnl_value_total,"
                                   "gnr_notional_curr_code,gnr_full_name", FIRDS_DOC_PAGES)
            res = {}
            for x in docs:
                res.setdefault(x["isin"], _slim(x))
            with _lock:
                CACHE["firds_lei"][key] = {"isins": res, "complete": ok, "docs": len(docs)}
            save_cache()
        c = CACHE["firds_lei"][key]
        out.update(c["isins"])
        complete &= c["complete"]
    return out, complete


def firds_by_isins(isins):
    todo = [i for i in isins if i not in CACHE["firds_isin"]]
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        docs, _ = _firds_docs("isin:(" + " OR ".join(chunk) + ")", ["latest_received_flag:1"],
                              "isin,lei,gnr_cfi_code,bnd_maturity_date,bnd_fixed_rate,bnd_nmnl_value_total,"
                              "gnr_notional_curr_code,gnr_full_name", 3)
        got = {}
        for x in docs:
            got.setdefault(x["isin"], _slim(x))
        with _lock:
            for s in chunk:
                CACHE["firds_isin"][s] = got.get(s)
        save_cache()
    return {i: CACHE["firds_isin"].get(i) for i in isins}


# ---------------------------------------------------------------- TradingView + OpenFIGI
def tv_by_isins(isins):
    todo = [i for i in isins if i not in CACHE["tv_isin"]]
    for i in range(0, len(todo), 500):
        chunk = todo[i:i + 500]
        HOSTS["tv"].wait()
        try:
            pl = tv_bonds.post(tv_bonds.BOND_URL, {"columns": ["isin", "maturity_date"],
                                                   "filter": [{"left": "isin", "operation": "in_range",
                                                               "right": chunk}], "range": [0, 20000]})
        except Exception as e:
            HOSTS["tv"].err += 1
            log(f"tv error {e}")
            continue
        hit = {r["d"][0] for r in pl.get("data", [])}
        with _lock:
            for s in chunk:
                CACHE["tv_isin"][s] = s in hit
        save_cache()
    return {i: CACHE["tv_isin"].get(i) for i in isins}


def figi(isins):
    todo = [i for i in isins if i not in CACHE["figi"]]
    for i in range(0, len(todo), 10):
        chunk = todo[i:i + 10]
        body = json.dumps([{"idType": "ID_ISIN", "idValue": s} for s in chunk]).encode()
        d = http_json("figi", FIGI, data=body, headers={"Content-Type": "application/json"})
        if not d:
            continue
        with _lock:
            for s, r in zip(chunk, d):
                rows = r.get("data") or []
                CACHE["figi"][s] = ([rows[0].get("marketSector"), rows[0].get("securityType"),
                                     rows[0].get("securityType2")] if rows else None)
        save_cache()
    return {i: CACHE["figi"].get(i) for i in isins}


def cusip_debt(isin):
    """US/CA ISINs embed a CUSIP; issue chars (CUSIP pos 7-8) with a letter = fixed income (heuristic)."""
    if isin[:2] not in ("US", "CA") or len(isin) != 12:
        return None
    iss = isin[8:10]
    return any(c.isalpha() for c in iss)


def cfi_class(cfi):
    if not cfi:
        return None
    if cfi[:2] in BOND_CFI:
        return "bond"
    if cfi[:2] in ABS_CFI:
        return "abs"
    if cfi[:2] in STRUCT_CFI:
        return "struct"
    if cfi[0] == "D":
        return "otherdebt"
    return "equity" if cfi[0] == "E" else "nondebt"


# ---------------------------------------------------------------- run
def cockpit_n(sym):
    if not hasattr(cockpit_n, "rows"):
        with open(os.path.join(COCKPIT, "web", "data", "company_bonds.json")) as fh:
            cockpit_n.rows = json.load(fh)["rows"]
    rows = cockpit_n.rows
    best = (None, None)
    for s in [sym] + ALIASES.get(sym, []):
        if s in rows and (rows[s].get("n") or 0) > (best[0] or 0):
            best = (rows[s].get("n"), s)
    return best


def region_of(sym):
    if not hasattr(region_of, "m"):
        with open(os.path.join(COCKPIT, "web", "data", "rotation.json")) as fh:
            region_of.m = {r["symbol"]: r.get("region") for r in json.load(fh)["rows"]}
    return region_of.m.get(sym)


def run():
    os.makedirs(OUT, exist_ok=True)
    load_cache()
    t0 = time.time()
    log(f"start: {len(TEST)} companies")
    # 1. equity ISINs (TradingView global scanner, one call)
    if len(CACHE["tv_eq"]) < len(TEST):
        pl = tv_bonds.post(tv_bonds.GLOBAL_URL, {"symbols": {"tickers": [t for _, t in TEST]},
                                                 "columns": ["name", "isin", "description", "country"]})
        for r in pl.get("data", []):
            CACHE["tv_eq"][r["s"]] = dict(zip(["name", "isin", "description", "country"], r["d"]))
        save_cache(force=True)
    # 2. LEI + children
    for sym, tv in TEST:
        eq = CACHE["tv_eq"].get(tv, {})
        r = resolve_lei(sym, eq)
        if r["lei"]:
            k = children(r["lei"])
            log(f"{sym}: eq={eq.get('isin')} lei={r['lei']} via {r['method']} kids={len(k['kids'])} {k['totals']}")
        else:
            log(f"{sym}: eq={eq.get('isin')} NO LEI")
    save_cache(force=True)

    # 3. two lanes in parallel: GLEIF ISIN lists (slow, 55/min) and FIRDS-by-LEI (EU-traded debt)
    def lane_gleif():
        for sym, _ in TEST:
            r = CACHE["lei"][sym]
            if not r["lei"]:
                continue
            kids = CACHE["children"][r["lei"]]["kids"]
            order = sorted(kids, key=lambda l: (not FIN_RE.search(kids[l][0] or ""), kids[l][0] or ""))
            for lei in [r["lei"]] + order[:CHILD_CAP]:
                gleif_isins(lei)
            log(f"gleif isins done {sym}")

    def lane_firds():
        for sym, _ in TEST:
            r = CACHE["lei"][sym]
            if not r["lei"]:
                continue
            leis = [r["lei"]] + list(CACHE["children"][r["lei"]]["kids"])
            got, ok = firds_by_leis(leis)
            log(f"firds-by-lei done {sym}: {len(got)} debt isins complete={ok}")

    with ThreadPoolExecutor(2) as ex:
        for f in [ex.submit(lane_gleif), ex.submit(lane_firds)]:
            f.result()
    save_cache(force=True)

    # 4. classify GLEIF-mapped ISINs: FIRDS CFI + TV presence in parallel, then OpenFIGI sample
    def group_isins(sym):
        r = CACHE["lei"][sym]
        if not r["lei"]:
            return [], []
        kids = CACHE["children"][r["lei"]]["kids"]
        own = CACHE["gisins"].get(r["lei"], {}).get("isins", [])
        kid = [i for l in kids if l in CACHE["gisins"] for i in CACHE["gisins"][l]["isins"]]
        return own, kid

    def lane_classify_firds():
        for sym, _ in TEST:
            own, kid = group_isins(sym)
            firds_by_isins(list(dict.fromkeys(own + kid))[:CLASSIFY_CAP])
            log(f"firds classify done {sym}")

    def lane_classify_tv():
        for sym, _ in TEST:
            own, kid = group_isins(sym)
            r = CACHE["lei"][sym]
            fl = []
            if r["lei"]:
                leis = [r["lei"]] + list(CACHE["children"][r["lei"]]["kids"])
                fl = list(firds_by_leis(leis)[0])
            tv_by_isins(list(dict.fromkeys(own + kid + fl)))
        log("tv classify done")

    with ThreadPoolExecutor(2) as ex:
        for f in [ex.submit(lane_classify_firds), ex.submit(lane_classify_tv)]:
            f.result()
    for sym, _ in TEST:
        own, kid = group_isins(sym)
        g = list(dict.fromkeys(own + kid))[:CLASSIFY_CAP]
        unk = [i for i in g if not CACHE["firds_isin"].get(i) and not CACHE["tv_isin"].get(i)]
        figi(unk[:FIGI_SAMPLE])
    for sym, _ in TEST:  # what are the US/CA fixed-income-looking ISINs nobody classified?
        own, kid = group_isins(sym)
        g = list(dict.fromkeys(own + kid))[:CLASSIFY_CAP]
        q = [i for i in g if cusip_debt(i) and not CACHE["firds_isin"].get(i) and not CACHE["tv_isin"].get(i)]
        figi(q[:: max(1, len(q) // FIGI_CUSIP_SAMPLE)][:FIGI_CUSIP_SAMPLE])
    log("figi sample done")
    save_cache(force=True)

    results = [metrics(sym, tv) for sym, tv in TEST]
    CACHE["stats"] = {k: h.stats() for k, h in HOSTS.items()}
    save_cache(force=True)
    with open(RESULTS_F + ".tmp", "w") as fh:
        json.dump({"as_of": TODAY, "runtime_min": round((time.time() - t0) / 60, 1),
                   "hosts": CACHE["stats"], "caps": {"CHILD_CAP": CHILD_CAP, "ISIN_PAGES": ISIN_PAGES,
                                                     "CLASSIFY_CAP": CLASSIFY_CAP, "FIGI_SAMPLE": FIGI_SAMPLE},
                   "rows": results}, fh, indent=1)
    os.replace(RESULTS_F + ".tmp", RESULTS_F)
    log(f"done in {(time.time() - t0) / 60:.1f} min; hosts {CACHE['stats']}")


def live(s):
    return (not s.get("mat")) or s["mat"] >= TODAY


def metrics(sym, tv):
    eq = CACHE["tv_eq"].get(tv, {})
    r = CACHE["lei"].get(sym, {})
    n_ck, ck_key = cockpit_n(sym)
    row = {"sym": sym, "region": region_of(sym), "eq_isin": eq.get("isin"), "lei": r.get("lei"),
           "lei_method": r.get("method"), "lei_name": r.get("name"), "cockpit_n": n_ck, "cockpit_key": ck_key}
    if not r.get("lei"):
        return row
    ch = CACHE["children"][r["lei"]]
    kids = ch["kids"]
    queried = [l for l in kids if l in CACHE["gisins"]]
    own = CACHE["gisins"].get(r["lei"], {"isins": [], "total": 0})
    g_own = own["isins"]
    g_kid = [i for l in queried for i in CACHE["gisins"][l]["isins"]]
    g = list(dict.fromkeys(g_own + g_kid))
    trunc_isins = sum(max(0, CACHE["gisins"][l]["total"] - len(CACHE["gisins"][l]["isins"]))
                      for l in [r["lei"]] + queried)
    cls = {}
    by = Counter()
    for i in g:
        f = CACHE["firds_isin"].get(i)
        t = CACHE["tv_isin"].get(i)
        fg = CACHE["figi"].get(i)
        c = None
        if f:
            c = cfi_class(f["cfi"])
            by["firds"] += 1
        if t:
            c = c if c in ("bond", "abs", "struct", "otherdebt") else "bond"
            by["tv"] += 1
        if c is None and fg:
            c = "bond" if fg[0] in FIGI_DEBT else "equity" if fg[0] == "Equity" else "nondebt"
            by["figi"] += 1
        if c is None and cusip_debt(i) is not None:
            c = "bond?" if cusip_debt(i) else "equity?"
            by["cusip_heur"] += 1
        cls[i] = c or "unknown"
    cnt = Counter(cls.values())
    g_debt = [i for i, c in cls.items() if c in ("bond", "bond?")]
    g_debt_live = [i for i in g_debt if (CACHE["firds_isin"].get(i) and live(CACHE["firds_isin"][i]))
                   or CACHE["tv_isin"].get(i)]
    fl, fl_ok = firds_by_leis([r["lei"]] + list(kids))
    f_cls = {i: cfi_class(s["cfi"]) for i, s in fl.items()}
    f_bond = [i for i, c in f_cls.items() if c == "bond"]
    f_bond_live = [i for i in f_bond if live(fl[i])]
    f_own_live = [i for i in f_bond_live if fl[i]["lei"] == r["lei"]]
    f_struct_live = [i for i, c in f_cls.items() if c == "struct" and live(fl[i])]
    f_abs_live = [i for i, c in f_cls.items() if c == "abs" and live(fl[i])]
    union = set(g_debt_live) | set(f_bond_live)
    tv_has = sum(1 for i in union if CACHE["tv_isin"].get(i))
    covered = {r["lei"]} | set(queried)
    known = {i for i in f_bond_live if fl[i]["lei"] in covered} | {i for i in g if CACHE["tv_isin"].get(i)}
    g_set = set(g)

    def usd(x):
        try:
            return float(x["amt"] or 0) * FX_USD.get(x.get("ccy") or "", 0)
        except (TypeError, ValueError):
            return 0
    bench = [i for i in f_bond_live if usd(fl[i]) >= 1e8]
    q = [i for i in g if cls.get(i) == "bond?"]
    fig = Counter((CACHE["figi"].get(i) or [None, "not in OpenFIGI"])[1] for i in q if i in CACHE["figi"])
    row.update({"g_recall_known": f"{len(known & g_set)}/{len(known)}",
                "f_bench_live": len(bench), "cusip_unclassified": len(q), "cusip_sample_figi": dict(fig)})
    kid_rank = sorted(((len(CACHE["gisins"][l]["isins"]), kids[l][0]) for l in queried), reverse=True)[:4]
    issuers = Counter("(parent)" if fl[i]["lei"] == r["lei"] else (kids.get(fl[i]["lei"]) or ["?"])[0]
                      for i in f_bond_live)
    row.update({
        "kids_total": len(kids), "kids_reported": ch["totals"], "kids_isin_queried": len(queried),
        "g_own": len(g_own), "g_own_total": own["total"], "g_kids": len(set(g_kid)), "g_total": len(g),
        "g_truncated_isins": trunc_isins, "g_class": dict(cnt), "g_classified_by": dict(by),
        "g_debt": len(g_debt), "g_debt_live": len(g_debt_live),
        "g_debt_prefix": dict(Counter(i[:2] for i in g_debt).most_common(6)),
        "f_bond": len(f_bond), "f_bond_live": len(f_bond_live), "f_own_live": len(f_own_live),
        "f_struct_live": len(f_struct_live), "f_abs_live": len(f_abs_live), "f_complete": fl_ok,
        "f_bond_prefix": dict(Counter(i[:2] for i in f_bond_live).most_common(6)),
        "f_top_issuers": dict(issuers.most_common(4)),
        "union_live": len(union), "union_in_tv": tv_has,
        "g_only_live": len(set(g_debt_live) - set(f_bond_live)), "f_only_live": len(set(f_bond_live) - set(g_debt)),
        "top_kids_by_isins": kid_rank,
    })
    return row


def report():
    with open(RESULTS_F) as fh:
        res = json.load(fh)
    rows = res["rows"]
    print("| Sym | Mkt | LEI via | Kids (queried) | GLEIF ISINs own+kids | US/CA unclassified | GLEIF live bonds |"
          " GLEIF recall of known live | FIRDS live bonds (own) | FIRDS >=$100M | Union live | in TV | Cockpit n (line) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        if not r.get("lei"):
            print(f"| {r['sym']} | {r['region']} | none | - | - | - | - | - | - | - | - | - | "
                  f"{r['cockpit_n'] or 0} |")
            continue
        ck = f"{r['cockpit_n'] or 0}" + (f" ({r['cockpit_key']})" if r.get("cockpit_key") not in (None, r["sym"]) else "")
        tr = "+" if r["g_truncated_isins"] or r["kids_isin_queried"] < r["kids_total"] else ""
        fc = "" if r["f_complete"] else "+"
        print(f"| {r['sym']} | {r['region']} | {r['lei_method']} | {r['kids_total']} ({r['kids_isin_queried']}) | "
              f"{r['g_own']}+{r['g_kids']}{tr} | {r['cusip_unclassified']} | {r['g_debt_live']} | "
              f"{r['g_recall_known']} | {r['f_bond_live']}{fc} ({r['f_own_live']}) | {r['f_bench_live']} | "
              f"{r['union_live']} | {r['union_in_tv']} | {ck} |")
    agg = {}
    for r in rows:
        a = agg.setdefault(r["region"] or "?", Counter())
        a["n"] += 1
        a["lei"] += bool(r.get("lei"))
        for k in ("g_total", "g_debt_live", "f_bond_live", "f_bench_live", "union_live", "union_in_tv"):
            a[k] += r.get(k) or 0
        a["ck"] += r.get("cockpit_n") or 0
        a["with_g_debt"] += bool(r.get("g_debt_live"))
        a["with_f"] += bool(r.get("f_bond_live"))
    print("\n| Market | Cos | LEI found | GLEIF ISINs | cos w/ GLEIF live bonds | GLEIF live bonds | cos w/ FIRDS |"
          " FIRDS live bonds | FIRDS >=$100M | Union live | in TV | Cockpit n |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for k, a in sorted(agg.items()):
        print(f"| {k} | {a['n']} | {a['lei']} | {a['g_total']} | {a['with_g_debt']} | {a['g_debt_live']} | "
              f"{a['with_f']} | {a['f_bond_live']} | {a['f_bench_live']} | {a['union_live']} | {a['union_in_tv']} | "
              f"{a['ck']} |")
    print("\nhosts:", json.dumps(res["hosts"]), "runtime_min:", res["runtime_min"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "run":
        run()
    elif cmd == "report":
        report()
    else:
        print(__doc__)
