"""Paths and constants for the bonds dashboard (sibling of sp500-dashboard / sg-nation-tracker)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
HIST = DATA / "history"
WEB = ROOT / "web"
WEBDATA = WEB / "data"
WEBHIST = WEBDATA / "hist"
STATE = ROOT / "state"
LOGS = ROOT / "logs"
PORT = 8802

for _p in (RAW, HIST, WEBDATA, WEBHIST, STATE, LOGS):
    _p.mkdir(parents=True, exist_ok=True)

# Rating codes as TradingView serves them: 10 per notch, 750 = AAA/Aaa ... 500 = not rated.
# Decoded from the FINRA universe on 2026-09-22 (MSFT/AAPL 750, US agencies 740 after the
# May-2025 US sovereign cut to Aa1, Ford Credit 650 = Ba1, Braskem/Trinseo 530 = default).
RATING_SP = {
    750: "AAA", 740: "AA+", 730: "AA", 720: "AA-", 710: "A+", 700: "A", 690: "A-",
    680: "BBB+", 670: "BBB", 660: "BBB-", 650: "BB+", 640: "BB", 630: "BB-",
    620: "B+", 610: "B", 600: "B-", 590: "CCC+", 580: "CCC", 570: "CCC-",
    560: "CC", 550: "C", 540: "SD", 530: "D", 500: "NR",
}
RATING_MOODYS = {
    750: "Aaa", 740: "Aa1", 730: "Aa2", 720: "Aa3", 710: "A1", 700: "A2", 690: "A3",
    680: "Baa1", 670: "Baa2", 660: "Baa3", 650: "Ba1", 640: "Ba2", 630: "Ba3",
    620: "B1", 610: "B2", 600: "B3", 590: "Caa1", 580: "Caa2", 570: "Caa3",
    560: "Ca", 550: "C", 540: "C", 530: "D", 500: "NR",
}
IG_MIN = 660          # BBB- / Baa3 is the last investment-grade notch
JUNK_TOP = 650        # BB+ / Ba1
DISTRESS_SPREAD_BP = 1000   # the classic distressed definition: >= 1,000 bp over Treasuries
DISTRESS_YTW = 10.0
DISTRESS_NEAR_PAR = (0.25, 97.0)   # but not a bond about to be repaid: under 3 months left and priced at 97 or more, where a
                                   # one-point discount annualises to 10%+ (Deutsche Bank Jan 2027 at 99.5: 11%)

TREASURY = ["US01MY", "US03MY", "US06MY", "US01Y", "US02Y", "US03Y", "US05Y",
            "US07Y", "US10Y", "US20Y", "US30Y"]
ETFS = ["AMEX:HYG", "AMEX:LQD", "AMEX:JNK", "NASDAQ:TLT", "TVC:MOVE"]
