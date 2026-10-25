"""Offline checks for bond-coverage lane S1: the staged-source promotion gate (pipeline/bond_promote.py), the FIRDS
`--staged` mode + ESMA delta reset (pipeline/firds_bonds.py) and apac_bonds.py --out-dir. No network: the QA run, the
live-pack fetch and the phone push are replaced by stubs; every file lives in a temp dir.

Run: python3 -m pytest -q tests/test_bond_promote.py
"""
import json
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import bond_promote as P  # noqa: E402
import firds_bonds as fb  # noqa: E402
import apac_bonds as ab  # noqa: E402


def src_doc(n, cks=5, gen="2026-10-15T10:00:00Z", ids=True):
    return {"meta": {"generated": gen, "n": n},
            "rows": [{"isin": f"XS{k:010d}" if ids else None, "ck": f"C{k % cks}"} for k in range(n)]}


def rep(n_bonds=1000, rows=100, lost=(), errors=0, error_rows=()):
    lost = list(lost)
    return {"master": {"n_bonds": n_bonds, "n_companies": 50, "n_priced": 0, "dropped": {}, "n_conflicts": 0},
            "rows": {"before": 100, "after": rows},
            "losses": {"n": len(lost), "companies": len({x["ck"] for x in lost}), "rows": lost,
                       "by_reason": {}, "unexplained": sum(1 for x in lost if x["reason"] not in P.QA.EXPLAINED)},
            "attribution": {"firds_bonds": 0, "errors": errors, "error_rows": list(error_rows), "overrides": 0},
            "coverage": {}, "spots": {}}


class Base(unittest.TestCase):
    """bond_promote's paths pointed at a temp tree: data/{bond_sources,bond_sources_staged,bond_sources_prev}, state."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        t = Path(self.td.name)
        self.t = t
        self.saved = {k: getattr(P, k) for k in ("DATA", "LIVE", "STAGED", "PREV", "STATE_DIR", "LEDGER", "STATE_F",
                                                 "JOURNAL", "BASE_F", "LOG_F", "WEB_PUBLIC", "qa_run", "alert",
                                                 "fetch_live")}
        P.DATA = t / "data"
        P.LIVE = P.DATA / "bond_sources"
        P.STAGED = P.DATA / "bond_sources_staged"
        P.PREV = P.DATA / "bond_sources_prev"
        P.STATE_DIR = t / "state"
        P.LEDGER = P.STATE_DIR / "promote_log.jsonl"
        P.STATE_F = P.STATE_DIR / "promote_state.json"
        P.JOURNAL = P.STATE_DIR / "promote_journal.json"
        P.BASE_F = P.STATE_DIR / "live_baseline.json"
        P.LOG_F = t / "logs" / "bond_promote.log"
        P.WEB_PUBLIC = t / "web_public.json"
        for d in (P.LIVE, P.STAGED, P.STATE_DIR):
            d.mkdir(parents=True)
        self.base = t / "live_pack.json"
        self.base.write_text(json.dumps({"rows": {"AAA": {"bonds": []}}}))
        self.alerts = []
        P.alert = lambda title, msg, key: self.alerts.append((title, msg, key)) or True
        P.fetch_live = lambda *a, **k: (self.base, {"src": "live", "md5": "abc", "rows": 1, "web_public_equal": True})
        self.qa_calls = []

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(P, k, v)
        self.td.cleanup()

    def put(self, path, doc, age=None):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc))
        if age:
            t = time.time() - age
            os.utime(path, (t, t))
        return path

    def stub_qa(self, by_extra):
        """qa_run stub: control (no extra) -> rep(); a candidate -> by_extra[tuple of extra file names]."""
        def qa(baseline, extra=(), lei_dir=None, src_dir=None):
            names = tuple(sorted(Path(x).name for x in extra))
            self.qa_calls.append((names, lei_dir))
            return by_extra.get(names, rep()) if names else rep()
        P.qa_run = qa


class SourcesMatchMaster(unittest.TestCase):
    def test_sources_are_the_files_bond_master_reads(self):
        txt = (HERE.parent / "pipeline" / "bond_master.py").read_text()
        m = re.search(r'for fname in \[([^\]]+)\]:', txt)
        self.assertIsNotNone(m)
        self.assertEqual(tuple(re.findall(r'"([a-z_]+)"', m.group(1))), P.SOURCES)


class Discover(Base):
    def test_units_group_ibkr_and_firds_companions(self):
        self.put(P.STAGED / "ibkr.json", src_doc(10))
        self.put(P.STAGED / "ibkr_giants.json", src_doc(10))
        self.put(P.STAGED / "firds.json", src_doc(10))
        for f in P.COMPANIONS["firds"]:
            self.put(P.STAGED / "lei" / f, {"x": 1})
        self.put(P.STAGED / "korea.json", src_doc(3))
        units, notes = P.discover()
        self.assertEqual(sorted(units), ["firds", "ibkr"])
        self.assertEqual(sorted(m["name"] for m in units["ibkr"]), ["ibkr.json", "ibkr_giants.json"])
        lei = [m for m in units["firds"] if m["kind"] == "lei"]
        self.assertEqual(len(lei), 3)
        self.assertEqual(lei[0]["live"].parent, P.DATA)              # resolve outputs go to data/, not bond_sources/
        self.assertTrue(any("korea.json" in n for n in notes))


class Sanity(Base):
    def unit(self, name, doc, live_doc=None):
        self.put(P.STAGED / name, doc)
        if live_doc is not None:
            self.put(P.LIVE / name, live_doc)
        units, _ = P.discover()
        return units[P.UNIT_OF.get(name[:-5], name[:-5])]

    def test_ok(self):
        self.assertEqual(P.sanity("taiwan", self.unit("taiwan.json", src_doc(100), src_doc(95))), [])

    def test_row_collapse_fails(self):
        probs = P.sanity("taiwan", self.unit("taiwan.json", src_doc(50), src_doc(100)))
        self.assertTrue(any("rows vs" in p for p in probs))

    def test_company_collapse_and_ids_fail(self):
        probs = P.sanity("india", self.unit("india.json", src_doc(100, cks=2, ids=False), src_doc(100, cks=10)))
        self.assertTrue(any("companies" in p for p in probs))
        self.assertTrue(any("id" in p for p in probs))

    def test_older_than_live_fails(self):
        probs = P.sanity("china", self.unit("china.json", src_doc(100, gen="2026-10-01T10:00:00"),
                                            src_doc(100, gen="2026-10-14T20:21:32")))
        self.assertTrue(any("older" in p for p in probs))

    def test_not_json_and_empty(self):
        (P.STAGED / "japan.json").write_text("{broken")
        units, _ = P.discover()
        self.assertTrue(any("not readable" in p for p in P.sanity("japan", units["japan"])))
        self.assertTrue(any("0 rows" in p for p in P.sanity("singapore", self.unit("singapore.json",
                                                                                   {"meta": {}, "rows": []}))))

    def test_incomplete_resolve_set_fails(self):
        self.put(P.STAGED / "firds.json", src_doc(10))
        self.put(P.STAGED / "lei" / "company_lei.json", {"A": {"lei": "X"}})
        units, _ = P.discover()
        self.assertTrue(any("incomplete" in p for p in P.sanity("firds", units["firds"])))


class Verdict(unittest.TestCase):
    def test_only_losses_the_control_lacks_count(self):
        old = {"ck": "A", "id": "1", "reason": "dropped:missing"}
        new = {"ck": "B", "id": "2", "reason": "moved"}
        ok = {"ck": "C", "id": "3", "reason": "matured"}
        v = P.verdict(rep(lost=[old, new, ok]), rep(lost=[old]))
        self.assertFalse(v["pass"])
        self.assertEqual(v["new_unexplained"], [new])
        self.assertTrue(P.verdict(rep(lost=[old, ok]), rep(lost=[old]))["pass"])

    def test_attribution_errors_and_shrink(self):
        e = {"ck": "A", "isin": "X", "error": "listed_parent"}
        self.assertFalse(P.verdict(rep(errors=1, error_rows=[e]), rep())["pass"])
        self.assertTrue(P.verdict(rep(errors=1, error_rows=[e]), rep(errors=1, error_rows=[e]))["pass"])
        self.assertFalse(P.verdict(rep(n_bonds=900), rep(n_bonds=1000))["pass"])
        self.assertFalse(P.verdict(rep(rows=90), rep(rows=100))["pass"])
        self.assertTrue(P.verdict(rep(n_bonds=990), rep(n_bonds=1000))["pass"])


class RunFlow(Base):
    def test_pass_promotes_atomically_and_keeps_previous(self):
        self.put(P.LIVE / "taiwan.json", src_doc(100, gen="2026-10-14T10:00:00"))
        self.put(P.STAGED / "taiwan.json", src_doc(101))
        self.stub_qa({})
        rc = P.run(settle_s=0)
        self.assertEqual(rc, 0)
        self.assertFalse((P.STAGED / "taiwan.json").exists())
        self.assertEqual(len(json.loads((P.LIVE / "taiwan.json").read_text())["rows"]), 101)
        self.assertEqual(len(json.loads((P.PREV / "taiwan.json").read_text())["rows"]), 100)
        led = [json.loads(x) for x in P.LEDGER.read_text().splitlines()]
        self.assertEqual(led[-1]["unit"], "taiwan")
        self.assertTrue(led[-1]["promoted"])
        self.assertEqual(self.alerts, [])
        self.assertFalse(P.JOURNAL.exists())

    def test_fail_stays_staged_reports_and_alerts_once(self):
        self.put(P.LIVE / "firds.json", src_doc(100, gen="2026-10-14T10:00:00Z"))
        self.put(P.STAGED / "firds.json", src_doc(100))
        bad = rep(lost=[{"ck": "SUN", "id": "XS1", "reason": "moved", "to": "ET", "desc": "5% 2030"}])
        self.stub_qa({("firds.json",): bad})
        self.assertEqual(P.run(settle_s=0), 1)
        self.assertTrue((P.STAGED / "firds.json").exists())
        self.assertEqual(len(json.loads((P.LIVE / "firds.json").read_text())["rows"]), 100)
        reps = list(P.STATE_DIR.glob("promote_report_*.md"))
        self.assertEqual(len(reps), 1)
        txt = reps[0].read_text()
        self.assertIn("HELD", txt)
        self.assertIn("SUN", txt)
        self.assertEqual(len(self.alerts), 1)
        P.run(settle_s=0)                                   # same candidate again: no second push
        self.assertEqual(len(self.alerts), 1)

    def test_firds_unit_moves_resolve_outputs_and_uses_staged_lei_dir(self):
        self.put(P.LIVE / "firds.json", src_doc(100, gen="2026-10-14T10:00:00Z"))
        self.put(P.DATA / "company_lei.json", {"A": {"lei": "OLD"}})
        self.put(P.DATA / "group_leis.json", {"OLD": {}})
        self.put(P.STAGED / "firds.json", src_doc(100))
        self.put(P.STAGED / "lei" / "company_lei.json", {"A": {"lei": "NEW"}})
        self.put(P.STAGED / "lei" / "group_leis.json", {"NEW": {}})
        self.put(P.STAGED / "lei" / "group_listed_children.json", {"groups": {}})
        self.stub_qa({})
        self.assertEqual(P.run(settle_s=0), 0)
        cand = [c for c in self.qa_calls if c[0]]
        self.assertEqual(cand[0][1], P.STAGED / "lei")
        self.assertEqual(json.loads((P.DATA / "company_lei.json").read_text())["A"]["lei"], "NEW")
        self.assertTrue((P.DATA / "group_listed_children.json").exists())
        self.assertEqual(json.loads((P.PREV / "lei" / "company_lei.json").read_text())["A"]["lei"], "OLD")
        self.assertEqual(P.rollback("firds"), ["firds.json", "lei/company_lei.json", "lei/group_leis.json"])
        self.assertEqual(json.loads((P.DATA / "company_lei.json").read_text())["A"]["lei"], "OLD")
        self.assertEqual(len(json.loads((P.LIVE / "firds.json").read_text())["rows"]), 100)

    def test_writer_lock_and_settle_skip(self):
        self.put(P.STAGED / "china.json", src_doc(10))
        (P.STAGED / ".lock_apac").write_text(str(os.getpid()))
        self.stub_qa({})
        P.run(settle_s=0)
        self.assertTrue((P.STAGED / "china.json").exists())
        self.assertEqual([c for c in self.qa_calls if c[0]], [])
        (P.STAGED / ".lock_apac").write_text("999999999")      # dead pid: lock ignored
        P.run(settle_s=3600)                                    # but the file is fresh: still waits
        self.assertTrue((P.STAGED / "china.json").exists())
        P.run(settle_s=0)
        self.assertFalse((P.STAGED / "china.json").exists())

    def test_writer_temp_file_means_mid_write(self):
        self.put(P.STAGED / "ibkr.json", src_doc(10))
        (P.STAGED / "ibkr_giants.json.tmp4242").write_text("{")        # the other unit member is still being written
        self.stub_qa({})
        P.run(settle_s=0)
        self.assertTrue((P.STAGED / "ibkr.json").exists())
        self.assertIn("mid-write", json.loads(P.STATE_F.read_text())["last_run"]["results"]["ibkr"])
        (P.STAGED / "ibkr_giants.json.tmp4242").unlink()
        P.run(settle_s=0)
        self.assertFalse((P.STAGED / "ibkr.json").exists())

    def test_no_live_pack_promotes_nothing(self):
        def boom(*a, **k):
            raise OSError("offline")
        P.fetch_live = boom
        self.put(P.STAGED / "india.json", src_doc(10))
        self.stub_qa({})
        self.assertEqual(P.run(settle_s=0), 0)
        self.assertTrue((P.STAGED / "india.json").exists())
        self.assertEqual(self.qa_calls, [])
        st = json.loads(P.STATE_F.read_text())
        self.assertEqual(st["baseline_failures"], 1)

    def test_dry_run_moves_nothing(self):
        self.put(P.STAGED / "hongkong.json", src_doc(10))
        self.stub_qa({})
        self.assertEqual(P.run(dry_run=True, settle_s=0), 0)
        self.assertTrue((P.STAGED / "hongkong.json").exists())
        self.assertFalse(P.LEDGER.exists())

    def test_interrupted_promotion_rolls_forward(self):
        a = self.put(P.STAGED / "japan.json", src_doc(5))
        P.JOURNAL.write_text(json.dumps({"unit": "japan", "moves": [{"src": str(a), "dst": str(P.LIVE / "japan.json"),
                                                                       "name": "japan.json"}]}))
        self.assertIn("rolled forward", P.roll_forward())
        self.assertTrue((P.LIVE / "japan.json").exists())
        self.assertFalse(P.JOURNAL.exists())


class FirdsStaged(unittest.TestCase):
    def setUp(self):
        self.saved = (fb.COMPANY_LEI_F, fb.GROUP_F, fb.OUT_F, fb.QA_F)

    def tearDown(self):
        fb.COMPANY_LEI_F, fb.GROUP_F, fb.OUT_F, fb.QA_F = self.saved

    def test_use_staged_redirects_every_output(self):
        fb.use_staged()
        st = fb.DATA / "bond_sources_staged"
        self.assertEqual(fb.OUT_F, st / "firds.json")
        self.assertEqual(fb.COMPANY_LEI_F, st / "lei" / "company_lei.json")
        self.assertEqual(fb.listed_children_file(), st / "lei" / "group_listed_children.json")
        self.assertNotEqual(fb.QA_F.name, "B3_firds_qa.json")

    def test_run_staged_defaults_to_cached_names(self):
        seen = {}
        orig = fb.cmd_run
        fb.cmd_run = lambda a: seen.update(budget=a.name_budget, out=fb.OUT_F)
        try:
            fb.main(["run", "--staged"])
        finally:
            fb.cmd_run = orig
        self.assertEqual(seen["budget"], 0)
        self.assertEqual(seen["out"].parent.name, "bond_sources_staged")

    def test_new_full_resets_deltas_on_or_after_it(self):
        m = {"sets": {
            "esma_dltins_20261014": {"kind": "esma_delta", "date": "20261014", "parsed": "x", "files": {"a": {}}},
            "esma_dltins_20261017": {"kind": "esma_delta", "date": "20261017", "parsed": "x", "deleted": "y",
                                     "files": {"b": {}}},
            "esma_dltins_20261018": {"kind": "esma_delta", "date": "20261018", "parsed": "x", "files": {"c": {}}},
            "fca_fulins_d_20261017": {"kind": "fca_full", "date": "20261017", "parsed": "x"}}}
        out = fb.reset_deltas(m, "20261017")
        self.assertEqual(out, ["esma_dltins_20261017", "esma_dltins_20261018"])
        s = m["sets"]
        self.assertEqual(s["esma_dltins_20261014"]["parsed"], "x")                  # older than the full: stays
        self.assertIsNone(s["esma_dltins_20261017"]["parsed"])                      # zips gone: re-download
        self.assertEqual(s["esma_dltins_20261017"]["files"], {})
        self.assertIsNone(s["esma_dltins_20261018"]["parsed"])                      # zips kept: re-parse only
        self.assertEqual(s["esma_dltins_20261018"]["files"], {"c": {}})


class ApacOutDir(unittest.TestCase):
    def test_out_dir_reaches_every_market(self):
        seen = []
        orig = dict(ab.MARKETS)
        ab.MARKETS.clear()
        ab.MARKETS.update({"taiwan": lambda http, offline, as_of, out_dir: seen.append(("taiwan", out_dir)),
                           "china": lambda http, offline, as_of, out_dir: seen.append(("china", out_dir))})
        try:
            with tempfile.TemporaryDirectory() as td:
                self.assertEqual(ab.main(["taiwan", "china", "--offline", "--out-dir", td]), 0)
                self.assertEqual(seen, [("taiwan", Path(td)), ("china", Path(td))])
                seen.clear()
                ab.main(["taiwan", "--offline"])
                self.assertEqual(seen, [("taiwan", ab.OUT_DIR)])
        finally:
            ab.MARKETS.clear()
            ab.MARKETS.update(orig)


if __name__ == "__main__":
    unittest.main()
