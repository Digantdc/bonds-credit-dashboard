# Lane SOV_A — debt stock, interest, debt dynamics, sovereign curves  (bonds-dashboard)
Read first: ../../SOVEREIGN_DEBT_STATE.md (contract, rules, core ISO list). Repo root for this lane: `Trading View/bonds-dashboard`.
Report: state/LANE_SOV_A.md (≤ 40 lines: what shipped, numbers for 3 countries, open items). Do not edit shared files
(run_all.sh, web/app.js, web/index.html) — the main session wires the job.

## Deliverables
1. `pipeline/sovereign/common.py` — ISO maps (core 22: ISO2↔ISO3↔name↔region↔ccy; all IMF countries from the DataMapper
   `countries` endpoint), cached HTTP GET (`data/sovereign/raw/<source>_<YYYY-MM-DD>.json`, reuse a same-day file; 30 s
   timeout; polite User-Agent; curl needs `-g`-style literal brackets → use urllib/requests with the URL pre-encoded),
   meta builder (sources with licence strings: IMF "free with attribution", US Treasury "public domain", World Bank CC BY 4.0,
   Eurostat CC BY 4.0, BIS "free with attribution", NY Fed "public").
2. `pipeline/sovereign/debt.py` → `web/data/sovereign/debt.json` per contract. Sources (all verified reachable 2026-10-25):
   - IMF DataMapper `https://www.imf.org/external/datamapper/api/v1/<IND>` (all countries in one call, years as keys):
     WEO: GGXWDG_NGDP (gross debt %GDP, actuals + forecasts), GGXCNL_NGDP (overall balance), NGDPD (GDP $bn), NGDP_RPCH,
     PCPIPCH (inflation); Fiscal Monitor: GGXONLB_G01_GDP_PT (primary balance), GGXWDN_G01_GDP_PT (net debt), GGR_G01_GDP_PT
     (revenue), G_X_G01_GDP_PT (expenditure); Public Finances in Modern History: `ie` (interest paid %GDP, to 2024), `pb`, `d`,
     `rev`. Mark the last ACTUAL year per country (WEO forecasts beyond it; the DataMapper gives no flag — use the WEO
     vintage rule: October 2026 vintage → actuals through 2025 for most, check `ie` ends 2024).
   - World Bank `https://api.worldbank.org/v2/country/all/indicator/GC.XPN.INTP.RV.ZS?format=json&per_page=20000&date=2000:2026`
     (interest % revenue) and GC.XPN.INTP.ZS (interest % expense) as a second basis.
   - BIS debt securities (government sector, all markets, outstanding $) via `https://stats.bis.org/api/v1/data/WS_DEBT_SEC2_PUB/…`
     — discover the key for issuer sector = general government, measure = amounts outstanding, currency = USD, for the core
     22 (one call with wildcards; CSV). If the key hunt costs > 20 minutes, ship `securities_usd_bn: null` and note it.
   - US Treasury FiscalData (literal `[`/`]` in URLs): `v2/accounting/od/debt_to_penny` (daily total / held by public /
     intragov), `v2/accounting/od/interest_expense` (monthly + FYTD by category — sum the "INTEREST EXPENSE ON PUBLIC ISSUES"
     lines; also keep the intragovernmental lines separately), `v2/accounting/od/avg_interest_rates` (by security class),
     `v1/debt/mspd/mspd_table_1` (bills/notes/bonds/TIPS/FRN held by public). Base
     `https://api.fiscaldata.treasury.gov/services/api/fiscal_service/`. NY Fed SOMA `https://markets.newyorkfed.org/api/soma/summary.json`.
   - Eurostat JSON-stat `https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/<code>?format=JSON&lang=en…`:
     gov_10dd_rmd (remaining maturity buckets, sector S13, unit PC_GDP + MIO_EUR), gov_10dd_acd (apparent cost of debt = interest
     / debt, %), gov_10dd_dcur (debt by currency of issue → FX share), gov_10dd_guar (guarantees %GDP). EU core members only
     (DE FR IT ES NL FI DK SE PL; NO/CH/GB appear in some tables — take what exists).
   Derived per country-year: debt_usd_bn = debt_gdp × gdp_usd_bn / 100; eff_rate = interest_gdp_t × gdp_t / (debt_gdp_{t-1}
   × gdp_{t-1}) in LOCAL terms = interest_gdp_t / debt_gdp_{t-1} × (1+g_nominal_t) — write the formula in a comment and in
   meta.notes; nominal_growth = (1+real)(1+inflation)−1; r_minus_g = eff_rate − nominal_growth (pp); debt_stab_pb =
   (r−g)/(1+g) × debt_gdp_{t-1}; fiscal_gap = debt_stab_pb − primary_balance_gdp (positive = tightening needed). When `ie`
   is missing use interest = primary balance − overall balance (basis "derived_pb_minus_ob"), else WB (basis "wb").
   yoy = latest actual year vs the prior one. world totals = Σ debt_usd_bn over countries with data (list the n).
3. `pipeline/sovereign/curves.py` → `web/data/sovereign/curves.json` per contract, from the Cockpit store
   `../sp500-dashboard/data/macro_history.parquet` (columns date, symbol, close; symbols `TVC:{ISO2}{01Y|02Y|03Y|05Y|10Y|20Y|30Y}`,
   22 markets, 139 symbols). Reuse the reader + yield_guard handling in `pipeline/curve_hist.py` (it already reads this store
   for the Treasury curve; `../sp500-dashboard/pipeline/yield_guard.py` despike/recent_step is the ONE rule for bad prints —
   import it by path, never copy it). Latest level per tenor + Δ in bp over 1W/1M/3M/1Y by bar offsets; slopes; real_10y =
   10Y − latest IMF inflation; weekly history (Friday or last bar of the week) of 2Y/10Y/30Y for ≥ 10 years where the store
   has it. Correlations: by_country = Pearson r of annual Δ(debt_gdp) vs annual Δ(year-average yield) per tenor over
   overlapping years, with n (mark n < 10 as thin via the n itself, no label); cross_section = Spearman over the core 22 of
   latest debt_gdp vs latest 10Y, vs real_10y, and (if holders.json exists at run time, read it; else null) foreign share vs
   10Y. wedge = y10 − eff_rate (bp); interest_repriced_gdp = debt_gdp × y10/100 (what the bill would be if the whole stock
   carried today's 10Y) beside interest_now_gdp.
4. `pipeline/sovereign/build.py` — runs debt then curves, each guarded (one failing source never blanks the file: keep the
   last good JSON for that source's fields and write meta.notes), prints one summary line, exit 0 unless both fail.
   `--offline` uses only cached raw files. Idempotent; total runtime < 3 min online.
5. Tests `tests/test_sovereign_debt.py`, `tests/test_sovereign_curves.py` (fixtures = trimmed raw responses saved under
   tests/fixtures/sovereign/; no network): derived-metric arithmetic on a hand-checked row (e.g. a country with
   debt 100 → 104 %GDP, interest 3%, growth 2%, inflation 2% → eff_rate, r−g, debt_stab_pb, fiscal_gap), yoy sign, missing-
   year handling, bp changes from a synthetic parquet.
6. Run it for real, then sanity-check and write the numbers in the report: US (total ≈ $40.4 tn on FiscalData, interest
   FYTD 2026, debt_gdp ≈ 120–125, eff_rate ≈ 3.3–3.6%), Japan (debt_gdp ≈ 230+, eff_rate ≈ 0.7–1%), Italy (eff_rate ≈ 3%).
   If a number is off by more than you can explain, say so in the report rather than fixing it quietly.

## Traps
- IMF DataMapper returns `{"values": {IND: {ISO3: {year: v}}}}` and includes aggregates (WEOWORLD, ADVEC…) — keep only ISO3
  codes present in its `countries` endpoint. Taiwan is TWN. Kosovo/UVK etc. fine to drop.
- FiscalData amounts are strings; `page[size]` max 10000; sort `-record_date`.
- The parquet has 1900-dated rows for annual series; filter by symbol prefix TVC: before any date logic.
- No absolute local paths, no vendor/client names in files. Python 3.13 at the path run_all.sh uses; pandas/pyarrow present.
