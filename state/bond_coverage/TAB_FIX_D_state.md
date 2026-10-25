# TAB_FIX_D_state — lane D (data) of the NBIS Bonds-tab fix (2026-10-19)

Contract + diagnosis: TAB_FIX_STATE.md. This file = lane D checkpoint.

## Snapshots (state/bond_coverage/snapshots/, suffix .2026-10-19.lane-D)
bond_master.py (md5 749b0bef), export_company_pack.py (109839f0), bond_qa.py (96090635), bond_promote.py (e42a9015),
tests/test_bond_master.py, tests/test_bond_coverage_b5.py (21e21924), company_bonds.json (pack before, md5 7b187db9, 7.70 MB), bond_master.json (b515f8a9).
ROLLBACK: cp snapshots/<file>.2026-10-19.lane-D back to pipeline/ (or tests/, data/, sp500-dashboard/web/data/).

## Steps
- [x] 1 twin merge (bond_master.merge_twins; dry run: 1,361 lines into 1,330 notes at 509 cos; kept apart 66:
      shelf>4 10, registry tranches 17, register-only structured-like non-US 39) + pack collapses a family's TV lines
      of one note (101). Also: FIRDS coupon 0.0 where TV/IBKR show a coupon -> TV/IBKR coupon (flag coupon_register_zero).
- [x] 2 convertible: bond.conv (flags conv/convertible, CFI DC, registry types, CONV_RE wording; capital-notes excluded)
- [x] 3 face sanity: > $20B -> TV sane outstanding else null; flag face_suspect + face_raw (14); FINRA TV face trusted
- [x] 4 code done: pipeline/bond_yield.py (NEW), export add_estimates (slots 16/17, n_est), merge_into_pack slot 15 +
      n_conv/face_all/mat_min_all/mat_max_all. Dry run: 1,309 tuples estimated at 336 rows; NBIS 8 bonds, n_conv 8.
      Solver vs TV ytm on 17.5k TV bonds: median 0.54 bp, p90 1.7 bp. Fixture tests/fixtures/tv_ytw_sample.json (50).
- [x] 5 bond_qa.py patched (alt_ids in index + mids; master twin/face counts in report). Tests 132 pass (113 old + 19
      new tests/test_bonds_tab_fix.py; test_bond_coverage_b5.py maturities per ISIN; test_bond_master.py 15->16 slots)
- [x] 6 re-run 10:20 SGT: master 48,107 bonds / 3,718 cos (26.4 MB); pack 3,718 rows, 8.41 MB, 18-slot tuples.
      Gate bond_qa vs pre-change pack: PASS, losses 1,168 = merged_twin 1,121 + matured 27 + dual_line 13 + capped 7,
      unexplained 0, FIRDS attribution errors 0. NBIS: 8 bonds, n_conv 8, face_all $13.09B, 2029-06-05..2034-02-15.
- [x] 7 PUBLISHED data-only 10:22 SGT (deploy_public.sh under .deploy-hold; wrangler "Uploaded 11 files"; data files
      refreshed: company_bonds.json + 9 other locally-updated data files, normal nightly flow). Live
      /data/company_bonds.json md5 31d99ba7 = local; live NBIS 8 lines, n_conv 8, face_all 13,087,499,000.

## Files (lane D)
NEW pipeline/bond_yield.py, tests/test_bonds_tab_fix.py, tests/fixtures/tv_ytw_sample.json.
EDITED pipeline/bond_master.py (twins, conv, face, FIRDS 0% coupon, merge_into_pack slot 15 + row aggregates),
pipeline/export_company_pack.py (add_estimates slots 16/17, n_est, meta note), pipeline/bond_qa.py (alt_ids),
tests/test_bond_master.py (16 slots), tests/test_bond_coverage_b5.py (distinct synthetic maturities). bond_promote.py
and run_all.sh unchanged (promote uses bond_qa.EXPLAINED; run_all already runs bond_master before export).
ROLLBACK code: cp state/bond_coverage/snapshots/{bond_master,export_company_pack,bond_qa}.py.2026-10-19.lane-D
pipeline/<name>; rm pipeline/bond_yield.py tests/test_bonds_tab_fix.py; restore the two tests; then re-run
bond_master.py && export_company_pack.py (or restore company_bonds.json.2026-10-19.lane-D) and data-publish.

## Open
- IBKR-priced lines (~2.3k) carry ibkr_bonds.py's computed yield in slot 1 (pre-existing; left so slot 1 keeps its
  meaning) - contract says slot 1 is never our estimate: owner/main session to decide whether to move them to slot 16.
- TV-only lines carry no CFI/type: undetected converts, amortising EETCs, fix-to-float calls can still get an estimate;
  guards drop estimates > 25 bp below the government curve (142) and < 3 months to maturity (129).

## Numbers
Before (pack 2026-10-17): 3,719 rows, 7.70 MB. Tests before: 113 pass (bonds-dashboard/tests).
Before -> after: rows with any yield 1,992 -> 2,069 (TV ytw rows unchanged 1,992; +77 via our estimate); rows with no
yield 1,727 -> 1,649; priced-but-no-yield rows 348 -> 271; tuples shown 38,031 -> 37,083; n_all 49,579 -> 48,112;
tuples with est. YTM 1,309 at 336 rows (1,306 with spread); convertibles 1,361 bonds at 962 rows (721 all-convert);
face_suspect 14; FIRDS 0% coupons replaced by TV/IBKR coupon 170. Size 7.70 -> 8.41 MB.
