"""fed_path.py — the Fed policy path the futures market prices, meeting by meeting (BUILD-DEC2, 2026-12-15).

Why: the Decide tab shows where yields are today, not where the market expects the policy rate to go. CME FedWatch is
the benchmark read; this rebuilds it from the same contracts and adds what FedWatch lacks: the price hit for each of our
bond buckets if yields move with the path.

Feeds (all free, TradingView only, ~16 short websocket sessions + 1 scanner call + 1 federalreserve.gov page a run):
  CBOT 30-Day Fed Funds futures (ZQ): contract list + open interest from the anonymous scanner (futures/scan), daily
      closes from the chart websocket (pipeline/history.py). A contract settles at 100 − the month's average daily
      effective fed funds rate (EFFR), so implied average = 100 − price.
  FRED:EFFR, FRED:DFEDTARU / DFEDTARL (target range) — TradingView's FRED feed, daily bars.
  FOMC calendar — federalreserve.gov/monetarypolicy/fomccalendars.htm (fallback: the list below, checked 2026-12-15).
  web/data/bonds.json + curve.json (bucket durations, Treasury yields) and curve_hist.json (pass-through betas).

Method:
  Path. Rate in force between meetings = one unknown per meeting (r1..rK); r0 = the latest EFFR until the first meeting
  (a decision takes effect the day after the statement). Each contract month gives one equation: calendar-day average of
  the rates in force = 100 − price (days already past use the actual EFFR). All months through the last liquid contract
  are solved together by weighted least squares (open-interest weights) — FedWatch picks one contract per meeting; the
  joint fit uses every contract and reports its worst residual.
  Probabilities. FedWatch's binary tree: each meeting's expected move Δ is split between the two nearest 25 bp outcomes
  (Δ = +8 bp → 32% hike 25 / 68% hold), compounded meeting by meeting into a distribution over target ranges.
  Bucket hit. price change ≈ − modified duration × yield change; the yield change is the priced policy move (parallel)
  or the policy move × the tenor's measured pass-through (beta of 4-week Treasury changes on the 1-year, 3 years weekly).

Output: web/data/fed_path.json. A failed pull keeps the last good file. Never fatal for the bonds run.
Usage: python3 pipeline/fed_path.py [--dry-run] [--offline-prices FILE]
"""
import argparse
import asyncio
import calendar
import datetime as dt
import json
import math
import os
import re
import ssl
import sys
import urllib.request
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history as H  # noqa: E402  (TradingView chart websocket client)

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("FED_PATH_DATA") or (ROOT / "web" / "data"))   # read dir (override for a dry run)
OUT = ROOT / "web" / "data" / "fed_path.json"
try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:  # pragma: no cover
    CTX = ssl.create_default_context()
UA = "Mozilla/5.0 (compatible; TradingCockpit/1.0)"
MCODE = "FGHJKMNQUVXZ"
MIN_OI = 1000            # contracts below this open interest are shown but weighted 0.25 in the fit
MAX_MONTHS = 15          # current month + 14
# FOMC decision days (the second day of each meeting). Fallback only — the run reads federalreserve.gov first.
FOMC_FALLBACK = ["2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28",
                 "2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15",
                 "2027-10-27", "2027-11-17"]
SEP_MEETINGS = {"2026-03-18", "2026-06-17", "2026-09-16", "2026-12-09", "2027-03-17", "2027-06-09", "2027-09-15",
                "2027-11-17"}   # meetings with a Summary of Economic Projections (the * on the Fed's calendar)
MONTHS = {m: i for i, m in enumerate(calendar.month_name) if m}


def http(url, data=None, timeout=30):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.read()


def fomc_dates():
    """[(decision date ISO, has projections)] from the Fed's calendar page; the fallback list if it cannot be read."""
    try:
        h = http("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").decode("utf-8", "ignore")
        out = []
        for m in re.finditer(r"(\d{4}) FOMC Meetings", h):
            yr = int(m.group(1))
            seg = h[m.end():m.end() + 30000]
            nxt = seg.find("FOMC Meetings")
            seg = seg[:nxt] if nxt > 0 else seg
            for mon, days in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<', seg, re.S):
                mon = mon.split("/")[0].strip()          # "April/May" + "30-1": the decision day falls in the 2nd month
                d = re.findall(r"\d+", days)
                if mon not in MONTHS or not d:
                    continue
                mo = MONTHS[mon]
                day = int(d[-1])
                if len(d) == 2 and int(d[-1]) < int(d[0]):
                    mo = mo % 12 + 1
                try:
                    out.append((dt.date(yr, mo, day).isoformat(), "*" in days))
                except ValueError:
                    continue
        out = sorted(set(out))
        if len(out) >= 8:
            return out, "federalreserve.gov"
    except Exception as e:  # noqa: BLE001
        print(f"fed_path: WARN FOMC calendar not read ({type(e).__name__}: {e}) — using the built-in list")
    return [(d, d in SEP_MEETINGS) for d in FOMC_FALLBACK], "built-in list (checked 2026-12-15)"


def zq_contracts():
    """CBOT ZQ contracts from the scanner: [{sym, y, m, oi, vol, close}] sorted by month."""
    body = {"columns": ["name", "close", "expiration", "open_interest", "volume"],
            "filter": [{"left": "name", "operation": "match", "right": "^ZQ[FGHJKMNQUVXZ]20"}],
            "range": [0, 80], "sort": {"sortBy": "expiration", "sortOrder": "asc"}}
    d = json.loads(http("https://scanner.tradingview.com/futures/scan", json.dumps(body).encode()))
    out = []
    for x in d.get("data", []):
        if not x["s"].startswith("CBOT:ZQ"):
            continue
        name, close, _exp, oi, vol = x["d"]
        m = re.match(r"ZQ([FGHJKMNQUVXZ])(\d{4})$", name or "")
        if not m:
            continue
        out.append({"sym": x["s"], "y": int(m.group(2)), "m": MCODE.index(m.group(1)) + 1, "oi": oi or 0, "vol": vol or 0,
                    "close": close})
    return sorted(out, key=lambda c: (c["y"], c["m"]))


def bars_by_date(bars):
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date(): float(v[4]) for t, v in (bars or {}).items()
            if v and v[4] is not None}


def at_or_before(series, day):
    keys = [k for k in series if k <= day]
    return (max(keys), series[max(keys)]) if keys else (None, None)


def daily_effr(effr, start, end, r0):
    """{date: EFFR in force} for start..end: the published fixing, carried over weekends/holidays; r0 after the last."""
    out, last = {}, None
    known = sorted(effr)
    d = start
    while d <= end:
        if d in effr:
            last = effr[d]
        elif last is None:
            prev = [k for k in known if k < d]
            last = effr[prev[-1]] if prev else r0
        out[d] = last
        d += dt.timedelta(days=1)
    return out


def solve(asof, prices, effr, meetings, oi):
    """Least-squares path. prices {(y, m): price} for months from asof's month on; effr {date: rate}; meetings [date]
    (decision days after asof). Returns (r0, [r1..rK], residuals_bp {(y,m): bp}, months used)."""
    known = sorted(k for k in effr if k <= asof)
    if not known:
        raise ValueError("no EFFR on or before the as-of date")
    r0 = effr[known[-1]]
    months = sorted(k for k in prices if (k[0], k[1]) >= (asof.year, asof.month))[:MAX_MONTHS]
    eff = [m + dt.timedelta(days=1) for m in meetings]
    last_day = dt.date(months[-1][0], months[-1][1], calendar.monthrange(*months[-1])[1])
    eff = [e for e in eff if e <= last_day]
    K = len(eff)
    first = dt.date(months[0][0], months[0][1], 1)
    past = daily_effr(effr, first, asof, r0)           # days up to and including asof use the actual fixing
    A, b, w, used = [], [], [], []
    for (y, m) in months:
        N = calendar.monthrange(y, m)[1]
        row = np.zeros(K)
        const = 0.0
        for day in range(1, N + 1):
            d = dt.date(y, m, day)
            if d <= asof:
                const += past[d]
                continue
            k = sum(1 for e in eff if e <= d)         # how many decisions are in force on d
            if k == 0:
                const += r0
            else:
                row[k - 1] += 1.0
        target = N * (100.0 - prices[(y, m)])
        if not row.any():
            continue                                    # no unknown in this month (diagnostic only)
        A.append(row / N)
        b.append((target - const) / N)
        w.append(1.0 if oi.get((y, m), 0) >= MIN_OI else 0.25)
        used.append((y, m))
    A, b, w = np.array(A), np.array(b), np.sqrt(np.array(w))
    if len(A) < K or K == 0:
        raise ValueError(f"{len(A)} usable contract months for {K} meetings")
    x, *_ = np.linalg.lstsq(A * w[:, None], b * w, rcond=None)
    res = {k: float((A[i] @ x - b[i]) * 100) for i, k in enumerate(used)}
    return r0, [float(v) for v in x], res, eff


def tree(r0, path, lo, step=0.25):
    """FedWatch binary tree. Returns per meeting: move probabilities (this meeting) and the target-range distribution."""
    dist = {0: 1.0}                                     # steps of 25 bp from the current range
    prev, out = r0, []
    for r in path:
        delta = (r - prev) / step                       # expected move in steps
        f = math.floor(delta)
        p_up = delta - f
        own = {f: 1 - p_up, f + 1: p_up}
        nd = {}
        for s, p in dist.items():
            for mv, q in own.items():
                if q > 1e-9:
                    nd[s + mv] = nd.get(s + mv, 0) + p * q
        dist = nd
        out.append({"own": own, "dist": dict(sorted(dist.items()))})
        prev = r
    return out


def par_mod_dur(y_pct, years, freq=2):
    y = y_pct / 100 / freq
    n = years * freq
    if y <= 0:
        return years
    return (1 - (1 + y) ** -n) / y / freq           # modified duration of a par bond


def med(v):
    v = sorted(x for x in v if isinstance(x, (int, float)) and math.isfinite(x))
    if not v:
        return None
    m = len(v) // 2
    return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2


def betas():
    """Pass-through: beta of 4-week changes of each Treasury tenor on the 1-year, last 3 years of weekly closes."""
    try:
        d = json.loads((DATA / "curve_hist.json").read_text())
        Y = np.array([[np.nan if v is None else v for v in r] for r in d["y"]], dtype=float)[-(52 * 3 + 4):]
        dy = Y[4:] - Y[:-4]
        x = dy[:, 0]
        out = []
        for j, t in enumerate(d["tenors"]):
            m = ~np.isnan(x) & ~np.isnan(dy[:, j])
            bta = float(np.cov(x[m], dy[m, j])[0, 1] / np.var(x[m], ddof=1)) if m.sum() > 20 else None
            out.append([t, round(bta, 2) if bta is not None else None])
        return {"tenors": out, "window": f"{d['weeks'][-(52 * 3)]} to {d['weeks'][-1]}", "how": "beta of 4-week yield changes on the 1-year Treasury, weekly closes"}
    except Exception as e:  # noqa: BLE001
        print(f"fed_path: WARN pass-through betas unavailable ({type(e).__name__}: {e})")
        return None


def beta_at(B, years):
    if not B or years is None:
        return 1.0
    pts = [(t, b) for t, b in B["tenors"] if b is not None]
    if years <= pts[0][0]:
        return pts[0][1]
    for (a, ba), (c, bc) in zip(pts, pts[1:]):
        if a <= years <= c:
            return ba + (years - a) / (c - a) * (bc - ba)
    return pts[-1][1]


def buckets(B):
    """USD bucket durations from bonds.json (the Decide grid's rules) + the Treasury benchmarks from curve.json."""
    out = []
    try:
        bj = json.loads((DATA / "bonds.json").read_text())
        C = {c: i for i, c in enumerate(bj["cols"])}
        g = lambda r, k: r[C[k]] if k in C else None  # noqa: E731
        grp = {}
        for r in bj["rows"]:
            if (g(r, "ccy") or "USD") != "USD":
                continue
            yrs, dur, desc = g(r, "years"), g(r, "dur"), g(r, "desc") or ""
            if not isinstance(yrs, (int, float)) or yrs > 50 or re.search(r"\bperp", desc, re.I):
                continue
            kind = "gov" if g(r, "kind") == "government" else "corp"
            ten = "long" if yrs > 10 else "mid" if yrs >= 3 else "short"
            grp.setdefault((kind, ten), []).append((yrs, dur))
        lab = {"gov": "Government & agency", "corp": "Corporate"}
        tl = {"short": "short < 3y", "mid": "3–10y", "long": "> 10y"}
        for kind in ("gov", "corp"):
            for ten in ("short", "mid", "long"):
                rows = grp.get((kind, ten), [])
                d, y = med([r[1] for r in rows]), med([r[0] for r in rows])
                if d is None:
                    continue
                out.append({"key": f"{kind}-{ten}", "label": f"{lab[kind]} {tl[ten]}", "group": "Decide bucket (USD)",
                            "n": len(rows), "dur": round(d, 2), "years": round(y, 1), "beta": round(beta_at(B, y), 2)})
    except Exception as e:  # noqa: BLE001
        print(f"fed_path: WARN bond buckets unavailable ({type(e).__name__}: {e})")
    try:
        cv = json.loads((DATA / "curve.json").read_text())
        tsy = cv.get("treasury") or {}
        for k, yrs in (("US02Y", 2), ("US05Y", 5), ("US10Y", 10), ("US30Y", 30)):
            y = (tsy.get(k) or {}).get("y") if isinstance(tsy.get(k), dict) else (cv.get("curves") or {}).get(k)
            if isinstance(y, (int, float)):
                out.append({"key": k, "label": f"{yrs}-year Treasury", "group": "Treasury benchmark", "yield": round(y, 3),
                            "dur": round(par_mod_dur(y, yrs), 2), "years": yrs, "beta": round(beta_at(B, yrs), 2)})
    except Exception as e:  # noqa: BLE001
        print(f"fed_path: WARN Treasury benchmarks unavailable ({type(e).__name__}: {e})")
    return out


def rng(lo, s):
    a = lo + 0.25 * s
    return f"{a:.2f}–{a + 0.25:.2f}"


def build(contracts, bars, meetings_all, cal_src):
    zq = {(c["y"], c["m"]): c for c in contracts}
    closes = {k: bars_by_date(bars.get(c["sym"])) for k, c in zq.items()}
    effr = bars_by_date(bars.get("FRED:EFFR"))
    tu, tl = bars_by_date(bars.get("FRED:DFEDTARU")), bars_by_date(bars.get("FRED:DFEDTARL"))
    if not effr:
        raise ValueError("no EFFR bars")
    front = [k for k in sorted(closes) if closes[k]]
    asof = max(max(closes[k]) for k in front[:3]) if front else None
    if asof is None:                                     # websocket gave nothing: scanner closes, dated today
        asof = dt.date.today()
        closes = {k: {asof: c["close"]} for k, c in zq.items() if c["close"]}
    oi = {k: c["oi"] for k, c in zq.items()}

    def snapshot(day):
        px = {}
        for k, s in closes.items():
            d0, v = at_or_before(s, day)
            if v is not None and d0 is not None and (day - d0).days <= 6:
                px[k] = v
        meet = [dt.date.fromisoformat(m) for m, _ in meetings_all if dt.date.fromisoformat(m) >= day]
        return solve(day, px, {d: v for d, v in effr.items() if d <= day}, meet, oi), px

    (r0, path, res, eff), px = snapshot(asof)
    hi_d, hi = at_or_before(tu, asof)
    _, lo = at_or_before(tl, asof)
    if hi is None:
        raise ValueError("no target range")
    lo = lo if lo is not None else hi - 0.25
    since = None
    for d in sorted(tu, reverse=True):
        if abs(tu[d] - hi) > 1e-9:
            break
        since = d
    prev_hi = None
    if since:
        p = [d for d in tu if d < since]
        prev_hi = tu[max(p)] if p else None
    T = tree(r0, path, lo)
    sep = dict(meetings_all)
    meets = []
    for i, e in enumerate(eff):
        dec = e - dt.timedelta(days=1)
        own, dist = T[i]["own"], T[i]["dist"]
        pc = sum(p for s, p in own.items() if s < 0)
        ph = sum(p for s, p in own.items() if s > 0)
        cum_up = sum(p for s, p in dist.items() if s > 0)
        cum_dn = sum(p for s, p in dist.items() if s < 0)
        meets.append({
            "date": dec.isoformat(), "sep": bool(sep.get(dec.isoformat())), "rate": round(path[i], 4),
            "move_bp": round((path[i] - (path[i - 1] if i else r0)) * 100, 1), "cum_bp": round((path[i] - r0) * 100, 1),
            "p_cut": round(pc, 4), "p_hold": round(1 - pc - ph, 4), "p_hike": round(ph, 4),
            "own": [{"bp": int(s * 25), "p": round(p, 4)} for s, p in sorted(own.items()) if p > 5e-4],
            "dist": [{"range": rng(lo, s), "steps": s, "p": round(p, 4)} for s, p in dist.items() if p > 5e-4],
            "p_above": round(cum_up, 4), "p_below": round(cum_dn, 4),
        })
    hist = {}
    for lab, days in (("1w", 7), ("1m", 30)):
        try:
            day = asof - dt.timedelta(days=days)
            (h0, hp, _, he), _ = snapshot(day)
            hist[lab] = {"as_of": day.isoformat(), "effr": h0,
                         "path": [{"date": (e - dt.timedelta(days=1)).isoformat(), "rate": round(r, 4)} for e, r in zip(he, hp)]}
        except Exception as e:  # noqa: BLE001
            print(f"fed_path: WARN {lab}-ago path not solved ({type(e).__name__}: {e})")
    B = betas()
    pk = max(range(len(path)), key=lambda i: path[i]) if path else None
    tr = min(range(len(path)), key=lambda i: path[i]) if path else None
    months = []
    for k in sorted(px):
        c = zq[k]
        months.append({"sym": c["sym"], "month": f"{k[0]}-{k[1]:02d}", "price": px[k], "implied": round(100 - px[k], 4),
                       "oi": c["oi"], "vol": c["vol"], "thin": c["oi"] < MIN_OI, "fit_bp": round(res[k], 1) if k in res else None})
    doc = {
        "meta": {"tab": "fed_path", "generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "as_of": asof.isoformat(),
                 "sources": [
                     {"name": "CBOT 30-Day Federal Funds futures (ZQ), daily closes via TradingView (CME data delayed 10 min)",
                      "url": "https://www.tradingview.com/symbols/CBOT-ZQ1!/"},
                     {"name": "Effective federal funds rate and target range (FRED: EFFR, DFEDTARU, DFEDTARL) via TradingView",
                      "url": "https://fred.stlouisfed.org/series/EFFR"},
                     {"name": f"FOMC meeting calendar ({cal_src})", "url": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"}],
                 "method": "Implied average = 100 − futures price. One unknown rate per meeting, solved jointly across all "
                           "contract months by open-interest-weighted least squares; days already past use the actual EFFR. "
                           "Probabilities follow CME FedWatch's binary tree over 25 bp steps. Bucket hit = −modified "
                           "duration × yield change.",
                 "fit_max_bp": round(max((abs(v) for v in res.values()), default=0), 1)},
        "target": {"lo": lo, "hi": hi, "since": since.isoformat() if since else None, "prev_hi": prev_hi},
        "effr": {"rate": r0, "date": max(d for d in effr if d <= asof).isoformat(), "spread_to_lo_bp": round((r0 - lo) * 100, 1)},
        "meetings": meets,
        "peak": {"date": meets[pk]["date"], "rate": meets[pk]["rate"], "cum_bp": meets[pk]["cum_bp"]} if pk is not None else None,
        "trough": {"date": meets[tr]["date"], "rate": meets[tr]["rate"], "cum_bp": meets[tr]["cum_bp"]} if tr is not None else None,
        "end": {"date": meets[-1]["date"], "rate": meets[-1]["rate"], "cum_bp": meets[-1]["cum_bp"]} if meets else None,
        "history": hist,
        "contracts": months,
        "betas": B,
        "buckets": buckets(B),
    }
    doc["headline"] = headline(doc)
    return doc


def fmt_d(iso):
    d = dt.date.fromisoformat(iso)
    return f"{calendar.month_abbr[d.month]} {d.year}"


def headline(doc):
    t, pk, end, m = doc["target"], doc["peak"], doc["end"], doc["meetings"]
    if not m:
        return ""
    cur = f"{t['lo']:.2f}–{t['hi']:.2f}%"
    pk_bp, end_bp = pk["cum_bp"], end["cum_bp"]
    lo_r = doc["trough"]
    if pk_bp >= 12.5:
        n = pk_bp / 25
        s = (f"Futures price about {n:.1f} more quarter-point hike{'s' if n >= 1.5 else ''} (+{pk_bp:.0f} bp) by "
             f"{fmt_d(pk['date'])}, from today's {cur} target")
        if pk_bp - end_bp >= 8:
            s += f", then {pk_bp - end_bp:.0f} bp of cuts by {fmt_d(end['date'])}"
    elif lo_r["cum_bp"] <= -12.5:
        n = -lo_r["cum_bp"] / 25
        s = (f"Futures price about {n:.1f} quarter-point cut{'s' if n >= 1.5 else ''} ({lo_r['cum_bp']:.0f} bp) by "
             f"{fmt_d(lo_r['date'])}, from today's {cur} target")
    else:
        s = f"Futures price the Fed on hold near today's {cur} target through {fmt_d(end['date'])} ({end_bp:+.0f} bp)"
    nx = m[0]
    lean = "hike" if nx["p_hike"] > nx["p_cut"] else "cut"
    pl = max(nx["p_hike"], nx["p_cut"])
    s += f". Next meeting {dt.date.fromisoformat(nx['date']).strftime('%-d %b')}: {pl * 100:.0f}% {lean}, {nx['p_hold'] * 100:.0f}% hold."
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="print, do not write")
    ap.add_argument("--bars", type=int, default=60)
    ap.add_argument("--out", default="", help="write here instead of web/data/fed_path.json")
    a = ap.parse_args()
    global OUT
    if a.out:
        OUT = Path(a.out).resolve()
    try:
        meetings, cal_src = fomc_dates()
        contracts = zq_contracts()
        today = dt.date.today()
        contracts = [c for c in contracts if (c["y"], c["m"]) >= (today.year, today.month)][:MAX_MONTHS + 1]
        if len(contracts) < 8:
            raise ValueError(f"only {len(contracts)} ZQ contracts from the scanner")
        specs = [(c["sym"], H.spec_plain(c["sym"])) for c in contracts]
        specs += [(s, H.spec_plain(s)) for s in ("FRED:EFFR", "FRED:DFEDTARU", "FRED:DFEDTARL")]
        bars = asyncio.run(H.pull_many(specs, a.bars, 4))
        doc = build(contracts, bars, meetings, cal_src)
    except Exception as e:  # noqa: BLE001
        print(f"fed_path: WARN not rebuilt ({type(e).__name__}: {e}) — kept the last good file")
        return 0
    if not a.dry_run:
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
        os.replace(tmp, OUT)
    print(f"fed_path: {len(doc['meetings'])} meetings, {len(doc['contracts'])} contracts, fit ≤{doc['meta']['fit_max_bp']} bp, "
          f"as of {doc['meta']['as_of']} — {doc['headline']}{'' if a.dry_run else ' -> ' + str(OUT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
