"""Offline checks for the IBKR bond probe helpers (no network, no Gateway).

Run: python3 -m pytest -q probes/test_ibkr_bond_probe.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ibkr_bond_probe import compact, isin_check_digit, parse_desc  # noqa: E402


class ParseDesc(unittest.TestCase):
    def test_fraction_coupon_two_digit_year(self):
        self.assertEqual(parse_desc("CRWV 9 1/4 06/01/30"),
                         {"issuer": "CRWV", "coupon": 9.25, "maturity": "20300601"})

    def test_decimal_coupon(self):
        self.assertEqual(parse_desc("BMW 0.78 10/01/27")["coupon"], 0.78)

    def test_float_and_four_digit_year(self):
        self.assertEqual(parse_desc("F Float 09/29/30")["coupon"], "Float")
        self.assertEqual(parse_desc("BHP 4 3/4 04/22/2076")["maturity"], "20760422")

    def test_zero_coupon_and_garbage(self):
        self.assertEqual(parse_desc("TOYOTA 0 01/13/28")["coupon"], 0.0)
        self.assertEqual(parse_desc("not a bond"), {})
        self.assertEqual(parse_desc(""), {})


class IsinCheckDigit(unittest.TestCase):
    def test_known_isins(self):
        self.assertEqual(isin_check_digit("US037833AK6"), "US037833AK68")   # Apple
        self.assertEqual(isin_check_digit("XS205648801"), "XS2056488013")   # Toyota
        self.assertEqual(isin_check_digit("USN82008AU2"), "USN82008AU28")   # Siemens


class Compact(unittest.TestCase):
    def test_keeps_only_search_fields(self):
        out = {"all_bonds": {"X": [{"conId": 1, "tradingClass": "X", "isin": "US0", "secIdList": {},
                                    "descAppend": "X 1 01/01/30", "desc_coupon": 1.0,
                                    "desc_maturity": "20300101", "coupon": 0, "longName": ""}]}}
        compact(out)
        self.assertNotIn("longName", out["all_bonds"]["X"][0])
        self.assertEqual(out["all_bonds"]["X"][0]["desc_maturity"], "20300101")


if __name__ == "__main__":
    unittest.main()
