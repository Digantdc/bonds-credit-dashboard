# LANE SOV_B — holders + who owns whom (2026-10-25)
**Shipped:** `pipeline/sovereign/holders.py` → `web/data/sovereign/holders.json` (364 KB, 145 countries) · `pipeline/sovereign/bilateral.py` → `web/data/sovereign/bilateral.json` (533 KB, 1,300 edges) · `pipeline/sovereign/holders_common.py` (TIC/JSON-stat/SDMX/BoJ/WB parsers, gzip-aware cache fetch, FX, label maps; imports lane A's `common.py`, which existed, and does not copy it) · `tests/test_sovereign_holders.py` + 12 fixtures `tests/fixtures/sovereign/{tic_*,holders_*}`.
**Run:** `python3 pipeline/sovereign/holders.py [--offline]` then `bilateral.py [--offline]` (~30 s cold, raw cache in data/sovereign/raw, ttl 1 to 7 days). Run holders after debt.py so the QEDS-only countries get a %.
**Tests:** `python3 -m pytest -q tests/test_sovereign_holders.py` → **17 passed in 0.43s** (no network; offline flag set).

## Sanity numbers
- **USA** (split at 2026-08-31): total $40,176bn (latest penny 2026-10-22: $40,444bn). Foreign $9,332bn = **23.2% of total / 28.8% of debt held by the public** (TIC Aug-26: official $3,756bn, private $5,576bn). Japan $1,068bn (Dec-25 $1,185.5bn; −9.8% y/y), UK $1,009.5bn, **China $590.7bn** (−15.6% y/y). **Fed** SOMA $4,440bn at par = 11.1% (latest 2026-10-21 $4,466bn). **Intragov** $7,761bn = 19.3%. US private remainder $18,643bn = 46.4%.
- **Japan** (BoJ Flow of Funds 2026Q2, bills + JGB/FILP): **BoJ 41.2%** (**46.7% of bonds without bills**; −3.9 pp y/y), banks 14.9%, non-banks 30.8%, foreign 13.1% (7.9% of bonds only).
- **Italy** (Eurostat 2025): **foreign 34.3%**, Banca d'Italia 18.5%, banks 20.0%, non-banks 27.2%. QPSD cross-check: 36.2%. The brief expected 25–30%. Eurostat's S2 (rest of world) counts the ECB's own holdings as foreign; an ex-ECB national measure is not in these sources.
- **EM:** Brazil 12.4% foreign (QPSD 2026Q2), Indonesia 37.6%, Mexico 25.4%, India 5.2% (QEDS external general-government $174bn ÷ IMF total). UK 29.4% (QPSD D1 basis; all-instruments basis 18.8%, which includes unfunded pensions).

## Per-source status
- **IMF investor base (Arslanalp–Tsuda): FAILED.** The SDMX dataflow list has no investor-base flow; PIP and GFS_SFCP are the closest. The www.imf.org dataset files (wp12284/wp1439 .ashx, external/pubs zip), and even DataMapper, return **HTTP 403 (Akamai) to scripted clients from this host**. The WP pages have no current download link. Replaced per country as below.
- **TIC: `mfh.txt` is FROZEN at Jan-2023** (published 2023-03-15), so it is not used live. The live table is `slt_table5.txt` (13 months to 2026-08). Also used: `slt_table3.txt` (every country + IROs, monthly since 2020-01, $mn) and `mfhhis01.txt` (2000–2025). One parser handles all three layouts, including pre-2012 series-break columns.
- **ok:** FiscalData debt_to_penny · NY Fed SOMA (shares lane A's same-day cache) · BoJ FoF API (always gzipped, so it uses its own fetch) · Eurostat gov_10dd_ggd (rest of world = **S2**; EU27 + NO, 2000–2025) · IMF GFS_SFCP (45 countries domestic/foreign, 16 with central-bank/bank split) · WB QPSD · WB QEDS · IMF PIP · WB IDS.
- **Fallbacks, applied in priority order:** US build-up > BoJ > Eurostat > GFS fine split > QPSD domestic/foreign > GFS domestic/foreign > QEDS foreign-only. Every other source's foreign % is kept in `cross_check`.
- **Source traps handled:**
  - QPSD splits by creditor only for "all instruments". Where D1 (securities + loans) exists, domestic = D1 − external.
  - QPSD's Korea rows are about 1000× too small, so they are skipped.
  - GFS all-zero central-bank/bank splits (HKG) are treated as domestic/foreign only.

## Coverage
- **No holder split:** TWN only (not in IMF or World Bank data).
- **Domestic/foreign only (core):** IND (QEDS ÷ IMF), KOR, HKG, SGP (GFS 2023/24; SGP 0% foreign), CAN, GBR, AUS, CHE, CHN (QPSD; CHN = central government only).
- **4+ holder types:** 35 countries (US, JP, EU27 + NO, GFS reporters). Foreign official vs private exists only for the US (TIC) and GFS reporters.
- **Bilateral:**
  - TIC: 60 holders of US Treasuries (custodial flag on BEL/LUX/CYM/IRL/BMU…).
  - IMF PIP end-2025: no issuer-sector dimension, so these are **all debt securities** (government + banks + companies), and reserve assets are excluded (China, Gulf and Japan's MoF are understated).
  - WB IDS 2024: official bilateral loans, including China as creditor to every IDS debtor.

## Contract additions (UI should read these)
- `pct`/`usd_bn` can carry `intragov`, `dom_private`, `for_private`. `parts` lists the keys that sum to 100, so the UI should stack `parts` rather than a fixed 6.
- Also added: `detail`, `cross_check`, `basis`, `period_type`, `us.debt`, `us.split` (pct_of_total + pct_of_public), `us.tic.total_history`, `foreign_total_y_ago`. Edges carry `d12m_pct` + `custodial`.

## Open items
1. The six-type split outside US/JP/EU needs the IMF investor-base Excel. It needs a browser download by the owner (403 to scripts).
2. US banks vs non-banks: Fed Z.1 L.210 CSV (next step).
3. UK: DMO/ONS gilt holders (BoE APF share).
4. `holders_common` uses `common.py` private helpers (`_cached_files`, `_file_date`, `_safe`, `_prune`). Lane A should keep them, or expose them publicly.
5. Main session: wire the run_all.sh stage after debt.py, and do a UI stacking check.
