"""bond_master.py - every bond of every Cockpit company, merged from all bond sources (bond-coverage lane B4).

Reads (each optional; a missing or unreadable file is skipped and reported in meta.sources):
  web/data/bonds.json + issuers.json            TradingView families (FINRA/TRACE + European venues), ck via issuers
  data/bond_sources/firds.json                  ESMA/FCA FIRDS register (ck via LEI group)            -> "firds"
  data/bond_sources/{taiwan,india,china,hongkong,japan,singapore}.json   official registries         -> "tpex",
                                                "bondcentral", "sse"/"szse", "hkex", "jpx", "sgx"
  data/bond_sources/ibkr.json (+ ibkr_giants.json, cross-confirmed lines only)  IBKR contract details   -> "ibkr"
Writes data/bond_master.json {meta, companies: {ck: {n, n_priced, sources, name, bonds: {key: bond}}}} and
state/bond_coverage/B4_conflicts.json (ISINs that two sources tie to different Cockpit symbols).

Rules (BOND_COVERAGE_STATE.md, Design):
  key        ISIN; else CUSIP; else the exchange's local code; else IB conid. Lines sharing an ISIN/CUSIP are one bond;
             IB's 144A/Reg S twins (row.twin) are one bond; inside one company, lines with the same coupon + maturity +
             currency are one bond when a line is flagged 144A/RegS or the group mixes a CUSIP ISIN with a CINS/XS one.
  terms      FIRDS/registry (official) > TradingView > IBKR (parsed from the IB description).
  price      TradingView > IBKR (last historical daily bar, with its date) > none (unpriced).
  company    TV family join > registry issuer code > IBKR issuer family, as before FIRDS (the first that is a Cockpit
             symbol: a conflict never drops a bond to no company). FIRDS's LEI group (firds.json match self > direct >
             ultimate > desc > family) re-files such a bond only onto a LISTED CHILD of that company (row.child_of:
             the issuer left the parent's group as another Cockpit company's subtree); when FIRDS names another line
             of the same company (dup_lines pairs, or the same LEI) the pre-FIRDS line stays; any other disagreement
             keeps the pre-FIRDS company and is logged (conflicts by '<rule>:firds_disagrees'). Bonds only FIRDS
             places take its strongest link (ties: the line holding the company's other bonds, then market cap),
             moved to the company's home line when another line of it holds its bonds. bond.ck_by records the rule.
  triage     IBKR lines count only when cross-confirmed (same bond in TV/FIRDS/registry) if they come from a giant bank
             shelf (ibkr_giants.json), from an IB issuer family with > BIG_FAMILY lines, or when every line's entity is
             "other" (unseen CUSIP issuer: brokered CDs, note vehicles). Dropped for everyone: structured notes (CFI DS/DY,
             'structured' flags), matured bonds, and FIRDS/IBKR bonds whose amount is known and < USD 50M (TradingView
             bonds and exchange/regulator listings are exempt: priced or public; TSMC's TWD 0.7-1.6bn TPEx tranches).
             Hysteresis (12-18): a bond the previous master lists with the same amount and currency stays down to
             LIVE_FLOOR x USD 50M, so an FX move does not take it off the site and put it back the next day. FIRDS
             gap-fill rows (GLEIF ISIN map, no register lists them) count while confirmed within GAP_CONFIRM_MAX_DAYS.
  filed under  a company with no TradingView family whose other line / A+H twin has one (2330.TW -> TSM, GOOGL ->
             GOOG) gets its bonds on that family's row, which its Company view already falls back to. Two lines are one
             company only on identity (same_company): A+H twins, reviewed adr_home.json pairs, the same LEI.
  twins      (bonds tab fix 2026-10-19) after the above, inside one company, bonds with the same coupon, maturity, currency
             and issue amount (all known; perpetuals never) are ONE note listed under several ISINs (144A / Reg S /
             registered exchange): one record is kept (TradingView-priced > IBKR-priced > other), its ISIN stays, the
             others go to `alt` (ISINs) / `alt_ids` (TV symbols, exchange codes, CUSIPs, IB:conids); sources, flags and
             convertible evidence are unioned. Kept apart: groups of more than TWIN_MAX (note shelves), two lines an
             exchange register lists separately (TPEx / NSE tranches), and groups of register-only (FIRDS) lines that look
             like structured issues (zero coupon or < USD 100M) with no US/CA ISIN among them.
  face       an issue amount above MAX_FACE_USD is a register error (ARI 4.625% 2029 "USD 500bn", MS SEK 225tn): the
             TradingView outstanding is used when it is sane, a TradingView FINRA outstanding is trusted as is, else the
             amount is null; flag 'face_suspect', the raw value in face_raw.
  conv       bond.conv = any line says convertible / exchangeable: flag 'conv' (FIRDS CFI DC, IB 'CVT'), CFI DC*, a
             registry type (convertible, exchangeable, ...), or the wording (CONV_RE; bank 'contingent'/'mandatory'
             conversion capital notes excluded).
Usage: bond_master.py [--src DIR] [--out FILE] [--quiet]
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import importlib.util
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "data" / "bond_sources"
OUT = ROOT / "data" / "bond_master.json"
CONFLICTS = ROOT / "state" / "bond_coverage" / "B4_conflicts.json"
WEBDATA = ROOT / "web" / "data"
SP = ROOT.parent / "sp500-dashboard"
FX_FILE = SP / "web" / "data" / "fx.json"
UNIVERSE = SP / "web" / "data" / "rotation.json"
DUP_LINES = SP / "web" / "data" / "dup_lines.json"
EQUITY_IDS = ROOT / "state" / "bond_coverage" / "ibkr_crawl" / "equity_ids.json"

MIN_USD = 50e6            # size floor when the amount is known
LIVE_FLOOR = 0.9          # hysteresis (12-18): a bond the previous master (data/bond_master.json = what the site shows) lists
                          # with this very (amount, currency) stays down to LIVE_FLOOR x MIN_USD; a new bond enters at MIN_USD.
                          # 63 NOK 500M notes (USD 49.99M) left and re-joined the site as NOK moved around 10 per USD.
                          # firds_bonds.EXPORT_FLOOR gives the FIRDS export the same margin.
GAP_CONFIRM_MAX_DAYS = 90 # a FIRDS gap-fill row (src gleif+tv / gleif+ibkr) counts while its last confirmation is at most
                          # this old (gap_confirmed_on); firds_bonds.py re-confirms (TradingView, IBKR crawl, IB definitions)
ADR_HOME_PY = SP / "pipeline" / "adr_home.py"   # reviewed ADR / dual-listing pairs (adr_home.json beside it)
ALIAS_KEEP_ROWS = True    # 'filed under' never takes away a row the site shows (previous master): the Company view finds a
                          # line's other line by market value (sp500-dashboard web/company.js cvSameCompany, within 2% of
                          # mcap), so re-filing 2330.TW under TSM (0.965 apart on 12-18) would leave TSMC's home page with
                          # no bonds. meta.alias_kept_apart lists the rows that consolidate once the page reads pairs.
MAX_COUPON = 25.0         # a coupon outside 0-25% is a placeholder or a structured rate: shown as unknown, flagged
BIG_FAMILY = 300          # IB issuer families with more live lines than this count only cross-confirmed lines
MAX_BONDS = 80            # the pack's per-company cap (export_company_pack.MAX_BONDS)
REGISTRY = {"taiwan": "tpex", "india": "bondcentral", "china": None, "hongkong": "hkex", "japan": "jpx",
            "singapore": "sgx"}          # china: "sse" / "szse" per row
SRC_CODES = ("tv", "ibkr", "firds", "tpex", "bondcentral", "sse", "szse", "hkex", "jpx", "sgx")
OFFICIAL = {"firds", "tpex", "bondcentral", "sse", "szse", "hkex", "jpx", "sgx"}
REGISTRY_CODES = OFFICIAL - {"firds"}     # exchange / regulator listings: public bonds, exempt from the size floor
TERM_RANK = {"firds": 0, "tpex": 1, "bondcentral": 1, "sse": 1, "szse": 1, "hkex": 1, "jpx": 1, "sgx": 1,
             "tv": 2, "ibkr": 3}
CK_TIER = {"tv": 0, "firds": 1, "tpex": 2, "bondcentral": 2, "sse": 2, "szse": 2, "hkex": 2, "jpx": 2, "sgx": 2,
           "ibkr": 3}
CK_TIER_NAME = {0: "tv_family", 1: "lei_group", 2: "registry_code", 3: "ibkr_family"}
MATCH_RANK = {"self": 0, "direct": 1, "ultimate": 2, "desc": 3, "family": 4}   # firds.json row.match (LEI-group link)
# last-resort USD per unit (2026-10 levels) for currencies neither fx.json nor TradingView bond faces cover
FX_FALLBACK = {"USD": 1.0, "ZAR": 0.055, "TRY": 0.024, "ILS": 0.27, "CZK": 0.044, "HUF": 0.0028, "RUB": 0.012,
               "SAR": 0.267, "AED": 0.272, "KWD": 3.27, "QAR": 0.275, "CLP": 0.00105, "COP": 0.00025, "PEN": 0.27,
               "ARS": 0.001, "UAH": 0.024, "KZT": 0.002, "RON": 0.22, "ISK": 0.0073, "NGN": 0.00065, "EGP": 0.02}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
CFI_RE = re.compile(r"^[A-Z]{6}$")
MAX_FACE_USD = 20e9       # one bond above this is a register error, not an issue size (bonds tab fix 2026-10-19)
TWIN_MAX = 4              # strict twins come as 2-4 lines (144A, Reg S, registered exchange); more = a note shelf
STRUCTURED_LIKE_USD = 100e6
CONV_TYPES = {"convertible", "convertible_separable", "exchangeable", "overseas_convertible"}
# convertible / exchangeable wording in register, broker and exchange descriptions ("DL-Conv. Notes", "CVT", "Exch.
# Notes", "Wandelschuldv.", "Guar Convert B2030", "转债"); CONVENIENCE / CONVERGE / CONVERSION / ConvSec / SA DE CV and
# bare "EXCHANGE" (company names) do not match
CONV_RE = re.compile(r"\bCVT\b|\bCONV(?:\.|ERTIBLE|ERT\b|\b)|\bEXCH(?:\.|ANGEABLE|\b)|\bEXCHANGE\s+B\d{4}\b|WANDEL|UMTAUSCH|"
                     r"\bOCEANE\b|\bORNANE\b|\bOCD\b|\bCCD\b|\bFCCB\b|可转|转债|可交换|可轉|轉債|可交換", re.I)
CONV_NOT_RE = re.compile(r"MAN(?:DATORY|D)?\.?\s*CONV|CONTI(?:NGENT)?\.?\s*CONV|\bCOCO\b", re.I)   # bank capital notes


def conv_text(s) -> bool:
    s = str(s or "")
    return bool(CONV_RE.search(s)) and not CONV_NOT_RE.search(s)


def is_conv_line(ln) -> bool:
    """convertible / exchangeable evidence on one source line"""
    fl = {str(f).lower() for f in ln.get("flags") or ()}
    cfi = ln.get("cfi") or (ln.get("type") if isinstance(ln.get("type"), str) and CFI_RE.match(ln["type"]) else "")
    return bool(fl & {"conv", "convertible"}) or str(cfi or "")[:2] == "DC" or \
        str(ln.get("type") or "").lower() in CONV_TYPES or conv_text(ln.get("desc"))


def face_ok(usd, sym=None) -> bool:
    """a usable face for totals: known, positive and <= MAX_FACE_USD (a TradingView FINRA outstanding is trusted)"""
    return isinstance(usd, (int, float)) and usd > 0 and (usd <= MAX_FACE_USD or str(sym or "").startswith("FINRA:"))


# ----------------------------------------------------------------------------- small helpers
def read_json(path: Path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return default


def write_json(path: Path, doc) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, path)
    return path.stat().st_size


def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x else None


def amt(x):
    """an issue size: a positive number, else unknown (FIRDS files 0 when the size is not reported)"""
    x = num(x)
    return x if x is not None and x > 0 else None


def rnd(x, d):
    x = num(x)
    if x is None:
        return None
    return int(round(x)) if d == 0 else round(x, d)


def cusip_of(isin, cusip=None):
    if cusip and len(str(cusip)) == 9:
        return str(cusip).upper()
    if isin and len(isin) == 12 and isin[:2] in ("US", "CA"):
        return isin[2:11]
    return None


def is_cusip_isin(isin):
    """US/CA ISIN on a plain CUSIP (digit after the prefix): the 144A / registered line of a twin pair."""
    return bool(isin) and len(isin) == 12 and isin[:2] in ("US", "CA") and isin[2].isdigit()


def is_regs_isin(isin):
    """CINS (US/CA + letter) or XS ISIN: the Reg S line of a twin pair."""
    return bool(isin) and len(isin) == 12 and (isin[:2] == "XS" or (isin[:2] in ("US", "CA") and isin[2].isalpha()))


def years_between(as_of: str, maturity) -> float | None:
    try:
        a = dt.date.fromisoformat(as_of[:10])
        m = dt.date.fromisoformat(str(maturity)[:10])
    except Exception:  # noqa: BLE001
        return None
    return round((m - a).days / 365.25, 2)


def fmt_date(iso) -> str | None:
    try:
        d = dt.date.fromisoformat(str(iso)[:10])
    except Exception:  # noqa: BLE001
        return None
    return f"{d.day:02d}-{MONTHS[d.month - 1]}-{d.year}"


def short_desc(coupon, maturity, typ, flags, raw) -> str:
    """'9.25% 01-JUN-2030' (the pack's TradingView style); local names kept when the coupon is unknown."""
    md = fmt_date(maturity)
    perp = "perpetual" in (flags or ()) or "perp" in (flags or ()) or (not maturity and typ != "bond")
    tail = md or ("perpetual" if perp else None)
    if coupon is not None:
        c = f"{coupon:.4f}".rstrip("0").rstrip(".")
        return f"{c}% {tail}" if tail else f"{c}%"
    if typ in ("float", "floating") or "floating" in (flags or ()):
        return f"Float {tail}" if tail else "Float"
    head = (str(raw or "").strip()[:28]) or "bond"
    return f"{head} · {tail}" if tail and tail not in head else head


# ----------------------------------------------------------------------------- FX
def fx_table(bonds_doc=None, fx_doc=None) -> tuple[dict, dict]:
    """USD per unit of each currency: cockpit fx.json (TradingView FX_IDC closes) first, then the ratio TradingView's
    bond feed implies (out USD / out_ccy), then FX_FALLBACK. Returns (rates, where_from)."""
    rates, src = {"USD": 1.0}, {"USD": "par"}
    for r in (fx_doc or {}).get("rows", []) if isinstance(fx_doc, dict) else []:
        b, q, last = r.get("base"), r.get("quote"), num(r.get("last"))
        if not last or last <= 0:
            continue
        if b == "USD" and q and q not in rates:
            rates[q], src[q] = 1.0 / last, "fx.json"
        elif q == "USD" and b and b not in rates:
            rates[b], src[b] = last, "fx.json"
    if isinstance(bonds_doc, dict) and bonds_doc.get("cols"):
        ix = {c: k for k, c in enumerate(bonds_doc["cols"])}
        if all(k in ix for k in ("ccy", "out", "out_ccy")):
            ratios = defaultdict(list)
            for b in bonds_doc["rows"]:
                c, o, oc = b[ix["ccy"]], num(b[ix["out"]]), num(b[ix["out_ccy"]])
                if c and o and oc and oc > 0:
                    ratios[c].append(o / oc)
            for c, v in ratios.items():
                if c not in rates and len(v) >= 3:
                    v.sort()
                    rates[c], src[c] = v[len(v) // 2], "tv_bond_faces"
    for c, v in FX_FALLBACK.items():
        if c not in rates:
            rates[c], src[c] = v, "fallback"
    return rates, src


# ----------------------------------------------------------------------------- source loading
def tv_lines(bonds_doc, issuers_doc, as_of_tv):
    """TradingView bonds of corporate families that carry a Cockpit symbol (ck)."""
    if not (isinstance(bonds_doc, dict) and isinstance(issuers_doc, dict)):
        return []
    fam_ck = {i["t"]: i.get("ck") for i in issuers_doc.get("rows", []) if i.get("ck") and i.get("kind") == "corporate"}
    ix = {c: k for k, c in enumerate(bonds_doc.get("cols", []))}
    g = lambda b, k: b[ix[k]] if k in ix else None   # noqa: E731
    out = []
    for b in bonds_doc.get("rows", []):
        ck = fam_ck.get(g(b, "fam"))
        if not ck or g(b, "kind") != "corporate":
            continue
        px, ytw = num(g(b, "price")), num(g(b, "ytw"))
        flags = (["secured"] if g(b, "secured") else []) + (["distressed"] if g(b, "distressed") else [])
        out.append({"src": "tv", "isin": g(b, "isin"), "cusip": g(b, "cusip"), "local_code": None, "conid": None,
                    "ck": ck, "issuer": g(b, "issuer"), "issuer_key": g(b, "fam"), "coupon": num(g(b, "coupon")),
                    "maturity": g(b, "maturity"), "ccy": g(b, "ccy"), "amount": num(g(b, "out_ccy")),
                    "amount_ccy": g(b, "ccy"), "amount_usd": num(g(b, "out")), "type": "corporate", "flags": flags,
                    "desc": g(b, "desc"), "tv_sym": g(b, "sym"), "fam": g(b, "fam"),
                    "price": ({"px": px, "ytw": ytw, "date": g(b, "px_date") or as_of_tv, "src": "tv"}
                              if (px is not None or ytw is not None) else None)})
    return out


def src_code(fname: str, row: dict) -> str:
    if fname == "firds":
        return "firds"
    if fname == "china":
        lc = str(row.get("local_code") or "")
        return "szse" if lc.startswith("SZ") or "szse" in (row.get("flags") or []) else "sse"
    return REGISTRY.get(fname) or fname


def file_lines(path: Path, fname: str, keep=None):
    d = read_json(path)
    if not isinstance(d, dict) or not isinstance(d.get("rows"), list):
        return None, None
    out = []
    gen = str((d.get("meta") or {}).get("generated") or "")[:10]
    for r in d["rows"]:
        if not isinstance(r, dict) or (keep is not None and not keep(r)):
            continue
        code = "ibkr" if fname.startswith("ibkr") else src_code(fname, r)
        cfi = r.get("cfi") or (r.get("type") if isinstance(r.get("type"), str) and CFI_RE.match(r["type"]) else None)
        out.append({"src": code, "file": fname, "isin": r.get("isin"), "cusip": r.get("cusip"),
                    "local_code": r.get("local_code"), "conid": r.get("conid"), "ck": r.get("ck"),
                    "issuer": r.get("issuer"), "issuer_key": r.get("issuer_key"), "coupon": num(r.get("coupon")),
                    "maturity": r.get("maturity"), "ccy": r.get("ccy"), "amount": amt(r.get("amount")),
                    "amount_ccy": r.get("amount_ccy") or (r.get("ccy") if amt(r.get("amount")) else None),
                    "type": r.get("type"), "cfi": cfi, "flags": list(r.get("flags") or []), "desc": r.get("desc"),
                    "price": r.get("price") if isinstance(r.get("price"), dict) else None, "twin": r.get("twin"),
                    "entity": r.get("entity"), "lei": r.get("lei") or r.get("issuer_lei"), "match": r.get("match"),
                    "child_of": r.get("child_of"), "gap_at": gap_confirmed_on(r, gen) if fname == "firds" else None})
    return out, d.get("meta") or {}


def gap_confirmed_on(r: dict, generated: str = "") -> str | None:
    """The day a FIRDS gap-fill row (src gleif+tv / gleif+ibkr) was last confirmed: row 'confirmed' (firds_bonds.py since
    12-18), else 'tv_confirmed' (a carried TradingView confirmation), else its file's own day (confirmed in that export).
    None for a register row."""
    if not str(r.get("src") or "").startswith("gleif+"):
        return None
    return str(r.get("confirmed") or r.get("tv_confirmed") or generated or "")[:10] or None


# ----------------------------------------------------------------------------- merge
class UF:
    def __init__(self):
        self.p = {}

    def find(self, x):
        p = self.p
        p.setdefault(x, x)
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def line_key(ln) -> str | None:
    if ln.get("isin"):
        return ln["isin"]
    c = cusip_of(None, ln.get("cusip"))
    if c:
        return "CUSIP:" + c
    if ln.get("local_code"):
        return "LOCAL:" + str(ln["local_code"])
    if ln.get("conid"):
        return "IB:" + str(ln["conid"])
    if ln.get("tv_sym"):
        return "TV:" + ln["tv_sym"]
    return None


def line_ids(lines) -> set:
    """every id a bond can carry in the pack's slot 6 or the master: ISINs, CUSIPs, exchange codes, IB:conid, TV symbol."""
    out = set()
    for ln in lines:
        out.update(x for x in (ln.get("isin"), ln.get("tv_sym"), ln.get("local_code"), ln.get("cusip"),
                               cusip_of(ln.get("isin"), ln.get("cusip")),
                               ("IB:" + str(ln["conid"])) if ln.get("conid") else None) if x)
    return {str(x) for x in out}


def first(lines, field, rank=TERM_RANK):
    for ln in sorted(lines, key=lambda x: rank.get(x["src"], 9)):
        v = ln.get(field)
        if v is not None and v != "":
            return v
    return None


def is_structured(ln) -> bool:
    cfi = ln.get("cfi") or ""
    if cfi[:2] in ("DS", "DY"):
        return True
    fl = {str(f).lower() for f in ln.get("flags") or ()}
    return bool(fl & {"structured", "structured_note", "money_market"}) or str(ln.get("type") or "").lower() in (
        "structured", "structured_note", "money_market")


def entity_tagger(lines, equity_ids):
    """B1's entity tag when the IBKR export carries it; else the same rule from file evidence:
    known = ISIN tied to the company by another source, or CUSIP-6 = the company's equity CUSIP-6 or a CUSIP-6 of its
    TradingView bonds; other = an unseen CUSIP issuer; None = no CUSIP (Eurobond / local line)."""
    known_isin, known_c6 = defaultdict(set), defaultdict(set)
    for ln in lines:
        if ln["src"] != "ibkr" and ln.get("ck"):
            if ln.get("isin"):
                known_isin[ln["ck"]].add(ln["isin"])
            if ln["src"] == "tv":
                c = cusip_of(ln.get("isin"), ln.get("cusip"))
                if c:
                    known_c6[ln["ck"]].add(c[:6])
    eq = {}
    for ck, rec in ((equity_ids or {}).get("ids") or {}).items():
        c = cusip_of((rec or {}).get("isin"), (rec or {}).get("cusip"))
        if c:
            eq[ck] = c[:6]

    def tag(ln):
        ck = ln.get("ck")
        eqc = eq.get(ln.get("ck0")) or eq.get(ck)
        if ln.get("isin") and ln["isin"] in known_isin.get(ck, ()):
            return "known"
        c = cusip_of(ln.get("isin"), ln.get("cusip"))
        if c:
            return "known" if (c[:6] == eqc or c[:6] in known_c6.get(ck, ())) else "other"
        return None
    return tag


def load_leis(lei_dir: Path) -> tuple[dict, dict] | None:
    """(symbol -> resolved LEI, LEI -> group members) from firds_bonds.py resolve (data/company_lei.json,
    data/group_leis.json), or None when either is missing."""
    res, grp = read_json(Path(lei_dir) / "company_lei.json"), read_json(Path(lei_dir) / "group_leis.json")
    if not isinstance(res, dict) or not isinstance(grp, dict):
        return None
    return {s: v["lei"] for s, v in res.items() if isinstance(v, dict) and v.get("lei")}, grp


_ADR_HOME: list = []          # [module] once loaded, [None] when it cannot be


def adr_home_module():
    """sp500-dashboard/pipeline/adr_home.py: the Cockpit's one answer for which home listing is the same company as a
    US line (stdlib only, our own repo; loaded by path so its folder never shadows a module here). None if unavailable."""
    if not _ADR_HOME:
        try:
            spec = importlib.util.spec_from_file_location("cockpit_adr_home", ADR_HOME_PY)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _ADR_HOME.append(mod)
        except Exception:  # noqa: BLE001
            _ADR_HOME.append(None)
    return _ADR_HOME[0]


def reviewed_pairs(universe: dict, report: list | None = None, reviewed: dict | None = None) -> dict:
    """{US line: home line} from adr_home.json (every pair's two names read by hand), both lines carried, through
    adr_home.home_of(): a reviewed pair whose market values differ by more than adr_home.VETO (a recycled ticker or a
    unit error) is skipped and reported. Market value only ever vetoes a pair; it never makes one."""
    ah = adr_home_module()
    if ah is None:
        if report is not None:
            report.append(f"adr_home.py unavailable ({ADR_HOME_PY}): no reviewed ADR pairs this run")
        return {}
    rev = ah.load() if reviewed is None else dict(reviewed)
    out = {}
    for us in sorted(rev):
        h = ah.home_of(us, universe, reviewed=rev, report=report)
        if h:
            out[us] = h
    return out


def same_company(universe: dict, dup_doc, leis=None, reviewed: dict | None = None, report: list | None = None) -> dict:
    """Cockpit symbols that are lines of ONE company, from identity sources only:
      1. A+H twins: dup_lines.split[*].twin and dup_lines.fallback (one company, two share classes);
      2. reviewed ADR / dual-listing pairs: sp500-dashboard/pipeline/adr_home.json via adr_home.home_of();
      3. a second line of dup_lines.symbols (value = the market whose line was kept) and every line in that market with
         the SAME resolved LEI (leis = load_leis(), or {symbol: lei}): pairs adr_home.json does not hold (STAN.L /
         2888.HK London + Hong Kong; share classes such as BRK-A / BRK-B, GOOG / GOOGL).
    Never market value or a shared first word. Until 12-18 rule 3 was 'within 2% of mcap + the same first word': prices
    moved, so BCS/BARC.L, STAN.L/2888.HK, QFIN/3660.HK and NIO/9866.HK fell apart on 12-18 (2.4-3.7% apart), 56 of
    the 268 reviewed pairs were missed and LPL was paired with LG H&H, PONY with Hefei Kuxin, UMC with Asia Vital.
    A second line none of the three pairs stays alone and is reported (review it into adr_home.json).
    reviewed: {us: home} instead of adr_home.json (tests); report: a list that receives the notes."""
    pairs = defaultdict(set)
    dup_doc = dup_doc if isinstance(dup_doc, dict) else {}

    def link(a, b):
        if a and b and a != b:
            pairs[a].add(b)
            pairs[b].add(a)
    for h, v in (dup_doc.get("split") or {}).items():
        for a in (v or {}).get("twin") or []:
            link(h, a)
    for f in dup_doc.get("fallback") or []:
        if isinstance(f, dict):
            link(f.get("h"), f.get("a"))
    rev = reviewed_pairs(universe, report, reviewed)
    for us, h in rev.items():
        link(us, h)
    lei_of = (leis[0] if isinstance(leis, tuple) else leis) or {}
    by_lei = defaultdict(list)
    for s, a in lei_of.items():
        if a and s in universe:
            by_lei[a].append(s)
    paired = set(rev) | set(rev.values())
    for x, mkt in sorted((dup_doc.get("symbols") or {}).items()):
        if x not in universe or x in paired:
            continue
        region = {"US": "United States"}.get(mkt, mkt)
        mates = [y for y in by_lei.get(lei_of.get(x), ()) if y != x
                 and (universe[y].get("region") or "United States") == region]
        for y in mates:
            link(x, y)
        if not mates and not pairs.get(x) and report is not None:
            report.append(f"{x}: second line (kept line in {mkt}) with no reviewed pair and no same-LEI line there")
    # one company = every line linked to it, directly or through another line (RCI ~ RCI-B.TO ~ RCI-A.TO)
    uf = UF()
    for a, bs in pairs.items():
        for b in bs:
            uf.union(a, b)
    comp = defaultdict(set)
    for a in list(pairs):
        comp[uf.find(a)].add(a)
    return defaultdict(set, {a: comp[uf.find(a)] - {a} for a in pairs})


def two_companies(x, y, lei_of, groups) -> bool:
    a, b = lei_of.get(x), lei_of.get(y)
    return bool(a and b and a != b and b not in (groups.get(a) or {}) and a not in (groups.get(b) or {}))


def live_amounts(prev: dict | None) -> dict:
    """id -> (amount, amount ccy) for every bond of a master, under every id the bond answers to (bond_ids)."""
    out = {}
    for c in ((prev or {}).get("companies") or {}).values():
        for k, b in (c.get("bonds") or {}).items():
            if b.get("amount") is not None:
                v = (round(float(b["amount"]), 2), b.get("amount_ccy") or b.get("ccy"))
                for i in bond_ids(b, k):
                    out[i] = v
    return out


def was_live(g, amount, amount_ccy, live: dict) -> bool:
    """the previous master lists this bond (under any of its ids) with this very amount and currency"""
    if amount is None or not live:
        return False
    v = (round(float(amount), 2), amount_ccy)
    return any(live.get(i) == v for i in line_ids(g))


def days_between(a, b) -> int:
    try:
        return (dt.date.fromisoformat(str(b)[:10]) - dt.date.fromisoformat(str(a)[:10])).days
    except ValueError:
        return 0


def build(src_dir: Path = SRC_DIR, webdata: Path = WEBDATA, universe_path: Path = UNIVERSE, fx_path: Path = FX_FILE,
          equity_ids_path: Path = EQUITY_IDS, dup_path: Path = DUP_LINES, as_of: str | None = None, log=print,
          trace: dict | None = None, lei_dir: Path | None = None, prev_path: Path | None = None) -> tuple[dict, list]:
    """trace (optional dict, for the QA gate bond_qa.py) receives dropped = [{ids, reason, cks}]. lei_dir holds
    company_lei.json + group_leis.json (default: src_dir's parent, i.e. data/): the same LEI = one company (same_company).
    prev_path = the master the site shows now (default: src_dir's parent / bond_master.json, i.e. OUT): its bonds keep
    the size floor's hysteresis (LIVE_FLOOR)."""
    as_of = as_of or dt.date.today().isoformat()
    bonds_doc, issuers_doc = read_json(webdata / "bonds.json"), read_json(webdata / "issuers.json")
    as_of_tv = ((issuers_doc or {}).get("meta") or {}).get("as_of") if isinstance(issuers_doc, dict) else None
    rates, fx_src = fx_table(bonds_doc, read_json(fx_path))
    uni_doc = read_json(universe_path)
    universe = {r["symbol"]: r for r in (uni_doc or {}).get("rows", [])} if isinstance(uni_doc, dict) else {}

    sources, lines = {}, []
    tvl = tv_lines(bonds_doc, issuers_doc, as_of_tv)
    sources["tv"] = {"file": "web/data/bonds.json", "rows": len(tvl), "as_of": as_of_tv, "used": bool(tvl)}
    lines += tvl
    giant_keys = set()
    for fname in ["firds", "taiwan", "india", "china", "hongkong", "japan", "singapore", "ibkr", "ibkr_giants"]:
        p = src_dir / f"{fname}.json"
        if not p.exists():
            sources[fname] = {"file": f"data/bond_sources/{fname}.json", "used": False, "why": "missing"}
            continue
        keep = None
        if fname == "ibkr_giants":      # giant shelves count only when cross-confirmed: keep lines another source has
            conf = {x for ln in lines if ln["src"] != "ibkr" for x in (ln.get("isin"), cusip_of(ln.get("isin"), ln.get("cusip"))) if x}
            keep = lambda r: bool({r.get("isin"), r.get("twin"), cusip_of(r.get("isin"), r.get("cusip"))} & conf)  # noqa: E731
        fl, meta = file_lines(p, fname, keep)
        if fl is None:
            sources[fname] = {"file": f"data/bond_sources/{fname}.json", "used": False, "why": "unreadable"}
            log(f"bond_master: WARN {p.name} unreadable - skipped")
            continue
        if fname == "ibkr_giants":
            for ln in fl:
                ln["giant"] = True
        sources[fname] = {"file": f"data/bond_sources/{fname}.json", "used": True, "rows": len(fl),
                          **({"kept": "cross-confirmed lines only"} if fname == "ibkr_giants" else {}),
                          "generated": meta.get("generated"), "as_of": meta.get("as_of")}
        lines += fl

    # a company without a TradingView family whose other line / A+H twin has one is filed under that line (the
    # Company view falls back to it), so its bonds join the family's row instead of hiding it behind a new row
    tv_out = Counter()
    for ln in tvl:
        tv_out[ln["ck"]] += ln.get("amount_usd") or 0
    pair_notes: list = []
    dup_doc = read_json(dup_path)
    pairs = same_company(universe, dup_doc, load_leis(lei_dir or Path(src_dir).parent), report=pair_notes)
    second = set((dup_doc or {}).get("symbols") or {}) if isinstance(dup_doc, dict) else set()   # second listings
    prev_doc = read_json(Path(prev_path) if prev_path else Path(src_dir).parent / "bond_master.json")
    prev_rows = set((prev_doc.get("companies") or {}) if isinstance(prev_doc, dict) else ())
    prev_ck = {i: ck for ck, c in ((prev_doc or {}).get("companies") or {} if isinstance(prev_doc, dict) else {}).items()
               for k, b in (c.get("bonds") or {}).items() for i in bond_ids(b, k)}       # where the site shows each bond
    alias, kept_apart = {}, {}
    for x in {ln["ck"] for ln in lines if ln.get("ck") and ln["src"] != "tv"} - set(tv_out):
        p = [y for y in pairs.get(x, ()) if y in tv_out]
        if p:
            y = max(p, key=lambda y: (tv_out[y], y))
            if ALIAS_KEEP_ROWS and x in prev_rows:
                kept_apart[x] = y                   # the site shows x's own row: kept (see ALIAS_KEEP_ROWS)
                continue
            alias[x] = y
    for ln in lines:
        ln["ck0"] = ln.get("ck")
        if ln.get("ck") in alias:
            ln["ck"] = alias[ln["ck"]]

    # IB family sizes (live lines per issuer_key in ibkr.json) and entity tags
    fam_size = Counter(ln.get("issuer_key") for ln in lines if ln["src"] == "ibkr" and not ln.get("giant"))
    has_entity = any(ln.get("entity") for ln in lines if ln["src"] == "ibkr")
    tagger = None if has_entity else entity_tagger(lines, read_json(equity_ids_path))
    for ln in lines:
        if ln["src"] == "ibkr":
            if tagger is not None:
                ln["entity"] = tagger(ln)
            ln["big"] = fam_size.get(ln.get("issuer_key"), 0) > BIG_FAMILY
        ln["key"] = line_key(ln)
    lines = [ln for ln in lines if ln["key"]]
    sources["ibkr_entity_tags"] = "export" if has_entity else "computed (ibkr.json carries no entity tags)"

    # one bond per ISIN / CUSIP / IB twin pair
    uf = UF()
    for ln in lines:
        uf.find(ln["key"])
        c = cusip_of(ln.get("isin"), ln.get("cusip"))
        if c:
            uf.union(ln["key"], "CUSIP:" + c)
        if ln.get("twin"):
            uf.union(ln["key"], ln["twin"])
    groups = defaultdict(list)
    for ln in lines:
        groups[uf.find(ln["key"])].append(ln)

    # company per bond
    conflicts, bonds, drops = [], [], Counter()

    def drop(why, g):
        drops[why] += 1
        if trace is not None:
            trace.setdefault("dropped", []).append({"ids": sorted(line_ids(g)), "reason": why,
                                                    "cks": sorted({ln.get("ck") for ln in g if ln.get("ck")})})
    mcap = {s: (r.get("mcap") or 0) for s, r in universe.items()}
    known = (lambda c: c in universe) if universe else (lambda c: True)    # noqa: E731

    def pre_choice(g):
        """the company the pre-FIRDS sources give (TradingView family > registry code > IBKR family; the first one
        that is a Cockpit symbol, so a conflict never drops a bond to no company)"""
        c = sorted({(CK_TIER.get(ln["src"], 9), ln["ck"], ln["src"]) for ln in g
                    if ln.get("ck") and ln["src"] != "firds" and known(ln["ck"])})
        return c[0] if c else None
    pre_n = Counter()                      # bonds each line holds before FIRDS: picks a company's home line
    for g in groups.values():
        pc = pre_choice(g)
        if pc:
            pre_n[pc[1]] += 1
    for g in groups.values():
        cands = sorted({(CK_TIER.get(ln["src"], 9), ln["ck"], ln["src"]) for ln in g if ln.get("ck")})
        if not cands:
            drop("unjoined", g)
            continue
        fl = [ln for ln in g if ln["src"] == "firds" and ln.get("ck") and known(ln["ck"])]
        rank = {}
        for ln in fl:
            rank[ln["ck"]] = min(rank.get(ln["ck"], 9), MATCH_RANK.get(ln.get("match"), 5))
        # FIRDS's own pick: strongest LEI-group link, then the line already holding the company's bonds, then the line the
        # site shows it on now, then the line dup_lines keeps over a second listing, then size. (BCS/BARC.L tie at 48 lines
        # each: market cap, 3.6% apart, decided alone and 31 Barclays bonds moved when the order flipped.)
        was = next((prev_ck[i] for i in line_ids(g) if i in prev_ck), None) if rank else None
        fck = min(rank, key=lambda c: (rank[c], -pre_n[c], mcap.get(c, 0) <= 0, c != was, c in second, -mcap.get(c, 0),
                                       c)) if rank else None        # mcap <= 0: a line that stopped trading never wins
        pre = pre_choice(g)
        if pre and pre[0] == CK_TIER["tv"]:
            ck, by = pre[1], "tv_family"
        elif pre:
            ck, by = pre[1], CK_TIER_NAME[pre[0]]
            if fck and ck not in rank and fck not in pairs.get(ck, ()):
                parents = {p for ln in fl if ln["ck"] == fck for p in ln.get("child_of") or ()}
                if ck in parents or parents & pairs.get(ck, set()):
                    ck, by = fck, "lei_group:listed_child"      # the register files it under a listed subsidiary
                else:
                    by += ":firds_disagrees"                    # kept; logged in the conflicts for review
        elif fck:
            ck, by = fck, "lei_group"
            home = max([ck, *(y for y in pairs.get(ck, ()) if known(y))], key=lambda y: (pre_n[y], y == ck, y))
            if home != ck and not (ALIAS_KEEP_ROWS and was == ck and mcap.get(ck, 0) > 0):
                ck, by = home, "lei_group:home_line"                # (the site shows it on a trading ck: it stays)
        else:
            drop("ck_not_in_cockpit", g)
            continue
        others = {c for _, c, _ in cands if c != ck}
        if others:
            conflicts.append({"key": rep_isin(g) or g[0]["key"], "chosen": ck, "by": by,
                              "candidates": sorted({f"{s}:{c}" for _, c, s in cands})})
        bonds.append({"ck": ck, "lines": g, "by": by})

    # 144A / Reg S twins by terms inside one company
    by_ck = defaultdict(list)
    for b in bonds:
        if b["ck"]:
            by_ck[b["ck"]].append(b)
    merged = []
    for ck, bl in by_ck.items():
        buckets = defaultdict(list)
        for b in bl:
            cpn, mat, ccy = first(b["lines"], "coupon"), first(b["lines"], "maturity"), first(b["lines"], "ccy")
            if cpn is None or not mat:
                merged.append(b)
                continue
            buckets[(round(cpn, 4), str(mat)[:10], ccy)].append(b)
        for grp in buckets.values():
            if len(grp) == 1 or len(grp) > 4:       # twins come in pairs / triples; more = a note shelf, keep apart
                merged.extend(grp)
                continue
            if sum(1 for b in grp if any(ln["src"] != "ibkr" for ln in b["lines"])) > 1:
                merged.extend(grp)                   # two bonds TradingView / a register list separately stay separate
                continue
            twinish = [b for b in grp if any(f in ("144A", "RegS") for ln in b["lines"] for f in ln.get("flags") or ())
                       or any(is_regs_isin(ln.get("isin")) for ln in b["lines"])]
            plain = [b for b in grp if b not in twinish]
            cusip_side = [b for b in plain if any(is_cusip_isin(ln.get("isin")) for ln in b["lines"])]
            if twinish and (len(twinish) > 1 or cusip_side):
                pool = twinish + cusip_side
                merged.append({"ck": ck, "lines": [ln for b in pool for ln in b["lines"]], "by": pool[0].get("by")})
                merged.extend(b for b in plain if b not in cusip_side)
            else:
                merged.extend(grp)

    # fields, triage, filters
    live_amt = live_amounts(prev_doc)
    held_floor = 0
    companies = defaultdict(dict)
    for b in merged:
        ck, g = b["ck"], b["lines"]
        if universe and ck not in universe:
            drop("ck_not_in_cockpit", g)
            continue
        srcs = {ln["src"] for ln in g}
        confirmed = bool(srcs - {"ibkr"})
        if not confirmed:
            if any(ln.get("giant") for ln in g):
                drop("ibkr_giant_unconfirmed", g)
                continue
            if any(ln.get("big") for ln in g):
                drop("ibkr_big_family_unconfirmed", g)
                continue
            if all(ln.get("entity") == "other" for ln in g):
                drop("ibkr_entity_other_unconfirmed", g)
                continue
        if any(is_structured(ln) for ln in g if ln["src"] != "tv"):
            drop("structured", g)
            continue
        mat = first(g, "maturity")
        if mat and str(mat)[:10] <= as_of:
            drop("matured", g)
            continue
        gap = [ln.get("gap_at") for ln in g]
        if srcs == {"firds"} and all(gap) and days_between(max(gap), as_of) > GAP_CONFIRM_MAX_DAYS:
            drop("confirm_expired", g)              # a GLEIF-map ISIN no source re-confirmed (firds_bonds.py gap fill)
            continue
        ccy = first(g, "ccy")
        ok = [ln for ln in g if ln.get("coupon") is not None and 0 <= ln["coupon"] <= MAX_COUPON]
        cpn = first(ok, "coupon")                    # placeholders (TPEx 999.999999) / structured rates: unknown
        suspect = cpn is None and any(ln.get("coupon") is not None for ln in g)
        live_cpn = [ln for ln in ok if ln["src"] in ("tv", "ibkr") and ln["coupon"] > 0]
        cpn_zero_fix = cpn == 0 and bool(live_cpn)   # a register's 0% where TradingView / IBKR show a coupon = not reported
        if cpn_zero_fix:                             # (FIRDS: Danske 6.5% 2028 GBP, AXA 5.125% 2047 filed at 0.0)
            cpn = first(live_cpn, "coupon")
        off = [ln for ln in sorted(g, key=lambda x: TERM_RANK.get(x["src"], 9)) if ln.get("amount") is not None
               and ln["src"] in OFFICIAL]
        amount = amount_ccy = amount_usd = None
        if off:
            amount, amount_ccy = off[0]["amount"], off[0].get("amount_ccy") or ccy
            rate = rates.get(amount_ccy) if amount_ccy else None
            amount_usd = amount * rate if rate else None
        if amount_usd is None:
            tvl_ = [ln for ln in g if ln["src"] == "tv" and ln.get("amount_usd") is not None]
            if tvl_:
                amount, amount_ccy, amount_usd = tvl_[0].get("amount"), tvl_[0].get("amount_ccy"), tvl_[0]["amount_usd"]
        if not (srcs & (REGISTRY_CODES | {"tv"})) and amount_usd is not None and amount_usd < MIN_USD:
            if amount_usd < LIVE_FLOOR * MIN_USD or not was_live(g, amount, amount_ccy, live_amt):
                drop("under_usd50m", g)
                continue
            held_floor += 1                          # on the site with this very amount: an FX move, not a new bond
        face_raw = None
        if amount_usd is not None and amount_usd > MAX_FACE_USD:
            tv_ok = [ln for ln in g if ln["src"] == "tv" and face_ok(ln.get("amount_usd"), ln.get("tv_sym"))]
            if not any(ln["amount_usd"] == amount_usd for ln in tv_ok):      # not a FINRA outstanding: a register error
                face_raw = [amount, amount_ccy]
                if tv_ok and tv_ok[0]["amount_usd"] <= MAX_FACE_USD:
                    amount, amount_ccy, amount_usd = tv_ok[0].get("amount"), tv_ok[0].get("amount_ccy"), tv_ok[0]["amount_usd"]
                else:
                    amount = amount_usd = None
        price = None
        for ln in sorted(g, key=lambda x: {"tv": 0, "ibkr": 1}.get(x["src"], 9)):
            p = ln.get("price")
            if p and (num(p.get("px")) is not None or num(p.get("ytw")) is not None) and ln["src"] in ("tv", "ibkr"):
                price = {"px": num(p.get("px")), "ytw": num(p.get("ytw")), "date": p.get("date"), "src": ln["src"]}
                break
        conv = any(is_conv_line(ln) for ln in g)
        flags = sorted({str(f) for ln in g for f in ln.get("flags") or ()} | ({"coupon_out_of_range"} if suspect else set())
                       | ({"conv"} if conv else set()) | ({"face_suspect"} if face_raw else set())
                       | ({"coupon_register_zero"} if cpn_zero_fix else set()))
        typ = first(g, "type")
        isin = rep_isin(g)
        tv = [ln for ln in g if ln["src"] == "tv"]
        ref = sorted(srcs & OFFICIAL, key=lambda s: TERM_RANK[s])
        primary = price["src"] if price else (ref[0] if ref else ("tv" if tv else "ibkr"))
        raw_desc = first(g, "desc", {"tv": 0, "tpex": 1, "bondcentral": 1, "sse": 1, "szse": 1, "hkex": 1, "jpx": 1,
                                      "sgx": 1, "firds": 2, "ibkr": 3})
        bond = {"isin": isin, "cusip": first(g, "cusip") or cusip_of(isin),
                "local_code": first(g, "local_code"), "conid": first(g, "conid"), "issuer": first(g, "issuer"),
                "coupon": cpn, "maturity": mat, "ccy": ccy, "amount": amount, "amount_ccy": amount_ccy,
                "amount_usd": rnd(amount_usd, 0), "type": typ, "flags": flags,
                "desc": tv[0]["desc"] if tv else short_desc(cpn, mat, typ, flags, raw_desc), "desc_src": raw_desc,
                "price": price, "src": primary, "sources": sorted(srcs, key=SRC_CODES.index), "ck_by": b.get("by"),
                "tv_sym": tv[0]["tv_sym"] if tv else None, "fam": tv[0]["fam"] if tv else None,
                "alt": sorted({ln["isin"] for ln in g if ln.get("isin") and ln["isin"] != isin}) or None,
                "cfi": first(g, "cfi"), "conv": conv,
                "alt_ids": sorted({ln["tv_sym"] for ln in tv[1:] if ln.get("tv_sym") and ln["tv_sym"] != tv[0]["tv_sym"]}) or None}
        if face_raw:
            bond["face_raw"] = face_raw
        key = isin or (("CUSIP:" + bond["cusip"]) if bond["cusip"] else None) or (
            ("LOCAL:" + str(bond["local_code"])) if bond["local_code"] else ("IB:" + str(bond["conid"])) if bond["conid"]
            else "TV:" + str(bond["tv_sym"]))
        if key in companies[ck]:
            drop("duplicate_key", g)
            continue
        companies[ck][key] = bond

    twins = merge_twins(companies)
    log(f"bond_master: twin merge - {twins['lines_merged']:,} lines into {twins['groups']:,} notes at "
        f"{twins['companies']:,} companies (kept apart: {twins['kept_apart']})")
    out = {}
    for ck in sorted(companies):
        bd = companies[ck]
        out[ck] = {"name": (universe.get(ck) or {}).get("name"), "region": (universe.get(ck) or {}).get("region"),
                   "n": len(bd), "n_priced": sum(1 for b in bd.values() if b["price"]),
                   "sources": dict(Counter(s for b in bd.values() for s in b["sources"]).most_common()),
                   "bonds": bd}
    meta = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "as_of": as_of,
            "tv_as_of": as_of_tv, "n_companies": len(out), "n_bonds": sum(c["n"] for c in out.values()),
            "n_priced": sum(c["n_priced"] for c in out.values()), "sources": sources, "dropped": dict(drops),
            "n_conflicts": len(conflicts), "twin_merge": twins,
            "face_suspect": sum(1 for c in out.values() for b in c["bonds"].values() if b.get("face_raw")),
            "n_conv": sum(1 for c in out.values() for b in c["bonds"].values() if b.get("conv")),
            "coupon_register_zero": sum(1 for c in out.values() for b in c["bonds"].values()
                                        if "coupon_register_zero" in (b.get("flags") or ())),
            "filed_under": dict(sorted(alias.items())), "fx": {c: [round(rates[c], 8), fx_src[c]] for c in sorted(rates)},
            "floor_held": held_floor, "pair_notes": pair_notes[:60], "alias_kept_apart": dict(sorted(kept_apart.items())),
            "rules": {"min_usd": MIN_USD, "min_usd_applies_to": "FIRDS / IBKR bonds (not TradingView or exchange/regulator listings)",
                      "live_floor_usd": LIVE_FLOOR * MIN_USD,
                      "live_floor_applies_to": "bonds the previous master lists with the same amount and currency",
                      "gap_confirm_max_days": GAP_CONFIRM_MAX_DAYS,
                      "same_company": "A+H twins, reviewed adr_home.json pairs, same LEI (never market value)",
                      "big_family": BIG_FAMILY, "term_precedence": "official > tv > ibkr",
                      "price_precedence": "tv > ibkr > none", "ck_precedence": "tv_family > registry_code > ibkr_family; lei_group (FIRDS) re-files onto a listed "
                                       "child, else places only bonds no other source places"},
            "note": "companies[ck].bonds keyed by ISIN (else CUSIP:/LOCAL:/IB:/TV: key). bond.src = where its price comes "
                    "from (tv/ibkr), else the official list that has it, else ibkr. amount = official issue size or "
                    "TradingView outstanding (amount_usd via fx). price = {px, ytw, date, src} or null (unpriced)."}
    return {"meta": meta, "companies": out}, conflicts


def rep_isin(g):
    """The ISIN shown for a bond: TradingView's, else an official list's, else the CUSIP (144A) line's, else any."""
    order = sorted((ln for ln in g if ln.get("isin")),
                   key=lambda ln: (ln["src"] != "tv", ln["src"] not in OFFICIAL, not is_cusip_isin(ln["isin"]), ln["isin"]))
    return order[0]["isin"] if order else None


# ----------------------------------------------------------------------------- twins (one note, several ISINs)
def twin_key(b):
    """(coupon, maturity, ccy, amount, amount ccy) when all are known and the bond is dated, else None"""
    if b.get("coupon") is None or not b.get("maturity") or b.get("amount") is None:
        return None
    if {"perp", "perpetual", "perpetual_or_unknown"} & {str(f) for f in b.get("flags") or ()}:
        return None
    return (round(float(b["coupon"]), 4), str(b["maturity"])[:10], b.get("ccy"), round(float(b["amount"]), 2),
            b.get("amount_ccy") or b.get("ccy"))


def _structured_like(b) -> bool:
    """a register-only (FIRDS) line that looks like a structured issue: zero coupon or under USD 100M (merge_twins keeps
    a group of these apart unless one carries a US/CA ISIN: a 144A / registered pair, e.g. NBIS 2% 2029 USD 87.5M)"""
    return (b.get("sources") or []) == ["firds"] and (not b.get("coupon") or (b.get("amount_usd") or 0) < STRUCTURED_LIKE_USD)


def _rep_rank(b):
    """the record a merged note keeps: TradingView-priced (with a yield first) > IBKR-priced > other"""
    p = b.get("price") or {}
    return (not (p.get("src") == "tv" and p.get("ytw") is not None), p.get("src") != "tv", p.get("src") != "ibkr",
            not b.get("tv_sym"), not (set(b.get("sources") or ()) & OFFICIAL), not is_cusip_isin(b.get("isin")),
            -len(b.get("sources") or ()), str(b.get("isin") or b.get("local_code") or b.get("cusip") or ""))


def _ids_of(b) -> set:
    return {str(x) for x in (b.get("tv_sym"), b.get("local_code"), b.get("cusip"),
                             ("IB:" + str(b["conid"])) if b.get("conid") else None, *(b.get("alt_ids") or ())) if x}


def merge_twins(companies: dict) -> dict:
    """In place: per company, bonds sharing twin_key() collapse onto one record (see the module doc). Returns counts."""
    st, cos, apart = Counter(), set(), Counter()
    for ck, bd in companies.items():
        buckets = defaultdict(list)
        for key, b in bd.items():
            k = twin_key(b)
            if k is not None:
                buckets[k].append(key)
        for keys in buckets.values():
            if len(keys) < 2:
                continue
            grp = [bd[k] for k in keys]
            if len(grp) > TWIN_MAX:
                apart["shelf"] += len(grp) - 1
                continue
            if sum(1 for b in grp if set(b.get("sources") or ()) & REGISTRY_CODES) > 1:
                apart["registry_tranches"] += len(grp) - 1
                continue
            if all(_structured_like(b) for b in grp) and not any(str(b.get("isin") or "")[:2] in ("US", "CA") for b in grp):
                apart["structured_like"] += len(grp) - 1      # bank note shelves (XS / FR zeros, USD 50M tickets)
                continue
            order = sorted(zip(keys, grp), key=lambda kb: _rep_rank(kb[1]))
            rkey, rep = order[0]
            others = [b for _, b in order[1:]]
            m = dict(rep)
            m["alt"] = sorted(({o.get("isin") for o in others} | {a for b in grp for a in b.get("alt") or ()})
                              - {rep.get("isin"), None}) or None
            m["alt_ids"] = sorted(set().union(*(_ids_of(o) for o in others), rep.get("alt_ids") or ())
                                  - {str(x) for x in (rep.get("tv_sym"), rep.get("local_code"), rep.get("cusip")) if x}) or None
            m["sources"] = sorted({s for b in grp for s in b.get("sources") or ()}, key=SRC_CODES.index)
            m["flags"] = sorted({str(f) for b in grp for f in b.get("flags") or ()})
            m["conv"] = any(b.get("conv") for b in grp)
            m["cfi"] = rep.get("cfi") or next((o.get("cfi") for o in others if o.get("cfi")), None)
            m["twins"] = len(others)
            for k, _ in order[1:]:
                del bd[k]
            bd[rkey] = m
            st["groups"] += 1
            st["lines"] += len(others)
            cos.add(ck)
    return {"groups": st["groups"], "lines_merged": st["lines"], "companies": len(cos), "kept_apart": dict(apart),
            "rule": "same company + coupon + maturity + ccy + amount (all known, dated); <= TWIN_MAX lines; not two "
                    "exchange-register listings; not all register-only structured-like lines"}


# ----------------------------------------------------------------------------- the Cockpit pack (called by export_company_pack.py)
def load_master(path: Path = OUT):
    d = read_json(path)
    return d if isinstance(d, dict) and isinstance(d.get("companies"), dict) else None


def _slot_tv(b, ix, priced):
    g = lambda k: b[ix[k]] if k in ix else None   # noqa: E731
    from_desc = g("desc")
    m = re.search(r"(\d+(?:\.\d+)?%\s+\d{1,2}-[A-Z]{3}-\d{4})", from_desc or "")
    return [rnd(g("years"), 2), rnd(g("ytw"), 3), int(bool(g("secured"))), int(bool(g("distressed"))), rnd(g("price"), 2),
            g("ccy"), g("sym"), m.group(1) if m else (str(from_desc)[:40] if from_desc else None), rnd(g("gs"), 1),
            rnd(g("dur"), 2), rnd(g("out"), 0), g("official"), g("implied"), "tv", priced]


def _slot_master(mb, as_of):
    p = mb.get("price") or {}
    sym = mb.get("isin") or mb.get("local_code") or mb.get("cusip") or (f"IB:{mb['conid']}" if mb.get("conid") else None)
    return [years_between(as_of, mb["maturity"]) if mb.get("maturity") else None, rnd(p.get("ytw"), 3),
            int("secured" in (mb.get("flags") or ())), 0, rnd(p.get("px"), 2), mb.get("ccy"), sym, mb.get("desc"),
            None, None, rnd(mb.get("amount_usd"), 0), None, None, mb.get("src") or "ibkr", 1 if mb.get("price") else 0]


def bond_ids(mb, key=None) -> set:
    """every id a master bond answers to: its key, ISIN, TV symbol, CUSIP, exchange code, IB:conid, alt + alt_ids."""
    return {str(x) for x in (key, mb.get("isin"), mb.get("tv_sym"), mb.get("cusip"), mb.get("local_code"),
                             ("IB:" + str(mb["conid"])) if mb.get("conid") else None, *(mb.get("alt") or ()),
                             *(mb.get("alt_ids") or ())) if x}


def merge_into_pack(rows: dict, bonds_doc: dict, as_of: str, master: dict | None = None, max_bonds: int = MAX_BONDS):
    """Append master bonds each company's TradingView family lacks to the pack rows. Returns (new_rows, info) or
    (rows, None) when there is no master. Input rows are not mutated. Tuple slots 0-12 keep their meaning (the
    published company.js reads only those); slot 13 = source code, slot 14 = priced 0/1, slot 15 = convertible 0/1.
    One note = one tuple (bonds tab fix 2026-10-19): a family's TradingView lines that are one master bond (twins merged
    by merge_twins, or one ISIN on two venues) collapse onto one line (the shown / master / priced one). Rows gain
    n_all, n_priced, sources, n_conv, face_all (USD, faces that pass face_ok), mat_min_all / mat_max_all, counted over
    every known live bond (not only the <= max_bonds shown)."""
    master = master if master is not None else load_master()
    if not master:
        return rows, None
    rows = copy.deepcopy(rows)
    ix = {c: k for k, c in enumerate(bonds_doc.get("cols", []))}
    g = lambda b, k: b[ix[k]] if k in ix else None   # noqa: E731
    tv_by_sym, listed = {}, defaultdict(list)
    for b in bonds_doc.get("rows", []):
        tv_by_sym[g(b, "sym")] = b
        if g(b, "kind") == "corporate" and g(b, "years") is not None and (g(b, "ytw") is not None or g(b, "price") is not None):
            listed[g(b, "fam")].append(b)
    for r in rows.values():
        r["bonds"] = [list(x) + ["tv", 1] if len(x) == 13 else list(x) for x in r.get("bonds") or []]
    st = Counter()
    comps = master["companies"]
    for ck in sorted(set(rows) | set(comps)):
        r, comp = rows.get(ck), comps.get(ck)
        cbonds = (comp or {}).get("bonds") or {}
        by_id = {}
        for key, mb in cbonds.items():
            for x in bond_ids(mb, key):
                by_id.setdefault(x, key)
        fam_rows = listed.get(r["fam"], []) if r else []
        # the master bond behind each TradingView line of the family; lines of one bond collapse onto one
        fam_mb, groups = {}, defaultdict(list)
        for b in fam_rows:
            k = next((by_id[str(x)] for x in (g(b, "sym"), g(b, "isin"), g(b, "cusip")) if x and str(x) in by_id), None)
            if k is not None:
                fam_mb[g(b, "sym")] = k
                groups[k].append(b)
        shown = {s[6] for s in r["bonds"]} if r else set()
        drop = set()
        for k, bl in groups.items():
            if len(bl) > 1:
                mb = cbonds[k]
                keep = min(bl, key=lambda b: (g(b, "sym") not in shown, g(b, "sym") != mb.get("tv_sym"), g(b, "ytw") is None,
                                              g(b, "price") is None, -(g(b, "out") or 0), str(g(b, "sym"))))
                drop.update(g(b, "sym") for b in bl if b is not keep)
        if drop:
            r["bonds"] = [s for s in r["bonds"] if s[6] not in drop]
            st["tv_lines_merged"] += len(drop)
        kept = [b for b in fam_rows if g(b, "sym") not in drop]
        ids = set()
        for b in fam_rows:
            ids.update(str(x) for x in (g(b, "isin"), g(b, "cusip"), g(b, "sym")) if x)
        extras = [mb for key, mb in cbonds.items() if not (bond_ids(mb, key) & ids)]
        n_all = len(kept) + len(extras)
        srcs = Counter({"tv": len(kept)}) if kept else Counter()
        for mb in extras:
            srcs[mb.get("src") or "ibkr"] += 1
        n_priced = len(kept) + sum(1 for mb in extras if mb.get("price"))
        if not r and not extras:
            continue
        if not r:
            r = minimal_row(ck, comp, extras)
            rows[ck] = r
            st["new_rows"] += 1
        # aggregates over every bond, and slot 15 (convertible) on the TradingView tuples
        conv_of, n_conv, face, mats = {}, 0, 0.0, []
        for b in kept:
            mb = cbonds.get(fam_mb.get(g(b, "sym")))
            cv = bool(mb.get("conv")) if mb else conv_text(g(b, "desc"))
            conv_of[g(b, "sym")] = cv
            n_conv += cv
            if face_ok(num(g(b, "out")), g(b, "sym")):
                face += g(b, "out")
            if g(b, "maturity"):
                mats.append(str(g(b, "maturity"))[:10])
        for mb in extras:
            n_conv += bool(mb.get("conv"))
            if face_ok(num(mb.get("amount_usd")), mb.get("tv_sym")):
                face += mb["amount_usd"]
            if mb.get("maturity"):
                mats.append(str(mb["maturity"])[:10])
        for s in r["bonds"]:
            if len(s) == 15:
                cv = conv_of.get(s[6])
                if cv is None:
                    tb = tv_by_sym.get(s[6])
                    mb = cbonds.get(by_id.get(str(s[6]))) or (cbonds.get(by_id.get(str(g(tb, "isin")))) if tb else None)
                    cv = bool(mb.get("conv")) if mb else conv_text(g(tb, "desc") if tb else s[7])
                s.append(1 if cv else 0)
        slots = []
        for mb in extras:
            if mb.get("tv_sym") in tv_by_sym and mb.get("src") == "tv":
                s_ = _slot_tv(tv_by_sym[mb["tv_sym"]], ix, 1 if mb.get("price") else 0)
            else:
                s_ = _slot_master(mb, as_of)
            s_.append(1 if mb.get("conv") else 0)
            slots.append((s_, (mb.get("sources") or []) == ["firds"]))
        room = max(0, max_bonds - len(r["bonds"]))
        # cap order: TradingView-priced, priced, then bonds a broker / exchange also lists before register-only
        # (FIRDS-only) ones, larger first
        slots.sort(key=lambda t: (not (t[0][13] == "tv" and t[0][1] is not None), not t[0][14], t[1], -(t[0][10] or 0)))
        slots = [t[0] for t in slots]
        add = slots[:room]
        st["added"] += len(add)
        st["capped"] += len(slots) - len(add)
        if add:
            r["bonds"] = sorted(r["bonds"] + add, key=lambda s: (s[0] is None, s[0] if s[0] is not None else 0))
            st["rows_extended"] += 1
        r["n_all"], r["n_priced"] = n_all, n_priced
        r["sources"] = dict(srcs.most_common())
        r["n_conv"] = n_conv
        r["face_all"] = rnd(face, 0) if face else None
        r["mat_min_all"], r["mat_max_all"] = (min(mats), max(mats)) if mats else (None, None)
    info = {"as_of": master["meta"].get("as_of"), "generated": master["meta"].get("generated"),
            "n_companies": len(comps), "rows_extended": st["rows_extended"], "new_rows": st["new_rows"],
            "bonds_added": st["added"], "bonds_over_cap": st["capped"], "tv_lines_merged": st["tv_lines_merged"],
            "twin_merge": master["meta"].get("twin_merge"), "face_suspect": master["meta"].get("face_suspect"),
            "slots": "bonds tuple slot 13 = source (tv, ibkr, firds, tpex, bondcentral, sse, szse, hkex, jpx, sgx), "
                     "slot 14 = priced 0/1, slot 15 = convertible 0/1; non-TradingView bonds carry the ISIN (or exchange "
                     "code) in slot 6. One note listed under several ISINs (144A / Reg S / exchange twins) is one tuple. "
                     "Row: n_all = every known live bond, n_priced, n_conv, face_all (USD, register-error faces "
                     "> USD 20bn skipped), mat_min_all / mat_max_all (ISO), sources = {code: bonds}. Rows with tv = 0 "
                     "have no TradingView family (ratings blank)."}
    return rows, info


def minimal_row(ck, comp, extras):
    mats = sorted(str(mb["maturity"])[:10] for mb in extras if mb.get("maturity"))
    face = Counter()
    for mb in extras:
        face[mb.get("ccy") or "?"] += mb.get("amount_usd") or 1
    ccys = [c for c, _ in face.most_common() if c != "?"]
    outs = [mb["amount_usd"] for mb in extras if mb.get("amount_usd")]
    r = {"fam": None, "tv": 0, "name": (comp or {}).get("name"), "industry": None, "country": None, "ccys": ccys,
         "kind": "corporate", "mkt": None, "n": len(extras), "mat_min": mats[0] if mats else None,
         "mat_max": mats[-1] if mats else None, "n_subs": None, "bench": None, "bench_desc": None}
    for k in ("snp", "snp_l", "moodys", "moodys_l", "fitch", "fitch_l", "official", "official_l", "agency", "implied",
              "implied_l", "gap", "n_gs", "junk_dist", "split", "worst", "best", "dv01_usd", "gs_w", "gs_10y", "dts_w",
              "px_w", "px_rates_w", "px_credit_w", "dur_w", "ytw_w"):
        r[k] = None
    r.update({"n_actions": 0, "down_90": 0, "up_90": 0, "out": rnd(sum(outs), 0) if outs else None, "subs": [],
              "siblings": [], "snp_hist": [], "moodys_hist": [], "fitch_hist": [], "last_by": {},
              "main_ccy": ccys[0] if ccys else "USD", "actions": [], "bonds": [], "hist": 0})
    return r


# ----------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", default=str(SRC_DIR))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    doc, conflicts = build(Path(a.src), prev_path=Path(a.out))
    size = write_json(Path(a.out), doc)
    write_json(CONFLICTS, {"generated": doc["meta"]["generated"], "n": len(conflicts),
                           "note": "ISINs that sources tie to different Cockpit symbols; 'chosen' wins by "
                                   "tv_family > registry_code > ibkr_family (lei_group = FIRDS: listed-child "
                                   "corrections and bonds only FIRDS places); by '...:firds_disagrees' = kept "
                                   "against FIRDS, review", "rows": conflicts})
    m = doc["meta"]
    used = [k for k, v in m["sources"].items() if isinstance(v, dict) and v.get("used")]
    print(f"bond_master: {m['n_bonds']:,} bonds ({m['n_priced']:,} priced) for {m['n_companies']:,} companies from "
          f"{', '.join(used)}; dropped {m['dropped']}; {len(conflicts)} ck conflicts; {size / 1e6:.1f} MB -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
