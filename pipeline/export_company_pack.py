"""Company pack for the cockpit's Company view (the bonds dashboard's Issuer page, ported).

Reads ONLY the already-built bonds feeds in web/data (issuers.json, bonds.json, actions.json, curve.json,
hist/) - no TradingView calls - and writes into the cockpit's web/data:
  company_bonds.json          one row per cockpit symbol: ratings block, rating histories, last actions,
                              the family's bond curve points, weighted metrics, plus the curve/calibration
                              block the "rated peers" line needs
  bonds_hist/<symbol>.json    copies of the bond-vs-stock history files, keyed by COCKPIT symbol
  bonds_hist/_us10y.json, bonds_hist/_index.json {as_of, tickers}
Symbol mapping: the same rule as build.py export_cockpit() - `ck` on the issuer row (written by
tag_cockpit/join_families at build time) and, when several families share a stock, the largest corporate
family by outstanding. The rule is replicated here verbatim rather than imported: it is inline in
export_cockpit(), and importing build.py would pull the scanner modules in. The result is cross-checked
against by_symbol.json on every run.
Bonds tab fix (2026-10-19): after the bond-master merge every bond tuple carries slot 15 (convertible 0/1, from
bond_master.merge_into_pack) and slots 16-17 (OUR estimated yield to maturity and its spread over the currency's
government curve, pipeline/bond_yield.py) for priced fixed-rate bullets TradingView gives no yield; slot 1 stays
TradingView's own. TradingView's coupon frequency comes from the newest raw pull in data/raw (a file read).
Usage: export_company_pack.py [--hist-only]      (--hist-only refreshes the bonds_hist copies only)
"""
import datetime as dt
import json
import re
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C          # noqa: E402
import bond_yield as Y      # noqa: E402

COCKPIT_DIR = C.ROOT.parent / "sp500-dashboard"
OUT_DIR = COCKPIT_DIR / "web" / "data"
HIST_OUT = OUT_DIR / "bonds_hist"

# mirrors web/app.js CCY_GOV: currency -> [TVC country prefix in curve.json `curves`, curve name, long name]
CCY_GOV = {
    "USD": ["US", "Treasury curve", "US Treasuries"], "EUR": ["DE", "Bund curve", "German Bunds"],
    "GBP": ["GB", "Gilt curve", "UK gilts"], "CHF": ["CH", "Swiss Confederation curve", "Swiss Confederation bonds"],
    "SEK": ["SE", "Swedish government curve", "Swedish government bonds"],
    "NOK": ["NO", "Norwegian government curve", "Norwegian government bonds"],
    "DKK": ["DK", "Danish government curve", "Danish government bonds"],
    "AUD": ["AU", "Australian government curve", "Australian government bonds"],
    "CAD": ["CA", "Canadian government curve", "Canadian government bonds"],
}
BUCKET_MID = {"1-3y": 2, "3-7y": 5, "7-15y": 11, "15-30y": 22.5}   # mirrors web/app.js BUCKET_MID
MAX_BONDS, MAX_ACTIONS, MAX_SUBS = 80, 12, 8
# bond-coverage B4 (2026-10-14): data/bond_master.json (pipeline/bond_master.py) adds every bond the TradingView family
# lacks. While state/bond_coverage/MERGE_HOLD exists the live pack stays TradingView-only and the merged pack is written
# to MERGE_STAGE for review; delete the hold file to publish the merge with the next export.
BOND_MASTER = C.ROOT / "data" / "bond_master.json"
MERGE_HOLD = C.ROOT / "state" / "bond_coverage" / "MERGE_HOLD"
MERGE_STAGE = C.ROOT / "state" / "bond_coverage" / "company_bonds.merged.json"
RAW_DIR = C.ROOT / "data" / "raw"          # TradingView raw pulls (coupon_frequency per symbol / ISIN)
_MASTER = {}                               # the bond master merge_bond_master() loaded (add_estimates reuses it)


def rnd(x, d):
    """None-safe rounding; d=0 -> int."""
    if x is None or isinstance(x, bool) or not isinstance(x, (int, float)):
        return x
    if x != x:
        return None
    return int(round(x)) if d == 0 else round(x, d)


def esc(t):
    """family keys may contain '/', which is not a file name: DB/PROLOGIS -> DB__PROLOGIS (same as history.py)"""
    return t.replace("/", "__")


def load(name):
    return json.load(open(C.WEBDATA / name, encoding="utf-8"))


def choose_families(issuers):
    """build.py export_cockpit(): one family per cockpit symbol, the largest corporate family by outstanding."""
    best = {}
    for i in issuers:
        ck = i.get("ck")
        if not ck or i["kind"] != "corporate":
            continue
        if ck not in best or (i["out"] or 0) > (best[ck]["out"] or 0):
            best[ck] = i
    return best


COUPON_MAT = re.compile(r"(\d+(?:\.\d+)?%\s+\d{1,2}-[A-Z]{3}-\d{4})")


def short_desc(d):
    """'Alphabet Inc. 0.8% 15-AUG-2027' -> '0.8% 15-AUG-2027': the issuer is already the page's
    subject, so only the coupon and maturity are kept; other formats are cut at 40 chars."""
    if not d:
        return None
    m = COUPON_MAT.search(d)
    return m.group(1) if m else str(d)[:40]


def hist_pairs(h):
    return [[e["date"], e["code"]] for e in (h or []) if e.get("date") and e.get("code") is not None]


def curve_block(curve):
    flat = lambda v: v.get("y") if isinstance(v, dict) else v
    cal = lambda tab: {bk: {code: {"median": cell.get("median"), "n": cell.get("n")} for code, cell in d.items()}
                       for bk, d in (tab or {}).items()}
    return {"treasury": {k: flat(v) for k, v in (curve.get("treasury") or {}).items()},
            "curves": {k: flat(v) for k, v in (curve.get("curves") or {}).items()},
            "buckets": curve.get("buckets") or list(BUCKET_MID), "bucket_mid": BUCKET_MID, "ccy_gov": CCY_GOV,
            "calibration": cal(curve.get("calibration")), "calibration_eu": cal(curve.get("calibration_eu"))}


def build_rows(best, bonds, actions, hist_names):
    cols = bonds["cols"]
    ix = {c: k for k, c in enumerate(cols)}
    by_fam, face_by_ccy = {}, {}
    for b in bonds["rows"]:
        fam = b[ix["fam"]]
        face_by_ccy.setdefault(fam, {})
        ccy = b[ix["ccy"]] or "USD"
        face_by_ccy[fam][ccy] = face_by_ccy[fam].get(ccy, 0) + (b[ix["out"]] or 0)
        # 2026-10-14: price-only bonds too (no yield-to-worst: CoreWeave's FWB converts), so the Bonds list is never empty
        # while the family has bonds; the issuer-curve chart skips rows without a yield (company_charts.js filters b[1])
        if b[ix["kind"]] == "corporate" and b[ix["years"]] is not None and (b[ix["ytw"]] is not None or b[ix["price"]] is not None):
            by_fam.setdefault(fam, []).append(b)
    acts_by_fam = {}
    for a in actions["rows"]:
        acts_by_fam.setdefault(a["fam"], []).append(a)
    passthrough = ["name", "industry", "country", "ccys", "kind", "mkt", "n", "mat_min", "mat_max", "n_subs",
                   "bench", "bench_desc", "snp", "snp_l", "moodys", "moodys_l", "fitch", "fitch_l", "official", "official_l",
                   "agency", "implied", "implied_l", "gap", "n_gs", "junk_dist", "split", "worst", "best",
                   "n_actions", "down_90", "up_90"]
    rows = {}
    for ck, i in best.items():
        t = i["t"]
        r = {"fam": t}
        r.update({k: i.get(k) for k in passthrough})
        r.update({"out": rnd(i.get("out"), 0), "dv01_usd": rnd(i.get("dv01_usd"), 0),
                  "subs": [{"name": s.get("name"), "out": rnd(s.get("out"), 0)} for s in (i.get("subs") or [])[:MAX_SUBS]],
                  "siblings": (i.get("siblings") or [])[:MAX_SUBS],
                  "gs_w": rnd(i.get("gs_w"), 1), "gs_10y": rnd(i.get("gs_10y"), 1), "dts_w": rnd(i.get("dts_w"), 1),
                  "px_w": rnd(i.get("px_w"), 2), "px_rates_w": rnd(i.get("px_rates_w"), 2), "px_credit_w": rnd(i.get("px_credit_w"), 2),
                  "dur_w": rnd(i.get("dur_w"), 2), "ytw_w": rnd(i.get("ytw_w"), 3),
                  "snp_hist": hist_pairs(i.get("snp_hist")), "moodys_hist": hist_pairs(i.get("moodys_hist")),
                  "fitch_hist": hist_pairs(i.get("fitch_hist")),
                  "last_by": {ag: {"date": a.get("date"), "from_l": a.get("from_l"), "to_l": a.get("to_l"),
                                   "dir": a.get("dir"), "notches": a.get("notches")}
                              for ag, a in (i.get("last_by") or {}).items()}})
        # main currency: the one carrying the most face (USD equivalent) across the family's bonds (app.js mainCcy)
        fc = face_by_ccy.get(t) or {}
        r["main_ccy"] = max(fc, key=fc.get) if fc else "USD"
        acts = sorted(acts_by_fam.get(t, []), key=lambda a: a["date"], reverse=True)[:MAX_ACTIONS]
        r["actions"] = [{"date": a["date"], "agency": a["agency"], "from_l": a.get("from_l"), "to_l": a.get("to_l"),
                         "notches": a.get("notches"), "dir": a.get("dir")} for a in acts]
        bl = by_fam.get(t, [])
        if len(bl) > MAX_BONDS:
            bl = sorted(bl, key=lambda b: (b[ix["ytw"]] is None, -(b[ix["out"]] or 0)))[:MAX_BONDS]   # curve points first
        # positions 0-6 are read by the issuer-curve chart and must not move; 7+ feed the Bonds list
        r["bonds"] = [[rnd(b[ix["years"]], 2), rnd(b[ix["ytw"]], 3), int(bool(b[ix["secured"]])), int(bool(b[ix["distressed"]])),
                       rnd(b[ix["price"]], 2), b[ix["ccy"]], b[ix["sym"]],
                       short_desc(b[ix["desc"]]), rnd(b[ix["gs"]], 1), rnd(b[ix["dur"]], 2), rnd(b[ix["out"]], 0),
                       b[ix["official"]], b[ix["implied"]]] for b in sorted(bl, key=lambda b: b[ix["years"]])]
        r["hist"] = 1 if esc(t) in hist_names else 0
        rows[ck] = r
    return rows


def merge_bond_master(rows, bonds, as_of):
    """Every bond of the company (bond-coverage B4): master bonds the TradingView family lacks are appended to
    rows[ck]["bonds"] (slots 0-12 unchanged, 13 = source code, 14 = priced 0/1), rows gain n_all / n_priced / sources,
    and companies with master bonds but no family get a minimal row (tv = 0). Returns (rows, info); info None = no
    master (rows untouched, the pack is exactly the TradingView-only one)."""
    if not BOND_MASTER.exists():
        return rows, None
    try:
        import bond_master as BM
        _MASTER["doc"] = BM.load_master(BOND_MASTER)
        return BM.merge_into_pack(rows, bonds, as_of, _MASTER["doc"], MAX_BONDS)
    except Exception as e:  # noqa: BLE001
        print(f"company pack: WARN bond master merge skipped ({e})")
        return rows, None


def add_estimates(rows, bonds, cblock, as_of, master, freqs=None):
    """Slots 16 / 17 on every merged tuple (slots 0-15): 16 = our estimated yield to maturity (%, 3dp) when slot 1 is
    null and bond_yield.why_not() passes, 17 = slot 16 minus the bond-currency government curve at slot 0 years (bp,
    1dp). A TradingView price is settled and compared on its own date (px_date, and gy = the government yield of that day).
    Rows gain n_est. Returns counts."""
    import bond_master as BM
    settle = Y.settle_date(as_of)
    ix = {c: k for k, c in enumerate(bonds.get("cols", []))}
    g = lambda b, k: b[ix[k]] if (b is not None and k in ix) else None   # noqa: E731
    tv_by_sym = {g(b, "sym"): b for b in bonds.get("rows", [])}
    comps = (master or {}).get("companies") or {}
    gidx = {}
    for ck, c in comps.items():
        for key, mb in (c.get("bonds") or {}).items():
            for x in BM.bond_ids(mb, key):
                gidx.setdefault(x, mb)
    freqs = freqs if freqs is not None else Y.tv_freqs(RAW_DIR, as_of)
    govs, st, why = {}, {"est": 0, "spread": 0, "candidates": 0, "rows": 0}, {}
    for ck, r in rows.items():
        loc = {}
        for key, mb in ((comps.get(ck) or {}).get("bonds") or {}).items():
            for x in BM.bond_ids(mb, key):
                loc.setdefault(x, mb)
        n_est = 0
        for s in r.get("bonds") or []:
            if len(s) != 16:
                continue
            est = spread = None
            if s[1] is None and s[4] is not None and s[0] is not None:     # years null = perpetual / no maturity
                st["candidates"] += 1
                tb = tv_by_sym.get(s[6]) if s[13] == "tv" else None
                mb = loc.get(str(s[6])) or gidx.get(str(s[6])) or (
                    (loc.get(str(g(tb, "isin"))) or gidx.get(str(g(tb, "isin")))) if tb and g(tb, "isin") else None)
                mb = mb or {}
                px = g(tb, "price") if tb and g(tb, "price") is not None else ((mb.get("price") or {}).get("px") or s[4])
                # a TradingView tuple prices TradingView's own terms (slot 0 years come from them too); else the master's
                cpn = g(tb, "coupon") if g(tb, "coupon") is not None else mb.get("coupon")
                mat = g(tb, "maturity") or mb.get("maturity")
                flags = mb.get("flags") or ()
                f = freqs.get(s[6]) or next((freqs[i] for i in [mb.get("isin"), g(tb, "isin"), *(mb.get("alt") or ())]
                                             if i and i in freqs), None)
                fr = Y.freq_of(f, s[5])
                pday = g(tb, "px_date")
                day = Y.settle_date(pday) if pday and pday < as_of else settle
                reason = Y.why_not(px, cpn, mat, day, conv=bool(s[15]), cfi=Y.cfi_of(mb.get("cfi"), mb.get("type")),
                                   typ=mb.get("type"), flags=flags, perp="perp" in flags or "perpetual" in flags,
                                   desc=" ".join(str(x) for x in (g(tb, "desc"), mb.get("desc_src"), mb.get("desc"), s[7]) if x))
                if reason is None and fr is None:
                    reason = "no_schedule"
                if reason is None:
                    y = Y.ytm(px, cpn, mat, day, fr)
                    if y is None:
                        reason = "no_root"
                    else:
                        if s[5] not in govs:
                            govs[s[5]] = Y.gov_points(cblock, s[5])
                        gy = g(tb, "gy")
                        if gy is None and not (pday and pday < as_of) and len(govs[s[5]]) > 1 and s[0] is not None:
                            gy = Y.curve_at(govs[s[5]], s[0])
                        sp = (y - gy) * 100 if gy is not None else None
                        if sp is not None and sp < Y.MIN_SPREAD_BP:
                            reason = "below_gov_curve"          # not a plain bullet (see bond_yield.MIN_SPREAD_BP)
                        elif sp is None and y < 0:
                            reason = "negative"
                        else:
                            est, spread = round(y, 3), (round(sp, 1) if sp is not None else None)
                why[reason or "estimated"] = why.get(reason or "estimated", 0) + 1
            s.extend([est, spread])
            if est is not None:
                n_est += 1
                st["est"] += 1
                st["spread"] += spread is not None
        r["n_est"] = n_est
        st["rows"] += n_est > 0
    return {"settle": settle.isoformat(), "tuples_estimated": st["est"], "with_spread": st["spread"],
            "rows_with_estimate": st["rows"], "candidates_no_tv_yield": st["candidates"], "outcome": why,
            "freqs_from_tv": len(freqs)}


def write_json(path, doc):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, separators=(",", ":"), ensure_ascii=False)
    os.replace(tmp, path)
    return path.stat().st_size


def copy_hist(best, as_of):
    """bonds_hist/<cockpit symbol>.json copies (the chosen family's file), _us10y.json and _index.json; stale copies
    from earlier runs are removed so the directory always mirrors the current mapping."""
    HIST_OUT.mkdir(parents=True, exist_ok=True)
    keep, total = set(), 0
    for ck, i in best.items():
        src = C.WEBHIST / f"{esc(i['t'])}.json"
        if not src.exists():
            continue
        dst = HIST_OUT / f"{esc(ck)}.json"
        shutil.copyfile(src, dst)
        keep.add(dst.name)
        total += dst.stat().st_size
    us10 = C.WEBHIST / "_us10y.json"
    if us10.exists():
        shutil.copyfile(us10, HIST_OUT / "_us10y.json")
        total += (HIST_OUT / "_us10y.json").stat().st_size
    tickers = sorted(n[:-5].replace("__", "/") for n in keep)
    total += write_json(HIST_OUT / "_index.json", {"as_of": as_of, "tickers": tickers})
    for p in HIST_OUT.glob("*.json"):
        if p.name not in keep and p.name not in ("_us10y.json", "_index.json"):
            p.unlink()
    return len(keep), total


def main():
    hist_only = "--hist-only" in sys.argv[1:]
    if not OUT_DIR.exists():
        print(f"company pack: cockpit web/data not found ({OUT_DIR}) - skipped")
        return 0
    issuers = load("issuers.json")
    as_of = issuers["meta"].get("as_of")
    best = choose_families(issuers["rows"])
    n_hist, hist_bytes = copy_hist(best, as_of)
    print(f"company pack: bonds_hist {n_hist} files ({hist_bytes / 1e6:.1f} MB) -> {HIST_OUT}")
    if hist_only:
        return 0
    bonds, actions, curve = load("bonds.json"), load("actions.json"), load("curve.json")
    hist_names = {p.stem for p in C.WEBHIST.glob("*.json") if not p.stem.startswith("_")}
    rows = build_rows(best, bonds, actions, hist_names)
    try:   # the mapping must be the one the Bonds face already uses
        ref = set(load("by_symbol.json")["rows"])
        d1, d2 = set(rows) - ref, ref - set(rows)
        if d1 or d2:
            print(f"company pack: WARN mapping differs from by_symbol.json (+{len(d1)} / -{len(d2)}): {sorted(d1)[:5]} {sorted(d2)[:5]}")
    except Exception as e:  # noqa: BLE001
        print(f"company pack: by_symbol.json cross-check skipped ({e})")
    staged = None
    cblock = curve_block(curve)
    merged, info = merge_bond_master(rows, bonds, as_of)
    if info is not None:
        info["estimate"] = add_estimates(merged, bonds, cblock, as_of, _MASTER.get("doc"))
    if info is not None and MERGE_HOLD.exists():
        staged = (merged, info)          # held: the live pack stays TradingView-only, the merged one goes to staging
    elif info is not None:
        rows = merged
    doc = {"meta": {"as_of": as_of, "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                    "n": len(rows), "n_hist": sum(r["hist"] for r in rows.values()),
                    "note": "One row per cockpit symbol (largest corporate family when several share the stock; same mapping as "
                            "bonds_by_symbol.json). Rating codes: 10 per notch, 750 = AAA, 660 = BBB-, 500 = NR. Spreads bp (1dp), "
                            "yields % (3dp), prices (2dp), out/dv01 USD. bonds = [years, ytw, secured, distressed, price, ccy, sym, desc (coupon + maturity), gs bp, dur, out USD, official code, implied code, "
                            "source, priced 0/1, convertible 0/1, est_ytm %, est_spread bp] "
                            f"(largest {MAX_BONDS} by face when more). Slot 1 (ytw) is the price source's own yield (TradingView's yield to worst; for IBKR-priced lines the yield ibkr_bonds.py derives from IBKR's bid); slot 16 is never filled when slot 1 is. "
                            "Slot 15 = 1 when any line of the note is convertible / exchangeable (CFI DC, 'conv' flags, register type, wording). "
                            "Slot 16 = OUR estimated yield to maturity (%), only when slot 1 is null and the bond is a fixed-rate dated bullet, not convertible, not floating, "
                            "not a pass-through, clean price >= 40: bullet cash flows at TradingView's coupon frequency (else the currency convention), settlement = as_of + 2 "
                            "business days, accrued interest added to the clean price, calls ignored. Slot 17 = slot 16 minus the government curve of the bond's currency "
                            "(curve.ccy_gov, linear between tenors, flat beyond) at slot 0 years, bp; null when that currency has no curve. "
                            "One note listed under several ISINs (144A / Reg S / exchange twins) is one tuple. Row: n_all / n_priced = every known live bond / priced ones, "
                            "n_conv = convertibles among them, n_est = tuples with slot 16, face_all = USD face over all bonds (register-error faces > USD 20bn skipped), "
                            "mat_min_all / mat_max_all = maturity range over all bonds (n, mat_min, mat_max, out are the TradingView family's). "
                            "hist = 1 when bonds_hist/<symbol>.json exists. Refreshed by the bonds pipeline twice a day."},
           "curve": cblock, "rows": rows}
    if info is not None and staged is None:
        doc["meta"]["bond_master"] = info
    size = write_json(OUT_DIR / "company_bonds.json", doc)
    print(f"company pack: {len(rows)} rows, {doc['meta']['n_hist']} with history, {size / 1e6:.2f} MB -> {OUT_DIR / 'company_bonds.json'}")
    if staged:
        sdoc = dict(doc, rows=staged[0], meta=dict(doc["meta"], n=len(staged[0]), bond_master=dict(staged[1], held=True)))
        ssize = write_json(MERGE_STAGE, sdoc)
        print(f"company pack: bond master HELD ({MERGE_HOLD.name} exists) - merged pack {len(staged[0])} rows, "
              f"{ssize / 1e6:.2f} MB -> {MERGE_STAGE}")
    elif info is not None:
        print(f"company pack: bond master merged - {info['bonds_added']} bonds added, {info['new_rows']} new rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
