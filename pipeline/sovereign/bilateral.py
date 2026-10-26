#!/usr/bin/env python3
"""bilateral.py — who owns whom: country-to-country holdings of government debt -> web/data/sovereign/bilateral.json.

    python3 pipeline/sovereign/bilateral.py [--offline]

Three layers, each an edge {holder, issuer, usd_bn, period, source, instrument, sector, hist}:
  1 US Treasuries  TIC SLT Table 3, every holder country, monthly ($ millions -> $bn); custodial centres flagged.
  2 Everything else  IMF Portfolio Investment Positions by counterpart economy (PIP, the CPIS successor) via SDMX 2.1:
                   end-year holdings of DEBT SECURITIES issued by residents of the counterpart economy.  PIP has no
                   issuer-sector split (COUNTERPART_SECTOR is only S1, total economy), so these are ALL debt securities
                   — government + banks + companies — and they exclude official reserve assets (central-bank reserves
                   are reported separately), so reserve-manager holders (China, Gulf, Japan's MoF) are understated.
                   Two pulls: the 22 core markets as holders (all issuers) and every reporter as holder of the core
                   issuers + a few large EM/euro issuers.
  3 Official loans  World Bank International Debt Statistics, bilateral public & publicly-guaranteed debt by creditor
                   country (DT.DOD.BLAT.CD): all creditors of the large EM debtors, and China as creditor to every
                   reporting debtor.
holders_of / holdings_by: top-15 lists per country; a pair's securities (PIP) and loans (IDS) amounts are added and both
instruments listed; for the issuer USA only TIC Treasuries are used (PIP's US line mixes in agencies and companies).
12-month change where two periods exist (TIC: 12 months; PIP / IDS: one year-end to the next).
Horizons (HORIZONS: 12m, 3y, 5y, 10y, 20y): every edge carries `hist` {horizon: [period, $bn]} for the same month (TIC)
or year-end (PIP, IDS) N years before its latest period — TIC from Table 3 (2020 on), else the Major Foreign Holders
history file mfhhis01 (only countries it lists separately); PIP and IDS before 2023 from 30-day history pulls.
List rows also carry share_pct and hist {horizon: [period, $bn, share %]}: holding ÷ the issuer's debt at that date
(USA: FiscalData total public debt outstanding at the month end; others: IMF gross general government debt, debt.json).
"""
import argparse
import os
import re
import sys

try:
    from . import common as C
    from . import holders_common as H
    from . import holders as HO
except ImportError:  # run as a script: pipeline/sovereign is sys.path[0]
    import common as C
    import holders_common as H
    import holders as HO

OUT = os.path.join(C.OUT_DIR, "bilateral.json")
DEBT_JSON = os.path.join(C.OUT_DIR, "debt.json")
TIC3_URL = "https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table3.txt"
TICHIS_URL = HO.TICHIS_URL           # same cache name + TTL as holders.py, so it is pulled at most once a week
PENNY_URL = HO.PENNY_URL             # FiscalData debt_to_penny from 2011-12 (holders.py pulls it daily)
PENNY_OLD_URL = (f"{HO.FD}/v2/accounting/od/debt_to_penny?fields=record_date,tot_pub_debt_out_amt"
                 "&filter=record_date:gte:2004-01-01,record_date:lt:2011-12-01&sort=record_date&page%5Bsize%5D=10000")
CORE = [c["iso3"] for c in C.CORE]
EXTRA_ISSUERS = ["AUT", "BEL", "IRL", "PRT", "GRC", "BRA", "MEX", "IDN", "ZAF", "TUR", "NZL", "ISR", "SAU", "ARE",
                 "CHL", "COL", "PER", "PHL", "THA", "MYS", "HUN", "CZE", "ROU"]
HORIZONS = {"12m": 1, "3y": 3, "5y": 5, "10y": 10, "20y": 20}      # years back
PIP = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,PIP,5.0.0/"
PIP_START = "2023"
PIP_HIST_START, PIP_HIST_END = "2005", str(int(PIP_START) - 1)    # history pull: every year-end before the daily one
PIP_HOLDERS_KEY = PIP + "+".join(CORE) + ".A.P_F3_P_USD.S1.S1..A"
PIP_ISSUERS_KEY = PIP + ".A.P_F3_P_USD.S1.S1." + "+".join(CORE + EXTRA_ISSUERS) + ".A"
PIP_HOLDERS_URL = PIP_HOLDERS_KEY + f"?startPeriod={PIP_START}"
PIP_ISSUERS_URL = PIP_ISSUERS_KEY + f"?startPeriod={PIP_START}"
PIP_HOLDERS_HIST_URL = PIP_HOLDERS_KEY + f"?startPeriod={PIP_HIST_START}&endPeriod={PIP_HIST_END}"
PIP_ISSUERS_HIST_URL = PIP_ISSUERS_KEY + f"?startPeriod={PIP_HIST_START}&endPeriod={PIP_HIST_END}"
IDS_DEBTORS = ["IND", "CHN", "IDN", "BRA", "MEX", "TUR", "ZAF", "PAK", "EGY", "ARG", "NGA", "KEN", "LKA", "BGD",
               "VNM", "PHL", "UKR", "ETH", "GHA", "ZMB", "AGO", "COL", "PER", "THA", "MYS"]
IDS = "https://api.worldbank.org/v2/sources/6/country/{c}/series/DT.DOD.BLAT.CD/counterpart-area/{k}/time/{t}" \
      "?format=json&per_page=20000"
IDS_YEARS = "YR2023;YR2024"


def _ids_hist_years(daily=IDS_YEARS):
    """The years every horizon needs from the latest IDS year and the next one, less the daily pull's years."""
    have = {int(y[2:]) for y in daily.split(";")}
    last = max(have)
    need = {last + d - n for n in HORIZONS.values() for d in (0, 1)} - have
    return ";".join(f"YR{y}" for y in sorted(need))


IDS_HIST_YEARS = _ids_hist_years()   # YR2004;YR2005;YR2014;YR2015;YR2019;YR2020;YR2021;YR2022
IDS_DEBTORS_URL = IDS.format(c=";".join(IDS_DEBTORS), k="all", t=IDS_YEARS)
IDS_CHINA_URL = IDS.format(c="all", k="730", t=IDS_YEARS)
IDS_DEBTORS_HIST_URL = IDS.format(c=";".join(IDS_DEBTORS), k="all", t=IDS_HIST_YEARS)
IDS_CHINA_HIST_URL = IDS.format(c="all", k="730", t=IDS_HIST_YEARS)
HIST_TTL = 30              # days: annual history changes only at revisions
TOP = 15
MIN_EDGE = 0.05            # $bn: below this a pair is dust (dropped everywhere)
MIN_EDGE_OUT = 1.0         # $bn: securities pairs smaller than this feed the top-15 lists but are not written as edges
MIN_LIST = 2.0             # $bn: a country gets a holders_of / holdings_by list when its rows add to at least this
SRC_KEY = {"us_tic": "tic", "imf_pip": "pip", "wb_ids": "ids"}


def _r(x, nd=1):
    return C.clean(x, nd)


def _valid(code, maps):
    return bool(code) and re.fullmatch(r"[A-Z]{3}", code) and (code in maps.get("iso3_to_iso2", {}) or code == "TWN")


def horizon_periods(period):
    """{horizon: the same period N years back} for a 'YYYY-MM' latest period."""
    return {h: H.period_back(period, n) for h, n in HORIZONS.items()} if period else {}


# ============================================================================================ layer builders
def tic_history(his_text, min_period=None):
    """mfhhis01 (Major Foreign Holders history) -> {"YYYY-MM": {iso3: $bn}} for the countries it lists separately."""
    out = {}
    for per, row in H.parse_mfh(his_text, min_period=min_period).items():
        for label, v in row.items():
            iso = H.TIC_ISO3.get(label)
            if iso and label not in H.TIC_AGGREGATES and v is not None:
                out.setdefault(per, {}).setdefault(iso, v)
    return out


def tic_edges(tic3_text, his_text=None):
    """TIC SLT Table 3 -> (edges at the latest month, {pair: value 12 months earlier}, as_of).  Each edge's hist takes
    Table 3 at the same month N years back, else the history file mfhhis01 (his_text) for that country."""
    vals, _ = H.parse_tic_table3(tic3_text)
    gt = vals.get("Grand Total") or {}
    if not gt:
        return [], {}, None
    as_of = max(gt)
    ago = H.period_back(as_of)
    backs = horizon_periods(as_of)
    his = tic_history(his_text, min(backs.values())) if his_text else {}

    def hist(ser, iso):
        out = {}
        for h, per in backs.items():
            v = ser.get(per)
            if v is None:
                v = (his.get(per) or {}).get(iso)
            if v is not None:
                out[h] = [per, _r(v, 2)]
        return out

    edges, prev = [], {}
    for name, ser in vals.items():
        iso = H.TIC_ISO3.get(name)
        if not iso or name in H.TIC_AGGREGATES or as_of not in ser or ser[as_of] < MIN_EDGE:
            continue
        edges.append({"holder": iso, "issuer": "USA", "usd_bn": _r(ser[as_of], 2), "period": as_of,
                      "source": "us_tic", "instrument": "treasuries", "sector": "all_holders",
                      "custodial": iso in H.CUSTODIAL, "hist": hist(ser, iso)})
        if ser.get(ago):
            prev[(iso, "USA", "treasuries")] = ser[ago]
    iro = vals.get(H.TIC_IRO) or {}
    if as_of in iro:
        edges.append({"holder": "IRO", "issuer": "USA", "usd_bn": _r(iro[as_of], 2), "period": as_of,
                      "source": "us_tic", "instrument": "treasuries", "sector": "international_orgs",
                      "custodial": False, "hist": hist(iro, "IRO")})
        if iro.get(ago):
            prev[("IRO", "USA", "treasuries")] = iro[ago]
    return edges, prev, as_of


def _year_hist(s, hs, year):
    """{horizon: ["YYYY-12", $bn]} from a pair's daily {year: $bn} (s) and history {year: $bn} (hs)."""
    out = {}
    for h, n in HORIZONS.items():
        y = str(int(year) - n)
        v = s.get(y, hs.get(y))
        if v is not None:
            out[h] = [f"{y}-12", _r(v, 2)]
    return out


def _pip_vals(xml_texts, maps):
    vals = {}
    for txt in xml_texts or []:
        if not txt:
            continue
        for attrs, obs in H.sdmx_series(txt):
            if (attrs.get("ACCOUNTING_ENTRY") != "A" or attrs.get("INDICATOR") != "P_F3_P_USD"
                    or attrs.get("SECTOR") != "S1" or attrs.get("FREQUENCY") != "A"):
                continue
            h, i = attrs.get("COUNTRY"), attrs.get("COUNTERPART_COUNTRY")
            if h == i or not (_valid(h, maps) and _valid(i, maps)):
                continue
            for per, v in obs:
                vals.setdefault((h, i), {})[per] = v / 1e9
    return vals


def pip_edges(xml_texts, maps, hist_texts=None):
    """PIP StructureSpecificData pulls -> (edges at the latest common year-end, {pair: previous year-end}, year).
    hist_texts (the 2005-2022 history pulls) only feed each edge's hist, never the choice of the latest year."""
    vals = _pip_vals(xml_texts, maps)
    if not vals:
        return [], {}, None
    hvals = _pip_vals(hist_texts, maps)
    years = sorted({p for s in vals.values() for p in s})
    # the latest year-end reported by enough holders (a year with a handful of early reporters is not used)
    cnt = {y: sum(1 for s in vals.values() if y in s) for y in years}
    year = max((y for y in years if cnt[y] >= 0.6 * max(cnt.values())), default=years[-1])
    prev_y = str(int(year) - 1)
    edges, prev = [], {}
    for (h, i), s in vals.items():
        v = s.get(year)
        if v is None or v < MIN_EDGE:
            continue
        edges.append({"holder": h, "issuer": i, "usd_bn": _r(v, 2), "period": f"{year}-12", "source": "imf_pip",
                      "instrument": "debt_securities_all_issuers", "sector": "all_holders",
                      "custodial": h in H.CUSTODIAL, "hist": _year_hist(s, hvals.get((h, i)) or {}, year)})
        if s.get(prev_y):
            prev[(h, i, "debt_securities_all_issuers")] = s[prev_y]
    return edges, prev, year


def _ids_vals(pages, maps):
    vals = {}
    for j in pages or []:
        for r in H.wb_rows(j):
            debtor = r["country"][0]
            cp = r.get("counterpart") or (None, None)
            cred = H.ids_creditor_iso3(cp[0], cp[1], maps)
            if not cred or cred == debtor or not _valid(debtor, maps):
                continue
            m = re.fullmatch(r"YR(\d{4})", r["time"] or "")
            if m:
                vals.setdefault((cred, debtor), {})[m.group(1)] = r["value"] / 1e9
    return vals


def ids_edges(pages, maps, hist_pages=None):
    """World Bank IDS bilateral PPG debt by creditor -> (edges, {pair: previous year}, year).  hist_pages (the history
    years pull) only feed each edge's hist."""
    vals = _ids_vals(pages, maps)
    if not vals:
        return [], {}, None
    hvals = _ids_vals(hist_pages, maps)
    year = max(p for s in vals.values() for p in s)
    prev_y = str(int(year) - 1)
    edges, prev = [], {}
    for (h, i), s in vals.items():
        v = s.get(year)
        if v is None or v < MIN_EDGE:
            continue
        edges.append({"holder": h, "issuer": i, "usd_bn": _r(v, 2), "period": f"{year}-12", "source": "wb_ids",
                      "instrument": "loans_bilateral", "sector": "official_creditor", "custodial": False,
                      "hist": _year_hist(s, hvals.get((h, i)) or {}, year)})
        if s.get(prev_y):
            prev[(h, i, "loans_bilateral")] = s[prev_y]
    return edges, prev, year


# ============================================================================================ issuer debt (shares)
class IssuerDebt:
    """The issuer's debt in $bn at a period, the denominator of share_pct.  USA: FiscalData total public debt
    outstanding (incl. intragovernmental) — the last daily value on or before the month end; any other issuer: IMF
    gross general government debt for the period's year from debt.json (countries[iso3].series.debt_usd_bn)."""

    def __init__(self, penny_rows=None, countries=None):
        rows = {r["record_date"]: r for r in (penny_rows or []) if r.get("record_date") and r.get("tot_pub_debt_out_amt")}
        self.penny = [rows[d] for d in sorted(rows)]
        self.countries = countries or {}
        self._memo = {}

    def at(self, issuer, period):
        if not issuer or not period:
            return None
        k = (issuer, period)
        if k not in self._memo:
            self._memo[k] = self._at(issuer, period)
        return self._memo[k]

    def _at(self, issuer, period):
        if issuer == "USA":
            p = HO._last_on_or_before(self.penny, "record_date", H.period_end(period[:7]), max_gap=7)
            return float(p["tot_pub_debt_out_amt"]) / 1e9 if p else None
        s = ((self.countries.get(issuer) or {}).get("series") or {}).get("debt_usd_bn") or {}
        v = s.get(period[:4])
        return float(v) if v else None


def _share(v, d):
    return _r(v / d * 100, 2) if (v is not None and d) else None


# ============================================================================================ lists
def top_lists(edges, prev, names, debt_at=None):
    """holders_of[issuer] / holdings_by[holder]: one row per pair (PIP + IDS amounts added; issuer USA = TIC only).
    A pair's horizon exists only when every instrument part has it (amounts added, period = the latest part's);
    debt_at(issuer, period) -> $bn gives share_pct (None without it)."""
    pairs = {}
    for e in edges:
        if e["issuer"] == "USA" and e["source"] != "us_tic":
            continue                                   # PIP's US line is not Treasuries-only
        k = (e["holder"], e["issuer"])
        p = pairs.setdefault(k, {"usd_bn": 0.0, "prev": 0.0, "prev_ok": True, "instruments": [], "periods": [],
                                 "custodial": e.get("custodial", False), "hist": None})
        p["usd_bn"] += e["usd_bn"]
        pv = prev.get((e["holder"], e["issuer"], e["instrument"]))
        if pv is None:
            p["prev_ok"] = False
        else:
            p["prev"] += pv
        eh = e.get("hist") or {}
        if p["hist"] is None:
            p["hist"] = {h: list(x) for h, x in eh.items()}
        else:
            p["hist"] = {h: [max(x[0], eh[h][0]), x[1] + eh[h][1]] for h, x in p["hist"].items() if h in eh}
        p["instruments"].append(e["instrument"])
        p["periods"].append(e["period"])
    debt_at = debt_at or (lambda iss, per: None)

    def row(other_key, other, issuer, p):
        d12 = _r((p["usd_bn"] / p["prev"] - 1) * 100, 1) if p["prev_ok"] and p["prev"] > 0 else None
        per = max(p["periods"])
        hist = {h: [x[0], _r(x[1], 2), _share(x[1], debt_at(issuer, x[0]))]
                for h, x in sorted((p["hist"] or {}).items(), key=lambda kv: HORIZONS.get(kv[0], 99))}
        return {other_key: other, "name": names.get(other, other), "usd_bn": _r(p["usd_bn"], 1), "d12m_pct": d12,
                "share_pct": _share(p["usd_bn"], debt_at(issuer, per)), "hist": hist,
                "instruments": sorted(set(p["instruments"])), "period": per,
                "custodial": p["custodial"] if other_key == "holder" else False}

    holders_of, holdings_by = {}, {}
    for (h, i), p in pairs.items():
        holders_of.setdefault(i, []).append(row("holder", h, i, p))
        holdings_by.setdefault(h, []).append(row("issuer", i, i, p))
    srt = lambda L: sorted(L, key=lambda x: -(x["usd_bn"] or 0))[:TOP]
    keep = lambda d: {k: srt(v) for k, v in d.items() if sum(x["usd_bn"] or 0 for x in v) >= MIN_LIST}
    return keep(holders_of), keep(holdings_by)


# ============================================================================================ fetch / build / run
def wb_all_pages(url, name, ttl_days):
    """Every page of a World Bank 'sources' query: page 1 cached as <name>, page k as <name>_p<k>."""
    first = H.get(f"{url}&page=1", name, ttl_days=ttl_days)
    pages = [first]
    n = int(first.get("pages") or 1) if isinstance(first, dict) else 1
    for k in range(2, n + 1):
        pages.append(H.get(f"{url}&page={k}", f"{name}_p{k}", ttl_days=ttl_days))
    return pages


def fetch_all():
    got, errs = {}, {}

    def grab(key, fn):
        try:
            got[key] = fn()
        except Exception as e:  # noqa: BLE001
            errs[key] = f"{type(e).__name__}: {e}"[:200]
            H.mark_failed(key, errs[key]) if key not in H.status() else None

    grab("tic3", lambda: H.get(TIC3_URL, "tic_slt_table3", ttl_days=1, fmt="text"))
    grab("pip_holders", lambda: H.get(PIP_HOLDERS_URL, "imf_pip_core_holders", ttl_days=7, fmt="text"))
    grab("pip_issuers", lambda: H.get(PIP_ISSUERS_URL, "imf_pip_core_issuers", ttl_days=7, fmt="text"))
    grab("ids_debtors", lambda: H.get(IDS_DEBTORS_URL, "wb_ids_bilateral_debtors", ttl_days=7))
    grab("ids_china", lambda: H.get(IDS_CHINA_URL, "wb_ids_bilateral_china", ttl_days=7))
    # history for the 3y-20y horizons and the share denominators (all cached; the daily pulls above are unchanged)
    grab("tichis", lambda: H.get(TICHIS_URL, "tic_mfhhis01", ttl_days=7, fmt="text"))
    grab("penny", lambda: H.get(PENNY_URL, "fd_debt_to_penny_hist", ttl_days=7))
    grab("penny_old", lambda: H.get(PENNY_OLD_URL, "fd_debt_to_penny_pre2012", ttl_days=HIST_TTL))
    grab("pip_holders_hist", lambda: H.get(PIP_HOLDERS_HIST_URL, "imf_pip_core_holders_hist", ttl_days=HIST_TTL,
                                           fmt="text"))
    grab("pip_issuers_hist", lambda: H.get(PIP_ISSUERS_HIST_URL, "imf_pip_core_issuers_hist", ttl_days=HIST_TTL,
                                           fmt="text"))
    grab("ids_debtors_hist", lambda: wb_all_pages(IDS_DEBTORS_HIST_URL, "wb_ids_bilateral_debtors_hist", HIST_TTL))
    grab("ids_china_hist", lambda: wb_all_pages(IDS_CHINA_HIST_URL, "wb_ids_bilateral_china_hist", HIST_TTL))
    return got, errs


SOURCES = [
    ("US Treasury TIC — SLT Table 3 (Treasuries held by foreign residents)", TIC3_URL, "treasury", "tic_slt_table3"),
    ("IMF — Portfolio Investment Positions by Counterpart Economy (PIP), core holders", PIP_HOLDERS_URL, "imf",
     "imf_pip_core_holders"),
    ("IMF — PIP, holders of core issuers", PIP_ISSUERS_URL, "imf", "imf_pip_core_issuers"),
    ("World Bank — International Debt Statistics, bilateral creditors of EM debtors", IDS_DEBTORS_URL, "worldbank",
     "wb_ids_bilateral_debtors"),
    ("World Bank — International Debt Statistics, China as bilateral creditor", IDS_CHINA_URL, "worldbank",
     "wb_ids_bilateral_china"),
    ("US Treasury TIC — Major Foreign Holders history (TIC horizons before 2020)", TICHIS_URL, "treasury",
     "tic_mfhhis01"),
    ("US Treasury FiscalData — Debt to the Penny (USA share denominator)", PENNY_URL, "treasury",
     "fd_debt_to_penny_hist"),
    ("US Treasury FiscalData — Debt to the Penny 2004-2011 (USA share denominator, 10y/20y)", PENNY_OLD_URL,
     "treasury", "fd_debt_to_penny_pre2012"),
    (f"IMF — PIP history {PIP_HIST_START}-{PIP_HIST_END}, core holders", PIP_HOLDERS_HIST_URL, "imf",
     "imf_pip_core_holders_hist"),
    (f"IMF — PIP history {PIP_HIST_START}-{PIP_HIST_END}, holders of core issuers", PIP_ISSUERS_HIST_URL, "imf",
     "imf_pip_core_issuers_hist"),
    ("World Bank — IDS history years, bilateral creditors of EM debtors", IDS_DEBTORS_HIST_URL, "worldbank",
     "wb_ids_bilateral_debtors_hist"),
    ("World Bank — IDS history years, China as bilateral creditor", IDS_CHINA_HIST_URL, "worldbank",
     "wb_ids_bilateral_china_hist"),
]


def _penny_rows(got):
    rows = []
    for k in ("penny_old", "penny"):
        j = got.get(k)
        if isinstance(j, dict):
            rows += j.get("data") or []
    return rows


def _pages(x):
    return [j for j in (x if isinstance(x, list) else [x]) if j]


def build(got, errs=None, maps=None, debt_countries=None):
    maps = maps or C.iso_maps()
    names = dict(maps.get("name", {}))
    names.update({"IRO": "International & regional orgs", "CHN": "China", "KOR": "Korea", "HKG": "Hong Kong",
                  "TWN": "Taiwan"})
    edges, prev, periods = [], {}, {}
    if got.get("tic3"):
        e, p, per = tic_edges(got["tic3"], got.get("tichis"))
        edges += e
        prev.update(p)
        periods["tic"] = per
    pe, pp, py = pip_edges([got.get("pip_holders"), got.get("pip_issuers")], maps,
                           [got.get("pip_holders_hist"), got.get("pip_issuers_hist")])
    edges += pe
    prev.update(pp)
    periods["pip"] = f"{py}-12" if py else None
    ie, ip, iy = ids_edges([j for j in (got.get("ids_debtors"), got.get("ids_china")) if j], maps,
                           _pages(got.get("ids_debtors_hist")) + _pages(got.get("ids_china_hist")))
    edges += ie
    prev.update(ip)
    periods["ids"] = f"{iy}-12" if iy else None
    # attach the 12-month change to each edge too
    for e in edges:
        pv = prev.get((e["holder"], e["issuer"], e["instrument"]))
        e["d12m_pct"] = _r((e["usd_bn"] / pv - 1) * 100, 1) if pv else None
    edges.sort(key=lambda e: (e["issuer"], -e["usd_bn"]))
    debt = IssuerDebt(_penny_rows(got), debt_countries)
    holders_of, holdings_by = top_lists(edges, prev, names, debt.at)
    n_all = len(edges)
    edges = [e for e in edges if e["source"] != "imf_pip" or e["usd_bn"] >= MIN_EDGE_OUT]
    for e in edges:
        if not e.get("custodial"):
            e.pop("custodial", None)
    hper = {k: horizon_periods(v) for k, v in periods.items() if v}
    hcount = {k: {h: sum(1 for e in edges if SRC_KEY[e["source"]] == k and h in e["hist"]) for h in HORIZONS}
              for k in hper}
    notes = [f"source failed: {k} ({v})" for k, v in (errs or {}).items()]
    notes += [f"{k.upper()} {h} ({hper[k][h]}): no pair has a value — history source missing or not reported"
              for k in hper for h in HORIZONS if not hcount[k][h]]
    notes += [
        "US Treasuries (TIC) are attributed to the custodian's country: Belgium (Euroclear), Luxembourg "
        "(Clearstream), Cayman, Ireland, Bermuda and similar centres hold for investors elsewhere (custodial: true); "
        "the UK and Switzerland also hold partly in custody. TIC publishes no per-country official/private split.",
        "Non-US pairs (IMF PIP): ALL debt securities issued by residents of the issuer country (government + banks + "
        "companies) — PIP has no issuer-sector dimension. Reserve assets are excluded, so central-bank / reserve-"
        "manager holdings (China, Gulf, Japan's MoF, Swiss NB) are missing or understated; holders that do not "
        "report to PIP (e.g. most Gulf states) appear only through TIC.",
        "Official loans (World Bank IDS): bilateral public and publicly-guaranteed debt of low- and middle-income "
        "debtors by creditor country (government-to-government and official agencies), end-year; China as "
        "creditor to every IDS debtor.",
        "holders_of / holdings_by: one row per pair; securities and loans amounts of the same pair are added and "
        "both instruments listed; for the issuer USA only TIC Treasuries are used.",
        "Horizons (meta.horizons, years back): hist gives the same month (TIC) or year-end (PIP, IDS) 1, 3, 5, 10 and "
        "20 years before the latest period; TIC before 2020 comes from the Major Foreign Holders history file, which "
        "lists only the larger holders separately (the rest have no 10y/20y); PIP before 2023 from the IMF PIP "
        f"history {PIP_HIST_START}-{PIP_HIST_END}; IDS before {min(IDS_YEARS.split(';'))[2:]} from the World Bank "
        f"history years {IDS_HIST_YEARS.replace('YR', '').replace(';', ', ')}.",
        "A list row's horizon exists only when every instrument of the pair (securities, loans) has it; the "
        "amounts are added as for usd_bn.",
        "share_pct = holding ÷ the issuer's debt at that date: USA = total public debt outstanding incl. "
        "intragovernmental (FiscalData, month end); others = IMF gross general government debt for that year "
        "(debt.json). For non-US issuers the numerator is ALL debt securities (+ official loans), so the share "
        "is a scale indicator rather than a strict share of government debt (above 100 where private issuance dwarfs "
        "government debt, e.g. Luxembourg, Hong Kong); null when the issuer's debt is missing.",
    ]
    st = H.status()
    sources = []
    for nm, url, lic, cache in SOURCES:
        s = C.source(nm, url, lic, retrieved=H.retrieved(cache))
        s["status"] = (st.get(cache) or {}).get("status", "not run")
        if (st.get(cache) or {}).get("error"):
            s["error"] = st[cache]["error"]
        sources.append(s)
    cov = {"n_pairs": len(edges), "n_pairs_incl_small": n_all, "min_edge_usd_bn": MIN_EDGE_OUT, "n_tic": sum(e["source"] == "us_tic" for e in edges),
           "n_pip": sum(e["source"] == "imf_pip" for e in edges), "n_ids": sum(e["source"] == "wb_ids" for e in edges),
           "period": " · ".join(f"{k.upper()} {v}" for k, v in periods.items() if v), "periods": periods,
           "horizon_periods": hper, "horizon_pairs": hcount}
    m = C.meta(sources, notes, as_of=periods.get("tic") or periods.get("pip"), coverage=cov)
    m["horizons"] = dict(HORIZONS)
    return {"meta": m, "edges": edges, "holders_of": holders_of, "holdings_by": holdings_by}


def read_debt_countries(path=DEBT_JSON):
    """debt.json countries (build.py writes it before this stage); {} when missing."""
    return (C.read_json(path) or {}).get("countries") or {}


def run(offline=False, out=OUT):
    if offline:
        C.set_offline(True)
    got, errs = fetch_all()
    if not got:
        print("bilateral: every source failed; keeping the last good file", file=sys.stderr)
        return None
    obj = build(got, errs, debt_countries=read_debt_countries())
    if not obj["edges"]:
        print("bilateral: no edges; keeping the last good file", file=sys.stderr)
        return None
    C.write_json(obj, out)
    return obj


def summary(obj):
    lines = [f"edges {obj['meta']['coverage']}"]
    for iss in ("USA", "JPN", "ITA", "DEU", "GBR", "CHN", "IND", "PAK"):
        L = obj["holders_of"].get(iss) or []
        lines.append(f"holders_of {iss}: " + ", ".join(f"{x['holder']} {x['usd_bn']}" for x in L[:5]))
    for h in ("JPN", "CHN", "USA"):
        L = obj["holdings_by"].get(h) or []
        lines.append(f"holdings_by {h}: " + ", ".join(f"{x['issuer']} {x['usd_bn']}" for x in L[:6]))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--offline", action="store_true", help="read cached raw files only")
    a = ap.parse_args(argv)
    obj = run(offline=a.offline)
    if obj:
        print(summary(obj))
        for k, v in sorted(H.status().items()):
            print(f"  {k}: {v['status']}{' — ' + v['error'] if v.get('error') else ''}")
    return 0 if obj else 1


if __name__ == "__main__":
    sys.exit(main())
