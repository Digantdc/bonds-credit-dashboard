#!/usr/bin/env python3
"""us_quotes.py - last trades of the US bonds IBKR has no two-sided quote for, from TradingView's quote feed.

Why: finra_ibkr.py prices about 96% of the US list every day. The rest (agency bonds, convertibles and small issues: 422 bonds
on 2026-12-22, most of them without an IBKR contract) kept the price the bond screener gave in November. The quote feed still
carries each bond's last trade and its time, as it does for the European listings. The pull, the store and the yield rules are
eu_quotes.py's; build.py lays the answers over the rows on every build, online or --offline.

    python3 pipeline/us_quotes.py            # ask for the bonds without a two-sided quote, merge into the store (seconds)
    python3 pipeline/us_quotes.py --status   # what the store holds (no network)

Rules
- A two-sided IBKR quote of the session always stays. Checked on 8,966 bonds: a median 0.08 points from the same day's trade.
- No IBKR price for the session: the later price wins. A bond that has not traded since keeps its old price, date and tag.
- Only an IBKR bid: a trade ABOVE it, up to 5 days old, replaces it. A lone bid was a median 1.2 points below that day's last
  trade, an earlier trade 0.4 away from it (55 bonds, 2026-12-23), and a price that is too low shows as extra yield that is not
  there. A trade below the bid is an odd small sale: Farm Credit 4.125% traded once at 96.6 with a 99.5 bid, a false 9.4% yield.
- One trade is not a market: on 7,725 bonds with a two-sided quote, 3% of last trades were more than 1% away from it.
- The US date (as_of, on the pages and in run_status.json) stays the IBKR session: a few hundred trades must not make a failed
  IBKR night look current. The trades carry their own date in run_status.json (us.trade_date), watched by the Cockpit.
- Finished sessions only: a New York day counts once it is past 17:00 there.
- Bonds past their maturity are left out: they can never be priced again.
"""
import argparse
import datetime as dt
import sys
import time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C          # noqa: E402
import day_curves as DC     # noqa: E402
import eu_quotes as Q       # noqa: E402

STORE = C.DATA / "raw_us" / "quotes.json"
NEW_YORK = ZoneInfo("America/New_York")
CLOSE = 17                  # New York hour from which the day's trades count
SRC = "last_trade"          # px_src of a row priced here
ONE_SIDED = {"ibkr_bid", "ibkr_bar"}      # px_src of a price that is only a bid (finra_ibkr.py)


def open_day(at: dt.datetime | None = None) -> str:
    """The first New York day whose trades do not count yet: today, or tomorrow once the market has closed."""
    at = (at or dt.datetime.now(NEW_YORK)).astimezone(NEW_YORK)
    return (at.date() + dt.timedelta(days=int(at.hour >= CLOSE))).isoformat()


def matured(r: dict, day: str) -> bool:
    mat = Q.ymd(r.get("maturity_date"))
    return bool(mat and mat <= day)


def session_of(rows: list[dict]) -> str:
    """The newest session IBKR (or the screener) priced: the date of the rows that are not carried from an older day."""
    return max((Q.day_of(r["time"], NEW_YORK) for r in rows if r.get("time") and r.get("px_fresh") is not False), default="")


def wanted(r: dict) -> bool:
    """No price of the session, or only a bid."""
    return r.get("px_fresh") is False or r.get("px_src") in ONE_SIDED


def symbols_of(raw: dict) -> list[str]:
    rows = raw.get("bonds") or []
    day = session_of(rows)
    return sorted({r["tv_symbol"] for r in rows if wanted(r) and not matured(r, day)})


def reprice(r: dict, q: dict, session: str) -> dict | None:
    """The row at the stored trade, or None when its own price is the better one."""
    if r.get("px_fresh") is not False:                                  # a lone bid of the session
        if q["px"] <= r["close"] or Q.days_between(q["d"], session) > DC.OLD_DAYS:
            return None
        r = {**r, "time": None}                                         # the trade may be a few days older than the bid
    new = Q.merge_row(r, q, session)
    return new and {**new, "px_src": SRC, "change": new["change"] if new["px_fresh"] else None}


def apply(rows: list[dict], store: dict | None = None) -> tuple[list[dict], dict]:
    """(rows with the stored trades, summary)."""
    quotes, session = (store if store is not None else Q.load(STORE)).get("quotes") or {}, session_of(rows)
    out, n, days = [], Counter(), []
    for r in rows:
        if session and matured(r, session):
            n["matured"] += 1
            continue
        q = quotes.get(r.get("tv_symbol")) if wanted(r) else None
        new = reprice(r, q, session) if q else None
        if new:
            days.append(q["d"])
        n["trades" if new else "kept" if r.get("px_fresh") is False else "session"] += 1
        out.append(new or r)
    return out, {"n": len(out), "as_of": session or None, "session": n["session"], "trades": n["trades"], "kept": n["kept"],
                 "matured": n["matured"], "trade_date": max(days, default=None)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    doc = Q.load(STORE)
    if a.status:
        print(f"us trades ({doc.get('updated', 'never pulled')}): {Q.line(doc)}")
        return 0
    import build
    t0, today = time.time(), open_day()
    _, raw = build.last_good_raw()
    syms = symbols_of(raw or {})
    got, err = Q.pull(syms) if syms else ({}, {})
    new = {s: q for s, q in ((s, Q.finished(v, today, NEW_YORK)) for s, v in got.items()) if q}
    quotes, n = Q.merge(doc.get("quotes") or {}, new)
    if new:
        doc = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "asked": len(syms), "quotes": quotes,
               "errors": {s: [e, today] for s, e in err.items()}}
        Q.save(doc, STORE)
    warn = "" if len(new) >= 0.8 * len(syms) else "WARN "
    print(f"us trades: {warn}{len(new):,} of {len(syms):,} bonds without a two-sided IBKR quote answered, {n['first'] + n['moved']:,} "
          f"newer than stored; {len(err)} not found; {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001 - never break the scheduled run; the store keeps its last trades
        print(f"us trades: WARN pull failed, stored trades kept ({type(e).__name__}: {e})")
