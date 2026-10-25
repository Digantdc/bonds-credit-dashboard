# B3 FIRDS + GLEIF ingest — checkpoint (resume from here)

Brief: pipeline/firds_bonds.py (download, parse, resolve, export, status, run) + tests; outputs
data/company_lei.json, data/group_leis.json, data/bond_sources/firds.json. No shared-file edits (B4 integrates).
Approved downloads only (BOND_COVERAGE_STATE.md Log); each set in its own new dir data/downloads/<set>/,
parsed with python3 -I, zips deleted after parse (manifest marks parsed/deleted). Footprint: firds_work 784 MB.

## Files
- pipeline/firds_bonds.py — `python3 -I pipeline/firds_bonds.py status`; `run --name-budget 3000` = weekly job.
- tests/test_firds_bonds.py — 19 offline tests (`python3 -m pytest -q tests/test_firds_bonds.py`).
- data/firds_work/firds.sqlite (+ manifest.json, progress.json); logs/firds_bonds.log; QA:
  state/bond_coverage/B3_firds_qa.json; data/lei_overrides.json; launchd draft (NOT loaded):
  state/bond_coverage/launchd_drafts/com.digant.bondsdashboard.firdsbonds.plist (Sat 20:00 SGT).

## Status — DONE 2026-10-15 00:21
- Parsed: ESMA FULINS_D 20261010 + DLTINS 1010..1014, FCA FULINS_D 20261010, GLEIF rr / ISIN-LEI (9.3M) / MIC-LEI.
- company_lei: 7,799/16,605 (gleif_isin 4,670, firds_isin 2,447, reverse name 156, gleif_name 526; 95 shared-LEI
  mismatches dropped). Name search done for the 2,200 biggest unresolved; ~6.6k small caps remain (cached runs).
- groups: 7,362, 58k member LEIs (median 2, p90 14, p99 99, max 1,037 MS); name-family 32 LEIs/26 groups.
- firds.json: 42,568 rows (one per ISIN x Cockpit symbol) / 34,615 ISINs / 2,854 companies; 192 GLEIF-map gap
  rows (TV/IBKR confirmed). Drops by ISIN: CFI 282,063 (DE 262,823), small 154,156, matured 4,128, terminated 1,588,
  structured name 1,107, venue/misfiler LEI 1,133, other issuer 301.
- vs TradingView baseline (1,733): +1,246 companies; vs merged master (2,841): +1,067.

## Known issues
- ERP Operating LP rows include AvalonBay/VMRK misfiles (EQR 25 rows); residual firds_isin LEI errors possible
  (name_ok=false rows in company_lei.json, ~400, review list).
- "Issue of ..." bank private placements >= USD 50M kept (371); CUSIPs embedded (licensing: owner decision).
- FCA deltas not approved -> FCA side weekly only.

## B5 (2026-10-15): listed children leave parent groups (exclude_listed_children; data/group_listed_children.json;
rows child_of), gap rows IBKR files under another company dropped (ibkr_other_company), amount 0 -> null,
`export --out PATH`. lei_overrides += 0133.HK, 6785.T, 0934.HK, BBBY. firds.json LIVE. See B5_fix_state.md.
