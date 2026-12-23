"""Build the bonds dashboard feeds from the TradingView FINRA (TRACE) bond universe.

Outputs (web/data/):
  home.json     verdict + KPIs + ranked boards (the only page most readers need)
  issuers.json  one row per issuer family (FINRA ticker prefix), stock joined
  bonds.json    every FINRA bond, columnar
  actions.json  S&P rating actions reconstructed from per-bond rating histories
  curve.json    Treasury curve, credit ETFs, spread-by-rating calibration table
Every file carries a `meta` envelope (tab, generated, as_of, sources, notes) like the
nation tracker. Run with --offline to rebuild from the latest raw pull.
"""
import argparse
import collections
import datetime as dt
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C          # noqa: E402
import tv_bonds as TV       # noqa: E402
import day_curves           # noqa: E402
import eu_bonds             # noqa: E402
import eu_quotes            # noqa: E402
import us_quotes            # noqa: E402

ET = ZoneInfo("America/New_York")
NOW = dt.datetime.now(dt.timezone.utc)
SOURCES = [
    {"name": "TradingView bond screener (FINRA/TRACE prints, 4h-delayed)",
     "url": "https://www.tradingview.com/bond-screener/", "retrieved": NOW.date().isoformat()},
    {"name": "TradingView government benchmark yields (TVC:US..Y)",
     "url": "https://www.tradingview.com/markets/bonds/", "retrieved": NOW.date().isoformat()},
    {"name": "TradingView US stock screener (issuer equity)",
     "url": "https://www.tradingview.com/screener/", "retrieved": NOW.date().isoformat()},
]
BUCKETS = [("1-3y", 1, 3), ("3-7y", 3, 7), ("7-15y", 7, 15), ("15-30y", 15, 30.5)]
# government curves per currency for the spread cross-check (TVC benchmark yields)
CURVE_CCY = {"USD": "US", "EUR": "DE", "GBP": "GB", "CHF": "CH", "SEK": "SE", "NOK": "NO", "DKK": "DK", "AUD": "AU", "CAD": "CA"}
CURVE_TENORS = {"01MY": 1 / 12, "03MY": 0.25, "06MY": 0.5, "01Y": 1, "02Y": 2, "03Y": 3, "05Y": 5, "07Y": 7, "10Y": 10, "20Y": 20, "30Y": 30}
CURVE_NAMES = [p + t for p in CURVE_CCY.values() for t in CURVE_TENORS]
COUPON_FREQ = {"semi-annual": 2, "annual": 1, "quarterly": 4, "monthly": 12, "every-4-months": 3}   # TradingView coupon_frequency -> payments a year
CCY_FREQ = {"USD": 2, "CAD": 2, "AUD": 2, "SGD": 2}   # fallback when coupon_frequency is null: semi-annual in these currencies, annual elsewhere
NO_SCHEDULE = {"pays-at-maturity", "on-effective-pmt-date"}   # no periodic coupon schedule to rebuild


# ----------------------------------------------------------------- helpers
def num(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def code(x):
    try:
        return int(float(x)) if x not in (None, "") else None
    except (TypeError, ValueError):
        return None


def label(c, agency="snp"):
    if c is None:
        return None
    return (C.RATING_MOODYS if agency == "moodys" else C.RATING_SP).get(c, str(c))


def ymd(v):
    """20350926 -> 2035-09-26"""
    if not v:
        return None
    s = str(int(v))
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 else None


def epoch_date(e, tz=ET):
    return dt.datetime.fromtimestamp(e, tz).date().isoformat() if e else None


def bucket(years):
    if years is None:
        return None
    for name, lo, hi in BUCKETS:
        if lo <= years < hi:
            return name
    return None


def wavg(pairs):
    """pairs of (value, weight) -> weighted mean or None"""
    num_, den = 0.0, 0.0
    for v, w in pairs:
        if v is None or w is None or w <= 0:
            continue
        num_ += v * w
        den += w
    return num_ / den if den > 0 else None


def mode(vals):
    vals = [v for v in vals if v is not None]
    return collections.Counter(vals).most_common(1)[0][0] if vals else None


def parse_hist(h):
    out = []
    for x in h or []:
        c = code(x.get("rating"))
        if c is None or not x.get("date"):
            continue
        out.append({"date": epoch_date(x["date"], dt.timezone.utc), "code": c,
                    "outlook": x.get("outlook")})
    out.sort(key=lambda r: r["date"])
    return out


def bucket_fill(v, fill=None):
    return fill if v is None else v


# ----------------------------------------------------------------- fetch
# Collapsed-pull guard (2026-10-24). From the 10-23 run TradingView answered every anonymous bond/scan request with at most
# 10 rows (any range; offsets >= 10 come back empty), so the build published 60 bonds instead of ~22,000 while every health
# check read GREEN. A pull below PULL_MIN_FRAC of the scanner's own totalCount, or of the last good raw, is not saved: the
# build falls back to the last good raw, and state/pull_degraded.json carries a WARN (run_status `warn`, the run log's tail
# that `cockpit brief` grades, daily_data_check) until a full pull clears it.
PULL_MIN_FRAC = 0.8
DEGRADED_FLAG = C.STATE / "pull_degraded.json"


def pull_shortfall(n, total, ref):
    """Why a pull of n rows is not usable, or None when it is: below PULL_MIN_FRAC of the scanner's totalCount or of the
    last good raw's bond count (ref)."""
    if total and n < PULL_MIN_FRAC * total:
        return f"{n} of {total} FINRA rows"
    if ref and n < PULL_MIN_FRAC * ref:
        return f"{n} FINRA rows vs {ref} in the last good raw"
    return None


def last_good_raw(raw_dir=None, before=None, tv_only=False):
    """(path, raw) of the newest raw pull holding at least PULL_MIN_FRAC of the largest bond count on disk, so a collapsed
    pull that did get written is never what an --offline rebuild reads; (None, None) when data/raw has none. One raw is
    parsed at a time (each is ~30 MB). before: only raws dated before that ISO session; tv_only: skip raws composed from
    IBKR quotes ("source": "ibkr", pipeline/finra_ibkr.py)."""
    counts = {}
    for p in sorted((raw_dir or C.RAW).glob("finra_*.json")):
        if before and p.stem[6:] >= before:
            continue
        try:
            d = json.load(open(p))
        except (OSError, ValueError) as e:
            print(f"WARN unreadable raw {p.name}: {e}")
            continue
        if not (tv_only and d.get("source") == "ibkr"):
            counts[p] = len(d.get("bonds") or [])
        del d
    if not counts:
        return None, None
    top = max(counts.values())
    path = max(p for p, n in counts.items() if n >= PULL_MIN_FRAC * top)
    return path, json.load(open(path))


def tv_ref_of(path, raw):
    """The TradingView pull a raw stands for: {raw, n}. An IBKR-composed raw carries the one it descends from, so the
    next TradingView pull is judged against TradingView's own bond count, never against a composed raw."""
    if not raw:
        return {}
    if raw.get("source") == "ibkr":
        return dict(raw.get("tv_ref") or {})
    return {"raw": path.name if path else None, "n": len(raw.get("bonds") or [])}


def tv_ref_count(raw):
    return (tv_ref_of(None, raw).get("n") or len(raw.get("bonds") or [])) if raw else 0


def raw_source(p):
    """'ibkr' for a raw composed by compose_from_ibkr (its "source" key is written in the first bytes), else 'tv'."""
    try:
        with open(p) as f:
            return "ibkr" if '"source":"ibkr"' in f.read(400) else "tv"
    except OSError:
        return "tv"


def prune_raws(keep=3):
    """Keep the newest `keep` raws and the newest TradingView one (the static base the IBKR raws are composed from)."""
    paths = sorted(C.RAW.glob("finra_*.json"))
    tv_newest = next((p for p in reversed(paths) if raw_source(p) == "tv"), None)
    for old in paths[:-keep]:
        if old != tv_newest:
            old.unlink()


def degraded_flag():
    try:
        return json.load(open(DEGRADED_FLAG))
    except (OSError, ValueError):
        return None


def write_degraded(msg, fallback_raw, rows, total, **extra):
    """state/pull_degraded.json; `since` stays the first day of an unbroken degraded spell."""
    since = (degraded_flag() or {}).get("since") or NOW.date().isoformat()
    json.dump({"since": since, "warn": msg, "fallback_raw": fallback_raw, "rows": rows, "total": total, **extra},
              open(DEGRADED_FLAG, "w"), indent=1)


def fetch_side(bonds, good, eu=None):
    """Everything a raw holds besides the FINRA rows: the issuers' stocks, Treasury curve, ETFs, European bonds (pulled,
    or the given rows when `eu` is passed: the same capped scanner endpoint as FINRA) + their stocks, curves, FX."""
    prefixes = sorted({m.group(1) for b in bonds for m in [re.match(r"^([A-Z]+)", b["name"] or "")] if m})
    t0 = time.time()
    stocks = TV.fetch_stocks(prefixes)
    print(f"stocks matched: {len(stocks)}/{len(prefixes)} prefixes in {time.time() - t0:.1f}s")
    tre = TV.fetch_treasury(C.TREASURY)
    etfs = TV.fetch_symbols(C.ETFS)
    # European exchange-listed bonds of the cockpit's European issuers (+ their stock quotes, curves, FX)
    pull_eu = eu is None
    eu, eu_stocks, curves, fx = (eu or []), {}, {}, {"USD": 1.0}
    try:
        t0 = time.time()
        if pull_eu:
            eu = eu_bonds.fetch_eu_bonds({b.get("isin") for b in bonds if b.get("isin")})
        syms = sorted({r["_stock_tv"] for r in eu if r.get("_stock_tv")})
        cols = list(TV.STOCK_COLUMNS)
        for i in range(0, len(syms), 400):
            for sym, q in TV.fetch_symbols(syms[i:i + 400], columns=cols).items():
                if q.get("close") is not None:
                    q = dict(q)
                    q["exchange"], q["name"] = sym.split(":", 1)
                    eu_stocks[sym] = q
        curves = TV.fetch_curves(CURVE_NAMES)
        fx = TV.fetch_fx()
        print(f"eu: {len(eu)} bonds, {len(eu_stocks)}/{len(syms)} stocks quoted, {len(curves)} curve points, fx {sorted(fx)} in {time.time() - t0:.0f}s")
        eu_ref = len(good.get("eu_bonds") or []) if good else 0
        if pull_eu and pull_shortfall(len(eu), 0, eu_ref):        # same scanner endpoint as FINRA; flagged, not replaced
            print(f"WARN european bonds collapsed: {len(eu)} vs {eu_ref} in the last good raw")
    except Exception as e:
        print(f"WARN european bonds skipped: {e}")
    return {"stocks": stocks, "treasury": tre, "etfs": etfs, "eu_bonds": eu, "eu_stocks": eu_stocks, "curves": curves, "fx": fx}


def compose_from_ibkr(good_path, good, why, rows, total):
    """The TradingView FINRA pull is unusable (TradingView's bond screener is on its top plan since 2026-11-19): re-price
    the FINRA rows from the newest IBKR quotes file (pipeline/finra_ibkr.py -> data/raw_ibkr/) whose session is at or
    after the last good raw's, refresh the non-bond pulls, save data/raw/finra_<session>.json ("source": "ibkr") and flag
    the run. None (the caller falls back to the last good raw) when there is no such file, when it prices too few rows,
    or when a TradingView raw of the same session is on disk."""
    try:
        import finra_ibkr as FI
    except Exception as e:  # noqa: BLE001
        print(f"WARN IBKR price layer unavailable: {type(e).__name__}: {e}")
        return None
    gdate = good_path.stem[6:]
    qp, q = FI.newest_quotes(min_session=gdate)
    if q is None:
        print(f"IBKR quotes: no priced file for a session >= {gdate} in data/raw_ibkr")
        return None
    session = q["session"]
    if session == gdate and good.get("source") != "ibkr":
        print(f"IBKR quotes {qp.name}: the TradingView raw of the same session is kept")
        return None
    prev_path, prev = (good_path, good) if gdate < session else last_good_raw(before=session)
    if prev is None:
        return None
    raw = FI.compose_raw(prev, q, tv_ref=tv_ref_of(prev_path, prev), quotes_name=qp.name)
    s = raw["ibkr"]
    if not FI.usable(s):
        print(f"WARN IBKR quotes {qp.name} price only {s['priced']} of {s['n']} FINRA rows (< {FI.MIN_PRICED_FRAC:.0%}), not used")
        return None
    try:
        side = fetch_side(raw["bonds"], prev, eu=raw["eu_bonds"])
        for k, v in side.items():
            if k != "eu_bonds" and v:
                raw[k] = v
    except Exception as e:  # noqa: BLE001
        print(f"WARN side pulls failed ({type(e).__name__}: {e}); stocks, treasury and fx kept from {prev_path.name}")
    path = C.RAW / f"finra_{session}.json"
    tmp = path.with_name(path.name + ".tmp")
    json.dump(raw, open(tmp, "w"), separators=(",", ":"))
    tmp.replace(path)
    prune_raws()
    msg = FI.warn_text(s, why)
    print(f"WARN {msg}")
    print(f"raw -> {path.name} ({path.stat().st_size / 1e6:.1f} MB, composed from {prev_path.name} + {qp.name})")
    write_degraded(msg, path.name, rows, total, source="ibkr", quotes_file=qp.name, ibkr=s)
    return raw


def fetch(offline):
    C.RAW.mkdir(parents=True, exist_ok=True)
    if offline:
        path, raw = last_good_raw()
        if raw is None:
            sys.exit("no raw pull in data/raw - run once without --offline")
        print(f"offline: {path.name} ({len(raw['bonds'])} bonds{', composed from IBKR quotes' if raw.get('source') == 'ibkr' else ''})")
        return raw
    t0 = time.time()
    bonds, total = TV.fetch_bonds("FINRA")
    print(f"FINRA bonds: {len(bonds)}/{total} in {time.time() - t0:.1f}s")
    good_path, good = last_good_raw()
    why = pull_shortfall(len(bonds), total, tv_ref_count(good))
    if why:
        if good is None:
            sys.exit(f"ERROR FINRA pull collapsed ({why}) and data/raw holds no good pull to fall back on")
        composed = compose_from_ibkr(good_path, good, why, len(bonds), total)
        if composed is not None:
            return composed
        msg = (f"FINRA pull collapsed ({why}; TradingView scanner cap or outage), not saved; "
               f"built from the last good raw {good_path.name}")
        print(f"WARN {msg}")
        write_degraded(msg, good_path.name, len(bonds), total)
        return good
    DEGRADED_FLAG.unlink(missing_ok=True)
    raw = {"pulled": NOW.isoformat(), "bonds": bonds, **fetch_side(bonds, good)}
    as_of = max((b.get("time") or 0) for b in bonds)
    path = C.RAW / f"finra_{epoch_date(as_of)}.json"
    json.dump(raw, open(path, "w"), separators=(",", ":"))
    prune_raws()
    print(f"raw -> {path.name} ({path.stat().st_size / 1e6:.1f} MB)")
    return raw

def load_maps():
    """issuer-name -> {sym,type,name} from pipeline/stock_map.py (issuer_map.json), plus the older root-keyed
    stock_map.json whose entries were fetched from each root's biggest issuer."""
    maps = {}
    p = C.DATA / "issuer_map.json"
    if p.exists():
        maps.update(json.load(open(p)))
    return maps


def quote_mapped(maps):
    syms = sorted({v["sym"] for v in maps.values() if v.get("sym") and v.get("type") in ("stock", "dr")})
    cols = list(TV.STOCK_COLUMNS)
    got = {}
    for i in range(0, len(syms), 400):
        try:
            got.update(TV.fetch_symbols(syms[i:i + 400], columns=cols))
        except Exception as e:
            print(f"WARN mapped quotes: {e}")
    quotes = {}
    for sym, r in got.items():
        if r.get("close") is None:
            continue
        # a bond page's "primary symbol" can be a preferred or depositary line (EIDP -> NYSE:CTA/PA); not a
        # common stock, so leave the issuer unlisted rather than mislabel it
        if "/" in sym.split(":", 1)[1] or re.search(r"\bpref\b|preferred|cum pref", r.get("description") or "", re.I):
            continue
        r = dict(r)
        r["exchange"], r["name"] = sym.split(":", 1)
        quotes[sym] = r
    print(f"mapped stocks quoted: {len(quotes)}/{len(syms)}")
    return quotes


def load_rating_hist():
    """issuer -> {snp|moodys|fitch: [{date, code, outlook}]} from pipeline/rating_hist.py (bond pages)."""
    p = C.DATA / "rating_hist.json"
    if not p.exists():
        return {}
    out = {}
    for iss, e in json.load(open(p)).items():
        d = {}
        for ag in ("snp", "moodys", "fitch"):
            d[ag] = [{"date": x[0], "code": int(x[1]), "outlook": x[2]} for x in (e.get(ag) or []) if x and x[1] is not None]
        out[iss] = d
    return out


def attach_rating_hist(bonds, rh):
    """Issuer-level trails onto every bond of the issuer (actions are de-duplicated per issuer later).
    S&P keeps the scanner's own per-bond trail when it has one."""
    n = 0
    for b in bonds:
        e = rh.get(b["issuer"])
        b["moodys_h"] = (e or {}).get("moodys") or []
        b["fitch_h"] = (e or {}).get("fitch") or []
        if not b["snp_h"] and e and e.get("snp"):
            b["snp_h"] = e["snp"]
        if e:
            n += 1
    print(f"rating_hist: trails attached to {n} of {len(bonds)} bonds ({len(rh)} issuers cached)")


# ----------------------------------------------------------------- bonds
def parse_bonds(rows, mkt="US", fx=None):
    out = []
    fx = fx or {"USD": 1.0}
    for r in rows:
        name = r.get("name") or ""
        m = re.match(r"^([A-Z]+)", name) if mkt == "US" else None
        specs = r.get("typespecs") or []
        years = num(r.get("years_to_maturity"))
        ccy = "USD" if mkt == "US" else (r.get("fundamental_currency_code") or "EUR")
        out_ccy = num(r.get("outstanding_amount"))
        b = {
            "sym": r["tv_symbol"], "name": name, "desc": r.get("description"),
            "mkt": mkt, "venue": "FINRA" if mkt == "US" else r.get("exchange"), "ccy": ccy,
            "out_ccy": out_ccy, "fx": fx.get(ccy),
            "stock_tv": r.get("_stock_tv"), "stock_sym": r.get("_stock_sym"), "stock_name": r.get("_stock_name"),
            "prefix": m.group(1) if m else None,
            "issuer": r.get("bond_issuer") or (r.get("description") or "").split(" ")[0],
            "kind": "corporate" if "corporate" in specs else "government",
            "price": num(r.get("close")), "chg": num(r.get("change")),
            "open": num(r.get("open")), "high": num(r.get("high")), "low": num(r.get("low")),
            "vol": (num(r.get("volume")) or None) if mkt == "EU" else num(r.get("volume")), "coupon": num(r.get("current_coupon")),
            "freq": r.get("coupon_frequency"),
            "maturity": ymd(r.get("maturity_date")), "issued": epoch_date(r.get("issue_date"), dt.timezone.utc),
            "years": years, "bucket": bucket(years),
            "ytm": num(r.get("yield_to_maturity")), "ytw": num(r.get("yield_to_worst")),
            "ytc": num(r.get("yield_to_call")), "cy": num(r.get("current_yield")),
            "gs": num(r.get("g_spread")), "zs": num(r.get("z_spread")),
            "mac": num(r.get("macaulay_duration")), "dur": num(r.get("modified_duration")),
            "out": (out_ccy * fx[ccy]) if (out_ccy is not None and fx.get(ccy)) else (out_ccy if mkt == "US" else None),
            "isin": r.get("isin"), "cusip": r.get("cusip"),
            "sector": r.get("sector"), "industry": r.get("industry"), "country": r.get("country"),
            "snp": code(r.get("bond_snp_rating_lt")), "moodys": code(r.get("bond_moodys_rating_lt")),
            "fitch": code(r.get("bond_fitch_rating_lt")),
            "snp_h": parse_hist(r.get("bond_snp_rating_lt_h")),
            "ath": num(r.get("all_time_high")), "atl": num(r.get("all_time_low")),
            "time": r.get("time"), "mode": r.get("update_mode"),
            # IBKR-composed raws (finra_ibkr.py): price source, and rows carried from an older day (their age shows)
            "px_src": r.get("px_src"), "px_stale": r.get("px_fresh") is False, "px_date": epoch_date(r.get("time")),
        }
        b["official"] = b["snp"] if b["snp"] is not None else (b["moodys"] if b["moodys"] is not None else b["fitch"])
        b["official_agency"] = "snp" if b["snp"] is not None else ("moodys" if b["moodys"] is not None else ("fitch" if b["fitch"] is not None else None))
        rated = [c for c in (b["snp"], b["moodys"], b["fitch"]) if c is not None and c >= 530]
        b["worst"] = min(rated) if rated else None
        b["best"] = max(rated) if rated else None
        # secured / structured paper (EETC pass-throughs, trusts) carries issue ratings far above the issuer's
        b["secured"] = bool(re.search(r"pass[- ]?through|trust series|equipment trust|\bEETC\b|pass thru", b["desc"] or "", re.I)
                            or re.search(r"boligkreditt|bostadskredit|hypothek|pfandbrief|covered|c[eé]dulas|obligations fonci|realkredit|"
                                         r"mortgage bank|bausparkasse|kreditt\b|hypo\b", (b["issuer"] or "") + " " + (b["desc"] or ""), re.I))
        out.append(b)
    return out


def calibrate(bonds, mkt="US"):
    """median g-spread per (rating code, maturity bucket) over rated corporate bonds of one market."""
    cells = collections.defaultdict(list)
    for b in bonds:
        if b.get("mkt", "US") != mkt or not b["gs_ok"] or b["bucket"] is None:
            continue
        c = b["official"]
        if c is None or c < 560 or c == 500 or b["gs"] <= -50:
            continue
        cells[(c, b["bucket"])].append(b["gs"])
        cells[(c, "all")].append(b["gs"])
    table = {}
    for (c, bk), v in cells.items():
        if len(v) >= (8 if bk != "all" else 5):
            v.sort()
            table.setdefault(bk, {})[c] = {
                "median": round(statistics.median(v), 1),
                "p25": round(v[len(v) // 4], 1), "p75": round(v[(3 * len(v)) // 4], 1), "n": len(v)}
    # monotone clean-up: ratings should not trade tighter than a better rating; smooth with running max
    for bk, d in table.items():
        prev = None
        for c in sorted(d, reverse=True):          # AAA first
            m = d[c]["median"]
            if prev is not None and m < prev:
                d[c]["median_mono"] = prev
            else:
                d[c]["median_mono"] = m
                prev = m
            prev = max(prev or 0, d[c]["median_mono"])
    return table


def implied_code(gs, bk, table):
    """rating whose bucket median is closest (log distance) to this spread."""
    if gs is None:
        return None
    if gs <= 5:
        return 750
    d = table.get(bk) or table.get("all") or {}
    best, dist = None, 1e9
    for c, cell in d.items():
        m = cell.get("median_mono") or cell["median"]
        if m <= 0:
            continue
        dd = abs(math.log(gs) - math.log(m))
        if dd < dist:
            best, dist = c, dd
    return best


# ----------------------------------------------------------------- issuers
STOP = set("""inc corp co llc ltd plc the group holdings holding company corporation capital finance financial funding
credit international global trust lp na sa nv bv de ag limited partners operating services energy resources bank
of and class common stock sponsored adr new old issuer borrower escrow midco topco bidco intermediate parent""".split())
TENORS = {"US01MY": 1 / 12, "US03MY": 0.25, "US06MY": 0.5, "US01Y": 1, "US02Y": 2, "US03Y": 3, "US05Y": 5,
          "US07Y": 7, "US10Y": 10, "US20Y": 20, "US30Y": 30}


def tokens(name):
    return {w for w in re.findall(r"[a-z0-9&]+", (name or "").lower()) if len(w) >= 3 and w not in STOP}


def related(a, b):
    """same corporate family? shared significant word, or a 4-letter stem match (Citibank ~ Citigroup)."""
    ta, tb = tokens(a), tokens(b)
    if ta & tb:
        return True
    return any(x[:4] == y[:4] for x in ta for y in tb if len(x) >= 5 and len(y) >= 5)


def make_rf(treasury, curves=None, ccy="USD"):
    if ccy == "USD" or not curves:
        pts = sorted((TENORS[r["name"]], num(r["close"])) for r in treasury if r["name"] in TENORS and num(r["close"]) is not None)
    else:
        pre = CURVE_CCY.get(ccy)
        pts = sorted((yrs, num(curves.get(pre + t))) for t, yrs in CURVE_TENORS.items() if pre and num(curves.get(pre + t)) is not None)
    if not pts:
        return lambda years: None

    def rf(years):
        if not pts or years is None:
            return None
        if years <= pts[0][0]:
            return pts[0][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= years <= x1:
                return y0 + (y1 - y0) * (years - x0) / (x1 - x0)
        return pts[-1][1]
    return rf


def cashflows(coupon, years, m):
    """Fixed-coupon schedule in coupon periods: N = ceil(T·m) payments, the first a fraction f of a period away,
    each coupon/m, principal with the last. Returns [(t in periods, cash flow)]."""
    n = max(1, math.ceil(years * m))
    f = years * m - (n - 1)
    return [(f + k, coupon / m + (100.0 if k == n - 1 else 0.0)) for k in range(n)]


def risk_metrics(bonds):
    """Per bond, from close / current_coupon / yield_to_maturity / years_to_maturity (docs/DATA_NOTES.md §Duration):
    mac   Macaulay duration, years: TradingView's, or the cash-flow rebuild when TradingView has none (dur_src "calc")
    dur   modified duration, filled the same way as Macaulay / (1 + y) — TradingView's convention (annual compounding)
    cvx   convexity, years²: Σ t(t+1)·PV_t / (PV·(1+y/m)²·m²) over the schedule at the bond's own yield (t in periods)
    acc   accrued interest, points: PV of the schedule at ytm minus the clean close (TradingView's yield is on the
          dirty price), clamped to [0, coupon/m]
    dv01  price points per 1 bp = dur × (close + acc) / 10,000
    dts   duration × spread = dur × g-spread (bp), the credit-spread risk measure, on the checked spread
    px_rates / px_credit  rates-vs-credit split of the clean price: P_rf = the schedule discounted at the bond's own
          currency government yield at its maturity (gy, spread_check), minus accrued; px_rates = P_rf − 100,
          px_credit = close − P_rf, so close = 100 + px_rates + px_credit. Null where yield, maturity or gy is missing."""
    n = collections.Counter()
    for b in bonds:
        for k in ("cvx", "acc", "dv01", "dts", "px_rates", "px_credit"):
            b[k] = None
        b["dur_src"] = "tv" if b["dur"] is not None else None
        y, T, c, px = b["ytm"], b["years"], b["coupon"], b["price"]
        m = COUPON_FREQ.get(b.get("freq")) or CCY_FREQ.get(b.get("ccy") or "USD", 1)
        if (y is not None and T and 0 < T <= 60 and c is not None and c >= 0 and px and px > 0
                and b.get("freq") not in NO_SCHEDULE):
            cfs = cashflows(c, T, m)
            v = 1 + y / 100 / m
            pv = w1 = w2 = 0.0
            for t, cf in cfs:
                d = cf / v ** t
                pv += d
                w1 += t * d
                w2 += t * (t + 1) * d
            if pv > 0:
                mac = w1 / pv / m
                if b["mac"] is None:
                    b["mac"] = mac
                if b["dur"] is None:                       # TradingView's convention: Macaulay / (1 + y), annual compounding
                    b["dur"], b["dur_src"] = mac / (1 + y / 100), "calc"
                    n["dur_calc"] += 1
                b["cvx"] = w2 / (pv * v * v * m * m)
                b["acc"] = min(max(pv - px, 0.0), c / m)
                n["cvx"] += 1
                r = b.get("gy")
                if r is not None:
                    vr = 1 + r / 100 / m
                    p_rf = sum(cf / vr ** t for t, cf in cfs) - b["acc"]
                    b["px_rates"], b["px_credit"] = p_rf - 100, px - p_rf
                    n["split"] += 1
        if b["dur"] is not None:
            if px:
                b["dv01"] = b["dur"] * (px + (b["acc"] or 0.0)) / 10000
            if b["gs"] is not None:
                b["dts"] = b["dur"] * b["gs"]
        for k in ("mac", "dur", "dv01", "dts"):
            n[k] += b[k] is not None
    print(f"risk_metrics: mac {n['mac']} · dur {n['dur']} (calc {n['dur_calc']}) · cvx {n['cvx']} · dv01 {n['dv01']} · "
          f"dts {n['dts']} · price split {n['split']} of {len(bonds)}")


def gov_curves(raw, as_of):
    """The government curves of this build (day_curves.DayCurves): the one pulled with the raw, for bonds priced on the day
    it stands for, and the dated store for every other day."""
    treasury, curves = raw["treasury"], raw.get("curves") or {}
    live = {ccy: make_rf(treasury, curves, ccy) for ccy in CURVE_CCY}
    return day_curves.DayCurves(live, day_curves.live_days(raw.get("pulled") or NOW.isoformat(), as_of), day_curves.dated_store(CURVE_CCY), CURVE_CCY)


def spread_check(bonds, dc):
    """gy = the yield of the bond's own currency government curve (Treasuries, Bunds, Gilts, Swiss, Swedish ...) at its
    maturity ON ITS PRICE DATE; the spread worked out from it is ytw - gy. TradingView's g_spread is wrong on short callable
    paper (Nordea 2027: 180 bp on a 4.77% YTW) and on bonds priced to a tender (Electronic Arts: -150 bp), so when the two
    disagree by > 75 bp the curve arithmetic is used, as it is where TradingView has none. European bonds always use it:
    their quote feed (eu_quotes.py) carries no spread, and one method keeps old and new prices comparable."""
    n_own = 0
    for b in bonds:
        b["gy"] = dc.at(b.get("ccy") or "USD", b["px_date"], b["years"])
        own = (b["ytw"] - b["gy"]) * 100 if b["gy"] is not None and b["ytw"] is not None and b["years"] else None
        b["gs_tv"] = b["gs"]
        if own is not None and (b["gs"] is None or b.get("mkt") == "EU" or abs(b["gs"] - own) > 75):
            b["gs"], b["gs_src"] = round(own, 1), "own"
            n_own += 1
        else:
            b["gs_src"] = "tv" if b["gs"] is not None else None
        wide = (b["gs"] is not None and b["gs"] >= C.DISTRESS_SPREAD_BP) or (b["ytw"] is not None and b["ytw"] >= C.DISTRESS_YTW)
        years, px = C.DISTRESS_NEAR_PAR
        repaid_soon = b["years"] is not None and b["years"] < years and (b["price"] or 0) >= px
        b["distressed"] = bool(b["kind"] == "corporate" and wide and not repaid_soon)
        b["gs_ok"] = bool(b["kind"] == "corporate" and not b["secured"] and b["gs"] is not None and -20 <= b["gs"] <= 5000
                          and b["years"] is not None and 1 <= b["years"] <= 30 and (b["price"] or 0) >= 10)
    print(f"spread_check: {n_own} of {len(bonds)} bonds use the curve-arithmetic spread; curve of the price date: "
          f"{dc.used['live']} live, {dc.used['dated']} dated, {dc.used['near']} nearest day, {dc.used['none']} none")
    risk_metrics(bonds)


def stock_row(s):
    if not s:
        return None
    return {"sym": f"{s.get('exchange')}:{s.get('name')}", "name": s.get("description"),
            "close": num(s.get("close")), "chg": num(s.get("change")),
            "w": num(s.get("Perf.W")), "m1": num(s.get("Perf.1M")), "m3": num(s.get("Perf.3M")),
            "m6": num(s.get("Perf.6M")), "ytd": num(s.get("Perf.YTD")), "y1": num(s.get("Perf.Y")),
            "mcap": num(s.get("market_cap_basic")), "hi52": num(s.get("price_52_week_high")),
            "lo52": num(s.get("price_52_week_low")), "sector": s.get("sector"), "industry": s.get("industry")}


def wmode(pairs):
    """the value carrying the most outstanding face (ties -> most bonds)"""
    w, n = collections.defaultdict(float), collections.Counter()
    for v, wt in pairs:
        if v is None:
            continue
        w[v] += wt or 0
        n[v] += 1
    return max(w, key=lambda v: (w[v], n[v])) if w else None


def actions_from_hist(hist, issuer, prefix, seen, sink, agency="snp"):
    sp = "moodys" if agency == "moodys" else "snp"
    for a, b in zip(hist, hist[1:]):
        if a["code"] == b["code"] or a["code"] == 500 or b["code"] == 500:
            continue
        key = (prefix, issuer, agency, b["date"], a["code"], b["code"])
        if key in seen:
            continue
        seen.add(key)
        sink.append({"date": b["date"], "prefix": prefix, "fam": prefix, "issuer": issuer, "agency": agency,
                     "from": a["code"], "to": b["code"], "from_l": label(a["code"], sp), "to_l": label(b["code"], sp),
                     "notches": (b["code"] - a["code"]) // 10,
                     "dir": "up" if b["code"] > a["code"] else "down",
                     "to_junk": a["code"] >= C.IG_MIN > b["code"],
                     "to_ig": a["code"] < C.IG_MIN <= b["code"],
                     "default": b["code"] <= 540,
                     "outlook": b.get("outlook")})


def split_families(bonds, stocks, quotes, maps):
    """FINRA symbol roots are reused by unrelated issuers (CG = Getty Images, Permian Resources, Carlyle).
    Group bonds by root, then keep together only the issuers whose names relate to the root's stock (or to
    the biggest issuer); every unrelated issuer becomes its own family keyed ROOT/WORD.
    Returns [(key, [bonds], stock_dict_or_None, family_name)]."""
    by_root = collections.defaultdict(lambda: collections.defaultdict(list))
    for b in bonds:
        by_root[b["prefix"] or "~"][b["issuer"] or "?"].append(b)
    fams = []
    for root, per_issuer in by_root.items():
        issuers = sorted(per_issuer, key=lambda n: -sum(b["out"] or 0 for b in per_issuer[n]))

        def map_stock(name):
            m = maps.get(name)
            return quotes.get(m["sym"]) if m and m.get("sym") and m.get("type") in ("stock", "dr") else None

        def mapped_ticker(name):
            m = maps.get(name) or {}
            return (m.get("sym") or "").split(":")[-1] if m.get("type") in ("stock", "dr") else None

        st = stocks.get(root) if root != "~" else None
        anchor = st.get("description") if st and any(related(n, st.get("description")) for n in issuers) else None
        if root == "~":
            core, rest, st, head = [], issuers, None, None
        elif anchor:
            # the root's US stock defines the family: only issuers whose names relate to it stay
            core = [n for n in issuers if related(n, anchor)]
            head = core[0]
        else:
            # no usable US stock: the head is the issuer whose bond page maps to a stock with this ticker
            # (GE root -> General Electric Capital -> NYSE:GE), else the biggest issuer
            cand = [n for n in issuers if mapped_ticker(n) == root]
            head = cand[0] if cand else issuers[0]
            core = [n for n in issuers if related(n, head)]
            st = map_stock(head)
        rest = [n for n in issuers if n not in core]
        if core:
            fam_bonds = [b for n in core for b in per_issuer[n]]
            fams.append((root, fam_bonds, st, None))
        # cluster the leftovers among themselves (General Electric Capital + General Electric Co. stay together)
        clusters = []
        for n in rest:
            for cl in clusters:
                if related(n, cl[0]):
                    cl.append(n)
                    break
            else:
                clusters.append([n])
        used = {root}
        for cl in clusters:
            lead = cl[0]
            word = next(iter(sorted(tokens(lead), key=lambda w: (-len(w), w))), "x")[:8].upper()   # deterministic tie-break: keys must be stable for family_overrides.json
            key = f"{root}/{word}" if root != "~" else word
            k, i = key, 2
            while k in used:
                k, i = f"{key}{i}", i + 1
            used.add(k)
            st_c = next((map_stock(n) for n in cl if map_stock(n)), None)
            fams.append((k, [b for n in cl for b in per_issuer[n]], st_c, None if st_c else lead))
    return fams


def add_eu_families(fams, eu_bonds_, eu_stocks):
    """European bonds join the family whose stock they share (Siemens' USD bonds on FINRA + EUR bonds on
    Stuttgart = one family); otherwise a new family keyed by the cockpit symbol (SIE.DE, AAL.L, ABBN.SW)."""
    by_stock = {}
    for i, (key, bs, st, forced) in enumerate(fams):
        sym = (st or {}).get("exchange") and f"{st['exchange']}:{st['name']}"
        if sym:
            by_stock.setdefault(sym, i)
    groups = collections.defaultdict(list)
    for b in eu_bonds_:
        groups[b["stock_tv"]].append(b)
    used = {f[0] for f in fams}
    n_merged = n_new = 0
    for tv, bs in groups.items():
        if tv in by_stock:
            fams[by_stock[tv]][1].extend(bs)
            n_merged += 1
        else:
            key = bs[0]["stock_sym"] or tv.replace(":", ".")
            k, i = key, 2
            while k in used:
                k, i = f"{key}{i}", i + 1
            used.add(k)
            st = eu_stocks.get(tv)
            fams.append((k, bs, st, None if st else bs[0]["stock_name"]))
            n_new += 1
    print(f"eu families: {n_merged} merged into US families, {n_new} new")
    return fams


def build_issuers(bonds, stocks, quotes, maps, table, as_of, eu_stocks=None):
    issuers, actions, seen = [], [], set()
    today, old_before = NOW.date(), day_curves.old_before(as_of)
    fams = split_families([b for b in bonds if b.get("mkt", "US") == "US"], stocks, quotes, maps)
    fams = add_eu_families(fams, [b for b in bonds if b.get("mkt") == "EU"], eu_stocks or {})
    for key, bs, st_raw, forced_name in fams:
        corp = [b for b in bs if b["kind"] == "corporate"]
        kind = "corporate" if len(corp) >= len(bs) / 2 else "government"
        st = stock_row(st_raw)
        by_issuer = collections.defaultdict(float)
        for b in bs:
            by_issuer[b["issuer"]] += b["out"] or 0
        subs = sorted(by_issuer.items(), key=lambda kv: -kv[1])
        name = forced_name or (st or {}).get("name") or subs[0][0]
        out_total = sum(b["out"] or 0 for b in bs)
        priced = [b for b in bs if b["price"] is not None]
        codes = sorted(b["official"] for b in bs if not b["secured"] and b["official"] is not None and b["official"] > 500)
        if len(codes) >= 3:
            med = codes[len(codes) // 2]
            for b in bs:
                if not b["secured"] and b["official"] is not None and b["official"] >= med + 30:
                    b["secured"] = True
                    b["gs_ok"] = False
        spreads = [b for b in bs if b["gs_ok"]]
        pool = [b for b in bs if not b["secured"] and b["out"]] or [b for b in bs if not b["secured"]] or bs
        minb = min(priced, key=lambda b: b["price"]) if priced else None
        maxs = max(spreads, key=lambda b: b["gs"]) if spreads else None
        dist = [b for b in bs if b["distressed"]]
        snp = wmode((b["snp"], b["out"]) for b in pool)
        moodys = wmode((b["moodys"], b["out"]) for b in pool)
        fitch = wmode((b["fitch"], b["out"]) for b in pool)
        official = snp if snp is not None else (moodys if moodys is not None else fitch)
        agency = "snp" if snp is not None else ("moodys" if moodys is not None else ("fitch" if fitch is not None else None))
        rated = [c for c in (snp, moodys, fitch) if c is not None and c >= 530]
        worst, best = (min(rated), max(rated)) if rated else (None, None)
        imp_pairs = []
        for b in spreads:
            ic = implied_code(b["gs"], b["bucket"], table.get(b.get("mkt", "US")) or table["US"])
            b["implied"] = ic
            if ic is not None:
                imp_pairs.append((ic, b["out"] or 1.0))
        implied = wavg(imp_pairs)
        implied = int(round(implied / 10.0) * 10) if implied is not None else None
        gap = ((official - implied) // 10) if (official is not None and implied is not None and official >= 560) else None
        acts = []
        for b in bs:
            actions_from_hist(b["snp_h"], b["issuer"], key, seen, acts, "snp")
            actions_from_hist(b.get("moodys_h") or [], b["issuer"], key, seen, acts, "moodys")
            actions_from_hist(b.get("fitch_h") or [], b["issuer"], key, seen, acts, "fitch")
        acts.sort(key=lambda a: a["date"], reverse=True)
        actions.extend(acts)
        last = acts[0] if acts else None
        d90 = [a for a in acts if (today - dt.date.fromisoformat(a["date"])).days <= 90]

        def near(target, tol):
            cands = [b for b in spreads if abs(b["years"] - target) <= tol]
            return min(cands, key=lambda b: abs(b["years"] - target))["gs"] if cands else None
        year_ago = (dt.date.fromisoformat(as_of) - dt.timedelta(days=365)).isoformat()
        corp_priced = [b for b in priced if b["kind"] == "corporate" and not b["secured"] and b["ytm"] is not None]
        bench_pool = ([b for b in corp_priced if b["years"] and 5 <= b["years"] <= 12 and (b["issued"] or "9") <= year_ago]
                      or [b for b in corp_priced if b["years"] and 3 <= b["years"] <= 15]
                      or corp_priced or [b for b in priced if b["ytm"] is not None] or priced)
        bench = max(bench_pool, key=lambda b: b["out"] or 0) if bench_pool else None
        def trail(field):
            hist_pool = [b for b in pool if b.get(field)]
            out_ = []
            if hist_pool:
                prim = max(hist_pool, key=lambda b: b["out"] or 0)[field]
                first = prim[0]["date"]
                older = sorted({(h["date"], h["code"]) for b in hist_pool for h in b[field] if h["date"] < first})
                seq = [{"date": d_, "code": c_} for d_, c_ in older] + [{"date": h["date"], "code": h["code"]} for h in prim]
                for h in seq:
                    if not out_ or out_[-1]["code"] != h["code"]:
                        out_.append(h)
            return out_
        snp_hist, moodys_hist, fitch_hist = trail("snp_h"), trail("moodys_h"), trail("fitch_h")
        last_by = {}
        for a in acts:                       # acts are newest first
            last_by.setdefault(a["agency"], a)
        for b in bs:
            b["fam"] = key
        split = [b for b in priced if b["px_rates"] is not None]      # the rates-vs-credit price split, same scope as px_w
        dv01_usd = sum((b["out"] or 0) * b["dv01"] / 100 for b in bs if b["dv01"] is not None)
        # funding: what the stack costs today (coupon bill), when it falls due (rolling 12-month buckets, five years out)
        # and what rolling the next three years over at today's yield adds. Bonds only, face in USD, same scope as "out".
        ytw_w = wavg((b["ytw"], b["out"]) for b in spreads)
        cpn_bs = [b for b in bs if b["coupon"] is not None and b["out"]]
        due = [sum(b["out"] or 0 for b in bs if b["years"] is not None and k <= b["years"] < k + 1) for k in range(5)]
        refi_up = (sum((ytw_w - b["coupon"]) / 100 * b["out"] for b in cpn_bs if b["years"] is not None and 0 <= b["years"] < 3)
                   if ytw_w is not None else None)
        row = {
            "t": key, "name": name, "kind": kind, "n": len(bs), "n_corp": len(corp), "n_gs": len(spreads),
            "n_old": sum(1 for b in spreads if (b["px_date"] or "") < old_before),      # of the n_gs behind gs_w and implied
            "subs": [{"name": n_, "out": o} for n_, o in subs[:8]], "n_subs": len(subs),
            "out": out_total,
            "px_w": wavg((b["price"], b["out"]) for b in priced),
            "px_min": minb["price"] if minb else None, "px_min_bond": minb["desc"] if minb else None,
            "ytw_w": ytw_w,
            "gs_w": wavg((b["gs"], b["out"]) for b in spreads),
            "gs_2y": near(2, 1), "gs_5y": near(5, 2.5), "gs_10y": near(10, 4), "gs_30y": near(30, 10),
            "cpn_w": round(wavg((b["coupon"], b["out"]) for b in cpn_bs), 3) if cpn_bs else None,
            "cpn_usd": int(round(sum(b["coupon"] / 100 * b["out"] for b in cpn_bs))) if cpn_bs else None,
            "due_1y": int(round(due[0])), "due_3y": int(round(sum(due[:3]))),
            "due_5": [int(round(x / 1e6)) for x in due],               # USD millions per rolling year: 0-1y, 1-2y ... 4-5y
            "refi_up": int(round(refi_up)) if refi_up is not None else None,
            "gs_max": maxs["gs"] if maxs else None, "gs_max_bond": maxs["desc"] if maxs else None,
            "dur_w": wavg((b["dur"], b["out"]) for b in spreads),
            "mac_w": wavg((b["mac"], b["out"]) for b in spreads), "cvx_w": wavg((b["cvx"], b["out"]) for b in spreads),
            "dts_w": wavg((b["dts"], b["out"]) for b in spreads),
            "px_rates_w": wavg((b["px_rates"], b["out"]) for b in split), "px_credit_w": wavg((b["px_credit"], b["out"]) for b in split),
            "dv01_usd": int(round(dv01_usd)) if dv01_usd else None,        # USD per 1 bp parallel shift of the family's debt
            "chg_v": wavg((b["chg"], b["vol"]) for b in priced if b["vol"]) if any(b["vol"] for b in priced) else wavg((b["chg"], b["out"]) for b in priced),
            "chg_w": "volume" if any(b["vol"] for b in priced) else "outstanding",
            "mkt": "US+EU" if {b.get("mkt", "US") for b in bs} == {"US", "EU"} else ("EU" if all(b.get("mkt") == "EU" for b in bs) else "US"),
            "ccys": sorted({b.get("ccy") or "USD" for b in bs}),
            "vol": sum(b["vol"] or 0 for b in bs),
            "n_dist": len(dist), "out_dist": sum(b["out"] or 0 for b in dist),
            "snp": snp, "moodys": moodys, "fitch": fitch,
            "snp_l": label(snp), "moodys_l": label(moodys, "moodys"), "fitch_l": label(fitch),
            "official": official, "official_l": label(official, "moodys" if agency == "moodys" else "snp"),
            "agency": agency, "worst": worst, "best": best,
            "ig": (official is not None and official >= C.IG_MIN) if official is not None else None,
            "split": bool(rated and best >= C.IG_MIN > worst),
            "junk_dist": ((official - C.JUNK_TOP) // 10) if official is not None and official >= 560 else None,
            "implied": implied, "implied_l": label(implied), "gap": gap,
            "last_action": last, "n_actions": len(acts),
            "down_90": sum(1 for a in d90 if a["dir"] == "down"), "up_90": sum(1 for a in d90 if a["dir"] == "up"),
            "stock": st, "listed": st is not None, "snp_hist": snp_hist, "moodys_hist": moodys_hist, "fitch_hist": fitch_hist,
            "last_by": last_by,
            "sector": (st or {}).get("sector") or mode([b["sector"] for b in bs]),
            "industry": (st or {}).get("industry") or mode([b["industry"] for b in bs]),
            "country": mode([b["country"] for b in bs]),
            "bench": bench["sym"] if bench else None, "bench_desc": bench["desc"] if bench else None,
            "mat_min": min((b["maturity"] for b in bs if b["maturity"]), default=None),
            "mat_max": max((b["maturity"] for b in bs if b["maturity"]), default=None),
        }
        for k_, v_ in row.items():
            if isinstance(v_, float):
                row[k_] = round(v_, 3)
        issuers.append(row)
    # siblings: families that share a stock (Ford Motor Co + Ford Motor Credit both -> NYSE:F)
    by_stock = collections.defaultdict(list)
    for i in issuers:
        if i["stock"]:
            by_stock[i["stock"]["sym"]].append(i["t"])
    for i in issuers:
        i["siblings"] = [t for t in by_stock.get((i["stock"] or {}).get("sym"), []) if t != i["t"]] if i["stock"] else []
    actions.sort(key=lambda a: (a["date"], a["issuer"]), reverse=True)
    issuers.sort(key=lambda r: -(r["out"] or 0))
    return issuers, actions


# ----------------------------------------------------------------- cockpit join
COCKPIT_DIR = C.ROOT.parent / "sp500-dashboard"


def cockpit_index():
    """cockpit universe by symbol (sector axis, market, market cap) and the TradingView symbol -> cockpit symbol
    inverse map, so every family can be tagged with the cockpit's own sector/market and joined to its rows."""
    try:
        rot = json.load(open(COCKPIT_DIR / "web" / "data" / "rotation.json"))["rows"]
        tvmap = json.load(open(COCKPIT_DIR / "data" / "tv_symbol_map.json"))["map"]
    except Exception as e:
        print(f"WARN cockpit index unavailable: {e}")
        return {}, {}
    by_sym = {r["symbol"]: {"sector": r.get("sector"), "market": r.get("region"), "mcap": r.get("mcap"), "name": r.get("name")} for r in rot}
    inv = {}
    for ck, tv in tvmap.items():
        if ck in by_sym:
            inv.setdefault(tv, ck)
            inv.setdefault(tv.replace("XETR:", "XETRA:"), ck)
    return by_sym, inv


# TradingView's sector taxonomy collapsed onto the cockpit's GICS-11 axis (same map as
# sp500-dashboard/pipeline/engine_rotation.py SECTOR_CANON) so families outside the cockpit universe still
# sort into the same sector buckets as everything else
SECTOR_CANON = {
    "Finance": "Financials", "Producer Manufacturing": "Industrials", "Commercial Services": "Industrials",
    "Industrial Services": "Industrials", "Transportation": "Industrials", "Distribution Services": "Industrials",
    "Process Industries": "Materials", "Non-Energy Minerals": "Materials", "Health Technology": "Health Care",
    "Health Services": "Health Care", "Technology Services": "Information Technology",
    "Electronic Technology": "Information Technology", "Consumer Non-Durables": "Consumer Staples",
    "Consumer Durables": "Consumer Discretionary", "Consumer Services": "Consumer Discretionary",
    "Retail Trade": "Consumer Discretionary", "Energy Minerals": "Energy", "Communications": "Communication Services",
    "Utilities": "Utilities", "Miscellaneous": "Other", "Government": "Other",
}


def _tag_row(i, by_sym):
    r = by_sym.get(i.get("ck")) if i.get("ck") else None
    i["sector_ck"] = r["sector"] if r else (SECTOR_CANON.get(i.get("sector")) if i.get("sector") else None)
    i["sector_src"] = "cockpit" if r else ("tv" if i["sector_ck"] else None)
    i["market_ck"] = r["market"] if r else None
    if r and i.get("stock") and not i["stock"].get("mcap"):
        i["stock"]["mcap"] = r.get("mcap")


def tag_cockpit(issuers, by_sym, inv):
    n = 0
    for i in issuers:
        tv = (i.get("stock") or {}).get("sym")
        ck = inv.get(tv) if tv else None
        if ck is None and "." in i["t"] and i["t"] in by_sym:
            ck = i["t"]                               # European families are keyed by the cockpit symbol
        i["ck"], i["join"] = ck, ("stock" if ck and tv else "key" if ck else None)
        _tag_row(i, by_sym)
        n += bool(ck)
    print(f"cockpit join: {n} of {len(issuers)} families map to a cockpit symbol")


OVERRIDES = C.DATA / "family_overrides.json"        # {family key: cockpit symbol | null}: hand picks, applied last
REVIEW = C.DATA / "family_join_review.json"         # families one signal proposes and the rule does not join


def join_families(issuers, by_sym, inv, quotes_by_tv):
    """docs/COVERAGE_GAP.md fixes 2 and 3(i): a `ck` for FINRA families that have no listed stock of their own.
    Fix 2 (US): the family's FINRA root (PCG in PCG/ELECTRIC) is a cockpit US ticker AND the issuer name token-matches
    a US cockpit name (eu_bonds' rules) to the SAME ticker -> joined ("root+name"). Roots are reused by unrelated
    issuers (GE = GE Aerospace not Baker Hughes, SI = Shoulder Innovations not Siemens, SAIC, CG) and names collide
    on generic words (Georgia, Bell), so one signal alone, or two that disagree, is written to
    data/family_join_review.json and NOT joined.
    Fix 3(i): no US root signal, and the issuer name + country match a cockpit name in one of the 21 non-US markets
    (same rules plus eu_bonds.NAME_ALIAS) -> joined ("name").
    data/family_overrides.json {family: ticker | null} is applied last to ANY family (null blocks a join), so a hand
    pick always wins; a previously joined family that changes ck without an override is reported by the guard."""
    uni_us = eu_bonds.load_universe(eu_bonds.US_REGIONS)
    x_regions = {**eu_bonds.EU_REGIONS, **eu_bonds.EXT_REGIONS}
    uni_x = eu_bonds.load_universe(x_regions)
    ix_us, ix_x = eu_bonds.make_index(uni_us), eu_bonds.make_index(uni_x)
    st_us, st_x = eu_bonds.universe_stats(uni_us), eu_bonds.universe_stats(uni_x)
    ck2tv = {}
    for tv, ck in inv.items():
        ck2tv.setdefault(ck, tv)
    prev = {}
    try:
        prev = {r["t"]: r.get("ck") for r in json.load(open(C.WEBDATA / "issuers.json"))["rows"]}
    except Exception:
        pass
    ov = json.load(open(OVERRIDES)) if OVERRIDES.exists() else {}
    ov = {k: v for k, v in ov.items() if not k.startswith("_")}
    stat = collections.defaultdict(lambda: [0, 0.0])

    def attach(i, ck, how):
        i["ck"], i["join"] = ck, how
        q = quotes_by_tv.get(ck2tv.get(ck))
        if q and not i.get("stock"):
            i["stock"], i["listed"] = stock_row(q), True
        _tag_row(i, by_sym)
        stat[how][0] += 1
        stat[how][1] += i["out"] or 0

    def cand(m, why):
        return {"ticker": m["sym"], "name": m["name"], "market": m["region"], "rejected": why} if m else None

    review = []
    for i in issuers:
        if i.get("ck") or i.get("stock") or i["kind"] != "corporate" or i["mkt"] != "US":
            continue
        root = i["t"].split("/")[0]
        root_ck = root if (by_sym.get(root) or {}).get("market") == "United States" else None
        m_us, why_us = eu_bonds.match_strict(i["name"], i.get("country"), uni_us, ix_us, st_us, eu_bonds.US_REGIONS)
        m_x, why_x = eu_bonds.match_strict(i["name"], i.get("country"), uni_x, ix_x, st_x, x_regions)
        ok_us, ok_x = (None if why_us else m_us), (None if why_x else m_x)
        # fix 2: the root is the second signal, so a US line's country (a foreign parent's ADR: BP) is not held against it
        if root_ck and m_us and m_us["sym"] == root_ck and why_us in (None, "cross_country_single_token"):
            attach(i, root_ck, "root+name")
        elif not root_ck and not ok_us and ok_x:
            attach(i, ok_x["sym"], "name")
        elif root_ck or m_us or m_x:
            reason = ("root_vs_name" if root_ck and ok_us else "root_vs_foreign_name" if root_ck and ok_x
                      else "root_only" if root_ck and not (m_us or m_x) else "root_vs_rejected_name" if root_ck
                      else "us_name_only" if ok_us else "name_rejected")
            r = by_sym.get(root_ck) if root_ck else None
            review.append({"family": i["t"], "issuer": i["name"], "country": i.get("country"), "out": i["out"],
                           "root": {"ticker": root_ck, "name": r["name"]} if r else None,
                           "name_match": cand(m_us, why_us) or cand(m_x, why_x), "reason": reason})
    by_t = {i["t"]: i for i in issuers}
    n_ov, missing = 0, []
    for key, ck in ov.items():
        i = by_t.get(key)
        if i is None:
            missing.append(key)
            continue
        if ck is not None and ck not in by_sym:
            print(f"WARN family_overrides: {key} -> {ck} is not a cockpit symbol, ignored")
            continue
        if ck is None:
            i["ck"], i["join"] = None, "override-blocked"
            _tag_row(i, by_sym)
        else:
            attach(i, ck, "override")
        n_ov += 1
    if missing:
        print(f"family_overrides: {len(missing)} keys not in this run (family keys move with the data): {missing[:8]}")
    review = sorted((r for r in review if r["family"] not in ov), key=lambda r: -(r["out"] or 0))
    json.dump({"generated": NOW.isoformat(timespec="seconds"), "n": len(review),
               "doc": "Families a single signal proposes (or two signals disagree on); not joined. Settle each in "
                      "data/family_overrides.json as {family: ticker} or {family: null}; a family disappears from this "
                      "list once it has an override. Sorted by outstanding.",
               "rows": review}, open(REVIEW, "w"), indent=1)
    # families that share a cockpit symbol are siblings (a FINRA family joined to SIE.DE next to the venue family SIE.DE)
    by_ck = collections.defaultdict(list)
    for i in issuers:
        if i.get("ck"):
            by_ck[i["ck"]].append(i["t"])
    for i in issuers:
        if i.get("ck"):
            i["siblings"] = i.get("siblings", []) + [t for t in by_ck[i["ck"]] if t != i["t"] and t not in i.get("siblings", [])]
    # guard: a previously joined family must keep its ck unless an override says otherwise
    moved = [(t, prev[t], by_t[t].get("ck")) for t in by_t if prev.get(t) and prev[t] != by_t[t].get("ck") and t not in ov]
    if moved:
        print(f"WARN join guard: {len(moved)} previously joined families changed ck without an override: {moved[:10]}")
    s2, s3, so = stat["root+name"], stat["name"], stat["override"]
    print(f"family join: fix 2 root+name {s2[0]} families ${s2[1] / 1e9:.1f}B · fix 3 name {s3[0]} families ${s3[1] / 1e9:.1f}B · "
          f"overrides {n_ov} ({so[0]} joins ${so[1] / 1e9:.1f}B) · review list {len(review)} · "
          f"{sum(1 for i in issuers if i.get('ck'))} of {len(issuers)} families now carry a cockpit symbol")


TOTAL = "All sectors"   # label of the pinned per-market total row in the cockpit export


def export_cockpit(issuers, as_of):
    """web/data/by_symbol.json (+ a copy in the cockpit's web/data as bonds_by_symbol.json): one row per cockpit
    symbol for the Markets tab's Bonds face, and a (market, sector) leaderboard in the cockpit's own taxonomy."""
    fields = ["t", "mkt", "n", "out", "official_l", "implied_l", "gap", "gs_w", "gs_10y", "ytw_w", "px_w", "px_min", "chg_v",
              "n_dist", "out_dist", "down_90", "up_90", "junk_dist", "split", "n_actions",
              "dur_w", "mac_w", "dts_w", "cvx_w", "dv01_usd", "px_rates_w", "px_credit_w",
              "gs_2y", "gs_5y", "gs_30y", "cpn_w", "cpn_usd", "due_1y", "due_3y", "due_5", "refi_up"]
    best = {}
    for i in issuers:
        ck = i.get("ck")
        if not ck or i["kind"] != "corporate":
            continue
        if ck not in best or (i["out"] or 0) > (best[ck]["out"] or 0):
            best[ck] = i
    rows = {}
    for ck, i in best.items():
        la = i.get("last_action") or {}
        r = {k: i.get(k) for k in fields}
        r.update({"last_date": la.get("date"), "last_agency": la.get("agency"), "last_from": la.get("from_l"), "last_to": la.get("to_l"),
                  "sector": i.get("sector_ck"), "market": i.get("market_ck"), "fams": 1 + len([s for s in i.get("siblings", []) ])})
        rows[ck] = r
    # sector leaderboard: per (market, sector) and per ("All", sector), plus one pinned total per market and
    # for the pooled "All" block (sector = TOTAL, total = True): the SAME aggregation re-run over every priced
    # family in the market - never a sum or mean of the sector rows (a weighted spread over the market is not
    # the sum of the sectors', and the market median is not the median of the sector medians).
    groups = collections.defaultdict(list)
    for ck, r in rows.items():
        mk = r["market"] or "?"
        if r["sector"]:
            groups[(mk, r["sector"])].append(r)
            groups[("All", r["sector"])].append(r)
        groups[(mk, TOTAL)].append(r)
        groups[("All", TOTAL)].append(r)
    sectors = []
    for (mk, sec), rs in sorted(groups.items()):
        out = sum(r["out"] or 0 for r in rs)
        gs = sorted(r["gs_w"] for r in rs if r["gs_w"] is not None)
        gaps = sorted(r["gap"] for r in rs if r["gap"] is not None)
        big = [r for r in rs if (r["out"] or 0) >= 1e9 and r["gs_w"] is not None]
        widest = max(big, key=lambda r: r["gs_w"]) if big else None
        tight = min(big, key=lambda r: r["gs_w"]) if big else None
        ig = [r for r in rs if r["official_l"]]
        sectors.append({
            "market": mk, "sector": sec, "n": len(rs), "out": out,
            "wt_px": wavg((r["px_w"], r["out"]) for r in rs), "med_gs": statistics.median(gs) if gs else None,
            "wt_gs": wavg((r["gs_w"], r["out"]) for r in rs), "med_gap": statistics.median(gaps) if gaps else None,
            "wt_dur": wavg((r["dur_w"], r["out"]) for r in rs), "wt_dts": wavg((r["dts_w"], r["out"]) for r in rs),
            "wt_cvx": wavg((r["cvx_w"], r["out"]) for r in rs),
            "pct_harsher": round(100 * sum(1 for r in rs if (r["gap"] or 0) >= 2) / len(rs), 1),
            "pct_ig": round(100 * sum(1 for r in ig if (r["junk_dist"] or -1) >= 1) / len(ig), 1) if ig else None,
            "dist_share": round(100 * sum(r["out_dist"] or 0 for r in rs) / out, 1) if out else None,
            "down_90": sum(r["down_90"] or 0 for r in rs), "up_90": sum(r["up_90"] or 0 for r in rs),
            "widest": [widest["t"], widest["gs_w"], widest["official_l"]] if widest else None,
            "tightest": [tight["t"], tight["gs_w"], tight["official_l"]] if tight else None,
            "top": sorted(((r["t"], r["out"] or 0, r["gs_w"], r["official_l"]) for r in rs), key=lambda x: -x[1])[:5],
            **({"total": True} if sec == TOTAL else {}),
        })
    doc = {"meta": meta("by_symbol", as_of, ["One row per cockpit symbol (largest family when several share the stock); sector/market are the cockpit's own axis.",
                                            "link: Bonds & Credit issuer page = <bonds site>/#issuer=<t>."]),
           "rows": rows, "sectors": sectors, "cols": fields + ["last_date", "last_agency", "last_from", "last_to", "sector", "market", "fams"]}
    json.dump(doc, open(C.WEBDATA / "by_symbol.json", "w"), separators=(",", ":"))
    dest = COCKPIT_DIR / "web" / "data" / "bonds_by_symbol.json"
    if dest.parent.exists():
        json.dump(doc, open(dest, "w"), separators=(",", ":"))
    print(f"cockpit export: {len(rows)} symbols, {len(sectors)} sector rows -> by_symbol.json{' + cockpit copy' if dest.parent.exists() else ''}")


# ----------------------------------------------------------------- home
def fmt_b(x):
    return f"${x / 1e9:.1f}B" if x else "—"


def build_home(issuers, bonds, actions, tre, etfs, table, as_of):
    today = NOW.date()
    corp = [i for i in issuers if i["kind"] == "corporate"]
    cb = [b for b in bonds if b["kind"] == "corporate" and b.get("mkt", "US") == "US" and b["gs"] is not None and b["years"] and 1 <= b["years"] <= 30]
    ig = [b["gs"] for b in cb if b["official"] is not None and b["official"] >= C.IG_MIN]
    hy = [b["gs"] for b in cb if b["official"] is not None and 560 <= b["official"] < C.IG_MIN]
    ig_med = round(statistics.median(ig), 0) if ig else None
    hy_med = round(statistics.median(hy), 0) if hy else None
    a30 = [a for a in actions if (today - dt.date.fromisoformat(a["date"])).days <= 30]
    a90 = [a for a in actions if (today - dt.date.fromisoformat(a["date"])).days <= 90]
    d30, u30 = sum(a["dir"] == "down" for a in a30), sum(a["dir"] == "up" for a in a30)
    dist = [i for i in corp if i["n_dist"] > 0]
    curve = {r["name"]: {"y": num(r["close"]), "chg_bp": (num(r["change_abs"]) or 0) * 100, "desc": r["description"]} for r in tre}

    if hy_med is None:
        state = "unknown"
    elif hy_med < 300:
        state = "tight"
    elif hy_med < 450:
        state = "normal"
    elif hy_med < 700:
        state = "wide"
    else:
        state = "stressed"
    ratio = (d30 / u30) if u30 else (float("inf") if d30 else 1.0)
    trend = "deteriorating" if ratio > 1.5 else ("improving" if ratio < 0.67 else "balanced")

    def rows(sel, n=25):
        """top-n listed issuers first (the default view), then the best unlisted ones for the 'all' toggle"""
        if sel and "date" in sel[0]:
            return sel[:n]
        listed = [i for i in sel if i.get("stock")][:n]
        unlisted = [i for i in sel if not i.get("stock")][:max(10, n // 2)]
        return listed + unlisted

    def base(i):
        s = i["stock"] or {}
        return {"t": i["t"], "name": i["name"], "listed": bool(s), "stock": s.get("sym"), "mkt": i["mkt"],
                "sector_ck": i.get("sector_ck"), "market_ck": i.get("market_ck"), "industry": i.get("industry"), "st_chg": s.get("chg"), "st_m1": s.get("m1"),
                "st_ytd": s.get("ytd"), "st_y1": s.get("y1"), "mcap": s.get("mcap"),
                "official_l": i["official_l"], "snp_l": i["snp_l"], "moodys_l": i["moodys_l"], "fitch_l": i["fitch_l"],
                "implied_l": i["implied_l"], "gap": i["gap"], "gs_w": i["gs_w"], "gs_10y": i["gs_10y"],
                "px_w": i["px_w"], "px_min": i["px_min"], "ytw_w": i["ytw_w"], "out": i["out"], "n": i["n"],
                "chg_v": i["chg_v"], "vol": i["vol"], "n_dist": i["n_dist"], "out_dist": i["out_dist"],
                "dur_w": i.get("dur_w"), "dts_w": i.get("dts_w"), "dv01_usd": i.get("dv01_usd"),
                "sector": i["sector"]}

    def act_row(a, imap):
        i = imap.get(a["prefix"])
        r = base(i) if i else {"t": a["prefix"], "name": a["issuer"]}
        r.update({"date": a["date"], "issuer": a["issuer"], "agency": a["agency"], "from_l": a["from_l"], "to_l": a["to_l"],
                  "notches": a["notches"], "to_junk": a["to_junk"], "to_ig": a["to_ig"], "default": a["default"]})
        return r

    imap = {i["t"]: i for i in issuers}
    downgrades = [act_row(a, imap) for a in a90 if a["dir"] == "down"]
    upgrades = [act_row(a, imap) for a in a90 if a["dir"] == "up"]
    # evidence gate: at least 3 unsecured bonds with usable spreads and >= $1B of debt, else the implied
    # rating is one stale print
    solid = [i for i in corp if i["n_gs"] >= 3 and (i["out"] or 0) >= 1e9]
    mva = sorted([i for i in solid if i["ig"] and (i["gap"] or 0) >= 2],
                 key=lambda i: (-(i["gap"] or 0), -(i["gs_w"] or 0)))
    better = sorted([i for i in solid if i["official"] is not None and i["official"] < C.IG_MIN and (i["gap"] or 0) <= -2],
                    key=lambda i: ((i["gap"] or 0), (i["gs_w"] or 0)))
    distressed = sorted(dist, key=lambda i: -(i["out_dist"] or 0))
    fallen_watch = sorted([i for i in corp if i["worst"] == C.IG_MIN and (i["out"] or 0) >= 1e9 and i["n_gs"] >= 1],
                          key=lambda i: -(i["gs_w"] or 0))
    rising = sorted([i for i in corp if i["best"] == C.JUNK_TOP and (i["out"] or 0) >= 1e9 and i["n_gs"] >= 1],
                    key=lambda i: (i["gs_w"] or 0))
    movers_dn = sorted([i for i in corp if i["chg_v"] is not None and i["chg_v"] <= -1.0 and (i["vol"] or 0) >= 5e6],
                       key=lambda i: i["chg_v"])
    movers_up = sorted([i for i in corp if i["chg_v"] is not None and i["chg_v"] >= 1.0 and (i["vol"] or 0) >= 5e6],
                       key=lambda i: -i["chg_v"])
    biggest = sorted(corp, key=lambda i: -(i["out"] or 0))

    attention = []
    def lst(xs):                       # the default view is listed-only; lead with US listings
        us = [i for i in xs if i.get("stock") and i["stock"]["sym"].split(":")[0] in ("NYSE", "NASDAQ", "AMEX")]
        return us + [i for i in xs if i.get("stock") and i not in us]
    for i in (lst(mva)[:3] + lst([imap[a["prefix"]] for a in a30 if a["dir"] == "down" and a["prefix"] in imap])[:3]
              + lst(distressed)[:2]):
        if i["t"] not in [x["t"] for x in attention]:
            attention.append(i)
    verdict = (f"Credit tape is {state.upper()}: HY median g-spread {hy_med:.0f} bp, IG {ig_med:.0f} bp. "
               f"Agency actions in the last 30 days (S&P, Moody's, Fitch): {d30} downgrades vs {u30} upgrades ({trend}). "
               f"{len(dist)} corporate issuers have distressed bonds (≥{C.DISTRESS_SPREAD_BP} bp or ≥{C.DISTRESS_YTW:.0f}% YTW) "
               f"totalling {fmt_b(sum(i['out_dist'] for i in dist))} face.")
    if attention:
        verdict += " Attention: " + ", ".join(f"{i['t']} ({i['official_l'] or 'NR'}→mkt {i['implied_l'] or '?'})" for i in attention[:5]) + "."

    kpis = [
        {"label": "US 2Y", "value": curve.get("US02Y", {}).get("y"), "unit": "%", "delta": curve.get("US02Y", {}).get("chg_bp"), "dunit": "bp"},
        {"label": "US 10Y", "value": curve.get("US10Y", {}).get("y"), "unit": "%", "delta": curve.get("US10Y", {}).get("chg_bp"), "dunit": "bp"},
        {"label": "US 30Y", "value": curve.get("US30Y", {}).get("y"), "unit": "%", "delta": curve.get("US30Y", {}).get("chg_bp"), "dunit": "bp"},
        {"label": "IG median g-spread", "value": ig_med, "unit": "bp", "note": f"{len(ig):,} rated IG bonds, 1–30y"},
        {"label": "HY median g-spread", "value": hy_med, "unit": "bp", "note": f"{len(hy):,} rated HY bonds, 1–30y"},
        {"label": "LQD", "value": num(etfs.get("AMEX:LQD", {}).get("close")), "unit": "$", "delta": num(etfs.get("AMEX:LQD", {}).get("change")), "dunit": "%"},
        {"label": "HYG", "value": num(etfs.get("AMEX:HYG", {}).get("close")), "unit": "$", "delta": num(etfs.get("AMEX:HYG", {}).get("change")), "dunit": "%"},
        {"label": "MOVE", "value": num(etfs.get("TVC:MOVE", {}).get("close")), "unit": "", "delta": num(etfs.get("TVC:MOVE", {}).get("change")), "dunit": "%"},
        {"label": "Downgrades 30d", "value": d30, "unit": "", "note": "S&P + Moody's + Fitch, issuer-level"},
        {"label": "Upgrades 30d", "value": u30, "unit": "", "note": "S&P + Moody's + Fitch, issuer-level"},
        {"label": "Distressed issuers", "value": len(dist), "unit": "", "note": fmt_b(sum(i["out_dist"] for i in dist)) + " face"},
        {"label": "Universe", "value": len(corp), "unit": " issuers", "note": f"{sum(i['n'] for i in corp):,} bonds · {fmt_b(sum(i['out'] or 0 for i in corp))} · {sum(1 for i in corp if i['mkt'] != 'US')} with European listings"},
    ]
    boards = [
        {"id": "mva", "title": "Market prices it worse than the agencies",
         "why": "Investment-grade issuers whose outstanding-weighted g-spread sits ≥2 notches below their official rating on today's spread-by-rating table (≥$1B debt). The Oracle pattern.",
         "rows": [base(i) for i in rows(mva, 30)]},
        {"id": "mva_eu", "title": "Europe — market prices it worse than the agencies",
         "why": "Cockpit European issuers' exchange-listed bonds (EUR, GBP, CHF …, spreads over each currency's government curve, calibrated within the European set); same ≥2-notch gate, ≥3 unsecured priced bonds, ≥$1B debt.",
         "rows": [base(i) for i in rows(sorted([i for i in solid if i["mkt"] in ("EU", "US+EU") and i["ig"] and (i["gap"] or 0) >= 2], key=lambda i: (-(i["gap"] or 0), -(i["gs_w"] or 0))), 25)]},
        {"id": "downgrades", "title": "Rating downgrades — last 90 days (S&P, Moody's, Fitch)",
         "why": "One row per issuer, agency and move. S&P from the scanner's per-bond rating trail; Moody's and Fitch from each issuer's bond page (largest unsecured bond), refreshed when the scanner's current code moves.",
         "rows": rows(downgrades, 60)},
        {"id": "distressed", "title": "Distressed debt",
         "why": f"Issuers with at least one bond ≥{C.DISTRESS_SPREAD_BP} bp over Treasuries or ≥{C.DISTRESS_YTW:.0f}% yield-to-worst (not bonds due within three months at {C.DISTRESS_NEAR_PAR[1]:.0f} or more), ranked by distressed face value. Low price alone is not distress (a 2.5% 2050 at 55 is a rates artefact).",
         "rows": [base(i) for i in rows(distressed, 40)]},
        {"id": "fallen", "title": "Fallen-angel watch (BBB-/Baa3 by the harshest agency)",
         "why": "One notch from junk at any agency, ≥$1B debt, widest spread first. A cut here forces index-driven selling.",
         "rows": [base(i) for i in rows(fallen_watch, 30)]},
        {"id": "movers_dn", "title": "Bonds sold today (volume-weighted 1D move ≤ −1%)",
         "why": "Volume-weighted price change across an issuer's bonds that traded, ≥$5M traded. 4h-delayed TRACE prints.",
         "rows": [base(i) for i in rows(movers_dn, 25)]},
        {"id": "upgrades", "title": "Rating upgrades — last 90 days (S&P, Moody's, Fitch)", "why": "Same reconstruction as downgrades.",
         "rows": rows(upgrades, 40)},
        {"id": "better", "title": "Market prices it better than the agencies (HY names)",
         "why": "High-yield issuers trading ≥2 notches tighter than their rating — rising-star candidates or stale ratings.",
         "rows": [base(i) for i in rows(better, 25)]},
        {"id": "rising", "title": "Rising-star watch (BB+/Ba1 by the kindest agency)", "why": "One notch from investment grade, tightest spread first.",
         "rows": [base(i) for i in rows(rising, 20)]},
        {"id": "movers_up", "title": "Bonds bought today (volume-weighted 1D move ≥ +1%)", "why": "Mirror of the sold board.",
         "rows": [base(i) for i in rows(movers_up, 20)]},
        {"id": "biggest", "title": "Largest debt stacks", "why": "Corporate issuers by FINRA-reported outstanding face value.",
         "rows": [base(i) for i in rows(biggest, 30)]},
    ]
    return {"meta": meta("home", as_of, ["Spread state thresholds: HY median <300 tight, <450 normal, <700 wide, else stressed.",
                                         "Trend = 30-day downgrade/upgrade ratio across S&P, Moody's and Fitch actions (>1.5 deteriorating, <0.67 improving)."]),
            "verdict": verdict, "state": state, "trend": trend, "kpis": kpis, "curve": curve,
            "etfs": {k: {"close": num(v.get("close")), "chg": num(v.get("change")), "w": num(v.get("Perf.W")), "m1": num(v.get("Perf.1M")), "ytd": num(v.get("Perf.YTD")), "y1": num(v.get("Perf.Y"))} for k, v in etfs.items()},
            "boards": boards, "attention": [i["t"] for i in attention]}


def meta(tab, as_of, notes=None):
    return {"tab": tab, "generated": NOW.isoformat(timespec="seconds"), "as_of": as_of,
            "sources": SOURCES, "notes": notes or []}


def monthly_actions(actions, months=36):
    counts = collections.OrderedDict()
    start = (NOW.date().replace(day=1) - dt.timedelta(days=31 * (months - 1))).replace(day=1)
    for a in actions:
        d = dt.date.fromisoformat(a["date"])
        if d < start:
            continue
        k = d.strftime("%Y-%m")
        c = counts.setdefault(k, {"down": 0, "up": 0, "to_junk": 0, "to_ig": 0,
                                  "snp_down": 0, "snp_up": 0, "moodys_down": 0, "moodys_up": 0, "fitch_down": 0, "fitch_up": 0})
        c[a["dir"]] += 1
        c[f"{a.get('agency', 'snp')}_{a['dir']}"] += 1
        c["to_junk"] += a["to_junk"]
        c["to_ig"] += a["to_ig"]
    return [{"month": k, **v} for k, v in sorted(counts.items())]


# ----------------------------------------------------------------- history accrual
def accrue_history(bonds, issuers, as_of):
    """Append today's per-bond and per-issuer snapshot (one row per session) so 1W/1M changes can be
    computed once a few sessions exist. JSON-lines keyed by as_of; idempotent per date."""
    p = C.HIST / "issuers_daily.jsonl"
    seen = set()
    if p.exists():
        for line in open(p):
            try:
                seen.add(json.loads(line)["as_of"])
            except Exception:
                pass
    if as_of in seen:
        return 0
    with open(p, "a") as f:
        for i in issuers:
            f.write(json.dumps({"as_of": as_of, "t": i["t"], "px_w": i["px_w"], "gs_w": i["gs_w"], "gs_10y": i["gs_10y"],
                                "ytw_w": i["ytw_w"], "official": i["official"], "implied": i["implied"]}, separators=(",", ":")) + "\n")
    pb = C.HIST / "bonds_daily.jsonl"
    with open(pb, "a") as f:
        for b in bonds:
            if b["price"] is None or b.get("px_stale"):      # a carried (older) price is not this session's
                continue
            f.write(json.dumps({"as_of": as_of, "s": b["sym"], "px": b["price"], "ytw": b["ytw"], "gs": b["gs"], "v": b["vol"]}, separators=(",", ":")) + "\n")
    return len(issuers)


def history_deltas(issuers, as_of):
    """Fill gs_w_1w / gs_w_1m / px_w_1w / px_w_1m from the accrued snapshots when available."""
    p = C.HIST / "issuers_daily.jsonl"
    if not p.exists():
        return
    snaps = collections.defaultdict(dict)   # as_of -> t -> row
    for line in open(p):
        try:
            r = json.loads(line)
        except Exception:
            continue
        snaps[r["as_of"]][r["t"]] = r
    dates = sorted(snaps)
    d0 = dt.date.fromisoformat(as_of)

    def pick(days):
        target = d0 - dt.timedelta(days=days)
        cands = [d for d in dates if dt.date.fromisoformat(d) <= target]
        return snaps[cands[-1]] if cands else None
    for lab, days in (("1w", 7), ("1m", 30)):
        prev = pick(days)
        for i in issuers:
            r = prev.get(i["t"]) if prev else None
            i[f"gs_w_{lab}"] = (i["gs_w"] - r["gs_w"]) if r and r.get("gs_w") is not None and i["gs_w"] is not None else None
            i[f"px_w_{lab}"] = (i["px_w"] - r["px_w"]) if r and r.get("px_w") is not None and i["px_w"] is not None else None


# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="rebuild from the latest raw pull")
    args = ap.parse_args()
    t0 = time.time()
    raw = fetch(args.offline)
    raw["eu_bonds"], eu = eu_quotes.apply(raw.get("eu_bonds") or [])      # the daily quote feed over the carried rows
    raw["bonds"], us = us_quotes.apply(raw["bonds"])                      # last trades where IBKR has no two-sided quote
    fx = raw.get("fx") or {"USD": 1.0}
    bonds = parse_bonds(raw["bonds"], "US", fx) + parse_bonds(raw.get("eu_bonds") or [], "EU", fx)
    attach_rating_hist(bonds, load_rating_hist())
    as_of = us["as_of"]                                                   # the IBKR session: single trades never move it
    old_before = day_curves.old_before(as_of)
    for part, m in ((us, "US"), (eu, "EU")):
        part["old"] = sum(1 for b in bonds if b["mkt"] == m and (b["px_date"] or "") < old_before)
    print(f"us prices: {as_of} ({us['session']} of {us['n']} from that session, {us['trades']} at their last trade, newest "
          f"{us['trade_date']}, {us['kept']} keep an earlier price, {us['old']} older than {old_before}; {us['matured']} matured bonds left out)")
    print(f"european prices: {eu['price_date']} ({eu['repriced']} of {eu['n']} from the quote feed, {eu['kept']} keep an earlier "
          f"price, {eu['old']} older than {old_before}; {eu['matured']} matured bonds left out)")
    spread_check(bonds, gov_curves(raw, as_of))
    table = {"US": calibrate(bonds, "US"), "EU": calibrate(bonds, "EU")}
    maps = load_maps()
    quotes = quote_mapped(maps)
    raw["stocks"] = {k: v for k, v in raw["stocks"].items() if v.get("exchange") in ("NYSE", "NASDAQ", "AMEX")}
    issuers, actions = build_issuers(bonds, raw["stocks"], quotes, maps, table, as_of, raw.get("eu_stocks") or {})
    print(f"markets: {sum(1 for b in bonds if b['mkt'] == 'US')} US bonds, {sum(1 for b in bonds if b['mkt'] == 'EU')} European bonds")
    history_deltas(issuers, as_of)
    by_sym, inv = cockpit_index()
    tag_cockpit(issuers, by_sym, inv)
    quotes_by_tv = {f"{v['exchange']}:{v['name']}": v for v in raw["stocks"].values()}
    quotes_by_tv.update(quotes)
    quotes_by_tv.update(raw.get("eu_stocks") or {})
    join_families(issuers, by_sym, inv, quotes_by_tv)
    export_cockpit(issuers, as_of)
    home = build_home(issuers, bonds, actions, raw["treasury"], raw["etfs"], table["US"], as_of)
    n_hist = accrue_history(bonds, issuers, as_of)

    bcols = ["sym", "name", "desc", "prefix", "fam", "issuer", "kind", "mkt", "venue", "ccy", "out_ccy", "price", "chg", "vol", "coupon", "maturity", "issued",
             "years", "ytm", "ytw", "cy", "gs", "zs", "dur", "mac", "dur_src", "cvx", "acc", "dv01", "dts", "px_rates", "px_credit",
             "out", "isin", "cusip", "sector", "industry", "country",
             "snp", "moodys", "fitch", "official", "worst", "implied", "distressed", "secured", "gs_tv", "gs_src", "ath", "atl",
             "px_src", "px_date", "gy"]
    dp = {"mac": 2, "cvx": 1, "acc": 2, "dv01": 3, "dts": 0, "px_rates": 2, "px_credit": 2}      # file-size discipline
    rnd = lambda v, c=None: (round(v, dp.get(c, 3)) if dp.get(c, 3) else int(round(v))) if isinstance(v, float) else v
    json.dump({"meta": {**meta("bonds", as_of, ["Columnar: cols + rows. Rating codes: 750=AAA … 660=BBB- … 500=NR (10 per notch).",
                                                "mac/cvx/acc/dv01/dts/px_rates/px_credit: docs/DATA_NOTES.md §Duration; dur_src calc = duration rebuilt from the cash flows.",
                                                "gy = government yield at the bond's maturity on its px_date; gs = ytw - gy unless gs_src is tv. A px_date before old_before is an old price."]),
                        "old_before": old_before, "eu_as_of": eu["price_date"]},
               "cols": bcols, "rows": [[rnd(b.get(c), c) for c in bcols] for b in bonds],
               "rating_sp": {str(k): v for k, v in C.RATING_SP.items()},
               "rating_moodys": {str(k): v for k, v in C.RATING_MOODYS.items()}},
              open(C.WEBDATA / "bonds.json", "w"), separators=(",", ":"))
    json.dump({"meta": meta("issuers", as_of, ["One row per FINRA ticker prefix (issuer family); stock joined by ticker on NYSE/NASDAQ/AMEX."]),
               "rows": issuers}, open(C.WEBDATA / "issuers.json", "w"), separators=(",", ":"))
    cutoff = (NOW.date() - dt.timedelta(days=5 * 365)).isoformat()
    json.dump({"meta": meta("actions", as_of, ["Each row carries `agency` (snp | moodys | fitch). S&P from the scanner's per-bond trail; Moody's and Fitch from the issuer's bond page (largest unsecured bond, pipeline/rating_hist.py).",
                                               "De-duplicated per issuer+agency+date+move; log limited to 5 years, monthly counts to 36 months with per-agency splits."]),
               "rows": [a for a in actions if a["date"] >= cutoff], "monthly": monthly_actions(actions),
               "n_total": len(actions)}, open(C.WEBDATA / "actions.json", "w"), separators=(",", ":"))
    json.dump({"meta": meta("curve", as_of), "treasury": home["curve"], "etfs": home["etfs"],
               "calibration": {bk: {str(c): v for c, v in d.items()} for bk, d in table["US"].items()},
               "calibration_eu": {bk: {str(c): v for c, v in d.items()} for bk, d in table["EU"].items()},
               "curves": raw.get("curves") or {}, "fx": fx,
               "buckets": [b[0] for b in BUCKETS]}, open(C.WEBDATA / "curve.json", "w"), separators=(",", ":"))
    json.dump(home, open(C.WEBDATA / "home.json", "w"), separators=(",", ":"))
    status = {"generated": NOW.isoformat(timespec="seconds"), "as_of": as_of, "bonds": len(bonds),
              "issuers": len(issuers), "actions": len(actions), "history_rows": n_hist,
              "eu_as_of": eu["price_date"], "eu": eu, "us": us, "secs": round(time.time() - t0, 1)}
    flag = degraded_flag()
    if flag:
        status.update(warn=flag["warn"], fallback_raw=flag["fallback_raw"], degraded_since=flag["since"])
        if flag.get("source"):
            status.update(finra_source=flag["source"], finra_ibkr=flag.get("ibkr"))
    json.dump(status, open(C.WEBDATA / "run_status.json", "w"), indent=1)
    json.dump(status, open(C.STATE / "checkpoint.json", "w"), indent=1)
    print(f"as_of {as_of}: {len(bonds)} bonds, {len(issuers)} issuers, {len(actions)} S&P actions, "
          f"{len(home['boards'][0]['rows'])} market-vs-agency names, {status['secs']}s")
    print("VERDICT:", home["verdict"])
    if flag:
        print(f"WARN degraded since {flag['since']}: {flag['warn']}")


if __name__ == "__main__":
    main()
