# Data notes — what TradingView serves for bonds (probed 2026-09-22)

## Endpoints (anonymous HTTPS, no login, same transport as the cockpit's tv_source.py)
| Endpoint | What | Size |
|---|---|---|
| `scanner.tradingview.com/bond/scan` | every listed bond: FINRA (US TRACE prints) + European exchanges (SWB, FWB, MUN, DUS, HAM, TRADEGATE, GETTEX, LUXSE, SIX…) | 169,036 rows; FINRA 23,950 (20,760 corporate + 3,190 agency/govt); SWB alone 16,896 corporates |
| `scanner.tradingview.com/bonds/scan` | government benchmark yields (`TVC:US10Y`, `TVC:DE10Y`, `TVC:JP10Y`…) | 1,159 |
| `scanner.tradingview.com/america/scan` | issuer stocks by ticker | — |
| `wss://data.tradingview.com/socket.io/websocket` | daily history; bond PRICE needs the extended symbol `={"symbol":"FINRA:X","metric":"price"}`, the plain symbol streams **yield-to-worst** | ~1y+ per bond |
| `www.tradingview.com/symbols/FINRA-<name>/` | HTML page: `primary_symbol.pro_symbol` (issuer stock), coupon schedule, Moody's/Fitch history (the scanner returns those histories as null anonymously) | one GET per family |

Unknown scanner column names return **null, not an error** — a "valid" probe means non-null on a live bond.

## Bond columns that are populated (FINRA)
name, description, close (price, % of par), change (1D %), change_abs, open/high/low, volume ($ face traded),
current_coupon, coupon_frequency, maturity_date (YYYYMMDD int), issue_date (epoch), years_to_maturity,
days_to_maturity, yield_to_maturity, yield_to_worst, yield_to_call, current_yield, g_spread, z_spread, f_spread
(bp), macaulay_duration, modified_duration, convexity, outstanding_amount ($), isin, cusip, bond_issuer,
sector, industry, country, typespecs (["corporate"] | ["government"]), update_mode (`delayed_streaming_14400`
= 4-hour delay), time (last print epoch), all_time_high/low,
**bond_snp_rating_lt, bond_moodys_rating_lt, bond_fitch_rating_lt** (string codes),
**bond_snp_rating_lt_h** ([{date, rating, outlook}] — S&P only; Moody's/Fitch `_h` come back null).

Null on FINRA: coupon, ytm, issuer, rating, credit_rating, Perf.*, change|1W…, seniority, callable, bid/ask,
amount fields other than outstanding_amount, price_52_week_*.

## Rating code scale (10 per notch)
750 AAA/Aaa · 740 AA+/Aa1 · 730 AA/Aa2 · 720 AA-/Aa3 · 710 A+/A1 · 700 A/A2 · 690 A-/A3 · 680 BBB+/Baa1 ·
670 BBB/Baa2 · **660 BBB-/Baa3 (last IG)** · 650 BB+/Ba1 · 640 BB/Ba2 · 630 BB-/Ba3 · 620 B+/B1 · 610 B/B2 ·
600 B-/B3 · 590 CCC+/Caa1 · 580 CCC/Caa2 · 570 CCC-/Caa3 · 560 CC/Ca · 550 C · 530 D/SD (Braskem, Trinseo at
0.01) · 500 NR / withdrawn.
Anchors: MSFT/AAPL Moody's 750; US agencies (FHLB, FNMA, Farm Credit) 740 = Aa1 after the May-2025 US cut;
Ford Credit 650 = Ba1; Oracle S&P history 670 (2025-09-24) → 660 (2026-07-09).

## Print recency (2026-09-21 session)
0–1 day 11,388 · 2–7 days 7,505 · 8–30 days 5,057 · none 0. Illiquid bonds carry stale spreads: the engine
only trusts unsecured corporate bonds with −20 ≤ g-spread ≤ 5,000 bp, 1–30y, price ≥ 10 for calibration
and implied ratings, and boards need ≥3 such bonds and ≥$1B debt.

## Rating histories (2026-09-23)
The scanner's `bond_moodys_rating_lt_h` / `bond_fitch_rating_lt_h` are null anonymously, but every bond page
carries all three trails (newest first, rating as a number, outlook mostly null):
`https://www.tradingview.com/symbols/FINRA-<name>/` → `"bond_snp_rating_lt_h":[{"date":…,"rating":660,…}]`.
`pipeline/rating_hist.py` reads one page per issuer (largest unsecured corporate bond), caches
data/rating_hist.json, and re-fetches only issuers whose scanner code moved or whose entry is >30 days old.
The build attaches the issuer trail to every bond and reconstructs actions per agency (`agency` field).
Depth differs by agency (first 500 issuers, 2026-09-23): S&P trails have 2+ entries for ~40% of issuers, Fitch
for ~16%, **Moody's never — TradingView keeps only the current Moody's rating with its effective date**. So
Moody's "history" is "Baa2 since 2021-03-22" until the cache accumulates changes: the fetcher merges each
re-read into the cached trail, so every Moody's move from 2026-09-23 on becomes a dated action.

## Known artefacts
- Issue-level ratings: EETC pass-through trusts (airlines) are rated A+ while the airline is BB; flagged
  `secured` and excluded from issuer-level ratings/spreads.
- Short callable bank paper (Nordea 2027s) shows g-spreads ~180 bp against a 4.77% YTW — TradingView's
  spread for callables is unreliable; the ≥3-bond gate and the listed-only default keep it off the verdict.
- Negative g-spreads (Electronic Arts −150 bp) = bonds priced to an M&A tender, not credit.
- FINRA symbol roots are historical (DWDP = DuPont NYSE:DD, DISC = Warner Bros. Discovery) AND reused by
  unrelated issuers (CG = Getty Images + Permian Resources + Carlyle; GE = Baker Hughes + GE Capital +
  Synchrony). The engine keeps under a root only the issuers whose names relate to the root's US stock (or to
  each other) and splits the rest off as ROOT/WORD families; `stock_map.py` maps every issuer with ≥$300M
  debt to its stock through the bond page's `primary_symbol` (cached in data/issuer_map.json).
- Spread cross-check: `spread_check()` recomputes YTW − on-the-run Treasury (linear in tenor) and overrides
  TradingView's g_spread when they differ by >75 bp (3,545 of 23,950 bonds on 2026-09-21; short callable
  bank paper and tender situations).
- HY/IG medians are medians of *bonds*, not index OAS; they run tighter than ICE BofA index levels.

## US prices (since 2026-12-24)
Three sources, best first; `px_src` in bonds.json says which one a bond has.
1. `ibkr_mid`: the middle of IBKR's bid and ask for the session (`pipeline/finra_ibkr.py`, about 95% of the list). Always stays.
2. `last_trade`: TradingView's quote feed (`pipeline/us_quotes.py`, `data/raw_us/quotes.json`, pulled between the two builds of
   run_all.sh, about 660 bonds in half a minute). Used when IBKR has no price for the session and the trade is later than the row's own
   price, or when IBKR has only a bid and the trade is above it and at most 5 days old.
3. `ibkr_bid`, or an older price: kept when neither applies.
- Why a lone bid is not enough: on 55 bonds it sat a median 1.2 points below that day's last trade, an earlier trade 0.4 away. Too low a
  price reads as extra yield. Why it is a floor: Farm Credit 4.125% traded once at 96.6 with a 99.5 bid, a false 9.4% yield.
- How good one trade is: on 8,966 bonds with both, a median 0.08 points from IBKR's price of that day; about 3% are more than 1% away.
- `as_of` stays the IBKR session, so a failed IBKR night still shows. `run_status.json` `us` = counts and `trade_date` (newest trade used);
  the cockpit guardrail flags it once it is more than 3 sessions behind.
- Trades are read about 4 hours late, so the 09:30 SGT run sees New York trades up to about 16:30. A day counts from 17:00 there.
- Matured US bonds are dropped, as the European ones are.
- **IBKR's 0% yields (2026-12-24):** it sends exactly 0 where it has no yield, on both sides of the quote for about 1,000 bonds a session and
  on one side for about 850. `finra_ibkr.y_ok` treats 0 as missing. Waiting longer for a real one brings none (tried 2026-12-24). One real side
  is used alone, never averaged with the 0. With no side left, a plain fixed-rate bond gets our own formula and the rest (floating-rate notes,
  perpetuals) stay blank. Evidence: against the same bond's two-sided quote on the neighbouring day, the lone side misses by a median 1.9 bp and
  our formula by 17.5 bp (290 pairs, mostly bank notes that turn floating before they mature, which the formula cannot see).

## European bonds (2026-09-23)
The cockpit's 12 European markets (1,799 names) are joined to the European venue listings (FWB, SWB, LUXSE,
DUS, MUN, GETTEX, TRADEGATE, HAM, SIX, EURONEXT, LSE, VIE → 101,681 rows, 17,156 distinct corporate ISINs;
one row per ISIN, freshest quote wins; USD bonds already on FINRA skipped; retail-size tranches <$50M skipped)
by ISSUER NAME (pipeline/eu_bonds.py): the issuer's first significant token must equal the company's first
token (or the second when the first is generic: Banco, Groupe …), every unmatched company token must be
generic, partial matches must agree on country, all-generic names (Deutsche Bank) need an exact two-word
prefix. Bond pages of European listings point at other bond venues, not the stock, so no page map is possible.
Result on 2026-09-22: 4,280 bonds of 625 issuers → 465 cockpit companies (EUR 2,899, CHF 613, GBP 322, USD 200,
SEK 99, NOK, AUD, CAD); 38 join existing FINRA families through the shared stock, 427 new families keyed by
the cockpit symbol (SIE.DE, TTE.PA, ABBN.SW). Prices are the exchange's last finished session (no volume), so the
1-day family move is outstanding-weighted; spreads are checked against each currency's government curve
(Bund, Gilt, Swiss, Swedish, Norwegian, Danish, Australian, Canadian); the market-implied rating uses a
separate European calibration table; outstanding is converted to USD at the day's FX for the $ columns.
Covered bonds (Pfandbrief, Boligkreditt, Cédulas …) and any paper rated 3+ notches above the family's typical
unsecured rating are treated as secured: excluded from the official rating and the implied spread.

**Daily prices (since 2026-12-23).** The screener answers anonymous callers with about 10 rows per request, so it cannot refresh
this list; prices stood at 2026-11-11 for six weeks. `pipeline/eu_quotes.py` (first stage of run_all.sh, about a minute) asks
TradingView's quote feed for every bond and stores the answers in `data/raw_eu/quotes.json` (git-ignored). `build.py` lays them
over the carried rows on every build, online or `--offline`; the raw files stay as pulled.
- Only a finished session counts: a price stamped today (Berlin time) can still move, so the close before it and its yields are used.
- A row only moves forward: never to an older quote, to another ISIN, or to a quote without a yield where there was one (unless the
  price moved 20% or more, which is shown).
- `px_date` = day of the price. `gy` = government yield of the bond's currency at its maturity on that day (`pipeline/day_curves.py`:
  the live curve for prices of its own day, else the dated closes in the cockpit's `macro_history.parquet`, at most 7 days earlier).
  `gs` = `ytw` - `gy`; European rows never use the feed's own g-spread.
- Old price = `px_date` before `meta.old_before` (as_of minus 5 days). Tagged on Bonds, Issuer, Decide and Invest; `n_old` in
  issuers.json counts the old ones behind an issuer's spread and implied rating.
- `run_status.json`: `eu_as_of` = the date at least half the bonds reach, `eu` = counts. The cockpit guardrail (`bin/cockpit catchup`)
  flags it once it is more than 3 sessions behind.
- Traps: the feed's plain `yield_to_maturity` lags the price, `metric_ytm` / `metric_ytw` do not. LUXSE "volume" counts one or two
  fixings and SIX / EURONEXT report in their own currency, so volume is not used.
- Not refreshed: the list itself (bonds issued after 2026-11-11 are missing; matured ones are dropped), terms and ratings. The 1W / 1M
  family changes mix November prices until about 2027-01-23 (no page shows them).

## Cockpit join rules and the override file (2026-09-23, docs/COVERAGE_GAP.md fixes 2 and 3)
A family gets its cockpit symbol `ck` (issuers.json; by_symbol.json is one row per `ck`) in this order, later steps
never touching an earlier result:
1. **stock** — the family's listed stock (FINRA prefix → US screener, or the bond page's primary symbol in
   data/issuer_map.json) is a cockpit symbol via tv_symbol_map.
2. **key** — European-venue families are keyed by the cockpit symbol their issuer name matched (SIE.DE, RY.TO).
   The venue matcher (pipeline/eu_bonds.py) tries the 12 European markets with the original token rules first, then
   `NAME_ALIAS`, then the nine other markets (Japan, China, Hong Kong, Australia, Canada, Korea, India, Singapore,
   Taiwan) under the strict rules below — so no European join can move.
3. **root+name** (fix 2) — a FINRA family with no stock whose root (PCG in PCG/ELECTRIC) is a cockpit US ticker AND
   whose issuer name token-matches a US cockpit name to that same ticker. Roots are reused (GE = GE Aerospace, SI =
   Shoulder Innovations, SAIC, CG) and names collide (Georgia, Bell), so either signal alone goes to the review list.
   The country rule is waived here because the root is the second signal (BP Capital Markets America → BP ADR).
4. **name** (fix 3(i)) — a FINRA family with no stock and no root signal whose issuer name + country matches one of the
   21 non-US markets under the strict rules.
5. **override** — data/family_overrides.json `{family key: symbol}` joins, `{family key: null}` blocks; applied to any
   family, so a hand pick always wins. Keys are FINRA roots or `ROOT/WORD` (the WORD tie-break is deterministic since
   2026-09-23) or the venue family's cockpit symbol; a key absent from the run is reported, an unknown symbol ignored.
   130 entries seeded from the first review list (utility/pipeline opcos under the parent's root, finance arms,
   spin-offs: EXC/CONSTELL → CEG, GE/HUGHES → BKR, SAIC/LEIDOS → LDOS, DELL/VMWARE → AVGO, APO/BERRY → AMCR).

Strict rules (`eu_bonds.match_strict`, on top of the token match: first token mandatory, ≥50% of tokens, missing tokens
generic, partial matches same country, all-generic names need the exact two-word prefix): extra issuer words must be
`BOILER` (finance/branch/geography/numerals) — Sumitomo LIFE is not Sumitomo Corp; a one-word company name needs the
issuer's country (China ↔ Hong Kong pooled) — Mars ≠ Mars Group Holdings, Continental Resources ≠ Continental AG; a
one-word name that leads 3+ companies of its market (Mitsubishi, Sumitomo, Hanwha, Hyundai) only takes an issuer with
no extra word; two companies with identical tokens are ambiguous (SoftBank Group / SoftBank Corp → alias); all-generic
names need the same country (Industrial Bank of Korea ≠ Industrial Bank Co.); the two-letter group tokens
HD/SK/LG/GE/TV/HC/GS/JD are kept ("Hyundai Capital" no longer equals "HD Hyundai"); `corporation`, `company`,
`incorporated`, `pte`, `hldgs`, `u.s` joined the legal-word list (Westpac Banking Corp. vs "Westpac Banking
Corporation"). `NAME_ALIAS` matches raw word prefixes → one symbol and bypasses the rules (12 entries).

What the build reports: `family join: fix 2 … fix 3 … overrides … review list N` and a **join guard** — any family
that carried a `ck` in the previous web/data/issuers.json and now carries a different one without an override prints
`WARN join guard`. data/family_join_review.json (rebuilt every run, sorted by outstanding) lists every family a single
signal proposes or the rules refuse, with the candidate, its market and the rejection reason; settling one means
adding it to the override file. Families that share a `ck` (the FINRA Siemens family and the venue family SIE.DE) are
siblings; the cockpit row is the largest of them. FX for the USD columns now also covers AUD, CAD, JPY, HKD, SGD, CNY,
PLN, ZAR; a bond in a currency without a government curve (ZAR, HKD, MXN, RON) keeps TradingView's spread or none —
the curve arithmetic and the price split are simply skipped for it.

## Other sources checked
- IB Gateway was down (port 4001 closed) — IBKR `reqContractDetails` for BOND contracts also carries a
  `ratings` string and could be a second ratings source once the Gateway is restarted.
- FINRA's own TRACE site and the rating agencies' portals were not used (TradingView-only rule).

## Duration, convexity, DV01, DTS and the rates/credit price split (2026-09-23)
TradingView serves `macaulay_duration` and `modified_duration` for 23,027 of 28,305 bonds and **no convexity**
(the column is null on all 28,305). Its Macaulay is a standard cash-flow Macaulay: rebuilding it from close,
current_coupon, yield_to_maturity and years_to_maturity reproduces it to a median 0.009y (USD) / 0.001y (EUR),
p95 0.21y / 0.20y, 87% / 91% within ±0.07y (the tail is callables and odd schedules). Its modified duration is
**Macaulay ÷ (1 + y)** — annual compounding of the quoted yield whatever the coupon frequency (median
(Mac/Dur − 1)/y = 1.013 over 19,980 bonds) — so it runs ~2.5% under the exact semi-annual figure at a 5.5%
yield; the pipeline keeps that convention so the column is homogeneous. The 5,278 bonds without a TradingView
duration are floaters, perpetuals and unpriced paper (no yield); 69 have the terms to rebuild it (`dur_src: "calc"`).

Schedule (pipeline/build.py `cashflows` / `risk_metrics`): m payments a year from `coupon_frequency`
(semi-annual 2, annual 1, quarterly 4, monthly 12, every-4-months 3; null → 2 for USD/CAD/AUD/SGD, 1 otherwise —
the per-bond field beats the currency convention: USD annual payers rebuild to 0.027y against 0.090y);
N = ceil(T·m) periods, the first a fraction f = T·m − (N − 1) of a period away, coupon/m each, principal with the
last; discounting at y/m per period. `pays-at-maturity` / `on-effective-pmt-date` (26 bonds) have no schedule.

| field | formula | bonds (2026-09-22) |
|---|---|---|
| mac | TradingView Macaulay, else Σ t_k·PV_k / (PV·m), years | 23,096 (69 calc) |
| dur | TradingView modified, else mac / (1 + y) | 23,096 |
| cvx | Σ t_k(t_k+1)·PV_k / (PV·(1+y/m)²·m²), years² (t_k in periods) — fixed coupon, ytm, T ≤ 60y | 23,015 |
| acc | clamp(PV at ytm − clean close, 0, coupon/m), points: TradingView's yield is on the dirty price (median 0.99 pt) | 23,015 |
| dv01 | dur × (close + acc) / 10,000, price points per 1 bp | 23,096 |
| dts | dur × g-spread (bp, the spread after spread_check) | 23,080 |
| px_rates, px_credit | P_rf = schedule discounted at the bond's own currency government yield at its maturity (spread_check's curves, capped at 30y) − acc; px_rates = P_rf − 100, px_credit = close − P_rf, so close = 100 + px_rates + px_credit | 23,010 |

Sanity (ADP6386646, 5% 2036, 9.6y, close 95.87, ytm 5.56%): mac 7.57 · dur 7.17 · cvx 67.0 (finite-difference
66.96) · acc 1.87 · dv01 0.070 · dts 442. Over 676 USD bonds of 9–11y with 4.5–5.5% coupons: cvx median 66
(p10 61, p90 75 — a 10-year coupon bond sits at 65–70 years², only a 10-year zero reaches ~100), dv01 median
0.069, mac − dur 0.42y. The split is a coin flip at universe level — the median coupon (4.67%) sits on the
government curve, so px_rates is 0.0 at the median bond (49.7% negative, USD face-weighted −1.3) and +0.8 at the
median family, while px_credit is −3.5 at the median bond — and informative per issuer: Oracle's 82.5 weighted
price is −0.8 rates and −16.9 credit (its 6.1–6.85% 2065/66s are +13/+26 rates, −36/−39 credit).

Family level (`build_issuers`): `mac_w`, `cvx_w`, `dts_w` outstanding-weighted over the same unsecured priced
pool as `dur_w`/`gs_w`; `px_rates_w`, `px_credit_w` over every priced bond with a split (same scope as `px_w`, so
100 + px_rates_w + px_credit_w is the weighted price of the bonds that carry a yield); `dv01_usd` = Σ face × dv01
/ 100 over the whole family — USD per 1 bp parallel shift (AMZN $82.9M, AT&T $79.5M, ORCL $72.0M). The cockpit
export carries all seven per symbol and `wt_dur`, `wt_dts`, `wt_cvx` per sector row. Rounding in bonds.json:
mac 2 dp, cvx 1, acc 2, dv01 3, dts integer, px_* 2 (file 11.5 → 12.7 MB).
