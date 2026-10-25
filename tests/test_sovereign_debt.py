"""Sovereign lane A — debt.py arithmetic, parsers and the guarded build. Fixtures: trimmed raw responses under
tests/fixtures/sovereign/ (read through common.cached_get in offline mode). No network."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline", "sovereign"))
import common as C  # noqa: E402
import debt as D  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "sovereign")


class _Offline(unittest.TestCase):
    """Point the raw cache at a temp copy of the fixtures, offline, with a fresh iso-map cache."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for f in os.listdir(FIX):
            shutil.copy(os.path.join(FIX, f), self.tmp)
        self._raw, C.RAW_DIR = C.RAW_DIR, self.tmp
        C.set_offline(True)
        C._MAPS = None
        C._STATUS.clear()

    def tearDown(self):
        C.RAW_DIR = self._raw
        C.set_offline(False)
        C._MAPS = None
        C._STATUS.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestArithmetic(unittest.TestCase):
    """Hand-checked row: debt 100 -> 104 %GDP, interest 3% GDP, real growth 2%, inflation 2%."""

    def setUp(self):
        # primary balance chosen so the debt identity holds: d_t = d_{t-1}(1+r)/(1+g) - pb
        #   g = 1.02*1.02 - 1 = 4.04%;  r = 3/100 * 1.0404 = 3.1212%;  100*1.031212/1.0404 = 99.1169 -> pb = -4.8831
        self.raw = {"debt_gdp": {2024: 100.0, 2025: 104.0}, "hpd_ie": {2025: 3.0},
                    "real_growth": {2025: 2.0}, "inflation": {2025: 2.0},
                    "primary_balance_gdp": {2025: -4.8831}, "gdp_usd_bn": {2024: 1000.0, 2025: 1050.0}}

    def test_nominal_growth_and_eff_rate(self):
        g = D.nominal_growth(2.0, 2.0)
        self.assertAlmostEqual(g, 4.04, places=9)
        self.assertAlmostEqual(D.eff_rate(3.0, 100.0, g), 3.1212, places=9)
        self.assertIsNone(D.eff_rate(3.0, None, g))
        self.assertIsNone(D.nominal_growth(None, 2.0))

    def test_derived_row(self):
        s, basis, yoy, la = D.derive_country(self.raw, 2025)
        self.assertEqual(la, 2025)
        self.assertAlmostEqual(s["eff_rate"]["2025"], 3.121, places=3)
        self.assertAlmostEqual(s["nominal_growth"]["2025"], 4.04, places=3)
        self.assertAlmostEqual(s["r_minus_g"]["2025"], -0.919, places=3)          # 3.1212 - 4.04
        self.assertAlmostEqual(s["debt_stab_pb"]["2025"], -0.883, places=3)       # -0.9188/1.0404 x 100
        self.assertAlmostEqual(s["fiscal_gap"]["2025"], 4.0, places=3)            # -0.8831 - (-4.8831)
        self.assertAlmostEqual(s["debt_usd_bn"]["2025"], 1092.0, places=1)        # 104% x 1050
        self.assertEqual(basis["interest_gdp"], "imf_ie")
        self.assertEqual(basis["debt_gdp"], "imf_weo")

    def test_yoy_signs(self):
        _, _, yoy, _ = D.derive_country(self.raw, 2025)
        self.assertAlmostEqual(yoy["debt_gdp_pp"], 4.0)
        self.assertAlmostEqual(yoy["debt_lcu_pct"], 8.2016, places=3)             # 1.04 x 1.0404 - 1
        self.assertAlmostEqual(yoy["debt_usd_pct"], 9.2, places=3)                # 1092 / 1000 - 1
        down = dict(self.raw, debt_gdp={2024: 104.0, 2025: 100.0})
        _, _, yoy2, _ = D.derive_country(down, 2025)
        self.assertLess(yoy2["debt_gdp_pp"], 0)
        self.assertIsNone(yoy2["interest_gdp_pp"])                                # no 2024 interest

    def test_missing_prior_year(self):
        raw = dict(self.raw, debt_gdp={2025: 104.0})
        s, _, yoy, la = D.derive_country(raw, 2025)
        self.assertEqual(la, 2025)
        self.assertNotIn("2025", s["eff_rate"])                                   # no t-1 stock -> no rate
        self.assertNotIn("2025", s["fiscal_gap"])
        self.assertIsNone(yoy["debt_gdp_pp"])

    def test_last_actual_capped_by_country_data(self):
        raw = dict(self.raw, debt_gdp={2020: 50.0, 2021: 52.0})
        _, _, _, la = D.derive_country(raw, 2025)
        self.assertEqual(la, 2021)


class TestInterestBasis(unittest.TestCase):
    def test_ie_wins_then_level_splice(self):
        ie = {2023: 1.5, 2024: 1.5}
        pb, ob = {2024: -1.0, 2025: -0.9}, {2024: -1.2, 2025: -1.15}             # derived 0.20 -> 0.25
        out, basis = D.interest_series(ie, pb, ob)
        self.assertEqual(basis[2024], "imf_ie")
        self.assertAlmostEqual(out[2025], 1.55)                                   # 1.5 + (0.25 - 0.20)
        self.assertEqual(basis[2025], "derived_pb_minus_ob")

    def test_net_interest_receiver_not_spliced(self):
        ie = {2024: 0.19}
        pb, ob = {2024: -6.98, 2025: -5.29}, {2024: -5.8, 2025: -4.5}              # derived -1.18 -> -0.79
        out, basis = D.interest_series(ie, pb, ob)
        self.assertNotIn(2025, out)                                               # income swing, not the bill

    def test_eurostat_preferred_over_derived(self):
        ie = {2024: 1.06}
        out, basis = D.interest_series(ie, {2024: 0.5, 2025: 0.9}, {2024: 0.0, 2025: 0.0},
                                       estat={2024: 1.0, 2025: 1.1})
        self.assertAlmostEqual(out[2025], 1.16)
        self.assertEqual(basis[2025], "eurostat_d41")

    def test_no_ie_raw_derived_and_wb(self):
        out, basis = D.interest_series({}, {2025: 1.0}, {2025: -1.5})
        self.assertAlmostEqual(out[2025], 2.5)
        self.assertEqual(basis[2025], "derived_pb_minus_ob")
        out, basis = D.interest_series({}, {}, {}, wb_rev_pct={2024: 10.0}, revenue={2024: 30.0})
        self.assertAlmostEqual(out[2024], 3.0)
        self.assertEqual(basis[2024], "wb")


class TestParsersAndBuild(_Offline):
    def _got(self):
        return D.fetch_all()                                                      # offline -> fixtures

    def test_vintage_rule(self):
        got = self._got()
        imf_debt = D.parse_imf(got["imf"]["GGXWDG_NGDP"], "GGXWDG_NGDP")
        self.assertEqual(D.vintage_last_actual(imf_debt), (2025, 2026))

    def test_build_from_fixtures(self):
        obj = D.build(self._got(), prev=None)
        cs = obj["countries"]
        self.assertNotIn("WEOWORLD", cs)                                          # aggregates dropped
        for iso in ("USA", "JPN", "ITA"):
            self.assertIn(iso, cs)
            self.assertEqual(cs[iso]["last_actual_year"], 2025)
        self.assertEqual(cs["USA"]["iso2"], "US")
        self.assertTrue(cs["USA"]["core"])
        self.assertEqual(cs["ITA"]["region"], "Europe")
        # US eff rate in the brief's sanity band; Italy ~3%
        self.assertTrue(3.0 < cs["USA"]["series"]["eff_rate"]["2025"] < 4.0)
        self.assertTrue(2.0 < cs["ITA"]["series"]["eff_rate"]["2025"] < 4.0)
        self.assertEqual(cs["ITA"]["basis"]["interest_gdp"], "eurostat_d41")
        # US block from FiscalData + SOMA fixtures
        us = cs["USA"]["us"]
        self.assertAlmostEqual(us["total"], 40444.3, places=1)
        self.assertAlmostEqual(us["total"], us["held_public"] + us["intragov"], delta=0.2)
        self.assertEqual(us["interest_fytd_fy"], 2026)
        self.assertTrue(900 < us["interest_fytd"] < 1300)
        self.assertGreater(us["interest_fytd"], us["interest_fytd_prior"])
        self.assertEqual(len(us["interest_monthly"][0]), 3)                       # [month, public, intragov]
        self.assertTrue(0 < us["mspd"]["bills_share_pct"] < 40)
        self.assertGreater(us["soma"]["treasuries_usd_bn"], 1000)
        self.assertIn("total_marketable", us["avg_rate"])
        # Eurostat structure (Italy) and BIS securities
        st = cs["ITA"]["structure"]
        self.assertAlmostEqual(sum(v for v in st["maturity_share_pct"].values() if v), 100.0, delta=0.5)
        self.assertIsNotNone(st["apparent_cost"])
        self.assertLess(st["fx_share_pct"], 5)
        self.assertGreater(cs["USA"]["securities_usd_bn"], 20000)
        self.assertEqual(cs["USA"]["securities"]["valuation"], "nominal")
        # world totals = sum over countries with data
        tot = sum(c["series"]["debt_usd_bn"].get("2025", 0) for c in cs.values())
        self.assertAlmostEqual(obj["world"]["total_debt_usd_bn"], tot, delta=1)
        self.assertEqual(obj["meta"]["failed"], [])
        self.assertEqual(obj["meta"]["last_actual_year"], 2025)
        for k in ("generated", "as_of", "sources", "notes"):
            self.assertIn(k, obj["meta"])
        self.assertTrue(all("licence" in s for s in obj["meta"]["sources"]))

    def test_failed_source_keeps_last_good_fields(self):
        prev = D.build(self._got(), prev=None)
        got = self._got()
        got["bis"] = RuntimeError("boom")
        got["fiscaldata"] = RuntimeError("down")
        obj = D.build(got, prev=prev)
        self.assertIn("bis", obj["meta"]["failed"])
        self.assertIn("fiscaldata", obj["meta"]["failed"])
        self.assertEqual(obj["countries"]["USA"]["securities_usd_bn"], prev["countries"]["USA"]["securities_usd_bn"])
        self.assertEqual(obj["countries"]["USA"]["us"]["total"], prev["countries"]["USA"]["us"]["total"])
        self.assertTrue(any("BIS" in n for n in obj["meta"]["notes"]))

    def test_imf_down_without_last_good_raises(self):
        got = self._got()
        got["imf"] = RuntimeError("down")
        with self.assertRaises(RuntimeError):
            D.build(got, prev=None)


class TestCachedGet(_Offline):
    def test_offline_reads_newest_and_fails_cleanly(self):
        j = C.cached_get("http://example.invalid/x", "imf_ie")
        self.assertIn("values", j)
        self.assertEqual(C.source_status()["imf_ie"]["status"], "offline")
        with self.assertRaises(FileNotFoundError):
            C.cached_get("http://example.invalid/y", "never_cached")
        self.assertEqual(C.source_status()["never_cached"]["status"], "failed")

    def test_network_error_falls_back_to_cache(self):
        C.set_offline(False)
        os.rename(os.path.join(self.tmp, "imf_ie_2026-10-25.json"), os.path.join(self.tmp, "imf_ie_2020-01-01.json"))
        orig = C.http_get
        C.http_get = lambda url, **k: (_ for _ in ()).throw(OSError("no network in tests"))
        try:
            j = C.cached_get("http://example.invalid/x", "imf_ie", ttl_days=1)     # stale cache -> network -> fails
            self.assertIn("values", j)
            self.assertEqual(C.source_status()["imf_ie"]["status"], "fallback")
        finally:
            C.http_get = orig


if __name__ == "__main__":
    unittest.main()
