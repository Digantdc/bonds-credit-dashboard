#!/usr/bin/env python3
"""IBKR bond-coverage probe (bond-coverage engagement, Phase 0, lane L3). PROBE ONLY.

What it measures (one bounded run, < 10 minutes):
  1. reqContractDetails(Bond(symbol=<issuer>, exchange=SMART[, currency])) per issuer:
     bond count, latency, field coverage, error codes.
  1b. Issuer-symbol discovery for non-US names: look up one known ISIN from the Cockpit
     bond pack (secIdType=ISIN) and read back the issuer symbol IB uses.
  2. 144A / matured / subsidiary checks on the returned universe.
  3. Market data, STREAMING ONLY (snapshot=False, regulatorySnapshot=False): live (1) then
     delayed (3) for ~10 s on 3 bond conids, every subscription cancelled; plus 1 month of
     daily historical bars for one conid with BID / ASK / MIDPOINT / YIELD_BID.
  4. reqScannerParameters: bond instruments / locations / scan codes (read only, no scans).

Hard rules honoured: clientId 41 (falls back to 42-44 when in use), <= 10 requests in flight,
never snapshot=True / regulatorySnapshot=True, no subscriptions bought, readonly connection,
aborts inside the options / Gateway-restart windows or while an options run is active.

Run (from anywhere):  python3 probes/ibkr_bond_probe.py [--parts issuers,deep,md,scanner]
Output: state/bond_coverage/ibkr_probe_raw.json (relative to the bonds-dashboard folder).
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from ib_async import IB, Bond, Contract
from ib_async.ib import StartupFetch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                   # bonds-dashboard/
OUT = ROOT / "state" / "bond_coverage" / "ibkr_probe_raw.json"
PACK = ROOT.parent / "sp500-dashboard" / "web" / "data" / "company_bonds.json"

HOST, PORT = "127.0.0.1", 4001
CLIENT_IDS = (41, 42, 43, 44)
MAX_IN_FLIGHT = 10
REQ_TIMEOUT = 45.0
SGT = dt.timezone(dt.timedelta(hours=8))
BLACKOUT = ((23, 35), (3, 45), (4, 30), (5, 30))     # SGT; +/- 20 minutes around each

# US issuers: (cockpit symbol, IB issuer symbol candidates, currencies to try besides "none")
US = [
    ("CRWV", ["CRWV"], ["USD"]),
    ("F", ["F"], ["USD"]),
    ("ORCL", ["ORCL"], ["USD"]),
    ("AAPL", ["AAPL"], ["USD"]),
    ("T", ["T"], ["USD"]),
    ("CCL", ["CCL"], ["USD"]),
    ("CHTR", ["CHTR"], ["USD"]),
]
# Non-US: candidate issuer symbols (equity ticker, Bloomberg-style corp ticker, name) + native ccy.
NON_US = [
    ("SIE.DE", ["SIE", "SIEGR", "SIEMENS"], ["EUR", "USD"]),
    ("BMW.DE", ["BMW", "BMWGR", "BAMX"], ["EUR", "USD"]),
    ("HSBA.L", ["HSBA", "HBC"], ["GBP", "USD"]),   # "HSBC" = 100k+ lines, ~85 s: run alone in part "deep"
    ("7203.T", ["TM", "TOYOTA", "7203"], ["JPY", "USD"]),
    ("BHP.AX", ["BHP", "BHPBFIN", "BBL"], ["AUD", "USD"]),
    ("005930.KS", ["005930", "SAMSNG", "SECO", "SAMSUNG"], ["KRW", "USD"]),
]
NON_US_CCY = [(s, c) for s, _, c in NON_US]
GIANTS = {"HSBC"}        # 100k+ lines (structured notes); ~85 s and blocks the queue -> part "deep" only
# One known bond per non-US issuer (11-char ISIN stems as stored in the Cockpit pack ids;
# the check digit is recomputed) used to discover IB's issuer symbol.
ISIN_STEMS = {
    "SIE.DE": ["USN82008AU2", "XS244684343"],
    "BMW.DE": [],          # pack ids are FINRA ids only; filled from the pack at run time if any
    "HSBA.L": ["XS137918447"],
    "7203.T": ["XS205648801"],
    "BHP.AX": [],
    "CRWV": ["US21873SAD0", "US21873SAL2"],
}


def isin_check_digit(stem: str) -> str:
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


def guard() -> None:
    now = dt.datetime.now(SGT)
    for h, m in BLACKOUT:
        t = now.replace(hour=h, minute=m, second=0, microsecond=0)
        for day in (-1, 0, 1):
            if abs((now - (t + dt.timedelta(days=day))).total_seconds()) < 20 * 60:
                sys.exit(f"abort: inside the {h:02d}:{m:02d} SGT window")
    for pat in ("run_options", "engine_options_ibkr"):
        r = subprocess.run(["pgrep", "-f", pat], capture_output=True, text=True)
        if r.stdout.strip():
            sys.exit(f"abort: {pat} is running")


def cd_row(cd) -> dict:
    c = cd.contract
    isin = next((t.value for t in (cd.secIdList or []) if t.tag == "ISIN"), None)
    return {
        "conId": c.conId, "symbol": c.symbol, "localSymbol": c.localSymbol, "currency": c.currency,
        "exchange": c.exchange, "primaryExchange": c.primaryExchange, "tradingClass": c.tradingClass,
        "secIdList": {t.tag: t.value for t in (cd.secIdList or [])}, "isin": isin,
        "cusip": cd.cusip, "coupon": cd.coupon, "maturity": cd.maturity, "issueDate": cd.issueDate,
        "descAppend": cd.descAppend, "bondType": cd.bondType, "couponType": cd.couponType,
        "callable": cd.callable, "putable": cd.putable, "convertible": cd.convertible,
        "nextOptionDate": cd.nextOptionDate, "nextOptionType": cd.nextOptionType,
        "nextOptionPartial": cd.nextOptionPartial, "ratings": cd.ratings, "notes": cd.notes,
        "longName": cd.longName, "marketName": cd.marketName, "minTick": cd.minTick,
        "validExchanges": cd.validExchanges, "industry": cd.industry, "category": cd.category,
        "timeZoneId": cd.timeZoneId, "marketRuleIds": cd.marketRuleIds,
    }


class Probe:
    def __init__(self) -> None:
        self.ib = IB()
        self.errors: list[dict] = []
        self.sem = asyncio.Semaphore(MAX_IN_FLIGHT)
        self.in_flight = 0
        self.peak_in_flight = 0
        self.n_requests = 0
        self.step = "connect"
        self.open_lines: dict[int, Contract] = {}
        self.ib.errorEvent += self._on_error

    def _on_error(self, reqId, code, msg, contract) -> None:
        self.errors.append({
            "t": round(time.time(), 2), "step": self.step, "reqId": reqId, "code": code,
            "msg": (msg or "")[:300],
            "contract": None if contract is None else
            f"{contract.secType}:{contract.symbol}:{contract.conId}:{contract.currency}",
        })

    async def bounded(self, coro_factory, timeout=REQ_TIMEOUT):
        async with self.sem:
            self.in_flight += 1
            self.n_requests += 1
            self.peak_in_flight = max(self.peak_in_flight, self.in_flight)
            t0 = time.perf_counter()
            try:
                res = await asyncio.wait_for(coro_factory(), timeout)
                err = None
            except asyncio.TimeoutError:
                res, err = None, f"timeout>{timeout}s"
            except Exception as e:  # noqa: BLE001 - probe records everything
                res, err = None, f"{type(e).__name__}: {e}"
            finally:
                self.in_flight -= 1
            return res, round(time.perf_counter() - t0, 2), err

    async def connect(self) -> int:
        for cid in CLIENT_IDS:
            try:
                await self.ib.connectAsync(HOST, PORT, clientId=cid, timeout=15, readonly=True,
                                           fetchFields=StartupFetch(0))
                return cid
            except Exception as e:  # noqa: BLE001
                self.errors.append({"step": "connect", "clientId": cid, "msg": f"{type(e).__name__}: {e}"})
                self.ib.disconnect()
                await asyncio.sleep(1)
        raise SystemExit("could not connect on clientIds 41-44")

    async def details(self, contract: Contract, label: str) -> dict:
        res, secs, err = await self.bounded(lambda: self.ib.reqContractDetailsAsync(contract))
        rows = [cd_row(cd) for cd in (res or [])]
        return {"label": label, "secs": secs, "err": err, "n": len(rows), "rows": rows}


def field_coverage(rows: list[dict]) -> dict:
    keys = ["cusip", "isin", "coupon", "maturity", "issueDate", "descAppend", "bondType", "couponType",
            "ratings", "notes", "nextOptionDate", "longName", "marketName", "minTick", "currency",
            "primaryExchange", "validExchanges"]
    out = {}
    for k in keys:
        out[k] = sum(1 for r in rows if r.get(k) not in (None, "", 0, 0.0))
    for k in ("callable", "putable", "convertible"):
        out[k + "_true"] = sum(1 for r in rows if r.get(k))
    return out


def summarise_issuer(rows: list[dict], today: str) -> dict:
    mats = sorted(r["maturity"] for r in rows if r.get("maturity"))
    return {
        "n": len(rows),
        "currencies": sorted({r["currency"] for r in rows}),
        "matured": sum(1 for m in mats if m.replace("/", "")[:8] < today),
        "mat_min": mats[0] if mats else None, "mat_max": mats[-1] if mats else None,
        "longNames": sorted({(r.get("longName") or "")[:60] for r in rows})[:15],
        "descAppend_sample": sorted({(r.get("descAppend") or "")[:60] for r in rows})[:15],
        "bondTypes": sorted({r.get("bondType") or "" for r in rows}),
        "ratings_sample": sorted({r.get("ratings") or "" for r in rows})[:6],
        "notes_sample": sorted({(r.get("notes") or "")[:80] for r in rows})[:6],
        "coverage": field_coverage(rows),
    }


DESC_RE = re.compile(r"^(\S+)\s+(Float|[\d.]+(?:\s+\d+/\d+)?)\s+(\d\d)/(\d\d)/(\d{2}|\d{4})\s*$")


def parse_desc(desc: str) -> dict:
    """'CRWV 9 1/4 06/01/30' -> {issuer, coupon, maturity}. The issuer search only fills descAppend."""
    m = DESC_RE.match(desc or "")
    if not m:
        return {}
    cpn = m.group(2)
    if cpn != "Float":
        parts = cpn.split()
        val = float(parts[0])
        if len(parts) == 2:
            a, b = parts[1].split("/")
            val += int(a) / int(b)
        cpn = round(val, 4)
    yy = m.group(5)
    year = int(yy) if len(yy) == 4 else 2000 + int(yy) if int(yy) < 80 else 1900 + int(yy)
    return {"issuer": m.group(1), "coupon": cpn, "maturity": f"{year}{m.group(3)}{m.group(4)}"}


COMPACT_KEYS = ("conId", "tradingClass", "isin", "secIdList", "descAppend", "desc_coupon", "desc_maturity")


def compact(out: dict) -> None:
    """Keep the raw file small: the issuer search fills only these fields anyway."""
    for sym, rows in out.get("all_bonds", {}).items():
        out["all_bonds"][sym] = [{k: r.get(k) for k in COMPACT_KEYS} for r in rows]
    if "deep_conid" in out:
        out["deep_conid"]["rows"] = out["deep_conid"]["rows"][:3]


def load_raw() -> dict:
    try:
        return json.loads(OUT.read_text())
    except (OSError, ValueError):
        return {}


async def part_issuers(p: "Probe", out: dict, today: str, pack: dict) -> None:
    # 1b. ISIN -> IB issuer symbol discovery
    p.step = "isin_lookup"
    isin_jobs = []
    for sym, stems in ISIN_STEMS.items():
        for stem in stems:
            isin = isin_check_digit(stem)
            # NB: exchange must be EMPTY for an ISIN lookup; exchange="SMART" returns nothing.
            c = Contract(secType="BOND", secIdType="ISIN", secId=isin)
            isin_jobs.append((sym, isin, p.details(c, f"{sym} ISIN {isin}")))
    isin_res = await asyncio.gather(*(j[2] for j in isin_jobs))
    out["isin_lookup"] = [{
        "cockpit": j[0], "isin": j[1], "secs": r["secs"], "err": r["err"], "n": r["n"],
        "ib_symbols": sorted({x["tradingClass"] for x in r["rows"]})} for j, r in zip(isin_jobs, isin_res)]
    discovered: dict[str, set] = {}
    for j, r in zip(isin_jobs, isin_res):
        for x in r["rows"]:
            discovered.setdefault(j[0], set()).add(x["tradingClass"])

    # 1a. name search: does reqMatchingSymbols expose bonds?
    p.step = "matching_symbols"
    ms = {}
    for q in ("CoreWeave", "Siemens", "Toyota"):
        res, secs, err = await p.bounded(lambda: p.ib.reqMatchingSymbolsAsync(q), timeout=20)
        ms[q] = {"secs": secs, "err": err, "hits": [
            {"symbol": d.contract.symbol, "secType": d.contract.secType, "primaryExchange": d.contract.primaryExchange,
             "currency": d.contract.currency, "derivativeSecTypes": d.derivativeSecTypes} for d in (res or [])][:8]}
        await asyncio.sleep(1.2)
    out["matching_symbols"] = ms

    # 1. issuer queries
    p.step = "issuer_details"

    def job(sym, ib_sym, ccy):
        kw = dict(symbol=ib_sym, exchange="SMART")
        if ccy:
            kw["currency"] = ccy
        return (sym, ib_sym, ccy, p.details(Bond(**kw), f"{sym} {ib_sym} {ccy or '-'}"))

    jobs = []                                   # stage A: no currency (US also USD)
    for sym, cands, ccys in US:
        for ccy in [None] + ccys:
            jobs.append(job(sym, cands[0], ccy))
    for sym, cands, ccys in NON_US:
        for ib_sym in dict.fromkeys(cands + sorted(discovered.get(sym, set()))):
            if ib_sym not in GIANTS:
                jobs.append(job(sym, ib_sym, None))
    t_issuers = time.perf_counter()
    results = list(await asyncio.gather(*(j[3] for j in jobs)))
    hits = {(j[0], j[1]) for j, r in zip(jobs, results) if r["n"]}       # stage B: hits x currency
    us_syms = {u[0] for u in US}
    jobs_b = [job(sym, ib_sym, ccy) for sym, ib_sym in sorted(hits) if sym not in us_syms
              for ccy in dict(NON_US_CCY)[sym]]
    results += list(await asyncio.gather(*(j[3] for j in jobs_b)))
    jobs += jobs_b
    out["issuer_phase_wall_s"] = round(time.perf_counter() - t_issuers, 2)
    issuers: dict = {}
    by_issuer: dict[str, dict] = {}
    for (sym, ib_sym, ccy, _), r in zip(jobs, results):
        issuers.setdefault(sym, {"cockpit_n": (pack.get(sym) or {}).get("n"),
                                 "cockpit_subs": [s["name"] for s in (pack.get(sym) or {}).get("subs", [])],
                                 "queries": []})
        issuers[sym]["queries"].append({"ib_symbol": ib_sym, "currency": ccy, "n": r["n"], "secs": r["secs"],
                                        "err": r["err"]})
        for row in r["rows"]:
            row.update({"desc_" + k: v for k, v in parse_desc(row["descAppend"]).items()})
            by_issuer.setdefault(sym, {})[row["conId"]] = row
    for sym, d in issuers.items():
        rows = list(by_issuer.get(sym, {}).values())
        mats = sorted(r.get("desc_maturity") or "" for r in rows if r.get("desc_maturity"))
        d["union"] = summarise_issuer(rows, today)
        d["union"].update({"desc_mat_min": mats[0] if mats else None, "desc_mat_max": mats[-1] if mats else None,
                           "desc_matured": sum(1 for m in mats if m < today),
                           "with_cusip": sum(1 for r in rows if "CUSIP" in r["secIdList"]),
                           "isin_prefixes": sorted({(r["isin"] or "")[:2] for r in rows}),
                           "float": sum(1 for r in rows if r.get("desc_coupon") == "Float")})
    out["issuers"] = issuers
    out["all_bonds"] = {sym: list(rows.values()) for sym, rows in by_issuer.items()}
    crwv = out["all_bonds"].get("CRWV", [])
    out["crwv_144a_found"] = [(r["descAppend"], r["isin"], "CUSIP" in r["secIdList"]) for r in crwv
                              if r.get("desc_coupon") in (9.25, 9.0) and str(r.get("desc_maturity"))[:4] in ("2030", "2031")]


def pick_live(raw: dict, today: str, syms=("F", "CRWV", "SIE.DE"), k=1) -> list[dict]:
    out = []
    for sym in syms:
        rows = [r for r in raw.get("all_bonds", {}).get(sym, [])
                if r.get("desc_maturity", "0") > today and r.get("desc_coupon") != "Float"]
        rows.sort(key=lambda r: r["desc_maturity"])
        if rows:
            step = max(1, len(rows) // (k + 1))
            out += [rows[min(len(rows) - 1, step * (i + 1))] for i in range(k)]
    return out


async def part_deep(p: "Probe", out: dict, today: str) -> None:
    """Full contract details by conId (the issuer search only fills descAppend/ISIN), ISIN lookup
    variants, CRWV converts, HSBC (largest issuer) alone with a long timeout."""
    raw = load_raw()
    bonds = raw.get("all_bonds", {})
    p.step = "deep_conid"
    sample = list(bonds.get("CRWV", []))
    for sym, k in (("F", 12), ("SIE.DE", 5), ("7203.T", 5), ("BMW.DE", 4), ("T", 4)):
        rows = sorted(bonds.get(sym, []), key=lambda r: r.get("desc_maturity") or "")
        step = max(1, len(rows) // k)
        sample += rows[::step][:k]
        if sym == "F":   # include matured and non-US-ISIN rows
            sample += [r for r in rows if (r.get("desc_maturity") or "9") < today][:2]
            sample += [r for r in rows if (r.get("isin") or "")[:2] in ("CN", "CA", "MX")][:3]
    seen = set()
    sample = [r for r in sample if not (r["conId"] in seen or seen.add(r["conId"]))]
    t0 = time.perf_counter()
    res = await asyncio.gather(*(p.details(Contract(conId=r["conId"], exchange="SMART"), f"conId {r['conId']}")
                                 for r in sample))
    full = []
    for r_in, r in zip(sample, res):
        row = r["rows"][0] if r["rows"] else {"conId": r_in["conId"]}
        row["_secs"], row["_err"], row["_descAppend_search"] = r["secs"], r["err"], r_in["descAppend"]
        full.append(row)
    out["deep_conid"] = {"n": len(sample), "wall_s": round(time.perf_counter() - t0, 2),
                         "lat_median": sorted(x["_secs"] for x in full)[len(full) // 2],
                         "lat_max": max(x["_secs"] for x in full),
                         "coverage": field_coverage([x for x in full if x.get("descAppend") is not None]),
                         "rows": full}

    p.step = "deep_isin_variants"
    variants = []
    for isin in ("USU2069EAA83", "US21873SAB43", "US21873SAD09", "US21873SAL25", "XS2056488013", "USN82008AU28"):
        variants += [
            (isin, "secId+SMART", Contract(secType="BOND", secIdType="ISIN", secId=isin, exchange="SMART")),
            (isin, "secId+noexch", Contract(secType="BOND", secIdType="ISIN", secId=isin)),
            (isin, "symbol=ISIN", Contract(secType="BOND", symbol=isin, exchange="SMART")),
        ]
    variants.append(("21873SAB4", "symbol=CUSIP", Contract(secType="BOND", symbol="21873SAB4", exchange="SMART")))
    variants.append(("21873SAD0", "symbol=CUSIP", Contract(secType="BOND", symbol="21873SAD0", exchange="SMART")))
    vres = await asyncio.gather(*(p.details(c, f"{i} {how}") for i, how, c in variants))
    out["deep_isin_variants"] = [{"id": i, "how": how, "n": r["n"], "secs": r["secs"], "err": r["err"],
                                  "desc": [x["descAppend"] for x in r["rows"][:2]],
                                  "longName": [x["longName"] for x in r["rows"][:2]]}
                                 for (i, how, _), r in zip(variants, vres)]

    p.step = "deep_hsbc"
    hs = []
    for ccy in (None,):
        kw = dict(symbol="HSBC", exchange="SMART")
        if ccy:
            kw["currency"] = ccy
        res, secs, err = await p.bounded(lambda: p.ib.reqContractDetailsAsync(Bond(**kw)), timeout=150)
        rows = [cd_row(cd) for cd in (res or [])]
        for row in rows:
            row.update({"desc_" + k: v for k, v in parse_desc(row["descAppend"]).items()})
        hs.append({"currency": ccy, "n": len(rows), "secs": secs, "err": err,
                   "tradingClasses": sorted({r["tradingClass"] for r in rows}),
                   "desc_matured": sum(1 for r in rows if (r.get("desc_maturity") or "9") < today),
                   "isin_prefixes": sorted({(r["isin"] or "")[:2] for r in rows}),
                   "live_distinct_cpn_mat": len({(r.get("desc_coupon"), r.get("desc_maturity")) for r in rows
                                                 if (r.get("desc_maturity") or "0") >= today}),
                   "cusip6_top": Counter(r["secIdList"].get("CUSIP", "")[:6] for r in rows
                                         if r["secIdList"].get("CUSIP")).most_common(8)})
    out["deep_hsbc"] = hs     # 100k+ lines: summary only, rows are not kept


def pick_by_isin_prefix(raw: dict, today: str, wanted=(("SIE.DE", "DE"), ("7203.T", "JP"), ("BMW.DE", "CN"),
                                                       ("7203.T", "AU"))) -> list[dict]:
    out = []
    for sym, pfx in wanted:
        rows = sorted((r for r in raw.get("all_bonds", {}).get(sym, [])
                       if (r.get("isin") or "").startswith(pfx) and r.get("desc_maturity", "0") > today
                       and r.get("desc_coupon") != "Float"), key=lambda r: r["desc_maturity"])
        if rows:
            out.append(rows[len(rows) // 2])
    return out


async def part_md(p: "Probe", out: dict, today: str, key: str = "mktdata", nonusd: bool = False) -> None:
    """Streaming market data (snapshot=False, regulatorySnapshot=False), every line cancelled."""
    raw = load_raw()
    pick = pick_by_isin_prefix(raw, today) if nonusd else pick_live(raw, today)
    out[key + "_conids"] = [{"conId": r["conId"], "descAppend": r["descAppend"], "isin": r["isin"]} for r in pick]
    md: dict = {}
    if not pick:
        out[key] = md
        return
    p.step = "mktdata_qualify"
    contracts = [Contract(conId=r["conId"], exchange="SMART") for r in pick]
    p.n_requests += len(contracts)
    await asyncio.wait_for(p.ib.qualifyContractsAsync(*contracts), 30)
    md["qualified"] = [{"conId": c.conId, "localSymbol": c.localSymbol, "currency": c.currency,
                        "exchange": c.exchange} for c in contracts]
    for mdt in ((1,) if nonusd else (1, 3)):
        p.step = f"{key}_type{mdt}"
        p.ib.reqMarketDataType(mdt)
        seen: dict[int, dict] = {c.conId: {"updates": 0} for c in contracts}

        def on_update(tk, seen=seen):
            s = seen.get(tk.contract.conId)
            if s is not None:
                s["updates"] += 1

        tickers = []
        for c in contracts:
            p.n_requests += 1
            tk = p.ib.reqMktData(c, "", snapshot=False, regulatorySnapshot=False)
            p.open_lines[c.conId] = c
            tk.updateEvent += on_update
            tickers.append(tk)
        await asyncio.sleep(10)
        for c, tk in zip(contracts, tickers):
            p.ib.cancelMktData(c)
            p.open_lines.pop(c.conId, None)
            tk.updateEvent -= on_update
            vals = {"marketDataType": tk.marketDataType, "bid": tk.bid, "ask": tk.ask, "last": tk.last,
                    "close": tk.close, "bidSize": tk.bidSize, "askSize": tk.askSize, "bidYield": tk.bidYield,
                    "askYield": tk.askYield, "lastYield": tk.lastYield, "n_ticks": len(tk.ticks)}
            seen[c.conId].update({k: (None if isinstance(v, float) and v != v else v) for k, v in vals.items()})
        md[f"type{mdt}"] = {str(k): v for k, v in seen.items()}
        await asyncio.sleep(1)
    p.ib.reqMarketDataType(1)
    hist = {}
    c0 = contracts[0]
    for what in (("BID",) if nonusd else ("BID", "ASK", "MIDPOINT", "YIELD_BID")):
        p.step = f"hist_{what}"
        res, secs, err = await p.bounded(lambda: p.ib.reqHistoricalDataAsync(
            c0, endDateTime="", durationStr="1 M", barSizeSetting="1 day", whatToShow=what,
            useRTH=True, formatDate=1, timeout=30), timeout=40)
        bars = list(res or [])
        hist[what] = {"secs": secs, "err": err, "n_bars": len(bars),
                      "first": None if not bars else {"date": str(bars[0].date), "close": bars[0].close},
                      "last": None if not bars else {"date": str(bars[-1].date), "close": bars[-1].close}}
    md["historical"] = {"conId": c0.conId, "localSymbol": c0.localSymbol, "by_whatToShow": hist}
    out[key] = md


async def part_scanner(p: "Probe", out: dict) -> None:
    p.step = "scanner_params"
    xml, secs, err = await p.bounded(lambda: p.ib.reqScannerParametersAsync(), timeout=60)
    scan = {"secs": secs, "err": err, "xml_bytes": len(xml or "")}
    if xml:
        try:
            root = ET.fromstring(xml)
            insts = {(i.findtext("name"), i.findtext("type"), i.findtext("secType")) for i in root.iter("Instrument")}
            scan["bond_instruments"] = sorted(x for x in insts if any("BOND" in (v or "").upper() for v in x))
            scan["bond_locations"] = sorted({lc.findtext("locationCode") for lc in root.iter("Location")
                                             if "BOND" in (lc.findtext("locationCode") or "").upper()})
            codes = {}
            for sc in root.iter("ScanType"):
                inst = sc.findtext("instruments") or ""
                if "BOND" in inst.upper():
                    codes[sc.findtext("scanCode")] = sc.findtext("displayName")
            scan["bond_scan_codes"] = codes
        except ET.ParseError as e:
            scan["parse_error"] = str(e)
    out["scanner"] = scan


async def main(parts: list[str]) -> None:
    guard()
    t_start = time.perf_counter()
    today = dt.datetime.now(SGT).strftime("%Y%m%d")
    pack = json.loads(PACK.read_text())["rows"] if PACK.exists() else {}
    p = Probe()
    out = load_raw()
    out.setdefault("runs", []).append({"at": dt.datetime.now(SGT).isoformat(timespec="seconds"), "parts": parts})
    out["rules"] = {"clientId_candidates": CLIENT_IDS, "max_in_flight": MAX_IN_FLIGHT, "snapshot": False}
    try:
        cid = await p.connect()
        out["clientId"] = cid
        out["serverVersion"] = p.ib.client.serverVersion()
        p.step = "farm_status"
        await asyncio.sleep(3)
        if "issuers" in parts:
            await part_issuers(p, out, today, pack)
            OUT.parent.mkdir(parents=True, exist_ok=True)
            OUT.write_text(json.dumps(out, indent=1, default=str))   # md/deep read the bond list back
        if "deep" in parts:
            await part_deep(p, out, today)
        if "md" in parts:
            await part_md(p, out, today)
        if "md_nonusd" in parts:
            await part_md(p, out, today, key="mktdata_nonusd", nonusd=True)
        if "scanner" in parts:
            await part_scanner(p, out)
    finally:
        p.step = "disconnect"
        for c in list(p.open_lines.values()):
            p.ib.cancelMktData(c)
        p.ib.disconnect()
    run = out["runs"][-1]
    run.update({"n_requests": p.n_requests, "peak_in_flight": p.peak_in_flight,
                "wall_s": round(time.perf_counter() - t_start, 1),
                "error_codes": dict(Counter(f"{e.get('step')}:{e.get('code')}" for e in p.errors))})
    out.setdefault("errors_by_run", []).append([e for e in p.errors if e.get("code") not in (2113, 2130)])
    compact(out)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print(f"wrote {OUT.relative_to(ROOT)}  parts={parts} wall={run['wall_s']}s requests={p.n_requests} "
          f"peak_in_flight={p.peak_in_flight} codes={run['error_codes']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--parts", default="issuers,deep,md,scanner",
                    help="comma list of: issuers, deep, md, md_nonusd, scanner (deep/md reuse the saved issuer list)")
    asyncio.run(main([x.strip() for x in ap.parse_args().parts.split(",") if x.strip()]))
