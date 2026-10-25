"""Offline checks for bond-coverage lane B5: FIRDS listed-child groups (pipeline/firds_bonds.py), the bond master's
company rules (pipeline/bond_master.py: listed-child correction, pre-FIRDS company kept, one line per company, no drop
to no company, zero issue size = unknown, LEI veto on name-and-size pairs, cap order) and the QA gate's loss reasons
(pipeline/bond_qa.py). No network: every input is a small synthetic file in a temp dir.

Run: python3 -m pytest -q tests/test_bond_coverage_b5.py
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import bond_master as BM  # noqa: E402
import bond_qa as QA  # noqa: E402
import firds_bonds as fb  # noqa: E402

AS_OF = "2026-10-14"
P, FIN, C, CFIN, CFIN2 = ("PARENT00000000000001", "PARFIN00000000000002", "CHILD000000000000003",
                         "CHFIN000000000000004", "CHFIN200000000000005")


class ListedChildren(unittest.TestCase):
    """GLEIF: PARENT -> {PARFIN, CHILD}; CHILD -> CHFIN; CHFIN2's ultimate parent is CHILD. CHILD is the LEI of
    another Cockpit company (KID), so it leaves PAR's group with its whole subtree."""

    def setUp(self):
        self.direct = {P: {FIN, C}, C: {CFIN}}
        self.ult = {P: {FIN, C, CFIN}, C: {CFIN2}}
        self.res = {"PAR": {"lei": P}, "KID": {"lei": C}}

    def groups(self):
        return {P: fb.build_group(P, self.direct, self.ult), C: fb.build_group(C, self.direct, self.ult)}

    def test_listed_child_and_subtree_leave_parent_group(self):
        g = self.groups()
        self.assertEqual(set(g[P]), {P, FIN, C, CFIN})                 # before: the child sits in the parent's group
        excl = fb.exclude_listed_children(g, self.res, self.direct, self.ult)
        self.assertEqual(set(g[P]), {P, FIN})
        self.assertEqual(excl, {P: {C: C, CFIN: C}})
        self.assertEqual(set(g[C]), {C, CFIN, CFIN2})                  # the child's own group is untouched

    def test_same_company_lines_keep_the_child(self):
        g = self.groups()
        excl = fb.exclude_listed_children(g, self.res, self.direct, self.ult, pairs={"PAR": {"KID"}, "KID": {"PAR"}})
        self.assertEqual(excl, {})
        self.assertEqual(set(g[P]), {P, FIN, C, CFIN})

    def test_unlisted_children_stay(self):
        g = self.groups()
        fb.exclude_listed_children(g, {"PAR": {"lei": P}}, self.direct, self.ult)
        self.assertEqual(set(g[P]), {P, FIN, C, CFIN})


def tv_cols():
    return ["sym", "name", "desc", "fam", "issuer", "kind", "ccy", "out_ccy", "price", "coupon", "maturity", "years",
            "ytw", "gs", "dur", "out", "isin", "cusip", "official", "implied", "distressed", "secured"]


def mat_of(isin):
    """one maturity per synthetic ISIN: bonds with identical terms + amount are one note since the twin merge (2026-10-19)"""
    return f"2031-01-{ord(isin[-1]) % 28 + 1:02d}"


def ibl(isin, ck, cpn=5.0, mat=None, key=None):
    mat = mat or mat_of(isin)
    return {"isin": isin, "cusip": None, "conid": abs(hash(isin)) % 10**8, "issuer_key": key or ck, "ck": ck,
            "coupon": cpn, "maturity": mat, "ccy": "EUR", "amount": None, "type": "fixed", "flags": [],
            "desc": f"{ck} {cpn}", "price": None, "entity": "known"}


def frow(isin, ck, match, cpn=5.0, mat=None, amount=500e6, child_of=None):
    mat = mat or mat_of(isin)
    r = {"isin": isin, "cusip": None, "issuer": ck, "issuer_key": "LEI" + ck, "coupon": cpn, "maturity": mat,
         "ccy": "EUR", "amount": amount, "amount_ccy": "EUR", "type": "DBFTFB", "flags": [], "desc": f"{ck} {cpn}",
         "price": None, "ck": ck, "match": match, "src": "esma"}
    if child_of:
        r["child_of"] = child_of
    return r


class CompanyRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        td = Path(cls.tmp.name)
        web, src = td / "web", td / "src"
        web.mkdir()
        src.mkdir()
        (web / "bonds.json").write_text(json.dumps({"cols": tv_cols(), "rows": []}))
        (web / "issuers.json").write_text(json.dumps({"meta": {"as_of": "2026-10-13"}, "rows": []}))
        ibkr = [ibl("XS000000000A", "PAR"),            # A: IBKR files a listed child's bond under the parent
                ibl("XS000000000B", "KID"),            # B: pre-FIRDS company = the child; FIRDS (old groups) says parent too
                ibl("XS000000000D", "AAA"),            # D: FIRDS names an unrelated company
                ibl("XS000000000E", "LINEB"),          # E: one company, two lines; IBKR uses LINEB
                ibl("XS000000000H", "AAA")]            # H: the registry's company is not a Cockpit symbol
        (src / "ibkr.json").write_text(json.dumps({"meta": {}, "rows": ibkr}))
        firds = [frow("XS000000000A", "KID", "self", child_of=["PAR"]),
                 frow("XS000000000B", "PAR", "desc"), frow("XS000000000B", "KID", "self"),
                 frow("XS000000000C", "PAR", "desc"), frow("XS000000000C", "KID", "self"),      # C: FIRDS only
                 frow("XS000000000D", "BBB", "self"),
                 frow("XS000000000E", "LINEA", "self"), frow("XS000000000E", "LINEB", "self"),
                 frow("XS000000000F", "LINEA", "self"), frow("XS000000000F", "LINEB", "self"),  # F: FIRDS only
                 frow("XS000000000G", "LINEA", "self"),                                         # G: FIRDS only, one line
                 frow("XS000000000I", "AAA", "self", amount=0.0)]                                # I: size not reported
        (src / "firds.json").write_text(json.dumps({"meta": {}, "rows": firds}))
        hk = [{"isin": "XS000000000H", "local_code": "5001", "issuer": "Ghost", "issuer_key": "HK:GHOST", "ck": "GHOST",
               "coupon": 5.0, "maturity": mat_of("XS000000000H"), "ccy": "EUR", "amount": 500e6, "amount_ccy": "EUR",
               "type": "corporate", "flags": [], "desc": "Ghost bond", "price": None}]
        (src / "hongkong.json").write_text(json.dumps({"meta": {}, "rows": hk}))
        uni = [{"symbol": s, "name": n, "region": "United States", "mcap": m, "sector_raw": "X"} for s, n, m in [
            ("PAR", "Parent Holdings", 5e10), ("KID", "Kid Corp", 1e10), ("AAA", "Alpha Co", 2e10),
            ("BBB", "Beta Co", 2e10), ("LINEA", "Line Co A", 1e10), ("LINEB", "Line Co B", 1.01e10)]]
        (td / "rotation.json").write_text(json.dumps({"rows": uni}))
        (td / "fx.json").write_text(json.dumps({"rows": [{"base": "USD", "quote": "EUR", "last": 0.86}]}))
        (td / "dup.json").write_text(json.dumps({"symbols": {"LINEA": "US"}, "split": {}}))
        (td / "eq.json").write_text(json.dumps({"ids": {}}))
        cls.trace = {}
        cls.doc, cls.conflicts = BM.build(src, web, td / "rotation.json", td / "fx.json", td / "eq.json",
                                          td / "dup.json", as_of=AS_OF, log=lambda *a: None, trace=cls.trace)
        cls.where = {k: (ck, b) for ck, c in cls.doc["companies"].items() for k, b in c["bonds"].items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def ck(self, isin):
        return self.where[isin][0]

    def by(self, isin):
        return self.where[isin][1]["ck_by"]

    def test_listed_child_correction(self):
        self.assertEqual(self.ck("XS000000000A"), "KID")
        self.assertEqual(self.by("XS000000000A"), "lei_group:listed_child")

    def test_child_bond_never_moves_to_parent(self):
        self.assertEqual(self.ck("XS000000000B"), "KID")
        self.assertEqual(self.ck("XS000000000C"), "KID")              # FIRDS only: the strongest link (self) wins

    def test_register_disagreement_keeps_pre_firds_company(self):
        self.assertEqual(self.ck("XS000000000D"), "AAA")
        self.assertEqual(self.by("XS000000000D"), "ibkr_family:firds_disagrees")
        c = [x for x in self.conflicts if x["key"] == "XS000000000D"][0]
        self.assertEqual(c["chosen"], "AAA")

    def test_one_line_per_company(self):
        self.assertEqual(self.ck("XS000000000E"), "LINEB")           # the line the pre-FIRDS sources used
        self.assertEqual(self.ck("XS000000000F"), "LINEB")           # FIRDS-only: the line holding the company's bonds
        self.assertEqual(self.ck("XS000000000G"), "LINEB")           # FIRDS names LINEA only: same company -> home line
        self.assertEqual(self.by("XS000000000G"), "lei_group:home_line")

    def test_no_drop_to_no_company(self):
        self.assertEqual(self.ck("XS000000000H"), "AAA")             # registry ck GHOST is no Cockpit symbol
        self.assertNotIn("ck_not_in_cockpit", self.doc["meta"]["dropped"])

    def test_zero_amount_is_unknown(self):
        b = self.where["XS000000000I"][1]
        self.assertIsNone(b["amount"])
        self.assertNotIn("under_usd50m", self.doc["meta"]["dropped"])

    def test_trace_and_firds_free_rules_unchanged(self):
        self.assertIsInstance(self.trace.get("dropped", []), list)
        for k in ("XS000000000A", "XS000000000B", "XS000000000D", "XS000000000E"):
            self.assertIn("ibkr", self.where[k][1]["sources"])


class Pairs(unittest.TestCase):
    def test_lei_veto_on_name_and_size_pairs(self):
        uni = {"CNQX": {"name": "Canadian Natural Resources", "region": "Canada", "mcap": 1.0e11},
               "CMX": {"name": "Canadian Imperial Bank", "region": "Canada", "mcap": 1.01e11}}
        dup = {"symbols": {"CMX": "Canada"}, "split": {}}
        self.assertIn("CNQX", BM.same_company(uni, dup)["CMX"])                     # 'Canadian', 1% apart
        leis = ({"CNQX": "L1", "CMX": "L2"}, {"L1": {"L1": "self"}, "L2": {"L2": "self"}})
        self.assertNotIn("CNQX", BM.same_company(uni, dup, leis).get("CMX", set()))
        related = ({"CNQX": "L1", "CMX": "L2"}, {"L1": {"L1": "self", "L2": "direct"}})
        self.assertIn("CNQX", BM.same_company(uni, dup, related)["CMX"])           # an ADR on a child LEI stays


class CapOrder(unittest.TestCase):
    def test_register_only_bonds_fill_last(self):
        bonds = {"cols": tv_cols(), "rows": []}
        mk = lambda isin, srcs, amt: {"isin": isin, "cusip": None, "local_code": None, "conid": None,  # noqa: E731
                                      "maturity": "2031-01-01", "ccy": "EUR", "flags": [], "desc": isin,
                                      "amount_usd": amt, "price": None, "src": srcs[-1], "sources": srcs, "alt": None}
        master = {"meta": {"as_of": AS_OF}, "companies": {"X": {"name": "X", "bonds": {
            "XS1": mk("XS1", ["firds"], 9e9), "XS2": mk("XS2", ["ibkr"], None), "XS3": mk("XS3", ["ibkr", "firds"], 1e8)}}}}
        rows, info = BM.merge_into_pack({}, bonds, "2026-10-13", master, max_bonds=2)
        self.assertEqual({b[6] for b in rows["X"]["bonds"]}, {"XS2", "XS3"})
        self.assertEqual(rows["X"]["n_all"], 3)


class QaLosses(unittest.TestCase):
    def test_reasons(self):
        slot = lambda sym, src="ibkr": [1.0, None, 0, 0, None, "EUR", sym, "d", None, None, None, None, None, src, 0]  # noqa: E731
        base = {"A": {"bonds": [slot("XS1"), slot("XS2"), slot("XS3"), slot("XS4"), slot("XS5")]}}
        rows = {"A": {"bonds": [slot("XS6")], "n_all": 3}, "B": {"bonds": [slot("XS2")]}}
        mb = lambda k, alt=None: {"isin": k, "alt": alt, "sources": ["ibkr"], "ck_by": "ibkr_family"}  # noqa: E731
        master = {"companies": {"A": {"bonds": {"XS3": mb("XS3"), "XS6": mb("XS6", ["XS4"])}},
                                "B": {"bonds": {"XS2": mb("XS2")}}}}
        trace = {"dropped": [{"ids": ["XS1"], "reason": "matured"}, {"ids": ["XS5"], "reason": "structured"}]}
        out = {x["id"]: x["reason"] for x in QA.losses(base, rows, master, trace, {}, {}, {})}
        self.assertEqual(out, {"XS1": "matured", "XS2": "moved", "XS3": "capped", "XS4": "merged_twin",
                               "XS5": "dropped:structured"})
        out = {x["id"]: x["reason"] for x in QA.losses(base, rows, master, trace, {"A": {"B"}}, {}, {})}
        self.assertEqual(out["XS2"], "dual_line")


if __name__ == "__main__":
    unittest.main()
