#!/usr/bin/env python3
"""holders.py — who holds each government's debt -> web/data/sovereign/holders.json (lane SOV_B).

    python3 pipeline/sovereign/holders.py [--offline]

One record per country, from the finest source that covers it (the choice is recorded in `source`; every other
source's foreign share sits in `cross_check` so disagreements stay visible):

  1 USA   build-up, monthly: FiscalData debt_to_penny (total, intragovernmental = government accounts) + NY Fed SOMA
          (Treasuries at par: bills + notes/bonds + TIPS + FRN) + TIC SLT Table 3 (foreign total, foreign official);
          the remainder is US private holders (banks + funds + households together: no finer free monthly source).
  2 JPN   Bank of Japan Flow of Funds, quarterly: Treasury discount bills + JGB/FILP bonds held by the BoJ, depository
          corporations, overseas; the rest of the holders = domestic non-banks (insurers, pensions, public pension
          funds, households…).
  3 EU27+NO  Eurostat gov_10dd_ggd, annual: Maastricht debt by HOLDER sector (S121 central bank, S122_S123 banks,
          S124-S129 other financials + S11_S14_S15 non-financials/households = non-banks, S2 rest of the world).
  4 IMF GFS stocks by counterparty (GFS_SFCP), annual: general-government liabilities by creditor sector, where a
          country reports the central-bank / bank split; foreign official = foreign governments + international orgs.
  5 World Bank Quarterly Public Sector Debt, quarterly US$: general (else central) government debt, domestic vs
          external creditors.
  6 IMF GFS_SFCP domestic vs foreign only.
  7 World Bank QEDS general-government external debt (foreign $ only; % only when debt.json gives the total).

Shares are % of the holder total of the source (the US: % of TOTAL public debt outstanding including intragovernmental
holdings — the owner's "$40 tn" framing; us.split also gives % of debt held by the public).  `parts` lists the keys
that add to 100 for that country.  $ conversion: local currency via the Cockpit FX store (TradingView closes, from
mid-2019); earlier periods keep % only.  Never fatal: a failed source drops to the next; on a total failure the last
good file stays.
"""
import argparse
import os
import re
import sys
from datetime import date, timedelta

try:
    from . import common as C
    from . import holders_common as H
except ImportError:  # run as a script: pipeline/sovereign is sys.path[0]
    import common as C
    import holders_common as H

OUT = os.path.join(C.OUT_DIR, "holders.json")
DEBT_JSON = os.path.join(C.OUT_DIR, "debt.json")

FD = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
PENNY_URL = (f"{FD}/v2/accounting/od/debt_to_penny?fields=record_date,tot_pub_debt_out_amt,intragov_hold_amt,"
             "debt_held_public_amt&filter=record_date:gte:2011-12-01&sort=record_date&page%5Bsize%5D=10000")
SOMA_URL = "https://markets.newyorkfed.org/api/soma/summary.json"
TIC = "https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents"
TIC5_URL = f"{TIC}/slt_table5.txt"
TIC3_URL = f"{TIC}/slt_table3.txt"
TICHIS_URL = f"{TIC}/mfhhis01.txt"
TIC_LEGACY_URL = f"{TIC}/mfh.txt"
BOJ_CODES = {  # FoF stocks, 100 million yen: A310 Treasury discount bills, A311 JGBs + FILP bonds
    "total": "700", "cb": "110", "dom_banks": "120", "foreign": "500", "ins_pen": "130"}
BOJ_URL = ("https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=FF&startDate=200501&code="
           + ",".join(f"FOF_FFAS{s}A{i}" for s in BOJ_CODES.values() for i in ("310", "311")))
ESTAT_URL = ("https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10dd_ggd?format=JSON&lang=en"
             "&na_item=GD&sector=S13&unit=MIO_EUR&maturity=TOTAL&sector2=S1_S2&sector2=S121&sector2=S122_S123"
             "&sector2=S124-S129&sector2=S11_S14_S15&sector2=S2&sinceTimePeriod=2000")
GFS_IND = ["TL_DC_L_SP", "TL_FC_L_SP", "TL_S121_DC_L_SP", "TL_S122_DC_L_SP", "TL_S12R_DC_L_SP", "TL_S11_DC_L_SP",
           "TL_S1M_DC_L_SP", "TL_S13_DC_L_SP", "TL_S13_FC_SP", "TL_IO_FC_L_SP", "TL_S12XIOS_FC_L_SP",
           "TL_ONRES_FC_L_SP"]
GFS_URL = ("https://api.imf.org/external/sdmx/2.1/data/IMF.STA,GFS_SFCP,10.0.0/.S13+S1311.BS." + "+".join(GFS_IND)
           + ".XDC.A?startPeriod=2010")
WB = "https://api.worldbank.org/v2/sources"
QPSD_SERIES = ["DP.DOD.DECX.CR.GG.CD", "DP.DOD.DECD.CR.GG.CD", "DP.DOD.DLD1.CR.GG.CD",
               "DP.DOD.DECX.CR.CG.CD", "DP.DOD.DECD.CR.CG.CD", "DP.DOD.DLD1.CR.CG.CD"]
QPSD_URL = WB + "/20/country/all/series/" + ";".join(QPSD_SERIES) + "/time/all?format=json&per_page=20000&page={page}"
QEDS_URL = WB + "/22/country/all/series/DT.DOD.DECT.CD.GG.AR.US/time/all?format=json&per_page=20000&page={page}"

CONTRACT = ("cb", "dom_banks", "dom_nonbanks", "for_official", "for_banks", "for_nonbanks", "domestic", "foreign")
DOMESTIC = {"cb", "dom_banks", "dom_nonbanks", "intragov", "dom_private", "domestic"}
FOREIGN = {"for_official", "for_banks", "for_nonbanks", "for_private", "foreign"}
HIST_START = "2012"
LABEL = {"us_buildup": "US Treasury FiscalData + NY Fed SOMA + TIC (build-up)",
         "boj_fof": "Bank of Japan Flow of Funds", "eurostat_ggd": "Eurostat gov_10dd_ggd (holder sector)",
         "imf_gfs_sfcp": "IMF GFS stocks by counterparty", "wb_qpsd": "World Bank Quarterly Public Sector Debt",
         "wb_qeds": "World Bank QEDS (external debt only)"}


# ============================================================================================ generic record builder
def _r(x, nd=2):
    return C.clean(x, nd)


def record(points, parts, source, basis, period_type, usd_of=None):
    """points: [(period, {key: amount})] oldest first, amounts in one unit; parts: keys that add to the total.
    usd_of(period, amount) -> $bn or None.  Returns the contract record (latest + history + yoy) or None."""
    hist = []
    for per, amt in points:
        if any(amt.get(k) is None for k in parts):
            continue
        tot = sum(amt[k] for k in parts)
        if not tot or tot <= 0:
            continue
        pct = {k: amt[k] / tot * 100 for k in parts}
        dom = [k for k in parts if k in DOMESTIC]
        fgn = [k for k in parts if k in FOREIGN]
        if "domestic" not in parts and dom:
            pct["domestic"] = sum(pct[k] for k in dom)
        if "foreign" not in parts and fgn:
            pct["foreign"] = sum(pct[k] for k in fgn)
        usd = {}
        if usd_of:
            t_usd = usd_of(per, tot)
            if t_usd is not None:
                usd = {k: t_usd * p / 100 for k, p in pct.items()}
                usd["total"] = t_usd
        hist.append({"period": per, "pct": {k: _r(v) for k, v in pct.items()},
                     "usd_bn": {k: _r(v, 1) for k, v in usd.items()}})
    if not hist:
        return None
    cur = hist[-1]
    by = {h["period"]: h for h in hist}
    ago = by.get(H.period_back(cur["period"]))
    yoy = {"foreign_pp": None, "cb_pp": None, "foreign_usd_pct": None, "vs_period": ago["period"] if ago else None}
    if ago:
        f1, f0 = cur["pct"].get("foreign"), ago["pct"].get("foreign")
        yoy["foreign_pp"] = _r(f1 - f0) if f1 is not None and f0 is not None else None
        c1, c0 = cur["pct"].get("cb"), ago["pct"].get("cb")
        yoy["cb_pp"] = _r(c1 - c0) if c1 is not None and c0 is not None else None
        u1, u0 = cur["usd_bn"].get("foreign"), ago["usd_bn"].get("foreign")
        yoy["foreign_usd_pct"] = _r((u1 / u0 - 1) * 100) if u1 and u0 else None
    pct = {k: cur["pct"].get(k) for k in CONTRACT}
    pct.update({k: v for k, v in cur["pct"].items() if k not in pct})
    usd = {k: cur["usd_bn"].get(k) for k in CONTRACT}
    usd.update({k: v for k, v in cur["usd_bn"].items() if k not in usd})
    usd.pop("total", None)
    return {"as_of": cur["period"], "period_type": period_type, "total_usd_bn": cur["usd_bn"].get("total"),
            "pct": pct, "usd_bn": usd, "parts": list(parts), "history": hist, "yoy": yoy,
            "source": source, "source_label": LABEL.get(source, source), "basis": basis}


def thin_history(rec, start=HIST_START, annual=False):
    """Keep history from `start`; annual=True keeps one point per year (Q4 / December / the year) plus the latest."""
    h = [x for x in rec["history"] if x["period"][:4] >= start]
    if annual and h:
        keep = [x for x in h if re.fullmatch(r"\d{4}(Q4|-12)?", x["period"])]
        if keep[-1:] != h[-1:]:
            keep.append(h[-1])
        h = keep
    rec["history"] = h
    return rec


# ============================================================================================ United States
def _last_on_or_before(rows, key, day, max_gap=10):
    """rows sorted by key (ISO date strings): the last row with row[key] <= day, within max_gap days."""
    best = None
    for r in rows:
        if r[key] <= day:
            best = r
        else:
            break
    if best and (date.fromisoformat(day) - date.fromisoformat(best[key][:10])).days <= max_gap:
        return best
    return None


def _months(start, end):
    y, m = int(start[:4]), int(start[5:7])
    while f"{y:04d}-{m:02d}" <= end:
        yield f"{y:04d}-{m:02d}"
        m += 1
        if m > 12:
            y, m = y + 1, 1


def us_tic_totals(tic3, his):
    """{month: (grand_total $bn, foreign_official $bn)}: SLT Table 3 from 2020, the history file before."""
    out = {}
    for per, row in (his or {}).items():
        if "GRAND_TOTAL" in row:
            out[per] = (row["GRAND_TOTAL"], row.get("FOREIGN_OFFICIAL"))
    gt, fo = tic3.get("Grand Total", {}), tic3.get("Of Which: Foreign Official", {})
    for per, v in gt.items():
        out[per] = (v, fo.get(per))
    return out


def soma_treasuries(row):
    f = lambda k: float(row.get(k) or 0) / 1e9
    return {"bills": f("bills"), "notes_bonds": f("notesbonds"), "tips": f("tips"), "frn": f("frn"),
            "tips_inflation_comp": f("tipsInflationCompensation"),
            "par": f("bills") + f("notesbonds") + f("tips") + f("frn")}


def us_point(month, penny, soma, totals):
    """US holder split at a month end: {cb, intragov, dom_private, for_official, for_private} in $bn, or None."""
    end = H.period_end(month)
    p = _last_on_or_before(penny, "record_date", end, max_gap=7)
    s = _last_on_or_before(soma, "asOfDate", end, max_gap=8)
    t = totals.get(month)
    if not (p and s and t and t[0] and t[1] is not None):
        return None
    total = float(p["tot_pub_debt_out_amt"]) / 1e9
    intragov = float(p["intragov_hold_amt"]) / 1e9
    cb = soma_treasuries(s)["par"]
    foreign, official = t
    return {"cb": cb, "intragov": intragov, "for_official": official, "for_private": foreign - official,
            "dom_private": total - intragov - cb - foreign, "_total": total, "_public": total - intragov,
            "_penny_date": p["record_date"], "_soma_date": s["asOfDate"]}


def build_us(penny_json, soma_json, tic3_text, his_text, tic5_text=None):
    penny = sorted((penny_json or {}).get("data") or [], key=lambda r: r["record_date"])
    soma = sorted(((soma_json or {}).get("soma") or {}).get("summary") or [], key=lambda r: r["asOfDate"])
    tic3, _codes = H.parse_tic_table3(tic3_text)
    his = H.parse_mfh(his_text, min_period="2011-01") if his_text else {}
    t5 = H.parse_mfh(tic5_text) if tic5_text else {}
    totals = us_tic_totals(tic3, his)
    last_tic = max(totals)
    # quarterly history (quarter-end months) + the latest TIC month
    months = [m for m in _months("2012-03", last_tic) if int(m[5:]) % 3 == 0]
    if last_tic not in months:
        months.append(last_tic)
    pts, raw = [], {}
    for m in months:
        u = us_point(m, penny, soma, totals)
        if u:
            raw[m] = u
            pts.append((m, {k: v for k, v in u.items() if not k.startswith("_")}))
    # the 12-months-ago point for yoy, even when it is not a quarter end
    back = H.period_back(last_tic)
    if back not in raw:
        u = us_point(back, penny, soma, totals)
        if u:
            raw[back] = u
            pts.append((back, {k: v for k, v in u.items() if not k.startswith("_")}))
            pts.sort(key=lambda x: x[0])
    parts = ["cb", "intragov", "dom_private", "for_official", "for_private"]
    rec = record(pts, parts, "us_buildup",
                 "Total public debt outstanding incl. intragovernmental holdings (FiscalData); Fed = SOMA Treasuries "
                 "at par; foreign = TIC (custodian-based, long-term at market value); US private = remainder "
                 "(banks + non-banks together)", "month", usd_of=lambda per, tot: tot)
    if rec:
        # the yoy-only off-quarter point stays out of the quarterly history
        rec["history"] = [h for h in rec["history"] if int(h["period"][5:]) % 3 == 0 or h["period"] == last_tic]
    # ---- us block
    cur = raw.get(last_tic)
    latest_p = penny[-1] if penny else None
    latest_s = soma[-1] if soma else None
    us = {"debt": None, "fed": None, "intragov": None, "split": None, "tic": None}
    if latest_p:
        us["debt"] = {"total": _r(float(latest_p["tot_pub_debt_out_amt"]) / 1e9, 1),
                      "held_public": _r(float(latest_p["debt_held_public_amt"]) / 1e9, 1),
                      "intragov": _r(float(latest_p["intragov_hold_amt"]) / 1e9, 1),
                      "as_of": latest_p["record_date"]}
        us["intragov"] = us["debt"]["intragov"]
        us["intragov_as_of"] = latest_p["record_date"]
    if latest_s:
        t = soma_treasuries(latest_s)
        us["fed"] = {"soma_usd_bn": _r(t["par"], 1), "as_of": latest_s["asOfDate"],
                     **{k: _r(t[k], 1) for k in ("bills", "notes_bonds", "tips", "frn", "tips_inflation_comp")},
                     "basis": "SOMA Treasuries at par (bills + notes/bonds + TIPS + FRN); TIPS inflation "
                              "compensation shown separately"}
    if cur:
        parts_usd = {k: cur[k] for k in parts}
        us["split"] = {
            "as_of": last_tic, "debt_as_of": cur["_penny_date"], "soma_as_of": cur["_soma_date"],
            "total": _r(cur["_total"], 1), "held_public": _r(cur["_public"], 1),
            "usd_bn": {k: _r(v, 1) for k, v in parts_usd.items()},
            "pct_of_total": {k: _r(v / cur["_total"] * 100) for k, v in parts_usd.items()},
            "pct_of_public": {k: _r(v / cur["_public"] * 100) for k, v in parts_usd.items() if k != "intragov"},
            "foreign_pct_of_total": _r((cur["for_official"] + cur["for_private"]) / cur["_total"] * 100),
            "foreign_pct_of_public": _r((cur["for_official"] + cur["for_private"]) / cur["_public"] * 100)}
    us["tic"] = tic_block(tic3, his, t5)
    return rec, us


def tic_block(tic3, his, t5):
    gt = tic3.get("Grand Total", {})
    if not gt:
        return None
    as_of = max(gt)
    ago = H.period_back(as_of)
    off = tic3.get("Of Which: Foreign Official", {})
    holders, listed = [], 0.0
    for name, ser in tic3.items():
        if name in H.TIC_AGGREGATES or name not in H.TIC_ISO3 or as_of not in ser:
            continue
        iso = H.TIC_ISO3[name]
        v, a = ser[as_of], ser.get(ago)
        listed += v
        holders.append({"iso3": iso, "name": H.TIC_NAMES.get(iso, name), "usd_bn": _r(v, 1), "y_ago": _r(a, 1),
                        "d12m_pct": _r((v / a - 1) * 100, 1) if a else None, "official_pct": None,
                        "custodial": iso in H.CUSTODIAL})
    iro = tic3.get(H.TIC_IRO, {})
    if as_of in iro:
        v, a = iro[as_of], iro.get(ago)
        holders.append({"iso3": "IRO", "name": H.TIC_NAMES["IRO"], "usd_bn": _r(v, 1), "y_ago": _r(a, 1),
                        "d12m_pct": _r((v / a - 1) * 100, 1) if a else None, "official_pct": None, "custodial": False})
    allc = tic3.get("All Countries", {})
    if as_of in allc:
        oth, oth_a = allc[as_of] - listed, None
        if ago in allc:
            oth_a = allc[ago] - sum(tic3[n].get(ago, 0) for n in tic3
                                    if n in H.TIC_ISO3 and n not in H.TIC_AGGREGATES and as_of in tic3[n])
        holders.append({"iso3": "OTH", "name": "All other (unlisted countries)", "usd_bn": _r(oth, 1),
                        "y_ago": _r(oth_a, 1), "d12m_pct": _r((oth / oth_a - 1) * 100, 1) if oth_a else None,
                        "official_pct": None, "custodial": False})
    holders.sort(key=lambda h: -(h["usd_bn"] or 0))
    # monthly history of the top 15 (history file before 2020, Table 3 from 2020)
    top = [h["iso3"] for h in holders if h["iso3"] not in ("OTH",)][:15]
    hist = {}
    name_of = {}
    for name, iso in H.TIC_ISO3.items():
        name_of.setdefault(iso, []).append(name)
    for iso in top:
        pts = {}
        for per, row in his.items():
            for n in name_of.get(iso, []):
                if n in row:
                    pts[per] = row[n]
                    break
        for n in name_of.get(iso, []):
            for per, v in tic3.get(n, {}).items():
                pts[per] = v
        hist[iso] = [[p, _r(pts[p], 1)] for p in sorted(pts) if p >= "2012-01"]
    tot_hist = []
    totals = us_tic_totals(tic3, his)
    for p in sorted(totals):
        if p >= "2012-01":
            tot_hist.append([p, _r(totals[p][0], 1), _r(totals[p][1], 1)])
    t5_last = t5.get(max(t5)) if t5 else {}
    return {"as_of": as_of, "holders": holders, "history": hist, "total_history": tot_hist,
            "foreign_total": _r(gt[as_of], 1), "foreign_total_y_ago": _r(gt.get(ago), 1),
            "foreign_official_total": _r(off.get(as_of), 1), "foreign_official_y_ago": _r(off.get(ago), 1),
            "foreign_official_bills": _r((t5_last or {}).get("FOREIGN_OFFICIAL_BILLS"), 1),
            "basis": "TIC SLT Table 3: custodian-based residence of the holder; per-country official split is not "
                     "published (official_pct null), only the total"}


# ============================================================================================ Japan
def build_boj(series, fx):
    """BoJ FoF codes -> JPN record (quarterly).  dom_nonbanks = total holders - BoJ - depository corps - overseas."""
    def s(sector, inst):
        return series.get(f"FOF_FFAS{BOJ_CODES[sector]}A{inst}", {})
    pers = sorted(set(s("total", "311")) & set(s("cb", "311")) & set(s("foreign", "311")) & set(s("dom_banks", "311")))
    pts = []
    for p in pers:
        def both(k):
            a, b = s(k, "311").get(p), s(k, "310").get(p)
            return None if a is None else a + (b or 0.0)
        tot, cb, bk, fo = both("total"), both("cb"), both("dom_banks"), both("foreign")
        if None in (tot, cb, bk, fo):
            continue
        pts.append((p, {"cb": cb, "dom_banks": bk, "dom_nonbanks": tot - cb - bk - fo, "foreign": fo}))
    rec = record(pts, ["cb", "dom_banks", "dom_nonbanks", "foreign"], "boj_fof",
                 "Treasury discount bills + JGBs/FILP bonds by holder (Flow of Funds stocks, market value); "
                 "depository corporations incl. Japan Post Bank; non-banks = insurers, pensions, public pension "
                 "funds, households, others", "quarter",
                 usd_of=lambda per, tot: fx.to_usd_bn(tot * 1e8, "JPY", H.period_end(per)))
    if rec:
        last = rec["as_of"]
        ip = (s("ins_pen", "311").get(last) or 0) + (s("ins_pen", "310").get(last) or 0)
        tot = (s("total", "311").get(last) or 0) + (s("total", "310").get(last) or 0)
        b_tot, b_cb, b_fo = (s(k, "311").get(last) for k in ("total", "cb", "foreign"))
        rec["detail"] = {"insurers_pensions_pct": _r(ip / tot * 100) if ip and tot else None,
                         "bonds_only": {"cb_pct": _r(b_cb / b_tot * 100) if b_tot else None,
                                        "foreign_pct": _r(b_fo / b_tot * 100) if b_tot else None,
                                        "note": "JGBs + FILP bonds without Treasury discount bills"}}
    return rec


# ============================================================================================ Eurostat
def build_eurostat(j, fx, maps):
    out = {}
    geos = H.jsonstat_codes(j, "geo")
    years = sorted(H.jsonstat_codes(j, "time"))
    i23 = maps.get("iso2_to_iso3", {})
    for g in geos:
        iso2 = C.EUROSTAT_ALIASES.get(g, g)
        iso3 = i23.get(iso2) or i23.get(g)
        if not iso3:
            continue
        pts = []
        for y in years:
            v = {s2: H.jsonstat_get(j, sector2=s2, geo=g, time=y)
                 for s2 in ("S1_S2", "S121", "S122_S123", "S124-S129", "S11_S14_S15", "S2")}
            if v["S121"] is None or v["S2"] is None or v["S122_S123"] is None:
                continue
            nb = (v["S124-S129"] or 0.0) + (v["S11_S14_S15"] or 0.0)
            pts.append((y, {"cb": v["S121"], "dom_banks": v["S122_S123"], "dom_nonbanks": nb, "foreign": v["S2"],
                            "_check": v["S1_S2"]}))
        pts = [(y, {k: a for k, a in amt.items() if not k.startswith("_")}) for y, amt in pts]
        rec = record(pts, ["cb", "dom_banks", "dom_nonbanks", "foreign"], "eurostat_ggd",
                     "Maastricht (consolidated, face value) general-government gross debt by holder sector; rest of "
                     "the world (S2) includes the ECB's own holdings and other euro-area investors", "year",
                     usd_of=lambda per, tot: fx.to_usd_bn(tot * 1e6, "EUR", H.period_end(per)))
        if rec:
            out[iso3] = rec
    return out


# ============================================================================================ IMF GFS by counterparty
def build_gfs(series, fx):
    """GFS_SFCP liabilities by counterparty (XDC).  Prefers general government (S13) over central (S1311)."""
    by = {}
    for attrs, obs in series:
        key = (attrs.get("COUNTRY"), attrs.get("SECTOR"))
        for per, v in obs:
            by.setdefault(key, {}).setdefault(per, {})[attrs.get("INDICATOR")] = v
    out = {}
    for (iso3, sector), years in by.items():
        if not iso3 or not re.fullmatch(r"[A-Z]{3}", iso3):
            continue
        if sector == "S1311" and (iso3, "S13") in by and any(
                "TL_DC_L_SP" in r and "TL_FC_L_SP" in r for r in by[(iso3, "S13")].values()):
            continue
        fine_pts, dom_pts = [], []
        for per in sorted(years):
            r = years[per]
            dc, fc = r.get("TL_DC_L_SP"), r.get("TL_FC_L_SP")
            if dc is None or fc is None:
                continue
            dom_pts.append((per, {"domestic": dc, "foreign": fc}))
            cb, bk = r.get("TL_S121_DC_L_SP"), r.get("TL_S122_DC_L_SP")
            if cb is not None and bk is not None and (cb + bk) > 0:   # all-zero splits are placeholders
                fo = (r.get("TL_S13_FC_SP") or 0.0) + (r.get("TL_IO_FC_L_SP") or 0.0)
                fine = {"cb": cb, "dom_banks": bk, "dom_nonbanks": max(dc - cb - bk, 0.0)}
                if any(r.get(k) is not None for k in ("TL_S13_FC_SP", "TL_IO_FC_L_SP")):
                    fine.update({"for_official": fo, "for_private": max(fc - fo, 0.0)})
                else:
                    fine["foreign"] = fc
                fine_pts.append((per, fine))
        ccy = H.CCY.get(iso3)
        usd = (lambda per, tot, c=ccy: fx.to_usd_bn(tot, c, H.period_end(per))) if ccy else None
        basis = (f"GFS {'general' if sector == 'S13' else 'central'} government liabilities by creditor sector "
                 "(balance sheet, all instruments)")
        rec = None
        if fine_pts and fine_pts[-1][0] >= (dom_pts[-1][0] if dom_pts else ""):
            parts = list(fine_pts[-1][1].keys())
            rec = record([p for p in fine_pts if list(p[1].keys()) == parts], parts, "imf_gfs_sfcp",
                         basis + "; foreign official = foreign governments + international organisations", "year", usd)
            if rec:
                rec["_fine"] = True
        if rec is None and dom_pts:
            rec = record(dom_pts, ["domestic", "foreign"], "imf_gfs_sfcp", basis, "year", usd)
            if rec:
                rec["_fine"] = False
        if rec:
            out[iso3] = rec
    return out


# ============================================================================================ World Bank QPSD / QEDS
def build_qpsd(rows, debt=None):
    """{iso3: record} domestic vs external creditors, US$ (GG preferred, CG when GG is missing).

    The creditor split exists only for 'all instruments', which for some countries (the UK) includes unfunded
    pension entitlements and payables that no investor holds.  Where the D1 total (debt securities + loans) exists,
    domestic = D1 - external, so the foreign share is of the tradeable/loan debt, not of the pension promises."""
    acc = {}
    for r in rows:
        iso3 = r["country"][0]
        sid = r["series"] or ""
        lvl = "GG" if sid.endswith(".GG.CD") else "CG"
        side = {"DECX": "foreign", "DECD": "domestic_all", "DLD1": "d1"}.get(sid.split(".")[2])
        m = re.fullmatch(r"YR(\d{4})Q([1-4])", r["time"] or "")
        if not (m and side):
            continue
        acc.setdefault((iso3, lvl), {}).setdefault(f"{m.group(1)}Q{m.group(2)}", {})[side] = r["value"] / 1e9
    out = {}
    for (iso3, lvl), ser in acc.items():
        if lvl == "CG" and any("foreign" in a and "domestic_all" in a for a in acc.get((iso3, "GG"), {}).values()):
            continue
        full = [(p, a) for p, a in sorted(ser.items()) if "domestic_all" in a and "foreign" in a]
        if not full:
            continue
        use_d1 = "d1" in full[-1][1] and full[-1][1]["d1"] >= full[-1][1]["foreign"]
        pts = []
        for p, a in full:
            if use_d1:
                if "d1" not in a or a["d1"] < a["foreign"]:
                    continue
                pts.append((p, {"domestic": a["d1"] - a["foreign"], "foreign": a["foreign"]}))
            else:
                pts.append((p, {"domestic": a["domestic_all"], "foreign": a["foreign"]}))
        if not pts:
            continue
        tot = pts[-1][1]["domestic"] + pts[-1][1]["foreign"]
        if tot < 1.0:            # implausible scale (e.g. Korea's QPSD rows are ~1000x too small): skip, say so
            continue
        lv = "General" if lvl == "GG" else "Central"
        basis = (f"{lv} government debt securities + loans (QPSD D1), nominal value; foreign = external creditors, "
                 "domestic = D1 - external" if use_d1 else
                 f"{lv} government gross debt (all instruments), nominal value, by residence of the creditor")
        rec = record(pts, ["domestic", "foreign"], "wb_qpsd", basis, "quarter", usd_of=lambda per, t: t)
        if rec:
            last = full[-1][1]
            rec["detail"] = {"level": lvl, "basis_d1": use_d1,
                             "foreign_pct_all_instruments": _r(last["foreign"] / (last["foreign"] + last["domestic_all"]) * 100)}
            out[iso3] = rec
    return out


def build_qeds(rows, debt=None):
    """{iso3: record} external general-government debt ($bn); foreign % only when debt.json gives the total."""
    acc = {}
    for r in rows:
        m = re.fullmatch(r"YR(\d{4})Q([1-4])", r["time"] or "")
        if m:
            acc.setdefault(r["country"][0], {})[f"{m.group(1)}Q{m.group(2)}"] = r["value"] / 1e9
    out = {}
    dc = (debt or {}).get("countries") or {}
    for iso3, ser in acc.items():
        if not ser:
            continue
        per = max(ser)
        fo = ser[per]
        tot = None
        d = (dc.get(iso3) or {}).get("series", {}).get("debt_usd_bn") or {}
        if d.get(per[:4]) is not None:
            tot = float(d[per[:4]])
        pct = {k: None for k in CONTRACT}
        usd = {k: None for k in CONTRACT}
        usd["foreign"] = _r(fo, 1)
        if tot and tot > fo:
            pct["foreign"] = _r(fo / tot * 100)
            pct["domestic"] = _r(100 - fo / tot * 100)
            usd["domestic"] = _r(tot - fo, 1)
        ago = ser.get(H.period_back(per))
        out[iso3] = {"as_of": per, "period_type": "quarter", "total_usd_bn": _r(tot, 1) if tot else None,
                     "pct": pct, "usd_bn": usd, "parts": ["domestic", "foreign"] if pct["foreign"] else [],
                     "history": [], "yoy": {"foreign_pp": None, "cb_pp": None,
                                            "foreign_usd_pct": _r((fo / ago - 1) * 100) if ago else None,
                                            "vs_period": H.period_back(per) if ago else None},
                     "source": "wb_qeds", "source_label": LABEL["wb_qeds"],
                     "basis": "Gross external debt position of general government (all instruments); the domestic "
                              "part = IMF total debt (debt.json) minus external, same year"}
    return out


# ============================================================================================ assemble
PRIORITY = ["us_buildup", "boj_fof", "eurostat_ggd", "gfs_fine", "wb_qpsd", "gfs_dom", "wb_qeds"]


def assemble(cands, maps, core_quarterly=True):
    """cands: {source_key: {iso3: record}} -> countries{} with the best record per country + cross_check."""
    countries = {}
    isos = set()
    for d in cands.values():
        isos |= set(d)
    for iso in sorted(isos):
        chosen = None
        for key in PRIORITY:
            rec = (cands.get(key) or {}).get(iso)
            if rec:
                chosen = (key, rec)
                break
        if not chosen:
            continue
        key, rec = chosen
        rec = dict(rec)
        rec.pop("_fine", None)
        cc = {}
        for k2 in PRIORITY:
            r2 = (cands.get(k2) or {}).get(iso)
            if r2 and k2 != key and r2.get("pct", {}).get("foreign") is not None:
                cc[r2["source"]] = {"as_of": r2["as_of"], "foreign_pct": r2["pct"]["foreign"]}
        rec["cross_check"] = cc
        rec["name"] = maps.get("name", {}).get(iso, iso)
        rec["core"] = iso in C.CORE_ISO3
        thin_history(rec, annual=not rec["core"])
        countries[iso] = rec
    return countries


def read_debt():
    return C.read_json(DEBT_JSON)


# ============================================================================================ fetch + run
def fetch_all():
    got, errs = {}, {}

    def grab(key, fn):
        try:
            got[key] = fn()
        except Exception as e:  # noqa: BLE001 — every source is optional
            errs[key] = f"{type(e).__name__}: {e}"[:200]

    grab("penny", lambda: H.get(PENNY_URL, "fd_debt_to_penny_hist", ttl_days=1))
    grab("soma", lambda: H.get(SOMA_URL, "nyfed_soma_summary", ttl_days=1))
    grab("tic3", lambda: H.get(TIC3_URL, "tic_slt_table3", ttl_days=1, fmt="text"))
    grab("tic5", lambda: H.get(TIC5_URL, "tic_slt_table5", ttl_days=1, fmt="text"))
    grab("tichis", lambda: H.get(TICHIS_URL, "tic_mfhhis01", ttl_days=7, fmt="text"))
    grab("boj", lambda: H.cached_fetch(BOJ_URL, "boj_fof_jgb", ttl_days=1))
    grab("estat", lambda: H.get(ESTAT_URL, "estat_gov_10dd_ggd_holders", ttl_days=7))
    grab("gfs", lambda: H.get(GFS_URL, "imf_gfs_sfcp", ttl_days=7, fmt="text"))

    def wb_pages(url, name):
        rows, page, pages = [], 1, 1
        while page <= pages:
            j = H.get(url.format(page=page), f"{name}_p{page}", ttl_days=7)
            meta = j if isinstance(j, dict) else {}
            pages = int(meta.get("pages") or 1)
            rows += H.wb_rows(j)
            page += 1
        return rows
    grab("qpsd", lambda: wb_pages(QPSD_URL, "wb_qpsd_creditor_d1"))
    grab("qeds", lambda: wb_pages(QEDS_URL, "wb_qeds_gg"))
    return got, errs


SOURCES = [
    ("US Treasury FiscalData — Debt to the Penny", PENNY_URL, "treasury", "fd_debt_to_penny_hist"),
    ("NY Fed — SOMA holdings summary", SOMA_URL, "nyfed", "nyfed_soma_summary"),
    ("US Treasury TIC — SLT Table 3 (Treasuries held by foreign residents)", TIC3_URL, "treasury", "tic_slt_table3"),
    ("US Treasury TIC — Table 5 Major Foreign Holders", TIC5_URL, "treasury", "tic_slt_table5"),
    ("US Treasury TIC — Major Foreign Holders history", TICHIS_URL, "treasury", "tic_mfhhis01"),
    ("Bank of Japan — Flow of Funds (time-series API)", BOJ_URL.split("&code=")[0], "Bank of Japan: free with "
     "attribution (BoJ time-series data terms)", "boj_fof_jgb"),
    ("Eurostat — gov_10dd_ggd (debt by holder sector)", ESTAT_URL, "eurostat", "estat_gov_10dd_ggd_holders"),
    ("IMF — GFS stocks and flows by counterparty (GFS_SFCP)", GFS_URL, "imf", "imf_gfs_sfcp"),
    ("World Bank — Quarterly Public Sector Debt", QPSD_URL.format(page=1), "worldbank", "wb_qpsd_creditor_d1_p1"),
    ("World Bank — Quarterly External Debt Statistics", QEDS_URL.format(page=1), "worldbank", "wb_qeds_gg_p1"),
]


def build(got, errs=None, maps=None, fx=None, debt=None):
    maps = maps or C.iso_maps()
    fx = fx or H.FX()
    notes, cands = [], {}
    if errs:
        notes += [f"source failed: {k} ({v})" for k, v in errs.items()]
    us = None
    if got.get("penny") and got.get("soma") and got.get("tic3"):
        rec, us = build_us(got["penny"], got["soma"], got["tic3"], got.get("tichis"), got.get("tic5"))
        if rec:
            cands["us_buildup"] = {"USA": rec}
    if got.get("boj"):
        rec = build_boj(H.boj_series(got["boj"]), fx)
        if rec:
            cands["boj_fof"] = {"JPN": rec}
    if got.get("estat"):
        cands["eurostat_ggd"] = build_eurostat(got["estat"], fx, maps)
    if got.get("gfs"):
        g = build_gfs(H.sdmx_series(got["gfs"]), fx)
        cands["gfs_fine"] = {k: v for k, v in g.items() if v.get("_fine")}
        cands["gfs_dom"] = {k: v for k, v in g.items() if not v.get("_fine")}
    if got.get("qpsd"):
        cands["wb_qpsd"] = build_qpsd(got["qpsd"])
    if got.get("qeds"):
        cands["wb_qeds"] = build_qeds(got["qeds"], debt)
    countries = assemble(cands, maps)
    no_split = [c["iso3"] for c in C.CORE if c["iso3"] not in countries
                or not countries[c["iso3"]].get("parts")]
    foreign_only = [c["iso3"] for c in C.CORE if c["iso3"] in countries and not countries[c["iso3"]].get("parts")]
    as_of = max((r["as_of"] for r in countries.values()), default=None)
    notes += [
        "IMF Sovereign Debt Investor Base (Arslanalp-Tsuda, six holder types incl. foreign official/banks/non-banks) "
        "is not used: no SDMX flow exists (api.imf.org dataflow list has none with 'investor'), and the www.imf.org "
        "dataset files return HTTP 403 to scripted clients from this host. Holder types therefore come from the "
        "national/official sources listed per country; foreign official vs private is split only for the US (TIC) "
        "and for GFS countries reporting foreign governments/international organisations.",
        "US: % of total public debt outstanding incl. intragovernmental holdings (Social Security and other trust "
        "funds); us.split also gives % of debt held by the public. TIC foreign holdings are custodian-based "
        "(Belgium/Luxembourg/Cayman/Ireland = custody centres) and long-term holdings are at market value while "
        "the debt total is at par; the US-private remainder absorbs that gap.",
        "Euro area (Eurostat): 'rest of the world' includes the ECB's own bond holdings and other euro-area "
        "investors (non-resident from each member's view); the national central bank's PSPP/PEPP holdings are in cb.",
        "Japan (BoJ Flow of Funds): bills + JGBs + FILP bonds at market value; foreign = 'Overseas'.",
        "World Bank QPSD rows for Korea are ~1000x too small (unit error at source) and are skipped; Korea uses IMF GFS.",
        "History: quarterly for the 22 core markets where the source is quarterly; one point per year otherwise; "
        f"from {HIST_START}. $ for non-USD sources via the Cockpit FX store (TradingView closes, from mid-2019).",
    ]
    if foreign_only:
        notes.append("foreign $ only (no total to divide by yet): " + ", ".join(foreign_only))
    sources = []
    st = H.status()
    for nm, url, lic, cache in SOURCES:
        s = C.source(nm, url, lic, retrieved=H.retrieved(cache))
        s["status"] = (st.get(cache) or {}).get("status", "not run")
        if (st.get(cache) or {}).get("error"):
            s["error"] = st[cache]["error"]
        sources.append(s)
    m = C.meta(sources, notes, as_of=as_of,
               coverage={"n_countries": len(countries),
                         "by_source": {k: sum(1 for r in countries.values() if r["source"] == k)
                                       for k in ("us_buildup", "boj_fof", "eurostat_ggd", "imf_gfs_sfcp",
                                                 "wb_qpsd", "wb_qeds")},
                         "core_without_split": no_split})
    return {"meta": m, "countries": countries, "us": us or {}}


def run(offline=False, out=OUT):
    if offline:
        C.set_offline(True)
    got, errs = fetch_all()
    if not got:
        print("holders: every source failed; keeping the last good file", file=sys.stderr)
        return None
    obj = build(got, errs, debt=read_debt())
    if not obj["countries"]:
        print("holders: no country built; keeping the last good file", file=sys.stderr)
        return None
    C.write_json(obj, out)
    return obj


def summary(obj):
    c = obj["countries"]
    lines = []
    us = obj.get("us") or {}
    sp = us.get("split") or {}
    tic = us.get("tic") or {}
    if sp:
        lines.append(f"USA {sp['as_of']}: total {sp['total']:.0f} bn; Fed {sp['usd_bn']['cb']:.0f} "
                     f"({sp['pct_of_total']['cb']:.1f}%), intragov {sp['usd_bn']['intragov']:.0f}, foreign "
                     f"{sp['usd_bn']['for_official'] + sp['usd_bn']['for_private']:.0f} "
                     f"({sp['foreign_pct_of_total']:.1f}% of total, {sp['foreign_pct_of_public']:.1f}% of public)")
    for h in (tic.get("holders") or [])[:3]:
        lines.append(f"  TIC {h['iso3']} {h['usd_bn']} bn (12m {h['d12m_pct']}%)")
    for iso in ("JPN", "ITA", "DEU", "GBR", "IND", "BRA", "CHN"):
        r = c.get(iso)
        if r:
            lines.append(f"{iso} {r['as_of']} [{r['source']}]: foreign {r['pct'].get('foreign')}% cb {r['pct'].get('cb')}%"
                         f" total ${r['total_usd_bn']} bn")
        else:
            lines.append(f"{iso}: no split")
    lines.append(f"countries {len(c)}; core without split: {obj['meta']['coverage']['core_without_split']}")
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
