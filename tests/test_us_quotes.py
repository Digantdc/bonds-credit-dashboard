"""US last trades (2026-12-24): pipeline/us_quotes.py fills in the bonds IBKR has no two-sided quote for. IBKR's quote of the
session always stays, a trade only ever makes a price newer or a lone bid more realistic, and the US date stays IBKR's. Offline."""
import datetime as dt
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import day_curves as DC  # noqa: E402
import eu_quotes as Q  # noqa: E402
import us_quotes as U  # noqa: E402

DAY = "2026-12-22"                       # the IBKR session of these rows
NY = lambda day, hour=15, minute=0: int(dt.datetime(*map(int, day.split("-")), hour, minute, tzinfo=U.NEW_YORK).timestamp())  # noqa: E731


def row(sym="FINRA:A", day=DAY, src="ibkr_mid", fresh=True, **kw):
    r = {"tv_symbol": sym, "isin": "US0000000001", "description": "Alpha Inc. 4.0% 15-JUN-2031", "coupon_frequency": "semi-annual",
         "current_coupon": 4.0, "maturity_date": 20310615, "close": 98.0, "time": NY(day, 10), "yield_to_maturity": 4.5,
         "yield_to_worst": 4.5, "yield_to_call": None, "change": 0.3, "volume": None, "g_spread": None, "px_src": src, "px_fresh": fresh}
    return {**r, **kw}


def trade(px=99.0, day=DAY, **kw):
    return {"px": px, "t": NY(day), "d": day, "ytm": 4.2, "ytw": 4.2, "chg": 0.1, "isin": "US0000000001", **kw}


def one(r, q, anchor=True):
    """The bond after the trades are laid over; a second, IBKR-priced bond fixes the session."""
    rows, s = U.apply([r] + ([row("FINRA:Z")] if anchor else []), {"quotes": {r["tv_symbol"]: q} if q else {}})
    return next((x for x in rows if x["tv_symbol"] == r["tv_symbol"]), None), s


class Rule(unittest.TestCase):
    def test_a_two_sided_quote_of_the_session_stays(self):
        for day in (DAY, "2026-12-23"):
            got, s = one(row(), trade(day=day))
            self.assertEqual((got["close"], got["px_src"], s["trades"]), (98.0, "ibkr_mid", 0))

    def test_an_old_price_gives_way_to_a_later_trade(self):
        got, s = one(row(day="2026-11-10", src="tv", fresh=False), trade())
        self.assertEqual((got["close"], got["yield_to_worst"], got["px_src"], Q.day_of(got["time"], U.NEW_YORK)), (99.0, 4.2, "last_trade", DAY))
        self.assertEqual((s["trades"], s["kept"], s["trade_date"]), (1, 0, DAY))
        self.assertIsNone(got["g_spread"])                                          # worked out again from that day's curve

    def test_an_old_price_stays_when_no_later_trade_exists(self):
        old = row(day="2026-12-14", src="ibkr_mid", fresh=False)
        for q in (trade(day="2026-12-11"), None):
            got, s = one(old, q)
            self.assertEqual((got["close"], got["time"], s["kept"]), (98.0, old["time"], 1))

    def test_a_lone_bid_gives_way_to_a_trade_above_it(self):
        for src in ("ibkr_bid", "ibkr_bar"):
            got, _ = one(row(src=src), trade(day="2026-12-18"))
            self.assertEqual((got["close"], got["px_src"]), (99.0, "last_trade"))
            self.assertFalse(got["px_fresh"])                                       # its date says 18 December
            self.assertIsNone(got["change"])                                        # and that day's move is not today's

    def test_a_lone_bid_is_a_floor(self):
        """Farm Credit 4.125%: bid 99.45, one trade at 96.64 on the same day, a false 9.4% yield on a US agency."""
        got, s = one(row(src="ibkr_bid", close=99.454), trade(96.639, ytm=9.44, ytw=9.44))
        self.assertEqual((got["close"], got["yield_to_worst"], got["px_src"], s["session"]), (99.454, 4.5, "ibkr_bid", 2))

    def test_a_lone_bid_beats_a_trade_more_than_five_days_older(self):
        edge = (dt.date.fromisoformat(DAY) - dt.timedelta(days=DC.OLD_DAYS)).isoformat()
        self.assertEqual(one(row(src="ibkr_bid"), trade(day=edge))[0]["close"], 99.0)
        self.assertEqual(one(row(src="ibkr_bid"), trade(day="2026-12-16"))[0]["close"], 98.0)

    def test_an_older_lone_bid_follows_the_market_down(self):
        got, _ = one(row(day="2026-12-14", src="ibkr_bid", fresh=False), trade(90.0))
        self.assertEqual(got["close"], 90.0)

    def test_another_bond_behind_the_same_symbol_is_refused(self):
        got, _ = one(row(day="2026-11-10", src="tv", fresh=False), trade(isin="US0000000002"))
        self.assertEqual(got["close"], 98.0)

    def test_a_trade_without_a_yield(self):
        """It may not wipe a real yield, but IBKR's 0 on a floating-rate note is not one."""
        q = {k: v for k, v in trade().items() if k not in ("ytm", "ytw")}
        old = dict(day="2026-11-10", fresh=False, description="Alpha Inc. FRN 15-JUN-2031", yield_to_maturity=None)
        self.assertEqual(one(row(**old), q)[0]["close"], 98.0)
        got, _ = one(row(**old, yield_to_worst=0.0), q)
        self.assertEqual((got["close"], got["yield_to_worst"]), (99.0, None))

    def test_matured_bonds_are_left_out(self):
        got, s = one(row(maturity_date=20261222), trade())
        self.assertEqual((got, s["matured"], s["n"]), (None, 1, 1))
        self.assertIsNotNone(one(row(maturity_date=20261223), trade())[0])


class Session(unittest.TestCase):
    def test_a_trade_never_moves_the_us_date(self):
        """IBKR failed for 23 December: a few trades of that day must not make the US prices look current."""
        got, s = one(row(day="2026-11-10", src="tv", fresh=False), trade(day="2026-12-23"))
        self.assertEqual((got["close"], s["as_of"], s["trade_date"]), (99.0, DAY, "2026-12-23"))

    def test_a_carried_row_never_sets_the_us_date(self):
        self.assertEqual(U.session_of([row(), row("FINRA:B", day="2026-12-23", src="tv", fresh=False)]), DAY)

    def test_the_date_of_a_screener_pull(self):
        """Rows straight from TradingView's screener carry no px_fresh: all of them count."""
        rows = [{k: v for k, v in row(f"FINRA:{i}", day=d).items() if k not in ("px_fresh", "px_src")} for i, d in enumerate(("2026-11-10", "2026-11-11"))]
        self.assertEqual(U.session_of(rows), "2026-11-11")
        self.assertEqual(U.symbols_of({"bonds": rows}), [])

    def test_only_the_bonds_that_need_it_are_asked_for(self):
        rows = [row("FINRA:MID"), row("FINRA:BID", src="ibkr_bid"), row("FINRA:BAR", src="ibkr_bar"), row("FINRA:OLD", day="2026-11-10", src="tv", fresh=False),
                row("FINRA:GONE", day="2026-11-10", src="tv", fresh=False, maturity_date=20261215)]
        self.assertEqual(U.symbols_of({"bonds": rows}), ["FINRA:BAR", "FINRA:BID", "FINRA:OLD"])

    def test_a_new_york_day_counts_from_17_00(self):
        at = lambda h, m: dt.datetime(2026, 12, 23, h, m, tzinfo=U.NEW_YORK)      # noqa: E731
        self.assertEqual((U.open_day(at(16, 59)), U.open_day(at(17, 0))), ("2026-12-23", "2026-12-24"))
        self.assertEqual(U.open_day(dt.datetime(2026, 12, 24, 1, 30, tzinfo=dt.timezone.utc)), "2026-12-24")      # 09:30 SGT, the daily run

    def test_the_day_of_a_trade_is_new_yorks(self):
        """A trade at 19:30 in New York is already the next day in Berlin."""
        v = {"lp": 99.0, "lp_time": NY("2026-12-22", 19, 30), "regular_close": 98.5, "regular_close_time": NY("2026-12-21")}
        self.assertEqual(Q.finished(v, "2026-12-23", U.NEW_YORK)["d"], "2026-12-22")
        self.assertEqual((Q.finished(v, "2026-12-22", U.NEW_YORK)["d"], Q.finished(v, "2026-12-22", U.NEW_YORK)["px"]), ("2026-12-21", 98.5))


class Built(unittest.TestCase):
    """The files the pages read."""
    @classmethod
    def setUpClass(cls):
        b = json.loads((ROOT / "web/data/bonds.json").read_text())
        i = {c: k for k, c in enumerate(b["cols"])}
        cls.meta = b["meta"]
        cls.us = [{c: r[i[c]] for c in ("sym", "price", "px_src", "px_date", "maturity", "ytw", "gy", "gs", "gs_src")} for r in b["rows"] if r[i["mkt"]] == "US"]
        cls.status = json.loads((ROOT / "web/data/run_status.json").read_text())

    def test_every_us_bond_has_the_newest_price_we_hold(self):
        store = Q.load(U.STORE).get("quotes") or {}
        if not store:
            self.skipTest("no stored trades on this machine")
        if Path(U.STORE).stat().st_mtime > (ROOT / "web/data/bonds.json").stat().st_mtime:
            self.skipTest("trades pulled after the last build: run pipeline/build.py --offline")
        late = [b["sym"] for b in self.us if b["px_date"] < self.meta["old_before"] and store.get(b["sym"], {}).get("d", "") > b["px_date"] and store[b["sym"]].get("ytw")]
        self.assertEqual(late, [])

    def test_no_bond_shows_a_zero_yield(self):
        self.assertEqual([b["sym"] for b in self.us if b["ytw"] == 0], [])      # IBKR's 0 means it has none (finra_ibkr.y_ok)

    def test_the_status_file_counts_what_the_pages_show(self):
        us = self.status["us"]
        self.assertEqual(us["n"], len(self.us))
        self.assertEqual(us["n"], us["session"] + us["trades"] + us["kept"])
        self.assertEqual(us["trades"], sum(b["px_src"] == "last_trade" for b in self.us))
        self.assertEqual(us["old"], sum(b["px_date"] < self.meta["old_before"] for b in self.us))
        self.assertEqual(us["as_of"], self.status["as_of"])

    def test_no_matured_bond_is_listed(self):
        self.assertEqual([b["sym"] for b in self.us if b["maturity"] and b["maturity"] <= self.status["as_of"]], [])

    def test_a_trade_is_held_against_its_own_day(self):
        t = [b for b in self.us if b["px_src"] == "last_trade" and b["ytw"] is not None and b["gy"] is not None]
        self.assertTrue(t)
        for b in t:
            self.assertEqual(b["gs_src"], "own")
            self.assertAlmostEqual(b["gs"], (b["ytw"] - b["gy"]) * 100, delta=0.2)


class Job(unittest.TestCase):
    def test_the_trades_are_pulled_between_the_two_builds(self):
        """The first build knows today's IBKR gaps, the second lays the trades over them."""
        s = re.sub(r"(?m)^\s*#.*$", "", (ROOT / "run_all.sh").read_text())
        first, pull, second = s.index('build.py" $OFFLINE'), s.index("pipeline/us_quotes.py"), s.index('build.py" --offline')
        self.assertTrue(first < pull < second)


if __name__ == "__main__":
    unittest.main()
