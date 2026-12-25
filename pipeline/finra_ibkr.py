#!/usr/bin/env python3
"""finra_ibkr.py - IBKR price layer for the FINRA (US corporate bond) universe of the Bonds tab.

Why: TradingView moved its bond screener behind its top plan (2026-11-19): scanner bond/scan answers 10 teaser rows for
any range, so build.py has been rebuilding from the last good raw pull (data/raw/finra_2026-11-11.json). The bond list and
its static fields (issuer, coupon, maturity, ratings, sector) still come from that raw; this module re-prices it from the
IB Gateway, and build.py (fetch -> compose_from_ibkr) composes a fresh FINRA raw from the result.

Modes
  resolve   ISIN -> IB conId cache, state/finra_ibkr/conids.json. Incremental: new ISINs from the newest FINRA raw, errors
            retried every run, "no definition" answers re-checked after NEG_RECHECK_DAYS. <= 8 lookups in flight.
  quote     streaming quotes (reqMktData, snapshot=False, regulatorySnapshot=False: not billed per request) in a rolling
            window of <= 80 lines: subscribe, keep the line until bid + ask + both yields arrived or --wait s passed,
            cancel. Only inside US bond hours (Mon-Fri 08:00-17:00 ET); outside them it exits 0 with a message.
            -> data/raw_ibkr/finra_quotes_<US session>.json  {quotes: {isin: {bid, ask, last, close, bidYield,
               askYield, t, ts, mdType, err}}, summary}
  backfill  historical daily BID bars (1 W) for bonds the quote pass left without a bid, capped (--cap 600). IBKR's HMDS
            serialises (~2.7 s a request), so this is the fallback only. The bar whose date equals the target US session
            is used, never simply the last bar (after 17:00 ET the newest bar is dated the next session).
            -> the same quotes file, section "bars".
  nightly   resolve, quote, backfill on one connection (the 02:40 SGT launchd job, pipeline/finra_ibkr_job.sh).
  compose   offline: compose a FINRA raw from the newest quotes file into --out (a dry run of what build.py does).
  status    caches, newest quotes files, last runs (no Gateway).

Composing (compose_raw, called by build.py when the TradingView pull is unusable): every row of the previous raw keeps its
static fields; a row with a usable IBKR price gets close = mid (both sides, spread <= WIDE_SPREAD) else bid else the
session's BID bar; yields from IBKR's bid/ask yields or computed from the price (bond_yield.ytm, street convention, T+1);
change only against a previous close of the same basis (mid vs mid, bid vs bid) at most 4 days older; g-spread,
z-spread and durations cleared so build.py recomputes the g-spread from its Treasury curve and the durations from the cash
flows (a stale z-spread is never shown as fresh). Rows IBKR could not price keep their last price, yields and date
(px_fresh False, change / volume cleared) so their age shows. Volume is not available from IBKR for FINRA prints.

Hard rules: clientId 46 (47, 48 when in use); <= 80 streaming lines and <= 8 contract lookups in flight (the platform cap
is 100 IBKR requests across all processes); never snapshot / regulatorySnapshot; refuses to start (and stops) while the
Cockpit options walk runs (options.lock, run_options.sh / engine_options_ibkr processes), within 20 min of the
23:35 / 03:45 / 04:30 / 05:30 (and 12:00) SGT windows, when gateway_watch is not OK, or after a Gateway-guard trip in the
last 6 h; stops at the first sign of Gateway distress (ibkr_bonds.GatewayGuard, shared guard.json; exit 3).

Run:  python3 pipeline/finra_ibkr.py resolve | quote | backfill [--cap 600] | nightly --stop-at 03:20 | compose | status
Logs: logs/finra_ibkr_<SGT date>.log
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import fcntl
import json
import logging
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bond_yield as BY     # noqa: E402
import config as C          # noqa: E402
import ibkr_bonds as IBB    # noqa: E402  (guards, IB client, Gateway probe; stdlib-only at import)

STATE_DIR = C.STATE / "finra_ibkr"
CONIDS = STATE_DIR / "conids.json"
LAST_RUN = STATE_DIR / "last_run.json"
QUOTES_DIR = C.DATA / "raw_ibkr"
ET = ZoneInfo("America/New_York")
SGT = IBB.SGT
OPTIONS_LOCK = IBB.SP / "data" / "run_state" / "options.lock"

CLIENT_IDS = (46, 47, 48)
RESOLVE_IN_FLIGHT = 8
RESOLVE_RATE = 20.0             # contract lookups a second (IB's API limit is 50 messages a second)
MAX_LINES = 80                  # streaming lines at once (platform cap: 100 IBKR requests across all processes)
QUOTE_RATE = 10.0               # new subscriptions a second (subscribe + cancel = 2 messages)
QUOTE_WAIT = 7.0                # seconds a line stays open when the quote is not complete
BACKFILL_IN_FLIGHT = 8
BACKFILL_CAP = 600
NEG_RECHECK_DAYS = 30
# FIRDS gap-fill re-confirmation (12-18 audit): firds_bonds.py export lists its gap-fill ISINs (GLEIF ISIN map, no
# register; confirmed only by TradingView's bond screener, paid-only since 11-19) in EXTRA_ISINS. While GAP_RECONFIRM
# is True the resolve pass also looks them up as IB contract definitions (secType BOND by ISIN: definition only, never
# quoted; ~125 ISINs, each again after EXTRA_RECHECK_DAYS) and firds_bonds.py counts an 'ok' as the row's confirmation.
GAP_RECONFIRM = False           # owner opt-in pending (sp500-dashboard/state/LANE_dq-bonds-followups.md)
EXTRA_ISINS = STATE_DIR / "extra_isins.json"
EXTRA_RECHECK_DAYS = 30
BOND_HOURS = (dt.time(8, 0), dt.time(17, 0))      # ET, Mon-Fri (SIFMA core session)
FATAL_MD = {101, 200, 300, 321, 354, 10089, 10091, 10168, 10197}   # a market-data line that will not quote
WIDE_SPREAD = 0.10              # ask/bid wider than 10 % of mid: the mid is not a price; the bid is used (jump-checked)
MAX_JUMP = 0.20                 # a one-sided price more than 20 % from the previous close is rejected (bad print)
BIG_MOVE = 0.10                 # counted in the summary for QA
MAX_CHANGE_DAYS = 4             # a 1-day change only against a close at most this many days older
MIN_PRICED_FRAC = 0.30          # build.py composes only when at least this share of the rows got a fresh price
YIELD_DISAGREE = 1.0            # pp: IBKR yield vs the yield computed from the same price, fixed non-callable bonds
# IBKR's bid / ask yields: True = yield to worst, False = yield to maturity. Measured 2026-11-19 (backfill sample of
# binding-call bonds, YIELD_BID vs TradingView's 11-11 YTM / YTW): see state/FINRA_IBKR_STATE.md.
IB_YIELD_TO_WORST = True
BASIS = {"ibkr_mid": "mid", "ibkr_bid": "bid", "ibkr_bar": "bid"}

log = logging.getLogger("finra_ibkr")


# ----------------------------------------------------------------------------- small helpers
def now_et() -> dt.datetime:
    return dt.datetime.now(ET)


def num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


def px_ok(v):
    v = num(v)
    return v if v is not None and 0 < v < 1000 else None


def y_ok(v):
    """A yield, or None. IBKR sends exactly 0 (or -1) where it has none: about 1,900 of 12,000 bonds a session, mostly
    floating-rate notes and perpetuals, 850 of them on one side of the quote only."""
    v = num(v)
    return v if v and v != -1 and -5 < v < 80 else None


def ymd(v) -> str | None:
    """TradingView maturity_date (20291109) -> '2029-11-09'."""
    s = str(v or "")
    if re.fullmatch(r"\d{8}", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", s) else None


def norm_date(s) -> str | None:
    s = str(s or "").strip()
    if re.fullmatch(r"\d{8}.*", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", s) else None


def et_date_of(epoch) -> str | None:
    e = num(epoch)
    return dt.datetime.fromtimestamp(e, ET).date().isoformat() if e else None


def session_epoch(session: str, hh: int = 16) -> int:
    d = dt.date.fromisoformat(session)
    return int(dt.datetime(d.year, d.month, d.day, hh, 0, tzinfo=ET).timestamp())


def read_json(path: Path, default=None):
    return IBB.read_json(path, default)


def atomic_write_json(path: Path, obj, indent=None) -> None:
    IBB.atomic_write_json(path, obj, indent=indent)


# ----------------------------------------------------------------------------- sessions and run guards
def quote_session(at: dt.datetime | None = None) -> tuple[str | None, str]:
    """(US session date, '') inside US bond hours, else (None, why)."""
    at = (at or now_et()).astimezone(ET)
    if at.weekday() >= 5:
        return None, f"US bond market closed ({at:%a %H:%M} ET, weekend)"
    if not (BOND_HOURS[0] <= at.time() < BOND_HOURS[1]):
        return None, (f"outside US bond hours ({at:%a %H:%M} ET; quotes stream Mon-Fri "
                      f"{BOND_HOURS[0]:%H:%M}-{BOND_HOURS[1]:%H:%M} ET = about 21:00-06:00 SGT in winter)")
    return at.date().isoformat(), ""


def target_session(at: dt.datetime | None = None) -> str:
    """The US session whose daily bar the backfill wants: today once the session has opened (08:00 ET, Mon-Fri), else
    the previous weekday. No holiday calendar: a holiday simply has no bar and the bonds stay unpriced."""
    at = (at or now_et()).astimezone(ET)
    d = at.date()
    if at.weekday() < 5 and at.time() >= BOND_HOURS[0]:
        return d.isoformat()
    d -= dt.timedelta(days=1)
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d.isoformat()


def options_lock_held(lock_dir: Path | None = None) -> str | None:
    """run_options.sh takes data/run_state/options.lock with mkdir and writes its pid a moment later: a lock directory
    without a readable pid counts as held (a run just starting); a dead pid is stale, not held."""
    p = Path(lock_dir or OPTIONS_LOCK)
    if not p.is_dir():
        return None
    try:
        pid = int((p / "pid").read_text().strip())
    except (OSError, ValueError):
        return "options walk starting (options.lock held, no pid yet)"
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    except PermissionError:
        pass
    return f"options walk running (options.lock held by pid {pid})"


def refuse_reason(at: dt.datetime | None = None, ps_out: str | None = None, lock_dir: Path | None = None) -> str | None:
    """Why this process must not talk to the Gateway now (None = clear): the options / Gateway-restart windows
    (+/- 20 min of 23:35 / 03:45 / 04:30 / 05:30 and 12:00 SGT), the options lock, an options process."""
    at = (at or IBB.now_sgt()).astimezone(SGT)
    return IBB.blackout_reason(at) or options_lock_held(lock_dir) or IBB.options_running(ps_out)


class Stop(IBB.StopFlag):
    """ibkr_bonds.StopFlag (stop-at, windows, options processes) plus the options lock."""

    def check(self, headroom_min: float = 0) -> str | None:
        r = super().check(headroom_min)
        if r is None and time.time() - getattr(self, "_last_lock", 0) > 20:
            self._last_lock = time.time()
            r = options_lock_held()
            if r:
                self.reason = r
        return r


def preflight(force: bool = False) -> str | None:
    return refuse_reason() or IBB.preflight(force=force)


# ----------------------------------------------------------------------------- raw universe
def raw_paths(raw_dir: Path | None = None) -> list[Path]:
    return sorted((raw_dir or C.RAW).glob("finra_*.json"))


def universe(raw_dir: Path | None = None) -> tuple[str | None, list[dict]]:
    """(raw name, rows) of the newest FINRA raw: [{isin, vol, mat}] most traded first (the order quotes go out in, so a
    cut-short run still covers the liquid names)."""
    for p in reversed(raw_paths(raw_dir)):
        raw = read_json(p, {}) or {}
        rows = raw.get("bonds") or []
        if not rows:
            continue
        out, seen = [], set()
        for r in rows:
            isin = r.get("isin")
            if not isin or isin in seen:
                continue
            seen.add(isin)
            out.append({"isin": isin, "vol": num(r.get("volume")) or 0.0, "out": num(r.get("outstanding_amount")) or 0.0,
                        "mat": ymd(r.get("maturity_date"))})
        out.sort(key=lambda x: (-x["vol"], -x["out"], x["isin"]))
        return p.name, out
    return None, []


# ----------------------------------------------------------------------------- conId cache
def load_conids() -> dict:
    return (read_json(CONIDS, {}) or {}).get("isins", {})


def save_conids(cache: dict) -> None:
    n = Counter(v.get("s") for v in cache.values())
    atomic_write_json(CONIDS, {"updated": IBB.now_sgt().isoformat(timespec="seconds"), "counts": dict(n),
                               "isins": cache})


def needs_lookup(entry: dict | None, today: str, recheck_days: int = NEG_RECHECK_DAYS) -> bool:
    """New ISIN, a failed lookup (timeout / error: every run), or a 'no definition' answer older than recheck_days."""
    if not entry:
        return True
    s = entry.get("s")
    if s == "ok":
        return False
    if s == "none":
        try:
            return (dt.date.fromisoformat(today) - dt.date.fromisoformat(entry.get("at", "")[:10])).days >= recheck_days
        except ValueError:
            return True
    return True


def pick_line(lines: list[list], isin: str) -> list | None:
    for ln in lines or []:
        if ln[IBB.L_ISIN] == isin:
            return ln
    return (lines or [None])[0]


# ----------------------------------------------------------------------------- session bar
def pick_session_bar(bars, session: str):
    """(date, close) of the daily bar dated `session`, else None. IBKR rolls the bond session after 17:00 ET, so the
    newest bar can carry the NEXT day's date: never take the last bar blindly."""
    for d, v in reversed(list(bars or [])):
        if norm_date(d) == session and px_ok(v) is not None:
            return session, float(v)
    return None


# ----------------------------------------------------------------------------- quotes files
def quotes_path(session: str, qdir: Path | None = None) -> Path:
    return (qdir or QUOTES_DIR) / f"finra_quotes_{session}.json"


def load_quotes(session: str, qdir: Path | None = None) -> dict:
    d = read_json(quotes_path(session, qdir), None)
    if not d:
        d = {"session": session, "source": "ibkr", "created": IBB.now_sgt().isoformat(timespec="seconds"),
             "quotes": {}, "bars": {}, "summary": {}}
    d.setdefault("quotes", {})
    d.setdefault("bars", {})
    d.setdefault("summary", {})
    return d


def save_quotes(doc: dict, qdir: Path | None = None) -> Path:
    doc["updated"] = IBB.now_sgt().isoformat(timespec="seconds")
    p = quotes_path(doc["session"], qdir)
    atomic_write_json(p, doc)
    return p


def newest_quotes(min_session: str | None = None, qdir: Path | None = None) -> tuple[Path | None, dict | None]:
    """The newest quotes file whose session >= min_session that holds at least one bid or bar."""
    for p in sorted((qdir or QUOTES_DIR).glob("finra_quotes_*.json"), reverse=True):
        session = p.stem.rsplit("_", 1)[-1]
        if min_session and session < min_session:
            break
        d = read_json(p, None)
        if d and (any(px_ok(q.get("bid")) for q in (d.get("quotes") or {}).values())
                  or any(px_ok(b.get("bid")) for b in (d.get("bars") or {}).values())):
            d.setdefault("session", session)
            return p, d
    return None, None


def quote_kind(q: dict | None) -> str:
    if not q:
        return "empty"
    b, a = px_ok(q.get("bid")), px_ok(q.get("ask"))
    if b and a:
        return "two_sided"
    if b:
        return "bid_only"
    if a:
        return "ask_only"
    if px_ok(q.get("close")) or px_ok(q.get("last")):
        return "close_only"
    return "empty"


def quotes_summary(doc: dict) -> dict:
    k = Counter(quote_kind(q) for q in doc["quotes"].values())
    bars = doc.get("bars") or {}
    errs = Counter(str(q.get("err")) for q in doc["quotes"].values() if q.get("err"))
    return {"requested": len(doc["quotes"]), "quoted": k["two_sided"] + k["bid_only"], "two_sided": k["two_sided"],
            "bid_only": k["bid_only"], "ask_only": k["ask_only"], "close_only": k["close_only"], "empty": k["empty"],
            "with_yields": sum(1 for q in doc["quotes"].values() if y_ok(q.get("bidYield")) is not None),
            "errors": dict(errs.most_common(8)),
            "bars_requested": len(bars), "bars_priced": sum(1 for b in bars.values() if px_ok(b.get("bid")))}


# ----------------------------------------------------------------------------- composing a FINRA raw
def implied_call_date(price, coupon, ytc, maturity, settle: dt.date, freq) -> str | None:
    """The call date (at par) that reproduces TradingView's yield to call at its price: TradingView gives the yield but
    not the call schedule, so later prices are worked to this date. None when no date before maturity fits."""
    p, c, y = px_ok(price), num(coupon), num(ytc)
    if p is None or c is None or y is None or not maturity or not freq:
        return None
    try:
        mat = dt.date.fromisoformat(str(maturity)[:10])
    except ValueError:
        return None
    lo, hi = settle.toordinal() + 8, mat.toordinal()
    if hi <= lo:
        return None

    def g(o):
        return BY.clean_price(y / 100, c, dt.date.fromordinal(o), settle, freq) - p
    glo, ghi = g(lo), g(hi)
    if abs(ghi) < 1e-9:
        return mat.isoformat()
    if glo * ghi > 0:
        return None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        gm = g(mid)
        if glo * gm <= 0:
            hi = mid
        else:
            lo, glo = mid, gm
    return dt.date.fromordinal(hi).isoformat()


def worst(ytm, ytc, callable_: bool, price: float):
    """Yield to worst from YTM and an estimated yield to call. A call at par or above cannot bind below par, so a
    callable bond priced <= 100 yields to worst = to maturity; above par with no call estimate it is unknown (None)."""
    if ytm is None:
        return None
    if not callable_:
        return ytm
    if ytc is not None:
        return min(ytm, ytc)
    return ytm if price <= 100 else None


def row_yields(r: dict, price: float, iy, session: str) -> tuple:
    """(ytm, ytw, ytc, how) for a re-priced row. iy = IBKR's yield on the same basis as the price (or None)."""
    c = num(r.get("current_coupon"))
    mat = ymd(r.get("maturity_date"))
    freq = BY.freq_of(r.get("coupon_frequency"), "USD")
    desc = r.get("description") or ""
    fixed = bool(c is not None and mat and freq and not BY.FLOAT_RE.search(desc) and not BY.PERP_RE.search(desc))
    settle = BY.settle_date(session, 1)                  # US corporates settle T+1 (since 2024-05)
    y_calc = BY.ytm(price, c, mat, settle, freq) if fixed else None
    callable_ = bool(r.get("_callable"))
    ytc = BY.ytm(price, c, r["_call_date"], settle, freq) if (fixed and callable_ and r.get("_call_date")) else None
    how = "ibkr" if iy is not None else ("calc" if y_calc is not None else None)
    if iy is not None and y_calc is not None and not callable_ and abs(iy - y_calc) > YIELD_DISAGREE:
        iy, how = None, "calc_disagree"                  # keep price and yield consistent
    if IB_YIELD_TO_WORST:
        ytw = iy if iy is not None else worst(y_calc, ytc, callable_, price)
        ytm = y_calc if y_calc is not None else (iy if (not callable_ or price <= 100) else None)
    else:
        ytm = iy if iy is not None else y_calc
        ytw = worst(ytm, ytc, callable_, price)
    rd = lambda v: None if v is None else round(v, 4)   # noqa: E731
    return rd(ytm), rd(ytw), rd(ytc), how


def stale_row(r: dict) -> dict:
    """A row carried from an older raw: its last price, yields and date stay (so its age shows); the fields that only
    mean something for the day they were printed (1-day change, volume) are cleared."""
    out = dict(r)
    out["px_src"] = r.get("px_src") or "tv"
    out["px_fresh"] = False
    out["change"] = out["change_abs"] = out["volume"] = None
    return out


def pick_price(q: dict | None, bar: dict | None, prev_close) -> tuple:
    """(price, src, ibkr yield on that basis, reject reason). src: mid | bid | bar."""
    q = q or {}
    b, a = px_ok(q.get("bid")), px_ok(q.get("ask"))
    by, ay = y_ok(q.get("bidYield")), y_ok(q.get("askYield"))
    why = None
    if b and a and a >= b and (a - b) / ((a + b) / 2) <= WIDE_SPREAD:
        ys = [y for y in (by, ay) if y is not None]              # one side alone is within a few bp of the middle
        return (a + b) / 2, "mid", (sum(ys) / len(ys) if ys else None), None
    if b and a and a >= b:
        why = "wide"
    cands = []
    if b:
        cands.append((b, "bid", by))
    if bar and px_ok(bar.get("bid")):
        cands.append((px_ok(bar["bid"]), "bar", y_ok(bar.get("yield_bid"))))
    pc = px_ok(prev_close)
    for px, src, y in cands:
        if pc and abs(px / pc - 1) > MAX_JUMP:
            why = why or "jump"
            continue
        return px, src, y, None
    return None, None, None, (why if cands else (why or "unquoted"))


def compose_row(r: dict, q: dict | None, bar: dict | None, session: str) -> tuple[dict, str]:
    """(row, kind) for one FINRA row. kind: ibkr_mid | ibkr_bid | ibkr_bar | stale | matured | rejected_<why>."""
    out = dict(r)
    from_tv = not r.get("px_src")
    if from_tv:                                          # static call facts, learnt once from TradingView's own row
        out["_callable"] = r.get("yield_to_call") is not None
        out["_call_date"] = None
        if out["_callable"] and px_ok(r.get("close")) and (px_ok(r.get("close")) or 0) > 98:
            d0 = et_date_of(r.get("time"))
            if d0:
                out["_call_date"] = implied_call_date(r.get("close"), r.get("current_coupon"), r.get("yield_to_call"),
                                                      ymd(r.get("maturity_date")), BY.settle_date(d0, 1),
                                                      BY.freq_of(r.get("coupon_frequency"), "USD"))
    mat = ymd(r.get("maturity_date"))
    if mat and mat <= session:
        return stale_row(out), "matured"
    price, src, iy, why = pick_price(q, bar, r.get("close"))
    if price is None:
        return stale_row(out), ("stale" if why == "unquoted" else f"rejected_{why}")
    prev_close, prev_date = px_ok(r.get("close")), et_date_of(r.get("time"))
    prev_basis = BASIS.get(r.get("px_src") or "")
    t = int(q["t"]) if (src in ("mid", "bid") and q and num(q.get("t"))) else session_epoch(session)
    ytm, ytw, ytc, how = row_yields(out, price, iy, session)
    c = num(r.get("current_coupon"))
    years = (dt.date.fromisoformat(mat) - dt.date.fromisoformat(session)).days / 365.0 if mat else num(r.get("years_to_maturity"))
    out.update(close=round(price, 4), open=None, high=None, low=None, volume=None, time=t,
               update_mode=f"ibkr_{src}", px_src=f"ibkr_{src}", px_fresh=True, px_yield=how,
               yield_to_maturity=ytm, yield_to_worst=ytw, yield_to_call=ytc,
               current_yield=(round(c / price * 100, 4) if c is not None else None), years_to_maturity=years,
               g_spread=None, z_spread=None, macaulay_duration=None, modified_duration=None,
               change=None, change_abs=None)
    if prev_close and prev_date and prev_basis == BASIS[f"ibkr_{src}"]:
        gap = (dt.date.fromisoformat(session) - dt.date.fromisoformat(prev_date)).days
        if 0 < gap <= MAX_CHANGE_DAYS:
            out["change_abs"] = round(price - prev_close, 4)
            out["change"] = round((price / prev_close - 1) * 100, 4)
    if num(r.get("all_time_high")) is not None:
        out["all_time_high"] = max(num(r["all_time_high"]), price)
    if num(r.get("all_time_low")) is not None:
        out["all_time_low"] = min(num(r["all_time_low"]), price)
    return out, f"ibkr_{src}"


def compose_raw(prev: dict, qdoc: dict, *, tv_ref: dict, side: dict | None = None, quotes_name: str | None = None,
                now: str | None = None) -> dict:
    """A FINRA raw for qdoc's session: prev's rows re-priced from the quotes file (see compose_row); prev's European rows
    carried as stale (the same TradingView endpoint is capped); `side` = freshly pulled stocks / treasury / etfs /
    curves / fx (prev's when None)."""
    session = qdoc["session"]
    quotes, bars = qdoc.get("quotes") or {}, qdoc.get("bars") or {}
    rows, kinds = [], Counter()
    big = yd = 0
    for r in prev.get("bonds") or []:
        isin = r.get("isin")
        nr, kind = compose_row(r, quotes.get(isin), bars.get(isin), session)
        kinds[kind] += 1
        if nr.get("px_fresh") and px_ok(r.get("close")) and abs(nr["close"] / px_ok(r["close"]) - 1) > BIG_MOVE:
            big += 1
        yd += nr.get("px_yield") == "calc_disagree"
        rows.append(nr)
    priced = kinds["ibkr_mid"] + kinds["ibkr_bid"] + kinds["ibkr_bar"]
    summary = {"session": session, "n": len(rows), "priced": priced, "mid": kinds["ibkr_mid"], "bid": kinds["ibkr_bid"],
               "bar": kinds["ibkr_bar"], "stale": kinds["stale"], "matured": kinds["matured"],
               "rejected": sum(v for k, v in kinds.items() if k.startswith("rejected_")),
               "rejected_by": {k[9:]: v for k, v in kinds.items() if k.startswith("rejected_")},
               "big_moves": big, "yield_disagree": yd,
               "with_ytw": sum(1 for x in rows if x.get("px_fresh") and x.get("yield_to_worst") is not None)}
    side = side or {}
    raw = {"pulled": now or dt.datetime.now(dt.timezone.utc).isoformat(), "source": "ibkr", "session": session,
           "tv_ref": tv_ref, "quotes_file": quotes_name, "ibkr": summary, "bonds": rows}
    for k in ("stocks", "treasury", "etfs", "eu_stocks", "curves", "fx"):
        raw[k] = side.get(k) if side.get(k) else prev.get(k)
    raw["eu_bonds"] = [stale_row(r) for r in prev.get("eu_bonds") or []]
    return raw


def usable(summary: dict) -> bool:
    return bool(summary.get("n")) and summary.get("priced", 0) >= MIN_PRICED_FRAC * summary["n"]


def warn_text(summary: dict, why: str | None = None) -> str:
    s = summary
    parts = [f"{s['mid']:,} two-sided", f"{s['bid']:,} bid only"]
    if s.get("bar"):
        parts.append(f"{s['bar']:,} from daily bars")
    rest = s["n"] - s["priced"]
    msg = (f"FINRA via IBKR quotes: {s['priced']:,} of {s['n']:,} priced for {s['session']} ({', '.join(parts)}; "
           f"the other {rest:,} show their last trade or an older price) - TradingView bond screener now Ultimate-only")
    return msg + (f" ({why})" if why else "")


# ----------------------------------------------------------------------------- IBKR passes
def setup_logging(verbose: bool = False) -> Path:
    C.LOGS.mkdir(parents=True, exist_ok=True)
    path = C.LOGS / f"finra_ibkr_{IBB.today_iso()}.log"
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S")
    fh = logging.FileHandler(path)
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    for lg in (log, IBB.log):
        lg.setLevel(logging.DEBUG if verbose else logging.INFO)
        lg.handlers[:] = [fh, sh]
        lg.propagate = False
    logging.getLogger("ib_async").setLevel(logging.CRITICAL)
    return path


def note_run(mode: str, rec: dict) -> None:
    d = read_json(LAST_RUN, {}) or {}
    d[mode] = {"at": IBB.now_sgt().isoformat(timespec="seconds"), **rec}
    atomic_write_json(LAST_RUN, d, indent=1)


async def connect_guarded(client, guard) -> bool:
    client.guard = guard
    try:
        await client.connect(CLIENT_IDS)
    except IBB.GatewayDistress as e:
        guard.trip(str(e))
        return False
    await asyncio.sleep(2)
    return await guard.check()


async def resolve_pass(client, guard, stop, isins: list[str], cache: dict, save_every: int = 500) -> dict:
    today = IBB.today_iso()
    st: Counter = Counter()
    lat: list[float] = []
    t0 = time.time()

    async def one(isin):
        if stop.check() or guard.tripped:
            return
        lines, secs, err = await client.isin(isin)
        lat.append(secs)
        if err == "guard tripped":
            return
        if err:
            cache[isin] = {**(cache.get(isin) or {}), "s": "error", "e": err[:60], "at": today}
            st["error"] += 1
            if err == "timeout":
                await guard.drain(f"isin {isin} timed out")
            return
        ln = pick_line(lines, isin)
        if ln is None:
            cache[isin] = {"s": "none", "at": today}
            st["none"] += 1
        else:
            cache[isin] = {"s": "ok", "c": int(ln[IBB.L_CONID]), "d": (ln[IBB.L_DESC] or "")[:40], "n": len(lines),
                           "tc": ln[5] if len(ln) > 5 else None, "at": today}
            st["ok"] += 1

    for i in range(0, len(isins), save_every):
        if stop.check() or guard.tripped:
            break
        await asyncio.gather(*(one(x) for x in isins[i:i + save_every]))
        save_conids(cache)
        log.info("resolve %d/%d %s %.1f/s", min(i + save_every, len(isins)), len(isins), dict(st),
                 sum(st.values()) / max(time.time() - t0, 1e-6))
    save_conids(cache)
    lat.sort()
    return {"looked_up": sum(st.values()), **dict(st), "secs": round(time.time() - t0, 1),
            "lat_median": lat[len(lat) // 2] if lat else None, "peak_in_flight": client.peak}


def ticker_rec(tk, conid: int, err) -> dict:
    rec = {"conid": conid}
    for k in ("bid", "ask", "last", "close"):
        v = px_ok(getattr(tk, k, None))
        if v is not None:
            rec[k] = round(v, 4)
    for k in ("bidYield", "askYield", "lastYield"):
        v = y_ok(getattr(tk, k, None))
        if v is not None:
            rec[k] = round(v, 4)
    t = getattr(tk, "time", None)
    ts = t if isinstance(t, dt.datetime) else dt.datetime.now(dt.timezone.utc)
    rec["t"] = int(ts.timestamp())
    rec["ts"] = ts.astimezone(ET).isoformat(timespec="seconds")
    rec["mdType"] = getattr(tk, "marketDataType", None)
    if err:
        rec["err"] = err[0]
    return rec


def complete(tk) -> bool:
    """Both prices, and an answer on both yields. A 0 is an answer (IBKR has none): waiting longer never brought a real one."""
    return bool(px_ok(tk.bid) and px_ok(tk.ask) and all(num(y) is not None and y != -1 for y in (tk.bidYield, tk.askYield)))


async def quote_pass(client, guard, stop, items: list[tuple[str, int]], doc: dict, lines: int = MAX_LINES,
                     wait: float = QUOTE_WAIT, rate: float = QUOTE_RATE, qdir: Path | None = None) -> dict:
    """Rolling window of <= `lines` streaming subscriptions; each closes when complete or after `wait` s."""
    from ib_async import Contract
    ib = client.ib
    lines = min(lines, MAX_LINES)
    ib.reqMarketDataType(1)
    quotes = doc["quotes"]
    pending = list(items)
    active: dict[int, tuple] = {}
    st: Counter = Counter()
    pos, next_at, smoke_done, requeued, abort = 0, 0.0, False, 0, None
    t0 = last_save = time.time()

    def close(conid, err=None):
        isin, c, tk, _ = active.pop(conid)
        ib.cancelMktData(c)
        rec = ticker_rec(tk, conid, err)
        old = quotes.get(isin)
        if quote_kind(rec) in ("empty", "ask_only", "close_only") and old and quote_kind(old) in ("two_sided", "bid_only"):
            return                                       # a re-run keeps the better quote of the session
        quotes[isin] = rec
        st[quote_kind(rec)] += 1

    try:
        while True:
            if abort or stop.check() or guard.tripped:
                break
            while len(active) < lines and pos < len(pending) and time.monotonic() >= next_at:
                isin, conid = pending[pos]
                pos += 1
                client.last_err.pop(conid, None)
                c = Contract(conId=conid, exchange="SMART")
                tk = ib.reqMktData(c, "", False, False)
                client.n_requests += 1
                active[conid] = (isin, c, tk, time.monotonic())
                client.peak = max(client.peak, len(active))
                next_at = max(next_at, time.monotonic() - 1.0) + 1.0 / rate
            if not active and pos >= len(pending):
                break
            await asyncio.sleep(0.1)
            now = time.monotonic()
            for conid in list(active):
                isin, c, tk, ts0 = active[conid]
                err = client.last_err.get(conid)
                if err and err[0] == 101:                # too many tickers: give the line back, narrow the window
                    ib.cancelMktData(c)
                    active.pop(conid)
                    pending.append((isin, conid))
                    requeued += 1
                    lines = max(20, lines - 10)
                    continue
                if complete(tk) or (err and err[0] in FATAL_MD) or now - ts0 >= wait:
                    close(conid, err)
            done = sum(st.values())
            if not smoke_done and done >= min(lines, len(pending)):
                smoke_done = True
                if st["two_sided"] + st["bid_only"] + st["close_only"] + st["ask_only"] == 0:
                    errs = Counter(q.get("err") for q in quotes.values() if q.get("err"))
                    abort = (f"no quotes on the first {done} lines (market closed or holiday, or an entitlement / "
                             f"competing-session problem; errors {dict(errs)})")
                    log.warning("quote pass stopped: %s", abort)     # the backfill still runs (HMDS is separate)
            if time.time() - last_save > 30:
                doc["summary"] = quotes_summary(doc)
                save_quotes(doc, qdir)
                last_save = time.time()
                log.info("quote %d/%d %s %.1f bonds/s, %d lines open", done, len(pending), dict(st),
                         done / max(time.time() - t0, 1e-6), len(active))
    finally:
        for conid in list(active):
            close(conid, client.last_err.get(conid))
        doc["summary"] = quotes_summary(doc)
        save_quotes(doc, qdir)
    el = time.time() - t0
    return {"subscribed": pos, "this_run": dict(st), "requeued": requeued, "secs": round(el, 1),
            "bonds_per_s": round(sum(st.values()) / max(el, 1e-6), 2), "peak_lines": client.peak,
            "errors": dict(client.errors.most_common(10)), "stop": stop.reason or abort}


async def backfill_pass(client, guard, stop, items: list[tuple[str, int]], doc: dict, yields: bool = False,
                        qdir: Path | None = None, smoke: int = 3, save_every: int = 40) -> dict:
    session = doc["session"]
    bars = doc["bars"]
    st: Counter = Counter()
    lat: list[float] = []
    t0 = time.time()
    age = (now_et().date() - dt.date.fromisoformat(session)).days
    dur = "1 W" if age <= 4 else ("2 W" if age <= 11 else "1 M")      # the window must reach back to the session

    async def one(isin, conid):
        if stop.check() or guard.tripped:
            return
        b, secs, err = await client.bars(conid, "BID", duration=dur)
        lat.append(secs)
        if err == "guard tripped":
            return
        rec = {"conid": conid, "at": IBB.now_sgt().isoformat(timespec="seconds")}
        if err == "timeout":
            st["timeout"] += 1
            bars[isin] = {**rec, "err": "timeout"}
            await guard.drain(f"bars {conid} timed out")
            return
        pick = pick_session_bar(b, session)
        if pick:
            rec.update(date=pick[0], bid=round(pick[1], 4), n_bars=len(b))
            st["ok"] += 1
            if yields:
                yb, s2, e2 = await client.bars(conid, "YIELD_BID", duration=dur)
                lat.append(s2)
                yp = None
                for d, v in reversed(yb or []):
                    if norm_date(d) == session and y_ok(v) is not None:
                        yp = float(v)
                        break
                if yp is not None:
                    rec["yield_bid"] = round(yp, 4)
        else:
            rec.update(err=(err or "no_session_bar")[:60], last_bar=(norm_date(b[-1][0]) if b else None))
            st["no_bar"] += 1
        bars[isin] = rec

    sem = asyncio.Semaphore(client.max_in_flight)

    async def guarded(x):
        async with sem:
            await one(*x)
    head, rest = items[:smoke], items[smoke:]
    if head:
        await asyncio.gather(*(guarded(x) for x in head))
        if st["timeout"] >= len(head) >= 3:
            stop.reason = stop.reason or f"HMDS smoke test: {len(head)} of {len(head)} timed out"
    for i in range(0, len(rest), save_every):
        if stop.check() or guard.tripped:
            break
        await asyncio.gather(*(guarded(x) for x in rest[i:i + save_every]))
        doc["summary"] = quotes_summary(doc)
        save_quotes(doc, qdir)
        log.info("backfill %d/%d %s %.2f bonds/s", min(smoke + i + save_every, len(items)), len(items), dict(st),
                 sum(st.values()) / max(time.time() - t0, 1e-6))
    doc["summary"] = quotes_summary(doc)
    save_quotes(doc, qdir)
    lat.sort()
    el = time.time() - t0
    return {"requested": sum(st.values()), **dict(st), "secs": round(el, 1),
            "bonds_per_s": round(sum(st.values()) / max(el, 1e-6), 3),
            "lat_median": lat[len(lat) // 2] if lat else None, "lat_p90": lat[int(len(lat) * .9)] if lat else None,
            "requests": len(lat), "stop": stop.reason}


# ----------------------------------------------------------------------------- selection
def resolve_targets(uni: list[dict], cache: dict, today: str, limit: int | None = None) -> list[str]:
    out = [u["isin"] for u in uni if (not u["mat"] or u["mat"] > today) and needs_lookup(cache.get(u["isin"]), today)]
    return out[:limit] if limit else out


def extra_targets(cache: dict, today: str, skip=(), path: Path | None = None, on: bool | None = None,
                  recheck_days: int = EXTRA_RECHECK_DAYS) -> list[str]:
    """FIRDS gap-fill ISINs (EXTRA_ISINS) whose IB contract definition is due: new, a failed lookup, 'none' older than
    NEG_RECHECK_DAYS, or 'ok' older than recheck_days (keeps the confirmation day fresh). [] unless GAP_RECONFIRM."""
    if not (GAP_RECONFIRM if on is None else on):
        return []
    skip, out = set(skip), []
    for isin in (read_json(path or EXTRA_ISINS, {}) or {}).get("isins") or []:
        if not isinstance(isin, str) or isin in skip:
            continue
        skip.add(isin)
        e = cache.get(isin)
        due = needs_lookup(e, today)
        if not due and e.get("s") == "ok":
            try:
                due = (dt.date.fromisoformat(today) - dt.date.fromisoformat(str(e.get("at", ""))[:10])).days >= recheck_days
            except ValueError:
                due = True
        if due:
            out.append(isin)
    return out


def quote_targets(uni: list[dict], cache: dict, doc: dict, session: str, resume: bool = True) -> list[tuple[str, int]]:
    out = []
    for u in uni:
        e = cache.get(u["isin"]) or {}
        if e.get("s") != "ok" or (u["mat"] and u["mat"] <= session):
            continue
        if resume and quote_kind(doc["quotes"].get(u["isin"])) in ("two_sided", "bid_only"):
            continue
        out.append((u["isin"], int(e["c"])))
    return out


def backfill_targets(uni: list[dict], cache: dict, doc: dict, session: str, cap: int,
                     only: list[str] | None = None) -> list[tuple[str, int]]:
    want = set(only or [])
    out = []
    for u in uni:
        if want and u["isin"] not in want:
            continue
        e = cache.get(u["isin"]) or {}
        if e.get("s") != "ok" or (u["mat"] and u["mat"] <= session):
            continue
        if quote_kind(doc["quotes"].get(u["isin"])) in ("two_sided", "bid_only"):
            continue
        b = doc["bars"].get(u["isin"]) or {}
        if px_ok(b.get("bid")) or (b.get("err") == "no_session_bar" and not want):
            continue
        out.append((u["isin"], int(e["c"])))
    return out[:cap]


# ----------------------------------------------------------------------------- commands
class RunLock:
    """One finra_ibkr IBKR process at a time (flock on state/finra_ibkr/.run.lock)."""

    def __enter__(self):
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.f = open(STATE_DIR / ".run.lock", "w")
        try:
            fcntl.flock(self.f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.f.close()
            raise SystemExit("another finra_ibkr run holds state/finra_ibkr/.run.lock - exit")
        self.f.write(str(os.getpid()))
        self.f.flush()
        return self

    def __exit__(self, *a):
        try:
            fcntl.flock(self.f, fcntl.LOCK_UN)
        finally:
            self.f.close()


async def cmd_ibkr(args) -> int:
    modes = ["resolve", "quote", "backfill"] if args.mode == "nightly" else [args.mode]
    qdir = Path(args.out_dir) if getattr(args, "out_dir", None) else None
    why = preflight(force=args.force)
    if why:
        log.info("not starting: %s", why)
        note_run(args.mode, {"result": "refused", "why": why})
        return 4
    stop = Stop(IBB.parse_stop_at(args.stop_at))
    raw_name, uni = universe()
    if not uni:
        log.error("no FINRA raw in data/raw")
        return 2
    cache = load_conids()
    today_et = now_et().date().isoformat()
    in_flight = {"resolve": RESOLVE_IN_FLIGHT, "backfill": min(args.in_flight or BACKFILL_IN_FLIGHT, 10)}
    client = IBB.IBClient(max_in_flight=RESOLVE_IN_FLIGHT, rate=RESOLVE_RATE)
    guard = IBB.GatewayGuard(client, stop, mode=f"finra_{args.mode}", max_consec=6)
    mon, rc, results = None, 0, {}
    log.info("finra_ibkr %s: raw %s, %d ISINs, %d in the conId cache, stop-at %s", args.mode, raw_name, len(uni),
             len(cache), args.stop_at)
    try:
        if not await connect_guarded(client, guard):
            return 3
        mon = asyncio.ensure_future(guard.monitor())
        for mode in modes:
            if stop.check() or guard.tripped:
                break
            if mode == "resolve":
                targets = resolve_targets(uni, cache, today_et, args.limit)
                extra = extra_targets(cache, today_et, skip=targets)
                targets = (targets + extra)[:args.limit] if args.limit else targets + extra
                log.info("resolve: %d to look up (%d cached ok; %d FIRDS gap-fill ISINs, definition only)", len(targets),
                         sum(1 for v in cache.values() if v.get("s") == "ok"), len(extra))
                client.max_in_flight, client.sem, client.rate = RESOLVE_IN_FLIGHT, asyncio.Semaphore(RESOLVE_IN_FLIGHT), RESOLVE_RATE
                res = await resolve_pass(client, guard, stop, targets, cache) if targets else {"looked_up": 0}
                ok = sum(1 for u in uni if (cache.get(u["isin"]) or {}).get("s") == "ok")
                res.update(cache_ok=ok, universe=len(uni), hit_rate=round(ok / max(len(uni), 1), 4), gap_extra=len(extra))
                log.info("resolve done: %s", res)
            elif mode == "quote":
                session, why = quote_session()
                if not session:
                    log.info("quote: skipped - %s", why)
                    res = {"skipped": why}
                else:
                    doc = load_quotes(session, qdir)
                    items = quote_targets(uni, cache, doc, session)
                    if args.limit:
                        items = items[:args.limit]
                    log.info("quote: session %s, %d bonds to subscribe (<= %d lines, %.0f/s, wait %.0fs)", session,
                             len(items), args.lines, args.rate, args.wait)
                    res = await quote_pass(client, guard, stop, items, doc, lines=args.lines, wait=args.wait,
                                           rate=args.rate, qdir=qdir)
                    res["summary"] = doc["summary"]
                    log.info("quote done: %s", res)
            else:
                session = args.session or target_session()
                doc = load_quotes(session, qdir)
                only = [s for s in (args.isins or "").split(",") if s]
                items = backfill_targets(uni, cache, doc, session, args.cap, only)
                client.max_in_flight = in_flight["backfill"]
                log.info("backfill: session %s, %d bonds (cap %d, %d in flight, yields %s)", session, len(items),
                         args.cap, client.max_in_flight, args.yields)
                res = await backfill_pass(client, guard, stop, items, doc, yields=args.yields, qdir=qdir) if items else {"requested": 0}
                log.info("backfill done: %s", res)
            results[mode] = res
            note_run(mode, {"result": "guard_trip" if guard.tripped else ("stopped" if stop.reason else "ok"),
                            "stop": stop.reason, **{k: v for k, v in res.items() if k != "summary"},
                            **({"summary": res["summary"]} if "summary" in res else {})})
    finally:
        if mon:
            mon.cancel()
        client.disconnect()
    if guard.tripped:
        log.warning("Gateway guard tripped: %s", guard.tripped)
        rc = 3
    log.info("finra_ibkr %s finished rc=%d stop=%s", args.mode, rc, stop.reason)
    return rc


def cmd_compose(args) -> int:
    """Offline dry run of build.py's IBKR composition: newest good raw + newest quotes file -> --out."""
    import build
    good_path, good = build.last_good_raw()
    if good is None:
        print("no raw in data/raw")
        return 2
    qp, q = newest_quotes(min_session=good_path.stem[6:])
    if q is None:
        print(f"no quotes file with a price for a session >= {good_path.stem[6:]}")
        return 1
    session = q["session"]
    prev_path, prev = (good_path, good) if good_path.stem[6:] < session else build.last_good_raw(before=session)
    raw = compose_raw(prev, q, tv_ref=build.tv_ref_of(prev_path, prev), quotes_name=qp.name)
    s = raw["ibkr"]
    print(json.dumps(s, indent=1))
    print(warn_text(s), "| usable" if usable(s) else "| NOT usable (below MIN_PRICED_FRAC)")
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        json.dump(raw, open(out, "w"), separators=(",", ":"))
        print(f"-> {out}")
    return 0


def cmd_status() -> int:
    d = read_json(CONIDS, {}) or {}
    cache = d.get("isins", {})
    raw_name, uni = universe()
    ok = sum(1 for u in uni if (cache.get(u["isin"]) or {}).get("s") == "ok")
    print(f"conId cache: {len(cache)} ISINs {dict(Counter(v.get('s') for v in cache.values()))}, updated {d.get('updated')}")
    print(f"universe ({raw_name}): {len(uni)} ISINs, {ok} resolved ({ok / max(len(uni), 1):.1%})")
    for p in sorted(QUOTES_DIR.glob("finra_quotes_*.json"))[-5:]:
        q = read_json(p, {}) or {}
        print(f"{p.name}: updated {q.get('updated')} {json.dumps(q.get('summary') or {})}")
    for mode, rec in (read_json(LAST_RUN, {}) or {}).items():
        print(f"last {mode}: {json.dumps(rec)[:400]}")
    s, why = quote_session()
    print(f"now: {now_et():%a %Y-%m-%d %H:%M} ET - " + (f"in US bond hours (session {s})" if s else why))
    r = refuse_reason()
    print("guards: " + (r or "clear of the options / Gateway windows"))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    for m in ("resolve", "quote", "backfill", "nightly"):
        p = sub.add_parser(m)
        p.add_argument("--stop-at", default=None, help="hard stop, HH:MM SGT")
        p.add_argument("--force", action="store_true", help="ignore a Gateway-guard trip of the last 6 h (manual runs only)")
        p.add_argument("--limit", type=int, default=None, help="at most this many lookups / subscriptions (tests)")
        p.add_argument("--lines", type=int, default=MAX_LINES)
        p.add_argument("--rate", type=float, default=QUOTE_RATE)
        p.add_argument("--wait", type=float, default=QUOTE_WAIT)
        p.add_argument("--cap", type=int, default=BACKFILL_CAP)
        p.add_argument("--in-flight", type=int, default=BACKFILL_IN_FLIGHT)
        p.add_argument("--session", default=None, help="backfill: target US session (default: the latest one)")
        p.add_argument("--isins", default=None, help="backfill: only these ISINs (comma list)")
        p.add_argument("--yields", action="store_true", help="backfill: also YIELD_BID bars (a second HMDS request)")
        p.add_argument("--out-dir", default=None, help="quotes directory (default data/raw_ibkr)")
        p.add_argument("-v", "--verbose", action="store_true")
    c = sub.add_parser("compose")
    c.add_argument("--out", default=None)
    sub.add_parser("status")
    args = ap.parse_args(argv)
    if args.mode == "status":
        return cmd_status()
    if args.mode == "compose":
        return cmd_compose(args)
    args.lines = max(1, min(args.lines, MAX_LINES))
    args.in_flight = max(1, min(args.in_flight, 10))
    setup_logging(args.verbose)
    with RunLock():
        return asyncio.run(cmd_ibkr(args))


if __name__ == "__main__":
    sys.exit(main())
