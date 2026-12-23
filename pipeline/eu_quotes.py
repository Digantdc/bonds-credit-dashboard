#!/usr/bin/env python3
"""eu_quotes.py - daily prices of the European-listed bonds, from TradingView's quote feed.

Why: the bond list and its static fields (issuer, coupon, maturity, ratings) come from TradingView's bond screener, which
answers anonymous callers with about 10 rows since November 2026, so every European row kept its 2026-11-11 price. The
quote feed behind TradingView's own pages still serves each listing (last price and its time, yield to maturity / worst /
call), hundreds of symbols per connection, free and without a login. This module reads it for the listings already in the
newest raw pull and keeps the answers in data/raw_eu/quotes.json. build.py merges that file into the rows on every build,
online or --offline, so a pull can be repeated at any time of day without touching the FINRA raw.

    python3 pipeline/eu_quotes.py            # pull (about a minute), merge into the store, one summary line
    python3 pipeline/eu_quotes.py --status   # what the store holds (no network)

Rules
- Finished sessions only. A price stamped today (Berlin time) can still move, so the previous close and its yields are used.
- A stored price is replaced only by a later one. A listing that stops answering keeps its last price and date; the pages
  tag it "old price" once it is more than 5 days older than the newest US session (day_curves.OLD_DAYS).
- Yields are TradingView's own at that same price. Where it sends none for a bond that used to have one, the yield is
  worked out from the price (bond_yield.py). A price with no yield never replaces a price that had one, unless the bond has
  moved by a fifth since: a default takes the yield away too, and the old price would hide it.
- No volume: Luxembourg sends the number of fixings and SIX and Euronext face in their own currency, so family moves stay
  weighted by the amount outstanding.
- The bond list is the last one the screener gave: bonds issued since 2026-11-11 are not in it.
"""
import argparse
import asyncio
import datetime as dt
import json
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bond_yield as BY     # noqa: E402
import config as C          # noqa: E402
import history as H         # noqa: E402  (websocket framing and TLS context)

STORE = C.DATA / "raw_eu" / "quotes.json"
WS = "wss://data.tradingview.com/socket.io/websocket"
BERLIN = ZoneInfo("Europe/Berlin")
FIELDS = ["lp", "lp_time", "chp", "open_price", "high_price", "low_price", "regular_close", "regular_close_time",
          "metric_ytm", "metric_ytw", "metric_ytc", "isin"]
BATCH, CONNS = 400, 4       # symbols per connection, connections at once (as history.py)
QUIET, CAP = 8, 45          # seconds without a NEW answer / in all before a connection is given up
MAX_CHANGE_DAYS = 4         # a 1-day change only against a close at most this many days older (finra_ibkr.py's rule)
BIG_MOVE = 0.20             # a price this far from the stored one replaces it even without a yield
MAX_PERP_YIELD = 60.0       # %: a perpetual's yield to a call only days away is not a yield (Allianz 3.875% at 61: 3,458%)


def num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


def day_of(epoch, tz=BERLIN) -> str | None:
    return dt.datetime.fromtimestamp(epoch, tz).date().isoformat() if epoch else None


def ymd(v) -> str | None:
    s = str(v or "")
    return f"{s[:4]}-{s[4:6]}-{s[6:]}" if re.fullmatch(r"\d{8}", s) else None


def days_between(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


# ----------------------------------------------------------------------------- the feed
async def _ask(symbols):
    """One connection, one quote session: ({symbol: fields}, {symbol: error}) of the symbols it answered in full. Live
    ticks keep arriving while a market is open, so the clock runs on new answers, not on messages."""
    import websockets
    got, err, done = {}, {}, set()
    end, last = time.monotonic() + CAP, time.monotonic()
    async with websockets.connect(WS, ssl=H.CTX, origin="https://www.tradingview.com", max_size=2**24) as ws:
        qs = H._rid("qs_")
        for func, params in (("set_auth_token", ["unauthorized_user_token"]), ("quote_create_session", [qs]),
                             ("quote_set_fields", [qs, *FIELDS]), ("quote_add_symbols", [qs, *symbols])):
            await ws.send(H._enc(func, params))
        while len(done) < len(symbols) and time.monotonic() < min(end, last + QUIET):
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=QUIET)
            except asyncio.TimeoutError:
                break
            n0 = len(done)
            for beat in re.findall(r"~m~\d+~m~(~h~\d+)", msg):
                await ws.send(f"~m~{len(beat)}~m~{beat}")
            for part in re.split(r"~m~\d+~m~", msg):
                if not part.startswith("{"):
                    continue
                d = json.loads(part)
                if d.get("m") == "qsd":
                    p = d["p"][1]
                    if p.get("s") == "ok":
                        got.setdefault(p["n"], {}).update(p.get("v") or {})
                    else:
                        err[p["n"]] = p.get("errmsg") or p.get("s") or "error"
                        done.add(p["n"])
                elif d.get("m") == "quote_completed":
                    done.add(d["p"][1])
            if len(done) > n0:
                last = time.monotonic()
    return {s: v for s, v in got.items() if s in done}, err


async def _pull(symbols, ask, conns=CONNS, rounds=2):
    got, err, sem = {}, {}, asyncio.Semaphore(conns)

    async def one(batch):
        async with sem:
            try:
                g, e = await ask(batch)
            except Exception as x:  # noqa: BLE001 - a dropped connection only costs this batch; the next round asks again
                print(f"eu quotes: a batch of {len(batch)} failed ({type(x).__name__}: {x})")
                return
            got.update(g)
            err.update(e)
    todo = list(symbols)
    for _ in range(rounds):
        await asyncio.gather(*(one(todo[i:i + BATCH]) for i in range(0, len(todo), BATCH)))
        todo = [s for s in todo if s not in err and s not in got]
        if not todo:
            break
    return got, err


def pull(symbols, ask=_ask):
    """({symbol: feed fields}, {symbol: error}); a second round asks again for whatever did not answer."""
    return asyncio.run(_pull(symbols, ask))


# ----------------------------------------------------------------------------- one answer -> one stored quote
def finished(v: dict, today: str, tz=BERLIN) -> dict | None:
    """The last finished session in one answer: the last price when it is from before today, else the previous close (both
    come with TradingView's yields at that price). None when neither is a dated price."""
    lp, t, pc, pt = num(v.get("lp")), v.get("lp_time"), num(v.get("regular_close")), v.get("regular_close_time")
    y = lambda k, at: num((v.get(k) or {}).get(at))                     # noqa: E731
    if lp and t and day_of(t, tz) < today:
        gap = days_between(day_of(pt, tz), day_of(t, tz)) if pt else None
        q = {"px": lp, "t": int(t), "o": num(v.get("open_price")), "h": num(v.get("high_price")), "l": num(v.get("low_price")),
             "chg": num(v.get("chp")) if gap is not None and 0 < gap <= MAX_CHANGE_DAYS else None}
        at = "lp"
    elif pc and pt and day_of(pt, tz) < today:
        q, at = {"px": pc, "t": int(pt)}, "prev_close_price"
    else:
        return None
    q.update(d=day_of(q["t"], tz), ytm=y("metric_ytm", at), ytw=y("metric_ytw", at), ytc=y("metric_ytc", at), isin=v.get("isin"))
    return {k: x for k, x in q.items() if x is not None}


def merge(old: dict, new: dict) -> tuple[dict, Counter]:
    """{symbol: quote}: a stored quote gives way only to a later one. A quote from the previous close brings no 1-day
    change, so it is worked out against the stored price when that is recent enough."""
    out, n = dict(old), Counter()
    for s, q in new.items():
        p = out.get(s)
        if p and q["t"] <= p["t"]:
            n["same"] += 1
            continue
        if p and "chg" not in q and 0 < days_between(p["d"], q["d"]) <= MAX_CHANGE_DAYS:
            q = {**q, "chg": round((q["px"] / p["px"] - 1) * 100, 4)}
        out[s] = q
        n["moved" if p else "first"] += 1
    return out, n


def load(path: Path | None = None) -> dict:
    try:
        return json.loads((path or STORE).read_text())
    except (OSError, ValueError):
        return {"quotes": {}, "errors": {}}


def save(doc: dict, path: Path | None = None) -> None:
    p = path or STORE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")))
    tmp.replace(p)


# ----------------------------------------------------------------------------- merging into the raw European rows
def price_date(days) -> str | None:
    """The date at least half of the bonds are priced on or after: the newest price alone would hide a feed that died for
    most of them."""
    days = sorted(d for d in days if d)
    return statistics.median_low(days) if days else None


def yields(r: dict, q: dict) -> tuple:
    """(ytm, ytw, ytc) at the quote's price: TradingView's; where it sends no yield to maturity for a bond that had one, our
    own from the price. Worst = the lower of maturity and call; above par a call can bind, so without its yield worst stays
    empty there."""
    ytm, ytw, ytc = q.get("ytm"), q.get("ytw"), q.get("ytc")
    cpn, mat = num(r.get("current_coupon")), ymd(r.get("maturity_date"))
    if not mat and ytw is not None and ytw > MAX_PERP_YIELD:
        return None, None, None
    if ytm is None and r.get("yield_to_maturity") is not None and cpn is not None and mat:
        freq = BY.freq_of(r.get("coupon_frequency"), r.get("fundamental_currency_code"))
        if freq and not BY.FLOAT_RE.search(r.get("description") or ""):
            ytm = BY.ytm(q["px"], cpn, mat, BY.settle_date(q["d"]), freq)
    if ytw is None and ytm is not None:
        if ytc is not None:
            ytw = min(ytm, ytc)
        elif r.get("yield_to_call") is None or q["px"] <= 100:
            ytw = ytm
    return ytm, ytw, ytc


def merge_row(r: dict, q: dict, newest: str) -> dict | None:
    """The row re-priced from the stored quote, or None when the row must keep what it has."""
    if q["t"] <= (r.get("time") or 0) or (q.get("isin") and r.get("isin") and q["isin"] != r["isin"]):
        return None
    ytm, ytw, ytc = yields(r, q)
    cpn, mat, px, was = num(r.get("current_coupon")), ymd(r.get("maturity_date")), q["px"], num(r.get("close"))
    if ytw is None and r.get("yield_to_worst") and was and abs(px / was - 1) < BIG_MOVE:      # (a stored 0 is no yield)
        return None
    out = dict(r)
    out.update(close=px, time=q["t"], open=q.get("o"), high=q.get("h"), low=q.get("l"), volume=None, change=q.get("chg"),
               change_abs=None, yield_to_maturity=ytm, yield_to_worst=ytw, yield_to_call=ytc,
               current_yield=cpn / px * 100 if cpn is not None else None,
               years_to_maturity=days_between(q["d"], mat) / 365 if mat else r.get("years_to_maturity"),
               g_spread=None, z_spread=None, macaulay_duration=None, modified_duration=None,       # rebuilt by build.py
               px_src="tv", px_fresh=q["d"] >= newest)
    for k, pick in (("all_time_high", max), ("all_time_low", min)):
        if num(r.get(k)) is not None:
            out[k] = pick(num(r[k]), px)
    return out


def apply(rows: list[dict], store: dict | None = None) -> tuple[list[dict], dict]:
    """(rows with the stored prices, summary). A row without a price of the newest session keeps its last price, yields and
    date, but not the 1-day change and volume of that day. Bonds past their maturity are left out: they can never be priced
    again."""
    quotes = (store if store is not None else load()).get("quotes") or {}
    newest = max((q["d"] for q in quotes.values()), default="")
    out, n = [], Counter()
    for r in rows:
        mat = ymd(r.get("maturity_date"))
        if mat and newest and mat <= newest:
            n["matured"] += 1
            continue
        q = quotes.get(r.get("tv_symbol"))
        new = merge_row(r, q, newest) if q else None
        n["repriced" if new else "kept"] += 1
        r = new or r
        if newest and (day_of(r.get("time")) or "") < newest:
            r = {**r, "px_fresh": False, "change": None, "change_abs": None, "volume": None}
        out.append(r)
    return out, {"n": len(out), "repriced": n["repriced"], "kept": n["kept"], "matured": n["matured"],
                 "price_date": price_date(day_of(r.get("time")) for r in out), "newest": newest or None}


# ----------------------------------------------------------------------------- command line
def symbols_of(raw: dict, today: str) -> list[str]:
    return sorted({r["tv_symbol"] for r in raw.get("eu_bonds") or [] if (ymd(r.get("maturity_date")) or "9999") > today})


def line(doc: dict) -> str:
    q, e = doc.get("quotes") or {}, doc.get("errors") or {}
    days = Counter(x["d"] for x in q.values())
    return (f"{len(q):,} bonds priced, half or more on or after {price_date(x['d'] for x in q.values())} "
            f"(newest {max(days, default=None)}: {days.get(max(days, default=None), 0):,}); {len(e)} not found")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    doc = load()
    if a.status:
        print(f"eu quotes ({doc.get('updated', 'never pulled')}): {line(doc)}")
        return 0
    import build
    t0, today = time.time(), dt.datetime.now(BERLIN).date().isoformat()
    _, raw = build.last_good_raw()
    syms = symbols_of(raw or {}, today)
    got, err = pull(syms)
    new = {s: q for s, q in ((s, finished(v, today)) for s, v in got.items()) if q}
    quotes, n = merge(doc.get("quotes") or {}, new)
    if new:
        errors = {s: [e, today] for s, e in err.items()}
        doc = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "asked": len(syms), "quotes": quotes,
               "errors": errors}
        save(doc)
    warn = "" if len(new) >= 0.8 * len(syms) else "WARN "
    print(f"eu quotes: {warn}{len(new):,} of {len(syms):,} answered, {n['first'] + n['moved']:,} newer than stored; {line(doc)}; "
          f"{time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - never break the scheduled run; the store keeps its last good prices
        print(f"eu quotes: WARN pull failed, stored prices kept ({type(e).__name__}: {e})")
