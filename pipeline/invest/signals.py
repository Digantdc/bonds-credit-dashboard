"""Do bond entry signals work? One pre-set test, applied to every signal, results shown whatever they say.

Fixed before any result was looked at (2026-12-23):
  Government: 10-year par bond, 22 countries, monthly; outcome = next-12-month total return minus the 1-year (else 2-year)
    yield it started with. Five signals: carry, value, real yield, trend, cushion.
  Corporate: US investment-grade and high-yield indices; outcome = next-12-month index return minus a Treasury of similar
    duration (IG: 10Y, HY: 5Y). Three signals: spread level, spread trend, bank lending standards.
  Statistic: slope of the outcome on the signal (country averages removed), Newey-West / Driscoll-Kraay errors with 12 lags
    because 12-month windows overlap.
  Label: "Holds up"  same sign before and after 2010, |t| >= 2 on all data and >= 1 in each half
         "Leans"     same sign before and after 2010, |t| >= 1 on all data
         "Noise"     anything else, including a signal that worked the opposite way to its premise
  Eight tests in all, so about one in twenty would reach |t| >= 2 by luck; read "Leans" as a hint, not an edge.
"""
import numpy as np
import pandas as pd

from . import gov as G
from . import maths as M

SPLIT = pd.Period("2010-01", "M")
LAGS = 12
GOV = {"carry": "Carry: a year of yield plus roll-down, minus the cash rate (pts)",
       "value": "Value: today's yield against its own last 10 years (percentile)",
       "real": "Real yield: 10-year yield minus the latest inflation print (pts)",
       "trend": "Trend: yield below its own 12-month average (pts)",
       "cushion": "Cushion: yield rise that wipes out a year of return, in years of normal yield moves"}


def fwd12(r):
    """Return over months t+1 … t+12, stamped at t."""
    return G.roll12(r).shift(-12)


def pct_rank(x, win=120, need=60):
    """Percentile (0-100) of the last value inside its own trailing window."""
    return x.rolling(win, min_periods=need).apply(lambda w: 100 * (w[~np.isnan(w)] <= w[-1]).mean(), raw=True)


def features(iso, p, dly, cpi, f):
    """Month-end signals known at the time, for the 10-year. p = month-end yields, dly = daily yields."""
    y10 = p[10]
    lows = [n for n in p.columns if n < 10]
    cash = p[lows[0]].copy()
    for n in lows[1:2]:
        cash = cash.fillna(p[n])
    vol = (dly[10].diff().rolling(250, min_periods=120).std() * np.sqrt(252) * 100)
    vol = vol.groupby(vol.index.to_period("M")).last().reindex(p.index)
    roll = G.slide(p, 10, 9).where(p[lows].notna().any(axis=1))
    carry = M.year_return(y10.values, 10, roll.values, f) - cash.values
    cush = M.par_cushion(y10.values, 10, roll.values, f) / vol.values
    infl = pd.Series(dtype=float)
    if cpi is not None and len(cpi):
        infl = cpi.groupby(cpi.index.to_period("M")).last()
        infl.index = infl.index + 1                                           # a month's print is out the month after
        infl = infl.reindex(p.index).ffill(limit=3)
    return pd.DataFrame({"carry": carry, "value": pct_rank(y10).values,
                         "real": (y10 - infl).values if len(infl) else np.nan,
                         "trend": (y10.rolling(12, min_periods=10).mean() - y10).values, "cushion": cush}, index=p.index)


def slope(df):
    """OLS slope of y on x after removing group means; t-stat with date-clustered Newey-West errors."""
    d = df.dropna()
    if len(d) < 60:
        return None
    x = d["x"] - d.groupby("g")["x"].transform("mean")
    y = d["y"] - d.groupby("g")["y"].transform("mean")
    sxx = float((x * x).sum())
    if sxx <= 0:
        return None
    b = float((x * y).sum() / sxx)
    s = (x * (y - b * x)).groupby(d["t"]).sum().sort_index()
    s = s.reindex(pd.period_range(s.index.min(), s.index.max(), freq="M"), fill_value=0.0).values
    v = float((s * s).sum())
    for k in range(1, LAGS + 1):
        v += 2 * (1 - k / (LAGS + 1)) * float((s[k:] * s[:-k]).sum())
    return {"b": b, "t": b / (np.sqrt(max(v, 1e-12)) / sxx), "n": len(d)}


def label(a, h1, h2):
    if not (a and h1 and h2):
        return "Too short"
    same = h1["b"] > 0 and h2["b"] > 0 and a["b"] > 0      # every signal is oriented so that higher should be better
    if same and abs(a["t"]) >= 2 and abs(h1["t"]) >= 1 and abs(h2["t"]) >= 1:
        return "Holds up"
    return "Leans" if same and abs(a["t"]) >= 1 else "Noise"


def thirds(d):
    """Outcome by low / middle / high third of the signal (each group's own thirds)."""
    d = d.dropna().copy()
    d["q"] = d.groupby("g")["x"].transform(lambda s: pd.qcut(s.rank(method="first"), 3, labels=False))
    out = []
    for q in range(3):
        z = d[d["q"] == q]
        out.append({"avg": float(z["y"].mean()), "win": float((z["y"] > 0).mean() * 100),
                    "p10": float(z["y"].quantile(.1)), "n": len(z)})
    return out


def study(d):
    a, h1, h2 = slope(d), slope(d[d["t"] < SPLIT]), slope(d[d["t"] >= SPLIT])
    return {"label": label(a, h1, h2), "t": a and a["t"], "t_pre": h1 and h1["t"], "t_post": h2 and h2["t"],
            "n": a and a["n"], "from": str(d.dropna()["t"].min()), "thirds": thirds(d)}
