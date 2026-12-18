#!/usr/bin/env python3
"""IBKR bond-universe crawler and pricer (bond-coverage engagement, lane B1).

Finds every live bond IBKR lists for each Cockpit company, and prices the ones TradingView lacks.

  crawl   resolve each company's IB bond-issuer symbol, pull its bond family, learn currencies
  price   historical daily bars (BID + YIELD_BID) for IB-only bonds, rotating weekly
  export  write data/bond_sources/ibkr.json + data/ibkr_issuer_map.json (no Gateway needed)
  status  print checkpoint counts (no Gateway needed)

Issuer resolution (no false families; the probe found SECO = Saudi Electricity, not Samsung):
  * US / Canadian companies (equity ISIN US.. / CA..): the equity ticker is tried as the IB issuer
    symbol, and accepted only with evidence: a family line shares the 6-char issuer prefix of the
    company's equity CUSIP, or carries an ISIN / CUSIP-6 of a bond the Cockpit already lists for it,
    or an ISIN another bond source (data/bond_sources/*.json) ties to it.
  * Everyone else (and US names whose ticker fails): ONE known bond ISIN is looked up with no
    exchange; the reply's tradingClass is the IB issuer symbol. Seeds come from the Cockpit bond
    pack / bonds.json and from data/bond_sources/*.json (other lanes), so the resolver is re-runnable
    as FIRDS / APAC sources add ISINs (a changed seed set forces a re-check).
  * Resolutions persist (state/bond_coverage/ibkr_crawl/resolve.json); re-verified after 30 days.

Currency: contract details come back with a blank currency, so a family is re-queried with a
currency filter, one plausible currency at a time (ordered by the ISIN prefixes of its live lines,
then the majors), until every live line is assigned or 8 filters are spent. Lines no filter returns
keep ccy null. One filtered query costs the same as the unfiltered one (0.1-0.6 s).

Coupon / maturity: parsed from the description ("CRWV 9 1/4 06/01/30", "F Float 11/05/26",
"T 2 7/8 PERP"); two-digit years are read as 20YY (IB drops long-matured contracts).

Giant-shelf guard (S2, after the 2026-10-14 incident: whole-shelf requests for C and TD ran past 300 s,
pushed the IB Gateway to its 4 GB heap and it needed an owner relaunch). A giant family is NEVER
requested whole again:
  * giants = KNOWN_GIANTS + every family once seen with > 5,000 lines (families.json, ibkr_giants.json)
    + state/.../giants.json (learnt: a family that timed out alone) + the 10-14 timeouts (C, TD);
  * banks (asset_floor industry Major/Regional Banks, Investment Banks/Brokers, Financial
    Conglomerates) >= USD 20B, and Financials of unknown industry >= USD 50B, are not crawled at all
    (status giant_skip; FIRDS / TradingView cover their bonds); a giant already on file is reused as a
    static snapshot, never refreshed;
  * other Financials >= USD 5B and families that timed out in the shared phase run in a cautious
    phase: one request in flight, a Gateway health check before each, 60 s limit; a timeout there
    registers the family as a giant and waits for the Gateway to answer before anything else is sent.
    Financials that time out in the shared phase are registered as giants at once (no retry).
Only live lines are stored; zero-coupon lines without a CUSIP in a giant family are counted, not exported.

Gateway guard (GatewayGuard): refuses to start when gateway_watch is not OK, the Gateway process is
above 3 GB RSS or a trip happened in the last 6 h; while running it watches consecutive timeouts
(3 crawl / 6 price), connection loss, a reqCurrentTime heartbeat every 30 s, Gateway RSS (>= 3.6 GB)
and CPU (>= 300 % twice), and pauses all requests after any timeout until the Gateway has answered
everything outstanding. A trip stops the run, disconnects and writes ibkr_crawl/guard.json (also read
by a concurrent crawl/price process, which then stops too).

Pricing (S2): TradingView first - every IB row whose ISIN TradingView prices on any venue gets that
close/yield (bond/scan, isin in_range 500 per call, listing with the newest bar); the rest get ONE
IBKR historical request per bond (BID daily bars, 2 W), the yield computed from price / coupon /
maturity (street convention, ytw_calc). Prioritised by company mcap then bond size (FIRDS
amount_usd), rotating weekly, capped per run.

Output is STAGED: data/bond_sources_staged/ibkr.json (+ ibkr_giants.json); lane S1's
pipeline/bond_promote.py QA-gates it into data/bond_sources/ during the daily bonds run.

Hard rules: clientId 41 (42-44 if in use), <= 10 requests in flight and <= 5 requests/s, never
snapshot / regulatorySnapshot / streaming; refuses to start (and stops) within 20 min of the
23:35 / 03:45 / 04:30 / 05:30 SGT windows and the 12:00 SGT Gateway auto-restart, while run_options / engine_options_ibkr runs, or past
--stop-at (default 22:45 SGT). Checkpoint per issuer: a killed run resumes where it stopped.

Run:  python3 pipeline/ibkr_bonds.py crawl [--scope us|nonus|all] [--retry unverified] [--dry-run]
      python3 pipeline/ibkr_bonds.py price [--cap 4000] [--per-company 10] [--in-flight 4]
      python3 pipeline/ibkr_bonds.py export | status
Logs: logs/ibkr_bonds_<date>_<mode>.log
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import datetime as dt
import gzip
import hashlib
import json
import logging
import os
import re
import socket
import subprocess
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                              # bonds-dashboard/
SP = ROOT.parent / "sp500-dashboard"
ROTATION = SP / "web" / "data" / "rotation.json"
TV_MAP = SP / "data" / "tv_symbol_map.json"
PACK = SP / "web" / "data" / "company_bonds.json"
BONDS = ROOT / "web" / "data" / "bonds.json"
SRC_DIR = ROOT / "data" / "bond_sources"
STAGED_DIR = ROOT / "data" / "bond_sources_staged"
OUT = STAGED_DIR / "ibkr.json"                     # staged; bond_promote.py (lane S1) gates it into SRC_DIR
GIANTS_OUT = STAGED_DIR / "ibkr_giants.json"       # bank structured-note shelves (> GIANT_LINES lines), same contract
MAP_OUT = ROOT / "data" / "ibkr_issuer_map.json"
MASTER = ROOT / "data" / "bond_master.json"                     # the live placement (bond_master.py output)
STATE = ROOT / "state" / "bond_coverage" / "ibkr_crawl"
LOG_DIR = ROOT / "logs"
ASSET_FLOOR = SP / "web" / "data" / "asset_floor.json"          # industry per company (columnar)
GATEWAY_WATCH = SP / "pipeline" / "gateway_watch.py"

HOST, PORT = "127.0.0.1", 4001
CLIENT_IDS = (41, 42, 43, 44)
MAX_IN_FLIGHT = 10
RATE = 5.0                         # requests / second (measured capacity ~14/s)
SGT = dt.timezone(dt.timedelta(hours=8))
# SGT, +/- 20 min each: options walks 23:35 / 04:30 / 05:30, Gateway restart 03:45, and the Gateway's DAILY
# auto-restart observed at 12:00 on 2026-10-15 (launcher.log "IB GATEWAY RESTART" 12:00:08; it dropped the price run)
BLACKOUT = ((23, 35), (3, 45), (4, 30), (5, 30), (12, 0))
BLACKOUT_MIN = 20
REVERIFY_DAYS = 30
FAMILY_MAX_AGE_DAYS = 6
# IB re-keyed issuer symbols on 2026-11-21 (NAVI -> NAVINT, SCHNO -> VENDNO, KCN -> KINGLD): the old symbol answered
# with 0-4 lines and the new one was rejected because the TradingView issuer-name check can no longer answer (the bond
# screener is gated since 2026-11-19). A family keeping < FAMILY_KEEP of the live lines the promoted file shows for
# it has collapsed: the crawl re-resolves its company at once, and the export holds the promoted rows for HOLD_DAYS.
FAMILY_KEEP = 0.5
HOLD_DAYS = 42
GIANT_LINES = 5000
MAIN_TIMEOUT = 30.0
MAX_CCY_QUERIES = 8
MAX_SEEDS = 3
# Known structured-note shelves: always run in the giant phase (more are learnt as they appear).
KNOWN_GIANTS = {"HSBC", "JPM", "GS", "MS", "C", "BAC", "WFC", "RY", "TD", "BMO", "BNS", "CM", "BCS", "BARC",
                "UBS", "DB", "BNP", "SOCGEN", "CS", "NOMURA", "CITI", "MIZUHO", "MUFG", "SMFG", "NA"}

EUROZONE = {"DE", "FR", "NL", "IT", "ES", "BE", "AT", "FI", "IE", "PT", "LU", "GR", "SK", "SI", "EE", "LV", "LT",
            "CY", "MT", "HR"}
CCY_BY_PREFIX = {"US": "USD", "CA": "CAD", "GB": "GBP", "JP": "JPY", "CH": "CHF", "AU": "AUD", "NZ": "NZD",
                 "SE": "SEK", "NO": "NOK", "DK": "DKK", "HK": "HKD", "SG": "SGD", "CN": "CNY", "KR": "KRW",
                 "IN": "INR", "TW": "TWD", "MX": "MXN", "BR": "BRL", "ZA": "ZAR", "PL": "PLN", "CZ": "CZK",
                 "HU": "HUF", "TR": "TRY", "IL": "ILS", "TH": "THB", "MY": "MYR", "AR": "ARS", "PH": "PHP",
                 "ID": "IDR", "CL": "CLP", "CO": "COP", "PE": "PEN", "RU": "RUB", "SA": "SAR", "AE": "AED",
                 "QA": "QAR", "KZ": "KZT", "RO": "RON", "UA": "UAH", "NG": "NGN", "EG": "EGP", "VN": "VND",
                 "IS": "ISK"}
MAJORS = ["USD", "EUR", "GBP", "CAD", "AUD", "CHF", "JPY", "NZD", "MXN", "ZAR", "CNH", "HKD", "SGD", "NOK", "SEK"]
RARE = ["INR", "IDR", "BRL", "TRY", "PLN", "HUF", "CZK", "DKK", "RUB", "THB", "PHP", "KRW", "TWD", "CNY", "MYR",
        "ILS", "KZT", "RON", "COP", "CLP", "PEN", "UAH", "NGN", "EGP"]
MAX_CCY_QUERIES_BIG = 20           # families still missing >= 20 lines after MAX_CCY_QUERIES keep going

# --- giant-shelf + Gateway guard (S2)
BANK_INDUSTRIES = {"Major Banks", "Regional Banks", "Investment Banks/Brokers", "Financial Conglomerates",
                   "Savings Banks"}
BANK_SKIP_MCAP = 20e9              # banks at/above this are never crawled by issuer symbol
FIN_UNKNOWN_SKIP_MCAP = 50e9       # Financials whose industry is unknown
FIN_CAUTIOUS_MCAP = 5e9            # other Financials at/above this run in the cautious phase
CAUTIOUS_TIMEOUT = 60.0
CAUTIOUS_PAUSE = 1.0
BIG_ANSWER = 2000                  # a health check follows any answer this big
# Gateway RSS guard scaled to the heap (G2, owner 12-18): start while RSS < -Xmx - RSS_START_BELOW_XMX_MB, trip a run at
# RSS >= -Xmx + RSS_ABORT_ABOVE_XMX_MB, -Xmx read from the Gateway's own command line (4096m: 3,696 / 4,696 MB; the
# 10-14 wedge sat at 4.8 GB). A JVM's RSS runs above its heap (metaspace, threads, native buffers): the fixed 3,000 MB
# start limit sat 1.1 GB under the 4,096 MB heap. RSS_START_MAX_MB / RSS_ABORT_MB apply when ps shows no -Xmx.
RSS_START_MAX_MB = 3000
RSS_ABORT_MB = 3600
RSS_START_BELOW_XMX_MB = 400
RSS_ABORT_ABOVE_XMX_MB = 600
CRAWL_OK_F = "crawl_ok.json"       # STATE/<this>: the last full crawl that completed (crawl --once-a-week reads it)
CPU_ABORT_PCT = 300.0              # the wedged Gateway ran at 450-560 % CPU
MAX_CONSEC_TIMEOUTS = 3
MAX_CONSEC_TIMEOUTS_PRICE = 6
HEARTBEAT_SECS = 30
HEARTBEAT_SLOW = 5.0
DRAIN_MAX_SECS = 300
TRIP_COOLDOWN_H = 6
# --- pricing (S2)
HMDS_WHAT = "BID"
HMDS_DURATION = "2 W"
HMDS_TIMEOUT = 60.0
TV_BATCH = 500
TV_PX_MAX_AGE_DAYS = 30
VENUE_PREF = ["FINRA", "BONDSCOM", "TRACE", "LSE", "LUXSE", "FWB", "XETR", "BER", "MUN", "DUS", "HAM", "HAN",
              "GETTEX", "STU", "TRADEGATE", "EURONEXT", "SIX"]
ANNUAL_CCY = {"EUR", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF"}

log = logging.getLogger("ibkr_bonds")


# ----------------------------------------------------------------------------- small helpers
def now_sgt() -> dt.datetime:
    return dt.datetime.now(SGT)


def today_iso() -> str:
    return now_sgt().date().isoformat()


def atomic_write_json(path: Path, obj, indent=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=indent, separators=None if indent else (",", ":"), default=str)
    os.replace(tmp, path)


def read_json(path: Path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def isin_check_digit(stem: str) -> str:
    """11-char ISIN stem -> 12-char ISIN (Luhn over the base-36 digits)."""
    digits = "".join(str(int(c, 36)) for c in stem.upper())
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return stem.upper() + str((10 - total % 10) % 10)


def cusip_of(isin: str | None, cusip: str | None = None) -> str | None:
    """9-char CUSIP/CINS: the explicit one, else the national number of a US/CA ISIN."""
    if cusip and len(cusip) >= 6 and not cusip.startswith("IBCID"):
        return cusip
    if isin and len(isin) == 12 and isin[:2] in ("US", "CA"):
        return isin[2:11]
    return None


def cusip6(isin: str | None, cusip: str | None = None) -> str | None:
    c = cusip_of(isin, cusip)
    return c[:6] if c else None


def is_cins(isin: str | None) -> bool:
    """US/CA ISIN whose national number is a CINS (letter first) = offered outside the US (Reg S)."""
    return bool(isin) and len(isin) == 12 and isin[:2] in ("US", "CA") and isin[2].isalpha()


# ----------------------------------------------------------------------------- description parser
_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})$")
_NUM = re.compile(r"^\d+(?:\.\d+)?$")
_FRAC = re.compile(r"^(\d+)/(\d+)$")
FLOAT_WORDS = {"FLOAT", "FLT", "FRN", "VAR", "VARIABLE", "FLOATING"}
PERP_WORDS = {"PERP", "PERPETUAL", "PERPET"}


def parse_desc(desc: str) -> dict:
    """IB bond description -> {issuer, coupon, maturity ISO|None, kind fixed|float|zero, perp, tail}.

    'CRWV 9 1/4 06/01/30' -> coupon 9.25, maturity 2030-06-01. 'F Float 11/05/26' -> kind float.
    'T 2 7/8 PERP' -> perp. Returns {} for text that is not a bond description, and
    {'issuer':..., 'unparsed': True} when the shape is unknown."""
    toks = (desc or "").split()
    if len(toks) < 3:
        return {}
    issuer, rest = toks[0], toks[1:]
    mat_i = None
    for i in range(len(rest) - 1, -1, -1):
        t = rest[i].upper()
        if _DATE.match(t) or t in PERP_WORDS:
            mat_i = i
            break
    if mat_i is None or mat_i == 0:
        return {"issuer": issuer, "unparsed": True}
    cpn_toks, mtok, tail = rest[:mat_i], rest[mat_i].upper(), rest[mat_i + 1:]
    out = {"issuer": issuer, "coupon": None, "maturity": None, "kind": "fixed", "perp": False,
           "tail": " ".join(tail)}
    if mtok in PERP_WORDS:
        out["perp"] = True
    else:
        mm, dd, yy = _DATE.match(mtok).groups()
        year = int(yy) if len(yy) == 4 else 2000 + int(yy)
        try:
            out["maturity"] = dt.date(year, int(mm), int(dd)).isoformat()
        except ValueError:
            return {"issuer": issuer, "unparsed": True}
    up = [t.upper() for t in cpn_toks]
    if up[0] in FLOAT_WORDS or (up[0].startswith("FLOAT")):
        out["kind"] = "float"
        return out
    val = None
    if _NUM.match(cpn_toks[0]):
        val = float(cpn_toks[0])
        if len(cpn_toks) >= 2 and _FRAC.match(cpn_toks[1]):
            a, b = _FRAC.match(cpn_toks[1]).groups()
            val += int(a) / int(b) if int(b) else 0
        elif len(cpn_toks) >= 2:
            out["tail"] = (" ".join(cpn_toks[1:]) + " " + out["tail"]).strip()
    elif _FRAC.match(cpn_toks[0]):
        a, b = _FRAC.match(cpn_toks[0]).groups()
        val = int(a) / int(b) if int(b) else None
    elif up[0] in ("V", "STEP", "STP", "SU") or up[0].startswith("V"):
        # variable / step-up shapes ("V 5 1/4", "V5.25", "STEP"): coupon unknown but a bond
        out["kind"] = "float" if up[0].startswith("V") else "fixed"
        out["tail"] = (" ".join(cpn_toks) + " " + out["tail"]).strip()
        return out
    else:
        return {"issuer": issuer, "unparsed": True}
    if val is None:
        return {"issuer": issuer, "unparsed": True}
    out["coupon"] = round(val, 6)
    if val == 0:
        out["kind"] = "zero"
    return out


def is_live(p: dict, today: str) -> bool:
    if not p or p.get("unparsed"):
        return False
    return bool(p.get("perp")) or (p.get("maturity") or "") > today


# ----------------------------------------------------------------------------- line records
# A line is a compact list: [conId, isin, cusip, desc, ccy]
L_CONID, L_ISIN, L_CUSIP, L_DESC, L_CCY = range(5)


def cd_line(cd) -> list:
    c = cd.contract
    ids = {t.tag: t.value for t in (cd.secIdList or [])}
    return [c.conId, ids.get("ISIN"), ids.get("CUSIP"), cd.descAppend or "", None, c.tradingClass or ""]


def ccy_order(lines: list[list]) -> list[str]:
    """Currencies to try for a family: implied by its ISIN prefixes (most common first), then majors."""
    cnt: Counter = Counter()
    for ln in lines:
        pfx = (ln[L_ISIN] or "")[:2]
        if pfx in EUROZONE:
            cnt["EUR"] += 2
        elif pfx in CCY_BY_PREFIX:
            cnt[CCY_BY_PREFIX[pfx]] += 2
        elif pfx == "XS":
            cnt["USD"] += 1
            cnt["EUR"] += 1
        else:
            cnt["USD"] += 1
    order = [c for c, _ in cnt.most_common()]
    return order + [c for c in MAJORS + RARE if c not in order]


# ----------------------------------------------------------------------------- Cockpit universe
@dataclass
class Evidence:
    equity_isin: str | None = None
    equity_c6: str | None = None
    known_isins: set = field(default_factory=set)      # bonds the Cockpit already lists for the company
    known_c6: set = field(default_factory=set)
    other_isins: set = field(default_factory=set)      # ISINs other bond sources tie to the company
    seeds: list = field(default_factory=list)          # ordered ISINs for the IB lookup

    def seed_hash(self) -> str:
        return hashlib.md5(",".join(self.seeds).encode()).hexdigest()[:10]


def verify_family(lines: list[list], ev: Evidence) -> tuple[bool, str]:
    """Accept an issuer-symbol family only with evidence it belongs to the company."""
    isins = {ln[L_ISIN] for ln in lines if ln[L_ISIN]}
    hit = sorted(isins & ev.known_isins)
    if hit:
        return True, f"cockpit-bond-isin:{hit[0]}"
    hit = sorted(isins & ev.other_isins)
    if hit:
        return True, f"source-isin:{hit[0]}"
    c6s = {cusip6(ln[L_ISIN], ln[L_CUSIP]) for ln in lines} - {None}
    if ev.equity_c6 and ev.equity_c6 in c6s:
        return True, f"equity-cusip6:{ev.equity_c6}"
    hit = sorted(c6s & ev.known_c6)
    if hit:
        return True, f"cockpit-bond-cusip6:{hit[0]}"
    return False, ""


def ticker_candidates(ck: str) -> list[str]:
    """Cockpit symbol -> IB issuer-symbol guesses (US 'BRK-B' -> BRK-B, BRK B, BRK; 'RY.TO' -> RY)."""
    base = ck
    if re.search(r"\.(TO|V|NE|CN)$", base):
        base = base.rsplit(".", 1)[0]
    out = [base]
    if re.search(r"[.\-/]", base):
        root = re.split(r"[.\-/]", base)[0]
        out += [re.sub(r"[.\-/]", " ", base), root]
    return list(dict.fromkeys(x for x in out if x))


NAME_STOP = {"inc", "corp", "corporation", "co", "company", "ltd", "limited", "plc", "llc", "lp", "holdings",
             "holding", "group", "the", "class", "a", "b", "c", "sa", "ag", "nv", "bv", "se", "de", "spa", "ab",
             "asa", "oyj", "as", "kk", "co.", "incorporated", "trust", "reit", "shares", "common", "ordinary", "adr",
             "ads", "sponsored", "new", "and", "&"}


def name_tokens(name: str) -> list[str]:
    toks = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower().replace("&", " and ")).split()
    return [t for t in toks if t not in NAME_STOP and len(t) > 1]


def names_match(company: str, issuer: str, ticker: str = "") -> bool:
    """Bond-issuer name (TradingView) vs company name: first two significant tokens agree (one when
    either name has one, then it must be >= 4 chars), or the issuer name starts with the ticker (>= 3 chars,
    'WMG Acquisition Corp' for WMG)."""
    c, i = name_tokens(company), name_tokens(issuer)
    if not c or not i:
        return False
    if len(ticker) >= 3 and i[0] == ticker.lower():
        return True
    k = 2 if len(c) >= 2 and len(i) >= 2 else 1
    if k == 1 and len(c[0]) < 4:
        return False
    return c[:k] == i[:k]


def tv_issuer_names(isins: list[str]) -> dict[str, str]:
    """ISIN -> TradingView bond_issuer name (bond/scan, isin filter). Network; used for evidence only."""
    sys.path.insert(0, str(HERE))
    import tv_bonds  # noqa: E402
    out: dict[str, str] = {}
    asked = set(isins)
    for i in range(0, len(isins), 400):
        pl = tv_bonds.post(tv_bonds.BOND_URL, {"columns": ["isin", "bond_issuer"],
                                               "filter": [{"left": "isin", "operation": "in_range",
                                                           "right": isins[i:i + 400]}], "range": [0, 4000]})
        for d in pl.get("data", []):
            if d["d"][0] in asked and d["d"][1]:    # the gated screener answers any filter with a fixed teaser
                out[d["d"][0]] = d["d"][1]
    return out


def verify_by_names(lines: list[list], company: str, ticker: str, lookup) -> tuple[bool, str]:
    """Third evidence tier: TradingView's issuer names for the family's ISINs match the company."""
    isins = [ln[L_ISIN] for ln in lines if ln[L_ISIN]][:60]
    if not isins:
        return False, ""
    try:
        names = lookup(isins)
    except Exception as e:  # noqa: BLE001
        log.info("TV issuer-name lookup failed: %s", e)
        return False, ""
    if not names:
        return False, ""
    hits = [n for n in names.values() if names_match(company, n, ticker)]
    if hits and len(hits) >= 0.3 * len(names):
        return True, f"tv-issuer-name:{hits[0]}"[:120]
    return False, ""


class Universe:
    """Cockpit companies + the evidence / seed ISINs each one has. Pure file reads (no network)."""

    def __init__(self, rotation_rows: list[dict], pack_rows: dict, bonds: dict, equity_ids: dict,
                 other_sources: dict[str, set], today: str):
        self.today = today
        self.rows = {r["symbol"]: {"region": r.get("region"), "mcap": r.get("mcap") or 0,
                                   "sector": r.get("sector") or "", "name": r.get("name") or ""}
                     for r in rotation_rows}
        cols = {k: i for i, k in enumerate(bonds.get("cols", []))}
        by_fam: dict[str, list] = defaultdict(list)
        by_sym: dict[str, list] = {}
        for b in bonds.get("rows", []):
            fam = b[cols["fam"]] if "fam" in cols else None
            rec = (b[cols["isin"]] if "isin" in cols else None, b[cols["cusip"]] if "cusip" in cols else None,
                   b[cols["issued"]] if "issued" in cols else None, b[cols["maturity"]] if "maturity" in cols else None)
            by_sym[b[0]] = rec
            if fam:
                by_fam[fam].append(rec)
        self.ev: dict[str, Evidence] = {}
        for ck in self.rows:
            ids = equity_ids.get(ck) or {}
            eq_isin = ids.get("isin")
            ev = Evidence(equity_isin=eq_isin, equity_c6=cusip6(eq_isin, ids.get("cusip")))
            prow = pack_rows.get(ck)
            recs = []
            if prow:
                recs = list(by_fam.get(prow.get("fam"), []))
                for bnd in prow.get("bonds", []):
                    if len(bnd) > 6 and bnd[6] in by_sym:
                        recs.append(by_sym[bnd[6]])
                    elif len(bnd) > 6 and isinstance(bnd[6], str) and re.match(r"^[A-Z]+:[A-Z]{2}[A-Z0-9]{9}$", bnd[6]):
                        recs.append((isin_check_digit(bnd[6].split(":")[1]), None, None, None))
            for isin, cus, _, _ in recs:
                if isin:
                    ev.known_isins.add(isin)
                c6 = cusip6(isin, cus)
                if c6:
                    ev.known_c6.add(c6)
            ev.other_isins = set(other_sources.get(ck, set()))
            ev.seeds = self._pick_seeds(recs, ev.other_isins)
            self.ev[ck] = ev

    def _pick_seeds(self, recs, other) -> list[str]:
        live = [r for r in recs if r[0] and (r[3] or "9999") > self.today]
        live.sort(key=lambda r: (r[2] or ""), reverse=True)              # newest issue first
        pool = [r[0] for r in live] + sorted(other)
        seeds, seen_pfx = [], set()
        for isin in dict.fromkeys(pool):                                   # one per ISIN prefix first
            pfx = "US" if isin[:2] in ("US", "CA") else isin[:2]
            if pfx not in seen_pfx:
                seeds.append(isin)
                seen_pfx.add(pfx)
            if len(seeds) >= MAX_SEEDS:
                break
        for isin in dict.fromkeys(pool):
            if len(seeds) >= MAX_SEEDS:
                break
            if isin not in seeds:
                seeds.append(isin)
        return seeds

    def ticker_path(self, ck: str) -> bool:
        ev = self.ev[ck]
        if ev.equity_isin:
            return ev.equity_isin[:2] in ("US", "CA")
        return self.rows[ck]["region"] in ("United States", "Canada")

    def is_us(self, ck: str) -> bool:
        return self.rows[ck]["region"] == "United States"

    def order(self, scope: str) -> list[str]:
        cks = [c for c in self.rows if scope == "all" or (scope == "us") == self.is_us(c)]
        if scope == "all":
            return sorted(cks, key=lambda c: (not self.is_us(c), -self.rows[c]["mcap"]))
        return sorted(cks, key=lambda c: -self.rows[c]["mcap"])


def load_other_sources() -> dict[str, set]:
    """ISINs other bond lanes tie to Cockpit companies (data/bond_sources/*.json except ibkr*; a staged
    file in data/bond_sources_staged/ is used only when no live file of that name exists yet)."""
    out: dict[str, set] = defaultdict(set)
    live = {p.name: p for p in SRC_DIR.glob("*.json")}
    staged = {p.name: p for p in STAGED_DIR.glob("*.json")} if STAGED_DIR.exists() else {}
    for name in sorted(set(live) | set(staged)):
        if name.startswith("ibkr"):
            continue
        d = read_json(live.get(name) or staged[name], {}) or {}
        for r in d.get("rows", []) if isinstance(d, dict) else []:
            if isinstance(r, dict) and r.get("ck") and r.get("isin"):
                out[r["ck"]].add(r["isin"])
    return out


def load_industries(path: Path | None = None) -> dict[str, str]:
    """Cockpit symbol -> industry (asset_floor.json, columnar with a dict-encoded industry column)."""
    d = read_json(path or ASSET_FLOOR, {}) or {}
    cols = d.get("cols") or []
    if "symbol" not in cols or "industry" not in cols:
        return {}
    i_s, i_i = cols.index("symbol"), cols.index("industry")
    dic = (d.get("dicts") or {}).get("industry")
    out = {}
    for r in d.get("rows", []):
        v = r[i_i]
        if isinstance(v, int) and dic:
            v = dic[v] if 0 <= v < len(dic) else None
        if r[i_s] and isinstance(v, str):
            out[r[i_s]] = v
    return out


def source_sizes() -> dict[str, float]:
    """ISIN -> amount outstanding in USD where another source knows it (FIRDS amount_usd)."""
    out: dict[str, float] = {}
    for d in (SRC_DIR, STAGED_DIR):
        p = d / "firds.json"
        if p.exists() and not out:
            for r in (read_json(p, {}) or {}).get("rows", []):
                if r.get("isin") and isinstance(r.get("amount_usd"), (int, float)):
                    out[r["isin"]] = float(r["amount_usd"])
    return out


def fetch_equity_ids(cks: list[str], max_age_days: int = 30) -> dict:
    """Equity ISIN / CUSIP per Cockpit symbol via TradingView global/scan (cached monthly)."""
    path = STATE / "equity_ids.json"
    cache = read_json(path, {}) or {}
    fetched = cache.get("fetched", "1970-01-01")
    ids = cache.get("ids", {})
    age = (dt.date.fromisoformat(today_iso()) - dt.date.fromisoformat(fetched)).days
    missing = [c for c in cks if c not in ids]
    if age <= max_age_days and len(missing) <= max(50, len(cks) // 50):   # a few symbols never resolve on TV
        return ids
    sys.path.insert(0, str(HERE))
    import tv_bonds  # noqa: E402  (read-only reuse of the TV transport)
    tvmap = (read_json(TV_MAP, {}) or {}).get("map", {})
    want = cks if age > max_age_days else missing
    tv2ck = {tvmap[c]: c for c in want if tvmap.get(c)}
    tickers = sorted(tv2ck)
    for i in range(0, len(tickers), 400):
        chunk = tickers[i:i + 400]
        try:
            res = tv_bonds.fetch_symbols(chunk, columns=("name", "isin", "cusip"))
        except Exception as e:  # noqa: BLE001
            log.warning("TV equity ids batch %d failed: %s", i, e)
            continue
        for tvs, r in res.items():
            ck = tv2ck.get(tvs)
            if ck:
                ids[ck] = {"isin": r.get("isin"), "cusip": r.get("cusip")}
        time.sleep(0.3)
    atomic_write_json(path, {"fetched": today_iso(), "n": len(ids), "ids": ids})
    log.info("equity ids: %d of %d symbols", len(ids), len(cks))
    return ids


def build_universe(fetch_ids: bool = True) -> Universe:
    rot = (read_json(ROTATION, {}) or {}).get("rows", [])
    pack = (read_json(PACK, {}) or {}).get("rows", {})
    bonds = read_json(BONDS, {}) or {}
    ids = fetch_equity_ids([r["symbol"] for r in rot]) if fetch_ids else \
        (read_json(STATE / "equity_ids.json", {}) or {}).get("ids", {})
    return Universe(rot, pack, bonds, ids, load_other_sources(), today_iso())


# ----------------------------------------------------------------------------- checkpoint store
class Store:
    """resolve.json (per company) + families.json (per IB symbol) + an append-only journal that is
    replayed on load, so a kill loses at most the issuer in progress. Family lines live in
    families/<SYM>.json.gz (live lines only)."""

    def __init__(self, root: Path | None = None):
        self.root = root = root or STATE
        self.fam_dir = root / "families"
        self.resolve: dict = read_json(root / "resolve.json", {}) or {}
        self.families: dict = read_json(root / "families.json", {}) or {}
        self.journal = root / "journal.jsonl"
        if self.journal.exists():
            for line in self.journal.read_text().splitlines():
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue                                   # torn last line after a kill
                (self.resolve if ev.get("k") == "resolve" else self.families)[ev["id"]] = ev["v"]

    def _append(self, kind: str, key: str, val: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with open(self.journal, "a") as f:
            f.write(json.dumps({"k": kind, "id": key, "v": val}, default=str) + "\n")
            f.flush()

    def put_resolve(self, ck: str, rec: dict) -> None:
        self.resolve[ck] = rec
        self._append("resolve", ck, rec)

    def put_family(self, sym: str, meta: dict, lines: list | None = None) -> None:
        if lines is not None:
            self.fam_dir.mkdir(parents=True, exist_ok=True)
            p = self.fam_path(sym)
            tmp = p.with_name(p.name + ".tmp")
            with gzip.open(tmp, "wt") as f:
                json.dump({"sym": sym, "fetched": meta.get("fetched"), "lines": lines}, f, separators=(",", ":"))
            os.replace(tmp, p)
        self.families[sym] = meta
        self._append("family", sym, meta)

    def fam_path(self, sym: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", sym)
        return self.fam_dir / f"{safe}.json.gz"

    def load_lines(self, sym: str) -> list | None:
        p = self.fam_path(sym)
        if not p.exists():
            return None
        with gzip.open(p, "rt") as f:
            return json.load(f)["lines"]

    def compact(self) -> None:
        atomic_write_json(self.root / "resolve.json", self.resolve)
        atomic_write_json(self.root / "families.json", self.families)
        if self.journal.exists():
            self.journal.unlink()


# ----------------------------------------------------------------------------- run guards
def blackout_reason(at: dt.datetime | None = None, margin_min: int = BLACKOUT_MIN) -> str | None:
    at = at or now_sgt()
    for h, m in BLACKOUT:
        t = at.replace(hour=h, minute=m, second=0, microsecond=0)
        for day in (-1, 0, 1):
            if abs((at - (t + dt.timedelta(days=day))).total_seconds()) < margin_min * 60:
                return f"within {margin_min} min of the {h:02d}:{m:02d} SGT window"
    return None


OPTIONS_PROC = re.compile(r"(^|[\s/])(run_options(\.sh)?|engine_options_ibkr(\.py)?)(\s|$)")
PROBE_CMDS = re.compile(r"^(\S*/)?(pgrep|pkill|grep|egrep|ps|tail|cat|less|launchctl)\b")


def options_running(ps_out: str | None = None) -> str | None:
    """An options walk is running: a process whose argv runs run_options(.sh) or engine_options_ibkr(.py).
    Probes that merely mention the names (pgrep / grep / ps, e.g. inside `cockpit status` of a concurrent
    ibkr_bonds process - that false-blocked a start at 11:08 on 2026-10-15) are ignored."""
    if ps_out is None:
        try:
            ps_out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True,
                                    timeout=10).stdout
        except Exception:  # noqa: BLE001
            return None
    me = os.getpid()
    for ln in ps_out.splitlines():
        parts = ln.strip().split(None, 1)
        if len(parts) < 2 or not parts[0].isdigit() or int(parts[0]) == me:
            continue
        cmd = parts[1]
        if PROBE_CMDS.match(cmd) or "-c " in cmd[:40]:
            continue                                   # pgrep/grep probes and `sh -c '...'` wrappers of them
        m = OPTIONS_PROC.search(cmd)
        if m:
            return f"{m.group(2)} is running (pid {parts[0]})"
    return None


def cockpit_status_lines() -> list[str]:
    try:
        r = subprocess.run(["bin/cockpit", "status"], cwd=str(SP), capture_output=True, text=True, timeout=60)
        return [ln for ln in r.stdout.splitlines() if re.search(r"gateway|options", ln, re.I)]
    except Exception as e:  # noqa: BLE001
        return [f"(cockpit status failed: {e})"]


def port_open(host=HOST, port=PORT) -> bool:
    try:
        with socket.create_connection((host, port), timeout=3):
            return True
    except OSError:
        return False


def gateway_proc_stats() -> dict | None:
    """RSS (MB) and %CPU of the IB Gateway / TWS process (the largest match), via ps. None = not found."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,rss=,%cpu=,command="], capture_output=True, text=True,
                             timeout=10).stdout
    except Exception:  # noqa: BLE001
        return None
    best = None
    for ln in out.splitlines():
        parts = ln.strip().split(None, 3)
        if len(parts) < 4 or not re.search(r"IB Gateway|ibgateway|Trader Workstation|/Jts/", parts[3], re.I):
            continue
        try:
            rss, cpu = int(parts[1]) / 1024, float(parts[2])
        except ValueError:
            continue
        if best is None or rss > best["rss_mb"]:
            best = {"pid": int(parts[0]), "rss_mb": round(rss), "cpu": cpu, "xmx_mb": gateway_xmx_mb(parts[3])}
    return best


def gateway_xmx_mb(cmd: str | None) -> int | None:
    """The -Xmx heap limit (MB) on a Gateway / TWS java command line ('-Xmx4096m' -> 4096), or None."""
    m = re.search(r"-Xmx(\d+)([kKmMgG]?)(?!\w)", cmd or "")
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2).lower()
    return int({"k": n / 1024, "m": n, "g": n * 1024}.get(unit, n / 1048576)) or None


def rss_limits(st: dict | None) -> tuple[int, int, str]:
    """(start below, trip at) Gateway RSS in MB and their basis: scaled to the process's -Xmx (G2) when ps shows it,
    else the fixed RSS_START_MAX_MB / RSS_ABORT_MB."""
    x = (st or {}).get("xmx_mb")
    if x:
        return x - RSS_START_BELOW_XMX_MB, x + RSS_ABORT_ABOVE_XMX_MB, f"-Xmx{x}m"
    return RSS_START_MAX_MB, RSS_ABORT_MB, "no -Xmx seen"


def gateway_watch_verdict(tries: int = 2, wait: float = 20.0) -> tuple[bool, str]:
    """The platform's own Gateway probe (sp500-dashboard/pipeline/gateway_watch.py --no-push, clientId 15).
    Serialised between ibkr_bonds processes (flock), and asked once more after `wait` s when the first
    answer is not OK (two probes on clientId 15 at once collide)."""
    import fcntl
    STATE.mkdir(parents=True, exist_ok=True)
    line = ""
    for i in range(tries):
        with open(STATE / ".gateway_watch.lock", "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                r = subprocess.run([sys.executable, str(GATEWAY_WATCH), "--no-push"], capture_output=True,
                                   text=True, timeout=120, cwd=str(SP))
                out = r.stdout
            except Exception as e:  # noqa: BLE001
                out = f"gateway_watch failed to run: {e}"
        line = next((ln for ln in out.splitlines() if ln.startswith("GATEWAY")), out.strip()[:300])
        if line.startswith("GATEWAY OK"):
            return True, line[:400]
        if i + 1 < tries:
            log.info("gateway_watch not OK (%s); asking again in %.0fs", line[:120], wait)
            time.sleep(wait)
    return False, line[:400]


def recent_trip(hours: float = TRIP_COOLDOWN_H) -> str | None:
    g = read_json(STATE / "guard.json", {}) or {}
    at = g.get("tripped_at")
    if not at:
        return None
    try:
        age = (now_sgt() - dt.datetime.fromisoformat(at)).total_seconds() / 3600
    except ValueError:
        return None
    return f"Gateway guard tripped {age:.1f} h ago ({g.get('reason')})" if age < hours else None


def preflight(force: bool = False, watch: bool = True) -> str | None:
    """None when it is safe to connect, else the reason to exit cleanly."""
    why = blackout_reason() or options_running() or (None if force else recent_trip())
    if why:
        return why
    lines = cockpit_status_lines()
    for ln in lines:
        log.info("status: %s", ln.strip())
    for ln in lines:
        if re.match(r"\s*options\s", ln) and re.search(r"running|in progress|walking", ln, re.I):
            return "options job in progress: " + ln.strip()
    if not port_open():
        return f"Gateway port {PORT} not listening"
    st = gateway_proc_stats()
    log.info("gateway process: %s", st)
    start_max, _, basis = rss_limits(st)
    if st and st["rss_mb"] >= start_max:
        return f"Gateway RSS {st['rss_mb']} MB >= {start_max} MB ({basis}; heap pressure): not starting"
    if watch:
        ok, line = gateway_watch_verdict()
        log.info("gateway_watch: %s", line)
        if not ok:
            return "gateway_watch not OK: " + line[:200]
    return None


class GatewayDistress(Exception):
    """The Gateway looks unhealthy: stop sending, disconnect, record the trip."""


class GatewayGuard:
    """Watches one process's IB session and stops the run at the first sign of Gateway distress:
    N consecutive timeouts, a lost connection, a slow/failed heartbeat, Gateway RSS/CPU, or a trip
    recorded by a concurrent ibkr_bonds process. After any timeout `drain()` holds every new request
    until the Gateway has answered all outstanding ones (or trips after DRAIN_MAX_SECS)."""

    def __init__(self, client, stop: "StopFlag", mode: str = "crawl", max_consec: int = MAX_CONSEC_TIMEOUTS,
                 proc_stats=gateway_proc_stats, drain_max: float = DRAIN_MAX_SECS, poll: float = 5.0):
        self.c = client
        self.stop = stop
        self.mode = mode
        self.max_consec = max_consec
        self.proc_stats = proc_stats
        self.drain_max = drain_max
        self.poll = poll
        self.consec = 0
        self.slow_beats = 0
        self.hot = 0
        self.tripped: str | None = None
        self.started = now_sgt()
        self.timeouts: list[str] = []
        self.beats = 0
        self.failed_beats = 0
        self._beat_lock: asyncio.Lock | None = None
        self._last_ok = 0.0

    def note(self, err: str | None, what: str = "") -> None:
        """Called after every request: None / no-data = the Gateway answered."""
        if err == "timeout":
            self.timeouts.append(what)
            if getattr(self.c, "held", False):
                return                       # collateral of a request already being drained
            self.consec += 1
            if self.consec >= self.max_consec:
                self.trip(f"{self.consec} consecutive timeouts (last: {what})")
        elif err and re.search(r"ConnectionError|not connected|Not connected|disconnect", err):
            self.trip(f"connection error: {err[:120]}")
        else:
            self.consec = 0

    def trip(self, why: str) -> None:
        if self.tripped:
            return
        self.tripped = why
        self.stop.reason = "gateway distress: " + why
        log.warning("GATEWAY GUARD TRIPPED (%s): %s", self.mode, why)
        try:
            atomic_write_json(STATE / "guard.json", {
                "tripped_at": now_sgt().isoformat(timespec="seconds"), "reason": why, "mode": self.mode,
                "pid": os.getpid(), "proc": self.proc_stats(), "requests": getattr(self.c, "n_requests", None),
                "timeouts": self.timeouts[-10:]}, indent=1)
        except OSError:
            pass

    def other_tripped(self) -> bool:
        g = read_json(STATE / "guard.json", {}) or {}
        if g.get("tripped_at") and g.get("pid") != os.getpid():
            try:
                if dt.datetime.fromisoformat(g["tripped_at"]) >= self.started:
                    self.trip(f"concurrent {g.get('mode')} process tripped: {g.get('reason')}")
                    return True
            except ValueError:
                pass
        return False

    def proc_ok(self) -> bool:
        st = self.proc_stats()
        if st:
            abort = rss_limits(st)[1]
            if st["rss_mb"] >= abort:
                self.trip(f"Gateway RSS {st['rss_mb']} MB >= {abort} MB")
            elif st["cpu"] >= CPU_ABORT_PCT:
                self.hot += 1
                if self.hot >= 2:
                    self.trip(f"Gateway CPU {st['cpu']:.0f} % twice in a row")
            else:
                self.hot = 0
        return not self.tripped

    async def heartbeat(self) -> bool:
        """reqCurrentTime round trip. Serialised: ib_async keeps ONE future per 'currentTime' request, so two
        overlapping heartbeats orphan the first (that false-tripped the guard at 11:04 on 2026-10-15). A
        failed round trip is retried once before the guard trips."""
        if self.tripped:
            return False
        if self._beat_lock is None:
            self._beat_lock = asyncio.Lock()
        async with self._beat_lock:
            if self.tripped:
                return False
            if time.monotonic() - self._last_ok < 2.0:
                return True
            if not self.c.connected():
                self.trip("API connection lost")
                return False
            ok, secs = False, 0.0
            for attempt in (1, 2):
                t0 = time.perf_counter()
                ok = await self.c.ping(timeout=10.0)
                secs = time.perf_counter() - t0
                if ok:
                    break
                self.failed_beats += 1
                log.warning("guard: heartbeat attempt %d failed after %.1fs", attempt, secs)
            self.beats += 1
            if not ok:
                self.trip(f"heartbeat failed twice in a row ({secs:.1f}s)")
            elif secs > HEARTBEAT_SLOW:
                self.slow_beats += 1
                if self.slow_beats >= 2:
                    self.trip(f"heartbeat slow twice ({secs:.1f}s)")
            else:
                self.slow_beats = 0
                self._last_ok = time.monotonic()
            return not self.tripped

    async def check(self) -> bool:
        return (not self.other_tripped()) and self.proc_ok() and await self.heartbeat()

    async def monitor(self, every: float = HEARTBEAT_SECS) -> None:
        while not self.tripped and not self.stop.reason:
            await asyncio.sleep(every)
            if self.stop.reason:
                break
            await self.check()

    async def drain(self, why: str = "") -> bool:
        """Hold new requests until every outstanding one is answered, then a heartbeat."""
        if self.tripped:
            return False
        self.c.hold()
        t0 = time.time()
        log.info("guard: holding requests (%s), %d outstanding", why, self.c.in_flight)
        try:
            while self.c.in_flight > 0:
                if time.time() - t0 > self.drain_max:
                    self.trip(f"{self.c.in_flight} request(s) still outstanding {self.drain_max:.0f}s after {why}")
                    return False
                if not self.proc_ok() or self.other_tripped():
                    return False
                await asyncio.sleep(self.poll)
            ok = await self.heartbeat()
            log.info("guard: drained in %.0fs, heartbeat %s", time.time() - t0, "ok" if ok else "FAILED")
            return ok
        finally:
            if not self.tripped:
                self.c.release()


def parse_stop_at(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    h, m = (int(x) for x in s.split(":"))
    now = now_sgt()
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return t if t > now else t + dt.timedelta(days=1)


class StopFlag:
    def __init__(self, stop_at: dt.datetime | None):
        self.stop_at = stop_at
        self.reason: str | None = None
        self._last_pg = 0.0

    def check(self, headroom_min: float = 0) -> str | None:
        if self.reason:
            return self.reason
        at = now_sgt() + dt.timedelta(minutes=headroom_min)
        if self.stop_at and at >= self.stop_at:
            self.reason = f"stop-at {self.stop_at:%H:%M} SGT reached"
        elif blackout_reason(at):
            self.reason = blackout_reason(at)
        elif time.time() - self._last_pg > 60:
            self._last_pg = time.time()
            self.reason = options_running()
        return self.reason


# ----------------------------------------------------------------------------- IB client
class Deferred(Exception):
    """Family needs the cautious phase (one request in flight, a Gateway health check before each)."""


class GiantSkip(Exception):
    """A giant shelf: never requested whole; the company is recorded as giant_skip."""


def learnt_giants() -> dict:
    return read_json(STATE / "giants.json", {}) or {}


def _learn(sym: str, rec: dict) -> None:
    reg = learnt_giants()
    if (reg.get(sym) or {}).get("giant") and not rec.get("giant"):
        return                                           # never downgrade a giant to a suspect
    reg[sym] = {**rec, "at": now_sgt().isoformat(timespec="seconds")}
    atomic_write_json(STATE / "giants.json", reg, indent=1)


def register_giant(sym: str, reason: str, **kw) -> None:
    _learn(sym, {"giant": True, "reason": reason, **kw})


def register_suspect(sym: str, reason: str) -> None:
    _learn(sym, {"giant": False, "suspect": True, "reason": reason})


def giant_registry(store: "Store") -> dict[str, str]:
    """Issuer symbols that are never requested whole: known bank shelves, families once seen with
    > GIANT_LINES lines, learnt giants (timed out alone), and the 2026-10-14 timeouts (C, TD)."""
    reg = {s: "known bank shelf" for s in KNOWN_GIANTS}
    for s, m in store.families.items():
        if m.get("giant") or (m.get("n_lines") or 0) > GIANT_LINES:
            reg[s] = f"family of {m.get('n_lines')} lines"
    for s, v in learnt_giants().items():
        if v.get("giant"):
            reg[s] = v.get("reason") or "learnt"
    for r in store.resolve.values():
        e = str(r.get("err") or "")
        if r.get("status") == "error" and e.startswith("Deferred: "):
            reg.setdefault(e.split(": ", 1)[1].strip(), "timed out alone on 2026-10-14 (Gateway wedge)")
    return reg


class IBClient:
    """Thin async wrapper: global <= MAX_IN_FLIGHT and a token bucket. A request that times out
    keeps its slot until IB answers (or max(600 s, timeout + 60 s)), so the in-flight cap holds at the Gateway."""

    def __init__(self, max_in_flight: int = MAX_IN_FLIGHT, rate: float = RATE):
        from ib_async import IB
        self.ib = IB()
        self.max_in_flight = max_in_flight
        self.sem = asyncio.Semaphore(max_in_flight)
        self.rate = rate
        self._next = 0.0
        self.in_flight = 0
        self.peak = 0
        self.n_requests = 0
        self.errors: Counter = Counter()
        self.last_err: dict[int, tuple] = {}
        self.pacing_hits = 0
        self.client_id = None
        self.guard: GatewayGuard | None = None
        self.gate = asyncio.Event()
        self.gate.set()
        self.held = False
        self._closing = False
        self.ib.errorEvent += self._on_error
        self.ib.disconnectedEvent += self._on_disconnect

    def hold(self) -> None:
        self.held = True
        self.gate.clear()

    def release(self) -> None:
        self.held = False
        self.gate.set()

    def connected(self) -> bool:
        return self.ib.isConnected()

    async def ping(self, timeout: float = 10.0) -> bool:
        try:
            await asyncio.wait_for(self.ib.reqCurrentTimeAsync(), timeout)
            return True
        except Exception:  # noqa: BLE001
            return False

    def _on_disconnect(self) -> None:
        if not self._closing and self.guard:
            self.guard.trip("API connection dropped by the Gateway")

    def _on_error(self, reqId, code, msg, contract) -> None:
        if code in (2104, 2106, 2107, 2108, 2158, 2113, 2130, 2119):
            return
        if code in (1100, 1300, 2110) and self.guard:      # connectivity lost / socket port reset / TWS-server broken
            self.guard.trip(f"IB error {code}: {(msg or '')[:120]}")
        self.errors[code] += 1
        if contract is not None and getattr(contract, "conId", 0):
            self.last_err[contract.conId] = (code, (msg or "")[:200])
        if code in (420,) or (code == 162 and "pacing" in (msg or "").lower()):
            self.pacing_hits += 1
        if code not in (200, 162):
            log.debug("ib error %s req %s: %s", code, reqId, (msg or "")[:160])

    async def connect(self, client_ids=CLIENT_IDS) -> int:
        """clientId in use (326) -> the next id; any other connect failure = Gateway distress (no retries)."""
        from ib_async.ib import StartupFetch
        last = None
        for cid in client_ids:
            n326 = self.errors.get(326, 0)
            try:
                await self.ib.connectAsync(HOST, PORT, clientId=cid, timeout=15, readonly=True,
                                           fetchFields=StartupFetch(0))
                self.client_id = cid
                log.info("connected clientId=%s serverVersion=%s", cid, self.ib.client.serverVersion())
                return cid
            except Exception as e:  # noqa: BLE001
                last = e
                log.warning("connect clientId=%s failed: %s: %s", cid, type(e).__name__, e)
                self._closing = True
                self.ib.disconnect()
                self._closing = False
                if self.errors.get(326, 0) == n326:
                    raise GatewayDistress(f"connect clientId={cid} failed: {type(e).__name__}: {e}")
                await asyncio.sleep(1)
        raise SystemExit(f"clientIds {client_ids} all in use: {last}")

    def disconnect(self) -> None:
        self._closing = True
        try:
            self.ib.disconnect()
        except Exception:  # noqa: BLE001
            pass

    async def _take(self) -> None:
        now = time.monotonic()
        wait = self._next - now
        self._next = max(now, self._next) + 1.0 / self.rate
        if wait > 0:
            await asyncio.sleep(wait)

    async def _call(self, factory, timeout: float, what: str = ""):
        res = await self._call_raw(factory, timeout)
        if self.guard is not None:
            self.guard.note(res[2], what)
        return res

    async def _call_raw(self, factory, timeout: float):
        if self.guard is not None and self.guard.tripped:
            return None, 0.0, "guard tripped"
        await self.gate.wait()
        await self.sem.acquire()
        await self._take()
        self.in_flight += 1
        self.n_requests += 1
        self.peak = max(self.peak, self.in_flight)
        task = asyncio.ensure_future(factory())

        def _done(_t):
            self.in_flight -= 1
            self.sem.release()
        task.add_done_callback(_done)
        asyncio.get_running_loop().call_later(max(600.0, timeout + 60), task.cancel)
        t0 = time.perf_counter()
        try:
            res = await asyncio.wait_for(asyncio.shield(task), timeout)
            return res, round(time.perf_counter() - t0, 2), None
        except asyncio.TimeoutError:
            return None, round(time.perf_counter() - t0, 2), "timeout"
        except Exception as e:  # noqa: BLE001
            return None, round(time.perf_counter() - t0, 2), f"{type(e).__name__}: {e}"

    async def family(self, sym: str, ccy: str | None = None, timeout: float = MAIN_TIMEOUT):
        from ib_async import Bond
        kw = {"symbol": sym, "exchange": "SMART"}
        if ccy:
            kw["currency"] = ccy
        res, secs, err = await self._call(lambda: self.ib.reqContractDetailsAsync(Bond(**kw)), timeout,
                                          f"family {sym} {ccy or ''}".strip())
        return (None if res is None else [cd_line(cd) for cd in res]), secs, err

    async def isin(self, isin: str, timeout: float = 20.0):
        from ib_async import Contract
        c = Contract(secType="BOND", secIdType="ISIN", secId=isin)     # NB: no exchange
        res, secs, err = await self._call(lambda: self.ib.reqContractDetailsAsync(c), timeout, f"isin {isin}")
        return (None if res is None else [cd_line(cd) for cd in res]), secs, err

    async def bars(self, con_id: int, what: str, duration: str = HMDS_DURATION, timeout: float = HMDS_TIMEOUT):
        """Daily bars (never snapshot / streaming). ib_async cancels the request itself after
        timeout-5 s and returns [] - reported as err 'timeout', not as 'no data'."""
        from ib_async import Contract
        c = Contract(conId=con_id, exchange="SMART")
        inner = timeout - 5
        res, secs, err = await self._call_raw(lambda: self.ib.reqHistoricalDataAsync(
            c, endDateTime="", durationStr=duration, barSizeSetting="1 day", whatToShow=what,
            useRTH=True, formatDate=1, timeout=inner), timeout)
        bars = [(str(b.date), b.close) for b in (res or [])]
        if not bars and err is None and secs >= inner - 1:
            err = "timeout"                                   # ib_async cancelled it itself
        if self.guard is not None:
            self.guard.note(err, f"bars {con_id}")
        return bars, secs, err


# ----------------------------------------------------------------------------- crawler
class Crawler:
    def __init__(self, client, store: Store, uni: Universe, stop: StopFlag, today: str,
                 family_max_age: int = FAMILY_MAX_AGE_DAYS, reverify_days: int = REVERIFY_DAYS,
                 tv_names=tv_issuer_names, retry: tuple = (), guard: "GatewayGuard | None" = None,
                 industries: dict | None = None):
        self.guard = guard
        self.industries = industries or {}
        self.tv_names = tv_names
        self.retry = set(retry)
        self.c = client
        self.s = store
        self.u = uni
        self.stop = stop
        self.today = today
        self.family_max_age = family_max_age
        self.reverify_days = reverify_days
        self.giant_phase = False
        self.deferred: list[str] = []
        self.locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.raw_cache: dict[str, list] = {}          # this run's unfiltered fetches (all lines)
        self.giants: dict[str, str] = giant_registry(store)
        self.suspects = {s for s, v in learnt_giants().items() if v.get("suspect") and not v.get("giant")}
        self.live_claims = live_claims_by_ck()
        self.prior_fam = live_isins_by_family(today=today)
        self.unclaim = read_json(STATE / "unclaim.json", {}) or {}
        self.stats: Counter = Counter()

    # --- helpers
    def _age_days(self, iso: str | None) -> int:
        if not iso:
            return 10 ** 6
        try:
            return (dt.date.fromisoformat(self.today) - dt.date.fromisoformat(iso[:10])).days
        except ValueError:
            return 10 ** 6

    def _fresh_family(self, sym: str) -> bool:
        m = self.s.families.get(sym)
        return bool(m) and m.get("complete") and self._age_days(m.get("fetched")) < self.family_max_age \
            and self.s.fam_path(sym).exists()

    def _timeout(self) -> float:
        return CAUTIOUS_TIMEOUT if self.giant_phase else MAIN_TIMEOUT

    def is_financial(self, ck: str | None) -> bool:
        return ck is not None and self.u.rows.get(ck, {}).get("sector") == "Financials"

    def collapsed(self, ck: str, prev: dict | None) -> bool:
        """Its IB families now keep < FAMILY_KEEP of the live lines the promoted file shows for it (IB re-keyed the
        issuer symbol, 11-21) -> re-resolve now instead of reusing the resolution for REVERIFY_DAYS."""
        if not prev or prev.get("status") != "ok":
            return False
        syms = prev.get("syms") or []
        had = sum(len(self.prior_fam.get(s, ())) for s in syms)
        return had >= 2 and sum(self.s.families.get(s, {}).get("n_kept", 0) for s in syms) < FAMILY_KEEP * had

    def prior_syms(self, ck: str, prev: dict | None) -> list[str]:
        """IB symbols this company already owned (last ok resolution + the promoted ibkr.json) whose
        family is on disk, minus explicit review removals (ibkr_crawl/unclaim.json)."""
        out = list((prev or {}).get("syms") or []) if (prev or {}).get("status") == "ok" else []
        out += sorted(self.live_claims.get(ck, ()))
        drop = set(self.unclaim.get(ck, ()))
        return [x for x in dict.fromkeys(out) if x not in drop and self.s.fam_path(x).exists()]

    def bank_suspect(self, ck: str) -> str | None:
        """Big banks are never crawled by issuer symbol (their shelves wedged the Gateway on 10-14)."""
        if not self.is_financial(ck):
            return None
        mc = self.u.rows[ck].get("mcap") or 0
        ind = self.industries.get(ck)
        if ind in BANK_INDUSTRIES and mc >= BANK_SKIP_MCAP:
            return f"{ind} >= USD {BANK_SKIP_MCAP / 1e9:.0f}B"
        if ind is None and mc >= FIN_UNKNOWN_SKIP_MCAP:
            return f"Financials (industry unknown) >= USD {FIN_UNKNOWN_SKIP_MCAP / 1e9:.0f}B"
        return None

    def _maybe_defer(self, sym: str, ck: str | None = None) -> None:
        if self.giant_phase:
            return
        big_fin = self.is_financial(ck) and (self.u.rows[ck].get("mcap") or 0) >= FIN_CAUTIOUS_MCAP
        if big_fin or sym in self.suspects:
            raise Deferred(sym)

    def _distress(self, err: str | None) -> None:
        if err == "guard tripped" or (self.guard is not None and self.guard.tripped):
            raise GatewayDistress(self.guard.tripped if self.guard else err)

    async def _after_timeout(self, sym: str, ck: str | None, secs) -> None:
        """A whole-family request timed out: hold everything until the Gateway answers it, then
        register the symbol (giant when alone or a Financial; else a suspect for the cautious phase)."""
        alone = self.giant_phase
        if self.guard is not None:
            await self.guard.drain(f"family {sym} timed out")
            self._distress(None)
        if alone or self.is_financial(ck):
            self.giants[sym] = "timeout"
            register_giant(sym, f"timed out after {secs}s ({'alone' if alone else 'shared phase, Financial'})")
            log.warning("family %s timed out after %ss -> registered giant, never requested whole again", sym, secs)
            raise GiantSkip(sym)
        self.suspects.add(sym)
        register_suspect(sym, f"timed out after {secs}s in the shared phase")
        log.info("family %s timed out after %ss -> cautious phase", sym, secs)
        raise Deferred(sym)

    async def raw_family(self, sym: str, ck: str | None = None) -> list:
        """All lines of an issuer symbol (no currency filter), fetched once per run. A giant is never
        requested: its stored lines are reused as a static snapshot, else GiantSkip."""
        if sym in self.raw_cache:
            return self.raw_cache[sym]
        if sym in self.giants:
            lines = self.s.load_lines(sym) if sym in self.s.families else None
            if lines is not None:
                self.stats["giant_reused"] += 1
                self.raw_cache[sym] = lines
                return lines
            self.stats["giant_skipped"] += 1
            raise GiantSkip(sym)
        if self._fresh_family(sym):
            lines = self.s.load_lines(sym) or []
            self.raw_cache[sym] = lines
            return lines
        self._maybe_defer(sym, ck)
        if self.giant_phase and self.guard is not None and not await self.guard.check():
            raise GatewayDistress(self.guard.tripped)
        lines, secs, err = await self.c.family(sym, timeout=self._timeout())
        self.stats["family_queries"] += 1
        self._distress(err)
        if err == "timeout":
            await self._after_timeout(sym, ck, secs)
        if lines is None:
            raise RuntimeError(f"family {sym}: {err}")
        log.debug("family %s: %d lines in %ss", sym, len(lines), secs)
        self.raw_cache[sym] = lines
        if len(lines) > GIANT_LINES:
            self.giants[sym] = f"{len(lines)} lines"
            register_giant(sym, f"{len(lines)} lines in {secs}s", n_lines=len(lines))
            log.warning("family %s: %d lines -> registered giant", sym, len(lines))
        if len(lines) >= BIG_ANSWER and self.guard is not None and not await self.guard.check():
            raise GatewayDistress(self.guard.tripped)
        return lines

    async def ensure_family(self, sym: str, ck: str | None = None) -> dict:
        """Fetch (if stale) + currency pass + persist. Returns the family meta."""
        async with self.locks[sym]:
            if self._fresh_family(sym):
                return self.s.families[sym]
            if sym in self.giants and sym in self.s.families and self.s.fam_path(sym).exists():
                self.stats["giant_reused"] += 1
                return self.s.families[sym]               # static snapshot: a giant is never refetched whole
            t0 = time.perf_counter()
            lines = await self.raw_family(sym, ck)
            n_all = len(lines)
            giant = n_all > GIANT_LINES or sym in self.giants
            parsed = [(ln, parse_desc(ln[L_DESC])) for ln in lines]
            live = [ln for ln, p in parsed if is_live(p, self.today)]
            unparsed = sum(1 for _, p in parsed if p.get("unparsed") or not p)
            kept = [ln for ln in live if not (giant and structured_line(ln))]
            if giant:
                # no currency pass on a giant shelf: every filtered query is itself shelf-sized
                meta = {"fetched": self.today, "n_lines": n_all, "n_live": len(live), "n_kept": len(kept),
                        "unparsed": unparsed, "giant": True, "complete": True, "ccy_pass": "skipped (giant)",
                        "ccy_unknown": len(kept), "secs": round(time.perf_counter() - t0, 1)}
                self.s.put_family(sym, meta, [ln[:5] for ln in live])
                self.raw_cache[sym] = [ln[:5] for ln in live]
                self.stats["giant_families"] += 1
                return meta
            ccy, nq, ccy_counts = await self.assign_ccy(sym, kept)
            for ln in live:
                ln[L_CCY] = ccy.get(ln[L_CONID])
            meta = {"fetched": self.today, "n_lines": n_all, "n_live": len(live), "n_kept": len(kept),
                    "unparsed": unparsed, "giant": giant, "complete": True, "ccy_queries": nq,
                    "ccy": dict(ccy_counts), "ccy_unknown": sum(1 for ln in kept if not ln[L_CCY]),
                    "secs": round(time.perf_counter() - t0, 1)}
            self.s.put_family(sym, meta, [ln[:5] for ln in live])
            self.stats["families"] += 1
            self.stats["live_lines"] += len(kept)
            return meta

    async def assign_ccy(self, sym: str, kept: list[list]) -> tuple[dict, int, Counter]:
        need = {ln[L_CONID] for ln in kept}
        out: dict[int, str] = {}
        nq = 0
        cap = MAX_CCY_QUERIES
        for ccy in ccy_order(kept):
            if not need:
                break
            if nq >= cap and not (len(need) >= 20 and nq < MAX_CCY_QUERIES_BIG):
                break
            res, secs, err = await self.c.family(sym, ccy=ccy, timeout=self._timeout())
            nq += 1
            self.stats["ccy_queries"] += 1
            self._distress(err)
            if res is None:
                log.info("ccy %s %s failed: %s", sym, ccy, err)
                if err == "timeout":
                    if self.giant_phase:              # keep what we have; the Gateway answers first
                        if self.guard is not None:
                            await self.guard.drain(f"ccy {sym} {ccy} timed out")
                            self._distress(None)
                        break
                    if self.guard is not None:
                        await self.guard.drain(f"ccy {sym} {ccy} timed out")
                        self._distress(None)
                    self.suspects.add(sym)
                    register_suspect(sym, f"currency query {ccy} timed out after {secs}s")
                    raise Deferred(sym)
                continue
            for ln in res:
                if ln[L_CONID] in need:
                    out[ln[L_CONID]] = ccy
                    need.discard(ln[L_CONID])
        return out, nq, Counter(out.values())

    async def seed_lookup(self, seeds: list[str]) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        n_timeout = 0
        for i, isin in enumerate(seeds):
            res, secs, err = await self.c.isin(isin)
            self.stats["isin_lookups"] += 1
            self._distress(err)
            if err == "timeout":
                n_timeout += 1
                if self.guard is not None:
                    await self.guard.drain(f"isin {isin} timed out")
                    self._distress(None)
            for ln in res or []:
                sym = ln[5] if len(ln) > 5 else ""
                if sym:
                    found.setdefault(sym, []).append(isin)
            if found and i >= 1:      # two answers are enough unless the first missed
                break
        if not found and n_timeout:
            raise RuntimeError(f"isin lookup timed out ({n_timeout} of {len(seeds)})")   # retried, not no_family
        return found

    # --- per company
    async def process(self, ck: str) -> str:
        ev = self.u.ev[ck]
        prev = self.s.resolve.get(ck)
        shash = ev.seed_hash()
        why = self.bank_suspect(ck)
        if why:                                   # never crawled by issuer symbol; FIRDS / TV cover big banks
            if prev and prev.get("status") == "ok" and prev.get("syms") \
                    and all(self.s.fam_path(x).exists() for x in prev["syms"]):
                self.stats["bank_snapshot_reused"] += 1
                return "ok"                       # the 2026-10-14 snapshot stays, never refreshed whole
            self.s.put_resolve(ck, {"status": "giant_skip", "why": why, "checked": self.today, "seed_hash": shash})
            return "giant_skip"
        if prev and self._age_days(prev.get("checked")) <= self.reverify_days and prev.get("seed_hash") == shash \
                and prev.get("status") not in ("deferred", "error") and prev.get("status") not in self.retry \
                and not self.collapsed(ck, prev):
            if prev["status"] == "ok":
                for sym in prev["syms"]:
                    await self.ensure_family(sym, ck)
                self.stats["reused"] += 1
            return prev["status"]
        rec = {"checked": self.today, "seed_hash": shash, "tried": []}
        accepted: dict[str, tuple[str, str]] = {}
        unverified = []
        if self.u.ticker_path(ck):
            for cand in ticker_candidates(ck):
                lines = await self.raw_family(cand, ck)
                rec["tried"].append([cand, len(lines)])
                if not lines:
                    continue
                ok, why = verify_family(lines, ev)
                if ok:
                    accepted[cand] = ("ticker", why)
                    break
                unverified.append(cand)
        if not accepted and ev.seeds:
            found = await self.seed_lookup(ev.seeds)
            rec["seeds_tried"] = len(ev.seeds)
            for sym, isins in found.items():
                accepted[sym] = ("isin_seed", "seed-isin:" + ",".join(isins[:2]))
        if not accepted and unverified and self.tv_names:
            for cand in unverified:
                ok, why = await asyncio.to_thread(verify_by_names, self.raw_cache.get(cand, []),
                                                  self.u.rows[ck].get("name", ""), cand, self.tv_names)
                self.stats["tv_name_checks"] += 1
                if ok:
                    accepted[cand] = ("ticker_name", why)
                    break
        prior = self.prior_syms(ck, prev)
        if prior:
            # A company that already had IB families: a NEW seed-path symbol must also pass the TradingView
            # issuer-name check (a stray seed once mapped Legrand to an Intact Financial preferred), and the
            # families it had are kept (a re-resolution never drops one; removals go through unclaim.json).
            for sym in [x for x, (m, _) in accepted.items() if m == "isin_seed" and x not in prior]:
                lines = self.raw_cache.get(sym)
                if lines is None:
                    lines = self.s.load_lines(sym) if self._fresh_family(sym) else await self.raw_family(sym, ck)
                had = set().union(*(self.prior_fam.get(p, set()) for p in prior)) | {
                    ln[L_ISIN] for p in prior for ln in self.s.load_lines(p) or [] if ln[L_ISIN]}
                common = sorted({ln[L_ISIN] for ln in lines or [] if ln[L_ISIN]} & had)
                if common:
                    accepted[sym] = ("isin_seed+rekey", accepted[sym][1] + f" rekey:{common[0]}+{len(common) - 1}")
                    log.info("%s: new seed symbol %s carries %d of its earlier IB lines -> accepted (IB re-key)",
                             ck, sym, len(common))
                    continue
                ok, why = (False, "") if not self.tv_names else await asyncio.to_thread(
                    verify_by_names, lines or [], self.u.rows[ck].get("name", ""), sym, self.tv_names)
                self.stats["tv_name_checks"] += 1
                if ok:
                    accepted[sym] = ("isin_seed+name", accepted[sym][1] + " " + why)
                else:
                    log.info("%s: new seed symbol %s rejected (issuer names differ; keeps %s)", ck, sym, prior)
                    rec.setdefault("rejected", []).append(sym)
                    del accepted[sym]
            for sym in prior:
                if sym not in accepted:
                    accepted[sym] = ("prior", "kept from the promoted file / last resolution")
        if accepted:
            for sym in accepted:
                await self.ensure_family(sym, ck)
            primary = max(accepted, key=lambda s: self.s.families.get(s, {}).get("n_kept", 0))
            rec.update(status="ok", syms=[primary] + [s for s in accepted if s != primary],
                       method=accepted[primary][0], evidence=accepted[primary][1],
                       evidence_all={s: list(v) for s, v in accepted.items()})
        elif unverified:
            rec.update(status="unverified", unverified=unverified)
        elif not self.u.ticker_path(ck) and not ev.seeds:
            rec.update(status="no_seed")
        else:
            rec.update(status="no_family")
        self.s.put_resolve(ck, rec)
        return rec["status"]

    async def worker(self, queue: asyncio.Queue, progress) -> None:
        while True:
            try:
                ck = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            if self.stop.check():
                return
            try:
                st = await self.process(ck)
                self.stats["st_" + st] += 1
            except GatewayDistress:
                return                                     # nothing recorded for ck: retried next run
            except GiantSkip as g:
                self.s.put_resolve(ck, {"status": "giant_skip", "giant_sym": str(g), "checked": self.today,
                                        "why": self.giants.get(str(g), "giant"),
                                        "seed_hash": self.u.ev[ck].seed_hash()})
                self.stats["st_giant_skip"] += 1
            except Deferred as d:
                self.deferred.append(ck)
                self.s.put_resolve(ck, {**(self.s.resolve.get(ck) or {}), "status": "deferred",
                                        "deferred_sym": str(d), "checked": self.today})
                self.stats["deferred"] += 1
            except Exception as e:  # noqa: BLE001
                log.warning("%s failed: %s: %s", ck, type(e).__name__, e)
                self.s.put_resolve(ck, {"status": "error", "err": f"{type(e).__name__}: {e}"[:200],
                                        "checked": self.today})
                self.stats["st_error"] += 1
            progress(ck)

    async def run(self, cks: list[str], workers: int = MAX_IN_FLIGHT) -> None:
        total = len(cks)
        done = [0]
        t0 = time.time()

        def progress(ck):
            done[0] += 1
            if done[0] % 50 == 0 or done[0] == total:
                rate = done[0] / max(1e-6, time.time() - t0)
                write_progress({"phase": "main", "done": done[0], "total": total, "last": ck,
                                "rate_per_s": round(rate, 2), "stats": dict(self.stats),
                                "requests": self.c.n_requests, "peak_in_flight": self.c.peak})
                log.info("progress %d/%d (%.2f/s) %s", done[0], total, rate, dict(self.stats))
        q: asyncio.Queue = asyncio.Queue()
        for ck in cks:
            q.put_nowait(ck)
        await asyncio.gather(*(self.worker(q, progress) for _ in range(workers)))

    async def run_giants(self) -> None:
        """Cautious phase: deferred companies (Financials >= USD 5B, shared-phase timeouts), one request
        in flight, a Gateway health check before each family; giants themselves are never requested."""
        pending = list(dict.fromkeys(self.deferred + [ck for ck, r in self.s.resolve.items()
                                                       if r.get("status") == "deferred" and ck in self.u.rows]))
        if not pending or self.stop.check():
            return
        if self.guard is not None:                 # let the shared phase's requests finish first
            if not await self.guard.drain("cautious phase start"):
                return
        else:
            for _ in range(120):
                if self.c.in_flight == 0:
                    break
                await asyncio.sleep(2)
        self.giant_phase = True
        log.info("cautious phase: %d companies, one request at a time", len(pending))
        for i, ck in enumerate(sorted(pending, key=lambda c: -self.u.rows[c]["mcap"])):
            if self.stop.check(headroom_min=8):
                log.info("cautious phase stopped: %s", self.stop.reason)
                break
            t0 = time.time()
            try:
                st = await self.process(ck)
                self.stats["giant_" + st] += 1
            except GatewayDistress:
                log.warning("cautious phase stopped: %s", self.stop.reason)
                break
            except GiantSkip as g:
                self.s.put_resolve(ck, {"status": "giant_skip", "giant_sym": str(g), "checked": self.today,
                                        "why": self.giants.get(str(g), "giant"),
                                        "seed_hash": self.u.ev[ck].seed_hash()})
                self.stats["giant_giant_skip"] += 1
            except Deferred as d:                  # cannot happen alone; keep it for the next run
                self.s.put_resolve(ck, {**(self.s.resolve.get(ck) or {}), "status": "deferred",
                                        "deferred_sym": str(d), "checked": self.today})
            except Exception as e:  # noqa: BLE001
                log.warning("giant %s failed: %s: %s", ck, type(e).__name__, e)
                self.s.put_resolve(ck, {"status": "error", "err": f"{type(e).__name__}: {e}"[:200],
                                        "checked": self.today})
            log.info("cautious %d/%d %s -> %s (%.0fs)", i + 1, len(pending), ck,
                     self.s.resolve.get(ck, {}).get("status"), time.time() - t0)
            write_progress({"phase": "cautious", "done": i + 1, "total": len(pending), "last": ck,
                            "stats": dict(self.stats), "requests": self.c.n_requests})
            await asyncio.sleep(CAUTIOUS_PAUSE if self.guard is not None else 0)
        self.giant_phase = False


def structured_line(ln: list) -> bool:
    """Bank structured-note pattern inside a giant family: zero coupon and no CUSIP."""
    p = parse_desc(ln[L_DESC])
    return p.get("kind") == "zero" and not cusip_of(None, ln[L_CUSIP])


@contextlib.contextmanager
def staged_write_lock():
    """Hold OUT's directory .lock_ibkr (bond_promote.py skips the ibkr unit while it exists) for the whole
    write of ibkr.json + ibkr_giants.json; a flock keeps two ibkr_bonds processes from interleaving. A
    .lock_ibkr found while holding the flock is a stale leftover of a killed run and is taken over."""
    import fcntl
    d = OUT.parent
    d.mkdir(parents=True, exist_ok=True)
    STATE.mkdir(parents=True, exist_ok=True)
    lk = d / ".lock_ibkr"
    with open(STATE / ".export.flock", "w") as mutex:
        fcntl.flock(mutex, fcntl.LOCK_EX)
        lk.write_text(f"{os.getpid()} {now_sgt().isoformat(timespec='seconds')}\n")
        try:
            yield
        finally:
            try:
                lk.unlink()
            except FileNotFoundError:
                pass


def write_progress(d: dict) -> None:
    d = {**d, "updated": now_sgt().isoformat(timespec="seconds")}
    atomic_write_json(STATE / "progress.json", d, indent=1)


# ----------------------------------------------------------------------------- export
def family_flags(lines: list[list]) -> dict[int, dict]:
    """Per conId: flags (144A / RegS / perp / conv) and twin ISIN, from 144A/Reg S pairs.
    A pair = same (coupon, maturity, ccy) inside one issuer family, one numeric CUSIP line + one
    CINS (or XS) line."""
    groups: dict[tuple, list] = defaultdict(list)
    info = {}
    for ln in lines:
        p = parse_desc(ln[L_DESC])
        info[ln[L_CONID]] = p
        if p and not p.get("unparsed"):
            groups[(p.get("coupon"), p.get("kind"), p.get("maturity"), p.get("perp"), ln[L_CCY])].append(ln)
    out: dict[int, dict] = {}
    for ln in lines:
        p = info[ln[L_CONID]]
        fl = []
        if p.get("perp"):
            fl.append("perp")
        if re.search(r"\b(CV|CONV|CVT)\b", (p.get("tail") or "").upper()):
            fl.append("conv")
        out[ln[L_CONID]] = {"flags": fl, "twin": None}
    for key, g in groups.items():
        if len(g) < 2:
            for ln in g:
                if is_cins(ln[L_ISIN]):
                    out[ln[L_CONID]]["flags"].append("RegS")
            continue
        regs = [ln for ln in g if is_cins(ln[L_ISIN]) or (ln[L_ISIN] or "").startswith("XS")]
        onshore = [ln for ln in g if ln not in regs and cusip_of(ln[L_ISIN], ln[L_CUSIP])]
        for ln in regs:
            out[ln[L_CONID]]["flags"].append("RegS")
            if onshore:
                out[ln[L_CONID]]["twin"] = onshore[0][L_ISIN]
        if regs:
            for ln in onshore:
                out[ln[L_CONID]]["flags"].append("144A")
                out[ln[L_CONID]]["twin"] = regs[0][L_ISIN]
    return out


def claimants(store: Store, uni_rows: dict, prefer: dict | None = None,
              sticky: dict | None = None, unclaim: dict | None = None) -> dict[str, list[str]]:
    """IB symbol -> Cockpit companies claiming it, the owner (ck) first. Dual lines / share classes
    (CVE + CVE.TO, GOOG + GOOGL, AZN + AZN.L) claim one family; the owner stays the company the live
    (QA-promoted) file used (`prefer`), else the one whose ticker is the IB symbol, else the biggest.
    `sticky` (issuer_key -> cks of the promoted file) keeps every promoted claim whose family is still on
    disk, so a re-resolution never loses bonds; `unclaim` (ck -> [syms]) is the reviewed way to drop one."""
    prefer, sticky, unclaim = prefer or {}, sticky or {}, unclaim or {}
    by_sym: dict[str, list[str]] = defaultdict(list)
    for ck, r in store.resolve.items():
        if r.get("status") == "ok":
            for sym in r.get("syms", []):
                by_sym[sym].append(ck)
    for sym, cks in sticky.items():
        if sym in store.families and store.fam_path(sym).exists():
            for ck in sorted(cks):
                if ck not in by_sym[sym] and sym not in unclaim.get(ck, ()):
                    by_sym[sym].append(ck)
    for sym in list(by_sym):
        by_sym[sym] = [c for c in by_sym[sym] if sym not in unclaim.get(c, ())]
        if not by_sym[sym]:
            del by_sym[sym]
    for sym in by_sym:
        by_sym[sym].sort(key=lambda c: (c != prefer.get(sym), c != sym, -(uni_rows.get(c, {}).get("mcap") or 0)))
    return by_sym


def live_claims(path: Path | None = None) -> dict[str, set]:
    """issuer_key -> every ck the promoted ibkr.json gives it (owner ck + cks)."""
    d = read_json(path or (SRC_DIR / "ibkr.json"), {}) or {}
    out: dict[str, set] = defaultdict(set)
    for r in d.get("rows", []):
        if r.get("issuer_key") and r.get("ck"):
            out[r["issuer_key"]].add(r["ck"])
            out[r["issuer_key"]].update(r.get("cks") or [])
    return out


def live_claims_by_ck(path: Path | None = None) -> dict[str, set]:
    out: dict[str, set] = defaultdict(set)
    for sym, cks in live_claims(path).items():
        for ck in cks:
            out[ck].add(sym)
    return out


def live_isins_by_family(path: Path | None = None, today: str | None = None) -> dict[str, set]:
    """issuer_key -> ISINs of the promoted ibkr.json rows of that IB family still live on `today`."""
    d = read_json(path or (SRC_DIR / "ibkr.json"), {}) or {}
    out: dict[str, set] = defaultdict(set)
    for r in d.get("rows", []):
        if not r.get("isin") or not r.get("issuer_key") or (today and r.get("maturity")
                                                             and str(r["maturity"])[:10] <= today):
            continue
        out[r["issuer_key"]].add(r["isin"])
    return out


def hold_collapsed(rows: list[dict], stats: dict, live_rows: list[dict], today: str, cks_ok=None,
                   also_have=(), prior_since: dict | None = None) -> int:
    """A family that answered with < FAMILY_KEEP of the live lines the promoted file shows for it (IB re-keyed the
    issuer symbol) keeps those promoted rows - live, and listed under no other family of this export - for HOLD_DAYS
    after the collapse was first seen (held.since, kept across exports via the promoted rows and prior_since = the
    staged file this export replaces). Held rows carry held = {family, had, got, since}; a held row keeps its price
    only while that bar is <= TV_PX_MAX_AGE_DAYS old (the hold keeps the bond, not a stale quote). After HOLD_DAYS
    the loss reaches the promote QA as dropped:ibkr_family_collapsed."""
    have = {r.get("isin") for r in rows} | {r.get("conid") for r in rows} | set(also_have)
    prior_since = prior_since or {}
    by_sym: dict[str, list] = defaultdict(list)
    for r in live_rows:
        if r.get("issuer_key") and (r.get("maturity") is None or str(r["maturity"])[:10] > today):
            by_sym[r["issuer_key"]].append(r)
    t = dt.date.fromisoformat(today)
    n = 0
    for sym, prev in sorted(by_sym.items()):
        st = stats.get(sym)
        if not st or st.get("giant") or len(prev) < 2 or (st.get("rows") or 0) >= FAMILY_KEEP * len(prev):
            continue
        since = min([str((r.get("held") or {}).get("since") or st.get("fetched") or today) for r in prev]
                    + ([str(prior_since[sym])] if prior_since.get(sym) else []))[:10]
        try:
            if (t - dt.date.fromisoformat(since)).days > HOLD_DAYS:
                continue
        except ValueError:
            continue
        k = 0
        for r in prev:
            if (r.get("isin") and r["isin"] in have) or (r.get("conid") and r["conid"] in have) \
                    or (cks_ok is not None and r.get("ck") not in cks_ok):
                continue
            h = dict(r, held={"family": sym, "had": len(prev), "got": st.get("rows") or 0, "since": since})
            try:
                if h.get("price") and (t - dt.date.fromisoformat(str(h["price"].get("date"))[:10])).days > TV_PX_MAX_AGE_DAYS:
                    h["price"] = None
            except (TypeError, ValueError):
                h["price"] = None
            rows.append(h)
            have |= {r.get("isin"), r.get("conid")}
            k += 1
        if k:
            log.info("export: family %s answered %s of %d live lines (fetched %s, collapse since %s) -> %d promoted "
                     "rows held", sym, st.get("rows") or 0, len(prev), st.get("fetched"), since, k)
        n += k
    return n


def held_since(path: Path | None = None) -> dict[str, str]:
    """family -> the earliest held.since in an ibkr.json (the staged file an export replaces)."""
    out: dict[str, str] = {}
    for r in (read_json(path or OUT, {}) or {}).get("rows", []):
        h = r.get("held") or {}
        if h.get("family") and h.get("since"):
            out[h["family"]] = min(out.get(h["family"], h["since"]), h["since"])
    return out


def live_owners(path: Path | None = None) -> dict[str, str]:
    """issuer_key -> ck in the live (promoted) ibkr.json, so a re-export never moves a family between lines."""
    d = read_json(path or (SRC_DIR / "ibkr.json"), {}) or {}
    out: dict[str, str] = {}
    for r in d.get("rows", []):
        if r.get("issuer_key") and r.get("ck"):
            out.setdefault(r["issuer_key"], r["ck"])
    return out


def entity_tag(ev: "Evidence | None", isin: str | None, cusip: str | None) -> str | None:
    """'known' = the line's ISIN or CUSIP-6 is already tied to the company (equity CUSIP, Cockpit bonds,
    other sources); 'other' = a CUSIP entity not seen for it yet (subsidiary, brokered CD, structured-note
    vehicle -> cross-confirm); None = no CUSIP and unknown ISIN (Eurobond, local line)."""
    if ev is None:
        return None
    if isin and (isin in ev.known_isins or isin in ev.other_isins):
        return "known"
    c6 = cusip6(isin, cusip)
    if c6:
        return "known" if (c6 == ev.equity_c6 or c6 in ev.known_c6) else "other"
    return None


def master_owners(path: Path | None = None) -> dict[str, str]:
    """ISIN -> company of the live bond master (where the Cockpit shows that bond today)."""
    d = read_json(path or MASTER, {}) or {}
    out: dict[str, str] = {}
    for ck, c in (d.get("companies") or {}).items():
        for key, b in (c.get("bonds") or {}).items():
            isin = (b or {}).get("isin") or (key if re.match(r"^[A-Z]{2}[A-Z0-9]{9}\d$", key or "") else None)
            if isin:
                out.setdefault(isin, ck)
            for alt in (b or {}).get("alt") or ():     # twins the master already merged into this bond: 1928.HK's
                if isinstance(alt, str) and re.match(r"^[A-Z]{2}[A-Z0-9]{9}\d$", alt):   # Reg S USG7801RAD10
                    out.setdefault(alt, ck)
    return out


def hold_twins(rows: list[dict], mown: dict) -> int:
    """A 144A/Reg S twin link makes bond_master merge two bonds. When the live master already shows BOTH
    ISINs as separate bonds, that merge is a review call (it re-keys or moves a live bond: ALV.DE perps,
    1928.HK -> LVS on 10-15), so the link is kept as twin_held instead of twin."""
    n = 0
    for r in rows:
        t = r.get("twin")
        if t and r.get("isin") in mown and t in mown:
            r["twin_held"] = r.pop("twin")
            n += 1
    return n


def export_rows(store: Store, uni_rows: dict, prices: dict, today: str, evidence: dict | None = None,
                tvp: dict | None = None, prefer: dict | None = None, sticky: dict | None = None,
                unclaim: dict | None = None, mown: dict | None = None) -> tuple[list, dict]:
    """mown (ISIN -> company in the live master): IBKR is the last-ranked source, so it never re-files a
    bond the Cockpit already places - such a row carries ck = that company (ck_ib = the IB family's owner),
    and a family claimed by several lines is owned by the line already holding most of its bonds."""
    rows, stats = [], {}
    evidence = evidence or {}
    tvp = tvp or {}
    prefer = prefer or {}
    mown = mown or {}
    for sym, cks in sorted(claimants(store, uni_rows, prefer, sticky, unclaim).items()):
        meta = store.families.get(sym, {})
        lines = store.load_lines(sym) or []
        if len(cks) > 1 and sym not in prefer and mown:
            cnt = Counter(mown.get(ln[L_ISIN]) for ln in lines if ln[L_ISIN])
            best = max(cks, key=lambda c: cnt.get(c, 0))
            if cnt.get(best):
                cks = [best] + [c for c in cks if c != best]
        giant = (meta.get("n_lines") or 0) > GIANT_LINES
        flags = family_flags(lines)
        n_struct = 0
        n_rows = 0
        for ln in lines:
            p = parse_desc(ln[L_DESC])
            if not is_live(p, today):
                continue
            if giant and structured_line(ln):
                n_struct += 1
                continue
            f = flags.get(ln[L_CONID], {"flags": [], "twin": None})
            pr = prices.get(str(ln[L_CONID]))
            price = None
            if pr and pr.get("px") is not None:
                price = {"px": pr["px"], "ytw": pr.get("ytw"), "date": pr.get("date"), "src": "ibkr",
                         "side": "bid", "priced_at": pr.get("priced_at")}
                if pr.get("ytw_calc"):
                    price["ytw_calc"] = True
                if pr.get("via"):
                    price["via_conid"] = pr["via"]
            tp = tvp.get(ln[L_ISIN]) if ln[L_ISIN] else None
            if tp and (price is None or (tp.get("date") or "") >= (price.get("date") or "")):
                price = {"px": tp["px"], "ytw": tp.get("ytw"), "date": tp.get("date"), "src": "tv", "side": "last",
                         "venue": tp.get("venue")}
            row = {"isin": ln[L_ISIN], "cusip": cusip_of(ln[L_ISIN], ln[L_CUSIP]), "conid": ln[L_CONID],
                   "issuer_key": sym, "ck": cks[0], "coupon": p.get("coupon"), "maturity": p.get("maturity"),
                   "ccy": ln[L_CCY], "amount": None,
                   "type": p.get("kind"), "flags": f["flags"], "desc": ln[L_DESC], "price": price}
            row["entity"] = entity_tag(evidence.get(cks[0]), ln[L_ISIN], ln[L_CUSIP])
            placed = mown.get(ln[L_ISIN]) if ln[L_ISIN] else None
            if placed:
                # 2026-10-16: a bond the live master already places is confirmed for that company. Without this the
                # tag fell back to 'other' for note vehicles never seen in the evidence (Corebridge Global Funding
                # 00138E under CRBG) and the merge dropped 8 bonds the Cockpit showed - the gate held the whole file.
                row["entity"] = "known"
            if placed and placed != cks[0]:
                row["ck"], row["ck_ib"] = placed, cks[0]
            if f["twin"]:
                row["twin"] = f["twin"]
            if len(cks) > 1:
                row["cks"] = cks
            rows.append(row)
            n_rows += 1
        stats[sym] = {"cks": cks, "lines": meta.get("n_lines"), "live": meta.get("n_live"), "rows": n_rows,
                      "dropped_structured": n_struct, "ccy_unknown": meta.get("ccy_unknown"),
                      "giant": giant, "fetched": meta.get("fetched"), "complete": meta.get("complete")}
    return rows, stats


def price_twins(rows: list[dict], prices: dict) -> None:
    """Copy a priced line's bar to its unpriced 144A/Reg S twin (same bond, two CUSIPs)."""
    by_isin = {r["isin"]: r for r in rows if r.get("isin")}
    for r in rows:
        if r["price"] is None and r.get("twin") in by_isin and by_isin[r["twin"]]["price"]:
            tw = by_isin[r["twin"]]["price"]
            r["price"] = {**tw, "via_conid": by_isin[r["twin"]]["conid"]}


def do_export() -> dict:
    today = today_iso()
    store = Store()
    rot = (read_json(ROTATION, {}) or {}).get("rows", [])
    uni_rows = {r["symbol"]: {"mcap": r.get("mcap") or 0, "region": r.get("region")} for r in rot}
    prices = (read_json(STATE / "prices.json", {}) or {}).get("prices", {})
    tvp = fresh_tv_prices(read_json(STATE / "tv_prices.json", {}) or {}, today)
    try:
        evidence = build_universe(fetch_ids=False).ev
    except Exception as e:  # noqa: BLE001
        log.warning("export: evidence unavailable (%s); entity tags left null", e)
        evidence = {}
    mown = master_owners()
    all_rows, stats = export_rows(store, uni_rows, prices, today, evidence, tvp, live_owners(), live_claims(),
                                  read_json(STATE / "unclaim.json", {}) or {}, mown)
    giant_syms = {s for s, st in stats.items() if st["giant"]}
    rows = [r for r in all_rows if r["issuer_key"] not in giant_syms]
    giant_rows = [r for r in all_rows if r["issuer_key"] in giant_syms]
    del all_rows
    n_hold = hold_collapsed(rows, stats, (read_json(SRC_DIR / "ibkr.json", {}) or {}).get("rows", []), today,
                            set(uni_rows), {x for r in giant_rows for x in (r.get("isin"), r.get("conid")) if x},
                            held_since())
    price_twins(rows, prices)
    n_held = hold_twins(rows, mown) + hold_twins(giant_rows, mown)
    us = {ck for ck, r in uni_rows.items() if r["region"] == "United States"}
    ok = {ck: r for ck, r in store.resolve.items() if r.get("status") == "ok"}
    fetched = [m.get("fetched") for m in store.families.values() if m.get("fetched")]
    meta = {
        "source": "ibkr", "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "as_of": max(fetched) if fetched else today, "n": len(rows),
        "n_issuers": len(stats), "n_companies": len(ok),
        "n_companies_us": sum(1 for ck in ok if ck in us), "n_companies_nonus": sum(1 for ck in ok if ck not in us),
        "n_priced": sum(1 for r in rows if r["price"]),
        "n_ck_from_master": sum(1 for r in rows if r.get("ck_ib")), "n_twin_held": n_held, "n_held": n_hold,
        "n_priced_tv": sum(1 for r in rows if r["price"] and r["price"].get("src") == "tv"),
        "n_priced_ibkr": sum(1 for r in rows if r["price"] and r["price"].get("src") == "ibkr"),
        "n_giant_rows": len(giant_rows), "giant_issuers": sorted(giant_syms),
        "giants_file": GIANTS_OUT.name,
        "status_counts": dict(Counter(r.get("status") for r in store.resolve.values())),
        "notes": ("IBKR contract details by issuer symbol (Bond, exchange SMART). Live lines only (maturity > "
                  "as_of, perpetuals kept). coupon/maturity/type parsed from the IB description; two-digit years "
                  "read as 20YY. ccy from currency-filtered re-queries (null = no filter matched). amount is never "
                  "available from IB. 144A/RegS from CUSIP vs CINS/XS twins in one family (twin = the other "
                  "ISIN). entity = known (ISIN/CUSIP-6 already tied to the company) | other (unseen CUSIP "
                  "entity: subsidiary, brokered CD or note vehicle - cross-confirm) | null (no CUSIP). Giant bank families: zero-coupon lines without CUSIP dropped as structured notes "
                  "(counts in issuer_stats); families with > 5,000 IB lines (bank structured-note shelves) are "
                  "written to ibkr_giants.json (same row contract, unpriced) and left out of this file. Giant shelves are "
                  "never re-requested whole (static snapshot of 2026-10-14). price: src tv = TradingView close/yield of "
                  "the same ISIN on any venue (listing with the newest bar, <= 30 days old; side last, venue); src ibkr "
                  "= last IB historical daily BID bar, ytw computed from price/coupon/maturity (ytw_calc, street "
                  "convention, annual for EUR/CHF/Nordic, else semi-annual; none for floaters/perpetuals); twins share "
                  "one price (via_conid). ck: a bond the live bond master already places keeps that company (ck_ib = the IB "
                  "family owner); twin_held = a 144A/Reg S link not asserted because the master shows both ISINs "
                  "separately. Staged file: bond_promote.py gates it into data/bond_sources/."),
        "licence": ("Interactive Brokers API data for the account holder's own use; identifiers and descriptions "
                    "from IB contract details, prices from non-billed historical daily bars. No redistribution "
                    "of raw IB data beyond the owner's dashboard."),
        "issuer_stats": stats,
    }
    gmeta = {k: meta[k] for k in ("source", "generated", "as_of", "licence")}
    gmeta.update(subset="giant_families", n=len(giant_rows), n_issuers=len(giant_syms),
                 notes="Live lines of IB issuer families with > 5,000 lines (mostly bank structured notes; "
                       "zero-coupon no-CUSIP lines already dropped). Cross-confirm against FIRDS/TV before use.",
                 issuer_stats={s: stats[s] for s in sorted(giant_syms)})
    with staged_write_lock():                    # ibkr.json + ibkr_giants.json promote as one unit
        atomic_write_json(OUT, {"meta": meta, "rows": rows})
        atomic_write_json(GIANTS_OUT, {"meta": gmeta, "rows": giant_rows})
    imap = {}
    for ck, r in sorted(ok.items()):
        e = {"ib_symbol": r["syms"][0], "method": r.get("method"), "evidence": r.get("evidence"),
             "verified": r.get("checked")}
        if len(r["syms"]) > 1:
            e["also"] = r["syms"][1:]
        imap[ck] = e
    atomic_write_json(MAP_OUT, imap, indent=0)
    log.info("export: %d rows (+%d giant-family rows in %s), %d issuers, %d companies (%d US / %d non-US), "
             "%d priced", len(rows), len(giant_rows), GIANTS_OUT.name, len(stats), len(ok), meta["n_companies_us"],
             meta["n_companies_nonus"], meta["n_priced"])
    return meta


# ----------------------------------------------------------------------------- pricing
def _add_months(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m, min(d.day, last))


def coupon_freq(ccy: str | None, isin: str | None) -> int:
    if ccy in ANNUAL_CCY:
        return 1
    if not ccy and isin and (isin[:2] in EUROZONE or isin[:2] in ("CH", "SE", "NO", "DK")):
        return 1
    return 2


def bond_ytm(px, coupon, maturity, asof, freq: int = 2) -> float | None:
    """Yield to maturity in % (compounded `freq` times a year) from a CLEAN price per 100: coupon dates
    stepped back from maturity, accrued interest on actual days in the period. None when it cannot be
    computed sensibly (floater/perpetual = no coupon or maturity, < 1 week to maturity, no root)."""
    try:
        px, coupon = float(px), float(coupon)
        mat, a = dt.date.fromisoformat(str(maturity)[:10]), dt.date.fromisoformat(str(asof)[:10])
    except (TypeError, ValueError):
        return None
    if px <= 0 or coupon < 0 or px != px or (mat - a).days < 7:
        return None
    step = 12 // freq
    dates = [mat]
    k = 1
    while dates[-1] > a:
        dates.append(_add_months(mat, -step * k))
        k += 1
    prev_cpn, nxt = dates[-1], dates[-2]
    n = len(dates) - 1                                  # coupons still to be paid
    frac = (nxt - a).days / max(1, (nxt - prev_cpn).days)
    cpn = coupon / freq
    dirty = px + cpn * (1 - frac)

    def pv(y):
        r = 1 + y / freq
        return sum(cpn / r ** (frac + i) for i in range(n)) + 100 / r ** (frac + n - 1)
    lo, hi = -0.5, 3.0
    if not (pv(hi) <= dirty <= pv(lo)):
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if pv(mid) > dirty:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2 * 100, 4)


def tv_prices(isins: list[str], post=None, batch: int = TV_BATCH) -> dict[str, dict]:
    """ISIN -> TradingView's best listing of that bond on any venue: {px, ytw, date, venue}. bond/scan with
    an isin in_range filter, `batch` ISINs per call; the listing with the newest bar wins (then one with a
    yield, then VENUE_PREF order). Free, no IBKR request."""
    if post is None:
        sys.path.insert(0, str(HERE))
        import tv_bonds  # noqa: E402
        post = lambda payload: tv_bonds.post(tv_bonds.BOND_URL, payload)  # noqa: E731
    out: dict[str, dict] = {}
    rank = {v: i for i, v in enumerate(VENUE_PREF)}
    uniq = sorted(set(i for i in isins if i))
    cols = ["isin", "close", "yield_to_worst", "yield_to_maturity", "time", "exchange"]
    for i in range(0, len(uniq), batch):
        chunk = uniq[i:i + batch]
        try:
            pl = post({"columns": cols, "filter": [{"left": "isin", "operation": "in_range", "right": chunk}],
                       "range": [0, 20 * batch]})
        except Exception as e:  # noqa: BLE001
            log.warning("TV price batch %d failed: %s", i, e)
            continue
        data = pl.get("data", [])
        if (pl.get("totalCount") or 0) > len(data):
            log.warning("TV price batch %d truncated: %s of %s listings", i, len(data), pl.get("totalCount"))
        for d in data:
            isin, close, ytw, ytm, t, venue = (list(d["d"]) + [None] * 6)[:6]
            if not isin or not isinstance(close, (int, float)) or not (0 < close < 1000):
                continue
            y = ytw if isinstance(ytw, (int, float)) else (ytm if isinstance(ytm, (int, float)) else None)
            date = dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat() if isinstance(t, (int, float)) \
                and t > 0 else None
            cand = {"px": round(float(close), 4), "ytw": None if y is None or y != y else round(float(y), 4),
                    "date": date, "venue": venue}
            key = (cand["date"] or "", cand["ytw"] is not None, -rank.get(venue, 99))
            old = out.get(isin)
            if old is None or key > (old["date"] or "", old["ytw"] is not None, -rank.get(old.get("venue"), 99)):
                out[isin] = cand
        time.sleep(0.2)
    return out


def fresh_tv_prices(cache: dict, today: str, max_age: int = TV_PX_MAX_AGE_DAYS) -> dict[str, dict]:
    """TV prices whose bar is at most max_age days old (older bars leave the bond to IBKR HMDS)."""
    t = dt.date.fromisoformat(today)
    out = {}
    for isin, p in (cache.get("prices") or {}).items():
        try:
            if p.get("date") and (t - dt.date.fromisoformat(p["date"])).days <= max_age:
                out[isin] = p
        except ValueError:
            continue
    return out


def tv_has_isins(isins: list[str], post=None) -> set:
    """ISINs TradingView's bond scanner already prices (any venue, close not null)."""
    if post is None:
        sys.path.insert(0, str(HERE))
        import tv_bonds  # noqa: E402
        post = lambda payload: tv_bonds.post(tv_bonds.BOND_URL, payload)  # noqa: E731
    have = set()
    uniq = sorted(set(i for i in isins if i))
    for i in range(0, len(uniq), 400):
        chunk = uniq[i:i + 400]
        try:
            pl = post({"columns": ["isin", "close"],
                       "filter": [{"left": "isin", "operation": "in_range", "right": chunk}],
                       "range": [0, 4000]})
        except Exception as e:  # noqa: BLE001
            log.warning("TV isin check batch %d failed: %s (treated as TV-lacking)", i, e)
            continue
        for d in pl.get("data", []):
            if d["d"][1] is not None:
                have.add(d["d"][0])
        time.sleep(0.2)
    return have


def select_for_pricing(rows: list[dict], prices: dict, tv_has: set, mcap: dict, cap: int, per_company: int,
                       today: str, refresh_days: int = 7, size: dict | None = None) -> list[dict]:
    """One line per bond (twins share a price), only bonds TV lacks, due when never priced or older
    than refresh_days-1 days. Per company: never-priced first, then the biggest bonds (size = ISIN ->
    amount USD from FIRDS), then newest listings (highest conId); companies by mcap, per_company each in
    the first pass, then further passes until cap."""
    size = size or {}
    groups: dict[tuple, list] = defaultdict(list)
    for r in rows:
        key = (r["issuer_key"], r.get("coupon"), r.get("type"), r.get("maturity"), r.get("ccy"))
        groups[key].append(r)
    by_ck: dict[str, list] = defaultdict(list)
    t = dt.date.fromisoformat(today)
    for key, g in groups.items():
        if any(r.get("isin") in tv_has for r in g):
            continue
        rep = sorted(g, key=lambda r: (not (r.get("cusip") and not is_cins(r.get("isin"))), -r["conid"]))[0]
        last, nodata = None, 0
        for r in g:
            pr = prices.get(str(r["conid"]))
            if pr and pr.get("priced_at"):
                d = dt.date.fromisoformat(pr["priced_at"][:10])
                last = d if last is None or d > last else last
                nodata = max(nodata, pr.get("nodata_n") or 0)
        every = 28 if nodata >= 2 else refresh_days           # repeated no-data: monthly retry
        if last is not None and (t - last).days < max(1, every - 1):
            continue
        amt = max((size.get(r.get("isin")) or 0) for r in g)
        by_ck[rep["ck"]].append((last is not None, -amt, -rep["conid"], rep))
    for ck in by_ck:
        by_ck[ck].sort(key=lambda x: (x[0], x[1], x[2]))
    order = sorted(by_ck, key=lambda c: -(mcap.get(c) or 0))
    picked: list[dict] = []
    idx = {ck: 0 for ck in order}
    take = per_company
    while len(picked) < cap and order:
        progressed = False
        for ck in order:
            lst = by_ck[ck]
            n = 0
            while idx[ck] < len(lst) and n < take and len(picked) < cap:
                picked.append(lst[idx[ck]][-1])
                idx[ck] += 1
                n += 1
                progressed = True
            if len(picked) >= cap:
                break
        if not progressed:
            break
        take = per_company
    return picked


async def price_pass(client, picked: list[dict], prices: dict, stop: StopFlag, save_every: int = 200,
                     guard: "GatewayGuard | None" = None, smoke: int = 3) -> dict:
    """ONE historical request per bond (BID daily bars); the yield is computed, not requested.
    The first `smoke` bonds go alone: if none of them gets an answer from HMDS the pass stops."""
    stats: Counter = Counter()
    lat: list[float] = []
    t0 = time.time()
    path = STATE / "prices.json"

    backoff = {"seen": 0, "until": 0.0}

    async def one(r):
        if stop.check():
            return
        if client.pacing_hits > backoff["seen"]:
            backoff["seen"] = client.pacing_hits
            backoff["until"] = time.time() + 60
            client.rate = max(0.5, client.rate / 2)
            log.warning("pacing violation #%d: pausing 60 s, rate now %.2f/s", client.pacing_hits, client.rate)
        if time.time() < backoff["until"]:
            await asyncio.sleep(backoff["until"] - time.time())
        bid, s1, e1 = await client.bars(r["conid"], HMDS_WHAT)
        lat.append(s1)
        prev = prices.get(str(r["conid"])) or {}
        rec = {"priced_at": now_sgt().isoformat(timespec="seconds"), "isin": r.get("isin")}
        if e1 == "guard tripped":
            return
        if bid and bid[-1][1] == bid[-1][1] and bid[-1][1] > 0:
            d, px = bid[-1]
            rec.update(px=round(px, 4), date=d[:10], status="ok", n_bars=len(bid))
            y = None
            if r.get("type") in ("fixed", "zero") and r.get("maturity") and r.get("coupon") is not None:
                y = bond_ytm(px, r.get("coupon"), r.get("maturity"), d[:10], coupon_freq(r.get("ccy"), r.get("isin")))
            rec["ytw"] = y
            rec["ytw_calc"] = True
            stats["ok"] += 1
        elif e1 == "timeout":                       # HMDS slow, not "no data": retried next run
            stats["timeout"] += 1
            prices[str(r["conid"])] = {**prev, "last_timeout": rec["priced_at"]}
            if guard is not None:
                await guard.drain(f"bars {r['conid']} timed out")
            return
        else:
            code = client.last_err.get(r["conid"], (None, ""))
            rec.update(px=None, status="no_data", err=(e1 or (str(code[0]) if code[0] else ""))[:60],
                       nodata_n=(prev.get("nodata_n") or 0) + 1)
            if prev.get("px") is not None:            # keep the last good bar visible
                rec.update(px=prev["px"], ytw=prev.get("ytw"), date=prev.get("date"), status="stale")
            stats["no_data"] += 1
        prices[str(r["conid"])] = rec

    async def chunked():
        done = 0
        sem = asyncio.Semaphore(client.max_in_flight)

        async def guarded(r):
            async with sem:
                await one(r)
        head = picked[:smoke]
        if head:                                         # HMDS smoke test before the batch
            await asyncio.gather(*(guarded(r) for r in head))
            done += len(head)
            if stats["timeout"] >= len(head) and len(head) >= 3:
                stop.reason = stop.reason or f"HMDS smoke test: {len(head)} of {len(head)} timed out"
                log.warning("pricing stopped: %s", stop.reason)
        rest = picked[len(head):]
        for i in range(0, len(rest), save_every):
            if stop.check():
                break
            await asyncio.gather(*(guarded(r) for r in rest[i:i + save_every]))
            done += len(rest[i:i + save_every])
            atomic_write_json(path, {"updated": now_sgt().isoformat(timespec="seconds"), "prices": prices})
            el = time.time() - t0
            write_progress({"phase": "price", "done": done, "total": len(picked), "stats": dict(stats),
                            "bonds_per_s": round(done / max(el, 1e-6), 2), "requests": client.n_requests,
                            "errors": dict(client.errors)})
            log.info("price %d/%d %s %.2f bonds/s", done, len(picked), dict(stats), done / max(el, 1e-6))
    await chunked()
    atomic_write_json(path, {"updated": now_sgt().isoformat(timespec="seconds"), "prices": prices})
    lat.sort()
    el = time.time() - t0
    pacing = {"at": now_sgt().isoformat(timespec="seconds"), "bonds": sum(stats.values()), "secs": round(el, 1),
              "bonds_per_s": round(sum(stats.values()) / max(el, 1e-6), 3), "requests": client.n_requests,
              "lat_median": lat[len(lat) // 2] if lat else None, "lat_p90": lat[int(len(lat) * .9)] if lat else None,
              "errors": dict(client.errors), "rate": client.rate, "in_flight_cap": client.max_in_flight,
              "stats": dict(stats)}
    hist = read_json(STATE / "pacing.json", []) or []
    atomic_write_json(STATE / "pacing.json", (hist + [pacing])[-30:], indent=1)
    return pacing


# ----------------------------------------------------------------------------- CLI
def setup_logging(mode: str, verbose: bool = False) -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"ibkr_bonds_{today_iso()}_{mode}.log"
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S")
    log.setLevel(logging.DEBUG if verbose else logging.INFO)
    fh = logging.FileHandler(path)
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    log.handlers[:] = [fh, sh]
    logging.getLogger("ib_async").setLevel(logging.CRITICAL)     # errors are counted by IBClient instead
    return path


def plan_crawl(uni: Universe, store: Store, cks: list[str], retry: set, industries: dict,
               reverify_days: int = REVERIFY_DAYS) -> dict:
    """Dry run: what the crawl would do for each company, without touching the Gateway."""
    cr = Crawler(None, store, uni, StopFlag(None), today_iso(), industries=industries)
    plan: Counter = Counter()
    nonus_new: list[str] = []
    for ck in cks:
        ev, prev = uni.ev[ck], store.resolve.get(ck)
        region = "us" if uni.is_us(ck) else "nonus"
        if cr.bank_suspect(ck):
            kind = "bank_snapshot" if prev and prev.get("status") == "ok" else "bank_skip"
        elif prev and cr._age_days(prev.get("checked")) <= reverify_days and prev.get("seed_hash") == ev.seed_hash() \
                and prev.get("status") not in ("deferred", "error") and prev.get("status") not in retry \
                and not cr.collapsed(ck, prev):
            kind = "reuse_" + str(prev.get("status"))
        elif not uni.ticker_path(ck) and not ev.seeds:
            kind = "no_seed"
        else:
            kind = "query_" + (str(prev.get("status")) if prev else "new")
            if region == "nonus" and (not prev or prev.get("status") in ("no_seed", "no_family")):
                nonus_new.append(ck)
        plan[f"{region}:{kind}"] += 1
    return {"companies": len(cks), "plan": dict(sorted(plan.items())), "nonus_newly_seeded": len(nonus_new),
            "nonus_newly_seeded_sample": nonus_new[:15]}


def select_companies(args, uni: Universe, store: Store) -> list[str]:
    cks = uni.order(args.scope)
    if args.only:
        cks = [c for c in args.only.split(",") if c in uni.rows]
    if args.retry:                                   # only companies whose last status is in the list
        want = set(args.retry.split(","))
        cks = [c for c in cks if (store.resolve.get(c) or {}).get("status") in want]
    if args.limit:
        cks = cks[:args.limit]
    return cks


async def _connect_guarded(client: "IBClient", guard: GatewayGuard) -> bool:
    client.guard = guard
    try:
        await client.connect()
    except GatewayDistress as e:
        guard.trip(str(e))
        return False
    await asyncio.sleep(2)
    if not await guard.check():
        return False
    return True


def week_start(day: str) -> str:
    """The Saturday that opens day's crawl week (the crawl runs Sat 12:30 SGT; its retry slots run to Sunday 16:00)."""
    d = dt.date.fromisoformat(day[:10])
    return (d - dt.timedelta(days=(d.weekday() - 5) % 7)).isoformat()


def crawl_done_this_week(today: str) -> str | None:
    """The day of a full crawl that completed in today's crawl week (STATE/crawl_ok.json), else None."""
    day = str((read_json(STATE / CRAWL_OK_F, {}) or {}).get("date") or "")[:10]
    return day if day and day >= week_start(today) else None


def full_crawl(args, ran: bool, stop_reason, tripped) -> bool:
    """A crawl that counts for the week: it ran to the end (no stop, no guard trip) over every company and status."""
    return bool(ran and not stop_reason and not tripped and getattr(args, "scope", None) == "all"
                and not getattr(args, "retry", None) and not getattr(args, "only", None)
                and not getattr(args, "limit", 0))


async def cmd_crawl(args) -> int:
    if args.dry_run:
        uni = build_universe(fetch_ids=False)
        store = Store()
        cks = select_companies(args, uni, store)
        plan = plan_crawl(uni, store, cks, set((args.retry or "").split(",")) - {""}, load_industries())
        log.info("dry run: %s", json.dumps(plan))
        print(json.dumps(plan, indent=1))
        return 0
    done = crawl_done_this_week(today_iso()) if getattr(args, "once_a_week", False) else None
    if done:                        # S1 retry slots (Sat 16:00 / 18:30, Sun 12:30 / 16:00): no Gateway probe at all
        log.info("not starting: a full crawl completed this week (%s); retry slot skipped", done)
        return 0
    why = preflight(force=args.force)
    if why:
        log.info("not starting: %s", why)
        return 0
    stop = StopFlag(parse_stop_at(args.stop_at))
    uni = build_universe()
    store = Store()
    cks = select_companies(args, uni, store)
    client = IBClient(max_in_flight=args.in_flight)
    guard = GatewayGuard(client, stop, mode="crawl", max_consec=MAX_CONSEC_TIMEOUTS)
    crawler = Crawler(client, store, uni, stop, today_iso(), family_max_age=args.max_age,
                      retry=tuple(x for x in (args.retry or "").split(",") if x), guard=guard,
                      industries=load_industries())
    log.info("crawl scope=%s retry=%s companies=%d (US %d) stop_at=%s in_flight=%d giants=%d", args.scope,
             args.retry, len(cks), sum(1 for c in cks if uni.is_us(c)), stop.stop_at, args.in_flight,
             len(crawler.giants))
    t0 = time.time()
    mon, ran = None, False
    try:
        if await _connect_guarded(client, guard):
            mon = asyncio.ensure_future(guard.monitor())
            await crawler.run(cks, workers=args.in_flight)
            if not args.no_giants and not stop.check():
                await crawler.run_giants()
            ran = True
    finally:
        if mon:
            mon.cancel()
        client.disconnect()
        store.compact()
    log.info("crawl done in %.0fs: requests=%d peak_in_flight=%d errors=%s stats=%s stop=%s heartbeats=%d",
             time.time() - t0, client.n_requests, client.peak, dict(client.errors), dict(crawler.stats),
             stop.reason, guard.beats)
    write_progress({"phase": "crawl_done", "stats": dict(crawler.stats), "requests": client.n_requests,
                    "stop": stop.reason, "secs": round(time.time() - t0), "guard": guard.tripped,
                    "peak_in_flight": client.peak})
    do_export()
    if full_crawl(args, ran, stop.reason, guard.tripped):
        atomic_write_json(STATE / CRAWL_OK_F, {"date": today_iso(), "at": now_sgt().isoformat(timespec="seconds"),
                                               "secs": round(time.time() - t0), "requests": client.n_requests,
                                               "stats": dict(crawler.stats)})
    return 3 if guard.tripped else 0


def refresh_tv_prices(rows: list[dict], today: str, post=None) -> dict[str, dict]:
    """One TradingView pull per day for every ISIN in the IB rows (cached in tv_prices.json)."""
    path = STATE / "tv_prices.json"
    cache = read_json(path, {}) or {}
    isins = sorted({r["isin"] for r in rows if r.get("isin")})
    if cache.get("date") == today and cache.get("n_checked", 0) >= len(isins):
        return fresh_tv_prices(cache, today)
    t0 = time.time()
    px = tv_prices(isins, post=post)
    atomic_write_json(path, {"date": today, "n_checked": len(isins), "n": len(px),
                             "secs": round(time.time() - t0, 1), "prices": px})
    log.info("TradingView prices: %d of %d IB ISINs in %.0fs", len(px), len(isins), time.time() - t0)
    return fresh_tv_prices({"prices": px}, today)


async def cmd_price(args) -> int:
    why = preflight(force=args.force)
    if why:
        log.info("not starting: %s", why)
        return 0
    stop = StopFlag(parse_stop_at(args.stop_at))
    today = today_iso()
    do_export()                                                  # rows from the latest checkpoints
    rows = (read_json(OUT, {}) or {}).get("rows", [])
    tvp = refresh_tv_prices(rows, today)                         # step 1: TradingView, free and fast
    do_export()                                                  # TV prices land before any IB request
    rot = (read_json(ROTATION, {}) or {}).get("rows", [])
    mcap = {r["symbol"]: r.get("mcap") or 0 for r in rot}
    tv_has = set(tvp)
    prices = (read_json(STATE / "prices.json", {}) or {}).get("prices", {})
    picked = select_for_pricing(rows, prices, tv_has, mcap, args.cap, args.per_company, today, size=source_sizes())
    log.info("pricing: %d rows, %d priced by TradingView, %d picked for IBKR HMDS (cap %d, per company %d)",
             len(rows), sum(1 for r in rows if r.get("isin") in tv_has), len(picked), args.cap, args.per_company)
    if not picked or args.tv_only:
        return 0
    client = IBClient(max_in_flight=args.in_flight)
    guard = GatewayGuard(client, stop, mode="price", max_consec=MAX_CONSEC_TIMEOUTS_PRICE)
    pacing, mon = None, None
    try:
        if await _connect_guarded(client, guard):
            mon = asyncio.ensure_future(guard.monitor())
            pacing = await price_pass(client, picked, prices, stop, guard=guard)
    finally:
        if mon:
            mon.cancel()
        client.disconnect()
    log.info("pricing done: %s stop=%s", pacing, stop.reason)
    do_export()
    return 3 if guard.tripped else 0


def cmd_status() -> None:
    store = Store()
    st = Counter(r.get("status") for r in store.resolve.values())
    fams = store.families
    print(json.dumps({"companies": dict(st), "families": len(fams),
                      "complete": sum(1 for m in fams.values() if m.get("complete")),
                      "live_kept": sum(m.get("n_kept", 0) for m in fams.values()),
                      "giants": sorted(s for s, m in fams.items() if m.get("giant")),
                      "progress": read_json(STATE / "progress.json", {})}, indent=1, default=str))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    c = sub.add_parser("crawl")
    c.add_argument("--scope", choices=["us", "nonus", "all"], default="all")
    c.add_argument("--only", help="comma list of Cockpit symbols")
    c.add_argument("--limit", type=int, default=0)
    c.add_argument("--stop-at", default="22:45")
    c.add_argument("--max-age", type=int, default=FAMILY_MAX_AGE_DAYS, help="refetch families fetched N or more days ago (0 = always)")
    c.add_argument("--no-giants", action="store_true")
    c.add_argument("--in-flight", type=int, default=6,
                   help="requests in flight (<= 10; 6 leaves 4 for a concurrent price run)")
    c.add_argument("--retry", help="comma list of statuses to re-check now (e.g. unverified), others skipped")
    c.add_argument("--dry-run", action="store_true", help="print what would be queried; no Gateway")
    c.add_argument("--force", action="store_true", help="ignore a recent guard trip (manual runs only)")
    c.add_argument("--once-a-week", action="store_true",
                   help="skip when a full crawl already completed since this week's Saturday (the retry slots)")
    c.add_argument("-v", action="store_true")
    p = sub.add_parser("price")
    p.add_argument("--cap", type=int, default=4000)
    p.add_argument("--per-company", type=int, default=10)
    p.add_argument("--in-flight", type=int, default=4, help="historical requests in flight (<= 10; crawl uses 6)")
    p.add_argument("--stop-at", default="22:45")
    p.add_argument("--tv-only", action="store_true", help="TradingView step only, no IBKR request")
    p.add_argument("--force", action="store_true", help="ignore a recent guard trip (manual runs only)")
    p.add_argument("-v", action="store_true")
    sub.add_parser("export")
    sub.add_parser("status")
    args = ap.parse_args(argv)
    if getattr(args, "in_flight", 1) > MAX_IN_FLIGHT:
        ap.error(f"--in-flight is capped at {MAX_IN_FLIGHT}")
    if args.mode == "status":
        cmd_status()
        return 0
    lp = setup_logging(args.mode, getattr(args, "v", False))
    log.info("ibkr_bonds %s (log %s)", args.mode, lp.name)
    if args.mode == "export":
        do_export()
        return 0
    return asyncio.run(cmd_crawl(args) if args.mode == "crawl" else cmd_price(args))


if __name__ == "__main__":
    sys.exit(main())
