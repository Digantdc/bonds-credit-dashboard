"""Sovereign holders + who-owns-whom (lane SOV_B): parsers and builders on saved raw fixtures. No network.

Fixtures (tests/fixtures/sovereign/): TIC tables in all three layouts (legacy fixed-width mfh.txt, history file
mfhhis01 excerpt incl. a pre-2012 series-break block, current slt_table5, SLT Table 3 excerpt), a small Eurostat
gov_10dd_ggd JSON-stat response, BoJ flow-of-funds, IMF PIP + GFS_SFCP SDMX, World Bank QPSD + IDS pages, and
FiscalData / SOMA rows around end-Aug 2025 and end-Aug 2026.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline", "sovereign"))
import common as C  # noqa: E402
import holders_common as H  # noqa: E402
import holders  # noqa: E402
import bilateral  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "sovereign")
C.set_offline(True)                       # belt and braces: nothing here may touch the network

MAPS = {"iso3_to_iso2": {"USA": "US", "JPN": "JP", "CHN": "CN", "ITA": "IT", "DEU": "DE", "GRC": "GR", "IND": "IN",
                         "RUS": "RU", "PAK": "PK", "ARG": "AR", "SWE": "SE", "KOR": "KR", "GBR": "GB"},
        "iso2_to_iso3": {"US": "USA", "JP": "JPN", "CN": "CHN", "IT": "ITA", "DE": "DEU", "GR": "GRC", "EL": "GRC",
                         "IN": "IND", "SE": "SWE"},
        "name": {"USA": "United States", "JPN": "Japan", "CHN": "China", "ITA": "Italy", "DEU": "Germany",
                 "GRC": "Greece", "IND": "India", "RUS": "Russian Federation", "PAK": "Pakistan"}}


def fx_fixed():
    import pandas as pd
    rows = []
    for d in ("2024-12-31", "2025-06-30", "2025-12-31", "2026-03-31", "2026-06-30"):
        rows += [{"symbol": "EUR", "date": pd.Timestamp(d), "value": 0.9},
                 {"symbol": "JPY", "date": pd.Timestamp(d), "value": 150.0},
                 {"symbol": "SEK", "date": pd.Timestamp(d), "value": 10.0}]
    return H.FX(frame=pd.DataFrame(rows))


def read(name, mode="text"):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f) if mode == "json" else f.read()


def parts_sum(rec):
    return sum(rec["pct"][k] for k in rec["parts"])


class TestTicParsers(unittest.TestCase):
    def test_legacy_fixed_width(self):
        d = H.parse_mfh(read("tic_mfh_legacy.txt"))
        self.assertEqual(len(d), 13)
        jan = d["2023-01"]
        self.assertAlmostEqual(jan["Japan"], 1104.4)
        self.assertAlmostEqual(jan["China, Mainland"], 859.4)
        self.assertAlmostEqual(jan["United Kingdom"], 668.3)
        self.assertAlmostEqual(jan["Cayman Islands"], 285.3)
        self.assertAlmostEqual(jan["GRAND_TOTAL"], 7402.5)
        self.assertAlmostEqual(jan["FOREIGN_OFFICIAL"], 3713.9)
        self.assertAlmostEqual(jan["FOREIGN_OFFICIAL_BILLS"], 249.6)
        self.assertAlmostEqual(jan["FOREIGN_OFFICIAL_BONDS"], 3464.3)
        self.assertAlmostEqual(d["2022-01"]["Japan"], 1299.9)          # last column = oldest month
        # official parts add up to the official total
        self.assertAlmostEqual(jan["FOREIGN_OFFICIAL_BILLS"] + jan["FOREIGN_OFFICIAL_BONDS"], jan["FOREIGN_OFFICIAL"],
                               places=1)

    def test_table5_tab_layout(self):
        d = H.parse_mfh(read("tic_slt_table5.txt"))
        self.assertEqual(max(d), "2026-08")
        a = d["2026-08"]
        self.assertAlmostEqual(a["Japan"], 1068.3)
        self.assertAlmostEqual(a["China, Mainland"], 590.7)
        self.assertAlmostEqual(a["United Kingdom"], 1009.5)
        self.assertAlmostEqual(a["Cayman Islands"], 463.0)
        self.assertAlmostEqual(a["GRAND_TOTAL"], 9331.7)
        self.assertAlmostEqual(a["FOREIGN_OFFICIAL"], 3755.6)
        self.assertAlmostEqual(a["FOREIGN_OFFICIAL_BILLS"], 312.2)
        self.assertIn("Korea, South", a)

    def test_history_file_blocks_and_series_break(self):
        d = H.parse_mfh(read("tic_mfhhis01_excerpt.txt"))
        self.assertAlmostEqual(d["2025-12"]["Japan"], 1185.5)
        self.assertAlmostEqual(d["2025-12"]["GRAND_TOTAL"], 9269.5)
        self.assertAlmostEqual(d["2025-12"]["FOREIGN_OFFICIAL"], 3877.7)
        self.assertAlmostEqual(d["2025-01"]["Japan"], 1079.3)
        # 2010 block: two June columns (series break) -> the first (newer series) wins; footnote mark stripped
        self.assertAlmostEqual(d["2010-06"]["Japan"], 799.9)
        self.assertAlmostEqual(d["2010-12"]["United Kingdom"], 269.0)
        self.assertAlmostEqual(d["2010-02"]["Japan"], 768.2)
        self.assertNotIn("2010-13", d)
        self.assertEqual(H.parse_mfh(read("tic_mfhhis01_excerpt.txt"), min_period="2012-01").keys() & {"2010-06"},
                         set())

    def test_table3_all_countries(self):
        vals, codes = H.parse_tic_table3(read("tic_slt_table3_excerpt.txt"))
        self.assertAlmostEqual(vals["Japan"]["2026-08"], 1068.283)
        self.assertAlmostEqual(vals["Grand Total"]["2026-08"], 9331.654)
        self.assertEqual(codes["Japan"], "42609")
        for n in vals:
            self.assertTrue(n in H.TIC_ISO3 or n in H.TIC_AGGREGATES, n)

    def test_labels(self):
        self.assertEqual(H.tic_label('"China, Mainland"'), "China, Mainland")
        self.assertEqual(H.tic_label("United Kingdom 2/"), "United Kingdom")
        self.assertEqual(H.tic_label("Of Which: Foreign Official"), "FOREIGN_OFFICIAL")
        self.assertEqual(H.tic_label(" For. Official"), "FOREIGN_OFFICIAL")
        self.assertEqual(H.TIC_ISO3["Korea"], H.TIC_ISO3["Korea, South"])
        self.assertIn("CYM", H.CUSTODIAL)


class TestJsonStat(unittest.TestCase):
    def test_index_arithmetic(self):
        j = read("holders_estat_ggd.json", "json")
        ids, size, index = H.jsonstat_dims(j)
        # row-major: pos = ((… (i0*n1 + i1)*n2 + i2) …)
        sel = {"sector2": "S2", "geo": "IT", "time": "2025"}
        exp = 0
        for k, n in zip(ids, size):
            exp = exp * n + (index[k][sel[k]] if k in sel else 0)
        self.assertEqual(H.jsonstat_pos(j, **sel), exp)
        self.assertIsNone(H.jsonstat_pos(j, sector2="S2", geo="XX", time="2025"))

    def test_sectors_add_up(self):
        j = read("holders_estat_ggd.json", "json")
        for g in ("IT", "DE"):
            tot = H.jsonstat_get(j, sector2="S1_S2", geo=g, time="2025")
            parts = sum(H.jsonstat_get(j, sector2=s, geo=g, time="2025")
                        for s in ("S121", "S122_S123", "S124-S129", "S11_S14_S15", "S2"))
            self.assertAlmostEqual(parts / tot, 1.0, delta=0.005)

    def test_eurostat_records(self):
        recs = holders.build_eurostat(read("holders_estat_ggd.json", "json"), fx_fixed(), MAPS)
        self.assertIn("GRC", recs)                     # EL -> GR -> GRC
        it = recs["ITA"]
        self.assertEqual(it["as_of"], "2025")
        self.assertAlmostEqual(parts_sum(it), 100.0, delta=0.5)
        self.assertAlmostEqual(it["pct"]["domestic"] + it["pct"]["foreign"], 100.0, delta=0.5)
        self.assertTrue(25 <= it["pct"]["foreign"] <= 45, it["pct"]["foreign"])
        self.assertIsNotNone(it["yoy"]["foreign_pp"])
        self.assertGreater(it["total_usd_bn"], 2000)   # ~EUR 3.1 tn at 0.9 EUR per USD


class TestBuilders(unittest.TestCase):
    def test_record_shares(self):
        pts = [("2024", {"cb": 10.0, "dom_banks": 20.0, "dom_nonbanks": 30.0, "foreign": 40.0}),
               ("2025", {"cb": 12.0, "dom_banks": 18.0, "dom_nonbanks": 30.0, "foreign": 45.0})]
        r = holders.record(pts, ["cb", "dom_banks", "dom_nonbanks", "foreign"], "x", "b", "year",
                           usd_of=lambda p, t: t)
        self.assertAlmostEqual(parts_sum(r), 100.0, delta=0.5)
        self.assertAlmostEqual(r["pct"]["foreign"], 45 / 105 * 100, places=1)
        self.assertAlmostEqual(r["yoy"]["foreign_pp"], 45 / 105 * 100 - 40.0, places=1)
        self.assertAlmostEqual(r["yoy"]["foreign_usd_pct"], 12.5, places=1)
        self.assertIsNone(r["pct"]["for_official"])     # contract keys always present

    def test_boj(self):
        r = holders.build_boj(H.boj_series(read("holders_boj_fof.json", "json")), fx_fixed())
        self.assertEqual(r["as_of"], "2026Q2")
        self.assertAlmostEqual(parts_sum(r), 100.0, delta=0.5)
        self.assertTrue(35 <= r["pct"]["cb"] <= 55, r["pct"]["cb"])
        self.assertTrue(40 <= r["detail"]["bonds_only"]["cb_pct"] <= 55)
        self.assertGreater(r["total_usd_bn"], 5000)

    def test_us_buildup(self):
        rec, us = holders.build_us(read("holders_penny.json", "json"), read("holders_soma.json", "json"),
                                   read("tic_slt_table3_excerpt.txt"), None, read("tic_slt_table5.txt"))
        self.assertEqual(rec["as_of"], "2026-08")
        self.assertAlmostEqual(parts_sum(rec), 100.0, delta=0.5)
        self.assertAlmostEqual(rec["usd_bn"]["foreign"], 9331.7, delta=1)
        self.assertAlmostEqual(rec["usd_bn"]["for_official"], 3755.6, delta=1)
        self.assertEqual(rec["yoy"]["vs_period"], "2025-08")
        sp = us["split"]
        self.assertAlmostEqual(sum(sp["usd_bn"].values()), sp["total"], delta=1)
        self.assertGreater(sp["foreign_pct_of_public"], sp["foreign_pct_of_total"])
        tic = us["tic"]
        named = [h for h in tic["holders"] if h["iso3"] != "OTH"]   # the excerpt lists 5 countries: OTH is large
        self.assertEqual(named[0]["iso3"], "JPN")
        self.assertAlmostEqual(named[0]["d12m_pct"], (1068.283 / 1183.904 - 1) * 100, places=0)
        cym = [h for h in tic["holders"] if h["iso3"] == "CYM"][0]
        self.assertTrue(cym["custodial"])
        self.assertAlmostEqual(sum(h["usd_bn"] for h in tic["holders"]), tic["foreign_total"], delta=0.5)
        self.assertAlmostEqual(tic["foreign_official_bills"], 312.2)

    def test_qpsd_d1_basis_and_unit_guard(self):
        recs = holders.build_qpsd(H.wb_rows(read("holders_qpsd.json", "json")))
        self.assertNotIn("KOR", recs)                   # ~1000x too small at source -> skipped
        gb = recs["GBR"]
        self.assertTrue(gb["detail"]["basis_d1"])
        self.assertAlmostEqual(parts_sum(gb), 100.0, delta=0.5)
        self.assertGreater(gb["pct"]["foreign"], gb["detail"]["foreign_pct_all_instruments"])
        self.assertEqual(recs["CHN"]["detail"]["level"], "CG")

    def test_gfs(self):
        recs = holders.build_gfs(H.sdmx_series(read("holders_gfs.xml")), fx_fixed())
        se = recs["SWE"]
        self.assertTrue(se["_fine"])
        self.assertIn("cb", se["parts"])
        self.assertAlmostEqual(parts_sum(se), 100.0, delta=0.5)
        self.assertEqual(recs["KOR"]["parts"], ["domestic", "foreign"])

    def test_assemble_priority(self):
        a = {"ITA": holders.record([("2025", {"cb": 1.0, "dom_banks": 1.0, "dom_nonbanks": 1.0, "foreign": 1.0})],
                                   ["cb", "dom_banks", "dom_nonbanks", "foreign"], "eurostat_ggd", "b", "year")}
        b = {"ITA": holders.record([("2026Q2", {"domestic": 3.0, "foreign": 1.0})], ["domestic", "foreign"],
                                   "wb_qpsd", "b", "quarter")}
        out = holders.assemble({"eurostat_ggd": a, "wb_qpsd": b}, MAPS)
        self.assertEqual(out["ITA"]["source"], "eurostat_ggd")
        self.assertEqual(out["ITA"]["cross_check"]["wb_qpsd"]["foreign_pct"], 25.0)


class TestBilateral(unittest.TestCase):
    def test_tic_edges(self):
        edges, prev, as_of = bilateral.tic_edges(read("tic_slt_table3_excerpt.txt"))
        self.assertEqual(as_of, "2026-08")
        by = {e["holder"]: e for e in edges}
        self.assertAlmostEqual(by["JPN"]["usd_bn"], 1068.28, places=1)
        self.assertTrue(by["BEL"]["custodial"])
        self.assertIn("IRO", by)
        self.assertNotIn("Grand Total", by)
        self.assertAlmostEqual(prev[("CHN", "USA", "treasuries")], 699.7, delta=0.1)

    def test_pip_edges(self):
        edges, prev, year = bilateral.pip_edges([read("holders_pip.xml")], MAPS)
        self.assertEqual(year, "2025")
        by = {(e["holder"], e["issuer"]): e for e in edges}
        self.assertAlmostEqual(by[("JPN", "USA")]["usd_bn"], 1230.2, delta=1)   # $ units -> $bn
        self.assertNotIn(("JPN", "JPN"), by)
        self.assertFalse(any(e["issuer"] == "G001" for e in edges))             # world aggregate dropped
        self.assertIn(("JPN", "USA", "debt_securities_all_issuers"), prev)

    def test_ids_edges_and_lists(self):
        edges, prev, year = bilateral.ids_edges([read("holders_ids.json", "json")], MAPS)
        self.assertEqual(year, "2024")
        by = {(e["holder"], e["issuer"]): e for e in edges}
        self.assertIn(("JPN", "IND"), by)
        self.assertIn(("CHN", "PAK"), by)
        self.assertFalse(any(e["holder"] in (None, "WLD") for e in edges))
        hof, hby = bilateral.top_lists(edges, prev, MAPS["name"])
        self.assertEqual(hof["IND"][0]["holder"], "JPN")
        self.assertLessEqual(len(hof["IND"]), bilateral.TOP)


if __name__ == "__main__":
    unittest.main()
