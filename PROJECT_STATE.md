# PROJECT_STATE — bonds-dashboard

Resume from here in a few thousand tokens. Owner: Digant. Started 2026-09-22.

## Status
- **2026-12-24 US bonds without a two-sided IBKR quote show their last trade**: `pipeline/us_quotes.py` (same quote feed, pulled between
  the two builds of run_all.sh). Old US prices 495 -> 114 (88 of them had matured and were dropped); 126 lone bids replaced. Rules and
  measurements: `docs/DATA_NOTES.md` (US prices).
- **2026-12-24 False 0% yields removed**: IBKR sends exactly 0 for "no yield". 424 bonds showed it, 264 of them with a false spread of about
  -480 bp, and 67 more showed half their real yield (0 averaged with the real side). `finra_ibkr.y_ok` + `pick_price`; DATA_NOTES has the
  measurements. First scheduled runs with it, and with both quote pulls: 12-24 and 12-25, fine, and live on the public site.
  OPEN (asked the owner): notes whose IBKR yield is more than 1 point above our formula still get the formula, which is wrong for those that turn
  floating before they mature (Goldman Sachs 3.615% 2028: 3.9% shown, 5.3% at IBKR). 43 notes, $60B face on 12-24; 6 of 29 jump from day to
  day at IBKR (Enstar, H.B. Fuller, Athene ...), so a change needs a cap.
- **2026-12-23 European prices refresh daily again** (they stood at 2026-11-11): `pipeline/eu_quotes.py` (TradingView quote feed, first
  stage of run_all.sh) and `pipeline/day_curves.py` (each spread against the government curve of its own price date). First pull:
  6,320 of 6,385 bonds at 2026-12-22. "Old price" tags on Bonds, Issuer, Decide; `eu_as_of` in run_status.json, watched by the cockpit
  guardrail. Rules, traps and what is not refreshed: `docs/DATA_NOTES.md` (European bonds). OPEN: new European issues since
  2026-11-11 and ratings on European rows (the feed carries `bond_snp_rating_lt` and siblings, unused).
- **2026-12-23 Invest tab (choose bonds country by country) built and PUBLISHED** (owner: "Publish it") — see `docs/INVEST.md` (files, formulas,
  test record, limits, how to take it down). `pipeline/invest/*`, `web/invest.js`, a `run_all.sh` stage before the publish step. Same day: the Issuer picker crashed for
  issuers with no listed stock (`stockClose` in app.js); fixed. European-listed prices: see the entry above.
- **2026-10-25 Sovereign tab (government debt by country) under construction** — own state file `SOVEREIGN_DEBT_STATE.md`;
  pipeline/sovereign/*, web/sovereign.js, run_all.sh stage after sync_cvw; localhost-only until the owner says "publish sovereign".
- **2026-10-24 INCIDENT, OPEN: TradingView caps anonymous `bond/scan` at 10 rows per request** (any range; offset >= 10
  returns empty; ticker lookups and `global/scan` bonds also return 10; equity + gov-yield scanners are fine). The 10-23 and
  10-24 runs published 60 bonds / 31 issuers. Guard now in `build.fetch` (`pull_shortfall` / `last_good_raw`,
  `state/pull_degraded.json`, tests/test_pull_guard.py): a pull < 80% of totalCount or of the last good raw is not saved; the
  build uses the last good raw (`finra_2026-10-21.json`, as_of 10-21) and run_status `warn`, the brief (AMBER) and
  daily_data_check flag it until a full pull clears the flag. The bad raws are in data/raw_quarantine/ along with the 10-22/10-23
  partial history rows (62 issuer + 120 bond lines). Local rebuilt offline 10-24 15:53. **Next: the owner picks a new FINRA source**
  (logged-in TV session / IBKR for top issuers / FINRA TRACE); until then the site serves the 10-21 tape, labelled stale.
- v1 built 2026-09-22 (evening SGT): pipeline + web served at localhost:8802 via launchd; daily refresh
  launchd job Tue–Sat 09:30 SGT; history seed for boards + top-150 issuers runs in the foreground, last (detached until 2026-10-06, when launchd was found killing it).
- Source: TradingView only (bond scanner FINRA + gov yields + america scan + websocket history + bond pages
  for the stock map). No IBKR (Gateway down), no FINRA site, no agency portals. See docs/DATA_NOTES.md.
- Public since 2026-09-23 at https://markets.digantdc.com/bonds/ — step 5 of sp500-dashboard/build_public.sh
  rsyncs web/ into web_public/bonds (noindex, cockpit nav link 💵). Refreshes when the cockpit publishes
  (weekday 21:00 gap job or a manual sp500-dashboard/deploy_public.sh); the bonds daily job is localhost-only.
- 2026-10-14 US issuers on the European venues: eu_bonds.match_rows had no US pass, so a US company whose bonds TV
  lists only off-FINRA (CoreWeave's two converts sit on FWB alone; Apple/Alphabet/Verizon EUR bonds) never joined —
  CRWV's Company-view Bonds tab was empty. Now a 3rd pass (US-domiciled issuers only, after EU + EXT so no join moves):
  issuer_map.json exact issuer→stock link, else match_strict vs the US market. +89 cockpit symbols, 269 grew, 0 lost.
  export_company_pack lists price-only bonds (no YTW) too; the 80-bond cap keeps curve points first.
  TRAP: TV's FINRA list is a rolling ~2-session window (17.9k→14.3k→14.7k→12.6k by midday 10-14) and build.py names the
  raw by trade date, so a midday re-run OVERWRITES the fuller 09:30 raw and drops companies. Re-run only with --offline,
  or restore rows from the previous raw (done 10-14: 2,089 rows last traded 10-09 put back from finra_2026-10-12.json).

## Key numbers (2026-09-22 session, after the European extension)
28,305 bonds (24,025 US + 4,280 European) · 3,546 families (3,081 US, 427 EU, 38 mixed) · live build ≈ 35 s.

## Key numbers (2026-09-21 session)
23,950 FINRA bonds · 3,116 issuer families after the name-relatedness re-cut (419 split-offs keyed
ROOT/WORD) · 1,501 families with a listed stock (1,217 on NYSE/NASDAQ/AMEX) · 5,207 S&P actions
reconstructed · HY median g-spread 200 bp, IG 73 bp · 45 "market harsher by ≥2 notches" names ·
history seeded for ~360 issuers (web/data/hist/<key>.json, "/" in a key becomes "__" in the file name).

## Front-end
web/index.html + app.js (796 lines) + charts.js + styles.css, written 2026-09-22 against docs/UI_SPEC.md;
verified in the in-app browser: zero console errors, Home/Issuer(ORCL)/Ratings/Universe/Bonds/Curve/About.
Bump `?v=` in index.html on every app.js/styles.css edit (currently v=21; guide.js is imported from app.js with its own ?v=, now 9). 2026-09-23: added the
"Reading a bond rating" guide (web/guide.js) as the first About section, linked from the Issuer ratings panel; hover definitions on every metric (TIP_H/TIP_K maps in app.js); 2026-09-23 colour code = rating-band chips + per-row band bar + Home legend, About guide full width.

- 2026-09-23: header switcher (⇄ Cockpit · Nation Tracker · Bonds & Credit) shared by all three sites; see the
  dashboard-switcher memory. Keep the block identical when editing web/index.html.

- 2026-09-23: **Peers comp table** on the Issuer tab (app.js, `peersCard`/`renderPeers`/`peerRows`) — three peer
  cuts (industry / sector / same rating ±1 notch), a "Similar size only" gate (⅕–5× the issuer's debt, default
  on) because TradingView industries mix a company with rivals a fiftieth its size, same-company families
  collapsed by normalised name to the larger stack (27 collisions among the 1,229 gated families: Barclays
  BCS+BARC.L, UBS+UBSG.SW, GS+GSGR …), a ranked verdict line, Δ med / Δ 10y against a peer median that excludes
  the issuer, and a median footer row. `Dur` (dur_w) added to the Universe screener too so the column means the
  same thing on both family-level tables. Second About guide **Reading an issuer page** (guide.js
  `issuerGuideHTML`, `#tab=about&sec=issuerguide`), linked from the Issuer ratings header. index.html ?v=17 (column order reworked so Δ med / Δ 10y sit inside the first screen — they were
  10th and 12th of 17 and scrolled off the right edge on a narrow window).

- 2026-09-23 (evening): seven-item UX pass, index.html ?v=20.
  1. **Fast tooltips** — every native `title=` is adopted on first hover into a delegated `#tip` panel (90 ms,
     styled, full text, viewport-clamped, Esc/scroll/click to hide). Native bubbles took ~1 s and truncated.
  2. **Column filters** — the cockpit's header-funnel pattern ported: a ▾ on every sortable header opens a
     popover with faceted value counts (categorical) or min/max boxes accepting k/m/b (numeric). Filters AND
     across columns, OR within one column. State in `TBL[id].cf`, session-only; a `.cfbar` pill row above each
     table removes them one at a time. Wired into universe, bonds, ratings, ibonds and peers.
  3. **Column bands** — `gate`/`gateLabel` on the column that opens a block draws a coloured rule down the table
     and a tag above the header (`table.bands`, `--gate-*` tokens). Borders never fills, so rating colour stays
     unambiguous. On every family-level and bond-level table.
  4. **Peers gained two faces** — Credit / Performance / Fundamentals over the same peer set, driven by
     `pipeline/peer_metrics.py` → `web/data/peers_ext.json` (1.27 MB, 1,745 cockpit symbols joined on `ck`;
     rotation 100%, fundamentals/valuation 99.5%). Columns now declare ONE value accessor (`pcol`) used for the
     cell, the sort AND the median row. WACC is a FRACTION in valuation.json (×100); ROIC/ROIC−WACC fall back to
     ROE / ROE−COE for Financials and Real Estate (marked ᴱ) because the cockpit nulls them there by design.
  5. **Home KPI tooltips** rewritten as three-beat reads: what it is, how to read the level, what a move means.
  6. **Home regrouped** — 11 stacked boards → 5 cards with a face toggle each (Mispriced / Rating moves / On the
     edge / Today's tape / Largest stacks), 12 rows each with "show all", plus All markets · US · Europe · Rest
     of world chips top-right. Page height ~8,300 px → ~3,150 px.
  7. Peers column order back to the owner's: Mkt cap / 1M / 1Y up front; first column frozen while a wide table
     scrolls sideways (row tints moved onto the `<tr>` so the frozen cell inherits them).

- 2026-09-23 (late): follow-ups, ?v=21. Price as its own sortable/filterable column beside Mkt cap on every
  family-level table (the Stock cell is now just the listing); the full return ladder 1D·1W·1M·3M·6M·YTD·1Y
  shared from one `RET_COLS` definition so a horizon of a given name is the same everywhere. Band rules now run
  down the BODY as well as the header (the gate class was only on the `th`). Table cells moved from `--mono`
  11.5px to the cockpit's own treatment — `--sans` 12.5px with tabular-nums and an explicit `--text` colour;
  SF Mono at 11.5px was what made every number read thin. The sort marker moved to ↑/↓ because ▾ was doing
  double duty as both "sorted descending" and "filter this column", and the funnel now sits at .6 opacity
  (accent on hover) so every header visibly offers one. Issuer curve moved above Peers.
- 2026-09-23 (v23): column menu now carries the cockpit's FULL control set on every metric — ↓/↑ Sort desc/asc,
  ↓/↑ Then desc/asc (secondary sort) with the tie-breaker note, "Clear then by", then the value list or range.
  `sortRows` is two-key (`{k, dir, k2, dir2}`); the second key decides only rows the first ties on, and the header
  shows it as a small dimmed arrow. Header quick-sort preserves the tie-breaker. New optional column property
  `fv` = the value the FILTER reads, separate from `s` (the sort value): rating columns sort by the numeric code
  (so AA ranks above BBB) but filter by the label a person reads — before this the S&P funnel offered a
  meaningless 500…750 numeric range.
- 2026-09-23: cockpit join — build.py `cockpit_index/tag_cockpit/export_cockpit` tag every family with the
  cockpit's sector/market (rotation.json + tv_symbol_map inverse) and write web/data/by_symbol.json plus a copy
  at sp500-dashboard/web/data/bonds_by_symbol.json (1,743 symbols, 174 market×sector leaderboard rows) for the
  cockpit's Markets "🏦 Bonds" face; contract in docs/COCKPIT_BONDS_FACE.md. Sector + Mkt cap columns and
  sector filters added across the bonds UI (sector_ck preferred over the TradingView sector).

## Open items / next steps
1. (done 2026-09-23) Moody's & Fitch trails from the bond pages: pipeline/rating_hist.py reads the largest AND the
   oldest unsecured bond per issuer (3,420 issuers, data/rating_hist.json, merged across refreshes; daily
   re-read only when the scanner code moves or the entry is >30 days old). 2026-09-23 counts: S&P trails with
   2+ entries 1,883 issuers, Fitch 788, Moody's = current rating + effective date only (TradingView keeps no
   Moody's back-history; changes accumulate from now). Actions carry `agency`; UI has an agency filter,
   three-trail step chart and per-agency last actions.
2. 1W/1M spread deltas fill in automatically once data/history/issuers_daily.jsonl has ≥2 sessions.
3. (done 2026-09-23) European bonds: pipeline/eu_bonds.py joins 12 European venues (dedupe by ISIN) to the
   cockpit's 12 European markets by issuer name → 4,280 bonds / 625 issuers / 465 companies (38 merged into
   FINRA families via the shared stock, 427 new families keyed by the cockpit symbol, e.g. SIE.DE). Per-currency
   government curves for spreads, separate EU calibration, USD conversion, covered bonds + 3-notch rating
   outliers treated as secured. Home board "mva_eu". Details in docs/DATA_NOTES.md §European bonds.
4. IBKR contract-details `ratings` as a second source once the Gateway is restarted.
5. (done 2026-09-23) public /bonds/ step in build_public.sh.
6. (done 2026-09-23) Cockpit export carries a pinned "All sectors" total row per market and for the pooled
   "All" block (`total: true` in by_symbol.json sectors): the same aggregation re-run over every priced family
   in the market, never a sum/mean of the sector rows; the cockpit's 🏦 Bonds leaderboard pins it under the
   sortable rows through the same cell functions as its other boards (app.js v=424). 197 sector rows = 174 + 23.
7. (done 2026-09-23) **Risk analytics**: per bond mac (TradingView Macaulay, 69 rebuilt from the cash flows, `dur_src`),
   cvx (TradingView has none), acc, dv01, dts, px_rates/px_credit (close = 100 + rates + credit against the bond's own
   currency curve); per family mac_w/cvx_w/dts_w/px_rates_w/px_credit_w/dv01_usd; cockpit rows + wt_dur/wt_dts/wt_cvx
   sector fields. UI: Mac · Cvx · DV01 · DTS on bond tables, DTS + DV01 $/bp on Universe, DTS on Peers, DV01 in the
   issuer header, one price-split sentence in the peer verdict, glossary in the issuer guide. Formulas, conventions
   (TradingView's modified = Macaulay/(1+y)) and validation in docs/DATA_NOTES.md §Duration. index.html v=21.
8. (done 2026-09-23) Duration analytics (mac/cvx/acc/dv01/dts/px_rates/px_credit per bond, weighted per family,
   sector, market, cockpit export), docs/ANALYTICS_ROADMAP.md (CFA/FRM concept map + model candidates A–E),
   docs/COVERAGE_GAP.md (why cockpit names lack bonds; fix 1 applied: six more European venues, +114 bonds),
   docs/SOURCES_ASSESSMENT.md (IBKR vs TradingView vs official feeds). Cockpit Macro tab has a 🏦 Bonds face
   (one row per market from the export's total rows). Next: fix 2 (auto-join US root/subsidiary families where
   the FINRA-root and name-token signals agree, ~36 families / $188B, manual list for the ~33 disagreements)
   and fix 3 (name-join for Japan/China/HK/Australia/Canada/Korea/India/Singapore/Taiwan, ~$135B).
9. (done 2026-09-23) UI: STOCK segment last on every family-level table, BOND·TERMS·PRICE·RISK·SIZE·RATING segments on both bond tables, Issuer page split into Overview · Peers · Bonds (`#issuer=T&sec=`, `bonds-isec`); index.html v=22, guide.js v=10; docs/UI_SPEC.md updated.
9. (done 2026-09-23) **Coverage fixes 2 and 3** (docs/COVERAGE_GAP.md §Applied — fixes 2 and 3): `build.join_families`
   assigns `ck` to FINRA families without a stock — fix 2 root+name (5 families, $59.3B), fix 3(i) name+country on the
   21 non-US markets (78 families, $374.2B: 44 on Japan/China/HK/Australia/Canada/Korea/India/Singapore/Taiwan, 34 on
   European markets), data/family_overrides.json (130 entries: 125 joins $844.4B, 5 blocks) applied last; fix 3(ii)
   `eu_bonds` matches the European-venue bonds of the nine markets' issuers after the European pass (95 new families /
   498 bonds / $386.8B, 42 more merged into FINRA families: TD, CIBC, BNS, BMO, Mizuho, NTT, Toyota, Macquarie …).
   Strict matcher (`eu_bonds.match_strict`: boilerplate-only extras, same-country one-word names, group-name and
   identical-token ambiguity, kept HD/SK/LG/GE/TV/HC/GS/JD tokens, raw-prefix `NAME_ALIAS`) after the plain matcher
   produced Mars → Mars Group Holdings, Nippon Life → Nippon Gas, Pfizer → Pfizer India. Review list
   data/family_join_review.json 352 families (76 ≥ $1B) with reasons; join guard prints a WARN when a previously joined
   family changes ck without an override; `ROOT/WORD` keys are now deterministic (two keys renamed: ENR/PERSONAL,
   SMFG/EAST → SMFG/ASIA). All 1,793 prior joins unchanged. Totals: families with a cockpit symbol 1,793 → 2,102,
   by_symbol rows 1,924, European bonds 5,271, families 3,651, fx table +AUD/CAD/JPY/HKD/SGD/CNY/PLN/ZAR. Not deployed.
