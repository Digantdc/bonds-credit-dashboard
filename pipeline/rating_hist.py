"""Moody's / Fitch (and S&P) rating HISTORIES from the TradingView bond pages.

The anonymous scanner serves current codes for all three agencies but a dated history only for S&P; the bond
page HTML carries all three (`bond_snp_rating_lt_h`, `bond_moodys_rating_lt_h`, `bond_fitch_rating_lt_h`,
[{date, rating, outlook}], newest first). One page per issuer (its largest unsecured corporate bond) is a good
issuer-level trail; cached in data/rating_hist.json.

Refresh rule (cheap, precise): an issuer is re-fetched when it has no entry, when its entry is older than
--max-age days, or when the scanner's current code for any agency differs from the cached trail's latest code
(= an action happened since the last fetch). Run detached from run_all.sh; never raises.
  python3 pipeline/rating_hist.py [--min-out 1e8] [--max-age 30] [--workers 4] [--all]
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import re
import ssl
import sys
import time
import urllib.request
from pathlib import Path

import certifi

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

CTX = ssl.create_default_context(cafile=certifi.where())
CACHE = C.DATA / "rating_hist.json"
HDR = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}
KEYS = {"snp": "bond_snp_rating_lt_h", "moodys": "bond_moodys_rating_lt_h", "fitch": "bond_fitch_rating_lt_h"}


def parse_hist(html, key):
    m = re.search(r'"%s":(\[[^\]]*\])' % key, html)
    if not m:
        return None
    try:
        arr = json.loads(m.group(1))
    except Exception:
        return None
    out = []
    for x in arr:
        try:
            code = int(float(x.get("rating")))
            out.append([dt.datetime.fromtimestamp(x["date"], dt.timezone.utc).date().isoformat(), code, x.get("outlook")])
        except Exception:
            continue
    out.sort()
    return out


def fetch_one(bond_name):
    req = urllib.request.Request(f"https://www.tradingview.com/symbols/FINRA-{bond_name}/", headers=HDR)
    try:
        with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
            html = r.read().decode("utf-8", "ignore")
    except Exception as e:
        return {"err": str(e)[:80]}
    return {ag: parse_hist(html, key) for ag, key in KEYS.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-out", type=float, default=1e8)
    ap.add_argument("--max-age", type=int, default=30)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--all", action="store_true", help="re-fetch every issuer")
    args = ap.parse_args()
    t0 = time.time()
    bonds = json.load(open(C.WEBDATA / "bonds.json"))
    ix = {c: i for i, c in enumerate(bonds["cols"])}
    # two pages per issuer: the LARGEST unsecured bond (current codes, liquid) and the OLDEST one still
    # outstanding (a trail that starts at its issue date reaches furthest back — a 2026 jumbo only knows 2026)
    rep, old_, tot, cur = {}, {}, {}, {}
    for r in bonds["rows"]:
        if r[ix["kind"]] != "corporate" or not str(r[ix["sym"]]).startswith("FINRA:"):
            continue                                   # European venue pages carry no Moody's/Fitch trails
        iss = r[ix["issuer"]]
        tot[iss] = tot.get(iss, 0) + (r[ix["out"]] or 0)
        if r[ix["secured"]]:
            continue
        if iss not in rep or (r[ix["out"]] or 0) > rep[iss][1]:
            rep[iss] = (r[ix["name"]], r[ix["out"]] or 0)
            cur[iss] = {"snp": r[ix["snp"]], "moodys": r[ix["moodys"]], "fitch": r[ix["fitch"]]}
        issued = r[ix["issued"]] or "9999"
        if (r[ix["out"]] or 0) >= 5e7 and (iss not in old_ or issued < old_[iss][1]):
            old_[iss] = (r[ix["name"]], issued)
    cache = json.load(open(CACHE)) if CACHE.exists() else {}
    today = dt.date.today()

    def pages(iss):
        names = [rep[iss][0]]
        if iss in old_ and old_[iss][0] != rep[iss][0]:
            names.append(old_[iss][0])
        return names

    def stale(iss):
        e = cache.get(iss)
        if not e or args.all:
            return True
        if set(pages(iss)) - set(e.get("bonds") or [e.get("bond")]):
            return True                     # a page we have not read yet (the oldest bond added 2026-09-23)
        try:
            if (today - dt.date.fromisoformat(e["fetched"])).days > args.max_age:
                return True
        except Exception:
            return True
        for ag in KEYS:
            trail, now = e.get(ag) or [], cur[iss].get(ag)
            last = trail[-1][1] if trail else None
            if now is not None and last is not None and now != last:
                return True                     # the scanner moved since the page was read: a new action
        return False
    todo = [iss for iss, t in tot.items() if t >= args.min_out and iss in rep and stale(iss)]
    print(f"rating_hist: {len(cache)} cached, {len(todo)} to fetch (of {sum(1 for t in tot.values() if t >= args.min_out)} issuers ≥ ${args.min_out/1e6:.0f}M)", flush=True)
    done = err = 0

    def fetch_issuer(iss):
        """read every representative page and union the trails"""
        out = {ag: [] for ag in KEYS}
        got = []
        for name in pages(iss):
            r = fetch_one(name)
            if "err" in r:
                continue
            got.append(name)
            for ag in KEYS:
                out[ag] += r.get(ag) or []
        if not got:
            return {"err": "all pages failed"}
        out["bonds"] = got
        return out
    with cf.ThreadPoolExecutor(args.workers) as ex:
        for iss, res in zip(todo, ex.map(fetch_issuer, todo)):
            if "err" in res:
                err += 1
                continue
            # MERGE with what was cached before: TradingView keeps only the CURRENT Moody's rating with its
            # effective date (single-entry trail), so the cache itself must accumulate the history across
            # refreshes — a re-read after the scanner code moved adds the new dated entry next to the old one.
            old = cache.get(iss) or {}
            merged = {}
            for ag in KEYS:
                seen_ = {}
                for x in (old.get(ag) or []) + (res.get(ag) or []):
                    seen_[(x[0], x[1])] = x
                merged[ag] = sorted(seen_.values())
            cache[iss] = {"bond": rep[iss][0], "bonds": sorted(set((old.get("bonds") or []) + res["bonds"])),
                          "fetched": today.isoformat(), **merged}
            done += 1
            if done % 100 == 0:
                json.dump(cache, open(CACHE, "w"), separators=(",", ":"), sort_keys=True)
                print(f"  {done}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
            time.sleep(0.1)
    json.dump(cache, open(CACHE, "w"), separators=(",", ":"), sort_keys=True)
    n_m = sum(1 for v in cache.values() if v.get("moodys"))
    n_f = sum(1 for v in cache.values() if v.get("fitch"))
    print(f"rating_hist: {done} fetched, {err} errors, {len(cache)} issuers cached — Moody's trails {n_m}, Fitch {n_f}, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"WARN rating_hist.py: {e}", flush=True)
