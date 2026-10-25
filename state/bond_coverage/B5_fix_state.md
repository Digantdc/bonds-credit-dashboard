# B5 — FIRDS QA fix lane (checkpoint; resume from here)
Brief: caller message 2026-10-15 00:26 (fix listed-child groups in firds_bonds.py; bond_master no-drop fallback,
dual lines keep v1 line, reproduce v1 without FIRDS; QA gate vs v1; go live only if QA passes).
v1 = state/bond_coverage/company_bonds.published_2026-10-14.json (md5 5a7087bc...). Deadline: consistent by 09:15 SGT.
md5 at start: bond_master.py f6ef6312, firds_bonds.py 6102bc27, export_company_pack.py 109839f0, run_all.sh 9b8af320.

## Status
- 00:26 started; reading code.
- 00:51 SWAPPED live: bond_master.py -> 749b0bef, firds_bonds.py -> c73050a5 (snapshots state/snapshots/*.B5_2026-10-15).
  NEW pipeline/bond_qa.py (QA gate), tests/test_bond_coverage_b5.py; data/lei_overrides.json += 0133.HK, 6785.T null;
  NEW data/group_listed_children.json (resolve writes it). resolve re-run (listed children out of 173 groups).
  68 tests pass. Root causes: firds.json listed every group member under parent+child (alphabetical tie -> parent);
  FIRDS amount 0 = unknown (ROL etc. dropped as <USD50M); gleif+ibkr gap rows contradicting IBKR's company (RTX->CARR);
  name-and-size false pair CNQ.TO~CM filed CNQ bonds under CM; no-FIRDS 17 'losses' = bonds maturing 2026-10-15.
- 00:56 resolve re-run after blocking 0934.HK + BBBY too; export -> staged; bond_qa PASS; firds.json MOVED LIVE to
  data/bond_sources/; bond_master.py (44,726 bonds / 3,690 cos) && export_company_pack.py (3,690 rows, 7.35 MB;
  sp500 web/data/company_bonds.json md5 639622bf). Live pack == bond_qa in-memory pack. Report: B5_qa.md (+ B5_qa.json).
- Tests: 91 pass (test_bond_master, test_firds_bonds, test_apac_bonds, NEW test_bond_coverage_b5, probes/test_ibkr_bonds).
- Final md5: bond_master.py 749b0bef, firds_bonds.py c73050a5, bond_qa.py 96090635, lei_overrides.json e9eb3ee3;
  untouched: export_company_pack.py 109839f0, run_all.sh 9b8af320, build.py.

## Status: DONE 2026-10-15 ~01:00 SGT (consistent; nightly 09:30 run includes FIRDS)
Rollback: mv data/bond_sources/firds.json data/bond_sources_staged/ && python3 pipeline/bond_master.py &&
python3 pipeline/export_company_pack.py (old code: state/snapshots/*.B5_2026-10-15; v1 pack:
state/bond_coverage/company_bonds.published_2026-10-14.json).
## Open
- Weekly FIRDS job (draft, not loaded) exports straight to data/bond_sources/: export --out staged, then
  `bond_qa.py --with data/bond_sources_staged/firds.json` before promoting. Re-baseline bond_qa after each publish.
- TV family join files listed children's bonds under parents (ANA.MC<-ANE.MC, LVS<-1928.HK, SAN<-BSAC, FMX<-KOF,
  ENEL.MI<-ENIC; 'APC' = ARKO holds Anadarko notes): build.py / family_overrides, not this lane.
- 39 bonds kept against FIRDS (B4_conflicts.json by '*:firds_disagrees'): APC->OXY, CATY->2882.TW, ODF->ODL look like
  FIRDS corrections (needs an owner-reviewed override list); HOS->HLX, VTRS->PFE, H78.SI->J36.SI are FIRDS/GLEIF errors.
- 144A/Reg S pairs both listed by FIRDS stay two bonds (twin pooling skips two register lines): count inflation.
