# LANE S1 — scheduled bond-source refreshes behind the no-loss QA gate (2026-10-15, DONE, nothing deployed)
Full checkpoint: state/bond_coverage/S1_schedule_state.md.
Files: NEW pipeline/bond_promote.py, tests/test_bond_promote.py, pipeline/firds_weekly_job.sh, pipeline/apac_weekly_job.sh;
EDITED firds_bonds.py (--staged, ESMA delta reset/re-apply), apac_bonds.py (--out-dir), run_all.sh (promote step before
the first bond_master.py). launchd: com.digant.bonds.firds.weekly Sat 20:00, com.digant.bonds.apac.weekly Sun 10:00.
Run: python3 -I pipeline/bond_promote.py [--dry-run|--status|--rollback UNIT]; pipeline/firds_weekly_job.sh.
Tests: python3 -m pytest -q tests/ -> 105 pass (22 new).
First gated run: firds + china PROMOTED (0 unexplained losses, 0 attribution errors; 44,630 -> 44,727 bonds,
3,695 -> 3,700 rows); S2's ibkr.json HELD (3 unexplained), report state/bond_coverage/promote_report_2026-10-15.md.
Open: B5 rollback recipe superseded by --rollback; S2 writer should hold .lock_ibkr; pack not re-exported.
