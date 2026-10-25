#!/usr/bin/env python3
"""debt.py — government debt stock, interest bill and debt dynamics per country -> web/data/sovereign/debt.json.

    python3 pipeline/sovereign/debt.py [--offline]

Sources (free, no sign-up; raw pulls cached in data/sovereign/raw/, one per day):
  IMF DataMapper   WEO (GGXWDG_NGDP debt, GGXCNL_NGDP overall balance, NGDPD GDP $bn, NGDP_RPCH, PCPIPCH),
                   Fiscal Monitor (GGXONLB_G01_GDP_PT primary balance, GGXWDN_G01_GDP_PT net debt, GGR_G01_GDP_PT
                   revenue, G_X_G01_GDP_PT expenditure), Public Finances in Modern History (ie interest paid, pb, d, rev)
  World Bank WDI   GC.XPN.INTP.RV.ZS interest % revenue, GC.XPN.INTP.ZS interest % expense (central government)
  BIS              WS_NA_SEC_DSS general-government debt securities outstanding, USD
  US Treasury      FiscalData debt_to_penny, interest_expense, avg_interest_rates, MSPD table 1;  NY Fed SOMA summary
  Eurostat         gov_10dd_rmd (remaining maturity), gov_10dd_acd (apparent cost), gov_10dd_dcur (currency), gov_10dd_guar

Derived per country-year t (all ratios in % of GDP, rates in %):
  nominal_growth_t = ((1 + real_t/100) * (1 + inflation_t/100) - 1) * 100          (CPI as the deflator proxy)
  eff_rate_t       = interest_gdp_t / debt_gdp_{t-1} * (1 + nominal_growth_t/100) * 100
                     i.e. interest_t / debt_{t-1} in local currency: interest_t/GDP_t * GDP_t / (debt_{t-1}/GDP_{t-1}
                     * GDP_{t-1}), and GDP_t / GDP_{t-1} = 1 + g_t
  r_minus_g_t      = eff_rate_t - nominal_growth_t                                  (pp)
  debt_stab_pb_t   = (r-g)/100 / (1 + g/100) * debt_gdp_{t-1}                       (primary balance that holds debt/GDP)
  fiscal_gap_t     = debt_stab_pb_t - primary_balance_gdp_t                         (positive = tightening needed)
  debt_usd_bn_t    = debt_gdp_t * gdp_usd_bn_t / 100
Interest basis: IMF `ie` (gross interest paid) where it exists; years beyond it use primary minus overall balance (net
interest) LEVEL-SPLICED onto the nearest `ie` year (ie_T + (derived_t - derived_T)) so the gross basis carries on and
the first derived year does not show a false fall (Japan's net interest is ~0.2% of GDP against ~1.5% gross); a country
with no `ie` at all takes the raw derived series; else World Bank interest % revenue x revenue (central government).
"""
import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

try:
    from . import common as C
except ImportError:  # run as a script: pipeline/sovereign is sys.path[0]
    import common as C

OUT = os.path.join(C.OUT_DIR, "debt.json")
YEAR0 = 2000                      # first year shipped in series{}

IMF_WEO = {
    "debt_gdp": "GGXWDG_NGDP", "balance_gdp": "GGXCNL_NGDP", "gdp_usd_bn": "NGDPD",
    "real_growth": "NGDP_RPCH", "inflation": "PCPIPCH",
}
IMF_FM = {
    "primary_balance_gdp": "GGXONLB_G01_GDP_PT", "net_debt_gdp": "GGXWDN_G01_GDP_PT",
    "revenue_gdp": "GGR_G01_GDP_PT", "expenditure_gdp": "G_X_G01_GDP_PT",
}
IMF_HPD = {"hpd_ie": "ie", "hpd_pb": "pb", "hpd_d": "d", "hpd_rev": "rev"}
IMF_ALL = {**IMF_WEO, **IMF_FM, **IMF_HPD}

WB_IND = {"wb_int_rev": "GC.XPN.INTP.RV.ZS", "wb_int_exp": "GC.XPN.INTP.ZS"}
WB_URL = "https://api.worldbank.org/v2/country/all/indicator/{ind}?format=json&per_page=20000&date=2000:2026"

BIS_URL = ("https://stats.bis.org/api/v1/data/WS_NA_SEC_DSS/Q.N..XW.S13.S1.N.L.LE.F3.T._Z.USD._T..V.N._T"
           "?lastNObservations=5&format=csv")

FD = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
SOMA_URL = "https://markets.newyorkfed.org/api/soma/summary.json"
ESTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
ESTAT_Q = {
    "gov_10dd_rmd": "sector=S13&sinceTimePeriod=2015",
    "gov_10dd_acd": "sector=S13&sinceTimePeriod=2010",
    "gov_10dd_dcur": "sector=S13&na_item=GD&unit=MIO_EUR&sinceTimePeriod=2015",
    "gov_10dd_guar": "sector=S13&unit=PC_GDP&sinceTimePeriod=2015",
    "gov_10a_main": "na_item=D41PAY&sector=S13&unit=PC_GDP&sinceTimePeriod=2015",   # interest payable, % GDP
}

SERIES_KEYS = ["gdp_usd_bn", "debt_gdp", "debt_usd_bn", "net_debt_gdp", "balance_gdp", "primary_balance_gdp",
               "revenue_gdp", "expenditure_gdp", "interest_gdp", "interest_rev_pct", "eff_rate", "real_growth",
               "inflation", "nominal_growth", "r_minus_g", "debt_stab_pb", "fiscal_gap"]
SERIES_ND = {"gdp_usd_bn": 1, "debt_usd_bn": 1}


# ----------------------------------------------------------------------------------------------- pure arithmetic
def nominal_growth(real, infl):
    if real is None or infl is None:
        return None
    return ((1 + real / 100.0) * (1 + infl / 100.0) - 1) * 100.0


def eff_rate(interest_gdp_t, debt_gdp_prev, g_nom_t):
    """Effective interest rate on the stock, %: interest_t / debt_{t-1} in local currency."""
    if interest_gdp_t is None or not debt_gdp_prev or g_nom_t is None:
        return None
    return interest_gdp_t / debt_gdp_prev * (1 + g_nom_t / 100.0) * 100.0


def debt_stab_pb(r_minus_g, g_nom, debt_gdp_prev):
    if r_minus_g is None or g_nom is None or debt_gdp_prev is None:
        return None
    return (r_minus_g / 100.0) / (1 + g_nom / 100.0) * debt_gdp_prev


def _get(s, y):
    return (s or {}).get(y)


def _anchor(common_years, y):
    return min(common_years, key=lambda c: (abs(c - y), -c))          # nearest overlap year, later one on ties


def _spliceable(ie, derived, common_years, y):
    """The net-interest splice is trusted for a net-interest PAYER at both ends, or when the move is small next to the
    bill (<= 25% of it). Where interest income swamps interest paid (Hong Kong, Norway: net interest < 0) changes in
    the derived series are investment-income swings, not the bill."""
    a = _anchor(common_years, y)
    v = ie[a] + (derived[y] - derived[a])
    if v <= 0:
        return False
    return (derived[a] > 0 and derived[y] > 0) or abs(derived[y] - derived[a]) <= 0.25 * ie[a]


def interest_series(ie, pb, ob, wb_rev_pct=None, revenue=None, estat=None):
    """Interest paid, % GDP, per year + the basis of each year (see module doc). All inputs {year:int -> float}.
    Order per year: IMF ie -> Eurostat D.41 payable (spliced onto ie) -> primary minus overall balance (spliced onto
    ie when trusted; raw when the country has no ie at all and it is positive) -> World Bank."""
    ie, pb, ob, estat = ie or {}, pb or {}, ob or {}, estat or {}
    derived = {y: pb[y] - ob[y] for y in pb if y in ob and pb[y] is not None and ob[y] is not None}
    common_years = sorted(y for y in ie if y in derived)
    common_es = sorted(y for y in ie if y in estat)
    years = set(ie) | set(derived) | set((wb_rev_pct or {}).keys()) | set(estat)
    out, basis = {}, {}
    for y in sorted(years):
        if ie.get(y) is not None:
            out[y], basis[y] = ie[y], "imf_ie"
        elif y in estat and (common_es or not ie):
            v = estat[y] if not common_es else ie[_anchor(common_es, y)] + (estat[y] - estat[_anchor(common_es, y)])
            if v > 0:
                out[y], basis[y] = v, "eurostat_d41"
        elif y in derived and not common_years:
            if derived[y] > 0:                                        # net interest as the only measure
                out[y], basis[y] = derived[y], "derived_pb_minus_ob"
        elif y in derived and _spliceable(ie, derived, common_years, y):
            a = _anchor(common_years, y)
            out[y], basis[y] = ie[a] + (derived[y] - derived[a]), "derived_pb_minus_ob"
        elif wb_rev_pct and wb_rev_pct.get(y) is not None and revenue and revenue.get(y) is not None:
            out[y], basis[y] = wb_rev_pct[y] * revenue[y] / 100.0, "wb"
    return out, basis


def derive_country(raw, last_actual):
    """raw: {field: {year:int -> float}} with the IMF_ALL / WB_IND keys. Returns (series, basis, yoy, last_actual_year)."""
    debt = dict(raw.get("hpd_d") or {})
    debt.update({y: v for y, v in (raw.get("debt_gdp") or {}).items() if v is not None})   # WEO wins
    rev = dict(raw.get("hpd_rev") or {})
    rev.update({y: v for y, v in (raw.get("revenue_gdp") or {}).items() if v is not None})
    pb_fm = raw.get("primary_balance_gdp") or {}
    pb = dict(raw.get("hpd_pb") or {})
    pb.update({y: v for y, v in pb_fm.items() if v is not None})
    interest, ibasis = interest_series(raw.get("hpd_ie"), pb_fm, raw.get("balance_gdp"),
                                       raw.get("wb_int_rev"), rev, raw.get("estat_d41"))
    years = sorted(set(debt) | set(raw.get("gdp_usd_bn") or {}) | set(interest))
    years = [y for y in years if y >= YEAR0 - 1]
    s = {k: {} for k in SERIES_KEYS}
    for y in years:
        d, dp = debt.get(y), debt.get(y - 1)
        gdp = _get(raw.get("gdp_usd_bn"), y)
        real, infl = _get(raw.get("real_growth"), y), _get(raw.get("inflation"), y)
        g = nominal_growth(real, infl)
        it = interest.get(y)
        r = eff_rate(it, dp, g)
        rmg = None if r is None or g is None else r - g
        stab = debt_stab_pb(rmg, g, dp)
        pby = pb.get(y)
        row = {
            "gdp_usd_bn": gdp, "debt_gdp": d,
            "debt_usd_bn": None if d is None or gdp is None else d * gdp / 100.0,
            "net_debt_gdp": _get(raw.get("net_debt_gdp"), y), "balance_gdp": _get(raw.get("balance_gdp"), y),
            "primary_balance_gdp": pby, "revenue_gdp": rev.get(y),
            "expenditure_gdp": _get(raw.get("expenditure_gdp"), y), "interest_gdp": it,
            "interest_rev_pct": None if it is None or not rev.get(y) else it / rev[y] * 100.0,
            "eff_rate": r, "real_growth": real, "inflation": infl, "nominal_growth": g, "r_minus_g": rmg,
            "debt_stab_pb": stab, "fiscal_gap": None if stab is None or pby is None else stab - pby,
        }
        if y < YEAR0:
            continue
        for k, v in row.items():
            v = C.clean(v, SERIES_ND.get(k, 3))
            if v is not None:
                s[k][str(y)] = v
    # last actual year: the vintage rule, capped by the country's own debt data
    la = None
    for y in sorted(debt, reverse=True):
        if y <= last_actual and debt[y] is not None:
            la = y
            break
    basis = {
        "debt_gdp": "imf_weo" if (raw.get("debt_gdp") or {}).get(la) is not None else ("imf_pfmh" if la else None),
        "interest_gdp": ibasis.get(la) if la else None,
        "revenue_gdp": "imf_fm" if (raw.get("revenue_gdp") or {}).get(la) is not None else
                       ("imf_pfmh" if (raw.get("hpd_rev") or {}).get(la) is not None else None),
    }
    if la and basis["interest_gdp"] in ("derived_pb_minus_ob", "eurostat_d41") and raw.get("hpd_ie"):
        t = max(raw["hpd_ie"])
        what = "primary minus overall balance" if basis["interest_gdp"] == "derived_pb_minus_ob" else \
            "Eurostat interest payable (D.41)"
        basis["interest_note"] = f"IMF ie (gross interest paid) to {t}; later years = {t} level + change in {what}"
    if la and basis["interest_gdp"] is None:
        have = [y for y in interest if y <= la]
        basis["interest_last_year"] = max(have) if have else None
    yoy = _yoy(s, la)
    return s, basis, yoy, la


def _yoy(s, la):
    if not la:
        return {}
    a, b = str(la), str(la - 1)

    def pick(k, y):
        return s.get(k, {}).get(y)
    d1, d0 = pick("debt_gdp", a), pick("debt_gdp", b)
    u1, u0 = pick("debt_usd_bn", a), pick("debt_usd_bn", b)
    i1, i0 = pick("interest_gdp", a), pick("interest_gdp", b)
    g = pick("nominal_growth", a)
    out = {
        "year": la,
        "debt_gdp_pp": None if d1 is None or d0 is None else d1 - d0,
        "debt_usd_pct": None if not u0 or u1 is None else (u1 / u0 - 1) * 100,
        # local-currency stock growth: (d_t / d_{t-1}) * (1 + g) - 1
        "debt_lcu_pct": None if not d0 or d1 is None or g is None else (d1 / d0 * (1 + g / 100) - 1) * 100,
        "interest_gdp_pp": None if i1 is None or i0 is None else i1 - i0,
        "interest_pct": None if not i0 or i1 is None or g is None else (i1 / i0 * (1 + g / 100) - 1) * 100,
    }
    return {k: (v if k == "year" else C.clean(v, 3)) for k, v in out.items()}


# ----------------------------------------------------------------------------------------------- parsers (pure)
def parse_imf(j, ind):
    """DataMapper body -> {ISO3: {year:int -> float}}."""
    vals = ((j or {}).get("values") or {}).get(ind) or {}
    out = {}
    for iso, ys in vals.items():
        row = {}
        for y, v in (ys or {}).items():
            try:
                row[int(y)] = float(v)
            except (TypeError, ValueError):
                continue
        if row:
            out[iso] = row
    return out


def parse_wb(j):
    out = {}
    rows = j[1] if isinstance(j, list) and len(j) > 1 and j[1] else []
    for r in rows:
        iso, v = r.get("countryiso3code"), r.get("value")
        if not iso or v is None:
            continue
        try:
            out.setdefault(iso, {})[int(r["date"])] = float(v)
        except (TypeError, ValueError, KeyError):
            continue
    return out


def parse_bis(text, iso2_to_iso3):
    """BIS DSS CSV -> {ISO3: {usd_bn, period, valuation, y_ago_usd_bn, d12m_pct}} (nominal value preferred)."""
    import csv
    import io
    by = {}
    for r in csv.DictReader(io.StringIO(text or "")):
        iso3 = iso2_to_iso3.get(r.get("REF_AREA"))
        if not iso3:
            continue
        try:
            v = float(r["OBS_VALUE"]) * 10 ** (int(r.get("UNIT_MULT") or 9) - 9)
        except (TypeError, ValueError, KeyError):
            continue
        by.setdefault(iso3, {}).setdefault(r.get("VALUATION"), {})[r["TIME_PERIOD"]] = v
    rank = {"N": 0, "F": 1, "M": 2}
    out = {}
    for iso3, vals in by.items():
        val = sorted(vals, key=lambda k: rank.get(k, 9))[0]
        ser = vals[val]
        p = max(ser)
        yr, q = p.split("-")
        p0 = f"{int(yr) - 1}-{q}"
        v0 = ser.get(p0)
        out[iso3] = {"usd_bn": C.clean(ser[p], 1), "period": p, "valuation": {"N": "nominal", "F": "face",
                     "M": "market"}.get(val, val), "y_ago_usd_bn": C.clean(v0, 1),
                     "d12m_pct": C.clean((ser[p] / v0 - 1) * 100, 2) if v0 else None}
    return out


def jsonstat_flat(j):
    """Eurostat JSON-stat 2.0 -> (dim ids, {tuple(category codes): value})."""
    ids, size = j["id"], j["size"]
    inv = []
    for d in ids:
        idx = j["dimension"][d]["category"]["index"]
        inv.append({v: k for k, v in idx.items()} if isinstance(idx, dict) else dict(enumerate(idx)))
    out = {}
    for k, v in (j.get("value") or {}).items():
        k = int(k)
        pos = []
        for s in reversed(size):
            pos.append(k % s)
            k //= s
        pos.reverse()
        out[tuple(inv[i][pos[i]] for i in range(len(ids)))] = v
    return ids, out


def _pick(ids, flat, **want):
    """Rows of a flattened JSON-stat matching want{dim: code}; returns {(geo, time): value}."""
    gi, ti = ids.index("geo"), ids.index("time")
    sel = {ids.index(d): c for d, c in want.items()}
    return {(k[gi], k[ti]): v for k, v in flat.items() if all(k[i] == c for i, c in sel.items()) and v is not None}


def parse_eurostat_d41(j, iso2_to_iso3):
    """gov_10a_main D41PAY (general government interest payable, % GDP) -> {ISO3: {year:int -> float}}."""
    if not j:
        return {}
    ids, fl = jsonstat_flat(j)
    out = {}
    for (geo, t), v in _pick(ids, fl, na_item="D41PAY").items():
        i3 = iso2_to_iso3.get(C.EUROSTAT_ALIASES.get(geo, geo))
        if i3:
            out.setdefault(i3, {})[int(t)] = float(v)
    return out


def parse_eurostat(raw, iso2_to_iso3):
    """raw: {dataset: json-stat}. Returns {ISO3: structure{...}} (latest year per measure)."""
    out = {}

    def iso(g):
        return iso2_to_iso3.get(C.EUROSTAT_ALIASES.get(g, g))

    def latest(m, geo):
        ys = sorted((t for (g, t) in m if g == geo), reverse=True)
        return (ys[0], m[(geo, ys[0])]) if ys else (None, None)
    if raw.get("gov_10dd_rmd"):
        ids, fl = jsonstat_flat(raw["gov_10dd_rmd"])
        tot = _pick(ids, fl, na_item="GD", maturity="TOTAL", unit="MIO_EUR")
        yrs = _pick(ids, fl, na_item="GD", maturity="TOTAL", unit="YR")
        buckets = {"<1Y": "Y_LE1", "1-5Y": "Y1-5", "5-10Y": "Y5-10", "10-30Y": "Y10-30", ">30Y": "Y_GT30"}
        b_eur = {k: _pick(ids, fl, na_item="GD", maturity=m, unit="MIO_EUR") for k, m in buckets.items()}
        b_gdp = {k: _pick(ids, fl, na_item="GD", maturity=m, unit="PC_GDP") for k, m in buckets.items()}
        var = _pick(ids, fl, na_item="GD_VAR", maturity="TOTAL", unit="MIO_EUR") if "na_item" in ids else {}
        for geo in {g for (g, _) in tot}:
            i3 = iso(geo)
            if not i3:
                continue
            y, t = latest(tot, geo)
            if not t:
                continue
            st = out.setdefault(i3, {})
            st["year"] = int(y)
            gdp_b = {k: b_gdp[k].get((geo, y)) for k in buckets}
            share = {k: (b_eur[k][(geo, y)] / t * 100 if b_eur[k].get((geo, y)) is not None else None) for k in buckets}
            # >10Y = 10-30Y + >30Y (the UI's four buckets); the split stays in the 5-key share map
            gt10 = None if gdp_b["10-30Y"] is None else gdp_b["10-30Y"] + (gdp_b[">30Y"] or 0.0)
            st["maturity_buckets"] = {"<1Y": C.clean(gdp_b["<1Y"], 1), "1-5Y": C.clean(gdp_b["1-5Y"], 1),
                                      "5-10Y": C.clean(gdp_b["5-10Y"], 1), ">10Y": C.clean(gt10, 1)}
            st["maturity_share_pct"] = {k: C.clean(v, 1) for k, v in share.items()}
            st["short_term_pct"] = C.clean(share["<1Y"], 1)
            st["avg_maturity_years"] = C.clean(yrs.get((geo, y)), 1)
            st["variable_rate_pct"] = C.clean(var[(geo, y)] / t * 100, 1) if var.get((geo, y)) is not None else None
    if raw.get("gov_10dd_acd"):
        ids, fl = jsonstat_flat(raw["gov_10dd_acd"])
        acd = _pick(ids, fl, unit="RT")
        for geo in {g for (g, _) in acd}:
            i3 = iso(geo)
            if not i3:
                continue
            y, v = latest(acd, geo)
            st = out.setdefault(i3, {})
            st["apparent_cost"] = C.clean(v, 2)
            st["apparent_cost_year"] = int(y)
            st["apparent_cost_hist"] = {t: C.clean(val, 2) for (g, t), val in sorted(acd.items()) if g == geo}
    if raw.get("gov_10dd_dcur"):
        ids, fl = jsonstat_flat(raw["gov_10dd_dcur"])
        nac = _pick(ids, fl, currency="NAC")
        fx = _pick(ids, fl, currency="FOR")
        for geo in {g for (g, _) in nac}:
            i3 = iso(geo)
            if not i3:
                continue
            y, n = latest(nac, geo)
            f = fx.get((geo, y))
            if n is None or f is None or (n + f) <= 0:
                continue
            st = out.setdefault(i3, {})
            st["fx_share_pct"] = C.clean(f / (n + f) * 100, 2)        # foreign-currency share of gross debt
            st["fx_share_year"] = int(y)
    if raw.get("gov_10dd_guar"):
        ids, fl = jsonstat_flat(raw["gov_10dd_guar"])
        want = {"unit": "PC_GDP"}
        if "sector2" in ids:
            want["sector2"] = "S1_S2"
        g_ = _pick(ids, fl, **want)
        for geo in {g for (g, _) in g_}:
            i3 = iso(geo)
            if not i3:
                continue
            y, v = latest(g_, geo)
            st = out.setdefault(i3, {})
            st["guarantees_gdp"] = C.clean(v, 2)
            st["guarantees_year"] = int(y)
    return out


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse_us(penny, intexp, avgrate, mspd, soma):
    """FiscalData + NY Fed bodies -> the debt.json `us` block ($bn unless stated)."""
    us = {}
    if penny:
        rows = sorted(penny.get("data") or [], key=lambda r: r["record_date"], reverse=True)
        if rows:
            r = rows[0]
            us.update({"total": C.clean(_f(r["tot_pub_debt_out_amt"]) / 1e9, 1),
                       "held_public": C.clean(_f(r["debt_held_public_amt"]) / 1e9, 1),
                       "intragov": C.clean(_f(r["intragov_hold_amt"]) / 1e9, 1), "as_of": r["record_date"]})
            target = (date.fromisoformat(r["record_date"]) - timedelta(days=365)).isoformat()
            old = [x for x in rows if x["record_date"] <= target]
            if old:
                o = old[0]
                t0 = _f(o["tot_pub_debt_out_amt"]) / 1e9
                us["total_y_ago"] = C.clean(t0, 1)
                us["total_y_ago_date"] = o["record_date"]
                us["total_d12m_pct"] = C.clean((us["total"] / t0 - 1) * 100, 2) if t0 else None
                us["total_d12m_bn"] = C.clean(us["total"] - t0, 1)
    if intexp:
        rows = intexp.get("data") or []
        by = {}
        for r in rows:
            d = r["record_date"]
            e = by.setdefault(d, {"pub_m": 0.0, "gas_m": 0.0, "pub_fytd": 0.0, "gas_fytd": 0.0,
                                  "fy": r.get("record_fiscal_year")})
            kind = "pub" if r.get("expense_catg_desc") == "INTEREST EXPENSE ON PUBLIC ISSUES" else (
                "gas" if r.get("expense_catg_desc") == "INTEREST EXPENSE ON GOVT ACCOUNT SERIES" else None)
            if not kind:
                continue
            e[kind + "_m"] += _f(r.get("month_expense_amt")) or 0.0
            e[kind + "_fytd"] += _f(r.get("fytd_expense_amt")) or 0.0
        ds = sorted(by)
        if ds:
            last = ds[-1]
            e = by[last]
            us["interest_fytd"] = C.clean(e["pub_fytd"] / 1e9, 1)
            us["interest_fytd_fy"] = int(e["fy"]) if e.get("fy") else None
            us["interest_fytd_as_of"] = last
            us["interest_fytd_intragov"] = C.clean(e["gas_fytd"] / 1e9, 1)
            prev = f"{int(last[:4]) - 1}{last[4:7]}"
            pk = [d for d in ds if d.startswith(prev)]
            if pk:
                p = by[pk[-1]]
                us["interest_fytd_prior"] = C.clean(p["pub_fytd"] / 1e9, 1)
                us["interest_fytd_d_pct"] = C.clean((e["pub_fytd"] / p["pub_fytd"] - 1) * 100, 2) \
                    if p["pub_fytd"] else None
            # [month, public issues $bn, intragovernmental (GAS) $bn] — oldest first
            us["interest_monthly"] = [[d[:7], C.clean(by[d]["pub_m"] / 1e9, 2), C.clean(by[d]["gas_m"] / 1e9, 2)]
                                      for d in ds[-24:]]
            us["interest_12m"] = C.clean(sum(by[d]["pub_m"] for d in ds[-12:]) / 1e9, 1) if len(ds) >= 12 else None
    if avgrate:
        rows = avgrate.get("data") or []
        ds = sorted({r["record_date"] for r in rows})
        keymap = {"Treasury Bills": "bills", "Treasury Notes": "notes", "Treasury Bonds": "bonds",
                  "Treasury Inflation-Protected Securities (TIPS)": "tips",
                  "Treasury Floating Rate Notes (FRN)": "frn", "Total Marketable": "total_marketable",
                  "Total Non-marketable": "total_nonmarketable", "Total Interest-bearing Debt": "total"}
        if ds:
            cur = {keymap[r["security_desc"]]: C.clean(_f(r["avg_interest_rate_amt"]), 3)
                   for r in rows if r["record_date"] == ds[-1] and r.get("security_desc") in keymap}
            cur["as_of"] = ds[-1]
            prev = f"{int(ds[-1][:4]) - 1}{ds[-1][4:7]}"
            pk = [d for d in ds if d.startswith(prev)]
            if pk:
                for r in rows:
                    if r["record_date"] == pk[-1] and r.get("security_desc") == "Total Marketable":
                        cur["total_marketable_y_ago"] = C.clean(_f(r["avg_interest_rate_amt"]), 3)
            us["avg_rate"] = cur
    if mspd:
        rows = mspd.get("data") or []
        ds = sorted({r["record_date"] for r in rows})
        cmap = {"Bills": "bills", "Notes": "notes", "Bonds": "bonds", "Treasury Inflation-Protected Securities": "tips",
                "Floating Rate Notes": "frn", "Federal Financing Bank": "ffb"}
        if ds:
            m = {}
            for r in rows:
                if r["record_date"] != ds[-1]:
                    continue
                t, c = r.get("security_type_desc"), r.get("security_class_desc")
                v = _f(r.get("debt_held_public_mil_amt"))
                if v is None:
                    continue
                if t == "Marketable" and c in cmap:
                    m[cmap[c]] = C.clean(v / 1e3, 1)
                elif t == "Total Marketable":
                    m["total_marketable"] = C.clean(v / 1e3, 1)
                elif t == "Total Nonmarketable":
                    m["nonmarketable"] = C.clean(v / 1e3, 1)
                elif t == "Total Public Debt Outstanding":
                    m["total"] = C.clean(v / 1e3, 1)
            m["as_of"] = ds[-1]
            m["basis"] = "held by the public, $bn"
            if m.get("bills") is not None and m.get("total_marketable"):
                m["bills_share_pct"] = C.clean(m["bills"] / m["total_marketable"] * 100, 2)
            us["mspd"] = m
    if soma:
        rows = (soma.get("soma") or {}).get("summary") or []
        if rows:
            r = max(rows, key=lambda x: x.get("asOfDate", ""))
            parts = {k: (_f(r.get(k)) or 0.0) / 1e9 for k in ("bills", "notesbonds", "frn", "tips",
                                                                "tipsInflationCompensation", "mbs")}
            us["soma"] = {"treasuries_usd_bn": C.clean(parts["bills"] + parts["notesbonds"] + parts["frn"]
                                                       + parts["tips"], 1),
                          "bills_usd_bn": C.clean(parts["bills"], 1), "notes_bonds_usd_bn": C.clean(parts["notesbonds"], 1),
                          "tips_usd_bn": C.clean(parts["tips"], 1), "frn_usd_bn": C.clean(parts["frn"], 1),
                          "tips_infl_comp_usd_bn": C.clean(parts["tipsInflationCompensation"], 1),
                          "mbs_usd_bn": C.clean(parts["mbs"], 1), "as_of": r.get("asOfDate")}
    return us


# ----------------------------------------------------------------------------------------------- fetchers
def _fd(path, query, name, ttl=1):
    return C.cached_get(f"{FD}/{path}?{query}", name, ttl_days=ttl)


def fetch_all():
    """Every raw body this file needs: {source_family: payload or Exception}. Never raises."""
    got = {}

    def imf(ind):
        try:
            return ind, C.cached_get(f"{C.IMF_DM}/{ind}", f"imf_{ind}", ttl_days=1)
        except Exception as e:  # one indicator down never sinks the others
            return ind, e
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = dict(ex.map(imf, IMF_ALL.values()))
    debt_ind = IMF_WEO["debt_gdp"]
    got["imf"] = res[debt_ind] if isinstance(res[debt_ind], Exception) else res
    try:
        got["wb"] = {k: C.cached_get(WB_URL.format(ind=ind), f"wb_{ind}", ttl_days=7) for k, ind in WB_IND.items()}
    except Exception as e:
        got["wb"] = e
    try:
        got["bis"] = C.cached_get(BIS_URL, "bis_dss_gov", ttl_days=7, fmt="text")
    except Exception as e:
        got["bis"] = e
    today = date.today()
    try:
        got["fiscaldata"] = {
            "penny": _fd("v2/accounting/od/debt_to_penny",
                         f"sort=-record_date&filter=record_date:gte:{(today - timedelta(days=400)).isoformat()}"
                         "&page%5Bsize%5D=1000", "fd_debt_to_penny"),
            "intexp": _fd("v2/accounting/od/interest_expense",
                          f"sort=-record_date&filter=record_date:gte:{(today - timedelta(days=800)).isoformat()}"
                          "&page%5Bsize%5D=10000", "fd_interest_expense"),
            "avgrate": _fd("v2/accounting/od/avg_interest_rates",
                           f"sort=-record_date&filter=record_date:gte:{(today - timedelta(days=420)).isoformat()}"
                           "&page%5Bsize%5D=1000", "fd_avg_interest_rates"),
            "mspd": _fd("v1/debt/mspd/mspd_table_1", "sort=-record_date&page%5Bsize%5D=60", "fd_mspd_table_1"),
        }
    except Exception as e:
        got["fiscaldata"] = e
    try:
        got["soma"] = C.cached_get(SOMA_URL, "nyfed_soma_summary", ttl_days=1)
    except Exception as e:
        got["soma"] = e
    try:
        got["eurostat"] = {ds: C.cached_get(f"{ESTAT}/{ds}?format=JSON&lang=en&{q}", f"estat_{ds}", ttl_days=7)
                           for ds, q in ESTAT_Q.items()}
    except Exception as e:
        got["eurostat"] = e
    return got


# ----------------------------------------------------------------------------------------------- build
def vintage_last_actual(imf_debt):
    """WEO vintage rule: the DataMapper horizon ends vintage year + 5, actuals run to vintage year - 1."""
    usa = imf_debt.get("USA") or {}
    mx = max(usa) if usa else max((max(v) for v in imf_debt.values() if v), default=date.today().year + 5)
    return mx - 6, mx - 5


def build(got, prev=None):
    """got: fetch_all() output (or fixtures in the same shape). prev: the last good debt.json (or None)."""
    maps = C.iso_maps()
    notes, failed = [], []
    es = got.get("eurostat")
    es_ok = not (isinstance(es, Exception) or not es)
    d41 = parse_eurostat_d41(es.get("gov_10a_main"), maps["iso2_to_iso3"]) if es_ok else {}
    imf_raw = got.get("imf")
    if isinstance(imf_raw, Exception) or not imf_raw:
        if not prev:
            raise RuntimeError(f"IMF DataMapper unavailable and no last good debt.json: {imf_raw}")
        failed.append("imf")
        countries = {k: dict(v) for k, v in (prev.get("countries") or {}).items()}
        last_actual, vintage = (prev.get("meta") or {}).get("last_actual_year"), (prev.get("meta") or {}).get("weo_vintage")
        notes.append(f"IMF DataMapper failed this run ({imf_raw}); IMF-based fields are the last good file's.")
    else:
        bad = sorted(ind for ind, j in imf_raw.items() if isinstance(j, Exception))
        if bad:
            notes.append("IMF indicators unavailable this run (fields left empty): " + ", ".join(bad))
        imf = {k: parse_imf(None if isinstance(imf_raw.get(ind), Exception) else imf_raw.get(ind), ind)
               for k, ind in IMF_ALL.items()}
        last_actual, vintage = vintage_last_actual(imf["debt_gdp"])
        wb = got.get("wb")
        wbp = {} if isinstance(wb, Exception) or not wb else {k: parse_wb(wb.get(k)) for k in WB_IND}
        try:
            names = C.imf_countries()
        except Exception:
            names = {}
        isos = set(names) or set(imf["debt_gdp"])
        isos = {i for i in isos if i in imf["debt_gdp"] or i in imf["hpd_d"]} | C.CORE_ISO3
        countries = {}
        for iso in sorted(isos):
            raw = {k: imf[k].get(iso) for k in IMF_ALL}
            raw.update({k: (wbp.get(k) or {}).get(iso) for k in WB_IND})
            raw["estat_d41"] = d41.get(iso)
            s, basis, yoy, la = derive_country(raw, last_actual)
            if not s["debt_gdp"] and iso not in C.CORE_ISO3:
                continue
            core = C.CORE_BY_ISO3.get(iso)
            row = {"iso2": maps["iso3_to_iso2"].get(iso), "name": core["name"] if core else (names.get(iso)
                   or maps["name"].get(iso) or iso), "region": maps["region"].get(iso), "core": bool(core),
                   "ccy": core["ccy"] if core else None, "last_actual_year": la, "series": s, "basis": basis,
                   "yoy": yoy}
            wr, we = (wbp.get("wb_int_rev") or {}).get(iso) or {}, (wbp.get("wb_int_exp") or {}).get(iso) or {}
            if wr or we:
                yr = max(set(wr) | set(we))
                row["wb"] = {"year": yr, "interest_rev_pct": C.clean(wr.get(yr), 2),
                             "interest_exp_pct": C.clean(we.get(yr), 2), "basis": "central government (WDI)"}
            countries[iso] = row
        if isinstance(wb, Exception):
            failed.append("wb")
            notes.append(f"World Bank WDI failed ({wb}); interest basis 'wb' unavailable this run.")
            _carry(countries, prev, ["wb"])
    # ---- BIS debt securities
    bis = got.get("bis")
    if isinstance(bis, Exception) or bis is None:
        failed.append("bis")
        notes.append(f"BIS debt securities failed ({bis}); last good values kept.")
        _carry(countries, prev, ["securities_usd_bn", "securities"])
    else:
        bp = parse_bis(bis, maps["iso2_to_iso3"])
        for iso, row in countries.items():
            b = bp.get(iso)
            row["securities_usd_bn"] = b["usd_bn"] if b else None
            if b:
                row["securities"] = b
    # ---- Eurostat structure
    if not es_ok:
        failed.append("eurostat")
        notes.append(f"Eurostat failed ({es}); last good structure kept.")
        _carry(countries, prev, ["structure"])
    else:
        st = parse_eurostat(es, maps["iso2_to_iso3"])
        for iso, row in countries.items():
            if iso in st:
                row["structure"] = st[iso]
    # ---- US extras
    fd, so = got.get("fiscaldata"), got.get("soma")
    usa = countries.get("USA")
    if usa is not None:
        prev_us = ((prev or {}).get("countries") or {}).get("USA", {}).get("us") or {}
        us = {}
        if isinstance(fd, Exception) or not fd:
            failed.append("fiscaldata")
            notes.append(f"US Treasury FiscalData failed ({fd}); last good US block kept.")
            us.update({k: v for k, v in prev_us.items() if k != "soma"})
        else:
            us.update(parse_us(fd.get("penny"), fd.get("intexp"), fd.get("avgrate"), fd.get("mspd"), None))
        if isinstance(so, Exception) or not so:
            failed.append("soma")
            notes.append(f"NY Fed SOMA failed ({so}); last good SOMA kept.")
            if prev_us.get("soma"):
                us["soma"] = prev_us["soma"]
        else:
            us.update(parse_us(None, None, None, None, so))
        usa["us"] = us
    # ---- world totals
    world = {"year": last_actual, "total_debt_usd_bn": 0.0, "n": 0, "by_region": {}}
    for iso, row in countries.items():
        v = (row.get("series") or {}).get("debt_usd_bn", {}).get(str(last_actual))
        if v is None:
            continue
        world["total_debt_usd_bn"] += v
        world["n"] += 1
        r = world["by_region"].setdefault(row.get("region") or "Other", {"debt_usd_bn": 0.0, "n": 0})
        r["debt_usd_bn"] += v
        r["n"] += 1
    world["total_debt_usd_bn"] = C.clean(world["total_debt_usd_bn"], 1)
    for r in world["by_region"].values():
        r["debt_usd_bn"] = C.clean(r["debt_usd_bn"], 1)
    core_missing = sorted(i for i in C.CORE_ISO3 if (countries.get(i) or {}).get("series", {}).get(
        "debt_usd_bn", {}).get(str(last_actual)) is None)
    world["core_missing"] = core_missing
    notes = _std_notes(last_actual, vintage) + notes
    us_asof = ((countries.get("USA") or {}).get("us") or {}).get("as_of")
    return {"meta": C.meta(_sources(), notes, as_of=us_asof or (f"{last_actual}-12-31" if last_actual else None),
                           last_actual_year=last_actual, weo_vintage=vintage, failed=failed,
                           status={k: v["status"] for k, v in C.source_status().items()}),
            "countries": countries, "world": world}


def _carry(countries, prev, keys):
    pc = (prev or {}).get("countries") or {}
    for iso, row in countries.items():
        old = pc.get(iso) or {}
        for k in keys:
            if k in old:
                row[k] = old[k]


def _std_notes(last_actual, vintage):
    return [
        f"IMF WEO {vintage} vintage via DataMapper: years after {last_actual} are IMF projections "
        "(last_actual_year per country; the DataMapper carries no estimate flag, so the vintage rule decides).",
        "Debt = general-government gross debt (WEO GGXWDG_NGDP). US gross general-government debt (~120% of GDP) "
        "differs from Treasury 'total public debt' (us.total) by intragovernmental holdings and state/local debt.",
        "eff_rate_t = interest_gdp_t / debt_gdp_(t-1) x (1 + nominal_growth_t) — interest over last year's stock in "
        "local currency; nominal_growth = (1+real)(1+CPI inflation)-1 (CPI stands in for the GDP deflator).",
        "r_minus_g = eff_rate - nominal_growth (pp); debt_stab_pb = (r-g)/(1+g) x debt_gdp_(t-1); "
        "fiscal_gap = debt_stab_pb - primary_balance_gdp (positive = tightening needed to hold debt/GDP).",
        "interest_gdp: IMF Public Finances in Modern History 'ie' (gross interest paid, to 2024); later years = last "
        "'ie' level + change in Eurostat interest payable D.41 (EU/EEA/CH) [basis eurostat_d41], else + change in "
        "(primary - overall balance) [basis derived_pb_minus_ob]; no 'ie' -> raw primary minus "
        "overall balance (net interest, only where positive); the splice runs only for net-interest payers (where "
        "interest income swamps the bill, e.g. Hong Kong or Norway, later years stay empty and basis.interest_last_year "
        "names the newest year); else World Bank interest % revenue x revenue (central government) [basis wb].",
        "interest_rev_pct = interest_gdp / revenue_gdp x 100 (general government revenue, Fiscal Monitor).",
        "yoy compares last_actual_year with the year before; debt_usd_pct includes FX moves, debt_lcu_pct does not.",
        "US block: FiscalData (total/held by public/intragov daily; interest = 'interest expense on public issues', "
        "accrual basis, fiscal year Oct-Sep; intragov GAS interest kept apart), NY Fed SOMA Treasury par holdings "
        "(TIPS inflation compensation excluded).",
        "structure (EU/EEA, Eurostat): maturity_buckets = remaining maturity, % of GDP (<1Y, 1-5Y, 5-10Y, >10Y; null "
        "where a country reports only <1Y/>1Y); maturity_share_pct = % of gross debt; apparent_cost = interest "
        "/ average debt, %; fx_share_pct = foreign-currency share of gross debt (for euro members, non-euro).",
        "securities_usd_bn = BIS debt securities statistics, general government, all markets, nominal value, USD bn "
        "(quarterly; FX-converted by BIS).",
    ]


def _sources():
    def r(n):
        return C.retrieved_date(n)
    return [
        C.source("IMF DataMapper — World Economic Outlook / Fiscal Monitor / Public Finances in Modern History",
                 f"{C.IMF_DM}/GGXWDG_NGDP", "imf", r("imf_GGXWDG_NGDP")),
        C.source("World Bank WDI — interest payments % revenue / % expense", WB_URL.format(ind="GC.XPN.INTP.RV.ZS"),
                 "worldbank", r("wb_GC.XPN.INTP.RV.ZS")),
        C.source("BIS debt securities statistics (WS_NA_SEC_DSS), general government", BIS_URL.split("?")[0], "bis",
                 r("bis_dss_gov")),
        C.source("US Treasury FiscalData — debt to the penny, interest expense, average interest rates, MSPD",
                 f"{FD}/v2/accounting/od/debt_to_penny", "treasury", r("fd_debt_to_penny")),
        C.source("Federal Reserve Bank of New York — SOMA holdings summary", SOMA_URL, "nyfed", r("nyfed_soma_summary")),
        C.source("Eurostat — gov_10dd_rmd / gov_10dd_acd / gov_10dd_dcur / gov_10dd_guar / gov_10a_main (D.41)",
                 f"{ESTAT}/gov_10dd_rmd",
                 "eurostat", r("estat_gov_10dd_rmd")),
    ]


def run(offline=False, out=OUT):
    if offline:
        C.set_offline(True)
    prev = C.read_json(out)
    got = fetch_all()
    obj = build(got, prev)
    C.write_json(obj, out)
    return obj


def summary(obj):
    c = obj["countries"]
    la = obj["meta"]["last_actual_year"]

    def g(iso, k):
        return (c.get(iso) or {}).get("series", {}).get(k, {}).get(str(la))
    us = (c.get("USA") or {}).get("us") or {}
    return (f"debt: {len(c)} countries, last actual {la}, world ${obj['world']['total_debt_usd_bn'] / 1000:.1f} tn "
            f"(n={obj['world']['n']}); US total ${(us.get('total') or 0) / 1000:.2f} tn, debt/GDP {g('USA', 'debt_gdp')}, "
            f"eff {g('USA', 'eff_rate')}%; JP {g('JPN', 'debt_gdp')}/{g('JPN', 'eff_rate')}%; "
            f"IT {g('ITA', 'debt_gdp')}/{g('ITA', 'eff_rate')}%; failed={obj['meta']['failed'] or 'none'}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv)
    obj = run(offline=a.offline)
    print(summary(obj))
    return 0


if __name__ == "__main__":
    sys.exit(main())
