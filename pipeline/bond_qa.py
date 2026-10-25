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
EXPLAINED = ("matured", "dual_line", "listed_child", "capped", "merged_twin")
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
        master, conflicts = BM.build(d, as_of=as_of, log=lambda *a: None, trace=trace, lei_dir=COMPANY_LEI.parent)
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
                rec.update(reason="matured" if d["reason"] == "matured" else "dropped:" + d["reason"], cks=d.get("cks"))
            else:
                rec["reason"] = "dropped:missing"
            out.append(rec)
    return out


def attribution(master: dict, firds_rows: list, lei_of: dict, groups: dict, pairs, up) -> dict:
    issuer = {}
    for r in firds_rows:
        if r.get("isin") and r.get("issuer_key"):
            issuer.setdefault(r["isin"], r["issuer_key"])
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
            else:
                errors.append(dict(rec, error="issuer_not_in_group"))
    return {"firds_bonds": n, "errors": errors, "overrides": overrides, "tv_family_parent": tv_parent}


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
    firds_rows = []
    for p in [Path(x) for x in extra] + [src_dir / "firds.json"]:
        if p.name == "firds.json" and p.exists():
            firds_rows = (read_json(p) or {}).get("rows") or []
            break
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
                       "rows": lost},
            "attribution": {"firds_bonds": attr["firds_bonds"], "errors": len(attr["errors"]),
                            "overrides": len(attr["overrides"]), "error_rows": attr["errors"][:200],
                            "override_rows": attr["overrides"][:300], "tv_family_parent": attr["tv_family_parent"]},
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
                 + (f" -> {x['to']} ({x.get('ck_by')})" if x.get("to") else ""))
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
