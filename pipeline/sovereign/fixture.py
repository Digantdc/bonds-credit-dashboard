"""Sovereign tab — synthetic fixtures for building and testing the UI before the live pipeline lands.

Writes web/data/sovereign_fixture/{debt,curves,holders,bilateral}.json exactly in the shape of the data contract
(SOVEREIGN_DEBT_STATE.md § Data contract): 8 detailed countries (USA JPN ITA DEU GBR IND CHN BRA) plus 30 filler
countries with plausible, deterministic numbers. Every number here is MADE UP around real orders of magnitude
(US total public debt ≈ $40.4 tn, Japan ≈ $1.19 tn and China ≈ $0.7 tn of Treasuries) — never publish these files
as data. The real files live in web/data/sovereign/ and are written by debt.py / curves.py / holders.py /
bilateral.py; this script never touches that directory.

    python3 pipeline/sovereign/fixture.py            # → web/data/sovereign_fixture/
    python3 pipeline/sovereign/fixture.py --out DIR  # anywhere else (tests)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "data" / "sovereign_fixture"
AS_OF = "2026-10-23"
GEN = "2026-10-25T20:00:00+08:00"
YEARS = list(range(2000, 2032))
LAST_ACTUAL = 2025
NOTE = "FIXTURE — synthetic numbers for UI development (pipeline/sovereign/fixture.py); not data."

# iso3, iso2, name, region, core, ccy, gdp25 $bn, debt25 %GDP, int25 %GDP, rev %GDP, real g, infl, pb25, y10, d1y10 bp,
# s2s10 bp, (cb, dom_banks, dom_nonbanks, for_official, for_banks, for_nonbanks) % or None, eu
C = [
    ("USA", "US", "United States", "Americas", True, "USD", 30500, 122.5, 4.0, 30.5, 1.9, 2.8, -3.6, 4.08, -22, 55, (12.9, 6.0, 53.2, 12.0, 3.0, 12.9), False),
    ("JPN", "JP", "Japan", "Asia-Pacific", True, "JPY", 4190, 232.7, 1.5, 37.8, 0.6, 2.4, -1.4, 1.72, 62, 72, (46.0, 15.0, 27.0, 3.0, 3.0, 6.0), False),
    ("ITA", "IT", "Italy", "Europe", True, "EUR", 2420, 136.8, 3.9, 47.5, 0.6, 1.7, 0.9, 3.42, -18, 118, (21.5, 18.0, 32.0, 5.5, 8.0, 15.0), True),
    ("DEU", "DE", "Germany", "Europe", True, "EUR", 4900, 64.2, 0.9, 46.7, 0.4, 2.2, -1.8, 2.62, 22, 68, (18.0, 14.0, 20.0, 18.0, 12.0, 18.0), True),
    ("GBR", "GB", "United Kingdom", "Europe", True, "GBP", 3850, 103.4, 3.6, 40.8, 1.2, 3.4, -1.2, 4.55, 8, 66, (24.0, 9.0, 39.0, 9.0, 6.0, 13.0), False),
    ("IND", "IN", "India", "Asia-Pacific", True, "INR", 4130, 81.4, 5.3, 19.8, 6.4, 3.0, -2.4, 6.38, -42, 76, (12.5, 38.0, 45.5, 1.0, 1.5, 1.5), False),
    ("CHN", "CN", "China", "Asia-Pacific", True, "CNY", 19500, 96.3, 1.6, 25.6, 4.6, 0.2, -6.7, 1.82, 15, 38, (6.0, 66.0, 25.0, 1.5, 0.8, 0.7), False),
    ("BRA", "BR", "Brazil", "Americas", False, "BRL", 2300, 92.0, 7.9, 41.0, 2.2, 5.0, -0.4, None, 0, 0, (14.0, 30.0, 46.0, 1.5, 2.5, 6.0), False),
    # core fillers
    ("KOR", "KR", "Korea", "Asia-Pacific", True, "KRW", 1850, 53.0, 1.0, 23.0, 1.8, 2.0, 0.2, 3.05, 12, 48, (4.0, 30.0, 45.0, 9.0, 4.0, 8.0), False),
    ("HKG", "HK", "Hong Kong SAR", "Asia-Pacific", True, "HKD", 410, 10.2, 0.2, 20.0, 2.4, 1.8, -3.1, 3.20, -35, 40, None, False),
    ("TWN", "TW", "Taiwan", "Asia-Pacific", True, "TWD", 820, 27.0, 0.4, 16.0, 3.0, 1.6, 0.5, 1.45, -8, 22, None, False),
    ("CAN", "CA", "Canada", "Americas", True, "CAD", 2250, 110.0, 2.5, 41.0, 1.5, 2.1, -0.8, 3.15, -12, 62, (7.0, 22.0, 40.0, 12.0, 6.0, 13.0), False),
    ("SGP", "SG", "Singapore", "Asia-Pacific", True, "SGD", 560, 175.0, 0.9, 17.0, 2.6, 1.0, 2.2, 2.05, -38, 25, None, False),
    ("FRA", "FR", "France", "Europe", True, "EUR", 3250, 116.0, 2.1, 51.5, 0.8, 1.2, -3.3, 3.45, 25, 112, (19.0, 14.0, 21.0, 16.0, 12.0, 18.0), True),
    ("CHE", "CH", "Switzerland", "Europe", True, "CHF", 950, 37.0, 0.3, 32.0, 1.2, 0.3, 0.6, 0.35, -18, 42, None, False),
    ("NLD", "NL", "Netherlands", "Europe", True, "EUR", 1250, 44.0, 0.6, 43.0, 1.3, 2.9, -1.4, 2.85, 14, 74, None, True),
    ("ESP", "ES", "Spain", "Europe", True, "EUR", 1800, 101.0, 2.4, 42.0, 2.5, 2.4, -0.4, 3.15, -6, 108, (25.0, 20.0, 15.0, 8.0, 12.0, 20.0), True),
    ("SWE", "SE", "Sweden", "Europe", True, "SEK", 640, 33.0, 0.4, 47.0, 1.6, 1.0, -0.6, 2.60, 18, 72, None, True),
    ("DNK", "DK", "Denmark", "Europe", True, "DKK", 430, 30.0, 0.5, 52.0, 2.4, 1.9, 2.6, 2.45, 6, 58, None, True),
    ("NOR", "NO", "Norway", "Europe", True, "NOK", 520, 43.0, 0.7, 56.0, 1.4, 2.7, -9.0, 3.90, 2, 6, None, False),
    ("POL", "PL", "Poland", "Europe", True, "PLN", 980, 59.0, 2.6, 41.0, 3.1, 3.6, -3.9, 5.40, -28, 70, None, True),
    ("FIN", "FI", "Finland", "Europe", True, "EUR", 320, 82.0, 1.1, 52.0, 0.9, 1.6, -2.6, 2.95, 15, 92, None, True),
    ("AUS", "AU", "Australia", "Asia-Pacific", True, "AUD", 1830, 50.0, 1.3, 36.0, 1.9, 2.6, -1.0, 4.35, 2, 78, (8.0, 12.0, 30.0, 25.0, 8.0, 17.0), False),
    # non-core fillers
    ("MEX", "MX", "Mexico", "Americas", False, "MXN", 1880, 58.0, 3.6, 26.0, 0.8, 3.7, 0.4, None, 0, 0, (6.0, 30.0, 52.0, 2.0, 2.0, 8.0), False),
    ("ZAF", "ZA", "South Africa", "Middle East & Africa", False, "ZAR", 410, 77.0, 5.2, 27.5, 1.1, 3.4, 0.9, None, 0, 0, (2.0, 22.0, 51.0, 3.0, 4.0, 18.0), False),
    ("TUR", "TR", "Türkiye", "Europe", False, "TRY", 1450, 25.0, 3.1, 31.0, 3.0, 30.0, -1.1, None, 0, 0, None, False),
    ("IDN", "ID", "Indonesia", "Asia-Pacific", False, "IDR", 1470, 40.0, 2.4, 14.5, 4.9, 2.0, -0.4, None, 0, 0, (14.0, 28.0, 43.0, 4.0, 2.0, 9.0), False),
    ("ARG", "AR", "Argentina", "Americas", False, "ARS", 640, 79.0, 3.0, 17.0, 4.5, 30.0, 1.5, None, 0, 0, None, False),
    ("EGY", "EG", "Egypt", "Middle East & Africa", False, "EGP", 350, 88.0, 9.5, 21.0, 4.0, 14.0, 3.5, None, 0, 0, None, False),
    ("SAU", "SA", "Saudi Arabia", "Middle East & Africa", False, "SAR", 1150, 30.0, 1.0, 30.0, 4.0, 2.0, -2.5, None, 0, 0, None, False),
    ("GRC", "GR", "Greece", "Europe", False, "EUR", 270, 147.0, 3.0, 49.0, 2.0, 2.4, 2.8, None, 0, 0, None, True),
    ("PRT", "PT", "Portugal", "Europe", False, "EUR", 310, 92.0, 2.0, 44.0, 1.9, 2.1, 2.3, None, 0, 0, None, True),
    ("BEL", "BE", "Belgium", "Europe", False, "EUR", 680, 106.0, 2.1, 50.0, 1.0, 2.6, -2.6, None, 0, 0, None, True),
    ("AUT", "AT", "Austria", "Europe", False, "EUR", 540, 82.0, 1.4, 50.0, 0.7, 2.9, -2.7, None, 0, 0, None, True),
    ("IRL", "IE", "Ireland", "Europe", False, "EUR", 620, 36.0, 0.8, 22.0, 3.0, 1.8, 2.5, None, 0, 0, None, True),
    ("NZL", "NZ", "New Zealand", "Asia-Pacific", False, "NZD", 260, 53.0, 1.8, 36.0, 1.0, 2.5, -2.0, None, 0, 0, None, False),
    ("THA", "TH", "Thailand", "Asia-Pacific", False, "THB", 540, 64.0, 1.6, 20.0, 2.0, 0.5, -2.4, None, 0, 0, None, False),
    ("MYS", "MY", "Malaysia", "Asia-Pacific", False, "MYR", 470, 69.0, 2.2, 17.0, 4.5, 1.8, -1.6, None, 0, 0, None, False),
]
FIELDS = ("iso3 iso2 name region core ccy gdp debt intr rev rg infl pb y10 d1y s2s10 holders eu").split()
ROWS = [dict(zip(FIELDS, c)) for c in C]

TENORS = ["01Y", "02Y", "03Y", "05Y", "10Y", "20Y", "30Y"]
MISSING_TENORS = {"HK": {"20Y", "30Y"}, "TW": {"01Y", "03Y"}, "SG": {"01Y"}, "IN": {"20Y"}, "PL": {"20Y", "30Y"},
                  "FI": {"01Y"}, "NO": {"20Y", "30Y"}, "DK": {"01Y", "20Y"}, "SE": {"01Y", "20Y", "30Y"}}


def r1(v, d=1):
    return None if v is None else round(v, d)


def interp(year, anchors):
    """piecewise-linear through {year: value} anchors, flat outside"""
    ks = sorted(anchors)
    if year <= ks[0]:
        return anchors[ks[0]]
    if year >= ks[-1]:
        return anchors[ks[-1]]
    for a, b in zip(ks, ks[1:]):
        if a <= year <= b:
            return anchors[a] + (anchors[b] - anchors[a]) * (year - a) / (b - a)
    return anchors[ks[-1]]


def debt_country(c, rnd):
    d25, i25 = c["debt"], c["intr"]
    covid = 12 if c["region"] in ("Americas", "Europe") else 9
    if c["iso3"] in ("CHN", "IND"):
        covid = 10
    d_anch = {2000: d25 * (0.62 if c["iso3"] not in ("ITA", "GRC", "BEL") else 0.88), 2007: d25 * 0.66,
              2009: d25 * 0.78, 2019: d25 - covid - 2, 2020: d25 + covid * 0.45, 2022: d25 - 2.5, 2024: d25 - 1.1,
              2025: d25, 2031: d25 + (6 if c["pb"] < -2 else -3 if c["pb"] > 1 else 2)}
    if c["iso3"] == "JPN":
        d_anch.update({2000: 140, 2007: 175, 2009: 200, 2019: 236, 2020: 258, 2022: 256, 2024: 236.0, 2031: 225})
    if c["iso3"] == "USA":
        d_anch.update({2000: 54, 2007: 64, 2009: 86, 2019: 108, 2020: 132, 2022: 120, 2024: 121.0, 2031: 129})
    i_anch = {2000: i25 * (1.7 if c["iso3"] in ("ITA", "GRC", "BEL", "BRA") else 1.25), 2012: i25 * 1.05,
              2021: i25 * 0.72, 2024: i25 * 0.95, 2025: i25, 2031: i25 * 1.12}
    if c["iso3"] == "JPN":
        i_anch.update({2000: 2.6, 2012: 1.9, 2021: 1.1, 2024: 1.3, 2031: 2.3})
    if c["iso3"] == "USA":
        i_anch.update({2000: 3.6, 2012: 2.6, 2021: 2.8, 2024: 3.85, 2031: 4.5})
    series = {k: {} for k in ("gdp_usd_bn", "debt_gdp", "debt_usd_bn", "net_debt_gdp", "balance_gdp", "primary_balance_gdp",
                              "revenue_gdp", "expenditure_gdp", "interest_gdp", "interest_rev_pct", "eff_rate", "real_growth",
                              "inflation", "nominal_growth", "r_minus_g", "debt_stab_pb", "fiscal_gap")}
    g_usd = (1 + c["rg"] / 100) * (1 + min(c["infl"], 6) / 100) - 1
    for y in YEARS:
        wob = rnd.uniform(-0.6, 0.6) if y < LAST_ACTUAL else 0.0
        d = interp(y, d_anch) + wob
        i = max(0.05, interp(y, i_anch) + (rnd.uniform(-0.05, 0.05) if y < LAST_ACTUAL else 0))
        rg = c["rg"] + (-6.5 if y == 2020 else 3.0 if y == 2021 else 0) + (rnd.uniform(-0.8, 0.8) if y < LAST_ACTUAL else 0)
        inf = c["infl"] + (4.5 if y == 2022 else 2.2 if y == 2023 else 0) + (rnd.uniform(-0.4, 0.4) if y < LAST_ACTUAL else 0)
        pb = c["pb"] + (-6.0 if y == 2020 else -2.5 if y == 2021 else 0) + (rnd.uniform(-0.5, 0.5) if y < LAST_ACTUAL else 0)
        if y > LAST_ACTUAL:
            pb = c["pb"] + 0.15 * (y - LAST_ACTUAL)
        gdp = c["gdp"] * (1 + g_usd) ** (y - LAST_ACTUAL) * (0.95 if y == 2020 else 1)
        rev = c["rev"] + (rnd.uniform(-0.6, 0.6) if y != LAST_ACTUAL else 0)
        bal = pb - i
        series["gdp_usd_bn"][y] = round(gdp, 1)
        series["debt_gdp"][y] = round(d, 1)
        series["debt_usd_bn"][y] = round(d * gdp / 100, 1)
        series["net_debt_gdp"][y] = round(d * (0.55 if c["iso3"] in ("JPN", "NOR", "SGP") else 0.82), 1)
        series["primary_balance_gdp"][y] = round(pb, 2)
        series["balance_gdp"][y] = round(bal, 2)
        series["revenue_gdp"][y] = round(rev, 1)
        series["expenditure_gdp"][y] = round(rev - bal, 1)
        series["interest_gdp"][y] = round(i, 2)
        series["interest_rev_pct"][y] = round(i / rev * 100, 1)
        series["real_growth"][y] = round(rg, 2)
        series["inflation"][y] = round(inf, 2)
        series["nominal_growth"][y] = round(((1 + rg / 100) * (1 + inf / 100) - 1) * 100, 2)
    for y in YEARS[1:]:
        g = series["nominal_growth"][y] / 100
        d_prev = series["debt_gdp"][y - 1]
        # eff_rate_t = interest_gdp_t / debt_gdp_{t-1} × (1 + g_t): interest over last year's stock, in local terms
        eff = series["interest_gdp"][y] / d_prev * (1 + g) * 100
        rmg = eff - g * 100
        stab = (rmg / 100) / (1 + g) * d_prev
        series["eff_rate"][y] = round(eff, 2)
        series["r_minus_g"][y] = round(rmg, 2)
        series["debt_stab_pb"][y] = round(stab, 2)
        series["fiscal_gap"][y] = round(stab - series["primary_balance_gdp"][y], 2)
    series = {k: {str(y): v for y, v in sorted(s.items())} for k, s in series.items()}
    S = lambda k, y: series[k].get(str(y))
    y1, y0 = LAST_ACTUAL, LAST_ACTUAL - 1
    g1 = S("nominal_growth", y1) / 100
    out = {
        "iso2": c["iso2"], "name": c["name"], "region": c["region"], "core": c["core"], "ccy": c["ccy"],
        "last_actual_year": LAST_ACTUAL, "series": series,
        "basis": {"interest_gdp": "imf_ie" if c["core"] else "derived_pb_minus_ob", "debt_gdp": "imf_weo"},
        "yoy": {
            "debt_gdp_pp": r1(S("debt_gdp", y1) - S("debt_gdp", y0), 2),
            "debt_usd_pct": r1((S("debt_usd_bn", y1) / S("debt_usd_bn", y0) - 1) * 100, 2),
            "debt_lcu_pct": r1((S("debt_gdp", y1) / S("debt_gdp", y0) * (1 + g1) - 1) * 100, 2),
            "interest_gdp_pp": r1(S("interest_gdp", y1) - S("interest_gdp", y0), 2),
            "interest_pct": r1((S("interest_gdp", y1) / S("interest_gdp", y0) * (1 + g1) - 1) * 100, 2),
        },
        "securities_usd_bn": round(S("debt_usd_bn", y1) * (0.82 if c["iso3"] != "CHN" else 0.6), 1) if c["core"] else None,
    }
    if c["eu"]:
        d = S("debt_gdp", y1)
        out["structure"] = {
            "maturity_buckets": {"<1Y": round(d * 0.14, 1), "1-5Y": round(d * 0.33, 1), "5-10Y": round(d * 0.27, 1), ">10Y": round(d * 0.26, 1)},
            "apparent_cost": round(S("eff_rate", y1) * 0.97, 2),
            "fx_share_pct": {"POL": 21.5, "SWE": 12.0, "DNK": 4.2}.get(c["iso3"], round(rnd.uniform(0.1, 1.5), 1)),
            "guarantees_gdp": round(rnd.uniform(0.5, 9.0), 1),
            "as_of": "2025",
        }
    return out


def us_extras():
    monthly = []
    d = dt.date(2024, 10, 1)
    for k in range(24):
        m = (d.month - 1 + k) % 12 + 1
        y = d.year + (d.month - 1 + k) // 12
        base = 88 + k * 0.9 + (28 if m in (6, 12) else 0)          # semi-annual coupon months run larger
        monthly.append([f"{y:04d}-{m:02d}", round(base, 1)])
    return {
        "total": 40440.0, "held_public": 32595.0, "intragov": 7845.0, "as_of": "2026-10-22",
        "interest_fytd": 1216.4, "interest_fytd_as_of": "2026-09-30", "interest_monthly": monthly,
        "avg_rate": {"bills": 3.92, "notes": 3.21, "bonds": 3.48, "tips": 1.12, "total_marketable": 3.39},
        "mspd": {"bills": 6420.0, "notes": 15180.0, "bonds": 5310.0, "tips": 2110.0, "frn": 655.0},
        "soma": {"treasuries_usd_bn": 4185.0, "as_of": "2026-10-22"},
    }


def build_debt(rnd):
    countries = {}
    for c in ROWS:
        countries[c["iso3"]] = debt_country(c, rnd)
    countries["USA"]["us"] = us_extras()
    by_region = {}
    tot = 0.0
    for v in countries.values():
        x = v["series"]["debt_usd_bn"].get(str(LAST_ACTUAL))
        if x is None:
            continue
        tot += x
        by_region[v["region"]] = round(by_region.get(v["region"], 0) + x, 1)
    return {
        "meta": meta("debt", ["IMF DataMapper (WEO, Fiscal Monitor, HPD)", "US Treasury FiscalData", "Eurostat gov_10dd"]),
        "countries": countries,
        "world": {"total_debt_usd_bn": round(tot, 1), "by_region": by_region, "n": len(countries), "year": LAST_ACTUAL},
    }


def meta(name, sources):
    lic = {"IMF": "free with attribution", "US Treasury": "public domain", "Eurostat": "CC BY 4.0", "World Bank": "CC BY 4.0",
           "BIS": "free with attribution", "TradingView": "Cockpit store", "TIC": "public domain", "NY Fed": "public"}
    return {
        "generated": GEN, "as_of": AS_OF, "fixture": True,
        "sources": [{"name": s, "url": "https://example.invalid/fixture", "retrieved": AS_OF,
                     "licence": next((v for k, v in lic.items() if s.startswith(k)), "see source")} for s in sources],
        "notes": [NOTE, f"{name}.json shape follows SOVEREIGN_DEBT_STATE.md § Data contract."],
    }


# ---------------------------------------------------------------- curves
def fridays(start, end):
    d = start + dt.timedelta(days=(4 - start.weekday()) % 7)
    while d <= end:
        yield d
        d += dt.timedelta(days=7)


def curve_market(c, debt, rnd):
    y10 = c["y10"]
    s210 = c["s2s10"] / 100
    # level path relative to today (template), per-country shape for JPN / CHN / CHE
    rel = {2015.75: -1.9, 2020.6: -3.3, 2022.8: -0.3, 2023.8: 0.55, 2024.7: -0.45, 2025.8: 0.0, 2026.81: 0.0}
    if c["iso2"] == "JP":
        rel = {2015.75: -1.4, 2020.6: -1.72, 2022.8: -1.47, 2023.8: -0.9, 2024.7: -0.85, 2025.8: -0.62, 2026.81: 0.0}
    elif c["iso2"] == "CN":
        rel = {2015.75: 1.25, 2020.6: 1.1, 2022.8: 0.95, 2023.8: 0.85, 2024.7: 0.35, 2025.8: -0.15, 2026.81: 0.0}
    elif c["iso2"] == "CH":
        rel = {2015.75: -0.4, 2020.6: -0.9, 2022.8: 0.9, 2023.8: 0.75, 2024.7: 0.1, 2025.8: 0.18, 2026.81: 0.0}
    # make the 1Y change match d1y exactly at the end
    rel[2025.8] = -c["d1y"] / 100
    slope = {2015.75: 1.15, 2020.6: 0.55, 2022.8: -0.45, 2023.8: -0.3, 2024.7: 0.12, 2025.8: s210 - 0.15, 2026.81: s210}
    s1030 = {2015.75: 0.6, 2020.6: 0.75, 2022.8: 0.1, 2023.8: 0.15, 2024.7: 0.35, 2025.8: 0.45, 2026.81: 0.55}
    if c["iso2"] == "JP":
        s1030 = {k: v + 0.9 for k, v in s1030.items()}
    weeks = list(fridays(dt.date(2015, 10, 2), dt.date(2026, 10, 23)))
    hist = []
    n1, n2, n3 = 0.0, 0.0, 0.0
    for i, d in enumerate(weeks):
        t = d.year + (d.timetuple().tm_yday - 1) / 365.25
        last = i == len(weeks) - 1
        n1 = 0.0 if last else n1 * 0.9 + rnd.gauss(0, 0.035)
        n2 = 0.0 if last else n2 * 0.9 + rnd.gauss(0, 0.03)
        n3 = 0.0 if last else n3 * 0.9 + rnd.gauss(0, 0.025)
        l10 = y10 + interp(t, rel) + n1
        if c["iso2"] in ("JP", "CH"):
            l10 = max(-0.6, l10)
        l02 = l10 - interp(t, slope) + n2
        l30 = l10 + interp(t, s1030) + n3
        hist.append([d.isoformat(), round(l02, 3), round(l10, 3), None if c["iso2"] in ("HK", "PL", "NO", "SE") else round(l30, 3)])
    def chg(col, back):
        a, b = hist[-1][col], hist[-1 - back][col] if len(hist) > back else None
        return None if a is None or b is None else round((a - b) * 100, 1)
    y02, y30 = hist[-1][1], hist[-1][3]
    lvl = {"01Y": y02 - 0.12 * (1 if s210 > 0 else -1), "02Y": y02, "03Y": y02 + s210 * 0.12, "05Y": y02 + s210 * 0.38,
           "10Y": y10, "20Y": y10 + ((y30 or y10 + 0.5) - y10) * 0.7, "30Y": y30}
    col_of = {"02Y": 1, "10Y": 2, "30Y": 3}
    tenors = {}
    for tn in TENORS:
        if tn in MISSING_TENORS.get(c["iso2"], set()) or lvl.get(tn) is None:
            continue
        if tn in col_of:
            ch = {f"d{k}_bp": chg(col_of[tn], b) for k, b in (("1w", 1), ("1m", 4), ("3m", 13), ("1y", 52))}
        else:
            ref = chg(2, 52) or 0
            ch = {"d1w_bp": round(rnd.uniform(-6, 6), 1), "d1m_bp": round(rnd.uniform(-15, 15), 1),
                  "d3m_bp": round(rnd.uniform(-30, 30), 1), "d1y_bp": round(ref * rnd.uniform(0.7, 1.2), 1)}
        tenors[tn] = {"y": round(lvl[tn], 3), **ch, "suspect": c["iso2"] == "TW" and tn == "30Y"}
    t2, t10, t5, t30 = (tenors.get(k, {}).get("y") for k in ("02Y", "10Y", "05Y", "30Y"))
    bp = lambda a, b: None if a is None or b is None else round((a - b) * 100, 1)
    infl = debt["series"]["inflation"][str(LAST_ACTUAL)]
    return {
        "name": c["name"], "as_of": AS_OF, "tenors": tenors,
        "slopes": {"s2s10": bp(t10, t2), "s5s30": bp(t30, t5), "s2s30": bp(t30, t2),
                   "s2s10_d1y_bp": None if chg(2, 52) is None or chg(1, 52) is None else round(chg(2, 52) - chg(1, 52), 1)},
        "real_10y": round(y10 - infl, 2),
        "hist": {"weekly": hist},
    }


def spearman(xs, ys):
    pts = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    n = len(pts)
    if n < 3:
        return None, n
    def ranks(v):
        o = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        for k, i in enumerate(o):
            r[i] = k + 1.0
        return r
    rx, ry = ranks([p[0] for p in pts]), ranks([p[1] for p in pts])
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return round(num / den, 3) if den else None, n


def build_curves(debt, rnd):
    markets, wedge, by_country, points = {}, {}, {}, []
    for c in ROWS:
        if c["y10"] is None:
            continue
        dc = debt["countries"][c["iso3"]]
        m = curve_market(c, dc, rnd)
        markets[c["iso2"]] = m
        eff = dc["series"]["eff_rate"][str(LAST_ACTUAL)]
        d25 = dc["series"]["debt_gdp"][str(LAST_ACTUAL)]
        wedge[c["iso2"]] = {"y10": c["y10"], "eff_rate": eff, "wedge_bp": round((c["y10"] - eff) * 100, 1),
                            "interest_now_gdp": dc["series"]["interest_gdp"][str(LAST_ACTUAL)],
                            "interest_repriced_gdp": round(d25 * c["y10"] / 100, 2)}
        first = 2001 if c["iso2"] in ("US", "JP", "DE", "GB", "IT", "FR", "CA", "AU") else 2008
        by_country[c["iso2"]] = {tn: {"r": round(rnd.uniform(-0.45, 0.6), 2), "n": LAST_ACTUAL - first,
                                      "years": [first, LAST_ACTUAL]} for tn in ("02Y", "05Y", "10Y", "30Y") if tn in m["tenors"]}
        points.append({"iso3": c["iso3"], "debt_gdp": d25, "y10": c["y10"], "real_10y": m["real_10y"]})
    core = [p for p in points if next(r for r in ROWS if r["iso3"] == p["iso3"])["core"]]
    fshare = {r["iso3"]: sum(r["holders"][3:]) if r["holders"] else None for r in ROWS}
    s1, n = spearman([p["debt_gdp"] for p in core], [p["y10"] for p in core])
    s2, _ = spearman([p["debt_gdp"] for p in core], [p["real_10y"] for p in core])
    s3, _ = spearman([fshare.get(p["iso3"]) for p in core], [p["y10"] for p in core])
    return {
        "meta": meta("curves", ["TradingView government benchmarks (Cockpit store)", "IMF DataMapper (inflation)"]),
        "markets": markets,
        "corr": {"cross_section": {"latest_year": LAST_ACTUAL, "n": n, "spearman_debt_vs_10y": s1, "spearman_debt_vs_real10y": s2,
                                   "spearman_foreign_vs_10y": s3, "points": points},
                 "by_country": by_country},
        "wedge": wedge,
    }


# ---------------------------------------------------------------- holders
HK = ("cb", "dom_banks", "dom_nonbanks", "for_official", "for_banks", "for_nonbanks")


def quarters(y0, y1, q1):
    for y in range(y0, y1 + 1):
        for q in range(1, 5):
            if y == y1 and q > q1:
                return
            yield y, q


def holder_country(c, debt, rnd):
    now = list(c["holders"])
    start = list(now)
    if c["iso3"] == "JPN":
        start = [28.0, 30.0, 32.0, 3.0, 2.0, 5.0]
    elif c["iso3"] == "USA":
        start = [12.0, 4.0, 50.0, 22.0, 2.0, 10.0]
    elif c["iso3"] in ("ITA", "DEU", "FRA", "ESP"):
        start = [4.0, now[1] + 6, now[2] + 4, now[3] + 3, now[4] + 2, now[5] - 2]
    elif c["iso3"] == "GBR":
        start = [25.0, 8.0, 38.0, 12.0, 5.0, 12.0]
    peak = [max(a, b) * (1.18 if k == 0 else 1.0) for k, (a, b) in enumerate(zip(start, now))]
    hist = []
    qs = list(quarters(2015, 2026, 2))
    for i, (y, q) in enumerate(qs):
        t = i / (len(qs) - 1)
        last = i == len(qs) - 1
        v = []
        for k in range(6):
            base = interp(t, {0: start[k], 0.6: peak[k], 1: now[k]}) if k == 0 else interp(t, {0: start[k], 1: now[k]})
            v.append(max(0.1, base + (0 if last else rnd.uniform(-0.4, 0.4))))
        s = sum(v)
        v = [x / s * 100 for x in v]
        dusd = debt["series"]["debt_usd_bn"].get(str(y)) or debt["series"]["debt_usd_bn"][str(LAST_ACTUAL)]
        pct = {k: round(x, 2) for k, x in zip(HK, v)}
        pct["domestic"] = round(sum(v[:3]), 2)
        pct["foreign"] = round(sum(v[3:]), 2)
        tot = dusd * 0.86
        hist.append({"period": f"{y}Q{q}", "pct": pct, "usd_bn": {k: round(p / 100 * tot, 1) for k, p in pct.items()}})
    cur, ago = hist[-1], hist[-5]
    return {
        "as_of": "2026-06-30", "total_usd_bn": round(sum(cur["usd_bn"][k] for k in HK), 1), "pct": cur["pct"],
        "usd_bn": cur["usd_bn"], "history": hist,
        "yoy": {"foreign_pp": round(cur["pct"]["foreign"] - ago["pct"]["foreign"], 2),
                "cb_pp": round(cur["pct"]["cb"] - ago["pct"]["cb"], 2),
                "foreign_usd_pct": round((cur["usd_bn"]["foreign"] / ago["usd_bn"]["foreign"] - 1) * 100, 2)},
        "source": "IMF sovereign investor base (fixture)" if c["iso3"] != "USA" else "FiscalData + SOMA + TIC (fixture)",
    }


TIC = [  # iso3, name, usd_bn now, a year ago, official share %
    ("JPN", "Japan", 1190, 1122, 93), ("GBR", "United Kingdom", 880, 765, 22), ("CHN", "China, Mainland", 700, 761, 96),
    ("CYM", "Cayman Islands", 425, 356, 0), ("LUX", "Luxembourg", 418, 380, 9), ("CAN", "Canada", 432, 352, 31),
    ("BEL", "Belgium", 402, 348, 18), ("FRA", "France", 372, 334, 12), ("IRL", "Ireland", 338, 323, 6),
    ("CHE", "Switzerland", 300, 297, 58), ("TWN", "Taiwan", 291, 287, 87), ("SGP", "Singapore", 262, 240, 70),
    ("HKG", "Hong Kong", 252, 236, 60), ("IND", "India", 228, 232, 98), ("BRA", "Brazil", 219, 225, 95),
    ("NOR", "Norway", 201, 168, 85), ("SAU", "Saudi Arabia", 131, 136, 96), ("KOR", "Korea", 128, 118, 82),
    ("DEU", "Germany", 110, 95, 38), ("ISR", "Israel", 108, 85, 80), ("AUS", "Australia", 84, 70, 44),
    ("MEX", "Mexico", 82, 71, 90), ("NLD", "Netherlands", 79, 73, 20), ("THA", "Thailand", 78, 76, 92),
    ("OTH", "All other", 1210, 1130, 55),
]
CUSTODIAL = {"CYM", "LUX", "BEL", "IRL"}


def build_holders(debt, rnd):
    countries = {}
    for c in ROWS:
        if c["holders"]:
            countries[c["iso3"]] = holder_country(c, debt["countries"][c["iso3"]], rnd)
    # two countries with a domestic / foreign split only (no 6-type detail) to exercise that path
    for iso3, f in (("HKG", 28.0), ("SGP", 3.0)):
        countries[iso3] = {"as_of": "2026-06-30", "total_usd_bn": debt["countries"][iso3]["series"]["debt_usd_bn"][str(LAST_ACTUAL)],
                           "pct": {"domestic": 100 - f, "foreign": f}, "usd_bn": {}, "history": [], "yoy": {"foreign_pp": 0.4},
                           "source": "BIS debt securities (fixture)"}
    tot_now = sum(t[2] for t in TIC)
    tot_ago = sum(t[3] for t in TIC)
    off = sum(t[2] * t[4] / 100 for t in TIC)
    holders = [{"iso3": i, "name": n, "usd_bn": float(u), "y_ago": float(a), "d12m_pct": round((u / a - 1) * 100, 1),
                "official_pct": float(o), "custodial": i in CUSTODIAL} for i, n, u, a, o in TIC]
    hist = {}
    for i, n, u, a, o in TIC[:12]:
        pts = []
        for k in range(25):
            m = dt.date(2024, 8, 1)
            yy, mm = m.year + (m.month - 1 + k) // 12, (m.month - 1 + k) % 12 + 1
            v = a + (u - a) * max(0, k - 12) / 12 if k >= 12 else a * (0.97 + 0.03 * k / 12)
            pts.append([f"{yy:04d}-{mm:02d}", round(v + rnd.uniform(-6, 6), 1)])
        pts[-1][1] = float(u)
        hist[i] = pts
    us = debt["countries"]["USA"]["us"]
    return {
        "meta": meta("holders", ["IMF sovereign debt investor base", "Eurostat gov_10dd_ggd", "TIC major foreign holders",
                                 "NY Fed SOMA", "US Treasury FiscalData"]),
        "countries": countries,
        "us": {"tic": {"as_of": "2026-08", "holders": holders, "history": hist, "foreign_total": float(tot_now),
                       "foreign_total_y_ago": float(tot_ago), "foreign_official_total": round(off, 1)},
               "fed": {"soma_usd_bn": us["soma"]["treasuries_usd_bn"], "as_of": us["soma"]["as_of"]},
               "intragov": us["intragov"]},
    }


# ---------------------------------------------------------------- bilateral
PIP_ISSUERS = ["DEU", "FRA", "ITA", "GBR", "JPN", "ESP", "NLD", "CAN", "AUS", "BEL", "AUT", "KOR", "CHN"]
PIP_HOLDERS = ["USA", "JPN", "GBR", "FRA", "DEU", "LUX", "IRL", "CHE", "NLD", "CAN", "NOR", "ITA", "ESP", "BEL", "KOR", "SGP", "HKG"]
IDS = [("CHN", "PAK", 26.4, 24.1), ("CHN", "AGO", 17.2, 19.0), ("CHN", "LKA", 7.1, 7.4), ("CHN", "KEN", 6.3, 6.9),
       ("CHN", "ZMB", 5.2, 5.6), ("CHN", "EGY", 7.8, 7.5), ("CHN", "ARG", 4.1, 4.4), ("JPN", "IND", 27.5, 26.0),
       ("JPN", "IDN", 18.9, 19.4), ("DEU", "IND", 5.1, 4.8)]


def build_bilateral(debt, holders, rnd):
    edges, prev = [], {}
    for h in holders["us"]["tic"]["holders"]:
        edges.append({"holder": h["iso3"], "issuer": "USA", "usd_bn": h["usd_bn"], "period": "2026-08", "source": "TIC",
                      "instrument": "treasuries", "sector": "general_government"})
        prev[(h["iso3"], "USA")] = h["y_ago"]
    for iss in PIP_ISSUERS:
        dc = debt["countries"][iss]
        hc = holders["countries"].get(iss, {})
        foreign = (hc.get("pct", {}).get("foreign") or 25) / 100 * dc["series"]["debt_usd_bn"][str(LAST_ACTUAL)]
        w = {h: rnd.uniform(0.2, 1.0) * (2.6 if h in ("USA", "JPN", "LUX", "GBR") else 1.0) for h in PIP_HOLDERS if h != iss}
        s = sum(w.values())
        for h, x in w.items():
            v = round(foreign * 0.8 * x / s, 1)
            if v < 2:
                continue
            edges.append({"holder": h, "issuer": iss, "usd_bn": v, "period": "2025-12", "source": "IMF PIP",
                          "instrument": "debt_securities_lt", "sector": "general_government"})
            prev[(h, iss)] = round(v / rnd.uniform(0.85, 1.15), 1)
    for h, i, v, p in IDS:
        edges.append({"holder": h, "issuer": i, "usd_bn": v, "period": "2024", "source": "World Bank IDS",
                      "instrument": "loans_bilateral", "sector": "official"})
        prev[(h, i)] = p
    d12 = lambda e: round((e["usd_bn"] / prev[(e["holder"], e["issuer"])] - 1) * 100, 1) if prev.get((e["holder"], e["issuer"])) else None
    holders_of, holdings_by = {}, {}
    for e in edges:
        holders_of.setdefault(e["issuer"], []).append({"holder": e["holder"], "usd_bn": e["usd_bn"], "d12m_pct": d12(e)})
        holdings_by.setdefault(e["holder"], []).append({"issuer": e["issuer"], "usd_bn": e["usd_bn"], "d12m_pct": d12(e)})
    top = lambda L: sorted(L, key=lambda x: -x["usd_bn"])[:15]
    m = meta("bilateral", ["TIC major foreign holders", "IMF Portfolio Investment Positions (PIP)", "World Bank IDS"])
    m["coverage"] = {"n_pairs": len(edges), "period": "2025-12 (PIP) · 2026-08 (TIC) · 2024 (IDS)"}
    return {"meta": m, "edges": edges, "holders_of": {k: top(v) for k, v in holders_of.items()},
            "holdings_by": {k: top(v) for k, v in holdings_by.items()}}


def build_all(out: Path):
    rnd = random.Random(20261025)
    debt = build_debt(rnd)
    curves = build_curves(debt, rnd)
    holders = build_holders(debt, rnd)
    bilateral = build_bilateral(debt, holders, rnd)
    out.mkdir(parents=True, exist_ok=True)
    files = {"debt.json": debt, "curves.json": curves, "holders.json": holders, "bilateral.json": bilateral}
    for name, obj in files.items():
        tmp = out / (name + ".tmp")
        tmp.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        tmp.replace(out / name)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    if a.out.resolve() == (ROOT / "web" / "data" / "sovereign").resolve():
        raise SystemExit("refusing to write fixtures into the live web/data/sovereign/ directory")
    files = build_all(a.out)
    sizes = " · ".join(f"{k} {len(json.dumps(v, separators=(',', ':'))) / 1024:.0f} KB" for k, v in files.items())
    print(f"sovereign fixtures → {a.out.name}/: {len(files['debt.json']['countries'])} countries · "
          f"{len(files['curves.json']['markets'])} curves · {len(files['bilateral.json']['edges'])} edges · {sizes}")


if __name__ == "__main__":
    main()
