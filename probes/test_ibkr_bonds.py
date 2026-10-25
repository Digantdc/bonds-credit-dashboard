"""Offline tests for pipeline/ibkr_bonds.py (no network, no Gateway): recorded IB lines from the
L3 probe (probes/fixtures/ibkr_families.json) are served by a fake client.

Run: python3 -m pytest -q probes/test_ibkr_bonds.py
"""
import asyncio
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import ibkr_bonds as ib  # noqa: E402

FIX = json.loads((HERE / "fixtures" / "ibkr_families.json").read_text())["families"]
TODAY = "2026-10-14"
# a fixed clock clear of every blackout window, so the suite passes at any hour (it failed at 12:03 once
# the 12:00 Gateway auto-restart joined the windows)
ib.now_sgt = lambda: dt.datetime(2026, 10, 14, 15, 0, tzinfo=ib.SGT)  # noqa: E731


def fake_ccy(line):
    isin = line[1] or ""
    if isin.startswith("US") or isin.startswith("CA"):
        return "USD"
    if isin.startswith("JP"):
        return "JPY"
    if isin.startswith("XS"):
        return "EUR" if line[0] % 2 else "USD"
    if isin[:2] in ib.EUROZONE:
        return "EUR"
    return "GBP"


class FakeClient:
    """Serves the fixture families like IB: by issuer symbol (optionally currency-filtered) and by ISIN."""

    def __init__(self, families, slow=(), slow_once=()):
        self.fam = {k: [list(x) for x in v] for k, v in families.items()}
        self.slow = set(slow)
        self.slow_once = set(slow_once)
        self.max_in_flight = 10
        self.rate = 5.0
        self.n_requests = 0
        self.in_flight = 0
        self.peak = 0
        self.errors = {}
        self.last_err = {}
        self.pacing_hits = 0
        self.calls = []

    async def _tick(self):
        self.n_requests += 1
        self.in_flight += 1
        self.peak = max(self.peak, self.in_flight)
        await asyncio.sleep(0)
        self.in_flight -= 1

    async def family(self, sym, ccy=None, timeout=30.0):
        await self._tick()
        self.calls.append(("family", sym, ccy))
        if sym in self.slow and timeout < 100:
            return None, timeout, "timeout"
        if sym in self.slow_once and ccy is None:
            self.slow_once.discard(sym)
            return None, timeout, "timeout"
        lines = self.fam.get(sym, [])
        if ccy:
            lines = [ln for ln in lines if fake_ccy(ln) == ccy]
        return [[ln[0], ln[1], ln[2], ln[3], None, ln[4]] for ln in lines], 0.01, None

    async def isin(self, isin, timeout=20.0):
        await self._tick()
        self.calls.append(("isin", isin))
        for lines in self.fam.values():
            for ln in lines:
                if ln[1] == isin:
                    return [[ln[0], ln[1], ln[2], ln[3], None, ln[4]]], 0.01, None
        return [], 0.01, None

    async def bars(self, con_id, what, duration="2 W", timeout=45.0):
        await self._tick()
        if con_id % 7 == 0:
            return [], 0.01, None
        if con_id % 11 == 0:
            return [], 85.0, "timeout"
        if what == "BID":
            return [("2026-10-12", 98.5), ("2026-10-13", 99.25)], 0.01, None
        return [("2026-10-12", 6.1), ("2026-10-13", 6.05)], 0.01, None


def universe(extra_rows=(), extra_ids=None, other=None):
    rot = [
        {"symbol": "CRWV", "region": "United States", "mcap": 5e10, "sector": "Information Technology"},
        {"symbol": "F", "region": "United States", "mcap": 4e10, "sector": "Consumer Discretionary"},
        {"symbol": "T", "region": "United States", "mcap": 2e11, "sector": "Communication Services"},
        {"symbol": "XYZ", "region": "United States", "mcap": 1e9, "sector": "Industrials", "name": "Xyz Widgets Inc."},
        {"symbol": "SIE.DE", "region": "Germany", "mcap": 1.5e11, "sector": "Industrials"},
        {"symbol": "7203.T", "region": "Japan", "mcap": 2.5e11, "sector": "Consumer Discretionary"},
        {"symbol": "005930.KS", "region": "Korea", "mcap": 4e11, "sector": "Information Technology"},
        {"symbol": "HSBA.L", "region": "UK", "mcap": 2e11, "sector": "Financials"},
    ] + list(extra_rows)
    ids = {"CRWV": {"isin": "US21873S1087", "cusip": "21873S108"},
           "F": {"isin": "US3453708600", "cusip": "345370860"},
           "T": {"isin": "US00206R1023", "cusip": "00206R102"},
           "XYZ": {"isin": "US98765X1010", "cusip": "98765X101"},
           "SIE.DE": {"isin": "DE0007236101"}, "7203.T": {"isin": "JP3633400001"},
           "005930.KS": {"isin": "KR7005930003"}, "HSBA.L": {"isin": "GB0005405286"}}
    ids.update(extra_ids or {})
    sie = [ln for ln in FIX["SIEGR"] if ln[1] and ln[1].startswith("XS")][0][1]
    toy = [ln for ln in FIX["TOYOTA"] if ln[1]][3][1]
    pack = {"SIE.DE": {"fam": "SIE.DE", "bonds": [[1, 2, 0, 0, 99, "EUR", "FWB:" + sie[:11]]]},
            "7203.T": {"fam": "TM", "bonds": []},
            "HSBA.L": {"fam": "HBC", "bonds": []}}
    bonds = {"cols": ["sym", "fam", "isin", "cusip", "issued", "maturity"],
             "rows": [["X:1", "TM", toy, None, "2024-01-01", "2030-01-01"],
                      ["X:2", "HBC", "XS1379184473", None, "2016-01-01", "2030-01-01"]]}
    return ib.Universe(rot, pack, bonds, ids, other or {}, TODAY)


def run(coro):
    return asyncio.run(coro)


class ParseDesc(unittest.TestCase):
    def test_shapes(self):
        p = ib.parse_desc("CRWV 9 1/4 06/01/30")
        self.assertEqual((p["coupon"], p["maturity"], p["kind"]), (9.25, "2030-06-01", "fixed"))
        self.assertEqual(ib.parse_desc("BMW 0.78 10/01/27")["coupon"], 0.78)
        self.assertEqual(ib.parse_desc("F Float 11/05/26")["kind"], "float")
        self.assertEqual(ib.parse_desc("F FRN 11/05/26")["kind"], "float")
        self.assertEqual(ib.parse_desc("BHP 4 3/4 04/22/2076")["maturity"], "2076-04-22")
        z = ib.parse_desc("TOYOTA 0 12/15/26")
        self.assertEqual((z["coupon"], z["kind"]), (0.0, "zero"))
        perp = ib.parse_desc("T 2 7/8 PERP")
        self.assertTrue(perp["perp"])
        self.assertIsNone(perp["maturity"])
        self.assertEqual(perp["coupon"], 2.875)
        self.assertEqual(ib.parse_desc("F 7.7 05/15/97")["maturity"], "2097-05-15")   # century-style bond
        self.assertEqual(ib.parse_desc("X 1/8 01/01/30")["coupon"], 0.125)
        self.assertEqual(ib.parse_desc("X 7 7/8 01/01/30")["coupon"], 7.875)
        self.assertEqual(ib.parse_desc("X 5 1/2 01/01/30 CV")["tail"], "CV")
        self.assertEqual(ib.parse_desc("X V5.25 01/01/30")["kind"], "float")

    def test_garbage(self):
        self.assertEqual(ib.parse_desc(""), {})
        self.assertTrue(ib.parse_desc("not a bond at all")["unparsed"])
        self.assertTrue(ib.parse_desc("X 5 13/45/30")["unparsed"])

    def test_every_recorded_line_parses(self):
        for sym, lines in FIX.items():
            for ln in lines:
                p = ib.parse_desc(ln[3])
                self.assertFalse(p.get("unparsed"), ln[3])

    def test_live(self):
        self.assertTrue(ib.is_live(ib.parse_desc("T 2 7/8 PERP"), TODAY))
        self.assertFalse(ib.is_live(ib.parse_desc("F 3 01/01/25"), TODAY))
        self.assertTrue(ib.is_live(ib.parse_desc("F 3 01/01/27"), TODAY))


class Identifiers(unittest.TestCase):
    def test_isin_cusip(self):
        self.assertEqual(ib.isin_check_digit("US21873SAL2"), "US21873SAL25")
        self.assertEqual(ib.cusip6("US21873SAB43"), "21873S")
        self.assertEqual(ib.cusip6("XS2056488013"), None)
        self.assertEqual(ib.cusip6(None, "345397ABC"), "345397")
        self.assertEqual(ib.cusip6(None, "IBCID123"), None)
        self.assertTrue(ib.is_cins("USU2069EAA83"))
        self.assertFalse(ib.is_cins("US21873SAB43"))

    def test_ticker_candidates(self):
        self.assertEqual(ib.ticker_candidates("F"), ["F"])
        self.assertEqual(ib.ticker_candidates("BRK-B"), ["BRK-B", "BRK B", "BRK"])
        self.assertEqual(ib.ticker_candidates("RY.TO"), ["RY"])
        self.assertEqual(ib.ticker_candidates("BBD-B.TO"), ["BBD-B", "BBD B", "BBD"])

    def test_ccy_order(self):
        self.assertEqual(ib.ccy_order([[1, "US0001", None, "", None]])[0], "USD")
        self.assertEqual(ib.ccy_order([[1, "DE0001", None, "", None], [2, "DE0002", None, "", None]])[0], "EUR")
        self.assertEqual(ib.ccy_order([[1, "JP0001", None, "", None]])[0], "JPY")


class Verify(unittest.TestCase):
    def test_equity_cusip6(self):
        ok, why = ib.verify_family([[1, "US21873SAB43", "21873SAB4", "", None]],
                                   ib.Evidence(equity_c6="21873S"))
        self.assertTrue(ok)
        self.assertIn("21873S", why)

    def test_seco_trap(self):
        saudi = [[1, "XS2000000001", None, "SECO 5 01/01/30", None], [2, "SA0000000001", None, "SECO 4 01/01/31", None]]
        ok, _ = ib.verify_family(saudi, ib.Evidence(equity_isin="KR7005930003", known_isins={"XS9999999999"}))
        self.assertFalse(ok)

    def test_subsidiary_rides_along(self):     # Ford Credit 345397 accepted through Ford Motor 345370 lines
        lines = [[1, "US345397ZZ11", None, "", None], [2, "US345370CA11", None, "", None]]
        self.assertTrue(ib.verify_family(lines, ib.Evidence(equity_c6="345370"))[0])


class Names(unittest.TestCase):
    def test_names_match(self):
        self.assertTrue(ib.names_match("Sirius XM Holdings Inc.", "Sirius XM Radio LLC", "SIRI"))
        self.assertFalse(ib.names_match("Sirius XM Holdings Inc.", "Sirius Real Estate Ltd.", "SIRI"))
        self.assertTrue(ib.names_match("Leidos Holdings, Inc.", "Leidos, Inc.", "LDOS"))
        self.assertTrue(ib.names_match("Warner Music Group Corp.", "WMG Acquisition Corp.", "WMG"))
        self.assertFalse(ib.names_match("Dynatrace, Inc.", "Deutsche Telekom AG", "DT"))
        self.assertFalse(ib.names_match("American Express Company", "American Airlines Inc", "AXP"))
        self.assertTrue(ib.names_match("American Airlines Group Inc.", "American Airlines, Inc.", "AAL"))
        self.assertFalse(ib.names_match("Samsung Electronics", "Saudi Electricity Co", "SECO"))


class Crawl(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._saved = (ib.STATE, ib.OUT, ib.MAP_OUT, ib.ROTATION)
        ib.STATE = self.root / "state"
        ib.OUT = self.root / "ibkr.json"
        ib.MAP_OUT = self.root / "ibkr_issuer_map.json"
        self._g = ib.GIANTS_OUT
        ib.GIANTS_OUT = self.root / "ibkr_giants.json"
        self._src = ib.SRC_DIR
        ib.SRC_DIR = self.root / "live_sources"           # no promoted file: hermetic
        self._master = ib.MASTER
        ib.MASTER = self.root / "no_master.json"

    def tearDown(self):
        ib.STATE, ib.OUT, ib.MAP_OUT, ib.ROTATION = self._saved
        ib.GIANTS_OUT = self._g
        ib.SRC_DIR = self._src
        ib.MASTER = self._master
        self.tmp.cleanup()

    def crawl(self, uni, fams=None, slow=(), cks=None, tv=None, retry=()):
        client = FakeClient(fams or {**FIX, "XYZ": [[9, "XS2000000001", None, "XYZ 5 01/01/30", "XYZ"]],
                                     "HSBC": [[11, "XS1379184473", None, "HSBC 3 01/01/30", "HSBC"],
                                              [12, "XS1379184474", None, "HSBC 0 01/01/30", "HSBC"]]},
                            slow=slow)
        store = ib.Store(self.root / "state")
        cr = ib.Crawler(client, store, uni, ib.StopFlag(None), TODAY, tv_names=tv or (lambda isins: {}),
                        retry=retry)

        async def go():
            await cr.run(cks or uni.order("all"))
            await cr.run_giants()
        run(go())
        store.compact()
        return client, ib.Store(self.root / "state"), cr

    def test_resolution_and_currency(self):
        uni = universe()
        client, store, cr = self.crawl(uni)
        r = store.resolve
        self.assertEqual(r["CRWV"]["status"], "ok")
        self.assertEqual(r["CRWV"]["method"], "ticker")
        self.assertIn("21873S", r["CRWV"]["evidence"])
        self.assertEqual(r["F"]["syms"], ["F"])
        self.assertEqual(r["T"]["status"], "ok")
        self.assertEqual(r["SIE.DE"]["syms"], ["SIEGR"])
        self.assertEqual(r["SIE.DE"]["method"], "isin_seed")
        self.assertEqual(r["7203.T"]["syms"], ["TOYOTA"])
        self.assertEqual(r["XYZ"]["status"], "unverified")
        self.assertEqual(r["005930.KS"]["status"], "no_seed")
        self.assertEqual(r["HSBA.L"]["status"], "giant_skip")  # S2: big bank, never crawled by issuer symbol
        self.assertFalse([c for c in client.calls if c[0] == "family" and c[1] == "HSBC"])
        self.assertLessEqual(client.peak, 10)
        lines = store.load_lines("SIEGR")
        self.assertTrue(all(ln[4] for ln in lines))              # every live line got a currency
        self.assertEqual({ln[4] for ln in lines if ln[1].startswith("US")}, {"USD"})
        self.assertTrue(store.families["SIEGR"]["complete"])

    def test_unverified_rescued_by_tv_issuer_name(self):
        uni = universe()
        self.crawl(uni)
        self.assertEqual(ib.Store(self.root / "state").resolve["XYZ"]["status"], "unverified")
        tv = lambda isins: {i: "Xyz Widgets Finance LLC" for i in isins}      # noqa: E731
        client2, store2, _ = self.crawl(uni, tv=tv, retry=("unverified",))
        self.assertEqual(store2.resolve["XYZ"]["status"], "ok")
        self.assertEqual(store2.resolve["XYZ"]["method"], "ticker_name")
        wrong = lambda isins: {i: "Saudi Electricity Co" for i in isins}       # noqa: E731
        uni3 = universe()
        with tempfile.TemporaryDirectory() as d:
            store3 = ib.Store(Path(d))
            cr = ib.Crawler(FakeClient({"XYZ": [[9, "XS2000000001", None, "XYZ 5 01/01/30", "XYZ"]]}), store3, uni3,
                            ib.StopFlag(None), TODAY, tv_names=wrong)
            run(cr.run(["XYZ"]))
            self.assertEqual(store3.resolve["XYZ"]["status"], "unverified")

    def test_resume_skips_fresh_strict(self):
        uni = universe()
        self.crawl(uni)
        client2, store2, _ = self.crawl(uni)
        self.assertEqual([c for c in client2.calls if c[0] == "isin"], [])
        self.assertEqual([c for c in client2.calls if c[0] == "family"], [])   # all fresh / negative-cached
        self.assertEqual(store2.resolve["CRWV"]["status"], "ok")

    def test_new_seed_forces_recheck(self):
        uni = universe()
        self.crawl(uni)
        crwv_bond = FIX["CRWV"][0][1]
        uni2 = universe(other={"005930.KS": {crwv_bond}})          # wrong-company seed from another lane
        client2, store2, _ = self.crawl(uni2)
        self.assertIn(("isin", crwv_bond), client2.calls)
        self.assertEqual(store2.resolve["005930.KS"]["syms"], ["CRWV"])   # seed path trusts the source lane

    def test_timeout_goes_to_cautious_phase(self):
        uni = universe()
        client = FakeClient({**FIX}, slow_once={"TOYOTA"})          # slow in the shared phase only
        store = ib.Store(self.root / "state")
        cr = ib.Crawler(client, store, uni, ib.StopFlag(None), TODAY, tv_names=lambda isins: {})

        async def go():
            await cr.run(uni.order("all"))
            await cr.run_giants()
        run(go())
        self.assertEqual(store.resolve["7203.T"]["status"], "ok")
        self.assertEqual([c for c in client.calls if c[:3] == ("family", "TOYOTA", None)], [("family", "TOYOTA", None)] * 2)

    def test_timeout_alone_registers_giant(self):
        uni = universe()
        client, store, _ = self.crawl(uni, slow={"TOYOTA"})       # times out in both phases
        self.assertEqual(store.resolve["7203.T"]["status"], "giant_skip")
        self.assertTrue(ib.learnt_giants()["TOYOTA"]["giant"])
        client2, store2, _ = self.crawl(uni, retry=("giant_skip",))   # never requested whole again
        self.assertNotIn(("family", "TOYOTA", None), client2.calls)

    def test_export_contract(self):
        uni = universe()
        rot = [{"symbol": c, "region": v["region"], "mcap": v["mcap"]} for c, v in uni.rows.items()]
        ib.ROTATION = self.root / "rotation.json"
        ib.ROTATION.write_text(json.dumps({"rows": rot}))
        self.crawl(uni)
        meta = ib.do_export()
        out = json.loads(ib.OUT.read_text())
        self.assertEqual(set(out), {"meta", "rows"})
        for k in ("source", "generated", "as_of", "n", "n_issuers", "notes", "licence"):
            self.assertIn(k, out["meta"])
        self.assertEqual(out["meta"]["source"], "ibkr")
        rows = out["rows"]
        self.assertEqual(meta["n"], len(rows))
        need = {"isin", "cusip", "conid", "issuer_key", "ck", "coupon", "maturity", "ccy", "amount", "type",
                "flags", "desc", "price"}
        for r in rows:
            self.assertTrue(need <= set(r), r)
            self.assertTrue(r["maturity"] is None or r["maturity"] > TODAY)
            if r["maturity"] is None:
                self.assertIn("perp", r["flags"])
        crwv = {r["isin"]: r for r in rows if r["issuer_key"] == "CRWV"}
        self.assertIn("RegS", crwv["USU2069EAA83"]["flags"])
        self.assertIn("144A", crwv["US21873SAB43"]["flags"])
        self.assertEqual(crwv["US21873SAB43"]["twin"], "USU2069EAA83")
        self.assertEqual(crwv["US21873SAB43"]["ck"], "CRWV")
        self.assertEqual(crwv["US21873SAB43"]["coupon"], 9.25)
        self.assertEqual(crwv["US21873SAB43"]["maturity"], "2030-06-01")
        imap = json.loads(ib.MAP_OUT.read_text())
        self.assertEqual(imap["SIE.DE"]["ib_symbol"], "SIEGR")
        self.assertEqual(imap["CRWV"]["method"], "ticker")
        self.assertNotIn("XYZ", imap)
        self.assertEqual(meta["n_companies_us"], 3)


class Pricing(unittest.TestCase):
    def rows(self):
        mk = lambda conid, isin, ck, cpn, mat, cusip=None: {   # noqa: E731
            "conid": conid, "isin": isin, "cusip": cusip, "ck": ck, "issuer_key": ck, "coupon": cpn,
            "type": "fixed", "maturity": mat, "ccy": "USD", "price": None}
        return [mk(1, "USU2069EAA83", "CRWV", 9.25, "2030-06-01"),
                mk(2, "US21873SAB43", "CRWV", 9.25, "2030-06-01", "21873SAB4"),
                mk(3, "US21873SAC26", "CRWV", 9.0, "2031-01-01", "21873SAC2"),
                mk(4, "ONTV00000001", "CRWV", 5.0, "2032-01-01"),
                mk(10, "US345370AA11", "F", 4.0, "2029-01-01", "345370AA1"),
                mk(11, "US345370AB11", "F", 4.5, "2030-01-01", "345370AB1"),
                mk(12, "US345370AC11", "F", 5.0, "2031-01-01", "345370AC1")]

    def test_select(self):
        rows = self.rows()
        picked = ib.select_for_pricing(rows, {}, {"ONTV00000001"}, {"CRWV": 2, "F": 1}, cap=10,
                                       per_company=2, today=TODAY)
        ids = [r["conid"] for r in picked]
        self.assertNotIn(4, ids)                 # TradingView has it
        self.assertNotIn(1, ids)                 # Reg S twin: one price per bond, the CUSIP line
        self.assertEqual(ids[:2], [3, 2])        # CRWV first (bigger), newest conId first
        self.assertEqual(ids[2:4], [12, 11])     # then F, per_company 2 in the first pass
        self.assertEqual(ids[4:], [10])          # second pass
        recent = {"12": {"priced_at": TODAY + "T10:00:00+08:00"}}
        picked2 = ib.select_for_pricing(rows, recent, set(), {}, cap=10, per_company=5, today=TODAY)
        self.assertNotIn(12, [r["conid"] for r in picked2])
        week = (dt.date.fromisoformat(TODAY) - dt.timedelta(days=7)).isoformat()
        picked3 = ib.select_for_pricing(rows, {"12": {"priced_at": week}}, set(), {}, cap=10, per_company=5,
                                        today=TODAY)
        self.assertEqual(picked3[-1]["conid"], 12)   # due again, after never-priced ones
        self.assertEqual(len(ib.select_for_pricing(rows, {}, set(), {}, cap=3, per_company=5, today=TODAY)), 3)

    def test_repeated_no_data_retried_monthly(self):
        rows = self.rows()[4:5]                                   # F conid 10
        ten_days = (dt.date.fromisoformat(TODAY) - dt.timedelta(days=10)).isoformat()
        once = {"10": {"priced_at": ten_days, "status": "no_data", "nodata_n": 1}}
        twice = {"10": {"priced_at": ten_days, "status": "no_data", "nodata_n": 2}}
        self.assertEqual(len(ib.select_for_pricing(rows, once, set(), {}, 10, 5, TODAY)), 1)
        self.assertEqual(len(ib.select_for_pricing(rows, twice, set(), {}, 10, 5, TODAY)), 0)

    def test_price_pass_and_twin_copy(self):
        with tempfile.TemporaryDirectory() as d:
            saved = ib.STATE
            ib.STATE = Path(d)
            try:
                client = FakeClient({})
                prices = {}
                picked = [r for r in self.rows() if r["conid"] in (2, 14, 7)]
                picked.append({"conid": 14, "isin": "X"})
                picked.append({"conid": 22, "isin": "Y"})
                pacing = run(ib.price_pass(client, picked, prices, ib.StopFlag(None)))
            finally:
                ib.STATE = saved
        self.assertEqual(prices["2"]["px"], 99.25)
        self.assertAlmostEqual(prices["2"]["ytw"], ib.bond_ytm(99.25, 9.25, "2030-06-01", "2026-10-13", 2))
        self.assertTrue(9.3 < prices["2"]["ytw"] < 9.7)                 # computed, one request per bond
        self.assertTrue(prices["2"]["ytw_calc"])
        self.assertEqual(prices["2"]["date"], "2026-10-13")
        self.assertEqual(prices["14"]["status"], "no_data")
        self.assertEqual(pacing["bonds"], 3)
        self.assertNotIn("priced_at", prices["22"])         # HMDS timeout: retried next run, not "no data"
        self.assertEqual(pacing["stats"]["timeout"], 1)
        rows = self.rows()[:2]
        rows[0]["twin"], rows[1]["twin"] = "US21873SAB43", "USU2069EAA83"
        rows[1]["price"] = {"px": 99.25, "ytw": 6.05, "date": "2026-10-13", "src": "ibkr"}
        ib.price_twins(rows, prices)
        self.assertEqual(rows[0]["price"]["px"], 99.25)
        self.assertEqual(rows[0]["price"]["via_conid"], 2)


class Guards(unittest.TestCase):
    def test_blackout(self):
        at = lambda h, m: dt.datetime(2026, 10, 14, h, m, tzinfo=ib.SGT)   # noqa: E731
        self.assertIsNotNone(ib.blackout_reason(at(23, 20)))
        self.assertIsNotNone(ib.blackout_reason(at(23, 50)))
        self.assertIsNotNone(ib.blackout_reason(at(3, 30)))
        self.assertIsNotNone(ib.blackout_reason(at(5, 45)))
        self.assertIsNone(ib.blackout_reason(at(22, 45)))
        self.assertIsNotNone(ib.blackout_reason(at(12, 0)))     # Gateway daily auto-restart (seen 2026-10-15)
        self.assertIsNone(ib.blackout_reason(at(12, 25)))
        self.assertIsNone(ib.blackout_reason(at(14, 30)))      # the daily price job
        self.assertIsNone(ib.blackout_reason(at(6, 0)))

    def test_stop_at(self):
        past = ib.now_sgt() - dt.timedelta(minutes=1)
        self.assertIsNotNone(ib.StopFlag(past).check())

    def test_journal_replay_after_kill(self):
        with tempfile.TemporaryDirectory() as d:
            s = ib.Store(Path(d))
            s.put_resolve("A", {"status": "ok", "syms": ["A"]})
            s.put_family("A", {"fetched": TODAY, "complete": True}, [[1, "US1", None, "A 1 01/01/30", "USD"]])
            with open(Path(d) / "journal.jsonl", "a") as f:
                f.write('{"k":"resolve","id":"B","v":{"sta')          # torn write
            s2 = ib.Store(Path(d))
            self.assertEqual(s2.resolve["A"]["status"], "ok")
            self.assertNotIn("B", s2.resolve)
            self.assertEqual(s2.load_lines("A")[0][4], "USD")
            s2.compact()
            self.assertFalse((Path(d) / "journal.jsonl").exists())
            self.assertEqual(ib.Store(Path(d)).families["A"]["complete"], True)


if __name__ == "__main__":
    unittest.main()
