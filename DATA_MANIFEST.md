# Data manifest — bonds-dashboard

Generated 2026-09-24 by walking `data/` and `web/data/` after an offline rebuild
(`python3 pipeline/build.py --offline`). Re-generate the same way after any pipeline change —
this is a point-in-time snapshot, not a live file.

All data originates from TradingView (bond screener / FINRA-TRACE prints, government benchmark
yields, stock screener) — see `docs/DATA_NOTES.md` and each JSON file's own `meta.sources`.
TradingView data here is for personal research; it is not redistributed raw (see `data/raw`
below, which is gitignored).

## Files tracked in git

| Path | What | Rows | Size | As-of | Producer |
|---|---|---|---|---|---|
| `web/data/actions.json` | S&P/Moody's/Fitch rating-action history (upgrades/downgrades) | 3373 | 780.6KB | 2026-09-23 | pipeline/build.py |
| `web/data/bonds.json` | Full bond-level tape: prices, yields, g-spreads, ratings, risk metrics | 29561 | 12.6MB | 2026-09-23 | pipeline/build.py, pipeline/rating_hist.py, pipeline/serve.py, pipeline/stock_map.py |
| `web/data/by_symbol.json` | Cockpit-symbol-keyed export (bond metrics joined onto stock tickers) | 1929 | 1.1MB | 2026-09-23 | pipeline/build.py |
| `web/data/curve.json` | Treasury/ETF benchmark yield curve + spread calibration constants | - | 13.9KB | 2026-09-23 | pipeline/build.py |
| `web/data/home.json` | Home-tab verdict, credit-tape state/trend, KPIs, curve snapshot | - | 281.1KB | 2026-09-23 | pipeline/build.py, pipeline/history.py |
| `web/data/issuers.json` | Issuer-level rollup: family joins, cockpit symbol map, aggregate risk | 3672 | 6.8MB | 2026-09-23 | pipeline/build.py, pipeline/history.py, pipeline/peer_metrics.py |
| `web/data/peers_ext.json` | Extended peer-comparison metrics per issuer | 1930 | 1.3MB | 2026-09-24 | pipeline/peer_metrics.py |
| `web/data/run_status.json` | Last build's run metadata (as_of, row counts, duration) — freshness indicator | - | 156B | 2026-09-23 | pipeline/build.py |
| `web/data/hist/*.json` | Per-ticker/issuer price+spread history for sparklines (525 files: one per mapped stock symbol + `_index.json` + `_us10y.json`) | 525 | 7.6MB | rolling | pipeline/config.py, pipeline/history.py |
| `data/rating_hist.json` | Per-issuer S&P/Moody's/Fitch rating trail cache (issuer-name keyed) | 3445 | 717.6KB | - | pipeline/build.py, pipeline/rating_hist.py |
| `data/issuer_map.json` | Issuer-name -> cockpit-symbol / family mapping cache | 3101 | 263.7KB | - | pipeline/build.py, pipeline/stock_map.py |
| `data/family_join_review.json` | Manual-review queue: issuer families not yet confidently joined to a stock | 355 | 102.0KB | - | pipeline/build.py |
| `data/stock_map.json` | Ticker -> issuer-family mapping cache | 1140 | 71.4KB | - | pipeline/build.py, pipeline/stock_map.py |
| `data/family_overrides.json` | Hand-maintained issuer-family override table (manual input, not generated) | 130 | 3.0KB | - | manual input, read by `pipeline/build.py` |

`web/data/hist/` is tracked in full (8.35MB, under the 15MB threshold this repo uses for that
folder) rather than ignored — see `.gitignore`.

## Files NOT tracked in git (gitignored; re-derivable)

| Path | What | Rows | Size | As-of | Producer |
|---|---|---|---|---|---|
| `data/raw/finra_*.json` | Rolling last-3 daily FINRA/TRACE bond-scanner pulls from TradingView (kept so `--offline` can rebuild without re-fetching) | 3 files | 100.7MB | 2026-09-23 | `pipeline/build.py` (fetch step), `pipeline/tv_bonds.py` (scanner client) |
| `data/history/bonds_daily.jsonl` | Appended daily per-bond snapshot (one line/session), used to compute 1W/1M deltas | 77,722 lines | 8.3MB | rolling | `pipeline/build.py` (`accrue_history`) |
| `data/history/issuers_daily.jsonl` | Appended daily per-issuer snapshot | 9,919 lines | 1.1MB | rolling | `pipeline/build.py` (`accrue_history`) |

To reproduce these locally: run `./run_all.sh` once (needs TradingView Desktop reachable per
`docs/IBKR_PROBE.md`/`docs/SOURCES_ASSESSMENT.md`), then `data/raw` and `data/history` will
populate and every command in the README works from there.

## Size discipline

No tracked file exceeds 25MB (largest is `web/data/bonds.json` at 12.6MB). Total tracked data +
code is ~35MB. `data/raw` (100.7MB) and `data/history` (9.4MB, growing) are excluded per the
owner's no-raw-panels-in-git rule (TradingView licensing + repo bloat) and are one `./run_all.sh`
away from being rebuilt.
