"""Collapsed-pull guard (2026-10-24): a FINRA scanner pull far below its totalCount or the last good raw is not saved;
build.fetch falls back to the last good raw and leaves state/pull_degraded.json for run_status / the brief (offline, no network)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import build  # noqa: E402

T0 = 1761177600   # 2026-10-23 00:00 UTC


def rows(n):
    return [{"name": f"AB{i:05d}", "tv_symbol": f"FINRA:AB{i:05d}", "time": T0, "isin": f"US{i:010d}"} for i in range(n)]


def write_raw(d, day, n, eu=0):
    p = d / f"finra_{day}.json"
    p.write_text(json.dumps({"bonds": rows(n), "stocks": {}, "treasury": [], "etfs": {}, "eu_bonds": rows(eu)}))
    return p


class PullShortfall(unittest.TestCase):
    def test_capped_pull_is_short_of_the_scanner_total(self):
        self.assertIn("10 of 13765", build.pull_shortfall(10, 13765, 15853))

    def test_full_pull_passes(self):
        self.assertIsNone(build.pull_shortfall(15800, 15853, 15700))

    def test_short_of_the_last_good_raw_when_total_is_missing(self):
        self.assertIn("vs 22000", build.pull_shortfall(15000, 0, 22000))

    def test_nothing_to_compare_passes(self):
        self.assertIsNone(build.pull_shortfall(10, 0, 0))


class GuardedFetch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raw = Path(self.tmp.name) / "raw"
        self.raw.mkdir()
        self.flag = Path(self.tmp.name) / "pull_degraded.json"
        for p in (mock.patch.object(build.C, "RAW", self.raw), mock.patch.object(build, "DEGRADED_FLAG", self.flag)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_last_good_raw_skips_newer_collapsed_raws(self):
        write_raw(self.raw, "2026-10-21", 1000)
        write_raw(self.raw, "2026-10-22", 10)
        write_raw(self.raw, "2026-10-23", 10)
        path, raw = build.last_good_raw()
        self.assertEqual(path.name, "finra_2026-10-21.json")
        self.assertEqual(len(raw["bonds"]), 1000)
        write_raw(self.raw, "2026-10-24", 990)              # a normal day-to-day wobble still counts as good
        self.assertEqual(build.last_good_raw()[0].name, "finra_2026-10-24.json")

    def test_last_good_raw_empty_dir(self):
        self.assertEqual(build.last_good_raw(), (None, None))

    def test_offline_reads_the_last_good_raw(self):
        write_raw(self.raw, "2026-10-21", 1000)
        write_raw(self.raw, "2026-10-23", 10)
        self.assertEqual(len(build.fetch(offline=True)["bonds"]), 1000)

    def test_collapsed_pull_falls_back_and_flags(self):
        good = write_raw(self.raw, "2026-10-21", 1000)
        with mock.patch.object(build.TV, "fetch_bonds", return_value=(rows(10), 13765)), \
                mock.patch.object(build.TV, "fetch_stocks", side_effect=AssertionError("must not continue the pull")):
            raw = build.fetch(offline=False)
        self.assertEqual(len(raw["bonds"]), 1000)
        self.assertEqual(sorted(p.name for p in self.raw.iterdir()), [good.name])   # nothing written, nothing pruned
        flag = json.loads(self.flag.read_text())
        self.assertEqual(flag["fallback_raw"], good.name)
        self.assertEqual((flag["rows"], flag["total"]), (10, 13765))
        self.assertIn("10 of 13765", flag["warn"])
        self.assertEqual(build.degraded_flag()["fallback_raw"], good.name)

    def test_collapsed_pull_with_no_good_raw_fails_the_build(self):
        with mock.patch.object(build.TV, "fetch_bonds", return_value=(rows(10), 13765)):
            with self.assertRaises(SystemExit):
                build.fetch(offline=False)
        self.assertEqual(list(self.raw.iterdir()), [])

    def test_full_pull_saves_the_raw_and_clears_the_flag(self):
        write_raw(self.raw, "2026-10-21", 1000, eu=50)
        self.flag.write_text(json.dumps({"since": "2026-10-24", "warn": "x", "fallback_raw": "finra_2026-10-21.json"}))
        with mock.patch.object(build.TV, "fetch_bonds", return_value=(rows(995), 1000)), \
                mock.patch.object(build.TV, "fetch_stocks", return_value={}), \
                mock.patch.object(build.TV, "fetch_treasury", return_value=[]), \
                mock.patch.object(build.TV, "fetch_symbols", return_value={}), \
                mock.patch.object(build.TV, "fetch_curves", return_value={}), \
                mock.patch.object(build.TV, "fetch_fx", return_value={"USD": 1.0}), \
                mock.patch.object(build.eu_bonds, "fetch_eu_bonds", return_value=[]), \
                mock.patch("builtins.print") as out:
            raw = build.fetch(offline=False)
        self.assertEqual(len(raw["bonds"]), 995)
        self.assertFalse(self.flag.exists())
        self.assertEqual(len(list(self.raw.glob("finra_*.json"))), 2)
        printed = " ".join(str(c.args[0]) for c in out.call_args_list if c.args)
        self.assertIn("WARN european bonds collapsed: 0 vs 50", printed)   # the EU leg is flagged, not replaced
        self.assertIsNone(build.degraded_flag())


if __name__ == "__main__":
    unittest.main()
