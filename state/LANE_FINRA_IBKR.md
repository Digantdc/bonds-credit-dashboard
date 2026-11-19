# LANE FINRA_IBKR — US corporate bond prices from IBKR (2026-11-19)

Files: pipeline/finra_ibkr.py (new), pipeline/finra_ibkr_job.sh (new), pipeline/launchd/com.digant.bonds.finra_ibkr.plist.in
(new, installed + bootstrapped), pipeline/build.py (anchored: compose_from_ibkr, fetch_side, tv_ref_count, prune_raws,
last_good_raw(before, tv_only), px_src/px_date columns, stale rows kept out of bonds_daily), tests/test_finra_ibkr.py (new),
.gitignore (data/raw_ibkr/, state/finra_ibkr/), state/FINRA_IBKR_STATE.md (full state), BOND_COVERAGE_STATE.md (pointer).

Run: python3 pipeline/finra_ibkr.py status | resolve | quote | backfill --cap 600 | nightly --stop-at 03:20 | compose
Tests: python3 -m pytest -q tests/ -> 224 passed (25 new in tests/test_finra_ibkr.py).

Measured: resolve 12,091 / 12,464 ISINs (97.0 %) in 643 s, 8 in flight, 0 errors. Backfill 40 -> 39 priced, 0.43 bonds/s,
median 13.2 s. IBKR bond yields = yield to worst (binding-call sample). Sandbox build from the composed raw: run_status warn
"FINRA via IBKR quotes: 39 of 12,464 priced ...", prices -1.8 %..+0.05 % vs 11-11, yields / g-spreads / durations sane.

Open: first live quote pass is Fri 02:40 SGT (checklist in state/FINRA_IBKR_STATE.md); Home movers need TRACE volume;
universe frozen at the 11-11 list; z-spread null for re-priced rows; UI does not show px_src / px_date yet.
