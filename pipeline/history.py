"""Seed / refresh 1-year daily history for issuer benchmark bonds (price + yield) and their stocks
over TradingView's anonymous chart websocket (protocol lifted from
sp500-dashboard/pipeline/tv_ws_history.py). Bond PRICE is an "extended symbol"
(={"symbol":"FINRA:X","metric":"price"}); the plain symbol streams yield-to-worst.

Writes web/data/hist/<TICKER>.json = {bond:{sym,desc,price:[[d,px]],ytw:[[d,y]]}, stock:{sym,close:[[d,c]]}}
and web/data/hist/_index.json. Checkpoint in state/history_checkpoint.json so a re-run on the same day skips
what is done. run_all.sh runs it in the FOREGROUND, last, under a time cap (2026-10-06: launchd killed the
old detached `nohup … &` copy at job exit, so 09-24..10-03 pulled nothing) - never raises.

CLI: --top N (issuers by outstanding, default 150) --tickers A,B --bars 300 --concurrency 4 --no-boards
     --no-on-disk (by default every family that already has a hist file is kept current too)
"""
import argparse
import asyncio
import datetime as dt
import json
import random
import re
import ssl
import string
import sys
import time
from pathlib import Path

import certifi

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

CTX = ssl.create_default_context(cafile=certifi.where())
WS = "wss://data.tradingview.com/socket.io/websocket?from=chart%2F&type=chart"
CKPT = C.STATE / "history_checkpoint.json"


def _enc(func, params):
    m = json.dumps({"m": func, "p": params}, separators=(",", ":"))
    return f"~m~{len(m)}~m~{m}"


def _rid(prefix):
    return prefix + "".join(random.choices(string.ascii_lowercase + string.digits, k=12))


async def _ws_pull(symbol_spec, n_bars):
    import websockets
    out = {}
    async with websockets.connect(WS, ssl=CTX, origin="https://www.tradingview.com", max_size=2**24) as ws:
        cs = _rid("cs_")
        await ws.send(_enc("set_auth_token", ["unauthorized_user_token"]))
        await ws.send(_enc("chart_create_session", [cs, ""]))
        await ws.send(_enc("resolve_symbol", [cs, "sds_sym_1", symbol_spec]))
        await ws.send(_enc("create_series", [cs, "sds_1", "s1", "sds_sym_1", "1D", n_bars, ""]))
        buf = ""
        try:
            while True:
                msg = await asyncio.wait_for(ws.recv(), timeout=12)
                buf += msg if isinstance(msg, str) else msg.decode()
                for h in re.findall(r"~m~\d+~m~(~h~\d+)", buf):
                    await ws.send(f"~m~{len(h)}~m~{h}")
                for m in re.findall(r"~m~\d+~m~(\{.*?\})(?=~m~|$)", buf):
                    try:
                        d = json.loads(m)
                    except Exception:
                        continue
                    if d.get("m") in ("timescale_update", "du"):
                        for bar in d["p"][1].get("sds_1", {}).get("s", []):
                            out[bar["v"][0]] = bar["v"]
                    if d.get("m") == "symbol_error":
                        raise RuntimeError(f"symbol_error {symbol_spec}: {d['p']}")
                    if d.get("m") == "series_completed":
                        return out
                buf = buf[-10000:]
        except asyncio.TimeoutError:
            return out


def fname(t):
    """split-off family keys contain '/', which is not a file name: DB/PROLOGIS -> DB__PROLOGIS.json"""
    return t.replace("/", "__")


def spec_price(sym):
    return "=" + json.dumps({"symbol": sym, "metric": "price"}, separators=(",", ":"))


def spec_plain(sym):
    return "=" + json.dumps({"adjustment": "splits", "symbol": sym}, separators=(",", ":"))


def series(bars):
    return [[dt.date.fromtimestamp(ts).isoformat(), round(float(v[4]), 4)] for ts, v in sorted(bars.items())]


class Throttle:
    def __init__(self, gap):
        self.gap, self.lock, self._next = gap, asyncio.Lock(), 0.0

    async def wait(self):
        async with self.lock:
            now = asyncio.get_event_loop().time()
            start = max(now, self._next)
            self._next = start + self.gap
            delay = start - now
        if delay > 0:
            await asyncio.sleep(delay)


async def pull_many(specs, n_bars, concurrency, gap=0.25, timeout=30, retries=1):
    sem, thr, res = asyncio.Semaphore(concurrency), Throttle(gap), {}

    async def worker(key, spec):
        async with sem:
            bars = {}
            for _ in range(retries + 1):
                await thr.wait()
                try:
                    bars = await asyncio.wait_for(_ws_pull(spec, n_bars), timeout=timeout)
                except Exception:
                    bars = {}
                if bars:
                    break
            res[key] = bars
    await asyncio.gather(*(worker(k, s) for k, s in specs))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=150)
    ap.add_argument("--tickers", type=str, default="")
    ap.add_argument("--bars", type=int, default=300)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--no-boards", action="store_true", help="skip the home-board names")
    ap.add_argument("--no-on-disk", action="store_true",
                    help="skip families that already have a hist file (default: keep them current)")
    args = ap.parse_args()
    t0 = time.time()
    issuers = json.load(open(C.WEBDATA / "issuers.json"))["rows"]
    imap = {i["t"]: i for i in issuers}
    want = []
    if not args.no_boards:
        home = json.load(open(C.WEBDATA / "home.json"))
        for b in home["boards"]:
            want += [r["t"] for r in b["rows"][:30]]
    want += [i["t"] for i in issuers if i["kind"] == "corporate"][:args.top]
    want += [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    if not args.no_on_disk:
        # Families already on disk stay current, after the boards/top-N (so a capped run does those
        # first). Without this a family that left the boards kept its last series for good: 242 of
        # 615 files on 2026-10-06, and the Cockpit ships them (bonds_hist / company_bonds).
        want += sorted(p.stem.replace("__", "/") for p in C.WEBHIST.glob("*.json")
                       if not p.stem.startswith("_"))
    want = [t for t in dict.fromkeys(want) if t in imap and imap[t].get("bench")]
    today = dt.date.today().isoformat()
    ck = json.load(open(CKPT)) if CKPT.exists() else {}
    def stale(t):
        """re-pull when not done today, or when the family's benchmark bond changed (families get re-cut)"""
        if ck.get(t) != today:
            return True
        f = C.WEBHIST / f"{fname(t)}.json"
        try:
            return json.load(open(f))["bond"]["sym"] != imap[t]["bench"]
        except Exception:
            return True
    todo = [t for t in want if stale(t)]
    print(f"history: {len(want)} issuers wanted, {len(todo)} to pull ({args.bars} bars, conc {args.concurrency})", flush=True)
    specs = []
    for t in todo:
        i = imap[t]
        specs.append((f"{t}|px", spec_price(i["bench"])))
        specs.append((f"{t}|y", spec_plain(i["bench"])))
        if i.get("stock") and i["stock"].get("sym"):
            specs.append((f"{t}|st", spec_plain(i["stock"]["sym"])))
    specs.append(("_|us10y", spec_plain("TVC:US10Y")))
    res = asyncio.run(pull_many(specs, args.bars, args.concurrency))
    us10 = series(res.get("_|us10y") or {})
    if us10:
        json.dump({"sym": "TVC:US10Y", "y": us10}, open(C.WEBHIST / "_us10y.json", "w"), separators=(",", ":"))
    ok = 0
    for t in todo:
        i = imap[t]
        px, y, st = res.get(f"{t}|px") or {}, res.get(f"{t}|y") or {}, res.get(f"{t}|st") or {}
        if not px and not y:
            continue
        doc = {"t": t, "as_of": today,
               "bond": {"sym": i["bench"], "desc": i.get("bench_desc"), "price": series(px), "ytw": series(y)},
               "stock": {"sym": (i.get("stock") or {}).get("sym"), "close": series(st)} if st else None}
        json.dump(doc, open(C.WEBHIST / f"{fname(t)}.json", "w"), separators=(",", ":"))
        ck[t] = today
        ok += 1
    json.dump(ck, open(CKPT, "w"), indent=0)
    idx = {"as_of": today, "tickers": sorted(p.stem.replace("__", "/") for p in C.WEBHIST.glob("*.json") if not p.stem.startswith("_"))}
    json.dump(idx, open(C.WEBHIST / "_index.json", "w"))
    print(f"history: {ok}/{len(todo)} pulled, {len(idx['tickers'])} on disk, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the scheduled run
        print(f"WARN history.py: {e}", flush=True)
