# BOND_COVERAGE_STATE — every bond of every Cockpit company

Owner ask (2026-10-14): "Build it" (an IBKR bond-contract source) + "if needed use all countries official sites to
ensure all companies on markets.digantdc.com have listed all bonds available in the market."
Trigger: CRWV showed only its 2 FWB converts; its high-yield notes are not in TradingView's scanner at all.

## Rules for every lane
- Prices: TradingView or IBKR only (never Yahoo). Official registries (regulators, exchanges, numbering agencies,
  central securities depositories) are allowed for REFERENCE data: what bonds exist, ISIN, coupon, maturity, amount.
- No usage-billed calls: IBKR contract details + streaming/historical data only when no subscription is bought;
  never snapshot=True. IBKR lane: <= 10 in-flight requests (all processes <= 100), clientId 41 (check unused),
  never during options windows 23:35 / 04:30 / 05:30 SGT or the Gateway restart at 03:45.
- No account creation and no keys that need sign-up: record "needs owner sign-up" and move on.
- Polite crawling (terms, robots, rate limits); record each source's licence/terms.
- Phase 0 = probes only: no edits to shared pipeline files; scripts in bonds-dashboard/probes/, findings in
  bonds-dashboard/state/bond_coverage/. No local absolute paths inside those files.

## Baseline (2026-10-14, after the US venue join)
1,733 of 16,605 Cockpit companies have bonds; >= $10B mcap: 966 of 2,174. Thinnest: China 13/5,057, Taiwan 2/797,
Korea 7/600, India 22/1,107, Japan 37/1,464, HK 32/1,001, Singapore 7/203. US 1,076/3,669 (144A/HY notes missing).

## Phases
0. Assess (running): L1 research Americas+Europe+global, L2 research Asia-Pacific, L3 IBKR bond probe,
   L4 GLEIF ISIN<->LEI join probe. Outputs: state/bond_coverage/{research_west,research_apac,ibkr_probe,gleif_probe}.md
1. Design (main session): bond master keyed by ISIN; sources ranked; company join (LEI first, then names);
   how unpriced bonds show; publish path (data publishes; UI changes wait for owner under .deploy-hold).
2. Build lanes (per source), detached jobs with checkpoints, then QA vs baseline and publish data.

## Log
- 2026-10-14 14:40 SGT: engagement opened; Phase 0 lanes spawned.
- L2 APAC research done (state/bond_coverage/research_apac.md): Taiwan TPEx OpenAPI (free JSON, IssuerCode=company
  code) is the best APAC win; China CFETS/SSE/SZSE need headless capture; Japan JSDA = only 5+-quote issues, needs
  consent; India Bond Central api (schema unverified); Korea FSC API needs data.go.kr key (owner sign-up, KOGL-2
  non-commercial); HKEX xlsx unverified; SG/AU no bulk source. Researcher couldn't POST/HEAD: APAC needs a builder probe.
- L1 West research done (state/bond_coverage/research_west.md): ESMA FIRDS register Solr API (per issuer LEI, no key)
  is the core West source — ISIN, LEI, CFI, coupon, maturity, nominal, ccy; includes 144A/RegS on any EU venue
  (CRWV: ~9 bonds incl. 9.25% 2030 vs 2 today; Ford Credit 2,801 rows; HSBC 32k mostly structured). Big queries 504.
  GLEIF API CC0, Level 2 works (Siemens 459 children; Volvo bonds sit in Volvo Treasury AB). SEC = gap-filler only.
  FCA FIRDS: bulk index only. Excluded: FINRA (paid/non-commercial, bans bots), SIX/Oslo ref data (commercial), DSB.
  Gaps after FIRDS: US-only 144A never EU-traded, CHF/CAD-only, Asian domestic.
- L3 IBKR probe done (state/bond_coverage/ibkr_probe.md, probes/ibkr_bond_probe.py, clientId 41): contract details by
  issuer ticker return the whole family incl. subs/144A/RegS/all ccys (CRWV 6 HY notes x2 lines, no converts; F 284 vs
  117; T 167 vs 78; Toyota 490 vs 26; BMW 345 vs 19). Non-US issuer tickers are Bloomberg-style (SIEGR, TOYOTA) —
  resolve by looking up ONE known ISIN with no exchange (0.1-0.5 s). Coupon/maturity/ccy blank in details: parse the
  description, ccy via ccy-filtered queries; matured bonds kept (filter). HSBC 104,708 lines/85 s: run giants alone.
  Prices: streaming bid/ask/yield worked for US corp + GBP (entitlement source unverified); historical daily bars
  BID/ASK/MIDPOINT/YIELD_BID work (not billed). Scanner caps 50 rows. Full crawl ~2.5-4 h at <=10 in flight.
- L4 GLEIF probe done (state/bond_coverage/gleif_probe.md): company->LEI 37/38 (equity ISIN via TV global scan ->
  GLEIF filter[isin] / FIRDS equity-record LEI / GLEIF name+country; Moutai fails: Chinese-only legal name). Level 2
  children essential (finance subs) with holes ("non-public parent": TSMC Arizona) -> name-family fallback. GLEIF
  ISIN map = weak bond source (~50%, US mostly CP/CDs, no CN/IN/KR/TW local). FIRDS by group LEIs: 1,987 live bonds
  vs Cockpit 695 on the set (CRWV 14 vs 2). Traps: venue-operator LEIs posing as issuer (MIC-LEI blacklist); bank
  structured notes (keep CFI DB/DC/DT/DW, size floor) — Santander 6,008 -> 381.

## Design (Phase 1, 2026-10-14)
Bond master keyed by ISIN (CUSIP when no ISIN): isin, cusip, issuer, issuer_lei, ck, coupon, maturity, ccy,
amount (ccy + USD), cfi/type, 144A/RegS flag, sources[], price{px, ytw, date, src}.
Company join, in order: existing TV family join -> LEI group (listed LEI + GLEIF L2 children + name-family fallback,
venue LEIs blacklisted) for FIRDS -> IBKR issuer-ticker family (US: equity ticker; non-US: resolve via one known ISIN)
-> registry issuer codes (TPEx IssuerCode = stock code, India INE prefix, ...).
Filters: live (maturity > today), CFI DB/DC/DT/DW (drop DS structured, DY money market), amount >= USD 50M when known.
Prices: TV first; else IBKR historical daily bar (YIELD_BID + MIDPOINT; no streaming, no snapshot); else unpriced.
Cockpit: export_company_pack appends master bonds the TV family lacks — same 13-slot arrays + slot 13 source + slot 14
priced flag (renderer reads 0-12, so data is backward compatible); row gains n_all / n_priced. UI (held, localhost):
"All bonds" heading, Source column, unpriced marker -> publish on owner's word.
Lanes: B1 IBKR crawler (pipeline/ibkr_bonds.py) + B2 APAC registries (pipeline/apac_bonds.py) now; B3 FIRDS+GLEIF
ingest after owner approves bulk downloads; B4 merge/export/QA/UI in the main session.
- Owner 2026-10-14 ~17:30: APPROVED downloads = ESMA FIRDS debt (FULINS_D 4 parts 52.2 MB + daily DLTINS), FCA FIRDS
  debt (3 parts 161.6 MB), GLEIF links (Level 2 rr 23.3 MB + ISIN-LEI map + MIC-LEI map). NOT approved: GLEIF Level 1
  golden copy (use the API for name matches). Korea: IBKR only (no data.go.kr key).
- B1 IBKR done (state/bond_coverage/B1_ibkr_state.md): data/bond_sources/ibkr.json 33,810 live rows / 27,423 bonds,
  1,647 companies (1,041 US / 606 non-US); 307 companies with IB bonds but none in the Cockpit; 6 bank shelves >5k
  lines in ibkr_giants.json (252k rows, unpriced). Pricing via HMDS ~0.25 bonds/s -> only 23 priced; 13,665 queued.
  INCIDENT: C/TD whole-shelf fetches (300 s timeouts) WEDGED the IB Gateway ~17:00 (heap at 4 GB); still UNKNOWN at
  21:56 (API handshake timeout) -> owner must quit + relaunch (login/2FA). RULE: never fetch a bank shelf by issuer
  symbol again (skip, or currency slices after a heap check). Launchd drafts NOT loaded.
- B2 APAC done (state/bond_coverage/B2_apac_state.md): Taiwan TPEx 3,679 bonds / 235 cos (TSMC 79); India Bond
  Central 15,439 / 192 (HDFCBANK 39); China SSE+SZSE 7,818 / 412 (partial; SSE crawl still running ~6 h detached,
  then `apac_bonds.py china --offline`); HK HKEX 1,311 / 67; Japan TOKYO PRO-BOND 72 / 3; SG 15 / 4. Blocked: CFETS
  interbank (403 — PetroChina/CATL 0), KRX (login), JSDA (consent), EDINET (owner key), AU (no public list).
- B4 merge done (state/bond_coverage/B4_merge_state.md, B4_qa.md): pipeline/bond_master.py -> data/bond_master.json
  (30,254 bonds, 2,840 cos; 517 ck conflicts in B4_conflicts.json); export_company_pack.py appends master bonds
  (slot 13 source, slot 14 priced; n_all/n_priced/sources) behind state/bond_coverage/MERGE_HOLD (present = live pack
  stays TV-only); run_all.sh runs bond_master before each export. Localhost UI: company.js v31, company_charts.js v5
  ("All bonds — N (M priced)", Source column, unpriced rows muted). Staged pack 5.79 MB. QA: 0 losses; companies with
  bonds 1,817 -> 2,983 (>= $10B 1,036 -> 1,218). CRWV 2 -> 7, HDFCBANK 0 -> 39, TSMC 79 (on TSM row). Waiting: FIRDS
  (B3), China SSE rewrite, owner word to publish UI + remove MERGE_HOLD. Re-run: bond_master.py && export_company_pack.py
- 22:25 Gateway still UNKNOWN (handshake timeout); owner asked to relaunch before the 23:35 options run.
- 2026-10-14 ~22:45 PUBLISHED (owner: "Publish now"): MERGE_HOLD removed, merged pack exported (2,841 rows, 5.79 MB,
  +11,926 bonds, +1,108 rows); selective deploy per IPO recipe — web_public/ company.js v31, company_charts.js v5,
  data/company_bonds.json + only those 2 ?v= lines in web_public/index.html (web/index.html carries other held code).
  wrangler "Uploaded 4 files"; live CRWV = "All bonds — 7 (6 priced)", no console errors. Daily: run_all.sh runs
  bond_master.py before export, data publishes nightly. NEXT: B3 FIRDS lands -> bond_master.py && export -> data
  publish; China SSE rewrite -> apac_bonds.py china --offline; review/load launchd drafts (IBKR weekly crawl with
  giant-shelf guard, pricing) only after the Gateway is healthy; IBKR pricing throughput (13.6k queued, 0.25/s).
- B3 FIRDS done (state/bond_coverage/B3_firds_state.md): firds.json 42,396 rows / 34,470 ISINs / 2,841 cos after
  blocking 2 wrong LEIs in data/lei_overrides.json (WES->Anadarko, 1205.HK->CITIC Bank Intl). With FIRDS the master
  = 44,466 bonds / 3,699 cos (7203.T 26->102, BMW.DE 19->87, CRWV 7->9) BUT QA vs live failed: 6 rows lost, 43 fewer.
  Wrong moves: listed CHILD's bonds to its listed PARENT via GLEIF L2 (SUN->ET, 373220.KS->051910.KS LG Chem,
  H78.SI->J36.SI Jardine, VSNT->CMCSA), AVB->EQR (3), 600036.SS->0133.HK (2 hkex); drops to None (NGG 15 ibkr,
  ROL, 600029.SS, SUN 2). Correct moves: SLM->NAVI (old SLM notes), BIDU->9888.HK, CDE.TO->CDE (dual lines).
  2026-10-15 00:30: firds.json PARKED in data/bond_sources_staged/ (bond_master skips it) and the local pack restored
  to the published v1 (copy: state/bond_coverage/company_bonds.published_2026-10-14.json) so nightly publishes stay
  on the reviewed version. Even without FIRDS a re-run now drops 17 bonds vs v1 (12 ibkr) -> fix lane B5.
- B5 fix done (state/bond_coverage/B5_qa.md, B5_fix_state.md incl. rollback): listed-child rule in firds_bonds.py
  (173 groups; SUN/LGES/HKL/VSNT keep their bonds), bond_master company choice = v1 order (TV > registry > IBKR) with
  FIRDS only moving bonds onto a listed child / placing unique bonds; no-FIRDS run reproduces v1 exactly; new gate
  pipeline/bond_qa.py; lei_overrides blocks 0133.HK, 6785.T, 0934.HK, BBBY (+ WES, 1205.HK). 91 tests pass.
- 2026-10-15 01:00 PUBLISHED data-only (deploy_public.sh under hold, live md5 639622bf): 3,690 companies / 44,804
  bonds (v1 2,841 / 30,319). Only row lost: 600029.SS (its one bond matures 10-15). Live check: 7203.T "All bonds —
  102 (26 priced)". Note: a hash change keeps the old pack in an open tab (CV.cbP cached) — reload to see new data.
## NEXT (fresh session, read this file first)
1. Owner: IB Gateway still wedged at 00:30 (23:35 options RED) — nothing IBKR runs until it is healthy.
2. Schedules (drafts in state/bond_coverage/launchd_drafts/, NOT loaded): weekly FIRDS refresh must run bond_qa.py and
   refuse to write live on unexplained losses; IBKR weekly crawl needs the giant-shelf guard verified; IBKR pricing
   (13.6k queued at ~0.25/s) needs a faster design. Until then sources are static snapshots of 2026-10-14.
3. Review lists: 14 bonds a TV family puts on a listed parent; 39 kept on v1 company though FIRDS disagrees
   (APC/OXY, CATY, ODF look like genuine FIRDS corrections); ~400 LEI name mismatches (mostly renames).
4. Blocked sources: China interbank (CFETS 403: PetroChina, CATL), Korea beyond IBKR, JSDA (consent), AU.
5. Nothing committed to git (owner has not asked).
- 2026-10-15 10:45 owner: "Do the needful. IBKR gateway is live too." Gateway OK at 10:44 but us_farms_missing=true
  (half-dead tell). Lanes: S1 = bond_promote.py QA gate (staged -> live via bond_qa vs published pack, hooked into
  run_all.sh before bond_master) + FIRDS weekly Sat 20:00 + APAC weekly Sun 10:00 launchd (write to
  data/bond_sources_staged/); S2 = ibkr_bonds.py giant-shelf guard + finish crawl + TV-first pricing then 1-request
  HMDS + launchd crawl Sat 12:00 / price Tue-Sat 14:30 (output staged). Checkpoints: S1_schedule_state.md, S2_ibkr_state.md.
- S1 done (state/bond_coverage/S1_schedule_state.md): pipeline/bond_promote.py gate (control vs candidate run, live
  pack fetched once, journaled moves, previous files in data/bond_sources_prev/, ntfy push on fail; --rollback,
  --status, --dry-run), hooked into run_all.sh (md5 68113d0b) before bond_master; launchd LOADED:
  com.digant.bonds.firds.weekly Sat 20:00, com.digant.bonds.apac.weekly Sun 10:00 (both write staged only).
  First gated run: FIRDS promoted (41,704 rows / 2,838 cos; master 44,630 -> 44,727 bonds), China promoted; S2's
  in-progress ibkr.json HELD (3 losses: 2 CVE, GFR -> GFR.TO; one push sent to owner). Pack not yet re-exported.
  ROLLBACK NOW = `python3 pipeline/bond_promote.py --rollback <source>` (moving a file into bond_sources_staged/
  would re-stage it as a candidate — the B5 recipe is obsolete). 105 tests pass.
- S2 done (state/bond_coverage/S2_ibkr_state.md): Gateway guard in ibkr_bonds.py (giant shelves never fetched whole:
  known giants, >5k-line families, timeouts, C/TD, banks >$20B; big Financials serial + health check; abort on 3
  timeouts / lost connection / 2 failed heartbeats / Gateway mem-CPU; 6 h start block after a trip); 137 tests.
  Crawl: 2,682 companies (US 1,380 / non-US 1,302), +20,223 rows; 144 unverified remain; new giants US-A, VONTOB.
  Pricing: 19,385 rows TV-priced (17,583 ISINs in 100 s) + IBKR HMDS ~0.45 bonds/s (server-bound). Gate dry-run PASS.
  launchd LOADED: com.digant.bonds.ibkr.crawl Sat 12:30, com.digant.bonds.ibkr.price Tue-Sat 14:30 (CAP 6000).
  Gateway: daily auto-restart observed at 12:00 SGT on 10-15 (not 03:45) -> 12:00 blackout added.
  Open: 16 rejected new symbols, Source shows "IBKR" for IBKR-found bonds priced by TV, VMRK/AVB decision.
- 2026-10-15 12:35 PUBLISHED data-only: gate promoted ibkr (QA PASS, 0 unexplained, 0 attribution errors); live =
  3,711 companies / 48,772 bonds / 22,461 priced (CRWV 9 (6 priced), 7203.T 98 (52), TSM 93, HDFCBANK 47, F 282).
  From now on everything is scheduled: staged sources -> gate in the daily 09:30 run -> nightly data publish.
- 2026-10-16 (owner: "IBKR gateway is live. assess and update"): Gateway OK but us_farms_missing=true again; 10-15
  pricing tripped the guard 12:51 (bars timeouts; 768 HMDS requests, 554 err 162 = no data) so 14:30 skipped; options
  full walk 07:51-~09:18; post-options price pass refused (Gateway RSS 3.46 GB >= 3 GB guard) -> 14:30 job retries
  after the 12:00 Gateway restart. 09:30 run: gate HELD ibkr (8 losses: CRBG Corebridge Global Funding 00138E notes
  tagged entity=other). FIX ibkr_bonds.py export: a bond the live master already places is entity=known (snapshot
  state/snapshots/ibkr_bonds.py.main_2026-10-16; 137 tests pass) -> re-export, gate PASS, promoted, published 09:51:
  live 3,717 cos / 49,308 bonds / 23,128 priced (CRBG 33). Cockpit QA publish_gate BLOCK[C21] (Macro CL Gauges vs
  Commodities 0.26pp) is NOT bonds — data-only publish still went out.
- 2026-11-19 FINRA price layer moved to IBKR (TradingView bond screener now on its top plan; owner: "Try IBKR bonds"):
  pipeline/finra_ibkr.py resolve / quote (streaming, <= 80 lines) / backfill (HMDS bars), launchd
  com.digant.bonds.finra_ibkr Tue-Sat 02:40 SGT, clientId 46; build.py composes data/raw/finra_<session>.json from the
  quotes when the TradingView pull collapses. Resolve hit rate 97.0 % (12,091 of 12,464). State, checks for the first
  nightly run and open items: state/FINRA_IBKR_STATE.md.
