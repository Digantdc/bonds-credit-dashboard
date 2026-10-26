# SOVEREIGN_DEBT_STATE — government debt, who holds it, what it costs (Bonds & Credit ▸ Sovereign)

Resume from here in a few thousand tokens. Owner: Digant. Opened 2026-10-25 19:30 SGT. Localhost-first: the tab mounts on
localhost only until the owner says "publish sovereign" (ship switch `PUBLIC_ON` in web/sovereign.js); the DATA files may
publish any time (public statistics, nothing personal).

## Owner ask (2026-10-25, verbatim)
"I want to understand all countries government debt, how is owned by domestic vs foreigners. then how much it has increased
YoY, co-related with different tenure bond rates (2Y to 30Y), how much are annual interest payments, then any country debt
wrt to other countries, eg: US total debt can be 40T, 5T is owned by Japan, then 3T is by China. Use good charts, UI and
graphs to build this. find best place to build it. Update Bonds in Markets section or new dashboards in Bonds & Credit.
treat this as a starting point and build it." He asked first for what a top hedge-fund bond/debt trader would add.

Fact check on his example (FiscalData 2026-10-22, TIC Dec-2025): US total public debt $40.44 tn = $32.60 tn held by the
public + $7.85 tn intragovernmental. Japan holds ~$1.19 tn, China ~$0.7 tn; ALL foreigners together ~$9 tn (≈22% of the
total, ≈28% of debt held by the public). The Fed and US funds/households/banks are the bulk. The dashboard must show that.

## What a top sovereign trader adds (built in, beyond the ask)
1. Debt dynamics, not debt levels: effective interest rate r (interest / last year's debt), nominal growth g, r−g, the
   primary balance that would stabilise debt, and the gap to the actual primary balance. Levels alone say nothing
   (Japan 230% at 1% vs Italy 135% at 4%).
2. The repricing wedge: market yield (2Y…30Y) minus the effective rate on the stock. Interest bills lag yields by years
   as old coupons roll; the wedge is the forward interest bill. Show "interest if the whole stock repriced at today's curve".
3. Interest / revenue (the agencies' metric; >10–15% = strain) beside interest / GDP.
4. Holder base by TYPE, not just domestic/foreign: central bank (price-insensitive, QE/QT), domestic banks (sovereign-bank
   doom loop), domestic non-banks (pensions, insurers: duration buyers), foreign official (reserve managers: FX-driven),
   foreign private (fast money: the first to sell). Flows (who bought the marginal bond this year) matter more than stocks.
5. Who owns whom as a matrix (US TIC for Treasuries; IMF portfolio positions by counterpart for every other pair; World
   Bank IDS creditor split for EM debtors, e.g. China as creditor), with 12-month change.
6. Maturity/rollover: remaining-maturity buckets, apparent cost of debt (Eurostat has both), bills share (US MSPD).
7. Currency of issue: FX-denominated share (Eurostat dcur; EM "original sin").
8. Correlation done honestly: Δ(debt/GDP) vs Δyield per tenor is near zero cross-sectionally; the drivers are inflation,
   central-bank share and currency sovereignty. Show the scatter AND the explanation, never a naive "more debt → higher yield".
9. Real yields (10Y − inflation) and curve shape (2s10s, 5s30s) per country, changes over 1W/1M/3M/1Y.
10. A ranked verdict: a carry-stress score from interest/revenue, r−g, fiscal gap, foreign-private share, 1Y change in 10Y.
Not built (needs sources we don't have): sovereign CDS, auction tails/bid-to-cover (US only is free; later), term-premium
models, contingent liabilities beyond Eurostat guarantees, FX-hedged yield pickup tables (later, from our FX store).

## Rewritten brief (what is being built)
Build a **Sovereign** tab in Bonds & Credit (localhost:8802, `#tab=sovereign`) with five sub-pages, each ≤ 2 screens,
verdict first, dense matrices with inline bars, column filters on every header, one-line explanations with a folded
"How to read":
- **Overview** — ranked matrix (Core 22 Cockpit markets · All ~190 IMF countries · region chips): debt % GDP, debt $bn,
  YoY Δ (pp and %), interest % GDP, interest % revenue, effective rate, 10Y, wedge, r−g, fiscal gap, foreign %, central
  bank %, 2s10s, Δ10Y 1Y; verdict line + Comfortable / Watch / Strained buckets.
- **Country** — stock split domestic vs foreign over time; debt/GDP history + IMF forecast; interest bill (abs, %GDP, %rev);
  effective rate vs 2Y/10Y/30Y; holder composition (6 types) over time; curve today vs 1Y ago; r−g box with worked numbers;
  US extras (TIC top holders, Fed/intragov, bills share, FYTD interest); EU extras (maturity buckets, apparent cost, FX share).
- **Who owns whom** — top holders of a chosen sovereign's debt and what a chosen holder owns, with 12m change.
- **Yields vs debt** — scatter debt/GDP vs 10Y (and vs real 10Y) across countries; per-country × tenor correlation table of
  annual Δdebt vs Δyield with n; curve table 2Y/5Y/10Y/30Y with Δ1Y.
- **Interest burden** — ranked interest/revenue, effective rate vs 10Y dumbbells, repriced interest bill, YoY Δ interest.
Data: IMF DataMapper (WEO, Fiscal Monitor, Public Finances in Modern History `ie`/`pb`/`d`, HPD), IMF SDMX (PIP = CPIS
successor, GFS), US Treasury FiscalData + TIC, NY Fed SOMA, Eurostat gov_10dd_* , World Bank WDI + IDS, BIS debt securities;
yields from the Cockpit's TradingView store (data/macro_history.parquet, 22 markets × 1Y…30Y, yield_guard-clean).
Home: Bonds & Credit, not the Cockpit's Markets ▸ Bonds face (that face is per-company credit; this is per-country, and the
Curve tab already holds the government curves). The Cockpit's Macro ▸ Bonds face gets a "Sovereign ↗" link later.

## Rules for every lane
- Market data: TradingView/IBKR only (yields come from the Cockpit parquet; never pull yields elsewhere). Statistical
  sources above are allowed (free, no sign-up, attribution recorded in meta.sources with licence).
- No usage-billed calls, no keys that need sign-up. Polite: cache raw pulls in data/sovereign/raw/ with a date; re-fetch
  monthly sources at most once a day. Tests under tests/ use saved raw fixtures, never the network.
- New files only, except the ≤ 6 anchored lines the UI brief allows in web/app.js + web/index.html (snapshot + md5 first).
- No local absolute paths or vendor/client names in repo files. Lane reports ≤ 40 lines in state/LANE_SOV_<x>.md.

## Data contract (web/data/sovereign/)  — every file carries meta{generated, as_of, sources[{name,url,retrieved,licence}], notes[]}
- debt.json (lane A): countries{ISO3: {iso2, name, region, core, ccy, last_actual_year, series{ year→value for:
  gdp_usd_bn, debt_gdp, debt_usd_bn, net_debt_gdp, balance_gdp, primary_balance_gdp, revenue_gdp, expenditure_gdp,
  interest_gdp, interest_rev_pct, eff_rate, real_growth, inflation, nominal_growth, r_minus_g, debt_stab_pb, fiscal_gap },
  basis{interest_gdp: "imf_ie"|"derived_pb_minus_ob"|"wb", ...}, yoy{debt_gdp_pp, debt_usd_pct, debt_lcu_pct, interest_gdp_pp,
  interest_pct}, securities_usd_bn, structure{maturity_buckets{...}, apparent_cost, fx_share_pct} (EU), us{total, held_public,
  intragov, as_of, interest_fytd, interest_monthly[24], avg_rate{bills, notes, bonds, tips, total_marketable}, mspd{class→$bn},
  soma{treasuries_usd_bn, as_of}} }}, world{total_debt_usd_bn, by_region{...}}.
- curves.json (lane A): markets{ISO2: {name, as_of, tenors{"01Y".."30Y": {y, d1w_bp, d1m_bp, d3m_bp, d1y_bp, suspect}},
  slopes{s2s10, s5s30, s2s30, s2s10_d1y_bp}, real_10y, hist{weekly: [[date, y02, y10, y30], …] ≥ 10 years}}},
  corr{cross_section{latest_year, n, spearman_debt_vs_10y, spearman_debt_vs_real10y, spearman_foreign_vs_10y, points[{iso3,
  debt_gdp, y10, real_10y}]}, by_country{ISO2: {tenor→{r, n, years:[a,b]}}}}, wedge{ISO2: {y10, eff_rate, wedge_bp,
  interest_now_gdp, interest_repriced_gdp}}.
- holders.json (lane B): countries{ISO3: {as_of, total_usd_bn, pct{cb, dom_banks, dom_nonbanks, for_official, for_banks,
  for_nonbanks, domestic, foreign}, usd_bn{same keys}, history[{period, pct{...}, usd_bn{...}}] quarterly,
  yoy{foreign_pp, cb_pp, foreign_usd_pct}, source}}, us{tic{as_of, holders[{iso3, name, usd_bn, y_ago, d12m_pct, official_pct}],
  history{iso3→[[month, usd_bn]…]}, foreign_total, foreign_official_total}, fed{soma_usd_bn, as_of}, intragov}.
- bilateral.json (lane B): edges[{holder, issuer, usd_bn, period, source, instrument, sector}], holders_of{ISO3: [{holder,
  usd_bn, d12m_pct}]}, holdings_by{ISO3: [{issuer, usd_bn, d12m_pct}]}, meta.coverage{n_pairs, period}.
Core ISO: US USA · India IND · Japan JPN · Korea KOR · Hong Kong HKG · Taiwan TWN · Canada CAN · Singapore SGP · UK GBR ·
Germany DEU · France FRA · Switzerland CHE · Netherlands NLD · Italy ITA · Spain ESP · Sweden SWE · Denmark DNK · Norway NOR ·
Poland POL · Finland FIN · Australia AUS · China CHN.

## Lanes (2026-10-25)
A debt+curves  state/briefs/SOV_A_debt.md    → pipeline/sovereign/{debt.py,curves.py,build.py}, tests, debt.json, curves.json
B holders      state/briefs/SOV_B_holders.md → pipeline/sovereign/{holders.py,bilateral.py}, tests, holders.json, bilateral.json
C UI           state/briefs/SOV_C_ui.md      → web/sovereign.js, web/sovereign.css, fixtures under web/data/sovereign_fixture/
Main session: integrate (run_all.sh stage, index.html, app.js anchored lines), browser QA, docs, memory. Publish on his word.

## Log
- 2026-10-25 19:35 SGT: survey done (yields: 139 TVC symbols/22 markets in the Cockpit parquet; free APIs all reachable
  except OECD (Cloudflare)); state file + 3 briefs written; lanes A/B/C spawned.
- 2026-10-25 19:58 SGT: lanes A + B landed (reports state/LANE_SOV_A.md, LANE_SOV_B.md). `pipeline/sovereign/build.py` chains
  debt → holders → bilateral → curves (4 files, 42 tests pass, 1.5 s offline / ~20 s online); run_all.sh stage after sync_cvw.
  Numbers: US $40.44 tn, 124.4% GDP, eff 3.44% vs 10Y 5.00% (wedge 156 bp; interest 4.0% → 6.2% GDP if repriced), interest
  13.1% of revenue; foreign $9.33 tn = 23.2% (Japan 1,068 −9.8% y/y, UK 1,010, China 591 −15.6%), Fed 11.1%, trust funds 19.3%.
  Japan 204.8% (WEO Oct-2026 revised down ~10 pts vs PFMH), eff 0.75%, BoJ 41.2% of bills+bonds, foreign 13.1%. Italy 137.1%,
  eff 2.87%, foreign 34.3% (Eurostat counts ECB holdings as foreign). World $111.0 tn (192 countries). Spearman debt~10Y 0.20,
  foreign share~10Y 0.24 (n 21): levels barely explain yields.
  Source facts: TIC mfh.txt froze at Jan-2023 → slt_table5/3 + mfhhis01; IMF investor-base (Arslanalp–Tsuda) has no API and
  imf.org 403s scripts intermittently (lane A's DataMapper pulls were fine; cache + last-good guards cover it); IMF PIP has no
  issuer-sector split (non-US pairs = all debt securities, reserves excluded); BIS govt securities via WS_NA_SEC_DSS; World Bank
  Korea rows 1000× off (dropped). Holder split: 35 countries with ≥4 types; domestic/foreign only for IN KR HK SG CA GB AU CH CN;
  Taiwan none. holders.json adds `parts` (keys that sum to 100, may include intragov/dom_private/for_private) — the UI must
  stack `parts`, not a fixed six. Open: Fed Z.1 L.210 for US banks vs non-banks; BoE gilt share; investor-base Excel needs a
  browser download by the owner; interest for TW/HK/SG missing.
- 2026-10-25 20:20 SGT: lane C landed (state/LANE_SOV_C.md): web/sovereign.js (ES module, window.Sovereign={live,mount}) +
  web/sovereign.css; app.js v=25 (3 anchored lines: TABS entry gated on live(), RENDER entry, renderSovereign passing
  {tableHTML, TBL, cfBar, applyCF, sortRows} so the ▾ column filters work); index.html loads sovereign.css/js before app.js.
  Main session verified in the browser on LIVE data at 1440×900, dark + light: Overview (verdict: 9 strained / 6 watch / 7
  comfortable of 22; 19-col matrix, filters, row click), Country USA (11 KPI tiles, 6 charts, r−g box, Treasury-detail card
  with TIC table), Who owns whom (US holders + Japan's holdings + ribbon), Yields vs debt (ρ line, bubble scatter, tenor
  correlation grid, curves table), Interest burden (4 ranked charts). No console errors. 47 tests pass.
  Data nits left open (cosmetic, from lane C): WBG null region; DEU/POL maturity nulls at source; holders.json has 6 codes
  absent from debt.json (COK EMU KOS XKX PSE SOM, UI ignores); TIC official_pct null (column hidden); carry-stress score
  uses 4 of 5 inputs outside the 7 countries with a foreign-private split. Contract fields now in use beyond the spec:
  debt.json guarantees_gdp/avg_maturity_years/*_year; holders.json parts/source_label; bilateral.json custodial/d12m_pct,
  holders_of name/instruments/period.
  NOT done: git commit (owner's call), the Cockpit Macro ▸ Bonds face "Sovereign ↗" link, publish (PUBLIC_ON=false).
- 2026-10-25 20:45 SGT: owner said "publish sovereign". PUBLIC_ON=true in web/sovereign.js (v=2 in index.html; app.js v=25);
  sp500-dashboard/deploy_public.sh --strict rc=0 (19 new files; log sp500-dashboard/logs/deploy_sovereign_ship.log). LIVE at
  https://markets.digantdc.com/bonds/#tab=sovereign — all four data files 200, fixture 404 (excluded), no book/odesk private
  files in web_public. The bonds section republishes with every cockpit publish (21:00 gap job), data from the 09:30 bonds job.
- 2026-10-25 21:05 SGT: owner: "always do version control and update git files, so everything is there on Github" (memory
  always-commit-and-push). Committed + pushed: bonds-credit-dashboard 6d6bf24 (Sovereign tab, 75 files) + 11cb1d3 (sweep of
  the 10-13..10-24 sessions' work, 985 files; .gitignore now excludes raw/derived stores and crawl caches); trading-cockpit
  3e80349 (build_public fixture exclude, plus 3 earlier unpushed commits). Both mains in sync with origin.
- 2026-10-25 23:06 SGT: owner asks on the Overview → Rev %GDP column beside Int %rev (commit 5164745) after dropping the local-currency
  interest change from the verdict card (5588713). Both pushed and deployed (sovereign.js v=4).
- 2026-10-26 07:40 SGT: two more owner asks on the Overview, built + verified on localhost at 1440×900, no console errors, committed
  313083f, pushed, deployed with deploy_public.sh --strict (rc 0; live /bonds/ serves sovereign.js v=5, css v=2, no private files):
  (1) **Int $** — the interest bill in US dollars (int_usd was in the row model but hover-only); COST band now Int %GDP · Int $ · Rev %GDP · Int %rev.
  (2) **Total row** at the end of the matrix — the rows shown solved as one government (Sum/Sum rule): sums for dollars, sum ÷ sum
  for ratios (all interest ÷ all GDP), debt-weighted means for rates, shares and the score, Δ columns in US dollars, n/N superscript
  where only part of the rows have the data (interest: 21/22 core, Taiwan missing; CB share 12/22); the stress cell carries bucket
  counts. regTable gained a `foot` option (tfoot via a string splice on the kit's HTML, re-totals under header filters and stress
  chips; sticky first cell + band borders in sovereign.css). Core 22 total: $95.2 tn debt (106.7% of GDP, matches the verdict card),
  interest $2.32 tn = 2.63% of GDP = 7.9% of revenue, eff 2.63% vs 10Y 4.01% (wedge +139 bp), foreign 22.0%.
  Side note: the Mac's disk hit 105 MB free mid-session (owner's Downloads 43 GB, model data stores 37 GB); owner approved clearing
  Claude scratch + user caches only (35 GB free after). The two 2026-09-30 ohlcv.parquet.bak_* copies in the cockpit's data/ (1.5 GB)
  remain a no-loss deletion candidate; the not-fit ranker's walk-forward matrices (3.2 GB) and the EDGAR submissions zip (1.5 GB) are
  rebuildable but untouched.
- 2026-10-26 08:05 SGT: owner asked whether Rev %GDP is tax only → it is IMF FM general government revenue, all sources. Tip, Int %rev
  tip and the How-to-read note now say so (commit d1fbcc5, sovereign.js v=6, deployed --strict rc 0, live).
- 2026-10-26 09:00 SGT: owner (Who owns whom): "currently it shows change over 12M only, also show 3y/5y/10y/15y/20y … find the best period
  to add and implement it". Assessment → 12m · 3y · 5y · 10y · 20y, 15y dropped (no new regime between 10 and 20; TIC's full-coverage
  SLT Table 3 only starts 2011-12, so 15y would be mostly empty while 20y comes from the mfhhis01 major-holders file). Over long
  horizons $ growth mirrors the growth of the debt stock (US debt ≈ 4½× 2006), so a Δ chip ($ % | share pp) switches every horizon
  column to the change in the holding's share of the issuer's debt; hovers give then → now, yearly rate, share. Built by lane SOV_D
  (state/LANE_SOV_D.md; pipeline/sovereign/bilateral.py: hist[h] = [period, $bn(, share)] on edges and list rows, meta.horizons,
  coverage.horizon_periods/horizon_pairs; history pulls cached 30 days: PIP 2005-2022, IDS horizon years, FiscalData pre-2012 debt;
  5 new tests + 3 fixtures, 52 pass) and the UI in the main session (hzCols/hzCell/dmChips in web/sovereign.js v=7; share mode blanks
  pairs whose all-securities share exceeds the government debt — LUX/HKG/LBR). Verified at 1440×900: JPN→USA 20y +71% in $ yet
  share 7.3% → 2.7% (−4.7 pp); CHN→USA 10y −50%; Cayman no 20y (not listed separately in 2006). Coverage: TIC 60/60/60/40/24 pairs,
  PIP 993/970/980/961/912, IDS 240/234/234/213/203. Committed a4b4439 + pushed.
  09:25 SGT: deployed with deploy_public.sh --strict (rc 0); live /bonds/ serves sovereign.js v=7 and the horizon data (JPN→USA 20y
  = [2006-08, 623.5, 7.32]); no private files in the public build.
