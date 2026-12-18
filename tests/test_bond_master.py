"""Offline checks for pipeline/bond_master.py and the company-pack merge (bond-coverage lane B4). No network: every
input is a small synthetic file written to a temp dir (shapes copied from the real feeds of 2026-10-14).

Run: python3 -m pytest -q tests/test_bond_master.py
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import bond_master as BM  # noqa: E402

AS_OF = "2026-10-14"
COLS = ["sym", "name", "desc", "fam", "issuer", "kind", "ccy", "out_ccy", "price", "coupon", "maturity", "years", "ytw",
        "gs", "dur", "out", "isin", "cusip", "official", "implied", "distressed", "secured"]


def tv_row(sym, fam, isin, cpn, mat, years, ytw, price, out, cusip=None, ccy="USD"):
    v = {"sym": sym, "name": sym, "desc": f"Co {cpn}% {mat}", "fam": fam, "issuer": fam, "kind": "corporate", "ccy": ccy,
         "out_ccy": out, "price": price, "coupon": cpn, "maturity": mat, "years": years, "ytw": ytw, "gs": 300.0,
         "dur": 3.0, "out": out, "isin": isin, "cusip": cusip, "official": 600, "implied": 590, "distressed": False,
         "secured": False}
    return [v[c] for c in COLS]


def ib(isin, ck, cpn, mat, flags=(), twin=None, cusip=None, key=None, price=None, ccy="USD", entity=None):
    r = {"isin": isin, "cusip": cusip, "conid": abs(hash(isin)) % 10**8, "issuer_key": key or ck, "ck": ck, "coupon": cpn,
         "maturity": mat, "ccy": ccy, "amount": None, "type": "fixed", "flags": list(flags), "desc": f"{ck} {cpn} {mat}",
         "price": price}
    if twin:
        r["twin"] = twin
    if entity:
        r["entity"] = entity
    return r


def reg(isin, ck, cpn, mat, amount, ccy, local=None, flags=(), typ="corporate", cfi=None):
    r = {"isin": isin, "local_code": local, "issuer": ck, "issuer_key": "X:" + ck, "ck": ck, "coupon": cpn,
         "maturity": mat, "ccy": ccy, "amount": amount, "amount_ccy": ccy, "type": typ, "flags": list(flags),
         "desc": f"{ck} bond", "price": None}
    if cfi:
        r["cfi"] = cfi
    return r


class Fixture:
    """A temp tree: web/data (TradingView feeds), bond_sources/, cockpit universe, fx, dup_lines, equity ids."""

    def __init__(self, td: Path, giants=True):
        self.td = td
        self.web = td / "web"
        self.src = td / "src"
        self.web.mkdir()
        self.src.mkdir()
        bonds = [tv_row("FINRA:CRWV1", "CRWV", "US21873SAD09", 1.75, "2031-12-01", 5.1, None, 92.5, 2.6e9),
                 tv_row("FINRA:TSM1", "TSM", "US872898AA01", 2.5, "2031-04-23", 6.5, 4.2, 90.0, 1e9),
                 tv_row("FINRA:F1", "F", "US345370CA64", 7.45, "2031-07-16", 4.8, 5.9, 106.0, 1e9),
                 tv_row("FINRA:F2", "F", "US345370CQ17", 4.75, "2043-01-15", 16.3, 6.4, 85.0, 2e9),
                 tv_row("FINRA:FX1", "FCREDIT", "US345397ZZ11", 5.0, "2029-01-01", 2.2, 5.1, 99.0, 1e9)]
        (self.web / "bonds.json").write_text(json.dumps({"cols": COLS, "rows": bonds}))
        issuers = [{"t": "CRWV", "kind": "corporate", "ck": "CRWV", "out": 2.6e9},
                   {"t": "TSM", "kind": "corporate", "ck": "TSM", "out": 1e9},
                   {"t": "F", "kind": "corporate", "ck": "F", "out": 3e9},
                   {"t": "FCREDIT", "kind": "corporate", "ck": "F", "out": 1e9}]
        (self.web / "issuers.json").write_text(json.dumps({"meta": {"as_of": "2026-10-13"}, "rows": issuers}))
        ibkr = [
            # CoreWeave: 144A + Reg S twins (IB twin field), a EUR pair flagged RegS (no twin field), an unseen-CUSIP FRN
            ib("US21873SAB43", "CRWV", 9.25, "2030-06-01", ["144A"], twin="USU2069EAA83", cusip="21873SAB4"),
            ib("USU2069EAA83", "CRWV", 9.25, "2030-06-01", ["RegS"], twin="US21873SAB43", cusip="U2069EAA8"),
            ib("US21873SAC26", "CRWV", 9.0, "2031-02-01", ["144A"], cusip="21873SAC2",
               price={"px": 82.7, "ytw": 14.55, "date": AS_OF, "src": "ibkr"}),
            ib("XS3333139288", "CRWV", 8.5, "2032-07-15", ["RegS"], ccy="EUR"),
            ib("XS3333139528", "CRWV", 8.5, "2032-07-15", ["RegS"], ccy="EUR"),
            ib("US21873QAC69", "CRWV", None, "2030-09-29", cusip="21873QAC6"),
            # the same ISIN as a TradingView bond of F (terms from TV unless a register has them), plus a matured line
            ib("US345370CA64", "F", 7.4, "2031-07-16", cusip="345370CA6"),
            ib("US345370AA11", "F", 6.0, "2020-01-01", cusip="345370AA1"),
            # TSMC's IB family files under 2330.TW; one TPEx bond confirms
            ib("TW000B618CZ9", "2330.TW", 1.5, "2029-03-29", ccy="TWD", key="TSMC"),
        ]
        ibkr += [ib(f"US999999{n:03d}X1", "BIGCO", 5.0, f"20{30 + n % 9}-01-{1 + n % 27:02d}", cusip=f"999999{n:03d}",
                    key="BIGCO") for n in range(BM.BIG_FAMILY + 1)]
        (self.src / "ibkr.json").write_text(json.dumps({"meta": {"as_of": AS_OF}, "rows": ibkr}))
        if giants:
            g = [ib("US06051GAA11", "BAC", 4.0, "2030-01-01", cusip="06051GAA1", key="BAC"),
                 ib("US06051GBB22", "BAC", 4.5, "2031-01-01", cusip="06051GBB2", key="BAC")]
            (self.src / "ibkr_giants.json").write_text(json.dumps({"meta": {}, "rows": g}))
        tw = [reg("TW000B618CZ9", "2330.TW", 1.5, "2029-03-29", 1.6e9, "TWD", "B618CZ"),     # USD 50M-: register keeps it
              reg("TW000B618D47", "2330.TW", 1.6, "2030-07-27", 10e9, "TWD", "B618D4"),
              reg("TW000BAAAAA1", "BAC", 3.0, "2032-03-01", 300e6, "USD", flags=["formosa"])]
        tw[2]["isin"] = "US06051GBB22"                        # a register line confirming one giant-shelf bond
        (self.src / "taiwan.json").write_text(json.dumps({"meta": {}, "rows": tw}))
        firds = [reg("XS0000000011", "F", 3.25, "2030-09-15", 20e6, "EUR"),                # FIRDS-only, < USD 50M
                 reg("XS0000000029", "F", 4.0, "2031-05-02", 750e6, "EUR"),
                 reg("XS0000000037", "F", 0.0, "2028-01-01", 500e6, "EUR", cfi="DSXXXX"),  # structured note
                 reg("US345370CA64", "F", 7.45, "2031-07-16", 1.1e9, "USD"),               # official terms for TV bond
                 reg("XS0000000045", "F", 999.999999, "2033-01-01", 600e6, "EUR")]         # placeholder coupon
        (self.src / "firds.json").write_text(json.dumps({"meta": {}, "rows": firds}))
        uni = [{"symbol": s, "name": n, "region": r, "mcap": m, "sector_raw": sec} for s, n, r, m, sec in [
            ("CRWV", "CoreWeave", "United States", 4e10, "Tech"), ("F", "Ford Motor", "United States", 4e10, "Autos"),
            ("TSM", "TSM", "United States", 1.0e12, "Semis"), ("2330.TW", "TAIWAN SEMICONDUCTOR", "Taiwan", 1.01e12, "Semis"),
            ("BAC", "Bank of America", "United States", 3e11, "Banks"), ("BIGCO", "Big Co", "United States", 1e10, "X")]]
        (td / "rotation.json").write_text(json.dumps({"rows": uni}))
        (td / "fx.json").write_text(json.dumps({"rows": [{"base": "USD", "quote": "TWD", "last": 32.0},
                                                         {"base": "USD", "quote": "EUR", "last": 0.86}]}))
        (td / "dup.json").write_text(json.dumps({"symbols": {"TSM": "Taiwan"}, "split": {}}))
        (td / "eq.json").write_text(json.dumps({"ids": {"CRWV": {"isin": "US21873S1088"}, "F": {"isin": "US3453708600"}}}))

    def build(self):
        return BM.build(self.src, self.web, self.td / "rotation.json", self.td / "fx.json", self.td / "eq.json",
                        self.td / "dup.json", as_of=AS_OF, log=lambda *a: None)


class MasterBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fx = Fixture(Path(cls.tmp.name))
        cls.doc, cls.conflicts = cls.fx.build()
        cls.co = cls.doc["companies"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_crwv_twins_collapse_and_unseen_cusip_dropped(self):
        b = self.co["CRWV"]["bonds"]
        self.assertIn("US21873SAD09", b)                                  # the TV convert
        self.assertIn("US21873SAB43", b)                                  # 9.25% 2030 (144A shown, Reg S as alt)
        self.assertEqual(b["US21873SAB43"]["alt"], ["USU2069EAA83"])
        self.assertIn("US21873SAC26", b)                                  # 9% 2031, IB-priced
        self.assertEqual(b["US21873SAC26"]["price"]["src"], "ibkr")
        self.assertEqual(b["US21873SAC26"]["desc"], "9% 01-FEB-2031")
        eur = [k for k in b if k.startswith("XS33331")]
        self.assertEqual(len(eur), 1)                                     # EUR 144A/RegS pair = one bond
        self.assertNotIn("US21873QAC69", b)                               # unseen CUSIP entity, unconfirmed
        self.assertEqual(len(b), 4)

    def test_precedence_terms_price_company(self):
        b = self.co["F"]["bonds"]["US345370CA64"]
        self.assertEqual(b["coupon"], 7.45)                               # FIRDS over IB's 7.4
        self.assertEqual(b["price"]["src"], "tv")                         # TV price
        self.assertEqual(b["src"], "tv")
        self.assertEqual(b["amount"], 1.1e9)                              # official amount over TV outstanding
        self.assertEqual(set(b["sources"]), {"tv", "ibkr", "firds"})

    def test_filters(self):
        f = self.co["F"]["bonds"]
        self.assertNotIn("US345370AA11", f)                               # matured
        self.assertNotIn("XS0000000011", f)                               # FIRDS-only under USD 50M
        self.assertNotIn("XS0000000037", f)                               # CFI DS = structured
        self.assertIn("XS0000000029", f)
        self.assertNotIn("BIGCO", self.co)                                # > BIG_FAMILY lines, none confirmed
        self.assertEqual(set(self.co["BAC"]["bonds"]), {"US06051GBB22"})  # giant shelf: confirmed line only
        d = self.doc["meta"]["dropped"]
        self.assertGreaterEqual(d["ibkr_big_family_unconfirmed"], BM.BIG_FAMILY)
        self.assertEqual(d["matured"], 1)

    def test_coupon_placeholder_nulled_and_flagged(self):
        b = self.co["F"]["bonds"]["XS0000000045"]
        self.assertIsNone(b["coupon"])
        self.assertIn("coupon_out_of_range", b["flags"])

    def test_registry_kept_under_floor_and_filed_under_tv_line(self):
        self.assertNotIn("2330.TW", self.co)                              # filed under TSM (Company view falls back)
        t = self.co["TSM"]["bonds"]
        self.assertIn("TW000B618CZ9", t)                                  # TWD 1.6bn ~ USD 50M-: register keeps it
        self.assertEqual(t["TW000B618CZ9"]["src"], "tpex")
        self.assertEqual(self.doc["meta"]["filed_under"], {"2330.TW": "TSM"})
        self.assertEqual(self.co["TSM"]["n"], 3)

    def test_fcredit_sibling_family_is_tv_bond_of_f(self):
        b = self.co["F"]["bonds"]["US345397ZZ11"]
        self.assertEqual(b["fam"], "FCREDIT")
        self.assertEqual(b["src"], "tv")

    def test_sanity_no_dup_isins_and_conflicts_logged(self):
        for ck, c in self.co.items():
            isins = [b["isin"] for b in c["bonds"].values() if b["isin"]]
            self.assertEqual(len(isins), len(set(isins)), ck)
        self.assertIsInstance(self.conflicts, list)


class MissingSources(unittest.TestCase):
    def test_runs_without_firds_and_giants(self):
        with tempfile.TemporaryDirectory() as td:
            fx = Fixture(Path(td), giants=False)
            (fx.src / "firds.json").unlink()
            (fx.src / "taiwan.json").write_text("{not json")
            doc, _ = fx.build()
            s = doc["meta"]["sources"]
            self.assertFalse(s["firds"]["used"])
            self.assertEqual(s["taiwan"]["why"], "unreadable")
            self.assertFalse(s["ibkr_giants"]["used"])
            self.assertIn("CRWV", doc["companies"])
            self.assertNotIn("BAC", doc["companies"])


class PackMerge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        fx = Fixture(Path(cls.tmp.name))
        cls.master, _ = fx.build()
        cls.bonds = json.loads((fx.web / "bonds.json").read_text())
        s = lambda b: [b[11], b[12], 0, 0, b[8], b[6], b[0], "d", 300.0, 3.0, b[15], 600, 590]   # noqa: E731
        rows = cls.bonds["rows"]
        cls.rows = {"CRWV": {"fam": "CRWV", "n": 1, "bonds": [s(rows[0])]},
                    "TSM": {"fam": "TSM", "n": 1, "bonds": [s(rows[1])]},
                    "F": {"fam": "F", "n": 2, "bonds": [s(rows[2]), s(rows[3])]}}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_no_master_is_a_no_op(self):
        out, info = BM.merge_into_pack(self.rows, self.bonds, "2026-10-13", master={})
        self.assertIsNone(info)
        self.assertIs(out, self.rows)

    def test_appends_extras_with_source_slots(self):
        before = copy.deepcopy(self.rows)
        out, info = BM.merge_into_pack(self.rows, self.bonds, "2026-10-13", master=self.master)
        self.assertEqual(self.rows, before)                               # input untouched
        c = out["CRWV"]
        self.assertEqual(c["n_all"], 4)
        self.assertEqual(c["n_priced"], 2)                                # TV convert + IB-priced 9% 2031
        self.assertEqual(c["sources"], {"ibkr": 3, "tv": 1})
        self.assertTrue(all(len(b) == 16 for b in c["bonds"]))          # + slot 15 convertible (2026-10-19)
        tv = [b for b in c["bonds"] if b[13] == "tv"]
        self.assertEqual(len(tv), 1)
        self.assertEqual(tv[0][:13], before["CRWV"]["bonds"][0])          # TV tuple unchanged in slots 0-12
        ib9 = [b for b in c["bonds"] if b[6] == "US21873SAC26"][0]
        self.assertEqual((ib9[1], ib9[4], ib9[13], ib9[14]), (14.55, 82.7, "ibkr", 1))
        un = [b for b in c["bonds"] if b[6] == "US21873SAB43"][0]
        self.assertEqual((un[1], un[4], un[14]), (None, None, 0))
        years = [b[0] for b in c["bonds"]]
        self.assertEqual(years, sorted(years))
        # F: FCREDIT sibling TV bond appended with full TV slots
        fc = [b for b in out["F"]["bonds"] if b[6] == "FINRA:FX1"][0]
        self.assertEqual((fc[1], fc[13], fc[14]), (5.1, "tv", 1))
        self.assertEqual(info["new_rows"], 1)                             # BAC: no TV family -> minimal row

    def test_minimal_row_renders_fields(self):
        out, _ = BM.merge_into_pack(self.rows, self.bonds, "2026-10-13", master=self.master)
        r = out["BAC"]
        for k in ("fam", "n", "out", "mat_min", "mat_max", "ccys", "main_ccy", "snp_l", "official", "last_by", "actions",
                  "subs", "siblings", "snp_hist", "hist", "n_all", "n_priced", "sources"):
            self.assertIn(k, r)
        self.assertEqual((r["tv"], r["hist"], r["n_all"]), (0, 0, 1))

    def test_cap_order(self):
        rows = {"CRWV": copy.deepcopy(self.rows["CRWV"])}
        out, info = BM.merge_into_pack(rows, self.bonds, "2026-10-13", master=self.master, max_bonds=3)
        b = out["CRWV"]["bonds"]
        self.assertEqual(len(b), 3)
        syms = {x[6] for x in b}
        self.assertTrue({"FINRA:CRWV1", "US21873SAC26"} <= syms)          # TV point kept, then the priced extra
        self.assertEqual(sum(1 for x in b if x[14] == 0), 1)               # one unpriced fills the last slot
        self.assertEqual(out["CRWV"]["n_all"], 4)                          # n_all counts beyond the cap
        self.assertGreaterEqual(info["bonds_over_cap"], 1)                 # CRWV's 4th bond (+ other rows' overflow)


class ExportHook(unittest.TestCase):
    def test_export_merge_missing_master_unchanged(self):
        import export_company_pack as E
        old = E.BOND_MASTER
        try:
            E.BOND_MASTER = Path(tempfile.gettempdir()) / "no_such_bond_master.json"
            rows = {"X": {"fam": "X", "bonds": []}}
            out, info = E.merge_bond_master(rows, {"cols": [], "rows": []}, "2026-10-13")
            self.assertIs(out, rows)
            self.assertIsNone(info)
        finally:
            E.BOND_MASTER = old


class DqFollowups1218(unittest.TestCase):
    """12-18 DQ follow-ups: the size floor's hysteresis (LIVE_FLOOR), the gap-fill confirmation age (confirm_expired)
    and 'filed under' never taking away a row the site shows (ALIAS_KEEP_ROWS)."""

    def build(self, fx, eur=0.86, prev=None, as_of=AS_OF):
        (fx.td / "fx.json").write_text(json.dumps({"rows": [{"base": "USD", "quote": "TWD", "last": 32.0},
                                                            {"base": "USD", "quote": "EUR", "last": eur}]}))
        p = None
        if prev is not None:
            p = fx.td / "prev.json"
            p.write_text(json.dumps(prev))
        trace = {}
        doc, _ = BM.build(fx.src, fx.web, fx.td / "rotation.json", fx.td / "fx.json", fx.td / "eq.json",
                          fx.td / "dup.json", as_of=as_of, log=lambda *a: None, trace=trace, prev_path=p)
        return doc, {i: d["reason"] for d in trace.get("dropped", []) for i in d["ids"]}

    def add_firds(self, fx, rows, meta=None):
        doc = json.loads((fx.src / "firds.json").read_text())
        doc["rows"] += rows
        if meta is not None:
            doc["meta"] = meta
        (fx.src / "firds.json").write_text(json.dumps(doc))

    def test_floor_hysteresis(self):
        """NOK 500M notes flickered on and off the site as NOK moved around USD 50M: a bond the site shows keeps its
        place down to LIVE_FLOOR x USD 50M while its official amount and currency are unchanged; new bonds need 50M."""
        with tempfile.TemporaryDirectory() as td:
            fx = Fixture(Path(td))
            self.add_firds(fx, [reg("XS00000000H1", "F", 4.5, "2032-02-01", 41e6, "EUR"),    # USD 51.3M / 47.7M
                                reg("XS00000000H2", "F", 4.6, "2033-02-01", 38e6, "EUR")])   # USD 47.5M / 44.2M
            up, _ = self.build(fx, eur=0.80)
            self.assertIn("XS00000000H1", up["companies"]["F"]["bonds"])
            self.assertNotIn("XS00000000H2", up["companies"]["F"]["bonds"])
            cold, why = self.build(fx)                                    # EUR weaker, no previous master
            self.assertNotIn("XS00000000H1", cold["companies"]["F"]["bonds"])
            self.assertEqual(why["XS00000000H1"], "under_usd50m")
            held, _ = self.build(fx, prev=up)                             # the site shows H1: it stays
            self.assertIn("XS00000000H1", held["companies"]["F"]["bonds"])
            self.assertNotIn("XS00000000H2", held["companies"]["F"]["bonds"])
            self.assertEqual(held["meta"]["floor_held"], 1)
            self.assertEqual(held["meta"]["rules"]["live_floor_usd"], BM.LIVE_FLOOR * BM.MIN_USD)
            low, _ = self.build(fx, eur=0.95, prev=up)                    # USD 43.2M: under the live floor too
            self.assertNotIn("XS00000000H1", low["companies"]["F"]["bonds"])
            cut = copy.deepcopy(up)                                       # another official amount = a new size
            cut["companies"]["F"]["bonds"]["XS00000000H1"]["amount"] = 45e6
            amt, _ = self.build(fx, prev=cut)
            self.assertNotIn("XS00000000H1", amt["companies"]["F"]["bonds"])

    def test_gap_fill_confirmation_expires(self):
        """123 gap-fill bonds rested on 10-15 screener confirmations that never expired."""
        with tempfile.TemporaryDirectory() as td:
            fx = Fixture(Path(td))
            gap = lambda isin, mat, **kw: dict(reg(isin, "F", 5.0, mat, 100e6, "USD"), src="gleif+tv", **kw)  # noqa: E731
            self.add_firds(fx, [gap("US0000000G11", "2035-01-01", tv_confirmed="2026-07-01"),   # distinct CUSIPs and
                                gap("US0000000G29", "2036-01-01", tv_confirmed="2026-07-01",    # terms: twins merge and
                                    confirmed="2026-09-20", confirmed_by="ib_definition"),     # share the newest day
                                gap("US0000000G37", "2037-01-01")], meta={"generated": "2026-10-10T12:00:00Z"})
            doc, why = self.build(fx)
            b = doc["companies"]["F"]["bonds"]
            self.assertEqual(why.get("US0000000G11"), "confirm_expired")  # 105 days since TradingView listed it
            self.assertIn("US0000000G29", b)                              # an IB contract definition 24 days ago
            self.assertIn("US0000000G37", b)                              # no date of its own: the file's day
            self.assertIn("XS0000000029", b)                              # register rows never expire
            self.assertEqual(doc["meta"]["rules"]["gap_confirm_max_days"], BM.GAP_CONFIRM_MAX_DAYS)
            self.assertIsNone(BM.gap_confirmed_on({"src": "esma+fca", "tv_confirmed": "2026-01-01"}))
            self.assertEqual(BM.gap_confirmed_on({"src": "gleif+tv"}, "2026-10-10"), "2026-10-10")

    def test_filed_under_keeps_rows_the_site_shows(self):
        """identity pairs filed whole home lines under ADRs (2330.TW under TSM) while the Company view, still on the
        2% rule, could not follow: a row the previous master shows is kept apart and listed for later."""
        with tempfile.TemporaryDirectory() as td:
            fx = Fixture(Path(td))
            first, _ = self.build(fx)
            self.assertEqual(first["meta"]["filed_under"], {"2330.TW": "TSM"})        # no row of its own yet
            prev = copy.deepcopy(first)
            b = prev["companies"]["TSM"]["bonds"]["TW000B618D47"]
            prev["companies"]["2330.TW"] = {"name": "TAIWAN SEMICONDUCTOR", "n": 1, "bonds": {"TW000B618D47": b}}
            doc, _ = self.build(fx, prev=prev)
            self.assertIn("TW000B618D47", doc["companies"]["2330.TW"]["bonds"])
            self.assertEqual(doc["meta"]["alias_kept_apart"], {"2330.TW": "TSM"})
            self.assertEqual(doc["meta"]["filed_under"], {})

    def test_was_live_ids(self):
        prev = {"companies": {"F": {"bonds": {"XS1": {"isin": "XS1", "cusip": "C1", "amount": 41e6, "amount_ccy": "EUR"}}}}}
        live = BM.live_amounts(prev)
        self.assertTrue(BM.was_live([{"isin": "XS9", "cusip": "C1"}], 41e6, "EUR", live))   # found by its CUSIP
        self.assertFalse(BM.was_live([{"isin": "XS1"}], 41e6, "NOK", live))
        self.assertFalse(BM.was_live([{"isin": "XS1"}], None, "EUR", live))
        self.assertFalse(BM.was_live([{"isin": "XS1"}], 41e6, "EUR", {}))


if __name__ == "__main__":
    unittest.main()
