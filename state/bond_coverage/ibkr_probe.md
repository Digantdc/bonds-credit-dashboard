# L3 — IBKR bond probe (Phase 0, probe only)

Run 2026-10-14 14:13–14:24 SGT against IB Gateway (live account, server version 178) on clientId 41, readonly.
Five short runs, 251 requests in total, never more than 10 in flight, total time about 4.5 minutes. No snapshot or
regulatory-snapshot request was made, no subscription was bought, every market-data line was cancelled, and the
client disconnected cleanly. No pacing error (162/420/100/322) appeared.
Script: `probes/ibkr_bond_probe.py --parts issuers,deep,md,md_nonusd,scanner`. Offline tests:
`probes/test_ibkr_bond_probe.py` (6 pass). Raw output: `state/bond_coverage/ibkr_probe_raw.json` (550 KB, compact).

## Verdict
IBKR is a strong second source for **which bonds exist** and for **prices and yields**, but a weak source for
**reference data**. A search by issuer returns the whole bond family (subsidiaries, 144A and Reg S lines, all
currencies) and covers every bond the Cockpit already shows, plus 1.4 to 18 times more. CoreWeave's high-yield
notes are there. The API leaves out coupon, maturity, currency, issuer name, ratings and call flags, so those come
from parsing the description text, from currency-filtered queries, or from other lanes (registries, GLEIF).

## What works / what does not
| Probe | Result |
|---|---|
| `Bond(symbol=<issuer>, exchange=SMART)` | Works. 0.03–1.5 s per issuer. 53 requests at 10 in flight finished in 2.7–3.8 s. A miss returns error 200 in under 1.6 s. |
| Same with `currency=` | Works as a filter (e.g. SIEGR: EUR 29 / USD 33 of 63 lines). This is the only way to learn a bond's currency. |
| Non-US issuer symbols | IB uses Bloomberg-style corporate tickers, not equity tickers: SIEGR (SIE gives 0), TOYOTA (TM and 7203 give 0), SAMSNG (005930 gives 0), HSBC (HSBA gives 0); BMW and BHP happen to match. The name guess SECO returned 22 lines of **Saudi Electricity**, not Samsung, so name guesses collide. |
| ISIN lookup | `Contract(secType=BOND, secIdType=ISIN, secId=…)` with **no exchange**, or `symbol=<ISIN>` / `symbol=<CUSIP>`: 0.1–0.5 s, and the reply's `tradingClass` is the IB issuer ticker (USN82008AU28→SIEGR, XS1379184473→HSBC, XS2056488013→TOYOTA). With `exchange=SMART`, the same query returns nothing. |
| Full details by conId (46 bonds) | Same thin fields as the issuer search. IB leaves reference data out of the API (the decoder's field order was checked: it is aligned correctly). |
| `reqMatchingSymbols` | Returns BOND rows with a blank symbol (CoreWeave, Toyota). Useless for resolving issuers. |
| Giant issuers | HSBC: 104,708 lines (82,198 not yet matured; 103,081 are 0-coupon structured notes). It takes 82–88 s and holds up every query sent after it, which waited about 41 s. |
| 144A | Yes. CRWV 9.25% 2030 is listed as both 144A (US21873SAB43) and Reg S (USU2069EAA83); the same holds for 9% 2031. Each pair is two conIds, so dedupe on (family, coupon, maturity, currency). |
| Converts | The CRWV 1.75% 2031 and 2.875% 2033 converts (the only CRWV bonds in TradingView) are **absent** from IB under every lookup method. The two sources complement each other, so keep the union. |
| Matured | Kept by IB: F 25, AAPL 3, T 10, BMW 39 (back to 2020), TOYOTA 20, HSBC 22,510. Filter on the date in the description. Called bonds cannot be identified because there are no call flags. |
| Subsidiaries | All included under the parent ticker. For US-CUSIP lines, CUSIP-6 identifies the issuing entity: F = 34540T/345397 Ford Credit incl. retail notes (243), 345370 Ford Motor (16); CHTR adds 1248EP CCO Holdings (the high-yield notes) and 88732J TWC; T adds BellSouth, Pacific Bell and SW Bell. |

## Per issuer: IB vs Cockpit pack (`company_bonds.json` rows[SYM].n)
"Distinct" counts unique (coupon, maturity) pairs among bonds not yet matured. "Overlap" is the number of Cockpit
bonds also found in IB, matched on (coupon, maturity). The Cockpit lists at most 80 bonds per company.
| Cockpit | IB ticker | IB lines | not matured | distinct | Cockpit n | overlap | note |
|---|---|---|---|---|---|---|---|
| CRWV | CRWV | 12 | 12 | 6 | 2 | 0/2 | IB has the 6 high-yield notes; TradingView has the 2 converts |
| F | F | 320 | 295 | 284 | 117 | 79/80 | Ford Credit included; CA/MX/CN lines |
| ORCL | ORCL | 57 | 57 | 55 | 55 | 53/53 | |
| AAPL | AAPL | 55 | 52 | 52 | 49 | 49/49 | CHF/XS included |
| T | T | 277 | 267 | 167 | 78 | 77/77 | legacy Bell subsidiaries, AUD/CAD/CHF |
| CCL | CCL | 32 | 32 | 17 | 11 | 11/11 | 144A/Reg S twins |
| CHTR | CHTR | 105 | 104 | 60 | 31 | 31/31 | adds CCO Holdings high-yield notes |
| SIE.DE | SIEGR | 63 | 61 | 46 | 34 | 33/33 | |
| BMW.DE | BMW | 427 | 388 | 345 | 19 | 18/18 | |
| HSBA.L | HSBC | 104,708 | 82,198 | 3,560 | 131 | 77/77 | structured notes dominate |
| 7203.T | TOYOTA | 523 | 503 | 490 | 26 | 25/25 | ISINs from 15 countries; JPY 44 / USD 231 |
| BHP.AX | BHP | 31 | 30 | 26 | 13 | 13/13 | AUD filter returns 0 |
| 005930.KS | SAMSNG | 2 | 2 | 1 | not in pack | – | 7.7% 2027 Yankee bond only |

## Field coverage (all 1,926 lines plus HSBC's 104,708, by issuer search; also 46 lines re-queried by conId)
Filled: `conId`; `tradingClass` (= IB issuer ticker); `secIdList` ISIN (100%) and CUSIP (US-registered lines only,
e.g. F 285/320); `descAppend` (100%, e.g. "CRWV 9 1/4 06/01/30", "F Float 11/05/26", which gives coupon, maturity
and a floating-rate flag); `minTick`; `validExchanges` (SMART); `marketRuleIds`.
Empty: symbol, currency, coupon, maturity, issueDate, ratings, bondType, couponType, callable / putable /
convertible (all false), nextOptionDate, notes, longName, marketName, primaryExchange. The `cusip` field holds a
pseudo ID, "IBCID<conId>". Amount outstanding is not available.

## Prices (streaming only) and cost status
- Live (type 1) bid/ask/close/sizes/bid-yield/ask-yield arrived within 10 s with **no 354/10089/10167 error**:
  F 6% 2029 98.32/99.27 (yields 6.69/6.30); CRWV 9.75% 2031 81.72/83.90 (15.1%/14.4%); SIEGR 4.9% 2032 (USD)
  97.11/97.88; SIEGR 3.75% 2042 (DE ISIN, GBP-priced) 73.99/74.22. Thin outside USD: a TOYOTA JPY bond had no quote,
  a BMW CN bond had a close only, and a TOYOTA AUD bond had a bid only.
- Asking for delayed data (type 3) still returned live data (type 1), so the account is entitled to live bond quotes.
  No subscription was bought, and streaming without snapshot is not billed per request. Whether the entitlement
  comes from a free bundle or from an existing paid line was **not checked**; the owner can see this in Client
  Portal → Market Data Subscriptions.
- Historical daily bars, 1 month, for F 6% 2029: BID 21 bars, YIELD_BID 21, ASK 8, MIDPOINT 8, each in 0.4–4.2 s
  with no error. A non-USD bond (SIEGR GBP) also returned 21 BID bars.

## Scanner parameters (read only, no scans were run)
Instruments: BOND (corporate), BOND.CD, BOND.AGNCY, BOND.GOVT, BOND.MUNI, BOND.GOVT.NON-US. Locations: BOND.US,
BOND.WW, BOND.EU.EBS, BOND.EU.EURONEXT, BOND.GOVT.*, BOND.MUNI.US, and others. About 60 bond scan codes, including
yield, spread, coupon, maturity, Moody's / S&P rating, debt/equity, most active, % gainers and ESG. A scan returns
at most 50 rows, so it is not a crawl tool.

## Recommended crawl design
1. **Resolve issuers**:
   - US (3,669 companies): use the equity ticker as the IB issuer ticker (7 of 7 worked). Validate by checking that
     the company's own CUSIP-6 appears in the family.
   - Non-US: use a **seed ISIN** from TradingView's EU-venue IDs, from registries (L1/L2) or from GLEIF (L4). Look it
     up with no exchange; the reply's `tradingClass` is the issuer ticker. Accept a ticker only if a seed ISIN or
     CUSIP-6 of the company is a member of the family; never accept a name guess on its own (SECO trap).
   - Cache the symbol→ticker map; it rarely changes.
2. **Pull each family**: one query with no currency filter, then currency-filtered queries for each currency the
   ISIN prefixes suggest plus the majors (USD EUR GBP JPY CHF CAD AUD CNY HKD SGD KRW). Lines that match no filter
   get currency "other". Keep per-line conId, ISIN, CUSIP, and coupon/maturity/float flag parsed from the
   description. Drop matured lines and dedupe 144A/Reg S pairs. Split entities by CUSIP-6; for XS lines, use
   registry/GLEIF names.
3. **Giants**: any query that runs longer than 20 s or returns more than 5,000 lines goes to a giant queue, run
   **alone** with a 150 s timeout. Zero-coupon structured notes from banks (the HSBC pattern) are dropped unless
   they carry a CUSIP and a real coupon.
4. **Pacing**: a 5 requests/s token bucket with at most 10 in flight (measured capacity is about 14/s). Back off
   on 162/420. Use clientId 41 (fall back to 42–44).
5. **Checkpointing**: one JSONL row per issuer ({ticker, fetched_at, n, currencies, status}) in
   `state/bond_coverage/ibkr_crawl/`; a resumed run skips rows fetched in the last 7 days. Write atomically.
6. **Schedule**: a weekly full crawl, Saturday 09:00–12:00 SGT. Daily prices for **IB-only bonds** (those
   TradingView lacks), 09:00–11:00 SGT: stream 10 lines at a time for about 3 s each, then cancel, which gives
   about 10k lines per hour. Use historical bars (BID, YIELD_BID) only once, to seed 1 month of history for names
   with gaps. Both jobs check for an active options run and the 23:35 / 03:45 / 04:30 / 05:30 windows before they
   start.
7. **Estimate**:
   - 16,605 issuer probes at 5/s: about 55 min (about 20 min at the measured rate).
   - Currency splits for about 3k families × 6–12 filters: 1–2 h at 5/s.
   - About 30–60 giant bank issuers × 85 s, run one at a time: 45–90 min.
   - Total for a full crawl: about **2.5–4 h**. A weekly refresh can skip families that are unchanged.

## Open issues
- Currency comes only from filter queries; the cost per family needs measuring on a wider sample.
- No amount outstanding, ratings or call data, so sizes and ratings must come from TradingView, registries or
  GLEIF; call status is unknown.
- Whether the live bond-quote entitlement is free has not been confirmed (see Prices).
- Non-USD quotes are sparse (JPY none, CNY close only).
