"""Sovereign lane A — curves.py: bp changes by bar offset, the yield_guard rules, slopes, correlations and the wedge.
Synthetic history written to a temp parquet (the Cockpit store's shape: symbol, date, close). No network."""
import os
import shutil
import sys
import tempfile
import unittest

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline", "sovereign"))
import curves as K  # noqa: E402

DAYS = pd.bdate_range("2025-01-01", periods=300)          # ends 2026-02-24


def _frame(iso2="US", tenors=("02Y", "10Y", "30Y"), base=None, step=0.01, edits=None, days=DAYS):
    """Each tenor rises 1bp per bar from its base level; edits{(tenor, i): level} overrides one bar."""
    base = base or {"01Y": 3.5, "02Y": 3.8, "03Y": 3.9, "05Y": 4.0, "10Y": 4.3, "20Y": 4.7, "30Y": 4.8}
    rows = []
    for t in tenors:
        for i, dt in enumerate(days):
            v = (edits or {}).get((t, i), base[t] + step * i)
            rows.append({"symbol": f"TVC:{iso2}{t}", "date": dt, "close": v})
    rows.append({"symbol": "TVC:USGDP", "date": pd.Timestamp("1900-01-01"), "close": 1.0})   # annual noise row
    return pd.DataFrame(rows)


def _debt(eff=3.44, debt_gdp=124.4, infl=2.8):
    return {"meta": {"generated": "2026-10-25T00:00:00+00:00"},
            "countries": {"USA": {"last_actual_year": 2025, "series": {
                "debt_gdp": {"2023": 120.0, "2024": 122.3, "2025": debt_gdp}, "eff_rate": {"2025": eff},
                "interest_gdp": {"2025": 4.0}, "inflation": {"2025": infl, "2026": infl}}}}}


class TestCurves(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, frame, debt=None):
        src = os.path.join(self.tmp, "macro_history.parquet")
        frame.to_parquet(src, index=False)
        out = os.path.join(self.tmp, "curves.json")
        return K.run(debt=debt if debt is not None else _debt(), out=out, src=src,
                     holders_path=os.path.join(self.tmp, "none.json"))

    def test_bp_changes_by_bar_offset(self):
        obj = self._run(_frame())
        t = obj["markets"]["US"]["tenors"]["10Y"]
        self.assertAlmostEqual(t["y"], 4.3 + 0.01 * 299, places=3)
        self.assertAlmostEqual(t["d1w_bp"], 5.0)
        self.assertAlmostEqual(t["d1m_bp"], 21.0)
        self.assertAlmostEqual(t["d3m_bp"], 63.0)
        self.assertAlmostEqual(t["d1y_bp"], 252.0)
        self.assertFalse(t["suspect"])
        self.assertEqual(obj["markets"]["US"]["as_of"], DAYS[-1].strftime("%Y-%m-%d"))

    def test_short_series_gives_null_change(self):
        obj = self._run(_frame(days=DAYS[:100]))
        t = obj["markets"]["US"]["tenors"]["10Y"]
        self.assertIsNone(t["d1y_bp"])
        self.assertAlmostEqual(t["d3m_bp"], 63.0)

    def test_slopes_and_real_yield(self):
        obj = self._run(_frame())
        m = obj["markets"]["US"]
        self.assertAlmostEqual(m["slopes"]["s2s10"], 50.0)          # 4.3 - 3.8, same drift
        self.assertAlmostEqual(m["slopes"]["s2s30"], 100.0)
        self.assertIsNone(m["slopes"]["s5s30"])                      # no 5Y in the frame
        self.assertAlmostEqual(m["slopes"]["s2s10_d1y_bp"], 0.0)
        self.assertAlmostEqual(m["real_10y"], round(4.3 + 2.99 - 2.8, 2))
        self.assertEqual(m["infl_used"]["year"], 2026)

    def test_isolated_spike_dropped(self):
        obj = self._run(_frame(edits={("10Y", 150): 9.5}))
        self.assertEqual(obj["meta"]["spikes_dropped"], 1)
        t = obj["markets"]["US"]["tenors"]["10Y"]
        self.assertFalse(t["suspect"])
        self.assertAlmostEqual(t["d1y_bp"], 252.0)                    # window still 252 sessions
        self.assertAlmostEqual(t["y"], round(4.3 + 0.01 * 299, 3))

    def test_recent_step_is_suspect_and_withheld(self):
        # a +150bp level shift that stays, 3 bars before the end (a vendor re-point)
        edits = {("02Y", i): 3.8 + 0.01 * i + 1.5 for i in range(297, 300)}
        obj = self._run(_frame(edits=edits))
        t = obj["markets"]["US"]["tenors"]["02Y"]
        self.assertTrue(t["suspect"])
        self.assertIsNone(t["d1w_bp"])                                # the window spans the step
        self.assertIsNone(obj["markets"]["US"]["slopes"]["s2s10"])    # never a slope off a suspect leg
        self.assertEqual(len(obj["meta"]["steps"]), 1)
        two = [row[1] for row in obj["markets"]["US"]["hist"]["weekly"] if row[1] is not None]
        self.assertAlmostEqual(two[-1], round(3.8 + 0.01 * 296, 3))     # history stops before the step
        self.assertIsNone(obj["markets"]["US"]["hist"]["weekly"][-1][1])

    def test_weekly_history_last_close_of_week(self):
        obj = self._run(_frame())
        w = obj["markets"]["US"]["hist"]["weekly"]
        self.assertEqual(obj["markets"]["US"]["hist"]["cols"], ["date", "02Y", "10Y", "30Y"])
        self.assertEqual(w[-1][0], DAYS[-1].strftime("%Y-%m-%d"))
        self.assertAlmostEqual(w[-1][2], round(4.3 + 0.01 * 299, 3))
        self.assertEqual(pd.Timestamp(w[0][0]).dayofweek, 4)          # first full week dated by its Friday

    def test_wedge_and_repriced_bill(self):
        obj = self._run(_frame())
        wd = obj["wedge"]["US"]
        y10 = round(4.3 + 0.01 * 299, 3)
        self.assertAlmostEqual(wd["wedge_bp"], round((y10 - 3.44) * 100, 1))
        self.assertAlmostEqual(wd["interest_repriced_gdp"], round(124.4 * y10 / 100, 3))
        self.assertEqual(wd["interest_now_gdp"], 4.0)

    def test_cross_section_without_holders(self):
        obj = self._run(_frame())
        cs = obj["corr"]["cross_section"]
        self.assertEqual(cs["n"], 1)
        self.assertIsNone(cs["spearman_debt_vs_10y"])                 # n < 3
        self.assertIsNone(cs["spearman_foreign_vs_10y"])

    def test_by_country_correlation(self):
        # yields whose annual averages rise exactly with debt/GDP changes -> r = +1
        days = pd.bdate_range("2019-01-01", "2025-12-31")
        lv = {2019: 2.0, 2020: 2.5, 2021: 2.6, 2022: 3.6, 2023: 3.4, 2024: 3.9, 2025: 4.0}
        rows = [{"symbol": "TVC:US10Y", "date": d, "close": lv[d.year]} for d in days]
        debt = _debt()
        dg = {"2019": 100.0}
        for y in range(2020, 2026):
            dg[str(y)] = dg[str(y - 1)] + (lv[y] - lv[y - 1]) * 10        # Δdebt = 10 x Δyield
        debt["countries"]["USA"]["series"]["debt_gdp"] = dg
        obj = self._run(pd.DataFrame(rows), debt=debt)
        bc = obj["corr"]["by_country"]["US"]["10Y"]
        self.assertAlmostEqual(bc["r"], 1.0, places=6)
        self.assertEqual(bc["n"], 6)
        self.assertEqual(bc["years"], [2020, 2025])

    def test_stats_helpers(self):
        self.assertAlmostEqual(K.pearson([1, 2, 3], [2, 4, 6]), 1.0)
        self.assertIsNone(K.pearson([1, 2], [1, 2]))
        r, n = K.spearman([1, 2, 3, 4], [10, 20, 15, 40])
        self.assertEqual(n, 4)
        self.assertAlmostEqual(r, 0.8)
        self.assertEqual(K._ranks([5, 5, 1]), [2.5, 2.5, 1.0])
        x = pd.Series([1.0, 1.1, 1.2, 1.3], index=pd.bdate_range("2026-01-05", periods=4))
        v, base = K.bp_change(x, 2)
        self.assertAlmostEqual(v, 20.0)
        self.assertIsNone(K.bp_change(x, 4))
        r, n = K.spearman([1, None, 3, 4], [1, 2, None, 4])
        self.assertEqual(n, 2)
        self.assertIsNone(r)


if __name__ == "__main__":
    unittest.main()
