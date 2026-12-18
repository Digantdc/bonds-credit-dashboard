"""bond_qa.py - QA gate: a candidate bond master + Company-view pack vs a reviewed baseline pack (bond-coverage B5).

Builds the master (pipeline/bond_master.py) and the pack rows (export_company_pack.py's own functions) IN MEMORY from
data/bond_sources/*.json plus any --with files (e.g. the staged data/bond_sources_staged/firds.json), so nothing the
nightly job or the website reads is touched. Pure file reads, no network.

1. Losses. Every bond of every baseline company that the candidate pack no longer shows on that company gets a reason
   (bond id = pack slot 6: TradingView symbol, ISIN, exchange code, CUSIP or IB:conid). A face the master nulls as a
   register error (flag face_suspect, > USD 20bn) is not a loss: the bond stays, only its amount is unknown (if that
   moves it past the 80-bond cap it is 'capped'):
     matured          it matured since the baseline was built (master drop 'matured')            explained
     dual_line        now on another line of the same company (dup_lines.json / A+H twin)        explained
     listed_child     now on a listed subsidiary: the new company's LEI sits under the old one's  explained
                      in GLEIF Level 2 (or the issuer LEI is the new company's own LEI)
     capped           still in the company's master list, outside the pack's 80-bond cap         explained
     merged_twin      now one bond with a line the company already shows (144A / Reg S, registered
                      or exchange-offer twin: same coupon, maturity, currency; since 2026-10-19 also
                      same amount = one note under several ISINs, and a family's TradingView lines of
                      one note collapsing onto one; the merged ids sit in bond.alt / bond.alt_ids)  explained
     moved            on another company for none of the reasons above                           UNEXPLAINED
     dropped:<why>    gone from the master (structured, under_usd50m, unjoined, ...)             UNEXPLAINED
   Since 2026-12-17 (lane dq-bonds) explain() names the lifecycle events behind a bond that a refreshed source stopped
   listing (left as dropped:missing / moved above), each only on evidence, and only from the pull the candidate came from:
     matured          gone everywhere and its maturity date has passed (refreshed lists drop expired lines)   explained
     redeemed         gone everywhere and its register says so: not on the ESMA/FCA FIRDS register any more,  explained
                      terminated on every venue or CALLED (on a past date) in the FIRDS name
                      (data/firds_work/firds.sqlite, only when it holds the candidate's own full file);
                      TPEx outstanding 0 or not in TPEx's issue datasets (state/bond_coverage/apac_cache/taiwan,
                      only when fetched the day the candidate was built).
                      Void when more than MASS_GONE of the register's live rows vanish at once (a partial pull)
     amount_cut       the register still lists it, with an issued amount cut below the USD 50M floor          explained
                      (partial conversion / buy-back)
     near_floor       dropped:under_usd50m: the live pack showed it at >= the master's live floor (LIVE_FLOOR x  explained
                      USD 50M, hysteresis since 12-18) and the same official amount (not USD) is worth NEAR_FLOOR..1x
                      of that and under the floor at today's FX - an FX move across the size rule, not a broken pull
     confirm_expired  a FIRDS gap-fill row (GLEIF ISIN map, no register lists it) no source re-confirmed within   explained
                      bond_master.GAP_CONFIRM_MAX_DAYS (12-18: confirmations used to ride forever)
     reclassified     the register still lists it, now under a CFI class the FIRDS source never keeps         explained
                      (DA asset-backed, DS/DE structured, ...: covered notes re-filed as DA on 12-12)
     same_terms       gone everywhere; the candidate brings the company a NEW id (in no live copy of the      explained
                      replaced files, not on the baseline row) with the same coupon, maturity and currency
                      (exchange offer, 144A -> registered, re-issue under a new ISIN)
     reattributed     moved to the company whose LEI group holds the FIRDS issuer LEI (not the old one's)     explained
     line_retired     moved off a Cockpit line that stopped trading (gone / merged / moved in sp500-dashboard   explained
                      line_status.json) to a trading line - its recorded successor when it has one
     dual_line        also: moved between two lines with the same LEI                                         explained
     dropped:ibkr_family_collapsed  the bond's IB issuer family kept < FAMILY_KEEP of its live lines (a     UNEXPLAINED
                      broken IBKR pull, e.g. a re-keyed issuer symbol), labelled so the report shows the cause
2. Attribution (FIRDS). Every bond the FIRDS register supplies: its issuer LEI must sit in the LEI group of the company
   that holds it (or of a same-company line) unless a TradingView family / registry decided the company first (listed
   as overrides, not errors); and no bond may sit with a listed parent when its issuer LEI (or a parent below the
   holder) is the LEI of another Cockpit company (a listed child). Bonds a TradingView issuer family files under the
   parent (the bonds build's family join, outside the master) are listed as tv_family_parent warnings.
PASS = no unexplained loss and no attribution error. Exit code 0 = pass, 1 = fail.

Usage: bond_qa.py [--baseline PACK] [--with FILE ...] [--as-of YYYY-MM-DD] [--json OUT] [--md OUT] [--quiet]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sqlite3
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bond_master as BM  # noqa: E402

ROOT = HERE.parent
BASELINE = ROOT / "state" / "bond_coverage" / "company_bonds.published_2026-10-14.json"
COMPANY_LEI = ROOT / "data" / "company_lei.json"
GROUPS = ROOT / "data" / "group_leis.json"
FIRDS_DB = ROOT / "data" / "firds_work" / "firds.sqlite"
EXPLAINED = ("matured", "dual_line", "listed_child", "capped", "merged_twin", "redeemed", "amount_cut", "same_terms",
             "reattributed", "line_retired", "reclassified", "near_floor", "confirm_expired")
KEEP_CFI = ("DB", "DC", "DT", "DW")       # the CFI classes firds_bonds.py keeps (bonds, convertibles, MTNs, warrants)
TPEX_RAW = ROOT / "state" / "bond_coverage" / "apac_cache" / "taiwan"
LINE_STATUS = ROOT.parent / "sp500-dashboard" / "data" / "run_state" / "line_status.json"
NOT_TRADING = {"gone", "merged", "moved"}  # line_status states of a line that stopped trading ('halted' is a pause)
NEAR_FLOOR = 0.9                          # under_usd50m after an FX move of <= 10% from the live pack's USD face
OFFICIAL_FILES = ("firds", "taiwan", "india", "china", "hongkong", "japan", "singapore")   # sources with amounts
MASS_GONE, MASS_GONE_MIN = 0.02, 40       # register removals above max(40, 2% of its live rows) at once = partial pull
FAMILY_KEEP = 0.5                         # an IB issuer family keeping less than half its live lines = a broken pull
FIRDS_ON_REGISTER = ("esma", "fca", "esma+fca")   # FIRDS gap-fill rows (src gleif+tv / gleif+ibkr) never were on it
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
DATE_RE = re.compile(r"\b(\d{1,2})-(" + "|".join(MONTHS) + r")-(\d{4})\b")
CALLED_RE = re.compile(r"\bCALLED\b(?:\s+(\d{1,2})/(\d{1,2})/(\d{2,4}))?", re.I)
SPOTS = ["CRWV", "F", "SUN", "ET", "373220.KS", "051910.KS", "H78.SI", "J36.SI", "VSNT", "CMCSA", "NGG", "7203.T",
         "BMW.DE", "HSBA.L", "SIE.DE", "AVB", "EQR", "600036.SS", "0133.HK", "ROL", "600029.SS"]


def read_json(p, default=None):
    return BM.read_json(Path(p), default)


# ----------------------------------------------------------------------------- candidate
def pack_rows(master: dict) -> tuple[dict, dict]:
    """the Company-view pack rows export_company_pack.py would write for this master (nothing is written), and per
    row the ids of its TradingView family's listed bonds (ISIN, CUSIP, symbol: what merge_into_pack dedupes on)."""
    import export_company_pack as E
    issuers = E.load("issuers.json")
    best = E.choose_families(issuers["rows"])
    bonds, actions = E.load("bonds.json"), E.load("actions.json")
    hist_names = {p.stem for p in E.C.WEBHIST.glob("*.json") if not p.stem.startswith("_")}
    rows = E.build_rows(best, bonds, actions, hist_names)
    ix = {c: k for k, c in enumerate(bonds.get("cols", []))}
    fam_ids = defaultdict(set)
    for b in bonds.get("rows", []):
        fam_ids[b[ix["fam"]]].update(str(b[ix[k]]) for k in ("isin", "cusip", "sym") if k in ix and b[ix[k]])
    rows, _ = BM.merge_into_pack(rows, bonds, issuers["meta"].get("as_of"), master, E.MAX_BONDS)
    return rows, {ck: fam_ids.get(r.get("fam"), set()) for ck, r in rows.items()}


def candidate(src_dir: Path = BM.SRC_DIR, extra=(), as_of: str | None = None):
    """(master, conflicts, trace, pack rows, TV-family ids per row) from src_dir/*.json plus extra files (an extra
    file replaces the same-named source)."""
    trace: dict = {}
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        for p in [*sorted(Path(src_dir).glob("*.json")), *[Path(x) for x in extra]]:
            dst = d / p.name
            if dst.is_symlink() or dst.exists():
                dst.unlink()
            dst.symlink_to(p.resolve())
        master, conflicts = BM.build(d, as_of=as_of, log=lambda *a: None, trace=trace, lei_dir=COMPANY_LEI.parent,
                                     prev_path=BM.OUT)       # the floor's hysteresis follows the master the site shows
    rows, fam_ids = pack_rows(master)
    return master, conflicts, trace, rows, fam_ids


# ----------------------------------------------------------------------------- GLEIF helpers
def load_rr(db: Path = FIRDS_DB):
    """child -> direct parent, parent -> children (direct + ultimate) from the parsed GLEIF Level 2 table."""
    up, down = {}, defaultdict(set)
    if not Path(db).exists():
        return up, down
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        for c, p, k in con.execute("SELECT child, parent, kind FROM rr"):
            if c == p:
                continue
            down[p].add(c)
            if k != "U":
                up.setdefault(c, p)
    except sqlite3.OperationalError:
        pass
    finally:
        con.close()
    return up, down


def descendants(lei, down, limit=20000):
    seen, stack = set(), [lei]
    while stack and len(seen) < limit:
        for c in down.get(stack.pop(), ()):
            if c not in seen and c != lei:
                seen.add(c)
                stack.append(c)
    return seen


# ----------------------------------------------------------------------------- checks
def bond_index(master: dict) -> dict:
    idx = {}
    for ck, c in master["companies"].items():
        for key, b in c["bonds"].items():
            for x in (key, b.get("isin"), b.get("cusip"), b.get("local_code"), b.get("tv_sym"), *(b.get("alt") or ()),
                      *(b.get("alt_ids") or ()), ("IB:" + str(b["conid"])) if b.get("conid") else None):
                if x:
                    idx.setdefault(str(x), (ck, key))
    return idx


def losses(base_rows: dict, rows: dict, master: dict, trace: dict, pairs, lei_of: dict, down, fam_ids=None) -> list[dict]:
    idx = bond_index(master)
    dropped = {}
    for d in trace.get("dropped") or ():
        for x in d["ids"]:
            dropped.setdefault(x, d)
    out = []
    for ck, r in sorted(base_rows.items()):
        have = {b[6] for b in (rows.get(ck) or {}).get("bonds") or []}
        for b in r.get("bonds") or []:
            x = b[6]
            if x in have:
                continue
            hit = idx.get(str(x))
            rec = {"ck": ck, "id": x, "desc": b[7], "src": b[13] if len(b) > 13 else "tv"}
            if hit and hit[0] == ck:
                mb = master["companies"][ck]["bonds"][hit[1]]
                mids = {str(v) for v in (hit[1], mb.get("isin"), mb.get("cusip"), mb.get("tv_sym"), mb.get("local_code"),
                                         *(mb.get("alt") or ()), *(mb.get("alt_ids") or ())) if v} - {str(x)}
                shown = mids & (have | (fam_ids or {}).get(ck, set()))
                rec.update(reason="merged_twin" if shown else "capped", n_all=(rows.get(ck) or {}).get("n_all"),
                           **({"now": sorted(shown)[0]} if shown else {}))
            elif hit:
                new = hit[0]
                mb = master["companies"][new]["bonds"][hit[1]]
                rec.update(to=new, ck_by=mb.get("ck_by"), sources=mb.get("sources"))
                lo, ln_ = lei_of.get(ck), lei_of.get(new)
                if new in pairs.get(ck, ()):
                    rec["reason"] = "dual_line"
                elif mb.get("ck_by") == "lei_group:listed_child" or (
                        lo and ln_ and ln_ != lo and ln_ in descendants(lo, down)):
                    rec["reason"] = "listed_child"
                else:
                    rec["reason"] = "moved"
            elif str(x) in dropped:
                d = dropped[str(x)]
                rec.update(reason=d["reason"] if d["reason"] in ("matured", "confirm_expired") else "dropped:" + d["reason"],
                           cks=d.get("cks"))
            else:
                rec["reason"] = "dropped:missing"
            out.append(rec)
    return out


def desc_maturity(desc) -> str | None:
    """ISO date of the last DD-MON-YYYY in a pack description ('4.5% 15-JUL-2027', 'BperBanca FRN · 28-OCT-2028')."""
    m = list(DATE_RE.finditer(str(desc or "").upper()))
    if not m:
        return None
    d, mon, y = m[-1].groups()
    try:
        return dt.date(int(y), MONTHS.index(mon) + 1, int(d)).isoformat()
    except ValueError:
        return None


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def called_on(name: str, as_of: str) -> str | None:
    """'... CALLED 11/1/26 @100' -> the call date when it has passed (or carries no date); None = not called yet."""
    m = CALLED_RE.search(name or "")
    if not m:
        return None
    if not m.group(1):
        return "undated"
    mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        day = dt.date(y + 2000 if y < 100 else y, mo, d).isoformat()
    except ValueError:
        return "undated"
    return day if day <= as_of else None


def row_ids(r: dict) -> list:
    return [str(x) for x in (r.get("isin"), r.get("cusip"), r.get("local_code"), r.get("twin"),
                             ("IB:" + str(r["conid"])) if r.get("conid") else None) if x]


def live_lines(src_dir: Path, names, ids: set) -> tuple[dict, dict]:
    """id -> [(file, row)] for ids in the live source files a candidate replaces (what the control reads), and the
    row count of each of those files."""
    out, n = defaultdict(list), {}
    for name in names:
        rows = (read_json(Path(src_dir) / f"{name}.json") or {}).get("rows") or []
        n[name] = len(rows)
        for r in rows:
            for x in (r.get("isin"), r.get("cusip"), r.get("local_code"),
                      ("IB:" + str(r["conid"])) if r.get("conid") else None):
                if x and str(x) in ids:
                    out[str(x)].append((name, r))
    return out, n


def file_ids(paths) -> set:
    """every id (ISIN, CUSIP, exchange code, twin, IB:conid) the rows of these source files carry."""
    out = set()
    for p in paths:
        for r in (read_json(p) or {}).get("rows") or []:
            out.update(row_ids(r))
    return out


def official_amounts(paths: dict, ids: set) -> dict:
    """id -> (amount, ccy, file) from the first official source file (OFFICIAL_FILES order) whose row carries it."""
    out = {}
    for name in OFFICIAL_FILES:
        p = paths.get(name)
        if not p or not ids - set(out):
            continue
        for r in (read_json(p) or {}).get("rows") or []:
            a, c = _num(r.get("amount")), r.get("amount_ccy") or r.get("ccy")
            if not a or not c:
                continue
            for x in row_ids(r):
                if x in ids and x not in out:
                    out[x] = (a, c, name)
    return out


def ib_families(path) -> Counter:
    """lines per IB issuer family (issuer_key) in an ibkr.json."""
    return Counter(r.get("issuer_key") for r in (read_json(path) or {}).get("rows") or [] if r.get("issuer_key"))


def firds_register(isins, as_of: str, full_date, db: Path = FIRDS_DB) -> dict:
    """ISIN -> (absent | terminated | called | listed, detail) from the parsed ESMA/FCA register - only when the DB holds
    the candidate's own full file (its esma_full_date); {} otherwise."""
    if not isins or not full_date or not Path(db).exists():
        return {}
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    out = {}
    try:
        meta = dict(con.execute("SELECT k, v FROM meta"))
        try:
            have = json.loads(meta.get("esma_full_date") or "null")
        except ValueError:
            have = meta.get("esma_full_date")
        if str(have) != str(full_date):
            return {}
        for i in sorted(isins):
            recs = [r for r in (con.execute(f"SELECT name, amt, amt_ccy, ccy FROM inst_{s} WHERE isin=?", (i,)).fetchone()
                                for s in ("esma", "fca")) if r]
            if not recs:
                out[i] = ("absent", f"no longer on the ESMA/FCA FIRDS register (full file {have})")
                continue
            terms = [t for s in ("esma", "fca") for (t,) in con.execute(f"SELECT term FROM venue_{s} WHERE isin=?", (i,))]
            name = next((r[0] for r in recs if r[0]), "") or ""
            if terms and all(t and t[:10] <= as_of for t in terms):
                out[i] = ("terminated", f"FIRDS: trading terminated on every venue by {max(terms)[:10]}")
            elif called_on(name, as_of):
                out[i] = ("called", f"FIRDS name: {name[:80]}")
            else:
                amt = next((r[1] for r in recs if r[1]), None)
                cfi = next((r[0] for r in (con.execute(f"SELECT cfi FROM inst_{s} WHERE isin=?", (i,)).fetchone()
                                           for s in ("esma", "fca")) if r and r[0]), None)
                out[i] = ("listed", {"amt": amt, "ccy": next(((r[2] or r[3]) for r in recs if r[1]), None), "cfi": cfi})
    except sqlite3.OperationalError:
        return {}
    finally:
        con.close()
    return out


def tpex_register(codes, generated, raw: Path = TPEX_RAW) -> dict:
    """TPEx bond code -> (outstanding_zero | absent, detail) from the raw issue datasets of the candidate's own pull
    (apac_cache/taiwan, every file fetched the day the candidate was generated); {} when the cache is another pull's."""
    files = sorted(Path(raw).glob("*.json"))
    day = str(generated or "")[:10]
    if not codes or not files or not day:
        return {}
    seen, days = defaultdict(list), set()
    for p in files:
        d = read_json(p) or {}
        days.add(str(d.get("fetched") or "")[:10])
        for r in d.get("data") or []:
            if isinstance(r, dict) and str(r.get("BondCode") or "").strip():
                seen[str(r["BondCode"]).strip()].append(r)
    if days != {day}:
        return {}
    out = {}
    for c in codes:
        hits = seen.get(c)
        if not hits:
            out[c] = ("absent", f"no longer in TPEx's bond issue datasets ({day})")
            continue
        outs = [_num(r.get("OutstandingAmount")) for r in hits if "OutstandingAmount" in r]
        if outs and all(v is not None and v <= 0 for v in outs):
            out[c] = ("outstanding_zero", f"TPEx outstanding 0 ({hits[0].get('Date') or day})")
    return out


def explain(lost: list, base_rows: dict, master: dict, as_of: str, src_dir: Path = BM.SRC_DIR, extra=(),
            lei_of: dict | None = None, groups: dict | None = None, issuer: dict | None = None,
            cand_meta: dict | None = None, firds_db: Path = FIRDS_DB, tpex_raw: Path = TPEX_RAW,
            line_status: Path | None = LINE_STATUS) -> Counter:
    """Name, in place, the lifecycle event behind losses() rows left as dropped:missing / moved - each only on the
    evidence listed in the module docstring (rec['evidence'] says which). Returns the counts it changed."""
    lei_of, groups, issuer, cand_meta = lei_of or {}, groups or {}, issuer or {}, cand_meta or {}
    st = ((read_json(line_status) or {}).get("rows") or {}) if line_status and Path(line_status).exists() else {}
    done = Counter()

    def grp(ck):
        return groups.get(lei_of.get(ck)) or {}
    for x in lost:                                            # moves
        if x["reason"] != "moved":
            continue
        frm, to = x["ck"], x.get("to")
        s, lf, iss = st.get(frm) or {}, lei_of.get(frm), issuer.get(str(x["id"]))
        if lf and lf == lei_of.get(to):
            x.update(reason="dual_line", evidence=f"{frm} and {to} share LEI {lf}")
        elif s.get("st") in NOT_TRADING and (st.get(to) or {}).get("st") not in NOT_TRADING \
                and s.get("to") in (None, "", to):
            x.update(reason="line_retired", evidence=f"{frm} stopped trading {s.get('last')} ({s['st']}"
                                                     + (f" -> {s['to']}" if s.get("to") else "") + ")")
        elif iss and iss in grp(to) and iss not in grp(frm):
            x.update(reason="reattributed", evidence=f"FIRDS issuer LEI {iss} sits in {to}'s LEI group, not {frm}'s")
        else:
            continue
        done[x["reason"]] += 1
    files = {Path(p).name[:-5]: Path(p) for p in extra if str(p).endswith(".json")}
    fx = {c: v[0] for c, v in ((master.get("meta") or {}).get("fx") or {}).items() if v}
    small = [x for x in lost if x["reason"] == "dropped:under_usd50m"]
    if small and fx:                                          # the master's size rule on FX noise
        paths = {n: files.get(n) or Path(src_dir) / f"{n}.json" for n in OFFICIAL_FILES}
        amts = official_amounts(paths, {str(x["id"]) for x in small})
        for x in small:
            a = amts.get(str(x["id"]))
            face = next((_num(b[10]) for b in (base_rows.get(x["ck"]) or {}).get("bonds") or []
                         if str(b[6]) == str(x["id"]) and len(b) > 10), None)      # slot 10 = out USD (live pack)
            if not a or a[1] == "USD" or a[1] not in fx or not face:
                continue
            usd = a[0] * fx[a[1]]
            if NEAR_FLOOR * face <= usd < min(face, BM.MIN_USD) and face >= BM.LIVE_FLOOR * BM.MIN_USD:
                x.update(reason="near_floor", evidence=f"{a[2]} amount {a[0]:,.0f} {a[1]}: USD {face / 1e6:,.2f}M in the "
                                                       f"live pack, USD {usd / 1e6:,.2f}M at today's FX (floor "
                                                       f"{BM.MIN_USD / 1e6:.0f}M)")
                done["near_floor"] += 1
    miss = [x for x in lost if x["reason"] == "dropped:missing"]
    if not miss:
        return done
    lines, n_live = live_lines(src_dir, sorted(files), {str(x["id"]) for x in miss}) if files else ({}, {})
    fam_live = ib_families(Path(src_dir) / "ibkr.json") if "ibkr" in files else Counter()
    fam_cand = ib_families(files["ibkr"]) if "ibkr" in files else Counter()
    new_ids = None                                            # ids the candidate files bring that no live copy has
    want_firds, want_tpex = set(), set()
    for x in miss:
        for name, r in lines.get(str(x["id"])) or ():
            if name == "firds" and r.get("src") in FIRDS_ON_REGISTER and r.get("isin"):
                want_firds.add(r["isin"])
            elif name == "taiwan" and (r.get("local_code") or r.get("isin")):
                want_tpex.add(str(r.get("local_code") or r.get("isin")))
    reg_f = firds_register(want_firds, as_of, (cand_meta.get("firds") or {}).get("esma_full_date"), firds_db) \
        if "firds" in files else {}
    reg_t = tpex_register(want_tpex, (cand_meta.get("taiwan") or {}).get("generated"), tpex_raw) \
        if "taiwan" in files else {}
    comp = master.get("companies") or {}
    redeemed_by = defaultdict(list)
    for x in miss:
        ls = lines.get(str(x["id"])) or []
        r0 = ls[0][1] if ls else {}
        mat = next((r.get("maturity") for _, r in ls if r.get("maturity")), None) or desc_maturity(x.get("desc"))
        if mat and str(mat)[:10] <= as_of:
            x.update(reason="matured", evidence=f"matured {str(mat)[:10]}; the refreshed source no longer lists it")
            done["matured"] += 1
            continue
        if not ls:
            continue
        why = None
        for name, r in ls:
            if name == "firds" and r.get("isin") in reg_f:
                kind, det = reg_f[r["isin"]]
                if kind in ("absent", "terminated", "called"):
                    why = ("redeemed", det, "firds")
                elif kind == "listed" and det.get("cfi") and det["cfi"][:2] not in KEEP_CFI:
                    why = ("reclassified", f"FIRDS now classes it CFI {det['cfi']} (outside the kept bond classes "
                                           f"{'/'.join(KEEP_CFI)})", "firds")
                elif kind == "listed" and det.get("amt") and det.get("ccy") in fx:
                    usd, was = det["amt"] * fx[det["ccy"]], _num(r.get("amount"))
                    if usd < BM.MIN_USD and was and det["amt"] < was and det["ccy"] == (r.get("amount_ccy") or r.get("ccy")):
                        why = ("amount_cut", f"FIRDS issued amount {was:,.0f} -> {det['amt']:,.0f} {det['ccy']} "
                                             f"(USD {usd / 1e6:,.1f}M < {BM.MIN_USD / 1e6:.0f}M floor)", "firds")
            elif name == "taiwan" and str(r.get("local_code") or r.get("isin")) in reg_t:
                why = ("redeemed", reg_t[str(r.get("local_code") or r.get("isin"))][1], "taiwan")
            elif name == "ibkr" and r.get("issuer_key"):
                k = r["issuer_key"]
                if fam_live[k] >= 2 and fam_cand[k] < FAMILY_KEEP * fam_live[k]:
                    why = ("dropped:ibkr_family_collapsed", f"IB issuer family {k}: {fam_live[k]} -> {fam_cand[k]} lines", "ibkr")
            if why:
                break
        if why is None:
            cpn, ccy = _num(r0.get("coupon")), r0.get("ccy")
            base_ids = {str(b[6]) for b in (base_rows.get(x["ck"]) or {}).get("bonds") or []}
            if cpn is not None and mat and ccy:
                if new_ids is None:
                    new_ids = file_ids(files.values()) - file_ids(Path(src_dir) / f"{n}.json" for n in files)
                for key, b in ((comp.get(x["ck"]) or {}).get("bonds") or {}).items():
                    ids = BM.bond_ids(b, key)
                    if b.get("coupon") is not None and round(b["coupon"], 4) == round(cpn, 4) and \
                            str(b.get("maturity") or "")[:10] == str(mat)[:10] and b.get("ccy") == ccy and \
                            not (ids & base_ids) and ids & new_ids:
                        why = ("same_terms", f"the candidate brings {key}: {cpn:g}% {str(mat)[:10]} {ccy}, an id "
                                             f"no live source file had", None)
                        break
        if why:
            x.update(reason=why[0], evidence=why[1])
            if why[0] == "redeemed":
                redeemed_by[why[2]].append(x)
            done[why[0]] += 1
    for name, xs in redeemed_by.items():                     # a register losing this much at once is a partial pull
        cap = max(MASS_GONE_MIN, MASS_GONE * n_live.get(name, 0))
        if len(xs) > cap:
            for x in xs:
                x.update(reason="dropped:missing", evidence=f"register evidence void: {len(xs)} {name} removals at once "
                                                            f"(> {cap:.0f}) looks like a partial pull")
            done["redeemed"] -= len(xs)
    return done


def attribution(master: dict, firds_rows: list, lei_of: dict, groups: dict, pairs, up) -> dict:
    issuer = {}
    for r in firds_rows:
        if r.get("isin") and r.get("issuer_key"):
            issuer.setdefault(r["isin"], r["issuer_key"])
    # match "carried" (firds_bonds.py, 12-17): a register bond whose issuer LEI GLEIF links to no listed group and no
    # Level 2 parent keeps the company of the promoted file - outside the group by construction, so listed apart
    carried = {r["isin"] for r in firds_rows if r.get("isin") and r.get("match") == "carried"}
    kept_by_carry = []
    listed = defaultdict(set)
    for s, v in lei_of.items():
        listed[v].add(s)
    errors, overrides, tv_parent, n = [], [], [], 0
    for ck, c in master["companies"].items():
        cks = {ck} | set(pairs.get(ck, ()))
        own = {lei_of[s] for s in cks if s in lei_of}
        grp = set().union(*(set(groups.get(x) or {}) for x in own)) if own else set()
        for key, b in c["bonds"].items():
            if "firds" not in (b.get("sources") or ()):
                continue
            n += 1
            iss = next((issuer[i] for i in [b.get("isin"), *(b.get("alt") or ())] if i in issuer), None)
            if not iss:
                continue
            rec = {"ck": ck, "isin": b.get("isin"), "issuer_lei": iss, "ck_by": b.get("ck_by")}
            # listed child: the issuer (or a direct parent on the way up to the holder) is another company's LEI
            path, x = [], iss
            for _ in range(25):
                if x in own or x is None:
                    break
                path.append(x)
                x = up.get(x)
            kids = sorted({s for p in path for s in listed.get(p, ()) if s not in cks})
            by = str(b.get("ck_by") or "")
            if kids and (x in own or iss in grp):
                if by.startswith("tv_family"):    # TradingView's issuer family files it under the parent (build.py)
                    tv_parent.append(dict(rec, listed_child=kids))
                else:
                    errors.append(dict(rec, error="listed_parent", listed_child=kids))
                continue
            if iss in grp:
                continue
            if by.startswith(("tv_family", "registry_code", "ibkr_family")):
                overrides.append(rec)            # a higher-precedence source (or the pre-FIRDS line) decided the company
            elif any(i in carried for i in [b.get("isin"), *(b.get("alt") or ())]):
                kept_by_carry.append(rec)
            else:
                errors.append(dict(rec, error="issuer_not_in_group"))
    return {"firds_bonds": n, "errors": errors, "overrides": overrides, "tv_family_parent": tv_parent,
            "carried": kept_by_carry}


def coverage(rows: dict, base_rows: dict, uni: dict) -> dict:
    reg = lambda s: (uni.get(s) or {}).get("region") or "?"          # noqa: E731
    out = defaultdict(lambda: {"before": 0, "after": 0, "bonds_before": 0, "bonds_after": 0})
    for s, r in base_rows.items():
        out[reg(s)]["before"] += 1
        out[reg(s)]["bonds_before"] += r.get("n_all") or len(r.get("bonds") or [])
    for s, r in rows.items():
        out[reg(s)]["after"] += 1
        out[reg(s)]["bonds_after"] += r.get("n_all") or len(r.get("bonds") or [])
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["after"]))


def run(baseline: Path = BASELINE, extra=(), as_of=None, src_dir: Path = BM.SRC_DIR) -> dict:
    base = read_json(baseline)
    base_rows = base["rows"]
    master, conflicts, trace, rows, fam_ids = candidate(src_dir, extra, as_of)
    uni = {r["symbol"]: r for r in (read_json(BM.UNIVERSE) or {}).get("rows", [])}
    pairs = BM.same_company(uni, read_json(BM.DUP_LINES), BM.load_leis(COMPANY_LEI.parent))
    lei_of = {s: v["lei"] for s, v in (read_json(COMPANY_LEI) or {}).items() if v.get("lei")}
    groups = read_json(GROUPS) or {}
    up, down = load_rr()
    lost = losses(base_rows, rows, master, trace, pairs, lei_of, down, fam_ids)
    firds_rows, firds_meta = [], {}
    for p in [Path(x) for x in extra] + [src_dir / "firds.json"]:
        if p.name == "firds.json" and p.exists():
            doc = read_json(p) or {}
            firds_rows, firds_meta = doc.get("rows") or [], doc.get("meta") or {}
            break
    srcs = master["meta"].get("sources") or {}
    issuer = {r["isin"]: r["issuer_key"] for r in firds_rows if r.get("isin") and r.get("issuer_key")}
    explained = explain(lost, base_rows, master, master["meta"]["as_of"], src_dir, extra, lei_of, groups, issuer,
                        {"firds": firds_meta, "taiwan": srcs.get("taiwan") or {}})
    attr = attribution(master, firds_rows, lei_of, groups, pairs, up) if firds_rows else {
        "firds_bonds": 0, "errors": [], "overrides": [], "tv_family_parent": []}
    unexplained = [x for x in lost if x["reason"] not in EXPLAINED]
    by_co = defaultdict(Counter)
    for x in lost:
        by_co[x["ck"]][x["reason"]] += 1
    spots = {}
    for s in SPOTS:
        a, b = base_rows.get(s) or {}, rows.get(s) or {}
        spots[s] = {"before": a.get("n_all", len(a.get("bonds") or [])) if a else 0,
                    "after": b.get("n_all", len(b.get("bonds") or [])) if b else 0,
                    "shown_after": len(b.get("bonds") or []), "sources": b.get("sources")}
    return {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "baseline": baseline.name, "extra": [Path(x).name for x in extra], "as_of": master["meta"]["as_of"],
            "pass": not unexplained and not attr["errors"],
            "master": {**{k: master["meta"][k] for k in ("n_companies", "n_bonds", "n_priced", "dropped", "n_conflicts")},
                       **{k: master["meta"].get(k) for k in ("twin_merge", "face_suspect", "n_conv")}},
            "rows": {"before": len(base_rows), "after": len(rows)},
            "losses": {"n": len(lost), "companies": len(by_co), "by_reason": dict(Counter(x["reason"] for x in lost)),
                       "unexplained": len(unexplained), "by_company": {k: dict(v) for k, v in sorted(by_co.items())},
                       "explained_by_evidence": dict(+explained), "rows": lost},
            "attribution": {"firds_bonds": attr["firds_bonds"], "errors": len(attr["errors"]),
                            "overrides": len(attr["overrides"]), "error_rows": attr["errors"][:200],
                            "override_rows": attr["overrides"][:300], "tv_family_parent": attr["tv_family_parent"],
                            "carried": len(attr.get("carried") or ()), "carried_rows": (attr.get("carried") or [])[:200]},
            "coverage": coverage(rows, base_rows, uni), "spots": spots, "moves": trace.get("moved_n")}


def md(rep: dict) -> str:
    L = [f"# Bond master QA vs `{rep['baseline']}` — {'PASS' if rep['pass'] else 'FAIL'}\n",
         f"Generated {rep['generated']}; master as_of {rep['as_of']}; extra sources: {', '.join(rep['extra']) or 'none'}. "
         f"Master {rep['master']['n_bonds']:,} bonds / {rep['master']['n_companies']:,} companies; pack rows "
         f"{rep['rows']['before']:,} -> {rep['rows']['after']:,}.\n",
         f"## Losses: {rep['losses']['n']} bonds at {rep['losses']['companies']} companies, unexplained "
         f"**{rep['losses']['unexplained']}** — {rep['losses']['by_reason']}\n"]
    for x in rep["losses"]["rows"]:
        L.append(f"- {x['ck']} `{x['id']}` {x.get('desc') or ''}: **{x['reason']}**"
                 + (f" -> {x['to']} ({x.get('ck_by')})" if x.get("to") else "")
                 + (f" — {x['evidence']}" if x.get("evidence") else ""))
    a = rep["attribution"]
    L.append(f"\n## FIRDS attribution: {a['firds_bonds']:,} FIRDS bonds, errors **{a['errors']}**, "
             f"overrides by a higher-precedence source {a['overrides']}\n")
    for e in a["error_rows"][:40]:
        L.append(f"- {e['ck']} {e['isin']} issuer {e['issuer_lei']}: {e['error']} {e.get('listed_child') or ''}")
    tvp = Counter((e["ck"], ",".join(e["listed_child"])) for e in a.get("tv_family_parent") or ())
    if tvp:
        L.append("\nWarnings - a TradingView issuer family files a listed child's bonds under the parent (bonds build "
                 "family join; the master keeps TradingView precedence): "
                 + ", ".join(f"{p} <- {c} ({n})" for (p, c), n in sorted(tvp.items())))
    L.append("\n## Companies with bonds (pack rows) and bonds (n_all), by market\n")
    L.append("| Market | Rows before | Rows after | Bonds before | Bonds after |\n|---|---:|---:|---:|---:|")
    for k, v in rep["coverage"].items():
        L.append(f"| {k} | {v['before']:,} | {v['after']:,} | {v['bonds_before']:,} | {v['bonds_after']:,} |")
    L.append("\n## Spot checks (n_all before -> after, shown after)\n")
    for s, v in rep["spots"].items():
        L.append(f"- {s}: {v['before']} -> {v['after']} (shown {v['shown_after']}) {v['sources'] or ''}")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--baseline", default=str(BASELINE))
    ap.add_argument("--with", dest="extra", action="append", default=[], help="extra source file (e.g. staged firds.json)")
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--md", default=None)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    rep = run(Path(a.baseline), a.extra, a.as_of)
    if a.json:
        BM.write_json(Path(a.json), rep)
    if a.md:
        Path(a.md).write_text(md(rep), encoding="utf-8")
    lo, at = rep["losses"], rep["attribution"]
    print(f"bond_qa: {'PASS' if rep['pass'] else 'FAIL'} - losses {lo['n']} bonds / {lo['companies']} companies "
          f"{lo['by_reason']}, unexplained {lo['unexplained']}; FIRDS attribution errors {at['errors']} "
          f"(overrides {at['overrides']}); rows {rep['rows']['before']} -> {rep['rows']['after']}")
    if not a.quiet:
        for x in lo["rows"]:
            if x["reason"] not in EXPLAINED:
                print("  ", json.dumps(x, ensure_ascii=False)[:300])
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
