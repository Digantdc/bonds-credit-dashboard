# Lane SOV_C — the Sovereign tab UI in Bonds & Credit  (bonds-dashboard, localhost:8802)
Read first: ../../SOVEREIGN_DEBT_STATE.md (rewritten brief = the five sub-pages; data contract; rules). Then docs/UI_SPEC.md
(house conventions), web/bond_views.js lines 1–60 (hook-in + ship-switch pattern), web/app.js lines 150–175 (TABS, helpers),
430–470 (router), 488–560 (tableHTML + column menus: reuse, do not re-implement), 1651–1700 (renderCurve: a worked example),
web/charts.js exports (lineChart, stepChart, barChart, scatterChart, PAL — ES module). Report: state/LANE_SOV_C.md (≤ 40 lines).

## Deliverables
1. `web/sovereign.js` (ES module, loaded BEFORE app.js so it can register) + `web/sovereign.css`. One global
   `window.Sovereign = { live(), mount(main, route) }`. `live()` = `PUBLIC_ON === true || localhost` (same ship-switch idea as
   bond_views.js; `const PUBLIC_ON = false;` at the top). Data base path `data/sovereign/`; `?fixture=1` or `#…&fx=1` switches
   to `data/sovereign_fixture/`. Loads debt.json, curves.json, holders.json, bilateral.json lazily on first mount (Promise.all;
   a missing file degrades that page's cards to "not built yet", never a blank tab).
2. App wiring — the ONLY edits to shared files, each an anchored replacement matching exactly once, after snapshotting
   both files to state/snapshots/ and md5-checking:
   - web/index.html: `<script type="module" src="sovereign.js?v=1"></script>` + `<link rel="stylesheet" href="sovereign.css?v=1">`
     before the app.js module tag; bump app.js `?v=24` → `?v=25` and styles if touched (never touch styles.css).
   - web/app.js: TABS gets `...(window.Sovereign?.live?.() ? [{ id: "sovereign", label: "Sovereign" }] : [])` between curve and
     about; RENDER gets `sovereign: renderSovereign`; add `function renderSovereign() { if (!window.Sovereign?.mount?.(main, ROUTE))
     main.innerHTML = '<div class="empty pad">Sovereign tab not available.</div>'; }`; parseHash must keep `c` (country ISO3),
     `p` (sub-page) and `h` (holder) params — read them from `location.hash` inside sovereign.js instead if that avoids a
     4th app.js edit. Nothing else in app.js changes.
3. Sub-pages as chips on one line (`p=overview|country|owners|yields|interest`, default overview), remembered in
   localStorage `sov-page`; a country row click → `#tab=sovereign&p=country&c=USA`; the Country page has a country select
   (core 22 first, then all) and ‹ › to step. Each page ≤ 2 screens at 1440×900. Owner's rules: verdict first; dense matrix
   with inline bars for comparisons (cards only on the Country page); ▾ filter on EVERY column header (ranges for numbers,
   tick lists for region/bucket) via the house tableHTML/column-menu; explanations = one line + folded "How to read"; numbers
   on bars; no fair-value / consensus columns; red/green subtle; chart lines never --muted beside the accent.
   - Overview: verdict line (3 ranked names each for "carrying cost rising fastest", "most dependent on foreign buyers",
     "curve moved most"), bucket chips Comfortable / Watch / Strained from a carry-stress score = mean of percentile ranks of
     interest_rev_pct, r_minus_g, fiscal_gap, for_nonbanks pct, d1y_bp of 10Y (missing inputs skipped, n shown in the tip);
     scope chips Core 22 · All countries · region; the matrix columns listed in the brief; sortable; first column frozen.
   - Country: KPI tiles (debt $bn, %GDP, YoY, interest $bn/%GDP/%rev, eff rate, 10Y, wedge, foreign %, CB %); charts:
     stock split domestic vs foreign (stacked, from holders history × debt_usd_bn), debt/GDP with IMF forecast dashed,
     interest %GDP + %rev, eff_rate vs 2Y/10Y/30Y (weekly hist), holder composition stacked (6 types), curve today vs 1Y ago
     (scatter + line, Δbp labels); r−g box with the worked numbers in plain English ("to hold debt at 120% of GDP with r 3.5%
     and g 4.0%, the primary balance can run −0.6%; it runs −3.0% → gap 2.4 pts of GDP"); US extras card (TIC top holders
     table with 12m Δ, Fed/intragov/foreign/domestic private split, bills share, FYTD interest); EU extras card (maturity
     buckets bar, apparent cost, FX share, guarantees).
   - Who owns whom: issuer select (default USA) → top-15 holders table (bars, 12m Δ, custodial flag) + holder select → what
     it owns; one SVG "ribbon" view (holder bars left, issuer bars right, ribbons sized by usd_bn) for the top 12 edges.
   - Yields vs debt: scatter debt_gdp (x) vs 10Y (y) labelled by ISO2, colour by region, radius by debt_usd_bn, toggle real
     10Y; the by_country × tenor correlation matrix (r coloured, n in the tip); the curves table 2Y/5Y/10Y/30Y + Δ1Y bp +
     2s10s; one line: "across countries the level of debt barely explains yields (ρ shown); holder base and inflation do".
   - Interest burden: ranked bars interest_rev_pct (bucket colours), eff_rate vs 10Y dumbbells, interest_now vs
     interest_repriced %GDP, YoY Δ interest (pp) — all from debt.json + curves.json.
4. Fixtures: `pipeline/sovereign/fixture.py` writes `web/data/sovereign_fixture/{debt,curves,holders,bilateral}.json` exactly
   per the contract for 8 countries (USA JPN ITA DEU GBR IND CHN BRA) + 30 filler countries with plausible numbers
   (US total 40.4 tn, Japan foreign ≈ 1.19 tn, China ≈ 0.7 tn …), so you can build and test before lanes A/B land. Keep the
   real path empty — never write into web/data/sovereign/.
5. Tooltips through the house `#tip` (title= adoption) and tip_cards briefs on the verdict line; dark mode + skins: use only
   the CSS variables in styles.css (--panel, --line, --text, --dim, --muted, --accent, --blue, --green, --red, --amber,
   --orange, --violet); test with the theme toggle. No external libraries.
6. Verify in a browser on http://localhost:8802/?fixture=1#tab=sovereign (the launchd server serves web/ as is): every page
   renders, filters/sorts work, no console errors; put 3 screenshots' worth of findings (text) in the report.
