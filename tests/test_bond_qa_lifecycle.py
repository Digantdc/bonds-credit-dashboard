"""Offline checks for the promote QA's lifecycle evidence (pipeline/bond_qa.py explain(): matured / redeemed /
amount_cut / reclassified / near_floor / same_terms / dual_line / line_retired / reattributed / IB family collapse,
and the evidence guards: full-file date, same-day TPEx pull, mass-removal void), the FIRDS export's size floor for
live bonds and its gated-screener guards (pipeline/firds_bonds.py), the IBKR collapsed-family hold
(pipeline/ibkr_bonds.py) and the evidence lines in bond_promote.py's report. No network: TradingView is stubbed and
every file lives in a temp dir.

Run: python3 -m pytest -q tests/test_bond_qa_lifecycle.py
"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import bond_qa as QA  # noqa: E402
import bond_promote as P  # noqa: E402
import firds_bonds as fb  # noqa: E402
import ibkr_bonds as ib  # noqa: E402

AS_OF = "2026-12-18"
FULL = "20261212"


def pack_bond(x, desc, face=None, src="firds"):
    """a live-pack bond tuple: slot 6 id, 7 desc, 10 out USD, 13 source (company_bonds.json meta.note)."""
    t = [None] * 18
    t[6], t[7], t[10], t[13] = x, desc, face, src
    return t


def loss(ck, x, reason="dropped:missing", desc="", **kw):
    return {"ck": ck, "id": x, "desc": desc, "src": "firds", "reason": reason, **kw}


def wj(p: Path, doc) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc))
    return p


class Tmp(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.t = Path(self._td.name)
        self.live = self.t / "live"
        self.cand = self.t / "cand"
        self.db = self.t / "firds.sqlite"
        self.tpex = self.t / "tpex"
        self.status = self.t / "line_status.json"
        wj(self.status, {"rows": {}})

    def tearDown(self):
        self._td.cleanup()

    def register(self, rows=(), venues=(), full=FULL):
        """a parsed ESMA register: rows (isin, name, amt, ccy, cfi), venues (isin, termination date)."""
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
        for s in ("esma", "fca"):
            con.execute(f"CREATE TABLE IF NOT EXISTS inst_{s}(isin TEXT, name TEXT, amt REAL, amt_ccy TEXT, ccy TEXT, "
                        f"cfi TEXT)")
            con.execute(f"CREATE TABLE IF NOT EXISTS venue_{s}(isin TEXT, term TEXT)")
        con.execute("INSERT OR REPLACE INTO meta VALUES('esma_full_date', ?)", (json.dumps(full),))
        con.executemany("INSERT INTO inst_esma VALUES(?,?,?,?,?,?)", [(i, n, a, c, c, cfi) for i, n, a, c, cfi in rows])
        con.executemany("INSERT INTO venue_esma VALUES(?,?)", list(venues))
        con.commit()
        con.close()

    def explain(self, lost, base_rows=None, master=None, names=("firds",), cand_meta=None, **kw):
        extra = [self.cand / f"{n}.json" for n in names]
        for p in extra:
            if not p.exists():
                wj(p, {"rows": []})
        meta = cand_meta if cand_meta is not None else {"firds": {"esma_full_date": FULL}}
        return QA.explain(lost, base_rows or {}, master or {"meta": {"fx": {"USD": [1.0, "x"]}}, "companies": {}},
                          AS_OF, self.live, extra, kw.get("lei_of"), kw.get("groups"), kw.get("issuer"), meta,
                          self.db, self.tpex, self.status)


class TestDatesAndCalls(unittest.TestCase):
    def test_called_on(self):
        self.assertEqual(QA.called_on("PNC 5.000 11/01/2026-49 CALLED 11/1/26 @100.000 PNC", AS_OF), "2026-11-01")
        self.assertIsNone(QA.called_on("XYZ 4.0 CALLED 1/15/27 @100", AS_OF))        # call date still ahead
        self.assertEqual(QA.called_on("XYZ 4.0 CALLED", AS_OF), "undated")
        self.assertEqual(QA.called_on("XYZ CALLED 13/45/26", AS_OF), "undated")
        self.assertIsNone(QA.called_on("RECALLED NOTE 2030", AS_OF))
        self.assertIsNone(QA.called_on(None, AS_OF))

    def test_desc_maturity(self):
        self.assertEqual(QA.desc_maturity("BperBanca FRN 28 10 2028 · 28-OCT-2028"), "2028-10-28")
        self.assertIsNone(QA.desc_maturity("5% perpetual"))


class TestFirdsEvidence(Tmp):
    def setUp(self):
        super().setUp()
        rows = [{"isin": f"XS00000000{k:02d}", "src": "esma", "ck": "A", "coupon": 4.0, "maturity": "2029-01-01",
                 "ccy": "USD", "amount": 75e6, "amount_ccy": "USD"} for k in range(8)]
        rows.append({"isin": "XS0000000099", "src": "esma", "ck": "A", "coupon": 4.0, "maturity": "2026-12-15",
                     "ccy": "USD", "amount": 75e6, "amount_ccy": "USD"})
        wj(self.live / "firds.json", {"rows": rows})
        self.register(rows=[("XS0000000001", "A 4 CALLED 11/1/26 @100", 75e6, "USD", "DBFTFB"),
                            ("XS0000000002", "A 4 CALLED 1/15/27 @100", 75e6, "USD", "DBFTFB"),
                            ("XS0000000003", "A 4 2029", 22e6, "USD", "DBFTFB"),
                            ("XS0000000004", "A 4 2029", 75e6, "USD", "DAVNGB"),
                            ("XS0000000005", "A 4 2029", 75e6, "USD", "DBFTFB")],
                      venues=[("XS0000000005", "2026-12-14"), ("XS0000000005", "2026-12-16")])

    def test_classes(self):
        lost = [loss("A", f"XS00000000{k:02d}") for k in range(6)] + [loss("A", "XS0000000099")]
        done = self.explain(lost)
        got = {x["id"]: x["reason"] for x in lost}
        self.assertEqual(got["XS0000000000"], "redeemed")                  # off the register
        self.assertEqual(got["XS0000000001"], "redeemed")                  # called on a past date
        self.assertEqual(got["XS0000000002"], "dropped:missing")           # call date ahead: still a live bond
        self.assertEqual(got["XS0000000003"], "amount_cut")
        self.assertEqual(got["XS0000000004"], "reclassified")
        self.assertEqual(got["XS0000000005"], "redeemed")                  # trading terminated on every venue
        self.assertEqual(got["XS0000000099"], "matured")
        self.assertEqual(done["redeemed"], 3)
        self.assertTrue(all(x.get("evidence") for x in lost if x["reason"] != "dropped:missing"))

    def test_other_full_file_is_no_evidence(self):
        lost = [loss("A", "XS0000000000")]
        self.explain(lost, cand_meta={"firds": {"esma_full_date": "20261205"}})
        self.assertEqual(lost[0]["reason"], "dropped:missing")

    def test_mass_removal_is_void(self):
        rows = [{"isin": f"XS1{k:09d}", "src": "esma", "ck": "A", "maturity": "2030-01-01", "ccy": "USD"}
                for k in range(QA.MASS_GONE_MIN + 5)]
        wj(self.live / "firds.json", {"rows": rows})
        lost = [loss("A", r["isin"]) for r in rows]
        self.explain(lost)
        self.assertEqual({x["reason"] for x in lost}, {"dropped:missing"})
        self.assertIn("partial pull", lost[0]["evidence"])

    def test_gap_fill_rows_never_use_the_register(self):
        wj(self.live / "firds.json", {"rows": [{"isin": "XS0000000000", "src": "gleif+tv", "ck": "A",
                                                "maturity": "2030-01-01", "ccy": "USD"}]})
        lost = [loss("A", "XS0000000000")]
        self.explain(lost)
        self.assertEqual(lost[0]["reason"], "dropped:missing")


class TestTaiwanEvidence(Tmp):
    def setUp(self):
        super().setUp()
        wj(self.live / "taiwan.json", {"rows": [{"local_code": c, "ck": "2455.TW", "maturity": "2029-01-23",
                                                 "ccy": "TWD"} for c in ("24552", "24553", "24554")]})

    def pull(self, day):
        wj(self.tpex / "ISSBD5.json", {"fetched": f"{day}T10:00:00", "data": [
            {"BondCode": "24553", "OutstandingAmount": "0", "Date": "20261212"},
            {"BondCode": "24554", "OutstandingAmount": "500000000"}]})

    def test_same_day_pull(self):
        self.pull("2026-12-13")
        lost = [loss("2455.TW", c) for c in ("24552", "24553", "24554")]
        self.explain(lost, names=("taiwan",), cand_meta={"taiwan": {"generated": "2026-12-13T10:01:10Z"}})
        self.assertEqual([x["reason"] for x in lost], ["redeemed", "redeemed", "dropped:missing"])

    def test_other_day_pull_is_no_evidence(self):
        self.pull("2026-12-06")
        lost = [loss("2455.TW", "24552")]
        self.explain(lost, names=("taiwan",), cand_meta={"taiwan": {"generated": "2026-12-13T10:01:10Z"}})
        self.assertEqual(lost[0]["reason"], "dropped:missing")


class TestIbkrAndTerms(Tmp):
    def test_family_collapse_is_named_not_explained(self):
        wj(self.live / "ibkr.json", {"rows": [{"isin": f"US0000000{k:03d}", "issuer_key": "NAVI", "ck": "NAVI",
                                               "maturity": "2030-01-01", "ccy": "USD"} for k in range(4)]})
        wj(self.cand / "ibkr.json", {"rows": [{"isin": "US0000000000", "issuer_key": "NAVI", "ck": "NAVI"}]})
        lost = [loss("NAVI", "US0000000001")]
        self.explain(lost, names=("ibkr",))
        self.assertEqual(lost[0]["reason"], "dropped:ibkr_family_collapsed")
        self.assertNotIn("dropped:ibkr_family_collapsed", QA.EXPLAINED)

    def test_same_terms_needs_a_new_id(self):
        old = {"isin": "US91359VAE74", "issuer_key": "UVE", "ck": "UVE", "coupon": 7.75, "maturity": "2031-06-30",
               "ccy": "USD"}
        new = dict(old, isin="US91359VAF40")
        master = {"meta": {"fx": {}}, "companies": {"UVE": {"bonds": {"US91359VAF40": {
            "isin": "US91359VAF40", "coupon": 7.75, "maturity": "2031-06-30", "ccy": "USD"}}}}}
        base = {"UVE": {"bonds": [pack_bond("US91359VAE74", "7.75% 30-JUN-2031", src="ibkr")]}}
        wj(self.live / "ibkr.json", {"rows": [old]})
        wj(self.cand / "ibkr.json", {"rows": [new]})
        lost = [loss("UVE", "US91359VAE74")]
        self.explain(lost, base, master, names=("ibkr",))
        self.assertEqual(lost[0]["reason"], "same_terms")
        wj(self.live / "ibkr.json", {"rows": [old, new]})                 # the id was live already: not new
        lost = [loss("UVE", "US91359VAE74")]
        self.explain(lost, base, master, names=("ibkr",))
        self.assertEqual(lost[0]["reason"], "dropped:missing")


class TestNearFloor(Tmp):
    def run_case(self, amount, ccy, face):
        wj(self.cand / "firds.json", {"rows": [{"isin": "NO0010996481", "amount": amount, "amount_ccy": ccy}]})
        base = {"SPOL.OL": {"bonds": [pack_bond("NO0010996481", "1.97% 27-APR-2027", face)]}}
        master = {"meta": {"fx": {"NOK": [0.09997, "x"], "USD": [1.0, "x"]}}, "companies": {}}
        lost = [loss("SPOL.OL", "NO0010996481", reason="dropped:under_usd50m")]
        self.explain(lost, base, master)
        return lost[0]

    def test_fx_move_across_the_floor(self):
        x = self.run_case(500e6, "NOK", 50_198_283)
        self.assertEqual(x["reason"], "near_floor")
        self.assertIn("50.20M in the live pack", x["evidence"])

    def test_not_fx(self):
        self.assertEqual(self.run_case(45e6, "USD", 50e6)["reason"], "dropped:under_usd50m")      # USD: no FX
        self.assertEqual(self.run_case(500e6, "NOK", None)["reason"], "dropped:under_usd50m")     # amount newly known
        self.assertEqual(self.run_case(400e6, "NOK", 50.2e6)["reason"], "dropped:under_usd50m")   # 20% fall

    def test_live_floor(self):
        """hysteresis (12-18): the pack may show a bond at LIVE_FLOOR..1 x USD 50M; an FX fall from there is still an
        FX move, a bond shown under the live floor or worth more than the pack's figure is not"""
        self.assertEqual(self.run_case(440e6, "NOK", 47e6)["reason"], "near_floor")              # 47.0 -> 44.0M
        self.assertEqual(self.run_case(440e6, "NOK", 44.5e6)["reason"], "dropped:under_usd50m")  # under 45M already
        self.assertEqual(self.run_case(500e6, "NOK", 47e6)["reason"], "dropped:under_usd50m")    # 47.0 -> 50.0M: a rise


class TestMoves(Tmp):
    def moved(self, frm="NWE", to="HZN", **kw):
        lost = [loss(frm, "US668074AA00", reason="moved", to=to)]
        self.explain(lost, names=(), cand_meta={}, **kw)
        return lost[0]

    def status_rows(self, rows):
        wj(self.status, {"rows": rows})

    def test_dual_line(self):
        x = self.moved("MGPI", "CASK", lei_of={"MGPI": "L1", "CASK": "L1"})
        self.assertEqual(x["reason"], "dual_line")

    def test_line_retired(self):
        self.status_rows({"NWE": {"st": "gone", "last": "2026-11-12"}})
        self.assertEqual(self.moved()["reason"], "line_retired")
        self.status_rows({"NWE": {"st": "moved", "to": "HZN", "last": "2026-11-12"}})
        self.assertEqual(self.moved()["reason"], "line_retired")

    def test_not_retired(self):
        self.status_rows({"NWE": {"st": "halted", "last": "2026-11-12"}})                   # a pause
        self.assertEqual(self.moved()["reason"], "moved")
        self.status_rows({"NWE": {"st": "moved", "to": "OTHER", "last": "2026-11-12"}})     # another successor
        self.assertEqual(self.moved()["reason"], "moved")
        self.status_rows({"NWE": {"st": "gone"}, "HZN": {"st": "gone"}})                    # target stopped too
        self.assertEqual(self.moved()["reason"], "moved")

    def test_reattributed(self):
        x = self.moved("SLM", "NAVI", lei_of={"SLM": "LS", "NAVI": "LN"}, groups={"LN": {"LX": 1}, "LS": {}},
                       issuer={"US668074AA00": "LX"})
        self.assertEqual(x["reason"], "reattributed")


class TestFirdsExportFloor(unittest.TestCase):
    REC = {"cfi": "DTFUFB", "mat": "2028-05-22", "venues": [], "amt": 78e6, "amt_ccy": "AUD",
           "name": "SUMIBK 4.01 05/22/28 BOND"}
    FX = {"AUD": 0.64026}                                      # USD 49.94M: under the floor at this file's FX

    def test_floor(self):
        self.assertEqual(fb.floor_usd(78e6, "AUD", (78e6, "AUD")), fb.EXPORT_FLOOR * fb.MIN_USD)
        self.assertEqual(fb.floor_usd(78e6, "AUD", None), fb.MIN_USD)
        self.assertEqual(fb.floor_usd(78e6, "AUD", (80e6, "AUD")), fb.MIN_USD)                 # amount changed
        self.assertEqual(fb.floor_usd(78e6, "AUD", (78e6, "USD")), fb.MIN_USD)

    def test_live_bond_survives_fx_noise(self):
        self.assertEqual(fb.classify(self.REC, False, True, self.FX, today=AS_OF), "small")      # new bond: 50M
        self.assertIsNone(fb.classify(self.REC, False, True, self.FX, today=AS_OF, live_amt=(78e6, "AUD")))
        small = dict(self.REC, amt=60e6)                                                      # USD 38.4M
        self.assertEqual(fb.classify(small, False, True, self.FX, today=AS_OF, live_amt=(60e6, "AUD")), "small")


class TestTvGuards(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        t = Path(self._td.name)
        self._saved = (fb.tv_post, fb.LOG_F, dict(fb.TV_STATE))
        fb.LOG_F = t / "firds_bonds.log"
        self.con = fb.db_connect(t / "firds.sqlite")
        self.calls = []

        def teaser(url, payload, timeout=90):                   # the gated screener: same 10 rows for any query
            self.calls.append(payload)
            return {"totalCount": 175000, "data": [{"d": [f"US{k:09d}9" if c == "isin" else None
                                                          for c in fb.TV_COLS]} for k in range(10)]}
        fb.tv_post = teaser

    def tearDown(self):
        fb.tv_post, fb.LOG_F = self._saved[0], self._saved[1]
        fb.TV_STATE.clear()
        fb.TV_STATE.update(self._saved[2])
        self.con.close()
        self._td.cleanup()

    def cache(self, isins, at):
        with self.con:
            self.con.executemany("INSERT OR REPLACE INTO tv_bond VALUES(?,?,?,?,?,?,?,?,?)",
                                 [(i, 1, 4.0, "2030-01-01", "USD", 1e9, "d", "iss", at) for i in isins])
            fb.meta_set(self.con, "tv_universe_at", at)

    def test_collapsed_pull_keeps_the_cache(self):
        self.cache(["XS0000000001", "XS0000000002"], "2026-10-15T00:00:00Z")
        self.assertFalse(fb.tv_universe(self.con))
        got = {r[0] for r in self.con.execute("SELECT isin FROM tv_bond")}
        self.assertEqual(got, {"XS0000000001", "XS0000000002"})

    def test_collapsed_cache_is_never_fresh(self):
        self.cache([f"US{k:09d}9" for k in range(10)], fb.now_utc())
        self.assertFalse(fb.tv_universe(self.con))
        self.assertTrue(self.calls)                                                         # it tried to re-pull

    def test_teaser_rows_confirm_nothing(self):
        out = fb.tv_confirm(self.con, ["XS1111111111", "US0000000019"])
        self.assertFalse(fb.TV_STATE["universe"])
        self.assertEqual(set(out), {"US0000000019"})            # only an asked ISIN the answer really carries
        n = self.con.execute("SELECT COUNT(*) FROM tv_bond").fetchone()[0]
        self.assertEqual(n, 1)


class TestIbkrHold(unittest.TestCase):
    STATS = {"NAVI": {"rows": 0, "fetched": "2026-11-21"}}

    def live(self):
        return [{"isin": "US63938CAE84", "conid": 1, "issuer_key": "NAVI", "ck": "NAVI", "maturity": "2030-03-15",
                 "price": {"date": "2026-10-05", "px": 98.0}},
                {"isin": "US63938CAK45", "conid": 2, "issuer_key": "NAVI", "ck": "NAVI", "maturity": "2031-06-15",
                 "price": {"date": "2026-12-10", "px": 101.0}},
                {"isin": "US78490FJJ93", "conid": 3, "issuer_key": "NAVI", "ck": "NAVI", "maturity": "2026-12-01"}]

    def test_hold_nulls_stale_prices(self):
        rows = []
        n = ib.hold_collapsed(rows, self.STATS, self.live(), AS_OF)
        self.assertEqual(n, 2)                                                              # the matured line is not held
        by = {r["isin"]: r for r in rows}
        self.assertIsNone(by["US63938CAE84"]["price"])                                      # 74-day-old bar dropped
        self.assertEqual(by["US63938CAK45"]["price"]["px"], 101.0)
        self.assertEqual(by["US63938CAK45"]["held"], {"family": "NAVI", "had": 2, "got": 0, "since": "2026-11-21"})

    def test_since_survives_re_exports(self):
        rows = []
        ib.hold_collapsed(rows, self.STATS, self.live(), AS_OF, prior_since={"NAVI": "2026-11-10"})
        self.assertEqual({r["held"]["since"] for r in rows}, {"2026-11-10"})              # the earlier first sighting
        self.assertEqual(ib.hold_collapsed([], self.STATS, self.live(), "2026-12-23",
                                           prior_since={"NAVI": "2026-11-10"}), 0)          # 43 days: hold over

    def test_hold_window_and_skips(self):
        self.assertEqual(ib.hold_collapsed([], self.STATS, self.live(), "2027-01-03"), 0)   # 43 days after 11-21
        self.assertEqual(ib.hold_collapsed([], {"NAVI": dict(self.STATS["NAVI"], giant=True)}, self.live(), AS_OF), 0)
        rows = [{"isin": "US63938CAE84", "conid": 9}]                                       # listed by another family
        self.assertEqual(ib.hold_collapsed(rows, self.STATS, self.live(), AS_OF), 1)
        self.assertEqual(ib.hold_collapsed([], self.STATS, self.live(), AS_OF, cks_ok=set()), 0)

    def test_held_since_and_families(self):
        with tempfile.TemporaryDirectory() as td:
            p = wj(Path(td) / "ibkr.json", {"rows": [
                {"isin": "A", "issuer_key": "NAVI", "maturity": "2030-01-01", "held": {"family": "NAVI", "since": "2026-11-21"}},
                {"isin": "B", "issuer_key": "NAVI", "maturity": "2026-12-01", "held": {"family": "NAVI", "since": "2026-11-01"}},
                {"isin": "C", "issuer_key": "KGC", "maturity": "2031-01-01"}]})
            self.assertEqual(ib.held_since(p), {"NAVI": "2026-11-01"})
            self.assertEqual(dict(ib.live_isins_by_family(p, AS_OF)), {"NAVI": {"A"}, "KGC": {"C"}})
            m = wj(Path(td) / "bond_master.json", {"companies": {"LVS": {"bonds": {
                "US517834AJ67": {"isin": "US517834AJ67", "alt": ["USG7801RAD10"]}}}}})
            self.assertEqual(ib.master_owners(m), {"US517834AJ67": "LVS", "USG7801RAD10": "LVS"})


class TestPromoteReport(unittest.TestCase):
    def test_evidence_reaches_the_report(self):
        x = {"ck": "PNC", "id": "US693475AQ81", "desc": "5% perpetual", "reason": "redeemed",
             "evidence": "FIRDS name: PNC 5.000 CALLED 11/1/26"}
        self.assertIn("CALLED 11/1/26", P._fmt_loss(x))
        rep = {"generated": "g", "baseline": "b", "extra": [], "as_of": AS_OF, "pass": True, "master": {},
               "rows": {}, "coverage": {}, "spots": {}, "moves": 0, "attribution": {"errors": 0},
               "losses": {"n": 2, "by_reason": {}, "rows": [x, {"ck": "A", "id": "B", "reason": "capped"}]}}
        lite = P._lite(rep)
        self.assertEqual(lite["losses"]["evidence_rows"], [x])
        self.assertNotIn("rows", lite["losses"])

    def test_live_pack_fetch_bypasses_the_edge_cache(self):
        seen = []

        class Resp:
            def __init__(self, body):
                self.body = body

            def read(self, n=-1):
                return self.body

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout=None, context=None):
            seen.append(req.full_url)
            return Resp(json.dumps({"meta": {}, "rows": {"A": {"bonds": []}}}).encode())

        saved = P.urllib.request.urlopen
        P.urllib.request.urlopen = fake_urlopen
        try:
            with tempfile.TemporaryDirectory() as td:
                dest, info = P.fetch_live("https://example.test/data/company_bonds.json", Path(td) / "base.json")
                self.assertTrue(dest.exists())
        finally:
            P.urllib.request.urlopen = saved
        self.assertRegex(seen[0], r"company_bonds\.json\?h=gate\d+$")      # a new edge cache key each fetch
        self.assertEqual(info["src"], "https://example.test/data/company_bonds.json")


if __name__ == "__main__":
    unittest.main()
