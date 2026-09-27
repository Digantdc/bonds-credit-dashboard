# Cockpit "Bonds" face — data contract (2026-09-23)

The bonds pipeline writes `web/data/by_symbol.json` and a copy to
`sp500-dashboard/web/data/bonds_by_symbol.json` on every build (pipeline/build.py `export_cockpit`).
The cockpit's Markets tab reads the copy for its Bonds face and bonds sector leaderboard; the public build
rsyncs it with the rest of web/.

```
{ "meta": {tab, generated, as_of, sources, notes},
  "cols": [...],
  "rows": { "<cockpit symbol>": { t, mkt, n, out, official_l, implied_l, gap, gs_w, gs_10y, ytw_w, px_w, px_min,
                                   chg_v, n_dist, out_dist, down_90, up_90, junk_dist, split, n_actions,
                                   last_date, last_agency, last_from, last_to, sector, market, fams,
                                   dur_w, mac_w, dts_w, cvx_w, dv01_usd, px_rates_w, px_credit_w } },
  "sectors": [ { market ("All" | cockpit market name), sector (cockpit axis), n, out, wt_px, med_gs, wt_gs,
                 wt_dur, wt_dts, wt_cvx, med_gap, pct_harsher, pct_ig, dist_share, down_90, up_90,
                 widest [t, gs_w, official_l], tightest [t, gs_w, official_l], top [[t, out, gs_w, official_l] ×5],
                 total (true only on the pinned "All sectors" row, one per market and one for "All") } ] }
```

| field | meaning |
|---|---|
| t | Bonds & Credit family key — the issuer page is `<bonds site>/#issuer=<t>` (local http://localhost:8802/, public /bonds/) |
| mkt | US (FINRA prints) · EU (European venues) · US+EU |
| n, out | bonds in the family, outstanding face in USD |
| official_l / implied_l / gap | harshest agency rating · market-implied notch · official − implied (▼2 = market two notches harsher) |
| gs_w, gs_10y, ytw_w | outstanding-weighted g-spread (bp), spread of the ~10y bond, weighted yield-to-worst (%) |
| px_w, px_min, chg_v | weighted price, lowest bond price (% of par), 1-day family move (%) |
| n_dist, out_dist | bonds at ≥1,000 bp or ≥10% YTW, and their face (USD) |
| down_90, up_90, last_* | agency actions in 90 days; latest action (date, agency snp/moodys/fitch, from → to) |
| junk_dist | notches above BB+ (1 = BBB-, 0 = BB+, negative = deeper junk); split = agencies straddle the IG line |
| sector, market | the cockpit's own axis (from rotation.json), so the face agrees with Fundamentals |
| fams | families sharing this stock (row = the largest by debt) |
| dur_w, mac_w, cvx_w | outstanding-weighted modified duration, Macaulay duration (years) and convexity (years²) of the unsecured priced bonds |
| dts_w | weighted duration × g-spread — credit-spread risk; equal DTS = equal loss on a proportional spread widening |
| dv01_usd | USD change in the family's debt value per 1 bp parallel yield move (Σ face × DV01) |
| px_rates_w, px_credit_w | rates and credit parts of the weighted price: 100 + px_rates_w + px_credit_w = weighted price of the bonds with a yield (2026-09-23; optional for the cockpit renderer, as are the four above) |

Sector rows: `wt_*` are outstanding-weighted (`wt_dur`, `wt_dts`, `wt_cvx` over the families' dur_w/dts_w/cvx_w, added
2026-09-23 and optional for the renderer), `med_*` medians across families, `pct_harsher` = % of families
with gap ≥ 2, `pct_ig` = % of rated families investment grade, `dist_share` = distressed face / total face (%),
`widest`/`tightest` = families ≥ $1B debt with the widest / tightest weighted spread, `top` = biggest debt stacks.
The `total` row per market (sector "All sectors") is the same aggregation re-run over every priced family in
the market — a re-cut, never a sum or mean of the sector rows; the cockpit pins it under the sortable rows.

## Company pack (2026-09-25) — `web/data/company_bonds.json` + `web/data/bonds_hist/`

Written by `pipeline/export_company_pack.py` (last step of `run_all.sh`, so it refreshes with the
cockpit copy twice a day). It reads only the already-built bonds `web/data/*.json` and `hist/`, never
TradingView. Read by the cockpit's Company view (`web/company.js`).

* `company_bonds.json` — `{meta, curve, rows}`. `rows` is keyed by COCKPIT symbol with the same
  largest-corporate-family mapping as `bonds_by_symbol.json` (1,929 rows). Per row: identity
  (`fam name industry country ccys kind mkt n mat_min mat_max n_subs subs siblings bench bench_desc
  main_ccy`), ratings (`snp snp_l moodys moodys_l fitch fitch_l official official_l agency implied
  implied_l gap n_gs junk_dist split worst best`), weighted credit (`out dv01_usd gs_w gs_10y dts_w
  px_w px_rates_w px_credit_w dur_w ytw_w`), history (`snp_hist moodys_hist fitch_hist` as
  `[[date, code]]`, `last_by`, `actions` newest-first, capped at 12, `n_actions down_90 up_90`), the
  family's priced corporate bonds (`bonds` = `[years, ytw, secured, distressed, price, ccy, sym, desc, gs, dur,
  out, official, implied]` — positions 0-6 feed the issuer curve and never move; `desc` is the coupon and
  maturity (`0.8% 15-AUG-2027`), `gs` the g-spread in bp, `out` face in USD, ratings as codes;
  the 80 largest by face when there are more) and `hist` (1 when a `bonds_hist/<symbol>.json` exists).
  `curve` carries `treasury`, `curves`, `buckets`, `bucket_mid`, `ccy_gov` and the rating × bucket
  calibration medians (`calibration`, `calibration_eu`) the issuer-curve "rated peers" line needs.
  Rating codes are 10 per notch (750 = AAA, 660 = BBB-, 500 = NR).
* `bonds_hist/<symbol>.json` — copies of `hist/<t>.json` for every ticker that maps to a cockpit
  symbol (383 today), plus `_us10y.json` and `_index.json {tickers}`. Same shape as the bonds site's
  own history files: `{t, as_of, bond{sym, desc, price, ytw}, stock{sym, close}}`, 300 daily bars.
