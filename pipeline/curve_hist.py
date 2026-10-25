#!/usr/bin/env python3
"""curve_hist.py — the US Treasury curve through time for the Curve tab's secondary views (lane w1-bonds-nation, 2026-10-23).

Reads the Cockpit's TradingView history store (../sp500-dashboard/data/macro_history.parquet, TVC:US01Y … US30Y daily
closes) and writes web/data/curve_hist.json: one row per week since 2016-06, seven tenors, yields in %.

    python3 pipeline/curve_hist.py            # build (seconds, no network)

Clean-up is the Cockpit's one rule for sovereign bad prints (sp500-dashboard/pipeline/yield_guard.py):
isolated one-session spikes of >= 1 pt that revert are dropped before the weekly cut, and a tenor whose level jumped
>= 1 pt in one session inside the last 60 sessions (a vendor re-point, not a market move) is withheld from that date on.
Each week is the LAST close inside it and is dated by that close (not the Friday the week ends on), so the newest
row says what it is: the latest session in the store. Nothing is interpolated; a tenor without a print that week is null
(the 20Y starts 2020-05).

The primary Treasury chart (today's 11-point curve from web/data/curve.json) does not read this file; only the
Curves / Heat map / 3D chips on the Curve tab do (web/bond_views.js). Never fatal: on any failure the last good file stays.
"""
import json
import os
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = os.path.normpath(os.path.join(ROOT, "..", "sp500-dashboard"))
SRC = os.path.join(SP, "data", "macro_history.parquet")
OUT = os.path.join(ROOT, "web", "data", "curve_hist.json")
TENORS = [("01Y", 1), ("02Y", 2), ("03Y", 3), ("05Y", 5), ("10Y", 10), ("20Y", 20), ("30Y", 30)]
START = "2016-06-01"


def _guard():
    sys.path.insert(0, os.path.join(SP, "pipeline"))
    import yield_guard  # noqa: E402  (leaf module: pandas / numpy only)
    return yield_guard


def build(d, guard=None, start=START):
    """d: DataFrame with columns symbol, date, close (the macro_history shape). Returns the feed dict."""
    import pandas as pd
    guard = guard or _guard()
    syms = [f"TVC:US{t}" for t, _ in TENORS]
    d = d[d["symbol"].isin(syms)].copy()
    d["date"] = pd.to_datetime(d["date"])
    dropped, steps, cols = [], [], {}
    for s in syms:
        x = d[d["symbol"] == s].set_index("date")["close"].sort_index()
        x = x[~x.index.duplicated(keep="last")].astype(float).dropna()
        if x.empty:
            cols[s] = x
            continue
        bad = guard.spikes(x)
        for dt in x[bad].index:
            dropped.append({"tenor": s[-3:], "date": dt.strftime("%Y-%m-%d"), "close": round(float(x[dt]), 3)})
        x = guard.despike(x)
        st = guard.recent_step(x)
        if st:
            steps.append({"tenor": s[-3:], **st})
            x = x[x.index < pd.Timestamp(st["date"])]          # withhold the re-pointed level
        cols[s] = x[x.index >= start]
    daily = pd.DataFrame(cols).reindex(columns=syms)
    daily = daily[daily.notna().any(axis=1)]
    if daily.empty:
        raise ValueError("no US Treasury closes in the history store")
    wk = daily.index.to_period("W-FRI")
    weekly = daily.groupby(wk).last()                         # last close of each tenor inside the week
    stamp = daily.index.to_series().groupby(wk).max()         # dated by the week's last session
    weekly.index = [stamp[p].strftime("%Y-%m-%d") for p in weekly.index]
    y = [[None if v != v else round(float(v), 3) for v in row] for row in weekly[syms].itertuples(index=False)]
    return {
        "meta": {
            "tab": "curve_hist", "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "as_of": daily.index.max().strftime("%Y-%m-%d"),
            "source": "TradingView TVC:US01Y … TVC:US30Y daily closes (Cockpit history store data/macro_history.parquet)",
            "note": "Last close of each week, dated by that session; isolated one-session spikes of 1 pt or more that "
                    "revert are dropped first and a tenor that re-pointed (1 pt step in the last 60 sessions) is withheld "
                    "from the step on (sp500-dashboard/pipeline/yield_guard.py). Nothing interpolated; 20Y starts 2020-05.",
        },
        "tenors": [n for _, n in TENORS], "labels": [t[1:] if t[0] == "0" else t for t, _ in TENORS],
        "weeks": list(weekly.index), "y": y, "dropped": dropped, "steps": steps,
    }


def write(obj, path=OUT):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, separators=(",", ":"), allow_nan=False)
    os.replace(tmp, path)


def main():
    if not os.path.exists(SRC):
        print(f"curve_hist: skipped — no history store at {SRC} (last good file kept)")
        return 0
    try:
        import pandas as pd
        d = pd.read_parquet(SRC, columns=["symbol", "date", "close"])
        obj = build(d)
        write(obj)
    except Exception as e:  # never fatal for the bonds run
        print(f"curve_hist: WARN {type(e).__name__}: {e} (last good file kept)")
        return 0
    nn = sum(v is None for r in obj["y"] for v in r)
    print(f"curve_hist: {len(obj['weeks'])} weeks x {len(obj['tenors'])} tenors to {obj['meta']['as_of']}, "
          f"{nn} empty cells, {len(obj['dropped'])} spikes dropped, {len(obj['steps'])} steps withheld, "
          f"{os.path.getsize(OUT) / 1024:.0f} KB -> web/data/curve_hist.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
