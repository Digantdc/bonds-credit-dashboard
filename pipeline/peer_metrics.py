#!/usr/bin/env python3
"""peer_metrics.py — the cockpit's equity metrics, cut down to the bond universe.

The Peers panel compares issuers on three faces: credit (this dashboard's own numbers), performance and
fundamentals. The last two already exist in the cockpit, keyed by the same symbol this dashboard stores as
`ck` on every issuer family — a direct join, no normalisation (1,735 of 1,743 bond symbols match; the eight
misses sit below the cockpit's $300M scanner floor and simply have no fundamentals).

Rather than have the browser read 41 MB of cockpit JSON, this writes one compact file keyed by cockpit symbol
with only the fields the peer faces use. Coverage note carried through to the UI: the cockpit deliberately
NULLS EV multiples, gross/FCF margin and net-debt/EBITDA for Financials and Real Estate (ROE substitutes for
ROIC there), and financials dominate the bond universe — so those gaps are by design, not missing data.
"""
import json, os, sys, time

DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CK = os.path.join(DIR, "..", "sp500-dashboard", "web", "data")
OUT = os.path.join(DIR, "web", "data", "peers_ext.json")

# field -> source file. Chosen for coverage on the bond subset (all ≥90% except where the cockpit nulls
# financials by design); percentile twins (_p) come along for the ones where a cross-border read needs them.
FUND = ["fwd_pe", "pe", "pb", "ps", "ev_s", "fcf_yield", "rev_g", "eps_g", "op_margin", "gross_margin",
        "roic", "roe", "nd_ebitda", "de", "div_yield", "shy", "current_ratio", "asset_turn", "payout",
        "beta", "rule40", "upside", "rating", "q_score", "v_score", "g_score", "roic_p", "fwd_pe_p"]
VAL = ["wacc", "coe", "roic_spread", "roic_spread_p", "ev_ebitda_now", "ocf_ebitda", "capex_int", "equity_assets"]
ROT = ["r_1w", "r_1m", "r_3m", "r_6m", "r_1y", "ytd", "mom_score", "accel", "atr_pct", "from_52w_high",
       "rng52w_pos", "above200", "avg_val20", "rs_3m", "sector", "region"]


def load(name):
    p = os.path.join(CK, name)
    if not os.path.exists(p):
        sys.exit(f"peer_metrics: missing {p} — the cockpit must have been built at least once")
    with open(p) as fh:
        return json.load(fh)


def keep(src, fields):
    """Only the fields we use, and only when they carry a value — nulls cost bytes and mean the same as absent."""
    return {k: src[k] for k in fields if src.get(k) is not None}


def main():
    t0 = time.time()
    wanted = set()
    iss = json.load(open(os.path.join(DIR, "web", "data", "issuers.json")))
    for r in iss["rows"]:
        if r.get("ck"):
            wanted.add(r["ck"])

    fund = load("fundamentals.json")["rows"]
    val = load("valuation.json")["rows"]
    rot = {r["symbol"]: r for r in load("rotation.json")["rows"]}

    rows, hit = {}, {"fund": 0, "val": 0, "rot": 0}
    for sym in sorted(wanted):
        rec = {}
        if sym in fund:
            rec.update(keep(fund[sym], FUND)); hit["fund"] += 1
        if sym in val:
            rec.update(keep(val[sym], VAL)); hit["val"] += 1
        if sym in rot:
            rec.update(keep(rot[sym], ROT)); hit["rot"] += 1
        if rec:
            rows[sym] = rec

    out = {"meta": {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "as_of": load("rotation.json").get("as_of"),
                    "n": len(rows), "wanted": len(wanted), "matched": hit,
                    "note": "cockpit equity metrics for bond issuers, keyed by cockpit symbol (issuers.json `ck`). "
                            "EV multiples, gross/FCF margin and net debt/EBITDA are nulled for Financials and Real "
                            "Estate by the cockpit's own method — absent, not missing."},
           "rows": rows}
    with open(OUT, "w") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print(f"peer_metrics: {len(rows)} symbols of {len(wanted)} wanted "
          f"(fundamentals {hit['fund']}, valuation {hit['val']}, rotation {hit['rot']}) "
          f"→ {OUT} ({os.path.getsize(OUT)/1e6:.2f} MB, {time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
