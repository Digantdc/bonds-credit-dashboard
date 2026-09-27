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
        if b[ix["kind"]] == "corporate" and b[ix["years"]] is not None and b[ix["ytw"]] is not None:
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
            bl = sorted(bl, key=lambda b: -(b[ix["out"]] or 0))[:MAX_BONDS]
        # positions 0-6 are read by the issuer-curve chart and must not move; 7+ feed the Bonds list
        r["bonds"] = [[rnd(b[ix["years"]], 2), rnd(b[ix["ytw"]], 3), int(bool(b[ix["secured"]])), int(bool(b[ix["distressed"]])),
                       rnd(b[ix["price"]], 2), b[ix["ccy"]], b[ix["sym"]],
                       short_desc(b[ix["desc"]]), rnd(b[ix["gs"]], 1), rnd(b[ix["dur"]], 2), rnd(b[ix["out"]], 0),
                       b[ix["official"]], b[ix["implied"]]] for b in sorted(bl, key=lambda b: b[ix["years"]])]
        r["hist"] = 1 if esc(t) in hist_names else 0
        rows[ck] = r
    return rows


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
    doc = {"meta": {"as_of": as_of, "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                    "n": len(rows), "n_hist": sum(r["hist"] for r in rows.values()),
                    "note": "One row per cockpit symbol (largest corporate family when several share the stock; same mapping as "
                            "bonds_by_symbol.json). Rating codes: 10 per notch, 750 = AAA, 660 = BBB-, 500 = NR. Spreads bp (1dp), "
                            "yields % (3dp), prices (2dp), out/dv01 USD. bonds = [years, ytw, secured, distressed, price, ccy, sym, desc (coupon + maturity), gs bp, dur, out USD, official code, implied code] "
                            f"(largest {MAX_BONDS} by face when more). hist = 1 when bonds_hist/<symbol>.json exists. "
                            "Refreshed by the bonds pipeline twice a day."},
           "curve": curve_block(curve), "rows": rows}
    size = write_json(OUT_DIR / "company_bonds.json", doc)
    print(f"company pack: {len(rows)} rows, {doc['meta']['n_hist']} with history, {size / 1e6:.2f} MB -> {OUT_DIR / 'company_bonds.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
