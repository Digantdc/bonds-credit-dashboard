"""bond_yield.py - our own estimated yield to maturity for priced bonds TradingView gives no yield (bonds tab fix, lane D).

Used by export_company_pack.py for the Company-view pack (sp500-dashboard/web/data/company_bonds.json) bond tuples:
  slot 15  convertible 0/1 (set by bond_master.merge_into_pack)
  slot 16  OUR estimated yield to maturity, % (3dp), only when slot 1 (TradingView's yield to worst) is null and the bond
           is a plain fixed-rate bullet: fixed coupon (CFI 3rd character F, or no CFI and a fixed coupon), dated
           (maturity after settlement), not convertible, not floating (FRN / CFI V), not an amortising pass-through,
           clean price >= 40. Calls are ignored (a yield to maturity, not to worst).
  slot 17  slot 16 minus the pack's own government curve for the bond's currency (curve.ccy_gov -> curve.treasury /
           curve.curves, linear between tenors, flat beyond the ends: the issuer-curve chart's rule), bp (1dp).
Pricing convention (street / ICMA): coupon dates stepped back from maturity every 12/freq months (month-end kept),
settlement = pack as_of + 2 business days, accrued = coupon/freq x (settle - previous coupon) / (next - previous)
(actual/actual within the period), dirty = clean + accrued, cash flows discounted at y/freq per period with the first
period fractional. freq = TradingView's coupon_frequency for the bond (raw pull), else the currency's convention.
Pure functions, no network.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

FREQ = {"semi-annual": 2, "annual": 1, "quarterly": 4, "monthly": 12, "every-4-months": 3}   # TV coupon_frequency
NO_SCHEDULE = {"pays-at-maturity", "on-effective-pmt-date"}
# currency convention when TradingView has no frequency for the bond (measured on the 2026-10-16 raw pull: EUR/GBP/CHF
# lines are mostly annual, USD/CAD/AUD semi-annual); anything else defaults to semi-annual
ANNUAL_CCY = {"EUR", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "GBP", "CNY", "TWD", "INR", "RON"}
MIN_PRICE = 40.0
MIN_DAYS = 91                       # under ~3 months to maturity a stale or rounded price swings the yield wildly
MIN_SPREAD_BP = -25.0               # an estimate this far BELOW the government curve means the bullet assumption failed
                                    # (an undetected convertible at a premium, an amortising EETC, a fix-to-float call)
MAX_Y, MIN_Y = 0.60, -0.10          # an estimate outside -10% .. 60% is not shown (distressed / bad print)
TENORS = [("01MY", 1 / 12), ("03MY", 0.25), ("06MY", 0.5), ("01Y", 1), ("02Y", 2), ("03Y", 3), ("05Y", 5), ("07Y", 7),
          ("10Y", 10), ("20Y", 20), ("30Y", 30)]                 # mirrors company_charts.js TENORS
FLOAT_RE = re.compile(r"\bFRN\b|\bFLOAT(?:ING|ER)?\b|\bFLTG\b|\bVAR(?:IABLE)?\s+RATE\b|\bSOFR\b|\bEURIBOR\b|\bLIBOR\b|"
                      r"\bSONIA\b|\bESTR\b|\bCMS\b|\bFIX(?:ED)?[- ]TO[- ]FLOAT", re.I)
PERP_RE = re.compile(r"\bPERP(?:ETUAL)?\b|\bUNDATED\b", re.I)
PASS_THROUGH_RE = re.compile(r"PASS[- ]?THRO?U?G?H?|\bPTT\b|\bP/T\b", re.I)


# ----------------------------------------------------------------------------- dates
def add_months(d: dt.date, n: int, eom: bool = False) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m, last if eom else min(d.day, last))


def is_month_end(d: dt.date) -> bool:
    return (d + dt.timedelta(days=1)).month != d.month


def settle_date(as_of, days: int = 2) -> dt.date:
    """as_of + `days` business days (Mon-Fri; no holiday calendar)."""
    d = dt.date.fromisoformat(str(as_of)[:10])
    while days > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            days -= 1
    return d


def schedule(maturity: dt.date, settle: dt.date, freq: int) -> tuple[dt.date, list[dt.date]]:
    """(previous coupon date on or before settle, coupon dates after settle up to maturity)."""
    step, eom = 12 // freq, is_month_end(maturity)
    dates, k = [maturity], 1
    while dates[-1] > settle:
        dates.append(add_months(maturity, -step * k, eom))
        k += 1
    return dates[-1], sorted(dates[:-1])


# ----------------------------------------------------------------------------- price / yield
def _terms(coupon, maturity, settle, freq):
    mat = maturity if isinstance(maturity, dt.date) else dt.date.fromisoformat(str(maturity)[:10])
    st = settle if isinstance(settle, dt.date) else dt.date.fromisoformat(str(settle)[:10])
    prev, nxt = schedule(mat, st, freq)
    w = (nxt[0] - st).days / max(1, (nxt[0] - prev).days)        # fraction of a period to the next coupon
    return float(coupon) / freq, w, len(nxt)


def accrued(coupon, maturity, settle, freq: int = 2) -> float:
    cpn, w, _ = _terms(coupon, maturity, settle, freq)
    return cpn * (1 - w)


def dirty_price(y: float, coupon, maturity, settle, freq: int = 2) -> float:
    """dirty price per 100 at yield y (decimal, compounded freq times a year)."""
    cpn, w, n = _terms(coupon, maturity, settle, freq)
    r = 1 + y / freq
    return sum(cpn / r ** (w + k) for k in range(n)) + 100 / r ** (w + n - 1)


def clean_price(y: float, coupon, maturity, settle, freq: int = 2) -> float:
    return dirty_price(y, coupon, maturity, settle, freq) - accrued(coupon, maturity, settle, freq)


def ytm(clean, coupon, maturity, settle, freq: int = 2) -> float | None:
    """yield to maturity in % from a CLEAN price per 100; None when there is no root in MIN_Y..MAX_Y or < 1 week left."""
    try:
        px, c = float(clean), float(coupon)
        mat = maturity if isinstance(maturity, dt.date) else dt.date.fromisoformat(str(maturity)[:10])
        st = settle if isinstance(settle, dt.date) else dt.date.fromisoformat(str(settle)[:10])
    except (TypeError, ValueError):
        return None
    if not (px > 0) or c < 0 or c != c or (mat - st).days < 7 or freq not in (1, 2, 3, 4, 12):
        return None
    cpn, w, n = _terms(c, mat, st, freq)
    target = px + cpn * (1 - w)

    def pv(y):
        r = 1 + y / freq
        return sum(cpn / r ** (w + k) for k in range(n)) + 100 / r ** (w + n - 1)
    lo, hi = MIN_Y, MAX_Y
    if not (pv(hi) <= target <= pv(lo)):
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if pv(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2 * 100


# ----------------------------------------------------------------------------- eligibility
def freq_of(tv_freq=None, ccy=None) -> int | None:
    """payments a year: TradingView's coupon_frequency, else the currency convention; None = no periodic schedule."""
    if tv_freq in NO_SCHEDULE:
        return None
    if tv_freq in FREQ:
        return FREQ[tv_freq]
    return 1 if (ccy or "USD") in ANNUAL_CCY else 2


def cfi_of(*vals) -> str | None:
    for v in vals:
        if isinstance(v, str) and re.match(r"^D[A-Z]{5}$", v):
            return v
    return None


def why_not(price, coupon, maturity, settle, *, conv=False, cfi=None, typ=None, desc="", flags=(), perp=False) -> str | None:
    """None when the bond qualifies for an estimate, else the reason it does not."""
    if conv:
        return "convertible"
    if price is None or not isinstance(price, (int, float)) or price < MIN_PRICE:
        return "price"
    if coupon is None or perp or not maturity:
        return "terms"
    try:
        if dt.date.fromisoformat(str(maturity)[:10]) <= settle:
            return "terms"
        if (dt.date.fromisoformat(str(maturity)[:10]) - settle).days < MIN_DAYS:
            return "short"
    except ValueError:
        return "terms"
    fl = {str(f).lower() for f in flags or ()}
    t = str(typ or "").lower()
    if fl & {"frn", "floating", "floating_or_other", "perp", "perpetual", "perpetual_or_unknown"} or t in (
            "float", "floating", "convertible", "exchangeable", "overseas_convertible", "convertible_separable"):
        return "floating" if "fl" in t or fl & {"frn", "floating", "floating_or_other"} else "terms"
    if PERP_RE.search(desc or ""):
        return "terms"
    if FLOAT_RE.search(desc or ""):
        return "floating"
    if PASS_THROUGH_RE.search(desc or ""):
        return "pass_through"
    if cfi:
        if cfi[2] != "F":
            return "not_fixed"
    elif t == "zero" and coupon:
        return "terms"
    return None


# ----------------------------------------------------------------------------- government curve (the chart's rule)
def gov_points(curve: dict, ccy: str) -> list[tuple[float, float]]:
    gov = ((curve or {}).get("ccy_gov") or {}).get(ccy or "")
    if not gov:
        return []
    pre, tr, cv = gov[0], (curve.get("treasury") or {}), (curve.get("curves") or {})
    pts = []
    for suf, yrs in TENORS:
        v = tr.get("US" + suf) if pre == "US" else None
        if v is None:
            v = cv.get(pre + suf)
        if isinstance(v, dict):
            v = v.get("y")
        if isinstance(v, (int, float)) and v == v:
            pts.append((yrs, float(v)))
    return pts


def curve_at(pts, yrs):
    if not pts or yrs is None:
        return None
    if yrs <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if yrs <= x1:
            return y0 + (y1 - y0) * (yrs - x0) / (x1 - x0)
    return pts[-1][1]


# ----------------------------------------------------------------------------- TradingView coupon frequency
def tv_freqs(raw_dir: Path, as_of: str | None = None) -> dict:
    """{tv_symbol: coupon_frequency, isin: coupon_frequency} from the raw TradingView pull matching as_of (else the
    newest). Empty when there is none."""
    raws = sorted(Path(raw_dir).glob("finra_*.json"))
    if not raws:
        return {}
    pick = next((p for p in raws if as_of and p.stem == f"finra_{as_of}"), raws[-1])
    try:
        raw = json.load(open(pick, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for r in (raw.get("bonds") or []) + (raw.get("eu_bonds") or []):
        f = r.get("coupon_frequency")
        if not f:
            continue
        if r.get("tv_symbol"):
            out[r["tv_symbol"]] = f
        if r.get("isin"):
            out.setdefault(r["isin"], f)
    return out
