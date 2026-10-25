"""Offline checks for the Bonds-tab fix (2026-10-19, lane D): twin merge, convertible flag, face sanity and FIRDS zero
coupons in pipeline/bond_master.py; the pack's slot 15 + row aggregates (merge_into_pack); our estimated yield
(pipeline/bond_yield.py, export_company_pack.add_estimates: slots 16 / 17); bond_qa classifying merges as explained.
No network: synthetic files in a temp dir, plus a frozen sample of 50 TradingView bonds (tests/fixtures/tv_ytw_sample.json).

Run: python3 -m pytest -q tests/test_bonds_tab_fix.py
"""
import datetime as dt
import json
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import bond_master as BM  # noqa: E402
import bond_qa as QA  # noqa: E402
import bond_yield as Y  # noqa: E402
import export_company_pack as E  # noqa: E402

AS_OF_TV = "2026-10-16"          # a Friday: settlement Tuesday 2026-10-20
COLS = ["sym", "name", "desc", "fam", "issuer", "kind", "ccy", "out_ccy", "price", "coupon", "maturity", "years", "ytw",
        "gs", "dur", "out", "isin", "cusip", "official", "implied", "distressed", "secured"]


def tv_row(sym, fam, isin, cpn, mat, years, ytw, price, out, desc=None, ccy="USD"):
    v = {"sym": sym, "name": sym, "desc": desc or f"Co {cpn}% {mat}", "fam": fam, "issuer": fam, "kind": "corporate",
         "ccy": ccy, "out_ccy": out, "price": price, "coupon": cpn, "maturity": mat, "years": years, "ytw": ytw,
         "gs": None, "dur": None, "out": out, "isin": isin, "cusip": None, "official": None, "implied": None,
         "distressed": False, "secured": False}
    return [v[c] for c in COLS]


def reg(isin, ck, cpn, mat, amount, ccy="USD", desc="bond", cfi=None, local=None, flags=()):
    r = {"isin": isin, "local_code": local, "issuer": ck, "issuer_key": "X:" + ck, "ck": ck, "coupon": cpn,
         "maturity": mat, "ccy": ccy, "amount": amount, "amount_ccy": ccy, "type": cfi or "corporate",
         "flags": list(flags), "desc": desc, "price": None}
    if cfi:
        r["cfi"] = cfi
    return r


class Fixture:
    def __init__(self, td: Path):
        self.td, self.web, self.src = td, td / "web", td / "src"
        self.web.mkdir()
        self.src.mkdir()
        self.bonds = {"cols": COLS, "rows": [
            # NBIS-like: two TradingView-priced converts (no yield), their FIRDS twins carry the convertible wording
            tv_row("FINRA:NB1", "NB", "US00000AAD88", 3.0, "2031-06-05", 4.64, None, 347.0, 87.5e6),
            tv_row("FINRA:NB2", "NB", "US00000AAG10", 1.0, "2030-09-15", 3.92, None, 135.0, 1.58125e9),
            # one note on TradingView under two ISINs (144A + Reg S): one line in the pack
            tv_row("FINRA:TW1", "TW", "US11111AAA11", 5.0, "2030-01-15", 3.25, 5.1, 99.5, 500e6),
            tv_row("FINRA:TW2", "TW", "USU1111AAA22", 5.0, "2030-01-15", 3.25, 5.2, 99.4, 500e6),
            # plain fixed bonds TradingView gives no yield; FIRDS files FX1's coupon as 0.0
            tv_row("FINRA:FX1", "FX", "US22222AAA33", 5.0, "2031-10-20", 5.0, None, 98.0, 750e6),
            tv_row("FINRA:FX2", "FX", "US22222AAB16", 1.0, "2031-04-20", 4.5, None, 110.0, 400e6),
            tv_row("FINRA:FX3", "FX", "US22222AAC99", 4.0, "2032-03-01", 5.4, None, 97.0, 300e6, desc="Fx Co FRN 01-MAR-2032"),
        ]}
        (self.web / "bonds.json").write_text(json.dumps(self.bonds))
        self.issuers = {"meta": {"as_of": AS_OF_TV}, "rows": [
            {"t": "NB", "kind": "corporate", "ck": "NBIS", "out": 1.67e9, "n": 2},
            {"t": "TW", "kind": "corporate", "ck": "TWN", "out": 1e9, "n": 2},
            {"t": "FX", "kind": "corporate", "ck": "FIX", "out": 1.45e9, "n": 3}]}
        (self.web / "issuers.json").write_text(json.dumps(self.issuers))
        firds = [
            reg("US00000AAD88", "NBIS", 3.0, "2031-06-05", 87.5e6, desc="Nebius 3% 2031", cfi="DBFNGR"),
            reg("US00000AAC06", "NBIS", 3.0, "2031-06-05", 87.5e6, desc="NBIS   3.000 06/05/31 CVT", cfi="DCFNGR"),
            reg("US00000AAG10", "NBIS", 1.0, "2030-09-15", 1.58125e9, desc="NBIS 1 09/15/30 BOND", cfi="DBFNGR"),
            reg("US00000AAE61", "NBIS", 1.0, "2030-09-15", 1.58125e9, desc="Nebius Group N.V. DL-Conv. Notes 2025(30)",
                cfi="DBFNGR"),
            reg("US00000AAA40", "NBIS", 2.0, "2029-06-05", 87.499e6, desc="NBIS   2.000 06/05/29 CVT", cfi="DCFNGR",
                flags=["conv"]),
            reg("US00000AAB23", "NBIS", 2.0, "2029-06-05", 87.499e6, desc="NBIS   2.000 06/05/29 CVT", cfi="DCFNGR",
                flags=["conv"]),
            reg("US22222AAA33", "FIX", 0.0, "2031-10-20", 750e6, desc="FIX 5 10/20/31", cfi="DBFNGR"),
            # a bank's structured shelf: same terms, register only, zero coupon, EUR 50M tickets -> kept apart
            reg("XS0000000101", "BNK", 0.0, "2030-02-28", 60e6, "EUR", cfi="DTZUFB"),
            reg("XS0000000119", "BNK", 0.0, "2030-02-28", 60e6, "EUR", cfi="DTZUFB"),
            # perpetuals never group
            reg("XS0000000127", "BNK", 6.125, None, 1e9, "EUR", desc="BNK 6 1/8 PERP", cfi="DTFQQB", flags=["perp"]),
            reg("XS0000000135", "BNK", 6.125, None, 1e9, "EUR", desc="BNK 6 1/8 PERP", cfi="DTFQQB", flags=["perp"]),
            # a register error: USD 500bn for one note
            reg("XS0000000143", "BNK", 4.625, "2029-06-15", 500e9, desc="SR SECD NT REG S", cfi="DBFSGR"),
            reg("XS0000000150", "BNK", 3.0, "2032-01-15", 1e9, "EUR", cfi="DBFNBR"),
        ]
        (self.src / "firds.json").write_text(json.dumps({"meta": {}, "rows": firds}))
        tw = [reg("TW000B990068", "2887.TW", 3.5, "2034-06-24", 1e9, "TWD", desc="P13 1B 3.5% 2034-06-24", local="B99006"),
              reg("TW000B990076", "2887.TW", 3.5, "2034-06-24", 1e9, "TWD", desc="P13 1C 3.5% 2034-06-24", local="B99007")]
        (self.src / "taiwan.json").write_text(json.dumps({"meta": {}, "rows": tw}))
        uni = [{"symbol": s, "name": s, "region": "United States", "mcap": m, "sector_raw": "X"} for s, m in [
            ("NBIS", 3e10), ("TWN", 2e10), ("FIX", 1e10), ("BNK", 5e10), ("2887.TW", 1.5e10)]]
        (td / "rotation.json").write_text(json.dumps({"rows": uni}))
        (td / "fx.json").write_text(json.dumps({"rows": [{"base": "USD", "quote": "EUR", "last": 0.86},
                                                         {"base": "USD", "quote": "TWD", "last": 32.0}]}))
        (td / "dup.json").write_text(json.dumps({"symbols": {}, "split": {}}))
        (td / "eq.json").write_text(json.dumps({"ids": {}}))

    def build(self, trace=None):
        return BM.build(self.src, self.web, self.td / "rotation.json", self.td / "fx.json", self.td / "eq.json",
                        self.td / "dup.json", as_of="2026-10-19", log=lambda *a: None, trace=trace)

    def pack(self, master):
        """export_company_pack's own steps: TV rows -> master merge -> estimates (no raw pull: currency frequency)"""
        best = E.choose_families(self.issuers["rows"])
        rows = E.build_rows(best, self.bonds, {"rows": []}, set())
        base = json.loads(json.dumps(rows))
        rows, info = BM.merge_into_pack(rows, self.bonds, AS_OF_TV, master, E.MAX_BONDS)
        curve = {"ccy_gov": E.CCY_GOV, "treasury": {"US02Y": 3.5, "US05Y": 3.8, "US10Y": 4.2}, "curves": {}}
        est = E.add_estimates(rows, self.bonds, curve, AS_OF_TV, master, freqs={})
        return base, rows, info, est


class Master(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fx = Fixture(Path(cls.tmp.name))
        cls.trace = {}
        cls.doc, _ = cls.fx.build(cls.trace)
        cls.co = cls.doc["companies"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_nbis_twins_merge_onto_the_priced_line(self):
        b = self.co["NBIS"]["bonds"]
        self.assertEqual(len(b), 3)                                   # 6 ISINs = 3 notes
        self.assertEqual(b["US00000AAD88"]["alt"], ["US00000AAC06"])  # the TradingView-priced ISIN is kept
        self.assertEqual(b["US00000AAD88"]["price"]["src"], "tv")
        self.assertEqual(b["US00000AAG10"]["alt"], ["US00000AAE61"])
        two = [k for k in b if k in ("US00000AAA40", "US00000AAB23")]
        self.assertEqual(len(two), 1)                                 # a US pair under USD 100M still merges
        self.assertEqual(self.co["NBIS"]["n"], 3)
        self.assertEqual(self.co["NBIS"]["n_priced"], 2)

    def test_convertible_evidence_is_unioned(self):
        b = self.co["NBIS"]["bonds"]
        self.assertTrue(b["US00000AAG10"]["conv"])                    # only the FIRDS twin says "DL-Conv. Notes"
        self.assertIn("conv", b["US00000AAG10"]["flags"])
        self.assertTrue(all(x["conv"] for x in b.values()))
        self.assertFalse(self.co["FIX"]["bonds"]["US22222AAA33"]["conv"])

    def test_conv_wording(self):
        yes = ["NBIS   3.000 06/05/31 CVT", "Nebius Group N.V. DL-Conv. Notes 2025(30)", "JD.com DL-Exch. Notes 2024(29)",
               "CECONOMY AG Wandelschuldv.v.22(27)", "Meituan Zero Coupon Convertible Bonds 2027",
               "JL MAG 1.75% Guar Convert B2030", "盛虹转债 conv 13.21", "AMALGAMATED FUELS LTD 7 OCD 11AP31"]
        no = ["COX ASSET MEXICO SA DE CV", "CONVERGE ENGINEERING PRIVATE LIMITED", "STEEL EXCHANGE INDIA LIMITED",
              "Standard Chartered Fixed Rate Reset Perp Sub Conti ConvSec", "Bendigo Capital Notes Man.Conv.",
              "NORDEA BANK ABP Perpetual Floating Rate Conversion", "7-INDIA CONVENIENCE RETAIL LIMITED"]
        for s in yes:
            self.assertTrue(BM.conv_text(s), s)
        for s in no:
            self.assertFalse(BM.conv_text(s), s)

    def test_tv_twins_one_note(self):
        b = self.co["TWN"]["bonds"]
        self.assertEqual(list(b), ["US11111AAA11"])                   # CUSIP line kept over the CINS one
        self.assertEqual(b["US11111AAA11"]["alt"], ["USU1111AAA22"])
        self.assertIn("FINRA:TW2", b["US11111AAA11"]["alt_ids"])

    def test_kept_apart(self):
        b = self.co["BNK"]["bonds"]
        self.assertIn("XS0000000101", b)                              # structured-like register shelf
        self.assertIn("XS0000000119", b)
        self.assertIn("XS0000000127", b)                              # perpetuals
        self.assertIn("XS0000000135", b)
        t = self.co["TSM" if "TSM" in self.co else "2887.TW"]["bonds"]
        self.assertEqual(len(t), 2)                                   # two TPEx tranches with the same terms
        k = self.doc["meta"]["twin_merge"]["kept_apart"]
        self.assertEqual((k.get("structured_like"), k.get("registry_tranches")), (1, 1))

    def test_face_sanity(self):
        x = self.co["BNK"]["bonds"]["XS0000000143"]
        self.assertIsNone(x["amount"])
        self.assertIsNone(x["amount_usd"])
        self.assertIn("face_suspect", x["flags"])
        self.assertEqual(x["face_raw"], [500e9, "USD"])
        self.assertEqual(self.doc["meta"]["face_suspect"], 1)
        self.assertTrue(BM.face_ok(27.3e9, "FINRA:BEIG1"))             # a FINRA outstanding is trusted (Beignet)
        self.assertFalse(BM.face_ok(27.3e9, "LUXSE:X"))
        self.assertFalse(BM.face_ok(None))

    def test_register_zero_coupon_uses_tradingview(self):
        x = self.co["FIX"]["bonds"]["US22222AAA33"]
        self.assertEqual(x["coupon"], 5.0)
        self.assertIn("coupon_register_zero", x["flags"])
        self.assertEqual(self.co["BNK"]["bonds"]["XS0000000101"]["coupon"], 0.0)   # a real zero stays zero


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fx = Fixture(Path(cls.tmp.name))
        cls.trace = {}
        cls.master, _ = cls.fx.build(cls.trace)
        cls.base, cls.rows, cls.info, cls.est = cls.fx.pack(cls.master)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_slots_and_nbis_row(self):
        r = self.rows["NBIS"]
        self.assertTrue(all(len(b) == 18 for b in r["bonds"]))
        self.assertEqual(len(r["bonds"]), 3)
        self.assertEqual((r["n_all"], r["n_priced"], r["n_conv"], r["n_est"]), (3, 2, 3, 0))
        self.assertTrue(all(b[15] == 1 and b[16] is None and b[17] is None for b in r["bonds"]))
        self.assertEqual(r["face_all"], round(87.5e6 + 1.58125e9 + 87.499e6))
        self.assertEqual((r["mat_min_all"], r["mat_max_all"]), ("2029-06-05", "2031-06-05"))
        tv = [b for b in r["bonds"] if b[13] == "tv"]
        base = {b[6]: b for b in self.base["NBIS"]["bonds"]}
        for b in tv:
            self.assertEqual(b[:13], base[b[6]])                     # slots 0-12 untouched

    def test_tv_lines_of_one_note_collapse(self):
        r = self.rows["TWN"]
        self.assertEqual([b[6] for b in r["bonds"]], ["FINRA:TW1"])
        self.assertEqual((r["n_all"], r["n_priced"]), (1, 1))
        self.assertEqual(self.info["tv_lines_merged"], 1)

    def test_estimates(self):
        b = {x[6]: x for x in self.rows["FIX"]["bonds"]}
        fx1 = b["FINRA:FX1"]
        settle = Y.settle_date(AS_OF_TV)
        want = Y.ytm(98.0, 5.0, "2031-10-20", settle, 2)
        self.assertIsNone(fx1[1])                                     # slot 1 stays TradingView's (null)
        self.assertAlmostEqual(fx1[16], round(want, 3), places=3)
        gov = 3.8 + (4.2 - 3.8) * (5.0 - 5) / 5                       # US 5Y..10Y at slot 0 = 5.0 years
        self.assertAlmostEqual(fx1[17], round((want - gov) * 100, 1), places=1)
        self.assertIsNone(b["FINRA:FX2"][16])                         # 1% at 110: far below Treasuries, not a bullet
        self.assertIsNone(b["FINRA:FX3"][16])                         # FRN
        self.assertEqual(self.rows["FIX"]["n_est"], 1)
        self.assertEqual(self.est["outcome"].get("below_gov_curve"), 1)
        self.assertEqual(self.est["settle"], "2026-10-20")
        self.assertIsNone(self.rows["TWN"]["bonds"][0][16])           # has a TradingView yield

    def test_face_all_skips_register_errors(self):
        r = self.rows["BNK"]                                          # no TradingView family: minimal row
        self.assertAlmostEqual(r["face_all"], 60e6 / 0.86 * 2 + 1e9 / 0.86 * 3, delta=5)   # the 500bn note is skipped

    def test_qa_classifies_merges_as_explained(self):
        base = {ck: {"bonds": [list(b) + ["tv", 1] for b in r["bonds"]]} for ck, r in self.base.items()}
        # the old pack also listed the FIRDS twins separately
        base["NBIS"]["bonds"] += [[4.64, None, 0, 0, None, "USD", "US00000AAC06", "3% 05-JUN-2031", None, None, 87500000,
                                   None, None, "firds", 0],
                                  [3.92, None, 0, 0, None, "USD", "US00000AAE61", "1% 15-SEP-2030", None, None, 1581250000,
                                   None, None, "firds", 0]]
        fam_ids = {"NBIS": {"FINRA:NB1", "FINRA:NB2", "US00000AAD88", "US00000AAG10"},
                   "TWN": {"FINRA:TW1", "FINRA:TW2", "US11111AAA11", "USU1111AAA22"}}
        lost = QA.losses(base, self.rows, self.master, self.trace, {}, {}, {}, fam_ids)
        got = {x["id"]: x["reason"] for x in lost}
        self.assertEqual(got, {"FINRA:TW2": "merged_twin", "US00000AAC06": "merged_twin", "US00000AAE61": "merged_twin"})
        self.assertTrue(all(x["reason"] in QA.EXPLAINED for x in lost))


class Solver(unittest.TestCase):
    def test_par_bond_on_a_coupon_date_yields_its_coupon(self):
        for f in (1, 2, 4):
            self.assertAlmostEqual(Y.ytm(100.0, 5.0, "2036-06-15", dt.date(2026, 6, 15), f), 5.0, places=6)

    def test_textbook_prices(self):
        st = dt.date(2026, 6, 15)
        # 9% 20-year semi-annual at 6% = 134.6722 (the classic textbook example)
        self.assertAlmostEqual(Y.dirty_price(0.06, 9.0, "2046-06-15", st, 2), 134.6722, places=4)
        self.assertAlmostEqual(Y.ytm(134.6722, 9.0, "2046-06-15", st, 2), 6.0, places=4)
        # 8% 5-year annual at 6% = 108.4247
        self.assertAlmostEqual(Y.dirty_price(0.06, 8.0, "2031-06-15", st, 1), 108.4247, places=4)
        # a discount bond: 5% 10-year semi-annual at 6% = 92.5613
        self.assertAlmostEqual(Y.ytm(92.5613, 5.0, "2036-06-15", st, 2), 6.0, places=4)
        # zero coupon: 100 / 1.025^20
        self.assertAlmostEqual(Y.ytm(100 / 1.025 ** 20, 0.0, "2036-06-15", st, 2), 5.0, places=5)

    def test_accrued_between_coupon_dates(self):
        st = dt.date(2026, 4, 15)                                     # 90 days into the 181-day Jan 15 - Jul 15 period
        self.assertAlmostEqual(Y.accrued(6.0, "2031-07-15", st, 2), 3.0 * 90 / 181, places=9)
        clean = Y.clean_price(0.07, 6.0, "2031-07-15", st, 2)
        self.assertAlmostEqual(Y.ytm(clean, 6.0, "2031-07-15", st, 2), 7.0, places=6)
        # a clean price of 100 between coupon dates yields a hair under the coupon only through compounding
        self.assertAlmostEqual(Y.ytm(100.0, 6.0, "2031-07-15", st, 2), 6.0, delta=0.01)

    def test_dates_and_guards(self):
        self.assertEqual(Y.settle_date("2026-10-16"), dt.date(2026, 10, 20))     # Fri + 2 business days
        self.assertEqual(Y.settle_date("2026-10-14"), dt.date(2026, 10, 16))
        prev, nxt = Y.schedule(dt.date(2030, 2, 28), dt.date(2029, 6, 1), 2)  # month-end maturity keeps month ends
        self.assertEqual((prev, nxt), (dt.date(2029, 2, 28), [dt.date(2029, 8, 31), dt.date(2030, 2, 28)]))
        self.assertIsNone(Y.ytm(99.0, 5.0, "2026-10-22", dt.date(2026, 10, 20), 2))   # < 1 week left
        self.assertIsNone(Y.ytm(1000.0, 5.0, "2030-10-20", dt.date(2026, 10, 20), 2))  # no root
        self.assertEqual(Y.freq_of("annual", "USD"), 1)
        self.assertEqual(Y.freq_of(None, "EUR"), 1)
        self.assertEqual(Y.freq_of(None, "USD"), 2)
        self.assertIsNone(Y.freq_of("pays-at-maturity", "USD"))

    def test_why_not(self):
        st = dt.date(2026, 10, 20)
        ok = dict(price=98.0, coupon=5.0, maturity="2031-10-20", settle=st)
        w = lambda **k: Y.why_not(**{**ok, **k})     # noqa: E731
        self.assertIsNone(w())
        self.assertIsNone(w(cfi="DBFNGR"))
        self.assertEqual(w(conv=True), "convertible")
        self.assertEqual(w(price=35.0), "price")
        self.assertEqual(w(cfi="DBVNGR"), "not_fixed")
        self.assertEqual(w(desc="Bank FRN 01-MAR-2032"), "floating")
        self.assertEqual(w(flags=["FRN"]), "floating")
        self.assertEqual(w(desc="American Airlines Pass Through Trust 3.2% 2029"), "pass_through")
        self.assertEqual(w(desc="Carlsberg 4.37% PERP"), "terms")
        self.assertEqual(w(maturity=None), "terms")
        self.assertEqual(w(maturity="2026-12-01"), "short")
        self.assertEqual(w(coupon=None), "terms")

    def test_government_curve_like_the_chart(self):
        cb = {"ccy_gov": {"USD": ["US"], "EUR": ["DE"]}, "treasury": {"US02Y": 3.5, "US10Y": 4.5},
              "curves": {"DE02Y": {"y": 2.0}, "DE10Y": 2.8}}
        us = Y.gov_points(cb, "USD")
        self.assertEqual(us, [(2, 3.5), (10, 4.5)])
        self.assertAlmostEqual(Y.curve_at(us, 6), 4.0)
        self.assertEqual((Y.curve_at(us, 1), Y.curve_at(us, 30)), (3.5, 4.5))     # flat beyond the ends
        self.assertEqual(Y.gov_points(cb, "EUR"), [(2, 2.0), (10, 2.8)])
        self.assertEqual(Y.gov_points(cb, "GBP"), [])

    def test_against_tradingview(self):
        """50 random TradingView bonds whose yield to worst is the yield to maturity: our solver from TradingView's own
        close, coupon, maturity and frequency must land within a few bp (seen 2026-10-19: median 0.55, p90 2.1, max 3.9)."""
        fx = json.loads((HERE / "fixtures" / "tv_ytw_sample.json").read_text())
        st = Y.settle_date(fx["as_of"])
        err = sorted(abs(Y.ytm(r["price"], r["coupon"], r["maturity"], st, Y.freq_of(r["freq"], r["ccy"])) - r["ytw"]) * 100
                     for r in fx["rows"])
        self.assertEqual(len(err), 50)
        self.assertLess(statistics.median(err), 1.5)
        self.assertLess(err[int(0.9 * len(err))], 5.0)
        self.assertLess(err[-1], 10.0)


if __name__ == "__main__":
    unittest.main()
