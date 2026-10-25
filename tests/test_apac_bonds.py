"""Offline checks for pipeline/apac_bonds.py (no network): parsers run on responses recorded 2026-10-14 from the
official sources (tests/fixtures/apac/), joins run on a small synthetic Cockpit universe.

Run: python3 -m pytest -q tests/test_apac_bonds.py
"""
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))

import apac_bonds as A  # noqa: E402

FX = HERE / "fixtures" / "apac"
TI = json.loads((FX / "taiwan_india.json").read_text())
CH = json.loads((FX / "china_hk_jp_sg.json").read_text())
AS_OF = "2026-10-14"


def U(sym, region, name="", mcap=1):
    return {"sym": sym, "region": region, "name": name, "mcap": mcap, "tv": None}


class Helpers(unittest.TestCase):
    def test_isin_check_digit(self):
        self.assertEqual(A.isin_check_digit("US037833100"), "5")          # Apple
        self.assertTrue(A.valid_isin("USY71548AX22"))
        self.assertFalse(A.valid_isin("USY71548AX23"))

    def test_taiwan_isin_from_local_code(self):
        # verified on isin.twse.com.tw
        self.assertEqual(A.tw_isin("B618BN"), "TW000B618BN7")
        self.assertEqual(A.tw_isin("F16801"), "TW000F168018")
        self.assertEqual(A.tw_isin("31414"), "TW0003141404")          # 5-char CB code is right-padded with 0
        self.assertEqual(A.tw_isin("G14003"), "TW000G140032")
        self.assertEqual(A.tw_isin("XS2708323857"), "XS2708323857")
        self.assertIsNone(A.tw_isin(""))

    def test_dates_and_live(self):
        self.assertEqual(A.ymd("20300323"), "2030-03-23")
        self.assertEqual(A.ymd("2030-03-23 00:00:00"), "2030-03-23")
        self.assertIsNone(A.ymd(""))
        self.assertIsNone(A.ymd("0"))
        self.assertTrue(A.is_live(None, AS_OF))
        self.assertFalse(A.is_live("2026-10-14", AS_OF))
        self.assertEqual(A.dmy("3 Aug 2035"), "2035-08-03")

    def test_india_keys(self):
        self.assertEqual(A.in_issuer_prefix("INE040A08344"), "INE040A")
        self.assertIsNone(A.in_issuer_prefix("IN0020230085"))
        self.assertEqual(A.norm_co("L&T Finance Ltd."), A.norm_co("L&T FINANCE LIMITED"))
        self.assertNotEqual(A.norm_co("Acme Private Limited"), A.norm_co("Acme Ltd"))
        self.assertEqual(A.in_amount({"issue_size_in_crores": "1450000"}), 1450000.0)   # rupees, not crores
        self.assertEqual(A.in_amount({"total_allotment_quantity": "10", "face_value": "100000"}), 1000000.0)

    def test_china_keys(self):
        self.assertEqual(A.bond_abbr_core("21万科01"), "万科")
        self.assertEqual(A.bond_abbr_core("24国元C1"), "国元")
        self.assertEqual(A.bond_abbr_core("23京源EB"), "京源")
        self.assertEqual(A.cn_abbr("万  科Ａ"), "万科")
        self.assertEqual(A.cn_norm("陕西投资集团有限公司(原：陕西能源集团有限公司)"), "陕西投资集团有限公司")


class Taiwan(unittest.TestCase):
    def setUp(self):
        self.sets = {int(k): v for k, v in TI["taiwan"]["sets"].items()}
        self.uni = [U("2330.TW", "Taiwan"), U("1303.TW", "Taiwan"), U("2002.TW", "Taiwan"), U("2891.TW", "Taiwan")]
        self.rows, self.stats = A.parse_taiwan(self.sets, TI["taiwan"]["intl"], self.uni, AS_OF,
                                               name_matcher=lambda n: "MS" if n.startswith("Morgan Stanley") else None)
        self.by = {r["local_code"]: r for r in self.rows if r["local_code"]}

    def test_tsmc_bonds_join_on_issuer_code(self):
        r = self.by["B618BN"]
        self.assertEqual((r["ck"], r["isin"], r["ccy"], r["type"]), ("2330.TW", "TW000B618BN7", "TWD", "corporate"))
        self.assertIn("isin_derived", r["flags"])
        self.assertIsNone(r["price"])

    def test_formosa_duplicate_merged_and_real_isin_used(self):
        r = self.by["F16801"]
        self.assertEqual((r["ck"], r["ccy"], r["isin"]), ("2330.TW", "USD", "TW000F168018"))
        self.assertIn("formosa", r["flags"])
        self.assertNotIn("isin_derived", r["flags"])           # taken from the international list
        self.assertEqual(sum(1 for x in self.rows if x["local_code"] == "F16801"), 1)

    def test_subsidiary_to_listed_parent(self):
        r = next(x for x in self.rows if x["issuer_key"] == "TPEX:2048")
        self.assertEqual(r["ck"], "2002.TW")
        self.assertIn("parent_alias", r["flags"])
        r = next(x for x in self.rows if x["issuer_key"] == "TPEX:5841")
        self.assertEqual(r["ck"], "2891.TW")

    def test_private_placement_without_code_kept_flagged(self):
        r = next(x for x in self.rows if x["local_code"] is None and x["issuer_key"].startswith("TPEX:"))
        self.assertIn("unlisted", r["flags"])
        self.assertIsNone(r["isin"])

    def test_perpetual_and_foreign_issuer(self):
        self.assertTrue(any("perpetual" in x["flags"] and x["maturity"] is None for x in self.rows))
        ms = [x for x in self.rows if "foreign_issuer" in x["flags"]]
        self.assertEqual(ms[0]["ck"], "MS")
        self.assertTrue(A.valid_isin(ms[0]["isin"]))

    def test_rows_follow_the_contract(self):
        for r in self.rows:
            self.assertEqual(tuple(r), A.ROW_KEYS)
            self.assertTrue(r["maturity"] is None or r["maturity"] > AS_OF)


class India(unittest.TestCase):
    def setUp(self):
        eq = {"HDFCBANK.NS": "INE040A01034", "RELIANCE.NS": "INE002A01018", "SBIN.NS": "INE062A01020"}
        self.rows, self.stats = A.parse_india(TI["india"]["recs"], eq, AS_OF, {A.norm_co("L&T Finance Ltd."): "LTF.NS"})

    def test_prefix_join_and_matured_dropped(self):
        hd = [r for r in self.rows if r["ck"] == "HDFCBANK.NS"]
        self.assertEqual(len(hd), 1)                      # the 2025 bond is matured
        self.assertEqual(self.stats["matured"], 1)
        self.assertEqual(hd[0]["ccy"], "INR")
        self.assertTrue(hd[0]["amount"] > 1e9)

    def test_name_fallback_and_perpetual(self):
        lt = [r for r in self.rows if r["ck"] == "LTF.NS"]
        self.assertTrue(lt and "name_match" in lt[0]["flags"])
        sb = [r for r in self.rows if r["ck"] == "SBIN.NS"]
        self.assertTrue(sb and sb[0]["maturity"] is None and "perpetual" in sb[0]["flags"])


class FakeHttp:
    """returns HTTP 500 for any page that contains a 'bad' absolute position; serves the rest"""

    def __init__(self, bad):
        self.bad, self.calls = set(bad), []

    def json(self, url, **kw):
        import urllib.parse as up
        q = dict(up.parse_qsl(up.urlsplit(url).query))
        p, s = int(q["page"]), int(q["size"])
        self.calls.append((p, s))
        pos = range((p - 1) * s + 1, p * s + 1)
        if any(x in self.bad for x in pos):
            raise urllib.error.HTTPError(url, 500, "Internal Server Error", None, None)
        return {"data": [{"isin": f"X{x}"} for x in pos]}


class BondCentralSplit(unittest.TestCase):
    def test_bad_record_isolated(self):
        bad = []
        h = FakeHttp({1880})
        out = A._bc_page(h, 19, 100, bad)
        self.assertEqual(len(out), 99)
        self.assertEqual(bad, [1880])
        self.assertIn((1880, 1), h.calls)


class China(unittest.TestCase):
    def setUp(self):
        owners = [r["ISSUE_OWNER"] for r in CH["china"]["sse_cb"] + CH["china"]["sse_corp"]]
        self.companies = {"600001.SS": {"full": owners[0], "abbr": "四方科技"},
                          "600918.SS": {"full": "中泰证券股份有限公司", "abbr": "中泰证券"},
                          "300569.SZ": {"full": "天能重工", "abbr": "天能重工"},
                          "000001.SZ": {"full": "x", "abbr": "澄港"}}
        self.uni = [U(s, "China") for s in self.companies]
        sse = {"可转换公司债券": CH["china"]["sse_cb"], "企业债券,公司债券,新企业债券": CH["china"]["sse_corp"]}
        szse = ({"cpml_zq_gsz": CH["china"]["szse_gsz"]}, CH["china"]["szse_1277"], CH["china"]["szse_1277_detail"])
        self.rows, self.stats = A.parse_china(sse, szse, self.companies, self.uni, AS_OF)

    def test_sse_full_name_join(self):
        cb = [r for r in self.rows if r["ck"] == "600001.SS"]
        self.assertTrue(cb and cb[0]["type"] == "convertible" and cb[0]["coupon"] is not None)
        zt = [r for r in self.rows if r["ck"] == "600918.SS"]
        self.assertTrue(zt and zt[0]["local_code"].startswith("SH:"))

    def test_szse_cb_joins_on_conversion_stock(self):
        r = next(x for x in self.rows if x["local_code"] == "SZ:123071")
        self.assertEqual(r["ck"], "300569.SZ")
        self.assertIn("maturity_is_conversion_end", r["flags"])

    def test_szse_two_char_abbr_does_not_join(self):
        r = next(x for x in self.rows if x["issuer"] == "澄港")
        self.assertIsNone(r["ck"])                       # 2-char cores are ambiguous across issuers

    def test_szse_abbr_join_flagged(self):
        row = {"zqdm": "<u>149999</u>", "zqjc": "25深物业01", "dqrq": "2030-01-01", "pmll": "2.1", "fxlyy": "5"}
        comp = {"000011.SZ": {"full": "深圳市物业发展(集团)股份有限公司", "abbr": "深物业A"}}
        rows, _ = A.parse_china({}, ({"cpml_zq_gsz": [row]}, [], {}), comp, [U("000011.SZ", "China")], AS_OF)
        self.assertEqual(rows[0]["ck"], "000011.SZ")
        self.assertIn("abbr_match", rows[0]["flags"])
        self.assertEqual(rows[0]["amount"], 5e8)

    def test_szse_cb_list_refuses_history(self):
        class H:
            def json(self, url, **kw):
                return [{"metadata": {"recordcount": 368619, "pagecount": 18431}, "data": []}]
        with tempfile.TemporaryDirectory() as d:
            old, A.CACHE_DIR = A.CACHE_DIR, Path(d)
            try:
                with self.assertRaises(RuntimeError):
                    A.szse_cb_list(H(), AS_OF)
            finally:
                A.CACHE_DIR = old


class HongKongJapanSingapore(unittest.TestCase):
    def test_hk_quote_terms_and_join(self):
        rows, _ = A.parse_hongkong(CH["hongkong"]["stocklist"], CH["hongkong"]["quotes"], AS_OF,
                                   lambda n, c: "PTT.BK" if n.startswith("PTT") else None)
        r = next(x for x in rows if x["local_code"] == "HK:2527")
        self.assertEqual((r["isin"], r["coupon"], r["maturity"], r["amount"], r["ck"]),
                         ("USY71548AX22", 5.875, "2035-08-03", 53297000.0, "PTT.BK"))
        self.assertIn("professional_only", r["flags"])
        self.assertTrue(all(x["price"] is None for x in rows))

    def test_tpbm_parse(self):
        issues = A.parse_tpbm_html(CH["japan_html"])
        self.assertTrue(any(i["issuer"] == "Japan Exchange Group, Inc." for i in issues))
        t = A.parse_issue_terms("Japan International Cooperation Agency JPY 10,200,000,000 1.787 per cent FILP")
        self.assertEqual((t["coupon"], t["ccy"], t["amount"]), (1.787, "JPY", 10200000000.0))

    def test_sgx_names(self):
        self.assertEqual(A.parse_sgx_name("FPTrea 4.49%270916XB#")[:3], ("FPTrea", 4.49, "2027-09-16"))
        self.assertTrue(A.parse_sgx_name("FirstSponsor4.85%PCCS#")[3])
        self.assertEqual(A.parse_sgx_name("Sunpower cb7%300403")[2], "2030-04-03")


class Output(unittest.TestCase):
    def test_write_market_meta_counts(self):
        rows = [A.make_row(isin="X", ck="A.TW", maturity="2030-01-01"), A.make_row(isin="Y", ck=None)]
        with tempfile.TemporaryDirectory() as d:
            meta = A.write_market("demo", {"source": "s"}, rows, out_dir=d)
            out = json.loads((Path(d) / "demo.json").read_text())
        self.assertEqual((meta["n"], meta["n_companies"]), (2, 1))
        self.assertEqual(out["rows"][0]["ck"], "A.TW")


if __name__ == "__main__":
    unittest.main()
