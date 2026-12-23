#!/usr/bin/env python3
"""Long histories behind the Invest tab, kept in data/invest/*.parquet (git-ignored vendor data).

  gov.parquet     symbol,date,close   TVC:{ISO2}{tenor} benchmark yields at full TradingView depth (US 1970s, most 1990s)
  fx.parquet      symbol,date,close   local currency per USD, by currency code
  macro.parquet   symbol,date,close   CPI inflation (IRYY) and policy rate (INTR) by country, TradingView ECONOMICS:*
  credit.parquet  symbol,date,close   ICE BofA spreads / total-return indices, TIPS yields, term premium (TradingView FRED:*)

    python3 -m invest.series --seed      # full-depth pull (~200 short websocket sessions, 3-4 min); run once
    python3 -m invest.series             # daily top-up: yields and FX from the Cockpit store, credit from 40-bar pulls
"""
import argparse
import asyncio
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent.parent))
import config as C  # noqa: E402
import history as H  # noqa: E402

DIR = C.DATA / "invest"
SP = C.ROOT.parent / "sp500-dashboard"
MACRO = SP / "data" / "macro_history.parquet"
FXCK = SP / "data" / "fx_series.parquet"
TEN = {"01Y": 1, "02Y": 2, "03Y": 3, "05Y": 5, "10Y": 10, "20Y": 20, "30Y": 30}
GOV_RE = re.compile(r"^TVC:[A-Z]{2}(01|02|03|05|10|20|30)Y$")
FX = {"EUR": ("FX_IDC:EURUSD", True), "GBP": ("FX_IDC:GBPUSD", True), "AUD": ("FX_IDC:AUDUSD", True),
      **{c: (f"FX_IDC:USD{c}", False) for c in
         "SGD JPY INR KRW HKD TWD CAD CHF SEK DKK NOK PLN CNY".split()}}
CREDIT = ["BAMLC0A0CM", "BAMLC0A1CAAA", "BAMLC0A2CAA", "BAMLC0A3CA", "BAMLC0A4CBBB",
          "BAMLH0A0HYM2", "BAMLH0A1HYBB", "BAMLH0A2HYB", "BAMLH0A3HYC", "BAMLHE00EHYIOAS", "BAMLEMCBPIOAS",
          "BAMLEMRACRPIASIAOAS", "BAMLEMRLCRPILAOAS",
          "BAMLCC0A0CMTRIV", "BAMLCC0A1AAATRIV", "BAMLCC0A2AATRIV", "BAMLCC0A3ATRIV", "BAMLCC0A4BBBTRIV",
          "BAMLHYH0A0HYM2TRIV", "BAMLHYH0A1BBTRIV", "BAMLHYH0A2BTRIV", "BAMLHYH0A3CMTRIV", "BAMLHE00EHYITRIV",
          "BAMLEMCBPITRIV", "BAMLC0A0CMEY", "BAMLH0A0HYM2EY", "BAMLHE00EHYIEY", "BAMLEMCBPIEY",
          "BAMLC0A1CAAAEY", "BAMLC0A2CAAEY", "BAMLC0A3CAEY", "BAMLC0A4CBBBEY", "BAMLH0A1HYBBEY", "BAMLH0A2HYBEY",
          "BAMLH0A3HYCEY",
          "DFII5", "DFII10", "DFII30", "T5YIE", "T10YIE", "THREEFYTP10", "DRTSCILM", "DTB3"]


RAW = ["TVC:MOVE"]                               # Treasury implied volatility, kept in credit.parquet beside the FRED series
ISO = "US IN JP KR HK TW CA SG GB DE FR CH NL IT ES SE DK NO PL FI AU CN".split()
MACRO_SYMS = [f"ECONOMICS:{c}{k}" for c in ISO for k in ("IRYY", "INTR")]


def frame(res):
    rows = [(k, d, v) for k, bars in res.items() for d, v in H.series(bars)]
    x = pd.DataFrame(rows, columns=["symbol", "date", "close"])
    x["date"] = pd.to_datetime(x["date"])
    return x[x["date"] >= "1970-02-01"]             # the vendor's epoch-zero bars are not data


def pull(syms, n, conc=6):
    return asyncio.run(H.pull_many([(s, H.spec_plain(s)) for s in syms], n, conc, gap=0.15, retries=2))


def split(df):
    """{symbol: daily closes}. One pass over the store; filtering it once per symbol cost 20 s a build."""
    return {k: x.set_index("date")["close"].sort_index() for k, x in df.groupby("symbol", sort=False)}


def merge(path, new):
    """New rows win on (symbol, date); nothing already stored is dropped."""
    old = pd.read_parquet(path) if path.exists() else new.iloc[:0]
    x = pd.concat([old, new]).drop_duplicates(["symbol", "date"], keep="last").sort_values(["symbol", "date"])
    x.reset_index(drop=True).to_parquet(path, index=False)
    return x


def gov_symbols():
    s = pd.read_parquet(MACRO, columns=["symbol"])["symbol"].unique()
    return sorted(x for x in s if GOV_RE.match(x))


def fx_frame(res):
    x = frame(res)
    out = []
    for ccy, (sym, inv) in FX.items():
        z = x[x["symbol"] == sym].copy()
        z["symbol"] = ccy
        z["close"] = 1 / z["close"] if inv else z["close"]
        out.append(z)
    return pd.concat(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", choices=["gov", "fx", "credit", "macro", "all"], nargs="?", const="all")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    DIR.mkdir(parents=True, exist_ok=True)
    if a.seed:
        if a.seed in ("gov", "all"):
            g = merge(DIR / "gov.parquet", frame(pull(gov_symbols(), 14000)))
            print("gov", g.symbol.nunique(), len(g))
        if a.seed in ("fx", "all"):
            f = merge(DIR / "fx.parquet", fx_frame(pull([s for s, _ in FX.values()], 12000)))
            print("fx", f.symbol.nunique(), len(f))
        if a.seed in ("credit", "all"):
            c = merge(DIR / "credit.parquet", frame(pull(["FRED:" + s for s in CREDIT] + RAW, 14000)))
            print("credit", c.symbol.nunique(), len(c))
        if a.seed in ("macro", "all"):
            m = merge(DIR / "macro.parquet", frame(pull(MACRO_SYMS, 14000)))
            print("macro", m.symbol.nunique(), len(m))
        return 0
    m = pd.read_parquet(MACRO)
    m["date"] = pd.to_datetime(m["date"])
    m = m[m["symbol"].str.match(GOV_RE)]
    g = merge(DIR / "gov.parquet", m[["symbol", "date", "close"]])
    done = g["symbol"].map(m.groupby("symbol")["date"].max())       # a seed pull can include today's unfinished bar
    today = pd.Timestamp.today().normalize()                        # finished days only, so every market shares one date
    g = g[(done.isna() | (g["date"] <= done)) & (g["date"] < today)]
    g.reset_index(drop=True).to_parquet(DIR / "gov.parquet", index=False)
    f = pd.read_parquet(FXCK).rename(columns={"value": "close"})
    f["date"] = pd.to_datetime(f["date"])
    f = merge(DIR / "fx.parquet", f[f["symbol"].isin(FX)][["symbol", "date", "close"]])
    note = ""
    if not a.offline:
        want = ["FRED:" + s for s in CREDIT] + RAW + MACRO_SYMS
        new = frame(pull(want, 40))
        miss = sorted(set(want) - set(new["symbol"]))
        note = f" · missing {miss}" if miss else ""
        econ = new["symbol"].str.startswith("ECONOMICS:")
        merge(DIR / "credit.parquet", new[~econ])
        merge(DIR / "macro.parquet", new[econ])
    c = pd.read_parquet(DIR / "credit.parquet")
    print(f"invest series: yields to {g.date.max():%Y-%m-%d}, fx to {f.date.max():%Y-%m-%d}, "
          f"credit to {c.date.max():%Y-%m-%d}{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
