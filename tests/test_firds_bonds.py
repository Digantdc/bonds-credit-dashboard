"""Offline tests for pipeline/firds_bonds.py (no network): small FIRDS full/delta XML, GLEIF rr / ISIN-LEI /
MIC-LEI CSV fixtures are generated into a temp dir as zips, parsed into a temp sqlite, then resolved/exported
with the network calls stubbed out.

Run: python3 -m pytest -q tests/test_firds_bonds.py
"""
import json
import sqlite3
import sys
import tempfile
import types
import unittest
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import firds_bonds as fb  # noqa: E402

TODAY = "2026-10-14"
NS = "urn:iso:std:iso:20022:tech:xsd:auth.017.001.02"
CRWV, CRWV_SUB = "984500511DP2B6186053", "984500AAAAAAAAAAAA01"
VENUE = "549300TTHIODYMGND828"          # a venue operator (MarketAxess-like)
PARENT_UP = "PARENTUPXXXXXXXXXX99"      # CRWV's own parent: must never be walked
OTHER = "OTHERISSUERXXXXXXX01"
MKTX_LEI = "MKTXLEIXXXXXXXXXXX01"


def rec(isin, name, cfi, lei, mic, mat=None, cpn=None, amt=None, ccy="USD", term=None, frn=False, tag="RefData"):
    debt = ""
    if mat or cpn is not None or amt or frn:
        rate = (f"<IntrstRate><Fxd>{cpn}</Fxd></IntrstRate>" if cpn is not None else
                "<IntrstRate><Fltg><RefRate><Indx>SOFR</Indx></RefRate><Term><Unit>MNTH</Unit><Val>3</Val></Term>"
                "<BsisPtSprd>150</BsisPtSprd></Fltg></IntrstRate>" if frn else "")
        debt = ("<DebtInstrmAttrbts>" + (f'<TtlIssdNmnlAmt Ccy="{ccy}">{amt}</TtlIssdNmnlAmt>' if amt else "") +
                (f"<MtrtyDt>{mat}</MtrtyDt>" if mat else "") + rate + "<DebtSnrty>SNDB</DebtSnrty></DebtInstrmAttrbts>")
    tv = f"<TradgVnRltdAttrbts><Id>{mic}</Id><IssrReq>false</IssrReq>" + \
         (f"<TermntnDt>{term}T23:59:59Z</TermntnDt>" if term else "") + "</TradgVnRltdAttrbts>"
    return (f"<{tag}><FinInstrmGnlAttrbts><Id>{isin}</Id><FullNm>{name}</FullNm><ShrtNm>x</ShrtNm>"
            f"<ClssfctnTp>{cfi}</ClssfctnTp><NtnlCcy>{ccy}</NtnlCcy></FinInstrmGnlAttrbts><Issr>{lei}</Issr>"
            f"{tv}{debt}<TechAttrbts><RlvntCmptntAuthrty>NL</RlvntCmptntAuthrty></TechAttrbts></{tag}>")


def full_xml(records):
    return ('<?xml version="1.0" encoding="UTF-8"?><BizData xmlns="urn:iso:std:iso:20022:tech:xsd:head.003.001.01">'
            f'<Pyld><Document xmlns="{NS}"><FinInstrmRptgRefDataRpt><RptHdr><RptgPrd>x</RptgPrd></RptHdr>'
            + "".join(records) + "</FinInstrmRptgRefDataRpt></Document></Pyld></BizData>")


def delta_xml(records):
    return ('<?xml version="1.0" encoding="UTF-8"?><BizData><Pyld>'
            f'<Document xmlns="{NS}"><FinInstrmRptgRefDataDltaRpt><RptHdr>x</RptHdr>'
            + "".join(f"<FinInstrm>{r}</FinInstrm>" for r in records) + "</FinInstrmRptgRefDataDltaRpt></Document></Pyld></BizData>")


def make_zip(path, member, text):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(member, text)
    return path


ESMA_RECORDS = [
    # CoreWeave 9.25% 2030 144A: issuer on one venue, venue operator LEI on another
    rec("US21873SAB43", "COREWEAVE INC 9.25% 06/01/2030 (144a)", "DBFUFR", CRWV, "MANL", "2030-06-01", 9.25, 2e9),
    rec("US21873SAB43", "COREWEAVE INC 9.25% 06/01/2030 (144a)", "DBFUFR", VENUE, "BTFE", "2030-06-01", 9.25, 2e9),
    # Reg S twin (CINS) of the same note
    rec("USU2069EAA83", "COREWEAVE INC 9.25% 06/01/2030", "DBFUFR", CRWV, "STUB", "2030-06-01", 9.25, 2e9),
    # finance sub, EUR note
    rec("XS3333139288", "COREWEAVE FIN 8.5% 2032", "DTFUFB", CRWV_SUB, "XLUX", "2032-03-01", 8.5, 7.5e8, "EUR"),
    # convertible
    rec("US21873SAD09", "COREWEAVE INC 1.75% CV 2031", "DCFUFR", CRWV, "FRAA", "2031-12-01", 1.75, 2.5e9),
    # structured note (dropped), money market (dropped)
    rec("XS9999999991", "CRWV LINKED NOTE", "DSXXXX", CRWV_SUB, "XLUX", "2028-01-01", None, 5e8),
    rec("XS9999999992", "CRWV CP", "DYXXXX", CRWV_SUB, "XLUX", "2027-01-01", None, 5e8),
    # matured, small, called perp (terminated everywhere), FRN
    rec("XS1111111111", "COREWEAVE OLD 5% 2025", "DBFUFR", CRWV, "XLUX", "2025-01-01", 5.0, 5e8),
    rec("XS2222222222", "COREWEAVE TINY 4% 2029", "DBFUFR", CRWV, "XLUX", "2029-01-01", 4.0, 1e6, "EUR"),
    rec("XS3333333333", "COREWEAVE PERP", "DBFUPR", CRWV, "XLUX", None, 7.0, 5e8, term="2026-01-01"),
    rec("XS4444444444", "COREWEAVE FRN 2029", "DBVUFR", CRWV, "XLUX", "2029-05-01", None, 5e8, frn=True),
    # someone else's bond filed under the venue operator's LEI only (MarketAxess trap)
    rec("US12189LAJ08", "BURLINGTON NORTH SANTA FE 3.25 2027", "DBFUFR", VENUE, "MAEL", "2027-06-15", 3.25, 5e8),
    # a bond of the parent above CoreWeave (must not reach CRWV)
    rec("XS5555555555", "PARENT UP 3% 2030", "DBFUFR", PARENT_UP, "XLUX", "2030-01-01", 3.0, 5e8),
    # bond of an unrelated issuer
    rec("XS6666666666", "OTHER CO 3% 2030", "DBFUFR", OTHER, "XLUX", "2030-01-01", 3.0, 5e8),
]
FCA_RECORDS = [
    rec("XS3333139288", "COREWEAVE FIN 8.5% 2032", "DTFUFB", CRWV_SUB, "XLON", "2032-03-01", 8.5, 7.5e8, "EUR"),
    rec("XS7777777777", "COREWEAVE GBP 7% 2031", "DBFUFR", CRWV, "XLON", "2031-01-01", 7.0, 4e8, "GBP"),
]
DELTA_RECORDS = [
    rec("XS8888888888", "COREWEAVE NEW 6% 2033", "DBFUFR", CRWV, "XLUX", "2033-01-01", 6.0, 1e9, tag="NewRcrd"),
    rec("XS4444444444", "COREWEAVE FRN 2029", "DBVUFR", CRWV, "XLUX", "2029-05-01", None, 6e8, frn=True,
        tag="ModfdRcrd"),
    rec("XS6666666666", "OTHER CO 3% 2030", "DBFUFR", OTHER, "XLUX", "2030-01-01", 3.0, 5e8, term="2026-10-01",
        tag="TermntdRcrd"),
    rec("US21873SAD09", "COREWEAVE INC 1.75% CV 2031", "DCFUFR", CRWV, "FRAA", tag="CancRcrd"),
    rec("EQUITY000001", "SOME SHARE", "ESVUFR", CRWV, "XETR", tag="NewRcrd"),
]
RR_CSV = ("Relationship.StartNode.NodeID,Relationship.StartNode.NodeIDType,Relationship.EndNode.NodeID,"
          "Relationship.EndNode.NodeIDType,Relationship.RelationshipType,Relationship.RelationshipStatus,"
          "Registration.RegistrationStatus\n"
          f"{CRWV_SUB},LEI,{CRWV},LEI,IS_DIRECTLY_CONSOLIDATED_BY,ACTIVE,PUBLISHED\n"
          f"{CRWV_SUB},LEI,{CRWV},LEI,IS_ULTIMATELY_CONSOLIDATED_BY,ACTIVE,PUBLISHED\n"
          f"{CRWV},LEI,{PARENT_UP},LEI,IS_ULTIMATELY_CONSOLIDATED_BY,ACTIVE,PUBLISHED\n"
          f"{VENUE},LEI,{MKTX_LEI},LEI,IS_DIRECTLY_CONSOLIDATED_BY,ACTIVE,PUBLISHED\n"
          f"FUNDXXXXXXXXXXXXXX01,LEI,{CRWV},LEI,IS_FUND-MANAGED_BY,ACTIVE,PUBLISHED\n"
          f"OLDSUBXXXXXXXXXXXX01,LEI,{CRWV},LEI,IS_DIRECTLY_CONSOLIDATED_BY,INACTIVE,PUBLISHED\n")
ISIN_LEI_CSV = (f"LEI,ISIN\n{CRWV},US21873C1007\n{CRWV},US21873SAB43\n{CRWV_SUB},US21873SZZ99\n"
                f"{CRWV_SUB},US21873SYY88\n{OTHER},XS6666666666\n")
MIC_LEI_CSV = f"MIC,OPERATING MIC,LEI,LEGAL ENTITY NAME\nMAEL,MAEL,{VENUE},MarketAxess Europe Ltd\n"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        t = Path(cls.tmp.name)
        cls.esma = make_zip(t / "FULINS_D_20261010_01of01.zip", "FULINS_D_20261010_01of01.xml", full_xml(ESMA_RECORDS))
        cls.fca = make_zip(t / "FULINS_D_20261010_01of01_fca.zip", "FULINS_D.xml", full_xml(FCA_RECORDS))
        cls.delta = make_zip(t / "DLTINS_20261013_01of01.zip", "DLTINS.xml", delta_xml(DELTA_RECORDS))
        cls.rr = make_zip(t / "rr.csv.zip", "rr.csv", RR_CSV)
        cls.il = make_zip(t / "isin-lei.zip", "isin-lei.csv", ISIN_LEI_CSV)
        cls.ml = make_zip(t / "LEI-MIC.zip", "LEI-MIC.csv", MIC_LEI_CSV)
        cls.db = t / "firds.sqlite"
        con = fb.db_connect(cls.db)
        with con:
            fb.load_mic_lei(con, cls.ml)
            fb.load_rr(con, cls.rr)
            fb.load_isin_lei(con, cls.il)
            cls.st_esma = fb.load_firds_zip(con, "esma", cls.esma)
            cls.st_fca = fb.load_firds_zip(con, "fca", cls.fca)
            cls.st_delta = fb.load_firds_zip(con, "esma", cls.delta, delta=True)
        cls.con = con

    @classmethod
    def tearDownClass(cls):
        cls.con.close()
        cls.tmp.cleanup()


class TestParse(Base):
    def test_record_fields(self):
        with zipfile.ZipFile(self.esma) as z, z.open(z.namelist()[0]) as raw:
            recs = [r for _, r in fb.iter_records(raw)]
        self.assertEqual(len(recs), len(ESMA_RECORDS))
        r = recs[0]
        self.assertEqual((r["isin"], r["cfi"], r["lei"], r["mic"], r["mat"], r["cpn"], r["amt"], r["amt_ccy"]),
                         ("US21873SAB43", "DBFUFR", CRWV, "MANL", "2030-06-01", 9.25, 2e9, "USD"))
        frn = [x for x in recs if x["isin"] == "XS4444444444"][0]
        self.assertEqual(frn["frn"], "SOFR 3M +150bp")
        self.assertNotIn("cpn", frn)

    def test_dedupe_and_venues(self):
        n = self.con.execute("SELECT COUNT(*) FROM inst_esma WHERE isin='US21873SAB43'").fetchone()[0]
        self.assertEqual(n, 1)
        v = self.con.execute("SELECT mic, lei FROM venue_esma WHERE isin='US21873SAB43' ORDER BY mic").fetchall()
        self.assertEqual(v, [("BTFE", VENUE), ("MANL", CRWV)])
        # structured / money-market rows keep a slim inst row but no venue rows and no name
        r = self.con.execute("SELECT name, lei FROM inst_esma WHERE isin='XS9999999991'").fetchone()
        self.assertEqual(r, (None, CRWV_SUB))
        self.assertIsNone(self.con.execute("SELECT 1 FROM venue_esma WHERE isin='XS9999999991'").fetchone())

    def test_delta_applied(self):
        self.assertEqual(self.st_delta["NewRcrd"], 1)            # the equity record is not debt
        self.assertEqual(self.st_delta["non_debt"], 1)
        self.assertIsNotNone(self.con.execute("SELECT 1 FROM inst_esma WHERE isin='XS8888888888'").fetchone())
        self.assertEqual(self.con.execute("SELECT amt FROM inst_esma WHERE isin='XS4444444444'").fetchone()[0], 6e8)
        self.assertEqual(self.con.execute("SELECT term FROM venue_esma WHERE isin='XS6666666666'").fetchone()[0],
                         "2026-10-01")
        # the cancelled convertible lost its only venue -> instrument removed
        self.assertIsNone(self.con.execute("SELECT 1 FROM inst_esma WHERE isin='US21873SAD09'").fetchone())

    def test_gleif_tables(self):
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM rr").fetchone()[0], 4)   # fund + inactive skipped
        self.assertEqual(self.con.execute("SELECT lei FROM isin_lei WHERE isin='US21873C1007'").fetchone()[0], CRWV)
        self.assertEqual(fb.venue_leis(self.con), {VENUE})

    def test_refuses_dtd(self):
        import io
        with self.assertRaises(ValueError):
            fb._Head(io.BytesIO(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>'))

    def test_refuses_unapproved_host(self):
        with self.assertRaises(ValueError):
            fb.fetch_file("https://example.com/FULINS_D_20261010_01of04.zip", Path(self.tmp.name) / "x.zip")

    def test_complete_sets(self):
        nl = [("FULINS_D_20261010_01of02.zip", "u1"), ("FULINS_D_20261010_02of02.zip", "u2"),
              ("FULINS_D_20261017_01of02.zip", "u3"), ("DLTINS_20261013_01of01.zip", "u4")]
        self.assertEqual(list(fb._complete_sets(nl, "FULINS_D")), ["20261010"])   # 17th incomplete
        self.assertEqual(list(fb._complete_sets(nl, "DLTINS")), ["20261013"])


class TestRules(Base):
    def test_group_never_walks_up(self):
        direct, ult, has_parent = fb.load_rr_maps(self.con)
        g = fb.build_group(CRWV, direct, ult)
        self.assertEqual(g, {CRWV: "self", CRWV_SUB: "direct"})
        self.assertNotIn(PARENT_UP, g)
        self.assertIn(CRWV, has_parent)

    def test_issuer_of_skips_venue(self):
        vm = fb.venue_mics(self.con)
        self.assertEqual(vm, {VENUE: {"MAEL"}})
        r = fb.instrument(self.con, "US21873SAB43")
        self.assertEqual(fb.issuer_of(r, vm), (CRWV, False))
        r = fb.instrument(self.con, "US12189LAJ08")       # filed by the venue under its own LEI on its own MIC
        self.assertEqual(fb.issuer_of(r, vm), (VENUE, True))
        # the same operator named as issuer by an independent venue counts as a genuine filing
        self.assertEqual(fb.issuer_of({"venues": [("esma", "XLON", VENUE, None)]}, vm), (VENUE, False))
        # ... unless the operator is a known misfiler: then the real issuer wins even when outnumbered
        rec2 = {"venues": [("esma", "MANL", OTHER, None), ("esma", "BTFE", OTHER, None), ("esma", "XLUX", CRWV, None)]}
        self.assertEqual(fb.issuer_of(rec2, vm), (OTHER, False))
        self.assertEqual(fb.issuer_of(rec2, vm, {OTHER}), (CRWV, False))

    def test_misfilers(self):
        con = fb.db_connect(Path(self.tmp.name) / "mis.sqlite")
        with con:
            for i in range(12):   # a broker 'issuing' 12 bonds of 12 different companies
                isin = f"XS00000000{i:02d}"
                con.execute("INSERT INTO inst_esma VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (isin, "DBFUFR", "USD", chr(65 + i) * 3 + " 5 01/01/30", "2030-01-01", 5.0, None, 1e9, "USD", None,
                             OTHER))
                con.execute("INSERT INTO venue_esma VALUES(?,?,?,?)", (isin, "BTFE", OTHER, None))
            for i in range(12):   # a genuine issuer
                isin = f"XS10000000{i:02d}"
                con.execute("INSERT INTO inst_esma VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (isin, "DTFUFB", "EUR", f"CRWV {i} 01/01/30", "2030-01-01", 5.0, None, 1e9, "EUR", None, CRWV))
                con.execute("INSERT INTO venue_esma VALUES(?,?,?,?)", (isin, "XLUX", CRWV, None))
        self.assertEqual(set(fb.misfilers(con, {})), {OTHER})
        con.close()

    def test_classify(self):
        fx = {"USD": 1.0, "EUR": 1.1, "GBP": 1.3}
        get = lambda i: fb.instrument(self.con, i)  # noqa: E731
        self.assertIsNone(fb.classify(get("US21873SAB43"), False, True, fx, TODAY))
        self.assertEqual(fb.classify(get("XS9999999991"), False, True, fx, TODAY), "cfi_DS")
        self.assertEqual(fb.classify(get("XS9999999992"), False, True, fx, TODAY), "cfi_DY")
        self.assertEqual(fb.classify(get("XS1111111111"), False, True, fx, TODAY), "matured")
        self.assertEqual(fb.classify(get("XS2222222222"), False, True, fx, TODAY), "small")
        self.assertEqual(fb.classify(get("XS3333333333"), False, True, fx, TODAY), "terminated")
        self.assertEqual(fb.classify(get("US12189LAJ08"), True, False, fx, TODAY), "venue_lei")
        self.assertIsNone(fb.classify(get("XS4444444444"), False, True, fx, TODAY))

    def test_merge_esma_fca(self):
        r = fb.instrument(self.con, "XS3333139288")
        self.assertEqual(r["srcs"], ["esma", "fca"])
        self.assertEqual(sorted(v[1] for v in r["venues"]), ["XLON", "XLUX"])

    def test_flags_and_twins(self):
        r = fb.instrument(self.con, "US21873SAB43")
        self.assertIn("144A", fb.flags_for(r, "US21873SAB43"))
        self.assertEqual(fb.flags_for(fb.instrument(self.con, "USU2069EAA83"), "USU2069EAA83"), ["RegS"])
        self.assertIn("FRN", fb.flags_for(fb.instrument(self.con, "XS4444444444"), "XS4444444444"))
        rows = [{"isin": "US21873SAB99", "issuer_key": CRWV, "coupon": 9.0, "maturity": "2031-01-01", "flags": []},
                {"isin": "USU2069EAB66", "issuer_key": CRWV, "coupon": 9.0, "maturity": "2031-01-01", "flags": ["RegS"]}]
        fb.mark_144a_twins(rows)
        self.assertEqual(rows[0]["flags"], ["144A"])

    def test_names(self):
        self.assertTrue(fb.names_match("CoreWeave, Inc. Class A", ["COREWEAVE, INC."]))
        self.assertFalse(fb.names_match("Taiwan Semiconductor Manufacturing", ["CITIBANK, N.A."]))
        self.assertEqual(fb.brand_tokens("TSMC Arizona Corporation"), "tsmc")
        self.assertEqual(fb.brand_tokens("Bank of China Limited"), "")
        self.assertEqual(fb._norm("Deutsche Börse AG"), "deutsche borse")
        self.assertEqual(fb.cusip_of("US21873SAB43"), "21873SAB4")
        self.assertIsNone(fb.cusip_of("XS3333139288"))


class TestExport(Base):
    """resolve + export end to end against the fixture DB, with GLEIF/ESMA/TV calls stubbed."""

    def setUp(self):
        t = Path(self.tmp.name)
        self.saved = {k: getattr(fb, k) for k in ("DB_F", "COMPANY_LEI_F", "GROUP_F", "OUT_F", "QA_F", "ROTATION_F",
                                                  "BASELINE_F", "IBKR_F", "DATA", "PROGRESS_F", "OVR_F", "TODAY",
                                                  "gleif_names", "tv_equity", "firds_equity_leis", "name_search",
                                                  "gleif_exception", "tv_confirm", "fx_table", "LOG_F",
                                                  "IB_CONIDS_F", "IB_EXTRA_F")}
        fb.IB_CONIDS_F, fb.IB_EXTRA_F = t / "conids.json", t / "extra_isins.json"
        fb.DB_F, fb.COMPANY_LEI_F, fb.GROUP_F = self.db, t / "company_lei.json", t / "group_leis.json"
        fb.OUT_F, fb.QA_F, fb.PROGRESS_F, fb.LOG_F = t / "firds.json", t / "qa.json", t / "progress.json", t / "x.log"
        fb.ROTATION_F, fb.BASELINE_F, fb.IBKR_F, fb.OVR_F = t / "rotation.json", t / "base.json", t / "ibkr.json", t / "ovr.json"
        fb.DATA, fb.TODAY = t, TODAY
        (t / "rotation.json").write_text(json.dumps({"rows": [
            {"symbol": "CRWV", "region": "United States", "name": "CoreWeave, Inc.", "mcap": 5e10},
            {"symbol": "MKTX", "region": "United States", "name": "MarketAxess Holdings Inc.", "mcap": 7e9}]}))
        (t / "base.json").write_text(json.dumps({"rows": {"CRWV": {"n": 2}}}))
        (t / "ibkr.json").write_text(json.dumps({"rows": [
            {"isin": "US21873SZZ99", "coupon": 9.75, "maturity": "2031-06-01", "ccy": "USD", "desc": "CRWV 9 3/4 06/01/31"}]}))
        names = {CRWV: "COREWEAVE, INC.", CRWV_SUB: "CoreWeave Finance Ltd", VENUE: "MarketAxess Europe Ltd",
                 MKTX_LEI: "MarketAxess Holdings Inc."}
        fb.gleif_names = lambda con, leis, max_age_days=30: {
            x: {"name": names.get(x, x), "country": "US", "status": "ACTIVE", "other": []} for x in leis}
        fb.tv_equity = lambda con, comps, max_age_days=6: {"CRWV": {"isin": "US21873C1007"},
                                                           "MKTX": {"isin": "US57060D1081"}}
        fb.firds_equity_leis = lambda con, isins, vleis: {"US57060D1081": Counter({MKTX_LEI: 3})}
        fb.name_search = lambda con, comp, tv: (None, None)
        fb.gleif_exception = lambda con, lei: ""
        fb.tv_confirm = lambda con, isins, max_age_days=6: {}
        fb.fx_table = lambda extra=(): {"USD": 1.0, "EUR": 1.1, "GBP": 1.3}

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(fb, k, v)

    def test_end_to_end(self):
        orig = fb.load_cockpit
        fb.load_cockpit = lambda: [dict(r, tv=r["symbol"]) for r in json.loads(fb.ROTATION_F.read_text())["rows"]]
        try:
            fb.cmd_resolve(types.SimpleNamespace(name_budget=None))
            lei = json.loads(fb.COMPANY_LEI_F.read_text())
            self.assertEqual(lei["CRWV"]["lei"], CRWV)
            self.assertEqual(lei["CRWV"]["method"], "gleif_isin")
            groups = json.loads(fb.GROUP_F.read_text())
            self.assertEqual(set(groups[CRWV]), {CRWV, CRWV_SUB})
            fb.cmd_export(types.SimpleNamespace(no_tv=True))
        finally:
            fb.load_cockpit = orig
        out = json.loads(fb.OUT_F.read_text())
        rows = {r["isin"]: r for r in out["rows"] if r["ck"] == "CRWV"}
        self.assertEqual(sorted(rows), sorted(["US21873SAB43", "USU2069EAA83", "XS3333139288", "XS4444444444",
                                               "XS7777777777", "XS8888888888", "US21873SZZ99"]))
        r = rows["US21873SAB43"]
        self.assertEqual((r["issuer_key"], r["coupon"], r["maturity"], r["cusip"], r["amount_usd"], r["type"]),
                         (CRWV, 9.25, "2030-06-01", "21873SAB4", 2000000000, "DBFUFR"))
        self.assertIn("144A", r["flags"])
        self.assertEqual(rows["XS3333139288"]["match"], "direct")
        self.assertEqual(rows["XS3333139288"]["src"], "esma+fca")
        self.assertEqual(rows["US21873SZZ99"]["src"], "gleif+ibkr")
        self.assertEqual((rows["US21873SZZ99"]["confirmed"], rows["US21873SZZ99"]["confirmed_by"]), (TODAY, "ibkr_crawl"))
        self.assertEqual(json.loads(fb.IB_EXTRA_F.read_text())["isins"], [])     # IBKR-confirmed: no IB lookup due
        self.assertIsNone(r["price"])
        d = out["meta"]["drops"]
        self.assertEqual((d["cfi_DS"], d["cfi_DY"], d["matured"], d["small"], d["terminated"]), (1, 1, 1, 1, 1))
        # MKTX's group holds the venue operator: the BNSF misfile is dropped, CoreWeave's bond is not borrowed
        self.assertNotIn("MKTX", {r["ck"] for r in out["rows"]})
        self.assertEqual(d["venue_lei"], 1)
        self.assertEqual(set(groups[MKTX_LEI]), {MKTX_LEI, VENUE})
        self.assertEqual(out["meta"]["licence"], "source: ESMA / FCA FIRDS; GLEIF CC0")
        qa = json.loads(fb.QA_F.read_text())
        self.assertEqual(qa["export"]["by_market"]["United States"]["with_firds"], 1)


class TestGapConfirm(unittest.TestCase):
    """gap-fill confirmations age out of the carry; an IB contract definition re-confirms (12-18)."""

    def setUp(self):
        self.doc = {"meta": {"generated": "2026-10-15T09:00:00Z"}, "rows": [
            {"isin": "US0000000AA1", "src": "gleif+tv", "issuer_key": "L1", "coupon": 5.0, "maturity": "2059-01-01",
             "ccy": "USD", "amount": 100e6, "amount_ccy": "USD", "desc": "A 5% 2059"},
            {"isin": "US0000000BB2", "src": "gleif+tv", "issuer_key": "L1", "coupon": 5.35, "maturity": "2066-01-01",
             "ccy": "USD", "amount": 100e6, "amount_ccy": "USD", "desc": "B 5.35% 2066", "tv_confirmed": "2026-10-15"},
            {"isin": "XS0000000CC3", "src": "esma", "issuer_key": "L1", "maturity": "2030-01-01"}]}
        self.gap = {"US0000000AA1": {"L1"}, "US0000000BB2": {"L1"}}

    def carry(self, today, ib_def=None):
        drop = Counter()
        out, n = fb.carry_gap_rows([self.doc], self.gap, {}, set(), {"USD": 1.0}, {}, ib_def or {}, drop, today=today)
        return {i: rec for i, rec, _ in out}, drop, n

    def test_carry_until_the_age_limit(self):
        got, drop, n = self.carry("2026-12-19")
        self.assertEqual((sorted(got), n, dict(drop)), (["US0000000AA1", "US0000000BB2"], 2, {}))
        self.assertEqual((got["US0000000AA1"]["confirmed"], got["US0000000AA1"]["confirmed_by"]),
                         ("2026-10-15", "tv_screener"))                  # no date of its own: the file's day
        got, drop, _ = self.carry("2027-04-14")                           # 181 days after TradingView listed them
        self.assertEqual((got, drop["carry_expired"]), ({}, 2))

    def test_ib_definition_re_confirms(self):
        got, _, _ = self.carry("2027-04-14", {"US0000000BB2": "2026-12-21"})
        self.assertEqual(sorted(got), ["US0000000BB2"])
        r = got["US0000000BB2"]
        self.assertEqual((r["confirmed"], r["confirmed_by"], r["tv_confirmed"]),
                         ("2026-12-21", "ib_definition", "2026-10-15"))
        self.assertEqual(fb.gap_confirmation("2026-12-01", "tv_screener", "2026-11-19"), ("2026-12-01", "tv_screener"))

    def test_carry_rules_unchanged(self):
        self.gap.pop("US0000000AA1")                                      # GLEIF no longer maps it to a group LEI
        got, drop, _ = self.carry("2026-12-19")
        self.assertEqual((sorted(got), drop["carry_not_gap"]), (["US0000000BB2"], 1))
        _, drop, _ = self.carry("2066-06-01")
        self.assertEqual(drop["carry_matured"], 1)

    def test_ib_definitions_and_extras(self):
        with tempfile.TemporaryDirectory() as td:
            c = Path(td) / "conids.json"
            c.write_text(json.dumps({"isins": {"A": {"s": "ok", "c": 1, "at": "2026-11-19"},
                                               "B": {"s": "none", "at": "2026-11-19"},
                                               "C": {"s": "error", "e": "timeout", "at": "2026-11-19"}}}))
            self.assertEqual(fb.ib_definitions(c), {"A": "2026-11-19"})
            x = Path(td) / "extra_isins.json"
            rows = [("A", {"confirmed_by": "tv_screener"}, "L"), ("B", {"confirmed_by": "ib_definition"}, "L"),
                    ("C", {"confirmed_by": "ibkr_crawl"}, "L")]
            self.assertEqual(fb.write_ib_extras(rows, x), 2)
            self.assertEqual(json.loads(x.read_text())["isins"], ["A", "B"])


class TestHeuristics(unittest.TestCase):
    def test_structured_and_not_bond(self):
        self.assertTrue(fb.STRUCT_RE.search("HSBC BANK PLC Issue of USD 500,000,000 Index-linked Notes"))
        self.assertTrue(fb.STRUCT_RE.search("BBVA GLOBAL MARKETS Issue of USD 75,000,000 Callable Zero Coupon"))
        self.assertFalse(fb.STRUCT_RE.search("UK TSY 0 1/8% INFLATION-LINKED 2028"))
        self.assertFalse(fb.STRUCT_RE.search("SANTAN 2 7/8 07/14/33"))
        self.assertTrue(fb.NOT_BOND_RE.search("Strategy Inc 8 % Pfd Registered shs Series A"))
        self.assertFalse(fb.NOT_BOND_RE.search("F 7 1/2 08/20/32"))

    def test_maturity_from_name(self):
        self.assertEqual(fb.mat_from_name("PCG 6.05 03/01/34 BOND"), "2034-03-01")
        self.assertEqual(fb.mat_from_name("HSBC BANK PLC CALL ACC NTS 25/02/33"), "2033-02-25")
        self.assertIsNone(fb.mat_from_name("MUFG  1.030  1/15/23-49"))
        self.assertIsNone(fb.mat_from_name("BNP 7.45 PERP REGS"))

    def test_acronym_and_exclusions(self):
        self.assertEqual(fb.acronym("Taiwan Semiconductor Manufacturing Company Ltd."), "tsmc")
        self.assertEqual(fb.acronym("Bayerische Motoren Werke AG"), "bmw")
        self.assertEqual(fb.acronym("Oracle Corp"), "")
        self.assertTrue(fb.FAMILY_EXCLUDE.search(fb._norm("Mercer Field II CLO Ltd.")))
        self.assertTrue(fb.ROMAN_RE.search(fb._norm("ARLO XIV LIMITED")))
        self.assertEqual(fb._norm("Samsonite Finco S.à r.l."), "samsonite finco")


class TestNameFamily(unittest.TestCase):
    """build_groups: orphans (FIRDS bond issuers without a Level 2 parent) join a group by brand only with a
    non-public parent exception and a precise brand rule."""
    TSMC, TSMCP, AZ, DUKE, DUKER, CLO, MERC, SAMS, FINCO = (f"{k:X<20}"[:20] for k in (
        "TSMC", "TSMCP", "TSMCAZ", "DUKE", "DUKEREALTY", "MERCERCLO", "MERCER", "SAMSONITE", "SAMSFINCO"))

    def test_family(self):
        tmp = tempfile.TemporaryDirectory()
        con = fb.db_connect(Path(tmp.name) / "t.sqlite")
        con.execute("CREATE TABLE rr(child TEXT, parent TEXT, kind TEXT)")
        con.execute("INSERT INTO rr VALUES(?,?,?)", (self.TSMCP, self.TSMC, "D"))
        for o in (self.AZ, self.DUKER, self.CLO, self.FINCO):
            con.execute("INSERT INTO inst_esma VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (o[:12], "DBFUFR", "USD", "x", "2030-01-01", 5.0, None, 1e9, "USD", None, o))
            con.execute("INSERT INTO venue_esma VALUES(?,?,?,?)", (o[:12], "XLUX", o, None))
        names = {self.TSMC: ("台灣積體電路製造股份有限公司", "TW"), self.TSMCP: ("TSMC Partners, Ltd.", "VG"),
                 self.AZ: ("TSMC Arizona Corporation", "US"), self.DUKE: ("Duke Energy Corporation", "US"),
                 self.DUKER: ("Duke Realty Limited Partnership", "US"), self.MERC: ("Mercer International Inc.", "US"),
                 self.CLO: ("Mercer Field II CLO Ltd.", "KY"), self.SAMS: ("Samsonite International S.A.", "LU"),
                 self.FINCO: ("Samsonite Finco S.a r.l.", "LU")}
        saved = fb.gleif_names, fb.gleif_exception
        fb.gleif_names = lambda con, leis, max_age_days=30: {
            x: {"name": names[x][0], "country": names[x][1], "status": "ACTIVE", "other": []} for x in leis if x in names}
        fb.gleif_exception = lambda con, lei: "NON_PUBLIC"
        try:
            comps = [{"symbol": "2330.TW", "name": "Taiwan Semiconductor Manufacturing Company Ltd.", "tv": None},
                     {"symbol": "DUK", "name": "Duke Energy Corporation", "tv": None},
                     {"symbol": "MERC", "name": "Mercer International Inc.", "tv": None},
                     {"symbol": "1910.HK", "name": "Samsonite International S.A.", "tv": None}]
            res = {"2330.TW": {"lei": self.TSMC}, "DUK": {"lei": self.DUKE}, "MERC": {"lei": self.MERC},
                   "1910.HK": {"lei": self.SAMS}}
            groups, fam = fb.build_groups(con, res, comps)
        finally:
            fb.gleif_names, fb.gleif_exception = saved
            con.close()
            tmp.cleanup()
        self.assertEqual(groups[self.TSMC].get(self.AZ), "family")        # acronym of the company name
        self.assertEqual(groups[self.SAMS].get(self.FINCO), "family")     # company name + finance word
        self.assertNotIn(self.DUKER, groups[self.DUKE])                   # 'duke' alone is not enough
        self.assertNotIn(self.CLO, groups[self.MERC])                     # CLO vehicles never join by name


if __name__ == "__main__":
    unittest.main()
