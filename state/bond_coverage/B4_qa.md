# B4 QA — merged company pack vs live baseline (2026-10-14)

Baseline: `live_company_bonds.json` (3.47 MB, 1,733 rows). Merged: `company_bonds.merged.json` (5.79 MB, 2,841 rows). Pack as_of 2026-10-13. Master: 30,254 bonds / 2,840 companies, sources used: tv, taiwan, india, china, hongkong, japan, singapore, ibkr, ibkr_giants; missing: firds.

## 1. Nothing lost

- companies losing a listed bond: **0** []
- companies losing curve points: **0** []
- every baseline row still present: **True**; baseline tuples identical in slots 0-12 (first 3 per row checked): **True**
- new rows that would hide a same-company line's TradingView family (Company view falls back to it): **0** []

## 2. Companies whose Company view lists bonds, by market

| Market | Cockpit cos | Before | After | Gain |
|---|---:|---:|---:|---:|
| China | 5,057 | 13 | 453 | +440 |
| United States | 3,669 | 1,119 | 1,355 | +236 |
| Japan | 1,464 | 38 | 40 | +2 |
| India | 1,107 | 23 | 198 | +175 |
| Hong Kong | 1,001 | 49 | 123 | +74 |
| Taiwan | 797 | 3 | 235 | +232 |
| Korea | 600 | 8 | 8 | +0 |
| Canada | 514 | 54 | 56 | +2 |
| UK | 383 | 96 | 96 | +0 |
| Australia | 354 | 38 | 38 | +0 |
| Sweden | 232 | 32 | 32 | +0 |
| France | 219 | 89 | 89 | +0 |
| Germany | 212 | 74 | 74 | +0 |
| Singapore | 203 | 7 | 11 | +4 |
| Switzerland | 159 | 52 | 52 | +0 |
| Italy | 135 | 14 | 15 | +1 |
| Norway | 115 | 24 | 24 | +0 |
| Spain | 102 | 20 | 20 | +0 |
| Poland | 90 | 5 | 5 | +0 |
| Finland | 69 | 29 | 29 | +0 |
| Netherlands | 64 | 15 | 15 | +0 |
| Denmark | 59 | 15 | 15 | +0 |
| **All** | 16,605 | 1,817 | 2,983 | +1,166 |

>= USD 10B mcap: before 1,036 / 2,174, after 1,218 / 2,174.
Bonds listed in the pack: before 15,219, after 27,145 (cap 80/company); every known live bond (n_all) 30,319, of which priced 18,157. Listed by source: {'tv': 16308, 'ibkr': 5480, 'bondcentral': 2005, 'sse': 1558, 'tpex': 1432, 'hkex': 207, 'szse': 145, 'jpx': 6, 'sgx': 4}.

## 3. Spot checks

- **CRWV**: before 2 listed → after 7 listed, n_all 7, priced 6, sources {'ibkr': 5, 'tv': 2}
    - 9.25% 01-JUN-2030 USD · ibkr · unpriced
    - 9% 01-FEB-2031 USD · ibkr · priced 82.69 · YTW 14.55
    - 9.75% 01-OCT-2031 USD · ibkr · priced 81.14 · YTW 15.309
    - 1.75% 01-DEC-2031 USD · tv · priced 92.56
    - 8.5% 15-JUL-2032 EUR · ibkr · priced 78.9 · YTW 13.942
    - 9.625% 15-JUL-2032 USD · ibkr · priced 78.74 · YTW 15.296
    - 2.875% 01-APR-2033 USD · tv · priced 97.25
- **F**: before 80 listed → after 80 listed, n_all 279, priced 121, sources {'ibkr': 162, 'tv': 117}
- **T**: before 78 listed → after 80 listed, n_all 144, priced 81, sources {'tv': 79, 'ibkr': 63, 'tpex': 2}
- **7203.T**: before 26 listed → after 26 listed, n_all 26, priced 26, sources {'tv': 26}
- **2330.TW** (filed under TSM): before 7 listed → after 80 listed, n_all 87, priced 7, sources {'tpex': 79, 'tv': 7, 'ibkr': 1}
    - TPEx bonds in the master for this company: 79
- **HDFCBANK.NS**: before 0 listed → after 39 listed, n_all 39, priced 0, sources {'bondcentral': 39}
- **BMW.DE**: before 19 listed → after 19 listed, n_all 19, priced 19, sources {'tv': 19}
- **GOOGL** (filed under GOOG): before 71 listed → after 73 listed, n_all 73, priced 71, sources {'tv': 71, 'ibkr': 2}
- **AAPL**: before 49 listed → after 52 listed, n_all 52, priced 50, sources {'tv': 49, 'ibkr': 3}

## 4. Sanity

- counts: {'maturity_unknown_or_perpetual': 872, 'ccy_missing': 172}
- ccy_missing examples: ['0016.HK:HK0000634557', '1997.HK:XS2932812972', '2891.TW:TW000F012GZ2', '8058.T:XS3000933294', '8058.T:XS3324530339', '8697.T:JP318320AHF7', '8TRA.DE:DE000A3LTF59', '8TRA.DE:DE000A3LTF67']
- ck conflicts logged: 517 (state/bond_coverage/B4_conflicts.json); filed under another line: {'0998.HK': '601998.SS', '1398.HK': '601398.SS', '1698.HK': 'TME', '2330.TW': 'TSM', '2888.HK': 'STAN.L', 'BBVA.MC': 'BBVA', 'BRK-B': 'BRK-A', 'GOOGL': 'GOOG', 'HSBC': 'HSBA.L', 'ICICIBANK.NS': 'IBN', 'INGA.AS': 'ING', 'SAN.MC': 'SAN'}
- master drops: {'unjoined': 25396, 'ibkr_entity_other_unconfirmed': 3128, 'ibkr_big_family_unconfirmed': 7166, 'matured': 3}

## 5. Decisions and open items

- **Publish gate**: `state/bond_coverage/MERGE_HOLD` exists, so every export (incl. the scheduled bonds run) keeps the live pack TradingView-only and writes the merged pack to `state/bond_coverage/company_bonds.merged.json`. To go live: `rm state/bond_coverage/MERGE_HOLD && python3 pipeline/export_company_pack.py`, then publish data as usual. The company.js / company_charts.js changes are localhost-only under `.deploy-hold`; the old published company.js reads slots 0-12 only, so the merged data also renders there (no Source column, unpriced rows show blank yield/price).
- **Size floor deviation**: USD 50M applies to FIRDS / IBKR bonds only; TradingView and exchange/regulator listings (TPEx, Bond Central, SSE/SZSE, HKEX, JPX, SGX) are kept at any size, else TSMC would show 72 of its 79 TPEx bonds (TWD 0.7-1.6bn tranches) and India/China would lose many listed NCDs. The 80-bond cap (priced first, then by face) keeps lists readable; n_all still counts everything.
- **IBKR triage**: families > 300 IB lines (WFC, the Chinese banks, DOW, VZ, Toyota, MUFG, BMW, GE, OZK) and giant shelves count only cross-confirmed lines, so BMW.DE / 7203.T / VZ gain little until FIRDS lands; entity tags: computed (ibkr.json carries no entity tags).
- **Filed under**: a symbol without a TradingView family whose other line / A+H twin has one gets its bonds on that row (the Company view already falls back to it), e.g. 2330.TW -> TSM, GOOGL -> GOOG; no new row hides such a family.
- **Open**: ccy unknown on a few bonds (HKEX amount ccy, JPX, IB lines no ccy filter matched); Korea has no source (KRX login / data.go.kr key); Japan only TV + JPX PRO-BOND; FIRDS (B3) not merged yet; IB pricing covers few bonds.
- **Re-run** after `data/bond_sources/firds.json` lands or the SSE crawl rewrites `china.json`: `python3 pipeline/bond_master.py && python3 pipeline/export_company_pack.py && python3 probes/b4_qa.py <baseline.json>`.
