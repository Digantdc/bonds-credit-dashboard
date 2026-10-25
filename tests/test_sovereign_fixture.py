"""Sovereign UI fixtures (pipeline/sovereign/fixture.py): shape per the data contract, sane numbers, never the live dir."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "pipeline" / "sovereign" / "fixture.py"


def load():
    spec = importlib.util.spec_from_file_location("sov_fixture", SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FixtureShape(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.files = load().build_all(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_files_and_meta(self):
        for name in ("debt.json", "curves.json", "holders.json", "bilateral.json"):
            self.assertTrue((Path(self.tmp.name) / name).exists(), name)
            m = self.files[name]["meta"]
            for k in ("generated", "as_of", "sources", "notes"):
                self.assertIn(k, m)
            self.assertTrue(all({"name", "url", "retrieved", "licence"} <= set(s) for s in m["sources"]))

    def test_debt_contract(self):
        c = self.files["debt.json"]["countries"]
        self.assertEqual(len(c), 38)
        for iso in ("USA", "JPN", "ITA", "DEU", "GBR", "IND", "CHN", "BRA"):
            self.assertIn(iso, c)
        us = c["USA"]
        for k in ("gdp_usd_bn", "debt_gdp", "debt_usd_bn", "interest_gdp", "interest_rev_pct", "eff_rate", "r_minus_g", "debt_stab_pb", "fiscal_gap"):
            self.assertIn(k, us["series"])
        self.assertAlmostEqual(us["us"]["total"], 40440.0, delta=50)
        self.assertEqual(sum(1 for v in c.values() if v["core"]), 22)
        # eff_rate_t = interest_t / debt_{t-1} × (1 + g_t)
        s, y = us["series"], "2025"
        eff = s["interest_gdp"][y] / s["debt_gdp"]["2024"] * (1 + s["nominal_growth"][y] / 100) * 100
        self.assertAlmostEqual(eff, s["eff_rate"][y], places=1)
        self.assertAlmostEqual(s["fiscal_gap"][y], s["debt_stab_pb"][y] - s["primary_balance_gdp"][y], places=1)

    def test_holders_and_bilateral(self):
        h = self.files["holders.json"]
        for iso, row in h["countries"].items():
            p = row["pct"]
            self.assertAlmostEqual(p["domestic"] + p["foreign"], 100, delta=0.5, msg=iso)
        tic = {x["iso3"]: x["usd_bn"] for x in h["us"]["tic"]["holders"]}
        self.assertAlmostEqual(tic["JPN"], 1190, delta=1)
        self.assertAlmostEqual(tic["CHN"], 700, delta=1)
        b = self.files["bilateral.json"]
        self.assertTrue(all({"holder", "issuer", "usd_bn", "period", "source", "instrument", "sector"} <= set(e) for e in b["edges"]))
        self.assertLessEqual(len(b["holders_of"]["USA"]), 15)

    def test_curves(self):
        cv = self.files["curves.json"]
        self.assertEqual(len(cv["markets"]), 22)
        us = cv["markets"]["US"]
        self.assertGreaterEqual(len(us["hist"]["weekly"]), 520)          # ≥ 10 years weekly
        self.assertIn("10Y", us["tenors"])
        self.assertIn("wedge_bp", cv["wedge"]["US"])

    def test_refuses_live_dir(self):
        r = subprocess.run([sys.executable, str(SRC), "--out", str(ROOT / "web" / "data" / "sovereign")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
