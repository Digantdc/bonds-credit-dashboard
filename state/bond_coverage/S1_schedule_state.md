# S1 — scheduled bond-source refreshes behind the no-loss QA gate (checkpoint; resume from here)
Brief: caller message 2026-10-15 (owner "Do the needful"). Status: DONE 2026-10-15 11:05 SGT. Nothing deployed.

## Files
- NEW pipeline/bond_promote.py: staged units (data/bond_sources_staged/*.json; ibkr+ibkr_giants one unit; firds.json +
  lei/{company_lei,group_leis,group_listed_children}.json -> data/ one unit) -> sanity (rows >= 85% of live, companies,
  id share, not older) -> bond_qa.run in memory vs the LIVE pack (fetched once/run; fail closed if unreachable) and
  vs a control run without the candidate -> PASS (no new unexplained loss / FIRDS attribution error, master+pack shrink
  <= 2%) = journaled os.replace into data/bond_sources/ (old file kept in data/bond_sources_prev/), FAIL = stays
  staged + state/bond_coverage/promote_report_<date>.md (+ promote_qa_<date>.json) + one ntfy push per candidate
  version (cockpit/notify.py). Skips a unit while .lock_<writer> is held, a <name>.json.*tmp* exists, or a member
  changed < 10 min ago. Ledger promote_log.jsonl, state promote_state.json, log logs/bond_promote.log.
  CLI: --dry-run, --baseline PACK, --only UNIT, --settle S, --status, --rollback UNIT.
- NEW tests/test_bond_promote.py (22). NEW pipeline/firds_weekly_job.sh, pipeline/apac_weekly_job.sh (pid locks
  .lock_firds/.lock_apac, logs/{firds,apac}_weekly_<date>.log, perl-alarm caps 4 h / 10 h, net_wait, push on failure).
- EDITED (snapshots state/snapshots/*.S1_2026-10-15; md5-checked anchored edits):
  firds_bonds.py c73050a5 -> 9b538c59: `--staged` (use_staged(): outputs to bond_sources_staged/, QA to
  firds_staged_qa.json; `run --staged` name budget 0 = cached GLEIF names), reset_deltas() + run's second pass (a new
  weekly FULINS re-applies every DLTINS dated on/after it, re-downloading deltas whose zips were deleted).
  apac_bonds.py aeba0ed9 -> e8f4322e: `--out-dir`. run_all.sh 9b8af320 -> 68113d0b: promote step before the first
  bond_master.py (skipped with --offline, 1200 s cap, `|| true`).
- launchd INSTALLED + bootstrapped, verified with launchctl print: com.digant.bonds.firds.weekly Sat 20:00 SGT,
  com.digant.bonds.apac.weekly Sun 10:00 SGT (copies in launchd_drafts/; B3 draft ...firdsbonds.plist superseded).

## First gated run 2026-10-15 11:01 (baseline = live pack md5 6774c89f = web_public)
- FIRDS staged run (job wrapper): only GLEIF rr 20261015 new (24.5 MB, zip deleted); no DLTINS 1015 listed yet.
  firds.json 41,704 rows / 34,532 ISINs / 2,838 cos (live was 41,554 / 34,391 / 2,827).
- firds PASS -> PROMOTED (control 44,630 bonds / 3,695 rows -> 44,727 / 3,700; losses 11 capped; 0 unexplained;
  0 attribution errors). china (--offline re-run, 11,822 / 432) PASS -> PROMOTED.
- ibkr (lane S2's file, still being written; I ran with --settle 0) HELD: 3 new unexplained (CVE 2 x
  dropped:ibkr_entity_other_unconfirmed, GFR US39525UAA51 moved -> GFR.TO); one ntfy push went out (key
  bond-promote-ibkr). S2 should hold data/bond_sources_staged/.lock_ibkr (pid) while writing.
- bond_master/export NOT re-run: the next run_all (Fri 09:30) or the main session rebuilds the pack from the new sources.

## Open / notes
- BOND_COVERAGE_STATE B5 rollback recipe ("mv firds.json to bond_sources_staged") now re-stages it as a candidate:
  use `python3 -I pipeline/bond_promote.py --rollback firds` (restores data/bond_sources_prev/) instead.
- Tests: tests/ 105 pass; probes/test_ibkr_bonds.py 24 pass (3 failed transiently while S2 edited ibkr_bonds.py).
- APAC weekly China SSE crawl ~6 h overlaps the Sun 14:00 backup (reads only; atomic writes).
