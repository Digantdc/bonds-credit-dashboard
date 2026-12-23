# Bonds & Credit dashboard

Every US corporate issuer's bonds (TRACE prints via TradingView) read next to its stock: prices, yields,
g-spreads, three-agency ratings, S&P rating actions, distressed debt and a market-implied rating.

- Serve: launchd `com.digant.bondsdashboard.web` → http://localhost:8802 (pipeline/serve.py, port 8802)
- Public: https://markets.digantdc.com/bonds/ — published by `sp500-dashboard/build_public.sh` step 5 + `deploy_public.sh`
  (refreshes on the cockpit's publish schedule, not on this project's daily job)
- Refresh: `./run_all.sh` (scanner pull + build ≈ 15 s, then the websocket history seed in the foreground, ≈ 10 min);
  launchd `com.digant.bondsdashboard.daily` runs it Tue–Sat 09:30 SGT (previous US session, 4h-delayed prints).
- Rebuild without fetching: `python3 pipeline/build.py --offline`
- Refresh prices from the quote feed only: `python3 pipeline/eu_quotes.py` (European, ≈ 1 min) or `pipeline/us_quotes.py` (US bonds IBKR does not quote, ≈ 30 s), then the offline rebuild; `--status` shows what is stored
- Refresh rating trails (S&P/Moody's/Fitch from the bond pages): `python3 pipeline/rating_hist.py` (runs inside run_all.sh)
- Map more issuer families to stocks: `python3 pipeline/stock_map.py --min-out 2e8`
- Seed/refresh history for specific names: `python3 pipeline/history.py --tickers ORCL,INTC --top 0 --no-boards`

Layout: `pipeline/` (config, tv_bonds scanner client, build engine, history, stock_map, serve), `web/`
(index.html, app.js, charts.js, styles.css, data/*.json, data/hist/*.json), `data/raw` (last 3 pulls),
`data/history` (daily snapshots for 1W/1M deltas), `state/checkpoint.json`, `logs/`, `docs/` (UI_SPEC,
DATA_NOTES).

## What's on the site

Seven tabs served from `web/index.html`: Home (credit-tape verdict + KPIs), Issuer (bond-level detail,
peer comps, rating trail, "reading a rating" guide), Ratings (S&P/Moody's/Fitch action feed), Universe
(family-level screener), Bonds (full tape), Curve (Treasury/ETF benchmark + calibration), About. It is
one section of `markets.digantdc.com` — reached from the header switcher shared with the Trading
Cockpit and Nation Tracker sites.

## Architecture

```
pipeline/
  config.py        paths + shared constants (RAW/HIST/WEBDATA/WEBHIST/STATE/LOGS)
  tv_bonds.py       TradingView bond-scanner + government-yield client
  build.py          main engine: fetch -> risk metrics -> family join -> history accrual -> web/data/*.json
  rating_hist.py    S&P/Moody's/Fitch rating-trail scrape, cached to data/rating_hist.json
  stock_map.py      issuer-family -> stock-ticker mapping
  peer_metrics.py   extended peer-comparison metrics -> web/data/peers_ext.json
  history.py        per-ticker websocket price/spread history -> web/data/hist/*.json
  serve.py          threaded static file server (ThreadingHTTPServer)
web/                index.html, app.js, charts.js, guide.js, styles.css, data/ (served JSON)
data/               raw pulls (gitignored), history snapshots (gitignored), small derived caches (tracked)
state/, logs/       checkpoints and run logs (gitignored)
docs/               UI_SPEC, DATA_NOTES, COVERAGE_GAP, SOURCES_ASSESSMENT, IBKR_PROBE, ANALYTICS_ROADMAP
```

## Replicate in steps

1. Python 3.13. `python3 -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt` (websockets, certifi — everything else is stdlib)
3. A reachable TradingView session is required for the scanner/websocket pulls (this project has no
   IBKR dependency). First run must fetch: `./run_all.sh` (scanner pull + build, ≈15s, then the
   websocket history seed for boards + top issuers, run in the foreground: launchd kills a detached one).
4. Subsequent rebuilds without re-fetching: `python3 pipeline/build.py --offline`.
5. Optional refreshes: `python3 pipeline/rating_hist.py` (rating trails), `python3 pipeline/stock_map.py
   --min-out 2e8` (map more issuer families to stocks), `python3 pipeline/history.py --tickers
   ORCL,INTC --top 0 --no-boards` (seed history for specific names).
6. Serve: `python3 pipeline/serve.py` (or the equivalent of the owner's launchd job below) ->
   `http://localhost:8802`.
7. Schedule (owner's setup, generic form): one daily OS-scheduler job runs `run_all.sh` on a
   weekday cadence shortly after the prior session's prints settle; a separate always-on job keeps
   `serve.py` running and restarts it if it dies.

## Data sources & licensing

TradingView only: bond screener (FINRA/TRACE prints, 4h-delayed), government benchmark yields, and
the US stock screener (for issuer equity/mapping). This data is used for personal research; it is not
redistributed in raw form — see `.gitignore` (`data/raw/`, `data/history/`) and `DATA_MANIFEST.md`.
Every served JSON file carries its own `meta.sources` with name/URL/retrieval date.

## Data manifest

See `DATA_MANIFEST.md` for every data file the pipeline needs or produces (path, what it is, size,
as-of, producer).

## Status & known gaps

- v1 built 2026-09-22; as of the 2026-09-23 data: 29,561 bonds, 3,672 issuer families, 8,032 S&P/
  Moody's/Fitch actions (see `PROJECT_STATE.md` for session-by-session history).
- Source is TradingView only — no IBKR (Gateway is down and not required here), no FINRA site, no
  agency portals.
- Coverage is a market-cap story, not a bug: most cockpit companies are too small to have public
  debt. A real, fixable gap remains — roughly $1.6T of already-identified US corporate debt sits
  unjoined to a cockpit ticker on a join-logic issue, and a similar-sized slice of European debt is a
  venue-list edit away. Full breakdown: `docs/COVERAGE_GAP.md`.
- `data/family_join_review.json` carries the current manual-review queue (355 issuer families not yet
  confidently joined to a stock).
