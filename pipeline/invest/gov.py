"""Government side of the Invest tab: what a benchmark bond of each tenor pays today, what it would return over the
next 12 months if yields move, and what it HAS returned — rebuilt month by month from the yield history.

Return method (tested against real Treasury ETFs in tests/test_invest.py): each month-end buy the par bond at that
day's yield, a month later reprice it at the new curve one month further down the maturity line, sell, repeat. That is
what a constant-maturity bond fund does before fees. No bond-level price history is needed.

Vendor quirk (measured 2026-12-23 against Treasury ETFs): US yields before mid-2016 are stamped one session late. It moves a
month-end reading by one day, so monthly work is unaffected; daily work before 2016-07 must not be lined up with other markets.
"""
import sys

import numpy as np
import pandas as pd

from . import maths as M
from . import series as S

# iso2: (name, currency, coupons per year)
MK = {"US": ("United States", "USD", 2), "SG": ("Singapore", "SGD", 2), "GB": ("United Kingdom", "GBP", 2),
      "DE": ("Germany", "EUR", 1), "FR": ("France", "EUR", 1), "IT": ("Italy", "EUR", 2), "ES": ("Spain", "EUR", 1),
      "NL": ("Netherlands", "EUR", 1), "FI": ("Finland", "EUR", 1), "CH": ("Switzerland", "CHF", 1),
      "SE": ("Sweden", "SEK", 1), "NO": ("Norway", "NOK", 1), "DK": ("Denmark", "DKK", 1), "PL": ("Poland", "PLN", 1),
      "JP": ("Japan", "JPY", 2), "CN": ("China", "CNY", 1), "IN": ("India", "INR", 2), "KR": ("South Korea", "KRW", 2),
      "TW": ("Taiwan", "TWD", 1), "HK": ("Hong Kong", "HKD", 2), "AU": ("Australia", "AUD", 2),
      "CA": ("Canada", "CAD", 2)}
STALE_DAYS = 10
FLAT = 40                      # the same yield for 40+ sessions is a dead feed (Korea 1997), not a market


def _guard():
    sys.path.insert(0, str(S.SP / "pipeline"))
    import yield_guard
    return yield_guard


def daily(iso, long):
    """{tenor years: clean daily yield series} for one country (isolated one-session spikes >= 1 pt dropped).
    long = series.split() of the government store."""
    g = _guard()
    out = {}
    for tag, n in S.TEN.items():
        x = long.get(f"TVC:{iso}{tag}")
        if x is None:
            continue
        x = x[(x > -3) & (x < 40)].astype(float)
        if len(x) < 60:
            continue
        x = g.despike(x)
        run = (x != x.shift()).cumsum()
        x = x[run.groupby(run).transform("size") < FLAT]
        st = g.recent_step(x)                      # a >= 1 pt level step in the last 60 sessions = vendor re-point
        if st:
            x = x[x.index < pd.Timestamp(st["date"])]
        out[n] = x
    return out


def month_end(x):
    """Last close of each month; a month whose last print is more than STALE_DAYS before its end is a gap (NaN)."""
    m = x.groupby(x.index.to_period("M")).agg(["last"])["last"]
    d = pd.Series(x.index, index=x.index).groupby(x.index.to_period("M")).last()
    last = x.index.max().to_period("M")
    ok = (d.index.to_timestamp("M").normalize() - d.dt.normalize().values).days <= STALE_DAYS
    m = m.where(ok | (m.index == last))
    return m.reindex(pd.period_range(m.index.min(), m.index.max(), freq="M"))


def panel(iso, long):
    d = daily(iso, long)
    return pd.DataFrame({n: bridge(month_end(x)) for n, x in d.items()}).sort_index(axis=1), d


def bridge(m, most=3):
    """Fill holes of up to `most` missing month-ends on a straight line between the months either side. The return across
    the hole is unchanged; only its split between the missing months is assumed. Longer holes stay holes."""
    hole = m.isna()
    size = hole.groupby((hole != hole.shift()).cumsum()).transform("sum")
    return m.where(~(hole & (size <= most)), m.interpolate(limit_area="inside"))


def monthly_returns(p, f):
    """Total return in % of the constant-maturity par bond of each tenor, month by month (index = month earned)."""
    ten, out = list(p.columns), {}
    for n in ten:
        y0, y1 = p[n].shift(1).values, slide(p, n, n - 1 / 12).values
        out[n] = pd.Series(M.month_return(y0, n, y1, f), index=p.index)
    return pd.DataFrame(out)


def slide(p, n, left):
    """Yield at `left` years on each month's curve, between n and the longest shorter tenor quoted that month
    (n's own yield when nothing shorter is quoted)."""
    low = [k for k in p.columns if k < n]
    y = p[n].copy()
    done = pd.Series(False, index=p.index)
    for k in reversed(low):
        ok = p[k].notna() & ~done
        w = max(0.0, (left - k) / (n - k))
        y = y.where(~ok, p[k] + w * (p[n] - p[k]))
        done |= ok
    return y


def cash_returns(p):
    """Monthly return of rolling the shortest quoted bill/bond (1Y, else 2Y): last month's yield / 12."""
    short = p[p.columns[0]].copy()
    for c in p.columns[1:2]:
        short = short.fillna(p[c])
    return (short.shift(1) / 12).rename("cash"), p.columns[0]


def compound(r):
    return (np.prod(1 + r / 100) - 1) * 100


def window(r, months):
    """Annualised total return over the last `months`; None if any month in the window is missing."""
    x = r.iloc[-months:]
    if len(x) < months or x.isna().any():
        return None
    g = np.prod(1 + x.values / 100)
    return float((g ** (12 / months) - 1) * 100 if months > 12 else (g - 1) * 100)


def drawdown(r):
    """(worst peak-to-trough loss %, peak month, trough month, recovered?) on month-end values of the unbroken tail."""
    x = tail(r)
    if len(x) < 12:
        return None
    w = np.concatenate([[1.0], np.cumprod(1 + x.values / 100)])
    peak = np.maximum.accumulate(w)
    dd = w / peak - 1
    j = int(dd.argmin())
    i = int(w[:j + 1].argmax())
    idx = [x.index[0] - 1] + list(x.index)
    return {"dd": float(dd[j] * 100), "from": str(idx[i]), "to": str(idx[j]), "now": float(dd[-1] * 100)}


def tail(r):
    """The unbroken run of months ending at the last one."""
    x = r.copy()
    while len(x) and np.isnan(x.iloc[-1]):
        x = x.iloc[:-1]
    bad = np.where(x.isna().values)[0]
    return x.iloc[bad[-1] + 1:] if len(bad) else x


def roll12(r):
    """12-month total returns ending each month (NaN when a month is missing)."""
    return ((1 + r / 100).rolling(12, min_periods=12).apply(np.prod, raw=True) - 1) * 100
