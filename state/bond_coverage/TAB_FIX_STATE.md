# TAB_FIX_STATE — "NBIS Bonds tab is empty" (opened 2026-10-19)

Owner ask (2026-10-19): "assess why NBIS's bond tab is empty. it has issued bonds as well. check other companies for
similar issue." Owner rule: assess, then implement the best fix (assess-then-implement). Code held by .deploy-hold
(localhost-first, publish on owner's word); DATA always publishes.

## Diagnosis (main session, 2026-10-19)
The tab is not literally empty: live pack has NBIS with 12 lines (3 TV-priced + 9 FIRDS). It LOOKS empty because:
1. Convertibles carry no yield. All NBIS notes are converts (0.5% 2030, 1% 2030, 1.25% 2031, 2% 2029, 2.625% 2033,
   2.75% 2032, 3% 2031, 4% 2034). TV prices them (135, 347, 138) but yield_to_worst / g_spread / duration = null,
   and they are unrated -> Ratings NR, rating history empty, issuer curve "no yield to plot", YTW/G-spread/Dur blank.
   bond_master has flags ["conv"] on some lines but export_company_pack drops it; the TV line of a twin can lack the
   flag (US63954QAG10 type DBFNGR) while its FIRDS twin says "DL-Conv. Notes".
2. Twins: one note under 2-3 ISINs (144A / RegS / registered exchange) is listed once per ISIN (NBIS 12 lines = 8
   bonds). Strict rule (same company + coupon + maturity + ccy + amount, coupon & maturity non-null): 546 companies,
   1,602 extra lines (005380.KS 66, GLE.PA 54, UBS 53, STAN.L 45, BNP.PA 40 ...). Perps with null coupon must NOT group.
3. Header sentence is TV-only ("3 bonds · $3.3B · 2030-2032") while the list says 12.
4. Register face errors: 14 bonds > $20B face (ARI 4.625% 2029 = $500B, MS 1% 2027 = $22.7T, CM 1% 2029-32 $117-339B,
   BNP 6.125% perp $169B, 6287.T $50B ...) -> inflate face totals.
Scale (company_bonds.json, 3,719 rows): has a yield 1,992 · priced but NO yield 348 (129 all-convertible, 18 some
convertible, 201 no convertible: TV blanks yields on fix-to-float callables, FRNs, perps, amortising PTTs) ·
listed-only, nothing priced 1,379 (mostly China/India/Taiwan registers + FIRDS-only) -> charts empty for ~1,727 rows.
655 companies hold >= 1 convertible.

## Contract between lanes (pack = sp500-dashboard/web/data/company_bonds.json)
Bond tuple slots 0-14 unchanged (slot 1 ytw stays TradingView's own, never our estimate — the live v31 page would
show an estimate unlabelled). NEW slot 15 = convertible 0/1. NEW slot 16 = OUR estimated yield to maturity in %
(bullet: clean price, coupon, frequency, maturity; ignores calls) when slot 1 is null, else null. NEW slot 17 = est.
g-spread bp of slot 16 over the pack's own government curve (curve.ccy_gov for the bond's ccy), else null.
Row fields NEW: n_conv (convertibles among all bonds), face_all (USD, sum over bonds with sane face),
mat_min_all / mat_max_all (ISO dates over all bonds), n_est (rows with estimated yield). n_all / n_priced recomputed
after twin merge. Old readers (live company.js v31) read slots 0-14 only -> backward compatible.

## Lanes
- D (data, cockpit-builder): bond_master.py twin merge (+alt ISINs, conv flag union) + face sanity (> $20B -> null,
  flag) + export slots 15/16/17 + row fields + estimated YTM (fixed-rate, dated, non-convertible, price >= 40) + bond_qa
  treats twin merges as explained + tests; re-export; gate; data-only publish. Checkpoint: TAB_FIX_D_state.md.
- U (UI, cockpit-builder): company.js + company_charts.js (localhost only, held): convertible chip + "equity-linked"
  YTW cell, header from all bonds, issuer-curve fallback (coupon at issue vs years) + estimated points hollow/labelled,
  convert-only rating note; ?v= bumps in web/index.html only. Checkpoint: TAB_FIX_U_state.md.

## Log
- 2026-10-19: diagnosis done; lanes D + U spawned.
- 2026-10-19: lane U done (localhost, held): company.js v32 + company_charts.js v6 — convertible chip / equity-linked YTW / ~estimates, all-bonds header, issuer-curve fallback (est -> coupon at issue), convert-only + no-TV-family rating notes; verified old pack + fixture; see TAB_FIX_U_state.md.
- 2026-10-19 10:25 lane D done (TAB_FIX_D_state.md): twin merge 1,361 lines -> 1,330 notes at 509 cos (+101 TV lines collapsed in the pack), conv flag 1,361 bonds, face_suspect 14, FIRDS 0% coupons fixed 170, slots 15-17 + n_conv/face_all/mat_*_all/n_est (1,309 est. YTMs at 336 rows; solver vs TV median 0.5 bp / p90 2 bp); gate PASS (0 unexplained); 132 tests pass; data PUBLISHED 10:22 (live NBIS 8 lines, n_conv 8). Pack 7.70 -> 8.41 MB.
- 2026-10-19 main: verified. Live pack md5 31d99ba7 (NBIS 8 bonds, n_conv 8, face_all $13.09B). Localhost 8799 v32/v6
  with the real pack: NBIS header "8 bonds (3 priced, all convertible)", coupon curve, 0 console errors; WULF 7.75% 2030
  shows ~7.00% / ~216 bp estimate. UI PUBLISH WAITS FOR OWNER: recipe in TAB_FIX_U_state.md (2-file swap + 2 ?v= lines).
  Open: IBKR ytw_calc yields sit in slot 1 (pre-existing); /bonds/ issuer page + Markets Bonds face still TV-only.
- 2026-10-19 main: UI PUBLISHED on owner's word (selective, under .deploy-hold): web_public company.js v32 (7482425d) + company_charts.js v6 (921c5042) + 2 ?v= lines; wrangler 'Uploaded 3 files'; live NBIS '8 bonds (3 priced, all convertible)', 0 console errors. Rollback: state/snapshots/web_public_index.html.2026-10-19.tabfix + *.2026-10-19.lane-U.
