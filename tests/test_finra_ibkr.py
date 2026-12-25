"""IBKR price layer for the FINRA universe (pipeline/finra_ibkr.py + build.compose_from_ibkr): session-bar picking, raw
composition (mid / bid / bar fallbacks, yields, unpriced rows keep their old date), the TradingView shortfall reference
never taken from a composed raw, and the time-window refusals. Offline: no Gateway, no network."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import bond_yield as BY  # noqa: E402
import build  # noqa: E402
import finra_ibkr as F  # noqa: E402

ET = ZoneInfo("America/New_York")
SGT = dt.timezone(dt.timedelta(hours=8))


def ep(day, hh=0):
    d = dt.date.fromisoformat(day)
    return int(dt.datetime(d.year, d.month, d.day, hh, tzinfo=ET).timestamp())


def tv_row(i=0, close=99.0, day="2026-10-21", **kw):
    r = {"name": f"AB{i:05d}", "tv_symbol": f"FINRA:AB{i:05d}", "isin": f"US{i:010d}", "description": "AB Corp 5% 2031",
         "close": close, "change": 0.4, "change_abs": 0.4, "open": 98.5, "high": 99.5, "low": 98.4, "volume": 5e6,
         "current_coupon": 5.0, "coupon_frequency": "semi-annual", "maturity_date": 20310615, "years_to_maturity": 4.6,
         "yield_to_maturity": 5.2, "yield_to_worst": 5.2, "yield_to_call": None, "current_yield": 5.05,
         "g_spread": 90.0, "z_spread": 95.0, "macaulay_duration": 4.1, "modified_duration": 4.0,
         "all_time_high": 101.0, "all_time_low": 95.0, "time": ep(day), "update_mode": "delayed_streaming_14400",
         "typespecs": ["corporate"]}
    r.update(kw)
    return r


class SessionBar(unittest.TestCase):
    def test_next_day_dated_bar_is_not_taken(self):
        bars = [("2026-11-16", 98.0), ("2026-11-17", 98.4), ("2026-11-18", 98.6), ("2026-11-19", 98.9)]
        self.assertEqual(F.pick_session_bar(bars, "2026-11-18"), ("2026-11-18", 98.6))

    def test_compact_dates_and_missing_session(self):
        self.assertEqual(F.pick_session_bar([("20261117", 97.5), ("20261119", 97.9)], "2026-11-17"), ("2026-11-17", 97.5))
        self.assertIsNone(F.pick_session_bar([("2026-11-17", 97.5), ("2026-11-19", 97.9)], "2026-11-18"))
        self.assertIsNone(F.pick_session_bar([("2026-11-18", float("nan"))], "2026-11-18"))
        self.assertIsNone(F.pick_session_bar([], "2026-11-18"))

    def test_target_session(self):
        self.assertEqual(F.target_session(dt.datetime(2026, 11, 18, 20, 0, tzinfo=ET)), "2026-11-18")   # after the roll
        self.assertEqual(F.target_session(dt.datetime(2026, 11, 19, 13, 40, tzinfo=ET)), "2026-11-19")  # in session
        self.assertEqual(F.target_session(dt.datetime(2026, 11, 23, 6, 0, tzinfo=ET)), "2026-11-20")    # Mon pre-open
        self.assertEqual(F.target_session(dt.datetime(2026, 11, 21, 12, 0, tzinfo=ET)), "2026-11-20")   # Saturday


class ComposeRow(unittest.TestCase):
    S = "2026-10-23"

    def q(self, **kw):
        return {"conid": 1, "t": ep(self.S, 13), "mdType": 1, **kw}

    def test_mid_when_both_sides_with_ibkr_yields(self):
        r, kind = F.compose_row(tv_row(), self.q(bid=99.0, ask=99.6, bidYield=5.25, askYield=5.11), None, self.S)
        self.assertEqual(kind, "ibkr_mid")
        self.assertAlmostEqual(r["close"], 99.3)
        self.assertAlmostEqual(r["yield_to_worst"], 5.18)
        self.assertEqual(build.epoch_date(r["time"]), self.S)
        self.assertTrue(r["px_fresh"])
        for k in ("g_spread", "z_spread", "macaulay_duration", "modified_duration", "volume", "change"):
            self.assertIsNone(r[k], k)          # recomputed by build.py, or unknown; never the stale TradingView value
        self.assertAlmostEqual(r["years_to_maturity"], (dt.date(2031, 6, 15) - dt.date(2026, 10, 23)).days / 365)
        self.assertAlmostEqual(r["current_yield"], 5.0 / 99.3 * 100, places=3)

    def test_bid_only_then_bar(self):
        r, kind = F.compose_row(tv_row(), self.q(bid=98.8), None, self.S)
        self.assertEqual((kind, r["close"]), ("ibkr_bid", 98.8))
        r, kind = F.compose_row(tv_row(), self.q(ask=99.5), {"bid": 98.7, "date": self.S}, self.S)
        self.assertEqual((kind, r["close"]), ("ibkr_bar", 98.7))
        self.assertEqual(build.epoch_date(r["time"]), self.S)

    def test_yield_computed_when_ibkr_has_none(self):
        r, _ = F.compose_row(tv_row(), self.q(bid=98.8), None, self.S)
        want = BY.ytm(98.8, 5.0, "2031-06-15", BY.settle_date(self.S, 1), 2)
        self.assertAlmostEqual(r["yield_to_maturity"], want, places=3)
        self.assertAlmostEqual(r["yield_to_worst"], want, places=3)     # not callable
        self.assertEqual(r["px_yield"], "calc")

    def test_ibkr_yield_far_from_the_price_is_replaced(self):
        r, _ = F.compose_row(tv_row(), self.q(bid=98.8, bidYield=9.9), None, self.S)
        self.assertEqual(r["px_yield"], "calc_disagree")
        self.assertLess(r["yield_to_worst"], 6)

    def test_a_zero_from_ibkr_is_no_yield(self):
        self.assertEqual([F.y_ok(v) for v in (0, 0.0, -1, None, float("nan"), -0.4, 5.25)], [None] * 5 + [-0.4, 5.25])
        frn = tv_row(description="AB Corp FRN 15-JUN-2031", coupon_frequency="quarterly")
        r, kind = F.compose_row(frn, self.q(bid=99.9, ask=100.1, bidYield=0.0, askYield=0.0), None, self.S)
        self.assertEqual((kind, r["close"]), ("ibkr_mid", 100.0))                                      # the price is good
        self.assertEqual((r["yield_to_maturity"], r["yield_to_worst"], r["px_yield"]), (None, None, None))
        r, _ = F.compose_row(tv_row(), self.q(bid=98.7, ask=98.9, bidYield=0.0, askYield=0.0), None, self.S)
        self.assertAlmostEqual(r["yield_to_worst"], BY.ytm(98.8, 5.0, "2031-06-15", BY.settle_date(self.S, 1), 2), places=3)
        self.assertEqual(r["px_yield"], "calc")                                                         # a plain bond: ours

    def test_one_real_side_is_never_averaged_with_a_zero(self):
        perp = tv_row(description="AB Corp 7.1% PERP", maturity_date=None)
        for sides in ({"bidYield": 8.682, "askYield": 0.0}, {"bidYield": 0.0, "askYield": 8.682}, {"bidYield": 8.682}):
            r, kind = F.compose_row(perp, self.q(bid=94.2, ask=94.4, **sides), None, self.S)
            self.assertEqual((kind, r["yield_to_worst"], r["px_yield"]), ("ibkr_mid", 8.682, "ibkr"), sides)

    def test_the_pull_waits_for_both_answers_and_never_stores_a_zero(self):
        tk = mock.Mock(bid=99.0, ask=99.6, last=None, close=None, bidYield=5.25, askYield=float("nan"), lastYield=0.0, time=None, marketDataType=1)
        self.assertFalse(F.complete(tk))                    # not answered yet
        tk.askYield = -1
        self.assertFalse(F.complete(tk))
        tk.askYield = 0.0                                   # the answer is: no yield
        self.assertTrue(F.complete(tk))
        rec = F.ticker_rec(tk, 1, None)
        self.assertEqual((rec["bidYield"], "askYield" in rec, "lastYield" in rec), (5.25, False, False))
        tk.askYield = 5.11
        self.assertTrue(F.complete(tk))

    def test_wide_market_uses_the_bid_and_bad_one_sided_print_is_rejected(self):
        r, kind = F.compose_row(tv_row(), self.q(bid=97.0, ask=110.0), None, self.S)
        self.assertEqual((kind, r["close"]), ("ibkr_bid", 97.0))
        r, kind = F.compose_row(tv_row(), self.q(bid=50.0), None, self.S)
        self.assertEqual(kind, "rejected_jump")
        self.assertEqual(r["close"], 99.0)

    def test_unpriced_row_keeps_its_old_price_and_date(self):
        old = tv_row(day="2026-10-21")
        r, kind = F.compose_row(old, None, None, self.S)
        self.assertEqual(kind, "stale")
        self.assertEqual((r["close"], r["time"], r["yield_to_worst"], r["g_spread"]), (99.0, old["time"], 5.2, 90.0))
        self.assertFalse(r["px_fresh"])
        self.assertEqual(r["px_src"], "tv")
        self.assertIsNone(r["change"])
        self.assertIsNone(r["volume"])

    def test_matured_row_is_not_priced(self):
        r, kind = F.compose_row(tv_row(maturity_date=20261020), self.q(bid=100.0, ask=100.1), None, self.S)
        self.assertEqual(kind, "matured")
        self.assertFalse(r["px_fresh"])

    def test_change_only_against_the_same_basis_within_four_days(self):
        first, _ = F.compose_row(tv_row(), self.q(bid=99.0, ask=99.4), None, self.S)
        self.assertIsNone(first["change"])                              # TradingView's last trade is another basis
        nxt = "2026-10-26"                                              # Monday after Friday
        r, _ = F.compose_row(first, {"bid": 99.4, "ask": 99.8, "t": ep(nxt, 13)}, None, nxt)
        self.assertAlmostEqual(r["change_abs"], 0.4)
        self.assertAlmostEqual(r["change"], (99.6 / 99.2 - 1) * 100, places=3)
        r, _ = F.compose_row(first, {"bid": 99.4, "t": ep(nxt, 13)}, None, nxt)   # bid vs mid: no change
        self.assertIsNone(r["change"])
        late = "2026-10-30"
        r, _ = F.compose_row(first, {"bid": 99.4, "ask": 99.8, "t": ep(late, 13)}, None, late)
        self.assertIsNone(r["change"])                                  # a week later is not a 1-day change

    def test_callable_premium_bond_works_to_the_implied_call_date(self):
        settle = BY.settle_date("2026-10-21", 1)
        call = dt.date(2028, 6, 15)
        p0 = BY.clean_price(0.045, 6.0, call, settle, 2)                # priced to a par call at 4.5 %
        row = tv_row(close=round(p0, 4), current_coupon=6.0, yield_to_call=4.5, yield_to_worst=4.5, yield_to_maturity=5.1)
        r, kind = F.compose_row(row, self.q(bid=p0 - 0.2, ask=p0 + 0.2), None, self.S)
        self.assertEqual(kind, "ibkr_mid")
        self.assertTrue(r["_callable"])
        self.assertLessEqual(abs((dt.date.fromisoformat(r["_call_date"]) - call).days), 3)
        self.assertAlmostEqual(r["yield_to_call"], BY.ytm(p0, 6.0, r["_call_date"], BY.settle_date(self.S, 1), 2), places=2)
        self.assertLess(r["yield_to_worst"], r["yield_to_maturity"])    # the call binds above par
        nxt, _ = F.compose_row(r, {"bid": p0, "ask": p0 + 0.3, "t": ep("2026-10-26", 13)}, None, "2026-10-26")
        self.assertEqual(nxt["_call_date"], r["_call_date"])            # learnt once, carried

    def test_compose_raw_summary_and_eu_rows(self):
        prev = {"bonds": [tv_row(0), tv_row(1), tv_row(2)], "eu_bonds": [tv_row(9)], "treasury": [{"name": "US10Y"}],
                "stocks": {}, "etfs": {}, "curves": {}, "fx": {"USD": 1.0}}
        qd = {"session": self.S, "quotes": {"US0000000000": self.q(bid=99.0, ask=99.2)},
              "bars": {"US0000000001": {"bid": 98.9, "date": self.S}}}
        raw = F.compose_raw(prev, qd, tv_ref={"raw": "finra_2026-10-21.json", "n": 3}, quotes_name="q.json")
        s = raw["ibkr"]
        self.assertEqual((s["n"], s["priced"], s["mid"], s["bar"], s["stale"]), (3, 2, 1, 1, 1))
        self.assertEqual(raw["source"], "ibkr")
        self.assertEqual(raw["treasury"], prev["treasury"])
        self.assertFalse(raw["eu_bonds"][0]["px_fresh"])
        self.assertTrue(F.usable(s))
        self.assertIn("FINRA via IBKR quotes: 2 of 3 priced", F.warn_text(s))
        self.assertFalse(F.usable({**s, "priced": 0}))


class TvReference(unittest.TestCase):
    """An IBKR-composed raw never becomes the TradingView reference, and the TradingView base is never pruned."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.raw, self.qdir = base / "raw", base / "raw_ibkr"
        self.raw.mkdir()
        self.qdir.mkdir()
        self.flag = base / "pull_degraded.json"
        for p in (mock.patch.object(build.C, "RAW", self.raw), mock.patch.object(build, "DEGRADED_FLAG", self.flag),
                  mock.patch.object(F, "QUOTES_DIR", self.qdir)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def write_tv(self, day, n):
        p = self.raw / f"finra_{day}.json"
        p.write_text(json.dumps({"pulled": day, "bonds": [tv_row(i, day=day) for i in range(n)], "stocks": {},
                                 "treasury": [], "etfs": {}, "eu_bonds": [], "fx": {"USD": 1.0}}, separators=(",", ":")))
        return p

    def write_quotes(self, session, isins, bid=99.1, ask=99.5):
        doc = {"session": session, "quotes": {i: {"bid": bid, "ask": ask, "t": ep(session, 13)} for i in isins}, "bars": {}}
        (self.qdir / f"finra_quotes_{session}.json").write_text(json.dumps(doc))

    def side(self):
        return mock.patch.multiple(build.TV, fetch_stocks=mock.DEFAULT, fetch_treasury=mock.DEFAULT,
                                   fetch_symbols=mock.DEFAULT, fetch_curves=mock.DEFAULT, fetch_fx=mock.DEFAULT)

    def collapsed_fetch(self):
        with mock.patch.object(build.TV, "fetch_bonds", return_value=([tv_row(0)] * 10, 34479)), self.side() as m, \
                mock.patch("builtins.print"):
            m["fetch_stocks"].return_value = {}
            m["fetch_treasury"].return_value = [{"name": "US10Y", "close": 4.1}]
            m["fetch_symbols"].return_value = {}
            m["fetch_curves"].return_value = {}
            m["fetch_fx"].return_value = {"USD": 1.0}
            return build.fetch(offline=False)

    def test_collapsed_pull_composes_from_ibkr_quotes(self):
        self.write_tv("2026-10-21", 10)
        self.write_quotes("2026-10-23", [f"US{i:010d}" for i in range(8)])
        raw = self.collapsed_fetch()
        self.assertEqual(raw["source"], "ibkr")
        self.assertEqual(raw["ibkr"]["priced"], 8)
        self.assertEqual(raw["treasury"], [{"name": "US10Y", "close": 4.1}])      # side pulls refreshed
        self.assertTrue((self.raw / "finra_2026-10-23.json").exists())
        flag = json.loads(self.flag.read_text())
        self.assertEqual((flag["source"], flag["fallback_raw"]), ("ibkr", "finra_2026-10-23.json"))
        self.assertIn("FINRA via IBKR quotes: 8 of 10 priced", flag["warn"])
        self.assertEqual(build.raw_source(self.raw / "finra_2026-10-23.json"), "ibkr")
        self.assertEqual(build.raw_source(self.raw / "finra_2026-10-21.json"), "tv")
        # the composed raw is what an offline rebuild reads, but its TradingView reference is the 10-21 pull
        path, good = build.last_good_raw()
        self.assertEqual(path.name, "finra_2026-10-23.json")
        self.assertEqual(build.tv_ref_of(path, good), {"raw": "finra_2026-10-21.json", "n": 10})
        self.assertEqual(build.last_good_raw(tv_only=True)[0].name, "finra_2026-10-21.json")

    def test_reference_count_comes_from_the_tradingview_pull(self):
        composed = {"source": "ibkr", "tv_ref": {"raw": "finra_2026-10-21.json", "n": 2000}, "bonds": [{}] * 1000}
        self.assertEqual(build.tv_ref_count(composed), 2000)
        self.assertIn("vs 2000", build.pull_shortfall(1500, 0, build.tv_ref_count(composed)))
        self.assertEqual(build.tv_ref_count({"bonds": [{}] * 1000}), 1000)
        self.assertEqual(build.tv_ref_count(None), 0)

    def test_too_few_ibkr_prices_fall_back_to_the_last_good_raw(self):
        self.write_tv("2026-10-21", 10)
        self.write_quotes("2026-10-23", ["US0000000000"])                  # 1 of 10 < MIN_PRICED_FRAC
        raw = self.collapsed_fetch()
        self.assertNotIn("source", raw)
        self.assertEqual(sorted(p.name for p in self.raw.iterdir()), ["finra_2026-10-21.json"])
        self.assertIn("built from the last good raw finra_2026-10-21.json", json.loads(self.flag.read_text())["warn"])

    def test_same_session_tradingview_raw_is_kept(self):
        self.write_tv("2026-10-23", 10)
        self.write_quotes("2026-10-23", [f"US{i:010d}" for i in range(10)])
        self.assertNotIn("source", self.collapsed_fetch())

    def test_next_session_chains_from_the_composed_raw_and_keeps_the_tv_base(self):
        self.write_tv("2026-10-21", 10)
        isins = [f"US{i:010d}" for i in range(8)]
        for day, bid in (("2026-10-22", 99.0), ("2026-10-23", 99.2), ("2026-10-26", 99.4), ("2026-10-27", 99.6)):
            self.write_quotes(day, isins, bid=bid, ask=bid + 0.4)
            raw = self.collapsed_fetch()
            self.assertEqual(raw["session"], day)
        r0 = raw["bonds"][0]
        self.assertAlmostEqual(r0["change_abs"], 0.2)                       # vs the 10-26 composed mid
        self.assertEqual(raw["tv_ref"], {"raw": "finra_2026-10-21.json", "n": 10})
        names = sorted(p.name for p in self.raw.iterdir())
        self.assertIn("finra_2026-10-21.json", names)                       # the TradingView base survives pruning
        self.assertEqual(len(names), 4)
        self.assertNotIn("finra_2026-10-22.json", names)
        stale = raw["bonds"][9]                                             # never quoted: the 10-21 price and date
        self.assertEqual((stale["close"], build.epoch_date(stale["time"]), stale["px_fresh"]), (99.0, "2026-10-21", False))
        self.assertEqual(json.loads(self.flag.read_text())["since"], build.NOW.date().isoformat())

    def test_rerun_of_the_same_session_recomposes_from_the_previous_day(self):
        self.write_tv("2026-10-21", 10)
        isins = [f"US{i:010d}" for i in range(8)]
        self.write_quotes("2026-10-22", isins, bid=99.0, ask=99.4)
        self.collapsed_fetch()
        self.write_quotes("2026-10-23", isins, bid=99.2, ask=99.6)
        self.collapsed_fetch()
        raw = self.collapsed_fetch()                                        # a second run on 10-23
        self.assertAlmostEqual(raw["bonds"][0]["change_abs"], 0.2)          # vs 10-22, not vs itself


class ParseAndHistory(unittest.TestCase):
    def test_parse_bonds_carries_source_and_staleness(self):
        fresh, _ = F.compose_row(tv_row(), {"bid": 99.0, "ask": 99.2, "t": ep("2026-10-23", 13)}, None, "2026-10-23")
        stale = F.stale_row(tv_row(1))
        b = build.parse_bonds([fresh, stale, tv_row(2)])
        self.assertEqual([x["px_src"] for x in b], ["ibkr_mid", "tv", None])
        self.assertEqual([x["px_stale"] for x in b], [False, True, False])
        self.assertEqual([x["px_date"] for x in b], ["2026-10-23", "2026-10-21", "2026-10-21"])


class TimeWindows(unittest.TestCase):
    def at(self, hh, mm, day=19):
        return dt.datetime(2026, 11, day, hh, mm, tzinfo=SGT)

    def test_nightly_slot_is_clear_and_windows_refuse(self):
        with tempfile.TemporaryDirectory() as d:
            nolock = Path(d) / "options.lock"
            self.assertIsNone(F.refuse_reason(self.at(2, 40), ps_out="", lock_dir=nolock))
            self.assertIsNone(F.refuse_reason(self.at(3, 20), ps_out="", lock_dir=nolock))   # the hard stop
            for hh, mm in ((23, 30), (23, 50), (3, 30), (4, 15), (5, 45)):
                self.assertIn("SGT window", F.refuse_reason(self.at(hh, mm), ps_out="", lock_dir=nolock), (hh, mm))

    def test_options_lock_and_process_refuse(self):
        with tempfile.TemporaryDirectory() as d:
            lock = Path(d) / "options.lock"
            lock.mkdir()
            self.assertIn("starting", F.refuse_reason(self.at(2, 40), ps_out="", lock_dir=lock))   # no pid yet
            (lock / "pid").write_text(str(os.getpid()))
            self.assertIn("options.lock held", F.refuse_reason(self.at(2, 40), ps_out="", lock_dir=lock))
            (lock / "pid").write_text("999999")                          # a dead run: stale, not held
            self.assertIsNone(F.refuse_reason(self.at(2, 40), ps_out="", lock_dir=lock))
            ps = "  4242 /bin/bash /x/sp500-dashboard/run_options.sh\n"
            self.assertIn("run_options", F.refuse_reason(self.at(2, 40), ps_out=ps, lock_dir=Path(d) / "none"))

    def test_quote_session_only_in_us_bond_hours(self):
        self.assertEqual(F.quote_session(dt.datetime(2026, 11, 19, 13, 40, tzinfo=ET))[0], "2026-11-19")
        self.assertIsNone(F.quote_session(dt.datetime(2026, 11, 18, 20, 0, tzinfo=ET))[0])
        self.assertIn("weekend", F.quote_session(dt.datetime(2026, 11, 21, 12, 0, tzinfo=ET))[1])
        self.assertIsNone(F.quote_session(dt.datetime(2026, 11, 19, 7, 59, tzinfo=ET))[0])


class Cache(unittest.TestCase):
    def test_needs_lookup(self):
        self.assertTrue(F.needs_lookup(None, "2026-11-19"))
        self.assertFalse(F.needs_lookup({"s": "ok", "c": 1, "at": "2026-01-01"}, "2026-11-19"))
        self.assertTrue(F.needs_lookup({"s": "error", "at": "2026-11-19"}, "2026-11-19"))
        self.assertFalse(F.needs_lookup({"s": "none", "at": "2026-11-01"}, "2026-11-19"))
        self.assertTrue(F.needs_lookup({"s": "none", "at": "2026-10-19"}, "2026-11-19"))

    def test_targets(self):
        uni = [{"isin": "A", "mat": "2030-01-01"}, {"isin": "B", "mat": "2030-01-01"}, {"isin": "C", "mat": "2026-11-01"},
               {"isin": "D", "mat": "2031-01-01"}]
        cache = {"A": {"s": "ok", "c": 1}, "B": {"s": "ok", "c": 2}, "C": {"s": "ok", "c": 3}, "D": {"s": "none"}}
        doc = {"quotes": {"A": {"bid": 99.0}}, "bars": {}}
        self.assertEqual(F.quote_targets(uni, cache, doc, "2026-11-19"), [("B", 2)])
        self.assertEqual(F.backfill_targets(uni, cache, doc, "2026-11-19", cap=5), [("B", 2)])
        doc["bars"]["B"] = {"bid": 98.0}
        self.assertEqual(F.backfill_targets(uni, cache, doc, "2026-11-19", cap=5), [])

    def test_gap_fill_extras(self):
        """FIRDS gap-fill ISINs (firds_bonds.py -> extra_isins.json): IB contract definitions only while GAP_RECONFIRM;
        'ok' answers are looked up again after EXTRA_RECHECK_DAYS so the confirmation day stays fresh (12-18)."""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "extra_isins.json"
            p.write_text(json.dumps({"isins": ["N", "OK_OLD", "OK_NEW", "NONE_NEW", "NONE_OLD", "ERR", "DUP", "DUP", 7]}))
            cache = {"OK_OLD": {"s": "ok", "c": 1, "at": "2026-11-19"}, "OK_NEW": {"s": "ok", "c": 2, "at": "2026-12-01"},
                     "NONE_NEW": {"s": "none", "at": "2026-12-01"}, "NONE_OLD": {"s": "none", "at": "2026-11-01"},
                     "ERR": {"s": "error", "at": "2026-12-20"}}
            self.assertEqual(F.extra_targets(cache, "2026-12-21", path=p), [])               # off until the owner opts in
            self.assertFalse(F.GAP_RECONFIRM)
            got = F.extra_targets(cache, "2026-12-21", skip=["N"], path=p, on=True)
            self.assertEqual(got, ["OK_OLD", "NONE_OLD", "ERR", "DUP"])
            self.assertEqual(F.extra_targets(cache, "2026-12-21", path=Path(td) / "missing.json", on=True), [])


if __name__ == "__main__":
    unittest.main()
