"""curve_hist.py: weekly Treasury curve history for the Curve tab's secondary views. Synthetic data only, no network."""
import os
import sys
import unittest

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
import curve_hist  # noqa: E402

SYMS = [f"TVC:US{t}" for t, _ in curve_hist.TENORS]


def _frame(days, level=None, skip=()):
    rows = []
    for i, dt in enumerate(days):
        for j, s in enumerate(SYMS):
            if (s, dt) in skip:
                continue
            v = (level or {}).get((s, dt), 4.0 + 0.1 * j + 0.01 * i)
            rows.append({"symbol": s, "date": dt, "close": v})
    return pd.DataFrame(rows)


class TestCurveHist(unittest.TestCase):
    def setUp(self):
        # Mon 2026-09-07 .. Thu 2026-09-24: three weeks, the last one unfinished (no Friday)
        self.days = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-09-07", "2026-09-24")]

    def test_weekly_last_close_dated_by_its_session(self):
        out = curve_hist.build(_frame(self.days), start="2026-01-01")
        self.assertEqual(out["weeks"], ["2026-09-11", "2026-09-18", "2026-09-24"])
        self.assertEqual(out["tenors"], [1, 2, 3, 5, 10, 20, 30])
        self.assertEqual(out["labels"], ["1Y", "2Y", "3Y", "5Y", "10Y", "20Y", "30Y"])
        i_last = len(self.days) - 1
        self.assertAlmostEqual(out["y"][-1][0], round(4.0 + 0.01 * i_last, 3))
        self.assertEqual(out["meta"]["as_of"], "2026-09-24")

    def test_isolated_spike_dropped_not_interpolated(self):
        spike = {("TVC:US10Y", "2026-09-16"): 9.5}
        out = curve_hist.build(_frame(self.days, level=spike), start="2026-01-01")
        self.assertEqual([(x["tenor"], x["date"]) for x in out["dropped"]], [("10Y", "2026-09-16")])
        self.assertTrue(all(v is None or v < 6 for r in out["y"] for v in r))

    def test_missing_tenor_stays_null(self):
        skip = {("TVC:US20Y", d) for d in self.days[:5]}
        out = curve_hist.build(_frame(self.days, skip=skip), start="2026-01-01")
        self.assertIsNone(out["y"][0][5])
        self.assertIsNotNone(out["y"][1][5])

    def test_recent_step_withheld(self):
        lv = {("TVC:US02Y", d): 7.0 for d in self.days[-4:]}       # a level that jumps 3 pt and stays
        out = curve_hist.build(_frame(self.days, level=lv), start="2026-01-01")
        self.assertEqual([s["tenor"] for s in out["steps"]], ["02Y"])
        self.assertIsNone(out["y"][-1][1])
        self.assertIsNotNone(out["y"][-1][2])

    def test_feed_is_strict_json(self):
        import json
        out = curve_hist.build(_frame(self.days), start="2026-01-01")
        json.dumps(out, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
