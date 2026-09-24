"""Map bond ISSUERS (bond_issuer names) to their listed stock via the TradingView bond page, which carries
"primary_symbol":{"pro_symbol":"NYSE:ORCL","type":"stock"} and bond_issuer_symbol_description.
Needed because FINRA symbol roots are historical (DWDP = DuPont NYSE:DD) and reused by unrelated issuers
(CG = Getty Images, Permian Resources, Carlyle). One GET per issuer (its largest bond), cached in
data/issuer_map.json; only issuers without an entry are fetched. Run detached:
  nohup python3 pipeline/stock_map.py --min-out 3e8 &
"""
import argparse
import concurrent.futures as cf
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
MAP = C.DATA / "issuer_map.json"
OLD = C.DATA / "stock_map.json"          # root-keyed v1 cache (fetched from each root's biggest issuer)
HDR = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}


def fetch_one(bond_name):
    url = f"https://www.tradingview.com/symbols/FINRA-{bond_name}/"
    req = urllib.request.Request(url, headers=HDR)
    try:
        with urllib.request.urlopen(req, timeout=25, context=CTX) as r:
            html = r.read().decode("utf-8", "ignore")
    except Exception as e:
        return {"err": str(e)[:80]}
    m = re.search(r'"primary_symbol":\{"pro_symbol":"([^"]+)"', html)
    d = re.search(r'"bond_issuer_symbol_description":"([^"]*)"', html)
    t = re.search(r'"primary_symbol":\{[^}]*?"type":"([^"]+)"', html)
    return {"sym": m.group(1) if m else None, "name": d.group(1) if d else None,
            "type": t.group(1) if t else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-out", type=float, default=3e8)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    bonds = json.load(open(C.WEBDATA / "bonds.json"))
    ix = {c: i for i, c in enumerate(bonds["cols"])}
    rep, tot = {}, {}
    for r in bonds["rows"]:
        if r[ix["kind"]] != "corporate":
            continue
        iss = r[ix["issuer"]]
        tot[iss] = tot.get(iss, 0) + (r[ix["out"]] or 0)
        if iss not in rep or (r[ix["out"]] or 0) > rep[iss][1]:
            rep[iss] = (r[ix["name"]], r[ix["out"]] or 0, r[ix["prefix"]])
    cache = json.load(open(MAP)) if MAP.exists() else {}
    # seed from the v1 root-keyed cache: that page was the root's biggest issuer's bond
    if OLD.exists():
        old = json.load(open(OLD))
        heads = {}
        for iss, (nm, out, pre) in rep.items():
            if pre and (pre not in heads or tot[iss] > tot[heads[pre]]):
                heads[pre] = iss
        for pre, iss in heads.items():
            if pre in old and iss not in cache:
                cache[iss] = old[pre]
    todo = [iss for iss, t in tot.items() if t >= args.min_out and iss not in cache and iss in rep]
    print(f"issuer_map: {len(cache)} cached, {len(todo)} to fetch", flush=True)
    t0, done = time.time(), 0
    with cf.ThreadPoolExecutor(args.workers) as ex:
        for iss, res in zip(todo, ex.map(lambda i: fetch_one(rep[i][0]), todo)):
            if "err" in res:
                continue
            cache[iss] = res
            done += 1
            if done % 100 == 0:
                json.dump(cache, open(MAP, "w"), indent=0, sort_keys=True)
                print(f"  {done}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
            time.sleep(0.1)
    json.dump(cache, open(MAP, "w"), indent=0, sort_keys=True)
    hits = sum(1 for v in cache.values() if v.get("sym") and v.get("type") == "stock")
    print(f"issuer_map: {done} fetched, {hits}/{len(cache)} issuers with a listed stock, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
