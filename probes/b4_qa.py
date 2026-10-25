"""B4 QA: the merged company pack vs a baseline pack (normally the live one) -> state/bond_coverage/B4_qa.md.

Usage: python3 probes/b4_qa.py BASELINE.json [MERGED.json]
  BASELINE  a copy of https://markets.digantdc.com/data/company_bonds.json (fetch it once, outside this script)
  MERGED    default state/bond_coverage/company_bonds.merged.json (the staged pack while MERGE_HOLD exists),
            else pass the live cockpit web/data/company_bonds.json after the hold is lifted.
Pure file reads; no network.
"""
import datetime as dt
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import bond_master as BM  # noqa: E402

OUT = ROOT / "state" / "bond_coverage" / "B4_qa.md"
SPOTS = ["CRWV", "F", "T", "7203.T", "2330.TW", "HDFCBANK.NS", "BMW.DE", "GOOGL", "AAPL"]


def load(p):
    return json.load(open(p, encoding="utf-8"))


def main(argv):
    base_p = Path(argv[1])
    merged_p = Path(argv[2]) if len(argv) > 2 else ROOT / "state" / "bond_coverage" / "company_bonds.merged.json"
    base, merged = load(base_p)["rows"], load(merged_p)
    mrows = merged["rows"]
    master = BM.load_master() or {"companies": {}, "meta": {}}
    uni = {r["symbol"]: r for r in load(BM.UNIVERSE)["rows"]}
    pairs = BM.same_company(uni, BM.read_json(BM.DUP_LINES))
    region = lambda s: (uni.get(s) or {}).get("region") or "?"          # noqa: E731
    big = {s for s, r in uni.items() if (r.get("mcap") or 0) >= 10e9}
    L = []
    w = L.append
    as_of = (merged.get("meta") or {}).get("as_of")
    w(f"# B4 QA — merged company pack vs live baseline ({dt.date.today().isoformat()})\n")
    w(f"Baseline: `{base_p.name}` ({base_p.stat().st_size / 1e6:.2f} MB, {len(base):,} rows). Merged: "
      f"`{merged_p.name}` ({merged_p.stat().st_size / 1e6:.2f} MB, {len(mrows):,} rows). Pack as_of {as_of}. "
      f"Master: {master['meta'].get('n_bonds', 0):,} bonds / {master['meta'].get('n_companies', 0):,} companies, "
      f"sources used: {', '.join(k for k, v in master['meta'].get('sources', {}).items() if isinstance(v, dict) and v.get('used'))}; "
      f"missing: {', '.join(k for k, v in master['meta'].get('sources', {}).items() if isinstance(v, dict) and not v.get('used')) or 'none'}.\n")

    # 1. no company loses bonds or curve points
    lost_b, lost_c = [], []
    for ck, r in base.items():
        m = mrows.get(ck)
        bs = {b[6] for b in r.get("bonds") or []}
        ms = {b[6] for b in (m or {}).get("bonds") or []}
        if bs - ms:
            lost_b.append((ck, len(bs - ms)))
        cp = sum(1 for b in r.get("bonds") or [] if b[0] is not None and b[1] is not None)
        mp = sum(1 for b in (m or {}).get("bonds") or [] if b[0] is not None and b[1] is not None)
        if mp < cp:
            lost_c.append((ck, cp, mp))
    slots_same = all(list(b[:13]) in [list(x[:13]) for x in mrows[ck]["bonds"]] for ck, r in base.items()
                     for b in (r.get("bonds") or [])[:3])
    w("## 1. Nothing lost\n")
    w(f"- companies losing a listed bond: **{len(lost_b)}** {lost_b[:10]}")
    w(f"- companies losing curve points: **{len(lost_c)}** {lost_c[:10]}")
    w(f"- every baseline row still present: **{all(ck in mrows for ck in base)}**; baseline tuples identical in slots 0-12 "
      f"(first 3 per row checked): **{slots_same}**")
    shadow = [ck for ck in mrows if ck not in base and any(p in base for p in pairs.get(ck, ()))]
    w(f"- new rows that would hide a same-company line's TradingView family (Company view falls back to it): "
      f"**{len(shadow)}** {shadow[:10]}\n")

    # 2. coverage by market
    def seen(rows):
        """companies whose Company view shows bonds: own row, or a same-company line / A+H twin with one"""
        s = set(rows)
        return s | {x for x in uni if x not in s and any(p in s for p in pairs.get(x, ()))}
    b_seen, m_seen = seen(base), seen(mrows)
    cnt = lambda S: Counter(region(s) for s in S if s in uni)              # noqa: E731
    cb, cm, tot = cnt(b_seen), cnt(m_seen), Counter(region(s) for s in uni)
    w("## 2. Companies whose Company view lists bonds, by market\n")
    w("| Market | Cockpit cos | Before | After | Gain |\n|---|---:|---:|---:|---:|")
    for reg_, n in tot.most_common():
        w(f"| {reg_} | {n:,} | {cb[reg_]:,} | {cm[reg_]:,} | +{cm[reg_] - cb[reg_]:,} |")
    w(f"| **All** | {sum(tot.values()):,} | {sum(cb.values()):,} | {sum(cm.values()):,} | +{sum(cm.values()) - sum(cb.values()):,} |")
    w(f"\n>= USD 10B mcap: before {len(b_seen & big):,} / {len(big):,}, after {len(m_seen & big):,} / {len(big):,}.")
    nb = sum(len(r.get("bonds") or []) for r in base.values())
    nm = sum(len(r.get("bonds") or []) for r in mrows.values())
    na = sum(r.get("n_all") or len(r.get("bonds") or []) for r in mrows.values())
    npx = sum(r.get("n_priced") or 0 for r in mrows.values())
    srcs = Counter()
    for r in mrows.values():
        for b in r.get("bonds") or []:
            srcs[b[13] if len(b) > 13 else "tv"] += 1
    w(f"Bonds listed in the pack: before {nb:,}, after {nm:,} (cap 80/company); every known live bond (n_all) "
      f"{na:,}, of which priced {npx:,}. Listed by source: {dict(srcs.most_common())}.\n")

    # 3. spot checks
    w("## 3. Spot checks\n")
    for ck in SPOTS:
        row_ck = ck if ck in mrows else next((p for p in pairs.get(ck, ()) if p in mrows), None)
        r = mrows.get(row_ck) if row_ck else None
        br = base.get(ck) or next((base[p] for p in pairs.get(ck, ()) if p in base), None)
        if not r:
            w(f"- **{ck}**: no row (before: {len(br['bonds']) if br else 0} bonds)")
            continue
        via = f" (filed under {row_ck})" if row_ck != ck else ""
        w(f"- **{ck}**{via}: before {len(br['bonds']) if br else 0} listed → after {len(r['bonds'])} listed, "
          f"n_all {r.get('n_all')}, priced {r.get('n_priced')}, sources {r.get('sources')}")
        if ck == "CRWV":
            for b in r["bonds"]:
                w(f"    - {b[7]} {b[5]} · {b[13]} · {'priced ' + str(b[4]) if b[14] else 'unpriced'}"
                  f"{' · YTW ' + str(b[1]) if b[1] is not None else ''}")
        if ck == "2330.TW":
            mc = master["companies"].get(row_ck) or {}
            tp = sum(1 for b in mc.get("bonds", {}).values() if "tpex" in b["sources"])
            w(f"    - TPEx bonds in the master for this company: {tp}")

    # 4. sanity on every bond in the master and the pack
    w("\n## 4. Sanity\n")
    bad = Counter()
    ex = defaultdict(list)
    for ck, c in master["companies"].items():
        isins = [b["isin"] for b in c["bonds"].values() if b.get("isin")]
        if len(isins) != len(set(isins)):
            bad["dup_isin_company"] += 1
            ex["dup_isin_company"].append(ck)
        for k, b in c["bonds"].items():
            cp = b.get("coupon")
            if cp is not None and not (0 <= cp <= 25):
                bad["coupon_out_of_0_25"] += 1
                ex["coupon_out_of_0_25"].append(f"{ck}:{k}:{cp}")
            if b.get("maturity") and str(b["maturity"])[:10] <= master["meta"].get("as_of", ""):
                bad["maturity_not_future"] += 1
            if not b.get("ccy"):
                bad["ccy_missing"] += 1
                ex["ccy_missing"].append(f"{ck}:{k}")
            if not b.get("maturity"):
                bad["maturity_unknown_or_perpetual"] += 1
    for ck, r in mrows.items():
        syms = [b[6] for b in r.get("bonds") or []]
        if len(syms) != len(set(syms)):
            bad["pack_dup_bond_in_row"] += 1
            ex["pack_dup_bond_in_row"].append(ck)
    w(f"- counts: {dict(bad) or 'all clean'}")
    for k, v in ex.items():
        w(f"- {k} examples: {v[:8]}")
    w(f"- ck conflicts logged: {master['meta'].get('n_conflicts')} (state/bond_coverage/B4_conflicts.json); "
      f"filed under another line: {master['meta'].get('filed_under')}")
    w(f"- master drops: {master['meta'].get('dropped')}")
    tags = master["meta"].get("sources", {}).get("ibkr_entity_tags")
    w("\n## 5. Decisions and open items\n")
    w("- **Publish gate**: `state/bond_coverage/MERGE_HOLD` exists, so every export (incl. the scheduled bonds run) keeps the "
      "live pack TradingView-only and writes the merged pack to `state/bond_coverage/company_bonds.merged.json`. To go live: "
      "`rm state/bond_coverage/MERGE_HOLD && python3 pipeline/export_company_pack.py`, then publish data as usual. The "
      "company.js / company_charts.js changes are localhost-only under `.deploy-hold`; the old published company.js reads "
      "slots 0-12 only, so the merged data also renders there (no Source column, unpriced rows show blank yield/price).")
    w("- **Size floor deviation**: USD 50M applies to FIRDS / IBKR bonds only; TradingView and exchange/regulator listings "
      "(TPEx, Bond Central, SSE/SZSE, HKEX, JPX, SGX) are kept at any size, else TSMC would show 72 of its 79 TPEx bonds "
      "(TWD 0.7-1.6bn tranches) and India/China would lose many listed NCDs. The 80-bond cap (priced first, then by face) "
      "keeps lists readable; n_all still counts everything.")
    w(f"- **IBKR triage**: families > {BM.BIG_FAMILY} IB lines (WFC, the Chinese banks, DOW, VZ, Toyota, MUFG, BMW, GE, OZK) "
      "and giant shelves count only cross-confirmed lines, so BMW.DE / 7203.T / VZ gain little until FIRDS lands; entity tags: "
      f"{tags}.")
    w("- **Filed under**: a symbol without a TradingView family whose other line / A+H twin has one gets its bonds on that "
      "row (the Company view already falls back to it), e.g. 2330.TW -> TSM, GOOGL -> GOOG; no new row hides such a family.")
    w("- **Open**: ccy unknown on a few bonds (HKEX amount ccy, JPX, IB lines no ccy filter matched); Korea has no source "
      "(KRX login / data.go.kr key); Japan only TV + JPX PRO-BOND; FIRDS (B3) not merged yet; IB pricing covers few bonds.")
    w("- **Re-run** after `data/bond_sources/firds.json` lands or the SSE crawl rewrites `china.json`: "
      "`python3 pipeline/bond_master.py && python3 pipeline/export_company_pack.py && python3 probes/b4_qa.py <baseline.json>`.")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv)
