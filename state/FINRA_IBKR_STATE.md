# FINRA_IBKR_STATE — US corporate bond prices from IBKR (replaces the TradingView FINRA pull)

Owner choice 2026-11-19: "Try IBKR bonds". TradingView's bond screener is on its top plan since then (bond/scan answers
the same 10 teaser rows for any range), so `build.py` had been rebuilding from the last good raw
`data/raw/finra_2026-11-11.json` (12,464 bonds) with run_status `warn`.

## What was built (2026-11-19)
- `pipeline/finra_ibkr.py` — modes `resolve` (ISIN -> conId cache `state/finra_ibkr/conids.json`, incremental,
  "no definition" re-checked after 30 days), `quote` (streaming reqMktData, snapshot=False, rolling window <= 80 lines,
  10 new lines/s, a line closes when bid+ask+both yields arrived or after 7 s; US bond hours only, Mon-Fri 08:00-17:00 ET),
  `backfill` (HMDS daily BID bars, 1 W, for bonds without a bid; the bar dated the target session, never the last bar),
  `nightly` (all three on one connection), `compose` (offline dry run), `status`. Output
  `data/raw_ibkr/finra_quotes_<US session>.json` (`quotes`, `bars`, `summary`). clientId 46 (47/48 on 326).
  Guards: options.lock / options processes, +/-20 min of 23:35 / 03:45 / 04:30 / 05:30 (and 12:00) SGT, gateway_watch,
  Gateway RSS, 6 h after a guard trip (shared `ibkr_bonds.GatewayGuard`, exit 3); refused = exit 4.
- `pipeline/build.py` (anchored edits, snapshot `state/snapshots/build.py.2026-11-19_pre_finra_ibkr`):
  `compose_from_ibkr` runs when `pull_shortfall` rejects the TradingView pull: newest quotes file with session >= the
  last good raw's -> `finra_ibkr.compose_raw` -> stocks / Treasury / ETFs / curves / FX pulled fresh (`fetch_side`, the
  old in-line code) -> `data/raw/finra_<session>.json` with `"source": "ibkr"` + `tv_ref` -> pull_degraded.json
  (`source: ibkr`, summary; `since` now keeps the first degraded day). Shortfall reference = `tv_ref_count` (TradingView's
  own count, never a composed raw); `last_good_raw(before=, tv_only=)`; `prune_raws` keeps the newest 3 + the newest
  TradingView raw (the static base). Not composed when < 30 % of rows got a price (`MIN_PRICED_FRAC`) or a TradingView
  raw of the same session exists. bonds.json gains `px_src` (tv | ibkr_mid | ibkr_bid | ibkr_bar) and `px_date`; carried
  rows (`px_fresh` False) are not written into data/history/bonds_daily.jsonl as the new session.
- Composition per row: close = mid (both sides, spread <= 10 %) else bid else the session BID bar (one-sided prices
  > 20 % from the previous close are rejected); ytw = IBKR yield (bid/ask mid on the price basis), else computed
  (bond_yield.ytm, T+1) with the call rule below; ytm = computed from the price; current yield, years recomputed;
  g-spread / z-spread / durations cleared -> build recomputes g-spread from today's Treasury curve and durations from the
  cash flows; z-spread stays null for re-priced rows; volume null (IBKR has no TRACE volume); 1-day change only vs a
  close of the same basis (mid/mid, bid/bid) <= 4 days older. Unpriced rows keep last price, yields, date (age shows).
  European rows (same capped endpoint) are carried stale.
- IBKR yields are YIELD TO WORST (measured 11-19 on 11 bonds, YIELD_BID bar vs our calc on the same bid): non-callables
  match YTM to 1-3 bp; binding calls match YTW (Tenet 6.75% 2031 IB 6.057 vs YTM 6.489; OXY 8.875% 2030 5.589 vs 5.986).
  Without an IBKR yield, callables use an implied par-call date backed out of TradingView's 11-11 yield to call
  (`implied_call_date`; within 2 bp of IBKR on single-call bonds, 85 bp low on GEO's stepped premium calls); a callable
  priced <= 100 yields to maturity; above par with no call date -> ytw null.
- `pipeline/finra_ibkr_job.sh` + `pipeline/launchd/com.digant.bonds.finra_ibkr.plist.in` (`finra_ibkr_job.sh install`
  renders + bootstraps it; INSTALLED + LOADED 11-19): Tue-Sat 02:40 SGT, STOP_AT 03:20, CAP 600, refusals retried 3x
  8 min apart before 03:00. Log `logs/finra_ibkr_<SGT date>.log`.
- Tests: `tests/test_finra_ibkr.py` (25 new); whole suite 224 pass (`python3 -m pytest -q tests/`).

## Validation 2026-11-19 (09:00-09:35 SGT, outside US hours)
- resolve: 12,439 looked up (25 matured skipped) in 643 s at 19.4/s, 8 in flight, 0 errors: 12,091 ok = 97.0 % of
  12,464 (348 no definition, mostly agency paper).
- backfill --cap 40 (session 11-18): 39 priced, 1 no bar, 92 s = 0.43 bonds/s, latency median 13.2 s / p90 39 s at 8 in
  flight. 11-11 had no bars at all (Veterans Day: bond market shut).
- quote smoke (3 lines, off hours): subscriptions accepted (mdType 1, no errors), no ticks, smoke stop fired as designed.
- Sandbox build (online path, MIN_PRICED_FRAC forced to 0, scratch copy): raw composed, run_status warn
  "FINRA via IBKR quotes: 39 of 12,464 priced ...", finra_source ibkr, as_of 11-18; the 39 re-priced bonds sit
  -1.8 % .. +0.05 % from 11-11 (bid basis vs TradingView's last trade, a week apart), ytw 4.97-8.29 %, g-spreads
  18-321 bp recomputed, durations rebuilt. The real 09:30 build sees the same 39-bar file and does NOT use it (< 30 %).

## What the Fri 2026-11-20 02:40 SGT run (= Thu 11-19 13:40 ET) must show
1. `logs/finra_ibkr_2026-11-20.log`: preflight passes; resolve ~0 new; `quote: session 2026-11-19, ~12,090 bonds`;
   `quote done` with summary quoted >> 3,740 (30 %), errors {} (no 354 / 10089 / 10197 = entitlement or competing
   session); finished well before 03:20; then backfill of some hundred bonds; `finra_ibkr.py status` at the end.
2. The 09:30 SGT bonds run (`logs/run_2026-11-20.log`): `WARN FINRA via IBKR quotes: N of 12,464 priced for 2026-11-19`
   and `raw -> finra_2026-11-19.json`; `web/data/run_status.json` as_of 2026-11-19, finra_source ibkr.
3. Spot-check: `python3 pipeline/finra_ibkr.py compose` summary (big_moves, rejected_by, yield_disagree small);
   two-sided share; IBKR ytw vs computed ytm on non-callables.
If the quote pass got nothing: read the smoke-stop reason (holiday, entitlement, competing live session) in the log.

## Open items
- Home "movers" need TRACE volume (vol >= 5M): empty while FINRA comes from IBKR; issuer chg weighting falls back to
  outstanding. Option: weight by the last TradingView volume as a liquidity proxy (owner call).
- Universe frozen at the 11-11 TradingView list: new issues never enter, ratings / static fields not refreshed by this
  layer (rating_hist.py still refreshes trails). ibkr_bonds.py family crawl could add new FINRA-eligible issues.
- z-spread null for re-priced bonds; bid-only and bar rows sit ~half a spread below mid (higher yields).
- Quote rate 10/s (~20 min for 12k). Raise only if tonight shows the rate, not the 80-line cap, binds.
- No US holiday calendar: a holiday run stops at the smoke test; the build keeps the previous composed raw.
- Gateway RSS was 2.7 GB at 09:30 (start guard 3 GB): a refusal for RSS is possible on busy nights.
- UI does not show px_src / px_date yet (columns ship in bonds.json); European leg is still the 11-11 snapshot.

## Run by hand
`python3 pipeline/finra_ibkr.py status` · `... resolve` · `... quote --stop-at HH:MM` (US hours) ·
`... backfill --cap 600 [--session YYYY-MM-DD] [--yields]` · `... compose [--out file]` · `bash pipeline/finra_ibkr_job.sh`
