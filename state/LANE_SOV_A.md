# Lane SOV_A — debt stock, interest, debt dynamics, sovereign curves (2026-10-25)
**Shipped (new files only):** pipeline/sovereign/{__init__,common,debt,curves,build}.py · tests/test_sovereign_debt.py ·
tests/test_sovereign_curves.py · tests/fixtures/sovereign/ (28 trimmed raw responses, 184 KB) ·
web/data/sovereign/debt.json (1.44 MB, 196 countries, series 2000–2031) · web/data/sovereign/curves.json (428 KB, 22 mkts).
No shared file touched. Run: `python3 pipeline/sovereign/build.py [--offline]` (1.4 s cached, ~20 s cold; one summary line,
exit 0 unless both halves fail). Raw cache data/sovereign/raw/<name>_<date>.* (IMF/FD/SOMA daily, WB/BIS/Eurostat weekly, 7 kept).
**Tests:** `python3 -m pytest -q tests/test_sovereign_debt.py tests/test_sovereign_curves.py` → 25 passed in 0.71s (no network).

## Sanity numbers (live pull 2026-10-25; WEO Oct-2026 vintage → last actual 2025)
- **US** FiscalData 2026-10-22: total $40.44 tn = $32.60 tn public + $7.85 tn intragov (+6.5% y/y). Interest on public issues
  FY2026 (Oct–Sep) $1,068.5 bn vs $973.7 bn FY2025 (+9.7%); intragov $291.9 bn. GG debt/GDP 124.4%, eff rate 3.44%
  (in 3.3–3.6), interest 4.0% GDP = 13.1% of revenue; avg marketable rate 3.518%; bills 22.4% of marketable; SOMA $4.47 tn.
- **Japan** eff rate 0.745% (in 0.7–1). Debt/GDP **204.8% — below the brief's 230+**: the current WEO revised Japan down
  ~10–14% in EVERY year (2024: 213.6 WEO vs 236.7 in the IMF's older-vintage PFMH `d`) — a vintage/definition change at
  source, not our arithmetic. Caveat: `ie` (PFMH, old GDP base) over WEO debt may overstate Japan's eff rate by up to ~10%.
- **Italy** debt/GDP 137.1%, eff rate 2.87% (Eurostat apparent cost 3.0%), 10Y 4.59%, wedge +172 bp.
- World: $111.0 tn general-government debt 2025 (n=192). Curves: 22 markets to 2026-10-23, 0 suspect tenors, 15 spikes
  dropped; Spearman debt/GDP vs 10Y = +0.20, vs real 10Y = −0.01 (n=22) — debt level barely explains yields.

## Sources (all ok on first pull today; reruns read the same-day cache)
IMF DataMapper 13 indicators + countries · World Bank WDI GC.XPN.INTP.RV.ZS / .ZS + country list · BIS WS_NA_SEC_DSS
(key Q.N.{cc}.XW.S13.S1.N.L.LE.F3.T._Z.USD._T.{N|M}.V.N._T — WS_DEBT_SEC2_PUB only has international issues) ·
FiscalData debt_to_penny / interest_expense / avg_interest_rates / mspd_table_1 · NY Fed SOMA · Eurostat gov_10dd_rmd /
acd / dcur / guar + gov_10a_main D41PAY (added, see below). failed = none, fallback = none.

## Choices beyond the brief (assessed, flag if unwanted)
- Interest: brief said raw primary−overall for years after `ie` (ends 2024). That is NET interest — Japan's would drop
  1.49 → 0.2% GDP in 2025 (false fall). Built: `ie` → Eurostat D.41 payable (30 countries) → pb−ob, each LEVEL-SPLICED onto
  the last `ie` year; the pb−ob splice only for net-interest payers or small moves (HK/NO income swings rejected) → WB.
- Region = 4 chips (Americas · Europe · Asia-Pacific · Middle East & Africa) to match lane C's fixture; `wb_region` kept in
  common.iso_maps(). interest_monthly = [[month, public_bn, intragov_bn]]; maturity_buckets = UI's <1Y/1-5Y/5-10Y/>10Y in
  % GDP plus maturity_share_pct (% of debt, 5 buckets); slopes in bp. Bar-offset changes count the tenor's own sessions
  (a dropped bad print does not stretch the 1Y window).

## Open items
- Latest-year interest null for TWN (no IMF/WB interest data at all), HKG, SGP (net-interest receivers; basis.interest_last_year=2024).
- BIS has no IND/TWN government securities → securities_usd_bn null. by_country correlations have n ≤ 9 (store starts 2016).
- curves.json reads holders.json if present (foreign share vs 10Y): run lane B's stage BEFORE curves, or rerun
  `python3 pipeline/sovereign/curves.py` after it. Main session: wire build.py into run_all.sh (works offline too).
- debt.json 1.4 MB: trim years/decimals if the tab's first paint suffers.
