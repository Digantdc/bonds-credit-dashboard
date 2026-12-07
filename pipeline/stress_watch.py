"""stress_watch.py — Oracle and CoreWeave credit-stress watch for the Home tab (2026-12-07).

Why: the AI build-out is being financed with Oracle and CoreWeave debt, and their bond spreads are the quickest read
of whether lenders are getting nervous. This pulls a handful of liquid senior notes and writes
web/data/stress_watch.json: yield, spread over the matching-maturity US Treasury, and the one-day change in each.

Feed: TradingView's anonymous chart websocket (the same one pipeline/history.py uses), daily bars with
metric=price and metric=yield per bond, and TVC:US01Y..US30Y for the Treasury curve. Free and not billed per
request; ~20 short sessions per run. The TradingView bond SCREENER went Ultimate-only on 2026-11-18, but these chart
bars still update, so the watch stays current while bonds.json's US prices come from IBKR.

Spread = bond yield − Treasury yield interpolated (linearly) at the bond's remaining years, both on the bar's date.
Day change = the latest bar against the one before it. A failed pull keeps the last good file.

Not in the watch, on purpose: CoreWeave's 1.75% 2031 and 2.875% 2033 are convertibles (their "yield" bar is the
price), its EUR 8.5% 2032 has no USD Treasury to read against, and the $4.3B delayed-draw term loan (SOFR+300) is a
loan with no public quote. Usage: python3 pipeline/stress_watch.py [--bars 60] [--dry-run]
"""
import argparse
import asyncio
import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history as H  # noqa: E402  (TradingView chart websocket client)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "data" / "stress_watch.json"

# (issuer, ticker, TradingView symbol, coupon, maturity, ISIN, CUSIP, outstanding USD, note)
ISSUES = [
    ("Oracle", "ORCL", "FINRA:ORCL6561993", 7.45, "2031-11-04", "US68389XED30", "68389XED3", 1.75e9,
     "new issue Nov 2026, the 2031 the market quotes"),
    ("Oracle", "ORCL", "FINRA:ORCL6302370", 5.70, "2036-02-04", "US68389XDZ50", "68389XDZ5", 5.0e9, "10-year, $5B"),
    ("Oracle", "ORCL", "FINRA:ORCL6302045", 6.70, "2056-02-04", "US68389XEB73", "68389XEB7", 5.0e9, "30-year, $5B"),
    ("CoreWeave", "CRWV", "FWB:USU2069EAB6", 9.00, "2031-02-01", "USU2069EAB66", "U2069EAB6", 1.7475e9,
     "senior notes, RegS line (Frankfurt)"),
    ("CoreWeave", "CRWV", "FWB:USU2069EAC4", 9.75, "2031-10-01", "USU2069EAC40", "U2069EAC4", 2.75e9,
     "senior notes, RegS line (Frankfurt)"),
    ("CoreWeave", "CRWV", "FWB:USU2069EAE0", 9.625, "2032-07-15", "USU2069EAE06", "U2069EAE0", 1.25e9,
     "senior notes, RegS line (Frankfurt)"),
]
UST = [(1, "TVC:US01Y"), (2, "TVC:US02Y"), (3, "TVC:US03Y"), (5, "TVC:US05Y"), (7, "TVC:US07Y"), (10, "TVC:US10Y"),
       (20, "TVC:US20Y"), (30, "TVC:US30Y")]
STALE_DAYS = 5
SPARK_N = 20


def spec(sym, metric):
    return "=" + json.dumps({"symbol": sym, "metric": metric}, separators=(",", ":"))


def bars_by_date(bars):
    """{epoch: [t, o, h, l, c, v]} -> {YYYY-MM-DD (UTC bar date): close}"""
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(): float(v[4]) for t, v in bars.items()
            if v and v[4] is not None}


def at_or_before(series, day):
    keys = [k for k in series if k <= day]
    return series[max(keys)] if keys else None


def ust_at(curve, day, years):
    """Treasury yield at `years`, linear between the benchmark tenors on `day` (flat beyond the ends)."""
    pts = [(t, at_or_before(curve[t], day)) for t, _ in UST if curve.get(t)]
    pts = [(t, y) for t, y in pts if y is not None]
    if not pts:
        return None
    if years <= pts[0][0]:
        return pts[0][1]
    for (t0, y0), (t1, y1) in zip(pts, pts[1:]):
        if t0 <= years <= t1:
            return y0 + (y1 - y0) * (years - t0) / (t1 - t0)
    return pts[-1][1]


def years_between(day, maturity):
    return (dt.date.fromisoformat(maturity) - dt.date.fromisoformat(day)).days / 365.25


def build(res, today=None):
    today = today or dt.date.today()
    curve = {t: bars_by_date(res.get(("ust", t), {})) for t, _ in UST}
    rows, notes = [], []
    for issuer, tic, sym, cpn, mat, isin, cusip, out, note in ISSUES:
        px, yl = bars_by_date(res.get((sym, "price"), {})), bars_by_date(res.get((sym, "yield"), {}))
        days = sorted(set(px) & set(yl))
        base = {"issuer": issuer, "ticker": tic, "sym": sym, "label": f"{issuer} {cpn:g}% {mat[:4]}",
                "coupon": cpn, "maturity": mat, "isin": isin, "cusip": cusip, "out": out, "note": note,
                "venue": sym.split(":")[0], "src": "TradingView chart bars"}
        if not days:
            rows.append({**base, "missing": True})
            notes.append(f"{sym}: no bars this run")
            continue
        spark = []
        for d in days[-(SPARK_N + 1):]:
            u = ust_at(curve, d, years_between(d, mat))
            if u is not None:
                spark.append([d, round((yl[d] - u) * 100, 1)])
        d1 = days[-1]
        d0 = days[-2] if len(days) > 1 else None
        yrs = years_between(d1, mat)
        u1 = ust_at(curve, d1, yrs)
        u0 = ust_at(curve, d0, years_between(d0, mat)) if d0 else None
        s1 = (yl[d1] - u1) * 100 if u1 is not None else None
        s0 = (yl[d0] - u0) * 100 if d0 and u0 is not None else None
        s5 = None
        if len(spark) > 5:
            s5 = round(spark[-1][1] - spark[-6][1], 1)
        rows.append({**base, "date": d1, "prev_date": d0, "years": round(yrs, 2),
                     "price": round(px[d1], 3), "d_price": round(px[d1] - px[d0], 3) if d0 else None,
                     "ytm": round(yl[d1], 3), "d_ytm_bp": round((yl[d1] - yl[d0]) * 100, 1) if d0 else None,
                     "ust_years": round(yrs, 1), "ust_yield": round(u1, 3) if u1 is not None else None,
                     "spread_bp": round(s1, 1) if s1 is not None else None,
                     "d_spread_bp": round(s1 - s0, 1) if s1 is not None and s0 is not None else None,
                     "d5_spread_bp": s5, "spark": spark[-SPARK_N:],
                     "stale": (today - dt.date.fromisoformat(d1)).days > STALE_DAYS})
    issuers = {}
    for tic in sorted({r["ticker"] for r in rows}):
        rs = [r for r in rows if r["ticker"] == tic and r.get("spread_bp") is not None]
        if not rs:
            continue
        avg = lambda k: round(sum(r[k] for r in rs) / len(rs), 1) if all(r.get(k) is not None for r in rs) else None
        issuers[tic] = {"issuer": rs[0]["issuer"], "n": len(rs), "avg_spread_bp": avg("spread_bp"),
                        "avg_d_spread_bp": avg("d_spread_bp"), "avg_d5_spread_bp": avg("d5_spread_bp"),
                        "avg_ytm": round(sum(r["ytm"] for r in rs) / len(rs), 3), "date": max(r["date"] for r in rs)}
    dates = [r["date"] for r in rows if r.get("date")]
    return {"schema": 1, "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "as_of": max(dates) if dates else None, "issues": rows, "issuers": issuers,
            "sources": [{"name": "TradingView chart bars (daily price + yield per bond; TVC US Treasury yields)",
                         "url": "https://www.tradingview.com/markets/bonds/"}],
            "notes": notes + ["Spread = bond yield minus the US Treasury yield interpolated at the bond's remaining "
                              "years, both on the bar's date. Day change = latest bar vs the bar before it."]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bars", type=int, default=60)
    ap.add_argument("--dry-run", action="store_true", help="print, do not write")
    a = ap.parse_args()
    specs = [((sym, m), spec(sym, m)) for _, _, sym, *_ in ISSUES for m in ("price", "yield")]
    specs += [(("ust", t), H.spec_plain(s)) for t, s in UST]
    res = asyncio.run(H.pull_many(specs, a.bars, 4))
    doc = build(res)
    ok = [r for r in doc["issues"] if r.get("spread_bp") is not None]
    if not ok:
        print(f"stress_watch: WARN no usable bars this run ({len(res)} series pulled) — kept the last good file")
        return 0
    if not a.dry_run:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, indent=1))
        os.replace(tmp, OUT)
    summ = " · ".join(f"{t} {v['avg_spread_bp']:.0f}bp ({v['avg_d_spread_bp']:+.0f} 1d)" if v["avg_d_spread_bp"] is not None
                      else f"{t} {v['avg_spread_bp']:.0f}bp" for t, v in doc["issuers"].items())
    print(f"stress_watch: {len(ok)}/{len(ISSUES)} bonds as of {doc['as_of']} — {summ}"
          f"{'' if a.dry_run else ' -> ' + str(OUT.relative_to(ROOT))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
