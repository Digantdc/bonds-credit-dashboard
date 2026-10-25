# B1 — IBKR bond crawler + pricer (checkpoint; a fresh agent resumes from here)

Engagement: BOND_COVERAGE_STATE.md (rules + design). Predecessor probe: state/bond_coverage/ibkr_probe.md.
Shared files NOT edited (build.py, export_company_pack.py, eu_bonds.py, run_all.sh): main session integrates.

## Files (all new)
- pipeline/ibkr_bonds.py — `crawl | price | export | status` (docstring = design notes)
- pipeline/ibkr_bonds_job.sh — wrapper with pid lock: `crawl` (weekly), `price` (daily, CAP), `full`
- probes/test_ibkr_bonds.py + probes/fixtures/ibkr_families.json (recorded probe lines) — offline tests
- state/bond_coverage/launchd_drafts/com.digant.bondsdashboard.ibkr{crawl,price}.plist — DRAFTS, not loaded
- Outputs: data/bond_sources/ibkr.json (contract rows + meta.issuer_stats), data/ibkr_issuer_map.json
- Checkpoints: state/bond_coverage/ibkr_crawl/ — resolve.json (per company), families.json + families/<SYM>.json.gz
  (live lines [conId, isin, cusip, desc, ccy]), journal.jsonl (replayed on load; compacted at run end),
  prices.json, tv_has.json, pacing.json, progress.json, equity_ids.json (TV equity ISIN/CUSIP, monthly)
- Logs: logs/ibkr_bonds_<date>_{crawl,price,export}.log, logs/ibkr_bonds_job_<date>.log

## How to resume
- Progress: `cat state/bond_coverage/ibkr_crawl/progress.json`; `python3 pipeline/ibkr_bonds.py status`
- Re-run is safe any time outside the windows: resolved companies are reused for 30 days (unless their seed-ISIN set
  changes), families refetched only when >= 6 days old, deferred/error companies retried. `--only A,B` for a subset.
- New ISINs from other lanes: drop data/bond_sources/<lane>.json with rows {ck, isin}; next crawl re-resolves those
  companies (seed hash changes) and uses the ISINs as seeds + evidence.

## Decisions (measured 2026-10-14)
- Issuer resolution: US/CA equity ISIN -> ticker guesses (BRK-B, BRK B, BRK; RY.TO -> RY) accepted only with evidence
  (Cockpit bond ISIN in family > other-source ISIN > equity CUSIP-6 > Cockpit bond CUSIP-6); else ISIN-seed lookup
  (no exchange) -> tradingClass. Non-US without seeds = `no_seed` (no IB call).
- Currency: currency-filtered re-queries in ISIN-prefix order then majors/rare list; 8 filters, up to 20 when >= 20
  lines still unassigned. Smoke: CRWV/AAPL/SIEGR/T 0 unknown; F 1/295; BMW 14/388; TOYOTA 10/503 (THB/MYR/ARS...).
- Giants: KNOWN_GIANTS + Financials >= USD 5B + any timeout/ >5,000-line family run in a phase ALONE after the main
  phase; zero-coupon no-CUSIP lines of giant families dropped from export (counted in issuer_stats).
- Pricing: historical daily bars only, BID (2 W) then YIELD_BID only if BID had bars; IB-only bonds (TV bond/scan
  isin filter, close not null = TV has it); one line per 144A/RegS pair, copied to the twin at export.
  Pacing measured on 30 bonds: HMDS latency median 19 s, p90 40 s at 10 in flight -> ~0.25 bonds/s (~900/h);
  40% no data (JP/TH/AR local lines, some XS); error 162 = "no data", no pacing violation seen.
  Repeated no-data (2x) -> retried monthly; stale last-good bar kept (status "stale").

## Log
- 15:27 start; 15:40 smoke crawl 8 names OK; 15:42 pricing smoke 30 bonds; 15:46 full job launched detached
  (`nohup pipeline/ibkr_bonds_job.sh full`, crawl then price, hard stop 22:45 SGT).
- 16:15 main pass done (16,605 companies); giant phase (346 deferred, one at a time) slow: JPM 114k lines, GS 121k,
  HSBC 105k, MS 50k, BAC 21k, RY 12.6k; C timed out at 300 s -> error (GIANT_TIMEOUT now 900 s for later runs).
- 16:50 job wrapper stopped so pricing could start alongside the giant phase (pricing 6 + giants 1 in flight).
  Running detached at 17:00: crawl pid 24671 (giant phase; hard stop 22:45), price pid 30756 (13,665 IB-only bonds
  picked of 33,810 rows; 14,161 already on TV; stops at 22:45). Logs: logs/ibkr_bonds_job_2026-10-14.log,
  logs/ibkr_bonds_price_nohup_2026-10-14.log.
- Export split: data/bond_sources/ibkr.json (33,810 rows, 1,647 companies: 1,041 US / 606 non-US; 8 MB) +
  ibkr_giants.json (families > 5,000 lines, 252k rows, unpriced). New row field `entity` (known/other/null).
- Name tier added (TV bond_issuer names vs company name; `ticker_name` method) for unverified ticker families.

## Next steps (after both processes exit, outside the windows)
1. `python3 pipeline/ibkr_bonds.py crawl --retry unverified --in-flight 4` (~230 companies; NOT while the crawl pid
   runs: both would compact the same journal).
2. `python3 pipeline/ibkr_bonds.py crawl --retry deferred,error` for the giants the 22:45 stop cut off.
3. `python3 pipeline/ibkr_bonds.py export` (the running processes use code from before the entity tag).
4. Main session: review + install launchd drafts; merge reads ibkr.json (+ ibkr_giants.json only cross-confirmed).
- 17:00 INCIDENT: giant phase reached C (Citi) and TD; both timed out at 300 s and the IB Gateway stopped accepting
  API connections (clientIds 41-44 time out; at 17:11 the Gateway process was at 450% CPU, 4.8 GB RSS, about
  its -Xmx4096m heap = the known heap wedge). Crawl killed 17:01 (state compacted: ok 1,647 / deferred 324 /
  error 2 / unverified 230 / no_family 2,418 / no_seed 11,984); pricing exited without connecting. Nothing of
  B1 is running. The 23:35 options run is at risk unless the Gateway recovers or is relaunched (owner/main call).
  LESSON: never fetch whole bank shelves (C, TD, GS, JPM, HSBC, MS ...) by issuer symbol. Next version: skip
  KNOWN_GIANTS + Financials >= USD 50B in the crawl, or fetch them by currency/maturity slices, after checking the
  Gateway heap first.
- 17:14 Gateway still wedged: API connect on clientId 41 failed 16 times, 17:02-17:13 (15 s timeout each); process 558% CPU, 4.8 GB RSS. No B1 process running.
