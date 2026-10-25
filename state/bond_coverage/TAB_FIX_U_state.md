# TAB_FIX_U_state — lane U (UI) of the "NBIS Bonds tab is empty" fix (2026-10-19)

Scope: sp500-dashboard/web/company.js + web/company_charts.js (+ ?v= bumps in web/index.html). Localhost only
(.deploy-hold in place). Contract: TAB_FIX_STATE.md (slots 15 conv, 16 est YTM %, 17 est g-spread bp; row n_conv,
face_all, mat_min_all, mat_max_all, n_est).

## Snapshots (rollback = copy back)
- sp500-dashboard/state/snapshots/company.js.2026-10-19.lane-U        (md5 02199fcc623de4cf2814b7014f2d95f8)
- sp500-dashboard/state/snapshots/company_charts.js.2026-10-19.lane-U (md5 691787890ccab1b156be3d01e99c0150)
- sp500-dashboard/state/snapshots/index.html.2026-10-19.lane-U        (md5 98aa0a093372e923256740e22ce50960)

## Steps
- [x] 0 read contract, located functions, snapshots taken; live pack has NO slot 15 yet (fixture needed)
- [x] 1 bond list: convertible chip, 'equity-linked' YTW, ~estimate YTW / G-spread
- [x] 2 header sentence from all bonds (n_all, face_all, mat_*_all, n_conv); old text when absent
- [x] 3 issuer curve fallback: estimates hollow -> coupon at issue vs years -> empty
- [x] 4 rating notes: convert-only / no TradingView family; Credit card consistent
- [x] 5 ?v= bumps company.js 31->32, company_charts.js 5->6
- [x] 6 browser verify NBIS / 600030.SS / 8750.T / F (+600958.SS, DNB.OL, AAPL), console 0 errors, 375 px no page scroll

## Edits applied (anchored, md5-checked, atomic; patch scripts in the lane-U scratchpad)
- (first pass md5s below were superseded by follow-up anchored edits; FINAL: company.js 7482425d188e850862049bd01ce3f20e,
  company_charts.js 921c50428ca522d9dc88b64ddc9aeb17, index.html 3518e0bc3cc964a1b034de1f33c357a6)
- web/company_charts.js -> md5 6e9e11fe242e9226f6457331a484fdb1: curveMode() + drawIssuerCurve fallback (ytw/est/coupon/none),
  ratingHistory d.empty, CVC.curveMode exported
- web/company.js -> md5 90f189c7669e6a42e017c790e0167b99: cvAllConv, cvBondParts junk/mkt/debt, CV_BOND_TIP, bond list
  chip + YTW/G-spread cells + heading, cvCurveHead, bench convertible note, rating-history empty text
- web/index.html -> md5 3518e0bc3cc964a1b034de1f33c357a6: company_charts.js ?v=6, company.js ?v=32
- follow-ups: entity face dropped beside face_all; curveMode prefers coupon when estimates cover < half the coupon-able
  bonds; fallback x-axis 10y floor with curve cut to fit; no-own-currency curve (CNY/INR/JPY) no longer mislabels
  Treasuries as the local curve (ytw: Treasuries (USD) + note; fallback: no line); IBKR-only priced reason note;
  bond-vs-stock empty text shortened (overflowed at 375 px).

## Verification (2026-10-19, localhost:8799, live pack = old (no slot 15) + fixture rows via in-page override)
- Fixture: lane-U scratchpad fixture_rows.json (NBIS twin-merged 8 conv, 600030.SS, 8750.T, 600958.SS, F, DNB.OL with
  n_conv/face_all/mat_*_all/n_est + slots 15-17), served on a throwaway CORS port, injected into CV.cb.rows. web/data untouched.
- NBIS new pack: chips 'convertible', YTW 'equity-linked', header '8 bonds (3 priced, all convertible) · $13.1B face ·
  maturities 2029-2034', ratings 'Convertible notes are usually unrated...', rating box same, coupon curve violet 8 dots.
- 600030.SS: '82 bonds (none priced)', coupon curve 80 dots, note 'no prices on TradingView or IBKR', no CNY curve note.
- 8750.T: coupon curve 6 dots + Treasury for scale, 'IBKR gives a price but no yield', 7 perpetuals not plotted.
- F: unchanged (ytw curve, ratings, 282 bonds (138 priced) under new pack; old text under old pack).
- Old pack (no fixture): all render, NBIS coupon curve 8 dots, header old text. Console errors: 0. 375 px: doc scrollWidth 375.

## Publish (when owner says publish; web_public company.js/charts == pre-edit snapshots, so a clean 2-file swap)
cp web/company.js web/company_charts.js web_public/; in web_public/index.html ONLY: company_charts.js?v=5 -> ?v=6 and
company.js?v=31 -> ?v=32 (lines ~310/313, non-defer there); never copy web/index.html. Then the selective recipe in
sp500-dashboard/IPO_MONITOR_STATE.md ('Selective publish recipe while .deploy-hold exists', steps 1, 4-6).
