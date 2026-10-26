# Lane SOV_D: who-owns-whom multi-horizon changes (pipeline only), 2026-10-26
Nothing committed. Nothing under web/ touched except regenerating web/data/sovereign/bilateral.json.

## What changed
- pipeline/sovereign/bilateral.py: HORIZONS = {12m:1, 3y:3, 5y:5, 10y:10, 20y:20}.
  - Every edge gains `hist` {h: [period, $bn]}. TIC takes Table 3 first, then mfhhis01 (`tic_history`). PIP and IDS merge the daily pull with the history pull. The history pulls never change the latest-year choice.
  - Rows gain `share_pct` and `hist` {h: [period, $bn, share|null]}. A pair keeps a horizon only when every instrument part has it, with the amounts summed. `IssuerDebt`: USA = FiscalData total public debt at the month end (last value on or before it, gap of 7 days or less); others = debt.json debt_usd_bn[year].
  - meta.horizons; meta.coverage.horizon_periods and horizon_pairs (count of pairs per source and horizon).
  - Notes: one line for each horizon that has no data, plus sentences on horizons, the pair rule and shares. The docstring and SOURCES are updated.
  - Fetches: the daily pulls are unchanged. New: PIP history 2005-2022 for both URL shapes (`imf_pip_core_{holders,issuers}_hist`), IDS YR2004;2005;2014;2015;2019;2020;2021;2022 for both shapes (`wb_ids_bilateral_{debtors,china}_hist`, paged: the debtors query returns 58k rows, 3 pages cached as `_p2`/`_p3`). All use a 30-day TTL. tic_mfhhis01 uses holders' URL and cache name with a 7-day TTL. fd_debt_to_penny_hist uses holders' cache with a 7-day TTL, so it is not pulled again.
  - **Added beyond the brief:** `fd_debt_to_penny_pre2012`, one FiscalData request for 2004-01 to 2011-11 (30-day TTL). Without it the USA share at 20y would be null, because the penny file starts in 2011-12.
- tests/test_sovereign_holders.py: the existing TIC, PIP and IDS edge tests now check hist entries. New TestBilateralHorizons (5 tests) covers the history-years constant, the pair-sum rule, the USA share (3-row penny), the non-US share (small debt dict) and build meta. It also checks that the build still works without the history sources and only drops those horizons.
- New fixtures in tests/fixtures/sovereign: tic_mfhhis01_2006_excerpt.txt, holders_pip_hist.xml, holders_ids_hist.json.

## Tests
- `python3 -m pytest -q tests/test_sovereign_{holders,debt,curves,fixture}.py`: 52 passed (holders 22).
- `python3 -m unittest discover -s tests -p "test_sovereign_*.py"`: OK.
- The brief's `python3 -m unittest tests.test_sovereign_holders` fails before any test loads. A `tests` package in user site-packages shadows the repo's tests/ folder, which has no `__init__.py`. This was already the case and is not caused by this change.

## Real run (online once; the 8 history requests are now cached; an `--offline` rebuild gives the same file)
- JPN→USA hist: 12m 2025-08 1183.9 · 3y 2023-08 1115.51 · 5y 2021-08 1319.73 · 10y 2016-08 1144.0 · 20y 2006-08 623.5
- JPN→USA row share_pct 2.66 (now) · 20y [2006-08, 623.5, 7.32]
- CHN→USA 10y [2016-08, 1185.1]. The brief expected about 1,150; the TIC history file's revised value is 1,185.1.
- JPN→FRA (PIP): 3y [2022-12, 175.13] · 5y [2020-12, 263.33] · 10y [2015-12, 193.17]
- CHN→PAK (IDS) 5y [2019-12, 20.32]
- Pairs with each horizon (12m/3y/5y/10y/20y): TIC 60/60/60/40/24 · PIP 993/970/980/961/912 · IDS 240/234/234/213/203
- bilateral.json: 532,756 → 1,021,253 bytes.

## Open
- SLT Table 3 in the cache starts 2020-01, not 2011-12. So TIC 10y and 20y come from mfhhis01, which lists about 33 holders separately; Cayman and smaller holders have no 10y/20y.
- 10 list rows have share_pct above 100: Luxembourg, Hong Kong and Liberia as issuers. The spec divides all debt securities by government debt; the notes say so. The UI may want to show these as n/m.
- Row hist periods for mixed securities + loans pairs take the latest part's period, the same rule as `period`.
