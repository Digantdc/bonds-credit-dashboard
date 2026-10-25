#!/usr/bin/env python3
"""bilateral.py — who owns whom: country-to-country holdings of government debt -> web/data/sovereign/bilateral.json.

    python3 pipeline/sovereign/bilateral.py [--offline]

Three layers, each an edge {holder, issuer, usd_bn, period, source, instrument, sector}:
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
"""
import argparse
import os
import re
import sys

try:
    from . import common as C
    from . import holders_common as H
except ImportError:  # run as a script: pipeline/sovereign is sys.path[0]
    import common as C
    import holders_common as H

OUT = os.path.join(C.OUT_DIR, "bilateral.json")
TIC3_URL = "https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table3.txt"
CORE = [c["iso3"] for c in C.CORE]
EXTRA_ISSUERS = ["AUT", "BEL", "IRL", "PRT", "GRC", "BRA", "MEX", "IDN", "ZAF", "TUR", "NZL", "ISR", "SAU", "ARE",
                 "CHL", "COL", "PER", "PHL", "THA", "MYS", "HUN", "CZE", "ROU"]
PIP = "https://api.imf.org/external/sdmx/2.1/data/IMF.STA,PIP,5.0.0/"
PIP_START = "2023"
PIP_HOLDERS_URL = PIP + "+".join(CORE) + f".A.P_F3_P_USD.S1.S1..A?startPeriod={PIP_START}"
PIP_ISSUERS_URL = PIP + ".A.P_F3_P_USD.S1.S1." + "+".join(CORE + EXTRA_ISSUERS) + f".A?startPeriod={PIP_START}"
IDS_DEBTORS = ["IND", "CHN", "IDN", "BRA", "MEX", "TUR", "ZAF", "PAK", "EGY", "ARG", "NGA", "KEN", "LKA", "BGD",
               "VNM", "PHL", "UKR", "ETH", "GHA", "ZMB", "AGO", "COL", "PER", "THA", "MYS"]
IDS = "https://api.worldbank.org/v2/sources/6/country/{c}/series/DT.DOD.BLAT.CD/counterpart-area/{k}/time/{t}" \
      "?format=json&per_page=20000"
IDS_YEARS = "YR2023;YR2024"
IDS_DEBTORS_URL = IDS.format(c=";".join(IDS_DEBTORS), k="all", t=IDS_YEARS)
IDS_CHINA_URL = IDS.format(c="all", k="730", t=IDS_YEARS)
TOP = 15
MIN_EDGE = 0.05            # $bn: below this a pair is dust (dropped everywhere)
MIN_EDGE_OUT = 1.0         # $bn: securities pairs smaller than this feed the top-15 lists but are not written as edges
MIN_LIST = 2.0             # $bn: a country gets a holders_of / holdings_by list when its rows add to at least this


def _r(x, nd=1):
    return C.clean(x, nd)


def _valid(code, maps):
    return bool(code) and re.fullmatch(r"[A-Z]{3}", code) and (code in maps.get("iso3_to_iso2", {}) or code == "TWN")


# ============================================================================================ layer builders
def tic_edges(tic3_text):
    """TIC SLT Table 3 -> (edges at the latest month, {pair: value 12 months earlier}, as_of)."""
    vals, _ = H.parse_tic_table3(tic3_text)
    gt = vals.get("Grand Total") or {}
    if not gt:
        return [], {}, None
    as_of = max(gt)
    ago = H.period_back(as_of)
    edges, prev = [], {}
    for name, ser in vals.items():
        iso = H.TIC_ISO3.get(name)
        if not iso or name in H.TIC_AGGREGATES or as_of not in ser or ser[as_of] < MIN_EDGE:
            continue
        edges.append({"holder": iso, "issuer": "USA", "usd_bn": _r(ser[as_of], 2), "period": as_of,
                      "source": "us_tic", "instrument": "treasuries", "sector": "all_holders",
                      "custodial": iso in H.CUSTODIAL})
        if ser.get(ago):
            prev[(iso, "USA", "treasuries")] = ser[ago]
    iro = vals.get(H.TIC_IRO) or {}
    if as_of in iro:
        edges.append({"holder": "IRO", "issuer": "USA", "usd_bn": _r(iro[as_of], 2), "period": as_of,
                      "source": "us_tic", "instrument": "treasuries", "sector": "international_orgs",
                      "custodial": False})
        if iro.get(ago):
            prev[("IRO", "USA", "treasuries")] = iro[ago]
    return edges, prev, as_of


def pip_edges(xml_texts, maps):
    """PIP StructureSpecificData pulls -> (edges at the latest common year-end, {pair: previous year-end}, year)."""
    vals = {}
    for txt in xml_texts:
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
    if not vals:
        return [], {}, None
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
                      "custodial": h in H.CUSTODIAL})
        if s.get(prev_y):
            prev[(h, i, "debt_securities_all_issuers")] = s[prev_y]
    return edges, prev, year


def ids_edges(pages, maps):
    """World Bank IDS bilateral PPG debt by creditor -> (edges, {pair: previous year}, year)."""
    vals = {}
    for j in pages:
        for r in H.wb_rows(j):
            debtor = r["country"][0]
            cp = r.get("counterpart") or (None, None)
            cred = H.ids_creditor_iso3(cp[0], cp[1], maps)
            if not cred or cred == debtor or not _valid(debtor, maps):
                continue
            m = re.fullmatch(r"YR(\d{4})", r["time"] or "")
            if m:
                vals.setdefault((cred, debtor), {})[m.group(1)] = r["value"] / 1e9
    if not vals:
        return [], {}, None
    year = max(p for s in vals.values() for p in s)
    prev_y = str(int(year) - 1)
    edges, prev = [], {}
    for (h, i), s in vals.items():
        v = s.get(year)
        if v is None or v < MIN_EDGE:
            continue
        edges.append({"holder": h, "issuer": i, "usd_bn": _r(v, 2), "period": f"{year}-12", "source": "wb_ids",
                      "instrument": "loans_bilateral", "sector": "official_creditor", "custodial": False})
        if s.get(prev_y):
            prev[(h, i, "loans_bilateral")] = s[prev_y]
    return edges, prev, year


# ============================================================================================ lists
def top_lists(edges, prev, names):
    """holders_of[issuer] / holdings_by[holder]: one row per pair (PIP + IDS amounts added; issuer USA = TIC only)."""
    pairs = {}
    for e in edges:
        if e["issuer"] == "USA" and e["source"] != "us_tic":
            continue                                   # PIP's US line is not Treasuries-only
        k = (e["holder"], e["issuer"])
        p = pairs.setdefault(k, {"usd_bn": 0.0, "prev": 0.0, "prev_ok": True, "instruments": [], "periods": [],
                                 "custodial": e.get("custodial", False)})
        p["usd_bn"] += e["usd_bn"]
        pv = prev.get((e["holder"], e["issuer"], e["instrument"]))
        if pv is None:
            p["prev_ok"] = False
        else:
            p["prev"] += pv
        p["instruments"].append(e["instrument"])
        p["periods"].append(e["period"])

    def row(other_key, other, p):
        d12 = _r((p["usd_bn"] / p["prev"] - 1) * 100, 1) if p["prev_ok"] and p["prev"] > 0 else None
        return {other_key: other, "name": names.get(other, other), "usd_bn": _r(p["usd_bn"], 1), "d12m_pct": d12,
                "instruments": sorted(set(p["instruments"])), "period": max(p["periods"]),
                "custodial": p["custodial"] if other_key == "holder" else False}

    holders_of, holdings_by = {}, {}
    for (h, i), p in pairs.items():
        holders_of.setdefault(i, []).append(row("holder", h, p))
        holdings_by.setdefault(h, []).append(row("issuer", i, p))
    srt = lambda L: sorted(L, key=lambda x: -(x["usd_bn"] or 0))[:TOP]
    keep = lambda d: {k: srt(v) for k, v in d.items() if sum(x["usd_bn"] or 0 for x in v) >= MIN_LIST}
    return keep(holders_of), keep(holdings_by)


# ============================================================================================ fetch / build / run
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
]


def build(got, errs=None, maps=None):
    maps = maps or C.iso_maps()
    names = dict(maps.get("name", {}))
    names.update({"IRO": "International & regional orgs", "CHN": "China", "KOR": "Korea", "HKG": "Hong Kong",
                  "TWN": "Taiwan"})
    edges, prev, periods = [], {}, {}
    if got.get("tic3"):
        e, p, per = tic_edges(got["tic3"])
        edges += e
        prev.update(p)
        periods["tic"] = per
    pe, pp, py = pip_edges([got.get("pip_holders"), got.get("pip_issuers")], maps)
    edges += pe
    prev.update(pp)
    periods["pip"] = f"{py}-12" if py else None
    ie, ip, iy = ids_edges([j for j in (got.get("ids_debtors"), got.get("ids_china")) if j], maps)
    edges += ie
    prev.update(ip)
    periods["ids"] = f"{iy}-12" if iy else None
    # attach the 12-month change to each edge too
    for e in edges:
        pv = prev.get((e["holder"], e["issuer"], e["instrument"]))
        e["d12m_pct"] = _r((e["usd_bn"] / pv - 1) * 100, 1) if pv else None
    edges.sort(key=lambda e: (e["issuer"], -e["usd_bn"]))
    holders_of, holdings_by = top_lists(edges, prev, names)
    n_all = len(edges)
    edges = [e for e in edges if e["source"] != "imf_pip" or e["usd_bn"] >= MIN_EDGE_OUT]
    for e in edges:
        if not e.get("custodial"):
            e.pop("custodial", None)
    notes = [f"source failed: {k} ({v})" for k, v in (errs or {}).items()]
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
           "period": " · ".join(f"{k.upper()} {v}" for k, v in periods.items() if v), "periods": periods}
    m = C.meta(sources, notes, as_of=periods.get("tic") or periods.get("pip"), coverage=cov)
    return {"meta": m, "edges": edges, "holders_of": holders_of, "holdings_by": holdings_by}


def run(offline=False, out=OUT):
    if offline:
        C.set_offline(True)
    got, errs = fetch_all()
    if not got:
        print("bilateral: every source failed; keeping the last good file", file=sys.stderr)
        return None
    obj = build(got, errs)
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
