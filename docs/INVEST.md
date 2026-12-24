# Invest tab: choosing bonds country by country

`#tab=invest[&c=US][&v=cmp|gov|corp|when|buy]` (no `c` = World). Built and published 2026-12-23. **Two versions since 2026-12-24:** localhost shows everything; the public
site leaves out every figure made from the ICE BofA indices (see Publishing).

Answers, for 22 government markets and 39 countries of company issuers: what each maturity and rating pays, how long the money
is out (Macaulay), how far the price can move (modified, convexity, DV01), what holders actually earned, whether today's entry
looks like past good entries, and what can be bought (funds, Treasury and SGS issues). It describes; it never recommends.

## Files

| Step | File | Writes |
|---|---|---|
| Series | `pipeline/invest/series.py` | `data/invest/{gov,fx,credit,macro}.parquet` (git-ignored; `--seed` rebuilds full history) |
| Maths | `maths.py` | prices, durations, 12-month payoff, cushion; `web/invest.js` repeats three of them and a test compares the two |
| Governments | `gov.py` | clean yields, monthly returns of each maturity rebuilt from the curve |
| Entry tests | `signals.py` | the five government signals and their record |
| Credit | `credit.py` | promised against kept, spread buckets, credit signals: all from ICE BofA indices, so all go to `_local.json` |
| Company bonds | `corp.py` | `web/data/invest/corp_US.json`, `corp_rest.json` (all other countries), rating x maturity medians |
| Issues and funds | `issues.py`, `data/invest/funds.json` | Treasury and SGS lists, sovereign ratings, fund facts. `funds.json` is kept by hand |
| Assembly | `build.py` | `web/data/invest/world.json` (everything except the bond lists) and `_local.json` (localhost only) |
| Page | `web/invest.js`, `web/invest.css` | hooked into `web/app.js` (TABS, RENDER, `renderInvest`) and `web/index.html` |

Run: `cd pipeline && python3 -m invest.series && python3 -W ignore -m invest.build` (about 35 s; `--offline` reuses the stores).
Daily: a never-fatal stage of `run_all.sh`, before the publish step. Tests: `python3 -m pytest -q tests/test_invest.py`.

## Sources

Yields, exchange rates, inflation, policy rates, ICE BofA indices (FRED feed), company bonds, fund facts: TradingView. Treasury list and
auctions: FiscalData (US Treasury). SGS list, T-bill auctions: MAS. Sovereign ratings: Wikipedia's list, refreshed weekly, because the
agencies' own pages refuse automated reads. Public debt: IMF, already in the Sovereign tab.

## How the main numbers are made

- **What it paid**: each month-end buy the par bond at that day's yield, reprice it a month later one month down the curve, repeat.
  Against real Treasury ETFs the monthly correlation is 0.955 to 0.979 (tested above 0.97 from 2016-07).
- **Hedged yield** = local yield - local 1-year + your 1-year. **Cushion** = rise in yield that takes the 12-month return to zero.
- **Kept** = index return minus government bonds of the same duration over the same months. Average spread minus kept = what defaults,
  rating cuts and price moves took.
- **Spreads use the bond's own price date.** A price more than 5 days old is compared with that day's curve and tagged "old price".
  European listings are priced daily by `pipeline/eu_quotes.py` since 2026-12-23 (they had stopped on 2026-11-11).
- **vs peers** = spread minus the median of bonds in the same currency, rating notch and maturity range (10+ bonds, 5+ issuers).

## Entry tests

Next-12-month return of the 10-year over cash, 22 markets, monthly from 1980, country fixed effects, 12-lag errors. A test is used only if
it has t >= 2 and the right sign before and after 2010. Read on 2026-12-23:

| Signal | t | before 2010 | after | right in | Used |
|---|---|---|---|---|---|
| Pays over cash (carry + roll) | 5.5 | 3.8 | 3.2 | 18 of 22 | yes, at 1 point |
| Pays over inflation (real yield) | 3.4 | 2.4 | 2.8 | 21 of 22 | yes, at 1 point |
| Room for error (cushion / normal year) | 2.8 | 2.1 | 2.9 | 20 of 22 | yes, at 1.0 |
| Yield high against its own 10 years | -0.7 | 2.6 | -1.3 | 7 of 20 | no |
| Yields already falling | 0.8 | -1.1 | 1.8 | 16 of 22 | no |

Score = how many of the three pass. Next-year return over cash: 0 of 3 -0.1 (won 49%), 1 of 3 +1.0 (59%), 2 of 3 +3.8 (69%), 3 of 3 +5.6 (78%);
worst years -26, -36, -24, -21. **Caveats:** the 1-point cut-offs were set before the score was read but after the single signals were known, so
the score is not an independent test. Monthly entries overlap. Since 2010 only 107 entries scored 3. Entries in 2021-22 lost at every score.

Credit signals are tested the same way on the ICE BofA indices; the results show on localhost only.

## Limits

- UK and German histories start in 2014-16 for some maturities; the US 20-year in 2020. "Record from" shows it.
- Local-currency company bonds of Japan, China, Korea, India, Singapore, Hong Kong and Taiwan are not in the feed: those pages show their US$ and euro bonds.
- Payoff history by rating exists for US$ indices only, and shows on localhost only. It covers all maturities, while the rows show 3 to 7 years.
- Treasury and SGS yields and prices are read off the curve, not quotes. Other countries have no single-issue list.
- SGX fund returns are left out: the feed misses payouts for some funds.
- Singapore's gross debt is mostly invested, not spent (mof.gov.sg, "Our assets and liabilities"), so 166% of GDP overstates its burden.

## Publishing

On the public site since 2026-12-23. The switch is `const PUBLIC_ON` in `web/invest.js`: set it to false, bump `?v=` in `web/index.html` and
deploy to take the tab down everywhere but localhost.
`sp500-dashboard/build_public.sh` leaves `data/invest/` out of the public copy while the switch is off, and includes it when on.
**ICE BofA indices are licensed for internal use only**, so nothing worked out from them is published (owner decision, 2026-12-24). `build.py`
writes it all to `_local.json`: spreads, returns, promised against kept, spread buckets, credit signals, four watch rows and the two spread
lines. The builder never copies that file and the page asks for it on localhost only. Without it the public page drops those cards and
quotes the medians of the bonds listed here instead. To see the public version locally, rename `_local.json` and reload. A new figure
from a `BAML*` series belongs in `_local.json`; `test_ice_figures_stay_out_of_every_shared_file` checks it.
Keep the number of generated files small: the public site is at its file limit, and each extra file pushes a company page off it.
The generated files are git-ignored here because this repository is public.
