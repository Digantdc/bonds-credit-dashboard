"""European prices (2026-12-23): the daily quote pull (pipeline/eu_quotes.py) may only move a bond forward, and every spread is
taken against the government curve of the bond's own price date (pipeline/day_curves.py, build.spread_check). Offline."""
import asyncio
import collections
import contextlib
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import build  # noqa: E402
import day_curves as DC  # noqa: E402
import eu_quotes as Q  # noqa: E402

DATA = ROOT / "web" / "data"


def at(day, hour=16):
    """epoch of an hour on a day in Berlin"""
    y, m, d = map(int, day.split("-"))
    return int(dt.datetime(y, m, d, hour, tzinfo=Q.BERLIN).timestamp())


def row(sym="FWB:A", day="2026-11-11", **kw):
    r = {"tv_symbol": sym, "name": sym.split(":")[1], "exchange": sym.split(":")[0], "description": "Alpha SE 4.0% 15-JUN-2031 RegS",
         "isin": "DE0000000001", "fundamental_currency_code": "EUR", "typespecs": ["corporate"], "bond_issuer": "Alpha SE",
         "coupon_frequency": "annual", "current_coupon": 4.0, "maturity_date": 20310615, "outstanding_amount": 5e8,
         "close": 98.0, "time": at(day), "yield_to_maturity": 4.5, "yield_to_worst": 4.5, "yield_to_call": None, "change": 0.3,
         "change_abs": 0.3, "volume": 7.0, "g_spread": 140.0, "years_to_maturity": 4.6, "px_src": "tv", "px_fresh": False}
    return {**r, **kw}


def quote(day="2026-12-22", px=99.0, **kw):
    return {"px": px, "t": at(day), "d": day, "ytm": 4.2, "ytw": 4.2, "isin": "DE0000000001", **kw}


def ytms(ytm):
    return {k: {"lp": ytm, "prev_close_price": ytm + 0.1} for k in ("metric_ytm", "metric_ytw")}


class OneAnswer(unittest.TestCase):
    def test_todays_price_can_still_move_so_the_previous_close_is_used(self):
        v = {"lp": 99.5, "lp_time": at("2026-12-23", 13), "regular_close": 99.0, "regular_close_time": at("2026-12-22", 20), **ytms(4.2)}
        q = Q.finished(v, "2026-12-23")
        self.assertEqual((q["px"], q["d"], q["ytw"]), (99.0, "2026-12-22", 4.3))      # the yield of that same close

    def test_a_finished_session_is_used_with_its_change(self):
        v = {"lp": 99.5, "lp_time": at("2026-12-22", 20), "chp": 0.5, "regular_close": 99.0, "regular_close_time": at("2026-12-21", 20),
             **ytms(4.2)}
        q = Q.finished(v, "2026-12-23")
        self.assertEqual((q["px"], q["d"], q["ytw"], q["chg"]), (99.5, "2026-12-22", 4.2, 0.5))

    def test_a_change_over_weeks_is_not_a_one_day_change(self):
        v = {"lp": 99.5, "lp_time": at("2026-12-22"), "chp": 3.0, "regular_close": 96.6, "regular_close_time": at("2026-11-20")}
        self.assertNotIn("chg", Q.finished(v, "2026-12-23"))

    def test_an_answer_without_a_price_is_nothing(self):
        for v in ({}, {"lp": None, "lp_time": at("2026-12-22")}, {"lp": 0, "lp_time": at("2026-12-22")}, {"lp": 99.0},
                  {"lp": 99.0, "lp_time": at("2026-12-23")}):
            self.assertIsNone(Q.finished(v, "2026-12-23"), v)


class Store(unittest.TestCase):
    def test_only_a_later_quote_replaces_a_stored_one(self):
        old = {"FWB:A": quote("2026-12-22", 99.0)}
        for q in (quote("2026-12-21", 50.0), quote("2026-12-22", 50.0)):
            self.assertEqual(Q.merge(old, {"FWB:A": q})[0]["FWB:A"]["px"], 99.0)
        out, n = Q.merge(old, {"FWB:A": quote("2026-12-23", 99.99), "FWB:B": quote()})
        self.assertEqual((out["FWB:A"]["px"], out["FWB:A"]["chg"], n["moved"], n["first"]), (99.99, 1.0, 1, 1))
        self.assertNotIn("chg", Q.merge(old, {"FWB:A": quote("2026-12-29", 99.99)})[0]["FWB:A"])      # a week apart

    def test_a_dead_feed_leaves_the_store_alone(self):
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()) as out:
            p = Path(t) / "quotes.json"
            Q.save({"quotes": {"FWB:A": quote()}, "errors": {}}, p)
            before = p.read_text()
            with mock.patch.object(Q, "STORE", p), mock.patch.object(sys, "argv", ["eu_quotes"]), \
                    mock.patch.object(build, "last_good_raw", return_value=(None, {"eu_bonds": [row()]})), \
                    mock.patch.object(Q, "pull", return_value=({}, {})):
                self.assertEqual(Q.main(), 0)
            self.assertEqual(p.read_text(), before)
        self.assertIn("WARN", out.getvalue())

    def test_a_lost_connection_is_asked_again_and_a_plain_no_is_not(self):
        asked = []

        async def ask(symbols):
            asked.append(list(symbols))
            if len(asked) == 1:
                raise ConnectionError("dropped")
            return {"FWB:A": {"lp": 99.0}, "FWB:B": {}}, {"FWB:C": "no_such_symbol"}
        with contextlib.redirect_stdout(io.StringIO()):
            got, err = asyncio.run(Q._pull(["FWB:A", "FWB:B", "FWB:C"], ask, rounds=3))
        self.assertEqual((len(asked), sorted(got), sorted(err)), (2, ["FWB:A", "FWB:B"], ["FWB:C"]))


class MergedRow(unittest.TestCase):
    def merge(self, r, q, newest="2026-12-22"):
        return Q.merge_row(r, q, newest)

    def test_price_yield_and_date_move_together_and_day_values_are_rebuilt(self):
        m = self.merge(row(), quote())
        self.assertEqual((m["close"], m["yield_to_worst"], Q.day_of(m["time"]), m["px_fresh"]), (99.0, 4.2, "2026-12-22", True))
        self.assertEqual([m[k] for k in ("g_spread", "volume", "change")], [None, None, None])
        self.assertAlmostEqual(m["years_to_maturity"], (dt.date(2031, 6, 15) - dt.date(2026, 12, 22)).days / 365)

    def test_a_good_row_is_never_overwritten_by_an_empty_or_older_or_foreign_quote(self):
        bare = {k: v for k, v in quote().items() if k not in ("ytm", "ytw")}
        float_ = row(description="Alpha SE FRN 15-JUN-2031")                          # no yield can be worked out for a floater
        self.assertIsNone(self.merge(float_, bare))
        self.assertIsNone(self.merge(row(), quote("2026-11-10")))
        self.assertIsNone(self.merge(row(), quote(isin="DE0000000002")))

    def test_a_collapse_is_shown_even_without_a_yield(self):
        bare = {k: v for k, v in quote(px=30.0).items() if k not in ("ytm", "ytw")}
        m = self.merge(row(description="Alpha SE FRN 15-JUN-2031"), bare)
        self.assertEqual((m["close"], m["yield_to_worst"]), (30.0, None))

    def test_a_missing_yield_is_worked_out_from_the_price(self):
        bare = {k: v for k, v in quote(px=98.0).items() if k not in ("ytm", "ytw")}
        ytm, ytw, _ = Q.yields(row(), bare)
        self.assertAlmostEqual(ytm, 4.505, delta=0.02)                                # 4% due June 2031 at 98
        self.assertEqual(ytm, ytw)
        only_worst = {**bare, "ytw": 4.4}
        self.assertAlmostEqual(Q.yields(row(), only_worst)[0], ytm)                   # keeps its duration (needs a ytm)
        self.assertEqual(Q.yields(row(), only_worst)[1], 4.4)

    def test_above_par_a_callable_bond_gets_no_invented_worst_yield(self):
        q = {k: v for k, v in quote(px=104.0).items() if k != "ytw"}
        self.assertIsNone(Q.yields(row(yield_to_call=3.0), q)[1])
        self.assertEqual(Q.yields(row(yield_to_call=3.0), {**q, "ytc": 2.5})[1], 2.5)
        self.assertEqual(Q.yields(row(), q)[1], 4.2)

    def test_a_perpetuals_yield_to_a_call_days_away_is_dropped(self):
        r = row(maturity_date=None, yield_to_maturity=None, yield_to_worst=None)
        self.assertEqual(Q.yields(r, {"px": 61.1, "d": "2026-12-22", "ytw": 3457.6, "ytc": 3457.6}), (None, None, None))
        self.assertEqual(Q.yields(r, {"px": 95.0, "d": "2026-12-22", "ytw": 6.1, "ytc": 6.1})[1], 6.1)


class Applied(unittest.TestCase):
    def test_summary_carried_rows_and_matured_bonds(self):
        rows = [row("FWB:A"), row("FWB:B"), row("FWB:C"), row("FWB:DEAD"), row("FWB:PAID", maturity_date=20261201)]
        store = {"quotes": {s: quote() for s in ("FWB:A", "FWB:B", "FWB:C")}}
        out, n = Q.apply(rows, store)
        self.assertEqual((n["n"], n["repriced"], n["kept"], n["matured"], n["price_date"]), (4, 3, 1, 1, "2026-12-22"))
        dead = out[3]
        self.assertEqual((dead["close"], dead["yield_to_worst"], Q.day_of(dead["time"])), (98.0, 4.5, "2026-11-11"))
        self.assertEqual([dead[k] for k in ("change", "volume", "px_fresh")], [None, None, False])

    def test_the_date_is_the_one_half_the_bonds_reach(self):
        self.assertEqual(Q.price_date(["2026-11-11"] * 6 + ["2026-12-22"] * 4), "2026-11-11")       # a feed dead for most of them
        self.assertEqual(Q.price_date(["2026-11-11"] * 4 + ["2026-12-22"] * 6), "2026-12-22")
        self.assertIsNone(Q.price_date([]))

    def test_no_store_changes_no_price(self):
        out, n = Q.apply([row()], {})
        self.assertEqual((out[0]["close"], n["kept"], n["price_date"]), (98.0, 1, "2026-11-11"))


def flat(y):
    return lambda years: y


class DatedCurves(unittest.TestCase):
    def curves(self, dated=True):
        import pandas as pd
        ix = pd.to_datetime(["2026-11-10", "2026-11-11", "2026-12-21"])
        store = {"DE": {5: pd.Series([3.0, 3.1, 2.9], ix), 10: pd.Series([3.2, 3.3, 3.1], ix)}} if dated else {}
        return DC.DayCurves({"EUR": flat(2.5), "USD": flat(4.0)}, {"EUR": "2026-12-22", "USD": "2026-12-22"}, store, {"EUR": "DE", "USD": "US"})

    def test_each_price_date_gets_its_own_curve(self):
        dc = self.curves()
        self.assertEqual(dc.at("EUR", "2026-12-22", 5), 2.5)                          # today's price: the live curve
        self.assertAlmostEqual(dc.at("EUR", "2026-11-11", 7.5), 3.2)                  # halfway between 3.1 and 3.3
        self.assertAlmostEqual(dc.at("EUR", "2026-11-14", 5), 3.1)                    # a holiday: the last close before it
        self.assertAlmostEqual(dc.at("EUR", "2026-11-11", 40), 3.3)                   # beyond the longest tenor

    def test_no_spread_rather_than_one_from_the_wrong_day(self):
        dc = self.curves()
        self.assertIsNone(dc.at("EUR", "2026-10-01", 5))
        self.assertIsNone(dc.at("USD", "2026-11-11", 5))                              # no dated Treasury closes here
        self.assertEqual(self.curves(dated=False).at("EUR", "2026-12-21", 5), 2.5)    # store missing, price a day old: nearest
        self.assertIsNone(dc.at("ZAR", "2026-12-22", 5))
        self.assertIsNone(dc.at("EUR", None, 5))

    def test_the_day_a_pulled_curve_stands_for(self):
        d = DC.live_days("2026-12-23T01:33:29+00:00", "2026-12-22")                   # 09:33 in Singapore, 02:33 in Berlin
        self.assertEqual((d["USD"], d["EUR"], d["GBP"], d["CAD"], d["AUD"]), ("2026-12-22",) * 4 + ("2026-12-23",))
        self.assertEqual(DC.live_days("2026-12-21T01:33:29+00:00", "2026-12-18")["EUR"], "2026-12-18")      # Monday morning
        self.assertEqual(DC.old_before("2026-12-22"), "2026-12-17")

    def test_spread_check_uses_the_price_date(self):
        now, then = row("FWB:NOW", "2026-12-22", yield_to_worst=4.0), row("FWB:THEN", "2026-11-11", yield_to_worst=4.0)
        us = row("FINRA:US1", "2026-12-22", yield_to_worst=5.0, g_spread=110.0, current_coupon=5.0)
        bonds = build.parse_bonds([us], "US") + build.parse_bonds([now, then], "EU", {"EUR": 1.1})
        with contextlib.redirect_stdout(io.StringIO()):
            build.spread_check(bonds, self.curves())
        us, now, then = bonds
        self.assertEqual((now["gs"], now["gs_src"], now["gy"]), (150.0, "own", 2.5))
        self.assertAlmostEqual(then["gy"], 3.0 + 0.1, delta=0.02)
        self.assertAlmostEqual(then["gs"], 90.0, delta=2)                             # not 150, today's curve
        self.assertEqual((us["gs"], us["gs_src"]), (110.0, "tv"))                     # US rows: TradingView's when within 75 bp

    def test_a_bond_about_to_be_repaid_at_par_is_not_distressed(self):
        def flag(**kw):
            bonds = build.parse_bonds([row(day="2026-12-22", **kw)], "EU", {"EUR": 1.1})
            with contextlib.redirect_stdout(io.StringIO()):
                build.spread_check(bonds, self.curves())
            return bonds[0]["distressed"]
        self.assertFalse(flag(yield_to_worst=11.0, close=99.5, years_to_maturity=0.05))
        self.assertTrue(flag(yield_to_worst=60.0, close=90.0, years_to_maturity=0.05))
        self.assertTrue(flag(yield_to_worst=11.0, close=99.5, years_to_maturity=2.0))


    def test_an_issuer_counts_the_old_prices_behind_its_headline(self):
        rows = [row("FWB:A", "2026-12-22"), row("FWB:B", "2026-12-17"), row("FWB:C"), row("FWB:D", yield_to_worst=None, yield_to_maturity=None, g_spread=None)]
        bonds = build.parse_bonds(rows, "EU", {"EUR": 1.1})
        with contextlib.redirect_stdout(io.StringIO()):
            build.spread_check(bonds, self.curves())
        table = {"US": {"all": {600: {"median": 150.0}}}}
        with mock.patch.object(build, "split_families", return_value=[]), \
                mock.patch.object(build, "add_eu_families", return_value=[("A.DE", bonds, None, "Alpha")]):
            (r,), _ = build.build_issuers(bonds, {}, {}, {}, table, "2026-12-22")
        self.assertEqual((r["n"], r["n_gs"], r["n_old"]), (4, 3, 1))                  # D has no spread; 5 days is not old yet


class Wiring(unittest.TestCase):
    def test_the_daily_job_pulls_before_it_builds_and_never_dies_of_it(self):
        sh = (ROOT / "run_all.sh").read_text()
        self.assertLess(sh.index("pipeline/eu_quotes.py"), sh.index('pipeline/build.py" $OFFLINE'))
        line = next(x for x in sh.splitlines() if "pipeline/eu_quotes.py" in x and "$PY" in x)
        self.assertIn("|| true", line)
        self.assertIn("alarm", line)

    def test_published_files_agree(self):
        b, s = json.loads((DATA / "bonds.json").read_text()), json.loads((DATA / "run_status.json").read_text())
        ix = {c: i for i, c in enumerate(b["cols"])}
        eu = [{c: r[i] for c, i in ix.items()} for r in b["rows"] if r[ix["mkt"]] == "EU"]
        self.assertEqual(s["eu_as_of"], b["meta"]["eu_as_of"])
        self.assertEqual(s["eu_as_of"], Q.price_date(r["px_date"] for r in eu))
        self.assertEqual(s["eu"]["old"], sum(r["px_date"] < b["meta"]["old_before"] for r in eu))
        own = [r for r in eu if r["gs_src"] == "own"]
        self.assertGreater(len(own), 3000)
        self.assertEqual([r["sym"] for r in own if abs((r["ytw"] - r["gy"]) * 100 - r["gs"]) > 0.2], [])
        self.assertFalse(any(r["gs_src"] == "tv" for r in eu if r["gy"] is not None and r["ytw"] is not None))
        old = collections.Counter(r[ix["fam"]] for r in b["rows"] if r[ix["px_date"]] < b["meta"]["old_before"])
        iss = json.loads((DATA / "issuers.json").read_text())
        iss = iss if isinstance(iss, list) else iss.get("rows") or iss["issuers"]
        self.assertEqual([r["t"] for r in iss if r["n_old"] > min(r["n_gs"], old[r["t"]])], [])

    def test_no_page_still_promises_live_european_quotes(self):
        for f in ("index.html", "app.js", "decision.js"):
            self.assertNotRegex((ROOT / "web" / f).read_text(), r"15[- ]min", f)


if __name__ == "__main__":
    unittest.main()
