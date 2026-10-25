# S2 — IBKR giant-shelf guard + safe crawl finish + faster pricing (checkpoint; resume from here)
Brief: caller message 2026-10-15 10:45 (lane S2). Own: pipeline/ibkr_bonds.py, pipeline/ibkr_bonds_job.sh,
probes/test_ibkr_bonds.py, tests/test_ibkr_guard.py. Output: data/bond_sources_staged/ibkr.json (S1's bond_promote gates it).
Snapshots of the B1 versions: state/bond_coverage/snapshots/*.2026-10-15_preS2

## Log
- 10:46 Gateway OK (relaunched 10:41, RSS 376 MB) but us_farms_missing (only apachmds/hfarm/secdefsg at connect).
- 10:49 HMDS smoke 3 bonds clientId 41: BID 5 D answered 4.8-5.5 s (ushmds farm connects on demand), MIDPOINT 0.6-0.9 s.
- 10:55 building guard + TV-first pricing.
- 11:00 guard + pricing built; tests 128 pass (tests/ + probes/test_ibkr_bonds.py; new tests/test_ibkr_guard.py 15).
  Dry run: retry unverified 230; deferred,error 326 -> 97 bank_skip (incl. C, TD) + 229 cautious; scope all ->
  895 non-US newly seeded (FIRDS/APAC seeds), 16 bank snapshots reused (JPM/GS/MS/HSBC... never refetched).
- 11:01 `price --tv-only`: TradingView prices 14,362 of 33,718 IB ISINs in 66 s (rows priced 23 -> 15,746).
- 11:02 detached: `STOP_AT=22:45 ibkr_bonds_job.sh finish` (unverified -> deferred,error -> all) and
  `STOP_AT=22:45 CAP=20000 ibkr_bonds_job.sh price` (first price attempt refused: two gateway_watch probes collided
  on clientId 15 -> now flock-serialised + one retry; relaunched 11:03). Logs: logs/ibkr_bonds_2026-10-15_{crawl,price}.log,
  logs/ibkr_bonds_job_{finish,price}_2026-10-15.log. Progress: state/bond_coverage/ibkr_crawl/progress.json (shared
  by both; phase main/cautious = crawl, price = pricing), pacing.json, guard.json (only on a trip), giants.json.
- 11:06 launchd installed + bootstrapped: com.digant.bonds.ibkr.crawl (Sat 12:00, stop 18:00),
  com.digant.bonds.ibkr.price (Tue-Sat 14:30, CAP 6000, stop 18:30); drafts in launchd_drafts/com.digant.bonds.ibkr.*.
  Old B1 drafts com.digant.bondsdashboard.ibkr{crawl,price}.plist are superseded (never loaded).
- 11:04:39 FALSE TRIP: the guard's heartbeat (reqCurrentTime) collided with a concurrent heartbeat - ib_async keeps
  one future per 'currentTime', so the first never resolves -> "heartbeat failed after 10 s" (Gateway 0 % CPU,
  242 MB). Guard worked as designed (stopped, disconnected, exit 3); record kept as
  ibkr_crawl/guard_2026-10-15T1104_false_trip.json. Fix: heartbeats serialised (asyncio.Lock, reuse a beat < 2 s old)
  + one retry before tripping; tests added. Price run (old code) stopped 11:06 before its first save.
- Coordinator note (S1 gate): staged ibkr.json held for 3 losses (2 CVE bonds dropped, GFR -> GFR.TO). Cause: the
  unverified retry resolved the TSX / share-class twins (CVE.TO, GFR.TO, ENB.TO, BRK-A, GOOG, SNY, AZN, BHP, ALC,
  K.TO, VMRK) onto the same IB families and claimants() ranked owners by mcap -> 462 rows changed ck (the gate saw
  them as losses where the twin is not in the pack). Fix: owner = the ck the LIVE ibkr.json used for that
  issuer_key, else the line whose ticker is the IB symbol, else mcap. After re-export: 0 moved; 92 rows gone, all
  matured (maturity <= 2026-10-15); +602 rows / +86 companies. Writes of ibkr.json + ibkr_giants.json now hold
  data/bond_sources_staged/.lock_ibkr (flock between our processes; stale lock taken over / dropped by the wrapper).
  Review: AVB's IB family (symbol VMRK) is also claimed by VMRK = "Equity Residential" (AVB mcap 0) - kept on AVB.
- 11:09 relaunched `finish` and `price` (CAP 20000, stop 22:45) with the fixed code; gateway_watch OK before.
- 11:09-11:35 finish chain: (1) unverified retry ran at 11:02 (230 -> 93 ok via TV issuer names, 137 left); stage 1 of
  the relaunch was refused by a false "run_options is running" (pgrep -f matched a concurrent process's probe) ->
  options_running() now parses ps and ignores pgrep/grep probes (test). (2) deferred,error 311: cautious phase
  one at a time, 0 timeouts: 188 ok, 23 no_family, 5 unverified, 89 giant_skip (banks incl. C, TD). (3) scope all
  16,617 in 19 min (5,408 requests, peak 6 in flight): detected giant US-A (Farmer Mac agency notes, 11,093 lines,
  answered in 20 s) -> registered, no currency pass, health check OK; VONTOB also > 5,000 lines.
  Result: ok 2,681 (B1 1,647), unverified 144, no_family 2,529, no_seed 11,116, giant_skip 147, deferred/error 0.
- 11:37 NO-LOSS FIX: re-resolution with new FIRDS/APAC seeds swapped accepted symbols for 24 companies (CYH ->
  COMHOS, FTS: ITC -> FTSCN, VG, ENGI.PA lost subsidiaries; LR.PA -> IFC.PR.M = an Intact Financial preferred via a
  stray seed; ROGS.OL lost its seeds) = 133 live bonds lost. Rules now: (a) export keeps every claim of the
  promoted ibkr.json whose family is on disk (sticky; review removals via ibkr_crawl/unclaim.json {ck: [sym]});
  (b) a company that already has IB families keeps them on re-resolution (union) and a NEW seed-path symbol must
  pass the TradingView issuer-name check. Repair run on the 24: 16 new symbols rejected (TAVHL for ADP.PA, KLMAIR
  for AF.PA, ALA.PR.G, AZOAU, BENPH, BOQPF, SFCARR, AGRBK for 1359.HK, CSILTD, ARRFP, FLEINT, FTSCN, IFC.PR.M,
  ODFNO, PGSNO, WYNNLV) - several are genuine subsidiaries (KLM, TAV, Wynn Las Vegas, PGS): review, then add by
  hand if wanted. Staged vs live now: 0 moved, 92 gone (all matured <= 10-15), +20,223 rows, +899 companies.
- 11:45 price relaunched at 8 in flight (crawl done): throughput unchanged (0.42-0.44 bonds/s, latency median 13 s
  vs ~10 s at 4) -> HMDS is server-paced at ~0.4 bonds/s; 4 in flight stays the default (PRICE_IN_FLIGHT env).
- 12:00:00 guard tripped "API connection dropped by the Gateway": the IB Gateway did its DAILY AUTO-RESTART at 12:00
  SGT (~/Jts/launcher.log "IB GATEWAY RESTART" 12:00:08, AutoRestartType=DAILY, new pid 34842; memory said 03:45).
  Guard behaved correctly (stopped, exit 3, guard.json). 12:00 +/-20 min added to BLACKOUT; weekly crawl moved to
  Sat 12:30 (plist reloaded). Tests now pin the clock (they failed inside the new window at 12:03).
- 11:58 gate dry run HELD ibkr: 80 unexplained (78 moved, 2 dropped) - all NEW IB lines (none in live ibkr.json)
  that made bond_master re-file or merge bonds the live pack already shows: dual lines (STLAP.PA->STLA 54,
  TMPV.NS->TMCV.NS 14, 005490.KS->PKX, SKM->017670.KS), listed children pulled to a TV parent family by a new
  144A/RegS twin link (1928.HK->LVS 8, 8593.T->8306.T, DKL->DK, MUSA->MUR), stray families (CAT CHF bonds in IB
  "HBANSW" -> HBAN.SW, IHS Markit notes via MH, NONG.OL->SB1NO.OL), ALV.DE perps re-keyed by a twin merge.
  Fix (IB is the last-ranked source): a bond the live data/bond_master.json already places keeps that company
  (ck; ck_ib = IB owner; 846 rows), a multi-line family is owned by the line holding most of its bonds, and a
  twin link between two ISINs the master already shows separately is emitted as twin_held (963) not twin.
- 12:03 gate dry run (`bond_promote.py --dry-run --only ibkr --settle 0`): ibkr QA PASS - master 48,703 bonds
  (control 44,727), rows 3,711 (live 3,695), losses only capped 216 + merged_twin 20, 0 unexplained, 0 FIRDS
  attribution errors.
- 12:21 price relaunched (FORCE=1 after gateway_watch OK post-restart; 4 in flight, CAP 20000, stop 22:45, pid lock
  .job.price.lock); 12:29 first save: 0.46 bonds/s, HMDS answering (no-data share high on lower-priority lines).
  Its 22:45 export writes data/bond_sources_staged/ibkr.json under .lock_ibkr with the master-placement rules ->
  bond_promote at the 09:30 bonds run decides. guard.json (12:00 restart trip) blocks scheduled IBKR jobs until 18:00.

## State at hand-off (2026-10-15 12:30)
Companies: ok 2,682 (B1 1,647; US 1,380 / non-US 1,302), unverified 144 (B1 230), no_family 2,529, no_seed 11,116,
giant_skip 147, deferred/error 0. Rows 53,941 (+20,223 new, 92 matured gone) + 265,297 giant-shelf rows.
Priced: 19,873 rows (TradingView 19,385 via 17,583 ISINs; IBKR HMDS 488, growing until 22:45). Tests: 137 pass.
## NEXT
1. Tomorrow: check `logs/ibkr_bonds_2026-10-15_price.log` tail + pacing.json, then the 09:30 promote verdict
   (state/bond_coverage/promote_report_<date>.md). Re-run the gate any time: bond_promote.py --dry-run --only ibkr --settle 0.
2. Review lists: 16 rejected new seed symbols (line 11:37 above; KLM/TAV/Wynn Las Vegas/PGS look genuine), the
   VMRK/AVB claim, ck_ib != ck rows (846; e.g. HBANSW family holding CAT CHF bonds, MH holding IHS Markit notes),
   twin_held pairs (963) = bonds the master shows twice; removals via ibkr_crawl/unclaim.json {ck: [sym]}.
3. bond_master labels every ibkr-file price src "ibkr" even when price.src == "tv" (line ~614): main session.
4. Owner: the Gateway's daily auto-restart now fires at 12:00 SGT (memory says 03:45) - confirm the Gateway's
   Lock-and-Exit setting; both are in BLACKOUT.
