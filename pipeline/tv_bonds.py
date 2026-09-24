"""TradingView scanner client for bonds.

Anonymous HTTP endpoints, same transport as sp500-dashboard/pipeline/tv_source.py:
  scanner.tradingview.com/bond/scan   -> every listed bond (169k rows; 23,950 on FINRA/TRACE)
  scanner.tradingview.com/bonds/scan  -> government benchmark yields (TVC:US10Y ...)
  scanner.tradingview.com/america/scan-> the issuers' listed stocks
Unknown column names come back as null (not an error), so the column list below is the
set that was verified non-null on 2026-09-22 (see docs/DATA_NOTES.md).
"""
import json
import socket
import ssl
import time
import urllib.error
import urllib.request

try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # pragma: no cover
    _CTX = ssl.create_default_context()

HEADERS = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0",
           "Origin": "https://www.tradingview.com", "Referer": "https://www.tradingview.com/"}
BOND_URL = "https://scanner.tradingview.com/bond/scan"
GOV_URL = "https://scanner.tradingview.com/bonds/scan"
US_URL = "https://scanner.tradingview.com/america/scan"
GLOBAL_URL = "https://scanner.tradingview.com/global/scan"
RETRIES, BACKOFF = 3, (2, 6)

BOND_COLUMNS = [
    "name", "description", "close", "change", "change_abs", "open", "high", "low", "volume",
    "current_coupon", "coupon_frequency", "maturity_date", "issue_date", "years_to_maturity", "fundamental_currency_code",
    "yield_to_maturity", "yield_to_worst", "yield_to_call", "current_yield",
    "g_spread", "z_spread", "macaulay_duration", "modified_duration",
    "outstanding_amount", "isin", "cusip", "bond_issuer", "sector", "industry", "country",
    "typespecs", "bond_snp_rating_lt", "bond_moodys_rating_lt", "bond_fitch_rating_lt",
    "bond_snp_rating_lt_h", "bond_moodys_rating_lt_h", "bond_fitch_rating_lt_h",
    "all_time_high", "all_time_low", "time", "update_mode",
]
STOCK_COLUMNS = ["name", "description", "close", "change", "Perf.W", "Perf.1M", "Perf.3M",
                 "Perf.6M", "Perf.YTD", "Perf.Y", "market_cap_basic", "sector", "industry",
                 "exchange", "price_52_week_high", "price_52_week_low", "update_mode", "time"]


def post(url, payload, timeout=90):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body, headers=HEADERS, method="POST")
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
                return json.load(r)
        except (urllib.error.URLError, socket.gaierror, socket.timeout, ConnectionError,
                TimeoutError) as e:
            if attempt == RETRIES - 1:
                raise
            wait = BACKOFF[min(attempt, len(BACKOFF) - 1)]
            print(f"TV scanner {type(e).__name__} ({e}) - retry {attempt + 2}/{RETRIES} in {wait}s")
            time.sleep(wait)


def _rows(payload, columns):
    return [dict(zip(columns, r["d"]), tv_symbol=r["s"]) for r in payload.get("data", [])]


def fetch_bonds(exchange="FINRA", page=30000):
    """Every bond on one exchange. FINRA = US TRACE prints (corporate + agency)."""
    out, start = [], 0
    while True:
        pl = post(BOND_URL, {"columns": BOND_COLUMNS,
                             "filter": [{"left": "exchange", "operation": "equal", "right": exchange}],
                             "sort": {"sortBy": "name", "sortOrder": "asc"},
                             "range": [start, start + page]})
        rows = _rows(pl, BOND_COLUMNS)
        out.extend(rows)
        total = pl.get("totalCount", 0)
        start += page
        if not rows or start >= total:
            break
    return out, total


def fetch_bonds_multi(exchanges, page=30000):
    """Bonds across several venues (the European listings); each venue is paged separately.
    Adds 'exchange' to every row."""
    out, total = [], 0
    for ex in exchanges:
        start = 0
        while True:
            pl = post(BOND_URL, {"columns": BOND_COLUMNS + ["exchange"],
                                 "filter": [{"left": "exchange", "operation": "equal", "right": ex},
                                            {"left": "typespecs", "operation": "has", "right": ["corporate"]}],
                                 "sort": {"sortBy": "name", "sortOrder": "asc"},
                                 "range": [start, start + page]})
            rows = _rows(pl, BOND_COLUMNS + ["exchange"])
            out.extend(rows)
            total += pl.get("totalCount", 0) if start == 0 else 0
            start += page
            if not rows or start >= pl.get("totalCount", 0):
                break
    return out, total


def fetch_curves(names):
    """government benchmark yields by TVC name (US02Y, DE10Y, GB05Y, CH10Y, SE10Y ...)"""
    pl = post(GOV_URL, {"columns": ["name", "close"],
                        "filter": [{"left": "name", "operation": "in_range", "right": list(names)}], "range": [0, 200]})
    return {r["d"][0]: r["d"][1] for r in pl.get("data", [])}


def fetch_fx(pairs=("FX_IDC:EURUSD", "FX_IDC:GBPUSD", "FX_IDC:USDCHF", "FX_IDC:USDSEK", "FX_IDC:USDNOK", "FX_IDC:USDDKK",
                    "FX_IDC:AUDUSD", "FX_IDC:USDCAD", "FX_IDC:USDJPY", "FX_IDC:USDHKD", "FX_IDC:USDSGD", "FX_IDC:USDCNY",
                    "FX_IDC:USDPLN", "FX_IDC:USDZAR")):
    """USD per unit of currency: {'EUR': 1.14, 'GBP': 1.33, 'CHF': 1.22, ...}"""
    q = fetch_symbols(list(pairs), columns=("name", "close"))
    fx = {"USD": 1.0}
    for sym, r in q.items():
        name, px = r.get("name") or sym.split(":")[1], r.get("close")
        if not px:
            continue
        if name.startswith("USD"):
            fx[name[3:]] = 1.0 / px
        else:
            fx[name[:3]] = px
    return fx


def fetch_treasury(names):
    pl = post(GOV_URL, {"columns": ["name", "description", "close", "change", "change_abs", "time"],
                        "filter": [{"left": "name", "operation": "in_range", "right": list(names)}],
                        "range": [0, 50]})
    return _rows(pl, ["name", "description", "close", "change", "change_abs", "time"])


def fetch_stocks(tickers, batch=400):
    """US-listed stocks by ticker (NYSE/NASDAQ/AMEX). Duplicates (OTC listings) are dropped
    by keeping the largest market cap per ticker."""
    tickers = sorted(set(t for t in tickers if t))
    best = {}
    for i in range(0, len(tickers), batch):
        chunk = tickers[i:i + batch]
        pl = post(US_URL, {"columns": STOCK_COLUMNS,
                           "filter": [{"left": "name", "operation": "in_range", "right": chunk},
                                      {"left": "exchange", "operation": "in_range",
                                       "right": ["NYSE", "NASDAQ", "AMEX"]}],
                           "range": [0, len(chunk) * 3]})
        for r in _rows(pl, STOCK_COLUMNS):
            k = r["name"]
            if k not in best or (r.get("market_cap_basic") or 0) > (best[k].get("market_cap_basic") or 0):
                best[k] = r
    return best


def fetch_symbols(tv_tickers, columns=("name", "description", "close", "change", "Perf.W",
                                        "Perf.1M", "Perf.YTD", "Perf.Y", "update_mode", "time")):
    pl = post(GLOBAL_URL, {"symbols": {"tickers": list(tv_tickers)}, "columns": list(columns)})
    return {r["s"]: dict(zip(columns, r["d"])) for r in pl.get("data", [])}
