#!/usr/bin/env python3
"""curves.py — government yield curves for the 22 Cockpit markets, debt-vs-yield correlations and the repricing wedge
-> web/data/sovereign/curves.json.

    python3 pipeline/sovereign/curves.py          # seconds, no network (reads the Cockpit store + debt.json)

Yields: the Cockpit's TradingView history store (../sp500-dashboard/data/macro_history.parquet, TVC:{ISO2}{01Y..30Y}
daily closes). Never pulled from anywhere else. Bad prints follow the Cockpit's ONE rule
(sp500-dashboard/pipeline/yield_guard.py, imported by path): isolated one-session spikes of >= 1 pt that revert are
dropped; a tenor that stepped >= 1 pt in one session inside the last 60 sessions (a vendor re-point) is flagged
`suspect`, its changes across the step are withheld and its history stops before the step (as pipeline/curve_hist.py).

Per market: latest level per tenor and changes in bp over 1W / 1M / 3M / 1Y by BAR offsets (5 / 21 / 63 / 252 bars of
that tenor's own series); slopes in bp (s2s10 = 10Y - 2Y, s5s30, s2s30, s2s10_d1y_bp = change of s2s10 over 252 bars);
real_10y = 10Y - IMF CPI inflation for the as-of year (WEO projection; last actual when missing); weekly history of
2Y / 10Y / 30Y (last close of each week, dated by that session).
corr.by_country: Pearson r of annual change in debt/GDP (IMF actuals) vs annual change in the calendar-year average
yield per tenor (a year counts with >= 150 bars), with n and the [first, last] year — n is small (the store starts
2016), so read r with its n. corr.cross_section: Spearman across the core 22 of latest debt/GDP vs 10Y, vs real 10Y,
and foreign holders' share vs 10Y when holders.json exists.
wedge: y10 - eff_rate (bp); interest_repriced_gdp = debt_gdp x y10 / 100 (the bill if the whole stock carried today's
10Y) beside interest_now_gdp — the forward drift of the interest bill as old coupons roll.
"""
import argparse
import math
import os
import sys
from datetime import datetime, timezone

try:
    from . import common as C
except ImportError:
    import common as C

SRC = os.path.join(C.SP_ROOT, "data", "macro_history.parquet")
OUT = os.path.join(C.OUT_DIR, "curves.json")
DEBT = os.path.join(C.OUT_DIR, "debt.json")
HOLDERS = os.path.join(C.OUT_DIR, "holders.json")
TENORS = ["01Y", "02Y", "03Y", "05Y", "10Y", "20Y", "30Y"]
HIST_TENORS = ["02Y", "10Y", "30Y"]
OFFSETS = {"d1w_bp": 5, "d1m_bp": 21, "d3m_bp": 63, "d1y_bp": 252}
STALE_DAYS = 10            # a tenor whose last print trails the market's newest by more than this is suspect
MIN_BARS_YEAR = 150        # bars for a calendar-year average to count in the correlations
HIST_START = "2015-01-01"


def _guard():
    sys.path.insert(0, os.path.join(C.SP_ROOT, "pipeline"))
    import yield_guard  # noqa: E402  (leaf module: pandas / numpy only)
    return yield_guard


# ----------------------------------------------------------------------------------------------- statistics (pure)
def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx <= 0 or syy <= 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sxx * syy)


def _ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return r


def spearman(x, y):
    pts = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    if len(pts) < 3:
        return None, len(pts)
    xs, ys = zip(*pts)
    r = pearson(_ranks(list(xs)), _ranks(list(ys)))
    return r, len(pts)


def bp_change(x, k, sessions=None):
    """Change in bp between the newest bar and the session k bars earlier (None when the series is too short).
    `sessions` = the tenor's own trading days before despiking, so a dropped bad print does not stretch the window;
    the base level is the last clean close on or before that session."""
    idx = x.index if sessions is None else sessions
    if len(idx) <= k:
        return None
    base_date = idx[-1 - k]
    base = x[x.index <= base_date]
    if base.empty:
        return None
    return (float(x.iloc[-1]) - float(base.iloc[-1])) * 100.0, base_date


# ----------------------------------------------------------------------------------------------- series prep
def clean_series(d, guard):
    """d: macro_history frame. Returns {(iso2, tenor): {"x": despiked series, "hist": series cut before any recent
    step, "step": step dict or None, "dropped": [..]}} for the core markets."""
    import pandas as pd
    syms = {f"TVC:{c['iso2']}{t}": (c["iso2"], t) for c in C.CORE for t in TENORS}
    d = d[d["symbol"].isin(list(syms))].copy()        # TVC prefix first: the store has 1900-dated annual rows
    d["date"] = pd.to_datetime(d["date"])
    d = d[d["date"] >= pd.Timestamp("2000-01-01")]
    out = {}
    for sym, g in d.groupby("symbol"):
        x = g.set_index("date")["close"].sort_index()
        x = x[~x.index.duplicated(keep="last")].astype(float).dropna()
        if x.empty:
            continue
        sessions = x.index                                # every session the tenor printed, bad prints included
        bad = guard.spikes(x)
        dropped = [{"date": dt.strftime("%Y-%m-%d"), "close": round(float(x[dt]), 3)} for dt in x[bad].index]
        x = guard.despike(x)
        st = guard.recent_step(x)
        h = x[x.index < pd.Timestamp(st["date"])] if st else x
        out[syms[sym]] = {"x": x, "hist": h, "step": st, "dropped": dropped, "sessions": sessions}
    return out


def market_block(iso2, ser, infl, infl_year):
    """One markets{} entry from clean_series() rows of one market."""
    import pandas as pd
    rows = {t: ser[(iso2, t)] for t in TENORS if (iso2, t) in ser}
    if not rows:
        return None
    as_of = max(r["x"].index.max() for r in rows.values())
    tenors = {}
    for t, r in rows.items():
        x, st = r["x"], r["step"]
        last = x.index.max()
        stale = (as_of - last).days > STALE_DAYS
        e = {"y": C.clean(x.iloc[-1], 3)}
        for key, k in OFFSETS.items():
            res = bp_change(x, k, r.get("sessions"))
            v = None
            if res is not None:
                v, base_date = res
                if st and base_date < pd.Timestamp(st["date"]):
                    v = None                               # the window spans a vendor re-point
            e[key] = C.clean(v, 1)
        e["suspect"] = bool(st) or stale
        if st:
            e["note"] = f"{st['bp']:+.0f}bp one-session step on {st['date']} (vendor re-point?)"
        elif stale:
            e["note"] = f"last print {last.strftime('%Y-%m-%d')}"
        e["last"] = last.strftime("%Y-%m-%d")
        tenors[t] = e

    def ok(t):
        e = tenors.get(t)
        return e["y"] if e and not e["suspect"] else None

    def slope(a, b):
        ya, yb = ok(a), ok(b)
        return None if ya is None or yb is None else C.clean((yb - ya) * 100, 1)
    d2, d10 = (tenors.get("02Y") or {}).get("d1y_bp"), (tenors.get("10Y") or {}).get("d1y_bp")
    slopes = {"s2s10": slope("02Y", "10Y"), "s5s30": slope("05Y", "30Y"), "s2s30": slope("02Y", "30Y"),
              "s2s10_d1y_bp": None if d2 is None or d10 is None or ok("02Y") is None or ok("10Y") is None
              else C.clean(d10 - d2, 1)}
    y10 = ok("10Y")
    hist = weekly_hist({t: rows[t]["hist"] for t in HIST_TENORS if t in rows})
    core = next(c for c in C.CORE if c["iso2"] == iso2)
    return {"name": core["name"], "iso3": core["iso3"], "as_of": as_of.strftime("%Y-%m-%d"), "tenors": tenors,
            "slopes": slopes, "real_10y": None if y10 is None or infl is None else C.clean(y10 - infl, 2),
            "infl_used": {"year": infl_year, "value": C.clean(infl, 2)} if infl is not None else None,
            "hist": {"cols": ["date"] + HIST_TENORS, "weekly": hist}}


def weekly_hist(cols, start=HIST_START):
    """{tenor: series} -> [[date, y02, y10, y30], ...]: last close of each week, dated by that session."""
    import pandas as pd
    if not cols:
        return []
    daily = pd.DataFrame({t: s[s.index >= start] for t, s in cols.items()}).reindex(columns=HIST_TENORS)
    daily = daily[daily.notna().any(axis=1)]
    if daily.empty:
        return []
    wk = daily.index.to_period("W-FRI")
    weekly = daily.groupby(wk).last()
    stamp = daily.index.to_series().groupby(wk).max()
    out = []
    for p, row in zip(weekly.index, weekly.itertuples(index=False)):
        out.append([stamp[p].strftime("%Y-%m-%d")] + [None if v != v else round(float(v), 3) for v in row])
    return out


def year_avg(x, min_bars=MIN_BARS_YEAR):
    g = x.groupby(x.index.year)
    m, n = g.mean(), g.size()
    return {int(y): float(m[y]) for y in m.index if n[y] >= min_bars}


def corr_by_country(ser, debt_countries):
    """{ISO2: {tenor: {r, n, years}}} — annual Δdebt/GDP (actual years only) vs Δ calendar-year average yield."""
    out = {}
    for c in C.CORE:
        dc = (debt_countries or {}).get(c["iso3"]) or {}
        dg = {int(y): v for y, v in ((dc.get("series") or {}).get("debt_gdp") or {}).items()}
        la = dc.get("last_actual_year")
        if not dg or not la:
            continue
        ddebt = {y: dg[y] - dg[y - 1] for y in dg if y - 1 in dg and y <= la}
        res = {}
        for t in TENORS:
            r = ser.get((c["iso2"], t))
            if not r:
                continue
            ya = year_avg(r["hist"])
            dy = {y: ya[y] - ya[y - 1] for y in ya if y - 1 in ya}
            yrs = sorted(set(dy) & set(ddebt))
            rr = pearson([ddebt[y] for y in yrs], [dy[y] for y in yrs]) if yrs else None
            res[t] = {"r": C.clean(rr, 3), "n": len(yrs), "years": [yrs[0], yrs[-1]] if yrs else None}
        if res:
            out[c["iso2"]] = res
    return out


def _latest(series, la):
    if not series or not la:
        return None
    return series.get(str(la))


def build(d, debt=None, holders=None, guard=None):
    """d: macro_history frame (symbol, date, close). debt: debt.json dict (or None). holders: holders.json (or None)."""
    guard = guard or _guard()
    ser = clean_series(d, guard)
    if not ser:
        raise ValueError("no core TVC sovereign closes in the history store")
    dcs = (debt or {}).get("countries") or {}
    markets, steps, dropped_n = {}, [], 0
    for c in C.CORE:
        dc = dcs.get(c["iso3"]) or {}
        infl_s = (dc.get("series") or {}).get("inflation") or {}
        rows = [r for (i2, _), r in ser.items() if i2 == c["iso2"]]
        if not rows:
            continue
        yr = max(r["x"].index.max() for r in rows).year
        infl_year = yr if str(yr) in infl_s else dc.get("last_actual_year")
        infl = infl_s.get(str(infl_year)) if infl_year else None
        m = market_block(c["iso2"], ser, infl, infl_year)
        if m:
            markets[c["iso2"]] = m
        for (i2, t), r in ser.items():
            if i2 != c["iso2"]:
                continue
            dropped_n += len(r["dropped"])
            if r["step"]:
                steps.append({"iso2": i2, "tenor": t, **r["step"]})
    # ---- cross-section + wedge
    foreign = {}
    for iso3, h in ((holders or {}).get("countries") or {}).items():
        f = ((h or {}).get("pct") or {}).get("foreign")
        if f is not None:
            foreign[iso3] = f
    points, wedge = [], {}
    latest_years = []
    for c in C.CORE:
        m, dc = markets.get(c["iso2"]), dcs.get(c["iso3"]) or {}
        la = dc.get("last_actual_year")
        s = dc.get("series") or {}
        dg = _latest(s.get("debt_gdp"), la)
        y10 = ((m or {}).get("tenors") or {}).get("10Y") or {}
        y10v = None if y10.get("suspect") else y10.get("y")
        if dg is not None and y10v is not None:
            latest_years.append(la)
            points.append({"iso3": c["iso3"], "iso2": c["iso2"], "debt_gdp": dg, "y10": y10v,
                           "real_10y": (m or {}).get("real_10y"), "foreign_pct": foreign.get(c["iso3"])})
        er, it = _latest(s.get("eff_rate"), la), _latest(s.get("interest_gdp"), la)
        if y10v is not None and dg is not None:
            wedge[c["iso2"]] = {"year": la, "y10": y10v, "eff_rate": er,
                                "wedge_bp": None if er is None else C.clean((y10v - er) * 100, 1),
                                "debt_gdp": dg, "interest_now_gdp": it,
                                "interest_repriced_gdp": C.clean(dg * y10v / 100, 3)}
    s1, n1 = spearman([p["debt_gdp"] for p in points], [p["y10"] for p in points])
    s2, n2 = spearman([p["debt_gdp"] for p in points], [p["real_10y"] for p in points])
    s3, n3 = spearman([p["foreign_pct"] for p in points], [p["y10"] for p in points])
    cross = {"latest_year": max(latest_years) if latest_years else None, "n": n1,
             "spearman_debt_vs_10y": C.clean(s1, 3), "spearman_debt_vs_real10y": C.clean(s2, 3), "n_real": n2,
             "spearman_foreign_vs_10y": C.clean(s3, 3) if foreign else None, "n_foreign": n3 if foreign else 0,
             "points": points}
    as_of = max((m["as_of"] for m in markets.values()), default=None)
    notes = [
        "Yields: TradingView daily closes (TVC:{ISO2}{tenor}) from the Cockpit history store; changes by bar offsets "
        "(1W=5, 1M=21, 3M=63, 1Y=252 bars of the tenor's own series), in bp.",
        "Bad prints: yield_guard (sp500-dashboard/pipeline/yield_guard.py) — 1 pt one-session spikes that revert are "
        "dropped; a 1 pt step in the last 60 sessions marks the tenor suspect, withholds changes across it and cuts its "
        "history at the step. A tenor whose last print trails the market's newest by > 10 days is suspect too.",
        "Slopes in bp from non-suspect tenors only; real_10y = 10Y - IMF CPI inflation for the as-of year (WEO).",
        "corr.by_country: Pearson r of annual change in debt/GDP vs change in calendar-year average yield; the store "
        "starts 2016, so n <= 9 — treat r as descriptive. Debt levels barely explain yields across countries; "
        "inflation, central-bank share and currency sovereignty do (read the scatter with that in mind).",
        "wedge_bp = (10Y - effective rate on the stock) x 100; interest_repriced_gdp = debt_gdp x 10Y / 100.",
    ]
    if not foreign:
        notes.append("holders.json absent at build time: spearman_foreign_vs_10y is null.")
    return {
        "meta": C.meta([C.source("TradingView sovereign yields via the Cockpit history store (macro_history.parquet)",
                                 "https://www.tradingview.com/", "tradingview", as_of),
                        C.source("IMF WEO via debt.json (debt/GDP, CPI inflation, effective rate)",
                                 f"{C.IMF_DM}/GGXWDG_NGDP", "imf", ((debt or {}).get("meta") or {}).get("generated",
                                                                                                    "")[:10] or None)],
                       notes, as_of=as_of, steps=steps, spikes_dropped=dropped_n),
        "markets": markets,
        "corr": {"cross_section": cross, "by_country": corr_by_country(ser, dcs)},
        "wedge": wedge,
    }


def run(debt=None, out=OUT, src=SRC, holders_path=HOLDERS, debt_path=DEBT):
    import pandas as pd
    if not os.path.exists(src):
        raise FileNotFoundError("no Cockpit history store (../sp500-dashboard/data/macro_history.parquet)")
    d = pd.read_parquet(src, columns=["symbol", "date", "close"])
    d = d[d["symbol"].str.startswith("TVC:")]
    obj = build(d, debt if debt is not None else C.read_json(debt_path), C.read_json(holders_path))
    C.write_json(obj, out)
    return obj


def summary(obj):
    mk = obj["markets"]
    sus = sum(1 for m in mk.values() for e in m["tenors"].values() if e["suspect"])
    cs = obj["corr"]["cross_section"]
    us, jp, it = (mk.get(k, {}).get("tenors", {}).get("10Y", {}).get("y") for k in ("US", "JP", "IT"))
    return (f"curves: {len(mk)} markets to {obj['meta']['as_of']}, {sus} suspect tenors, "
            f"{obj['meta']['spikes_dropped']} spikes dropped; 10Y US {us} JP {jp} IT {it}; "
            f"spearman debt~10Y {cs['spearman_debt_vs_10y']} (n={cs['n']})")


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    obj = run()
    print(summary(obj))
    return 0


if __name__ == "__main__":
    sys.exit(main())
