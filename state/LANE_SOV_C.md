# LANE SOV_C — Sovereign tab UI (2026-10-25) · localhost-first (PUBLIC_ON=false in web/sovereign.js)
## Files shipped (new)
- web/sovereign.js (ES module, ~1,030 lines): window.Sovereign = {live, mount}; 5 sub-pages, own SVG kit (hbars, dumbbells, stacked areas, labelled scatter, curve, ribbon) + charts.js lineChart.
- web/sovereign.css (tokens only) · pipeline/sovereign/fixture.py → web/data/sovereign_fixture/{debt,curves,holders,bilateral}.json (38 countries, refuses web/data/sovereign/)
- tests/test_sovereign_fixture.py — `python3 -m pytest -q tests/test_sovereign_fixture.py` → 5 passed (no network)
## Shared-file edits (snapshots: state/snapshots/{app.js,index.html}.SOV_C_2026-10-25; md5 checked; each anchor matched once)
- web/index.html: the app.js tag → `<link sovereign.css?v=1>` + `<script type=module sovereign.js?v=1>` + `app.js?v=25` (was v=24)
- web/app.js L153 TABS: `...(window.Sovereign?.live?.() ? [{ id: "sovereign", label: "Sovereign" }] : []),` between curve and about
- web/app.js L451 RENDER: `sovereign: renderSovereign`; L452 new `renderSovereign()` — DEVIATION: it passes app.js's own table kit
  `mount(main, ROUTE, { tableHTML, TBL, cfBar, applyCF, sortRows })` so every matrix gets the house sort + ▾ filters + cfBar pills
  (TBL is module-scoped; without this the ▾ cannot work). parseHash untouched: c/p/h are read from location.hash in sovereign.js.
## Verified in the browser (1440×900, classic light + dark, daily skin; fixtures AND live files; 0 console errors)
- Overview: verdict (bucket counts, lead, 3 ranked chip lines with tip-card briefs), scope chips Core 22/All/4 regions, bucket chips,
  19-col matrix with inline bars + gate bands, sort, ▾ on all 19 headers (region/bucket tick lists, numeric ranges), cfBar clear, row→Country. 1 screen.
- Country: select (core 22 first) + ‹ ›, 11 KPI tiles, 6 charts (dom/foreign $, debt % GDP + dashed IMF forecast, interest %GDP/%rev,
  eff. rate vs 2Y/10Y/30Y, holder mix by `parts`, curve now vs 1Y with Δbp), r−g box with worked sentence + 7-year table, US card
  (Fed/trust funds/foreign/US private bar, bills share, avg rates, FYTD, monthly interest, TIC table), EU Eurostat card. ≤ 1,650 px.
- Who owns whom: issuer + holder selects, two ranked tables (custodial flags, 12m Δ, source/period), ribbon top-12 pairs with All / ex-Treasuries.
- Yields vs debt: ρ line, bubble scatter (nominal/real toggle), by-country × tenor r with n (muted n<8), 15-col curves table. Interest: 4 ranked charts.
## Live files: what broke and is now handled in the UI
- US holder keys (cb/intragov/dom_private/for_official/for_private) → mix stacks `parts` exactly; domestic/foreign-only → "No holder detail from the sources".
- PIP "all debt securities" incl. a USA line (CYM→USA $3.7 tn) → USA-as-issuer uses TIC only; pairs summed across instruments; caveat in text.
- OTH / IRO residual lines → excluded from tables/ribbon, OTH shown as a footnote. HKG/SGP interest 2025 null → 2024 shown with ’24 tag.
## For lanes A/B (contract gaps / data issues seen)
- A: basis.interest_gdp is null for 11 countries (HKG, SGP, TWN …); TWN has no interest/eff_rate at all; WBG has region null.
- A: maturity_buckets has nulls (DEU, POL 5-10Y/>10Y) → UI prefers maturity_share_pct; contract should list guarantees_gdp, avg_maturity_years, *_year keys.
- B: holders.json carries 6 codes not in debt.json (COK, EMU aggregate, KOS/XKX duplicate, PSE, SOM) — drop EMU, pick one Kosovo code.
- B: TIC official_pct is null for every holder (column hidden); contract should name `parts`, `source_label`, edge `custodial`/`d12m_pct`, holders_of `name/instruments/period`.
- B: by_country n is 5–9 for most markets (store starts 2016) — honest but thin; UI says so.
## Open items
- Score's foreign-private input exists only for 7 countries (for_nonbanks/for_private); others score on ≤ 4 inputs (n shown).
- Fixture predates parts/source_label (UI falls back to typed keys); refresh fixture.py if the contract is revised. Publish: owner's word only.
