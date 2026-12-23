"""Bond arithmetic for the Invest tab. Pure functions, numpy only, no I/O.

Yields are in % (5.02), coupons in % of face, prices per 100 face, shocks in bp. `f` = coupons per year.
A "benchmark bond" is a par bond at the curve's own yield: coupon = yield, price = 100.
"""
import numpy as np


def flows(coupon, years, f=2):
    """(times in years, cash per 100 face). The first coupon falls at the stub so a bond of any age is handled."""
    n = max(1, int(np.ceil(years * f - 1e-9)))
    t = years - np.arange(n - 1, -1, -1) / f
    cf = np.full(n, coupon / f)
    cf[-1] += 100.0
    return t, cf


def dirty(coupon, years, y, f=2):
    """Full (dirty) price: every remaining cash flow discounted at yield y."""
    if years <= 0:
        return 100.0
    t, cf = flows(coupon, years, f)
    return float(np.sum(cf / (1 + y / 100 / f) ** (f * t)))


def accrued(coupon, years, f=2):
    n = max(1, int(np.ceil(years * f - 1e-9)))
    stub = years - (n - 1) / f                      # time to the next coupon
    return coupon / f * (1 - stub * f)


def clean(coupon, years, y, f=2):
    return dirty(coupon, years, y, f) - accrued(coupon, years, f)


def risk(coupon, years, y, f=2):
    """Macaulay duration (years), modified duration, convexity, DV01 per 100 face."""
    t, cf = flows(coupon, years, f)
    k = 1 + y / 100 / f
    pv = cf / k ** (f * t)
    p = pv.sum()
    mac = float((t * pv).sum() / p)
    mod = mac / k
    cvx = float((pv * t * (t + 1 / f)).sum() / p / k ** 2)
    return {"mac": mac, "mod": mod, "cvx": cvx, "dv01": mod * p / 1e4}


def curve_at(pts, years):
    """Yield at `years` on [(tenor, yield)…]: linear between quoted tenors, flat beyond the ends."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return float(np.interp(years, xs, ys))


def horizon(coupon, years, y_end, h=1.0, y0=None, f=2):
    """Total return in % from holding h years then repricing at y_end. Coupons received are reinvested at y0
    (the starting yield; default the coupon). Handles maturity inside the horizon: the cash sits at y0 to the end."""
    y0 = coupon if y0 is None else y0
    p0 = dirty(coupon, years, y0, f)
    t, cf = flows(coupon, years, f)
    got = t <= h + 1e-9
    fv = float(np.sum(cf[got] * (1 + y0 / 100 / f) ** (f * (h - t[got]))))
    left = years - h
    return (fv + (dirty(coupon, left, y_end, f) if left > 1e-9 else 0.0)) / p0 * 100 - 100


def cushion(coupon, years, roll_y, target=0.0, h=1.0, y0=None, f=2):
    """bp the yield can rise (from the rolled-down yield `roll_y`) over h years before the total return falls to
    `target` %. None when the bond matures inside the horizon (its return cannot fall below the target by price)."""
    if years - h <= 0.05:
        return None
    lo, hi = -400.0, 5000.0
    fn = lambda s: horizon(coupon, years, roll_y + s / 100, h, y0, f) - target
    if fn(lo) < 0:
        return None
    if fn(hi) > 0:
        return hi
    for _ in range(60):
        mid = (lo + hi) / 2
        if fn(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ── vectorised forms for par bonds of whole-year maturity (same results as above; tests/test_invest.py checks) ──
def par_price(c, n, y, f=2):
    """Price just after a coupon of a bond with n whole years left."""
    c, y = np.asarray(c, float), np.asarray(y, float)
    i, m = y / 100 / f, n * f
    with np.errstate(divide="ignore", invalid="ignore"):
        ann = np.where(np.abs(i) < 1e-9, m, (1 - (1 + i) ** -m) / i)
    return c / f * ann + 100 * (1 + i) ** -m


def par_mod(y, n, f=2):
    """Modified duration of a bond priced at 100: the value of 1 a year for its life (n when the yield is 0)."""
    y = np.asarray(y, dtype=float) / 100
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(np.abs(y) < 1e-9, float(n), (1 - (1 + y / f) ** (-f * n)) / y)


def month_return(y0, n, y1, f=2):
    """% return of a par bond bought at y0 and repriced one month later at y1 (maturity n - 1/12)."""
    return (1 + np.asarray(y1, float) / 100 / f) ** (f / 12) * par_price(y0, n, y1, f) - 100


def year_return(y0, n, y1, f=2):
    """% return over 12 months of a par bond bought at y0 and repriced at y1 with n-1 years left."""
    y0 = np.asarray(y0, float)
    k = 1 + y0 / 100 / f
    got = sum(y0 / f * k ** j for j in range(f))
    return got + (par_price(y0, n - 1, y1, f) if n > 1 else 100.0) - 100


def par_cushion(y0, n, roll, f=2, target=0.0):
    """Vector version of cushion() for par bonds, h = 1 year."""
    lo, hi = np.full(np.shape(y0), -400.0), np.full(np.shape(y0), 5000.0)
    for _ in range(45):
        mid = (lo + hi) / 2
        up = year_return(y0, n, np.asarray(roll) + mid / 100, f) > target
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    return np.where(np.isfinite(np.asarray(y0, float) + np.asarray(roll, float)), (lo + hi) / 2, np.nan)
