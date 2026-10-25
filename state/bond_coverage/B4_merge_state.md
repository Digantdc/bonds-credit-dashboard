# B4 — bond master merge + company pack + UI + QA (checkpoint; a fresh agent resumes from here)

Engagement: BOND_COVERAGE_STATE.md. Inputs: data/bond_sources/*.json (B1 ibkr, B2 apac; B3 firds.json not landed yet).

## Files
- NEW pipeline/bond_master.py -> data/bond_master.json (30,254 bonds / 2,840 cos, 15 MB, ~5 s, 0.7 GB peak) +
  state/bond_coverage/B4_conflicts.json (517). Docstring = rules. Missing/unreadable sources are skipped.
- NEW tests/test_bond_master.py (13 offline tests) · NEW probes/b4_qa.py -> state/bond_coverage/B4_qa.md
- EDIT pipeline/export_company_pack.py (md5 4f63dacb -> 109839f0; snapshot state/snapshots/*.B4_2026-10-14):
  merge_bond_master() + MERGE_HOLD gate. No master -> output identical to before (verified).
- EDIT run_all.sh (641d8351 -> 9b8af320): bond_master.py before both export calls, `|| true`.
- EDIT (localhost only, .deploy-hold) sp500-dashboard/web/company.js (01f79ca8 -> 02199fcc), company_charts.js
  (b0e1b183 -> 69178789), index.html (a2b07a84 -> d9092780; company.js v31, company_charts.js v5). Snapshots in
  sp500-dashboard/state/snapshots/*.B4_2026-10-14.
- NEW state/bond_coverage/MERGE_HOLD: live pack stays TV-only; merged pack -> state/bond_coverage/company_bonds.merged.json

## Decisions
- Price: TV > IBKR > none. Terms: FIRDS/registry > TV > IBKR. ck: TV family > LEI(FIRDS) > registry > IBKR.
- USD 50M floor only for FIRDS/IBKR (registry + TV exempt: TSMC 79 TPEx incl. TWD 0.7-1.6bn tranches).
- IBKR: giants + families > 300 lines need cross-confirmation; entity computed (ibkr.json has no tags: B1 re-export
  `python3 pipeline/ibkr_bonds.py export` pending, was blocked for this lane); all-'other' unconfirmed dropped.
- 144A/RegS twins: IB twin field + same coupon/maturity/ccy with a 144A/RegS flag or CUSIP+CINS/XS mix (<= 4 bonds,
  never two separately-listed TV/register bonds). Coupons outside 0-25% -> null + flag coupon_out_of_range.
- Filed under: no-TV-family symbol -> same-company line/twin with a TV family (2330.TW->TSM, GOOGL->GOOG, 12 total).

## Status (2026-10-14 22:25)
- Built, tested, QA'd; UI verified in browser (8799, merged rows injected in-page): no console errors.
- QA: 0 companies lose bonds/curve points; Company views with bonds 1,817 -> 2,983; pack 3.47 -> 5.79 MB.

## Next (main session)
1. Review state/bond_coverage/B4_qa.md; go live: rm state/bond_coverage/MERGE_HOLD && python3 pipeline/export_company_pack.py
2. When firds.json lands / china.json is rewritten: python3 pipeline/bond_master.py && python3 pipeline/export_company_pack.py
   && python3 probes/b4_qa.py <baseline copy of live company_bonds.json>
3. Publish UI (company.js v31 + company_charts.js v5) with or before the merged data (old UI links non-TV ISINs to TV).

## B5 (2026-10-15): company rule changed - pre-FIRDS company (TV > registry > IBKR, first Cockpit symbol) stays;
FIRDS only re-files onto a listed child, keeps the pre-FIRDS line of one company, places FIRDS-only bonds (home line);
bond.ck_by; amount 0 = unknown; LEI veto on name-and-size pairs; cap: FIRDS-only last. QA gate pipeline/bond_qa.py
(baseline v1 pack). See B5_fix_state.md / B5_qa.md.
