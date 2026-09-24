# Bond data sources — TradingView vs IBKR vs official feeds

Assembled 2026-09-23 from four documentation sweeps (IBKR API docs; FINRA / CIRO / SEC EDGAR / rating agencies;
Japan / China / India / Korea; Australia / Singapore / Hong Kong) and the live IBKR API probe the owner ran the
same evening (docs/IBKR_PROBE.md). Each fact is tagged **verified** (read from the primary page or measured) or
**unverified** (search snippet only, page blocked or JavaScript-rendered). Question answered: many cockpit
companies show no bonds — can IBKR or an official source close that gap, and is an IBKR subscription worth it?

## 1. TradingView vs IBKR — capability matrix

| Capability | TradingView (current source) | IBKR TWS API (measured) |
|---|---|---|
| Universe | 169,010 bonds on 47 venues (corporate 61.5k, government 18.5k); FINRA/TRACE US corporates + European retail venues — verified | Scanner instruments: Corporate Bonds, Non-US Sovereign, US Agency, US CDs, US Municipal, US Treasuries; scan codes rank by bid/ask yield and spread, 50 rows per scan — verified. Stated coverage "over 1 million bonds", USD/EUR/GBP/CAD/HKD — unverified (pricing/product pages return 403) |
| Lookup | By venue scan; bond pages by symbol — verified | By ISIN or CUSIP → conId on SMART, worked for US, 144A, EUR/XS, Japanese and Canadian issuers — verified |
| Reference data (coupon, maturity, issue date, call/put flags, coupon type, notes) | All populated per bond — verified | **Empty over the API on every bond probed**; only a text stub (`ORCL 6.7 02/04/56`) in descAppend; CUSIP masked as IBCID — verified. Docs: "not currently implemented due to bond market data restrictions" — verified |
| Ratings | S&P / Moody's / Fitch current per bond; S&P history per bond; Moody's + Fitch trails on the bond pages — verified | `ratings` field blank; documented as not available from the API — verified |
| Prices | TRACE last print, 4h-delayed; European venues 15-min delayed; no bid/ask — verified | **Live two-sided quote with sizes, market-data type 1, no subscription error** (Oracle 6.7% 2056: bid 86.618 × 100 / ask 87.437 × 100) — verified for one US corporate; EUR bond quote and other names pending probe 2 |
| Spreads, yields, duration | ytm/ytw/ytc, G/Z/F spread, Macaulay/modified duration per bond — verified | Not provided; would be computed from the quote and our own curves |
| History | Daily price + yield per bond via the anonymous websocket (seeded for bench bonds) — verified | `reqHistoricalData` TRADES / MIDPOINT / BID_ASK — not yet measured (probe 2) |
| Cost | Free, anonymous — verified | Account exists; US corporate quote streamed without a subscription message — verified. Bond data subscription names/fees for a Singapore individual: IBKR pricing pages block automated reads — unverified |
| Limits | Scanner is generous (one call returns up to 80k rows) — verified | Account-wide cap of 100 simultaneous requests (owner rule); snapshot requests are usage-billed and forbidden here |

**Reading.** IBKR does not fix the empty-bond problem: it holds the same USD/EUR/GBP/CAD/HKD paper and hides all
reference data behind the API restriction. What IBKR adds is an executable bid/ask per bond — a liquidity
column (bid-ask in points and %, quote sizes) and the price at which the owner could actually deal — and
possibly daily history without the websocket seed. Whether any paid bond subscription is needed for that is
answered by the probe: the US corporate quote arrived live with no subscription error, so none is required for
US corporates on this account; the EUR quote is the open question (probe 2).

## 2. Official and exchange sources by market

| Market | Source | Per-bond? | What / delay / format / cost | Status |
|---|---|---|---|---|
| United States | FINRA TRACE | yes | Trade prints within 15 min; free web lookup per bond (user agreement, no fee); EOD aggregate reports free; vendor real-time feed $1,500/mo per data set, snapshot $250/mo, historical $2,000 setup + $2,000/yr; Enhanced Historical (transaction level, 6-month lag) and Academic (36-month lag, universities only) | verified (Rule 7730) |
| United States | SEC EDGAR full-text search | terms only | Indentures (8-K EX-4.x), 424B prospectuses: covenants, call schedules; no prices; free, no registration, since 2001 | verified |
| Canada | CIRO Bond Trade Data (Information Processor since 2016) | yes | Corporate debt trades T+2, aggregated/de-identified, volume caps; government debt since 2020; free web site | unverified (site blocks fetches; search snippets) |
| Japan | JSDA Reference Statistical Prices (Yields) for OTC Bond Transactions + Rating Matrix | yes | Daily 10:00 JST, CSV + Excel per day (ES/ER files), archive to 2002, English, free, no registration | verified |
| China | ChinaBond (CCDC) yield-curve engine | no | Three par curves (Govt, AAA financial, AAA CP/notes) at 8 tenors, daily 17:30 Beijing, HTML; per-bond valuations are a linked product with unconfirmed access | verified (curves), unverified (per-bond) |
| China | SSE / SZSE exchange bond quotes | yes | Exists (nav item confirmed) but both English sites block fetches | unverified |
| India | CCIL NDS-OM | yes (G-secs) | Live per-security trades, OHL, last price/yield, PDF/Excel export, free | verified |
| India | NSE Negotiated Trade Reporting / BSE NDS-RST corporate bond reporting | yes | Daily security-wise trade files (corporate bonds); sites time out / 403 for fetch tools | unverified |
| India | FIMMDA / PDAI | yes | Daily corporate yield matrices and security-level valuations; pages frameset/JS | unverified |
| Korea | KRX Information Data System (data.krx.co.kr) | yes | "Price by issue", "Mark-to-market by issue", OTC/STRIP yields, ratings; 20-min delayed summary, free download; paid real-time feed and bulk history | verified |
| Korea | KOFIA BIS (kofiabond.or.kr, ex-BondMall) | yes | OTC bond prices/yields, public OpenAPI reported; English frameset not readable | unverified |
| Australia | ASX bond market pages (LSEG/Morningstar data) | yes (exchange-traded only) | Retail eTBs, corporate bonds, hybrids; delayed prices, JS-rendered | verified (existence), unverified (delay) |
| Australia | RBA statistical tables F2/F3/F16/F17 | no | Government and aggregate corporate yield series, XLS/CSV, daily, free | verified |
| Singapore | MAS SGS Bond Prices and Yields (eServices) | yes (SGS only) | Per issue: code, ISIN, coupon, dates, size, price/yield, HTML, free | verified (freshness of the rendered table unconfirmed) |
| Singapore | SGX retail fixed income pages | yes | JS-rendered SPA, not readable by fetch tools | unverified |
| Hong Kong | CMU Bond Price Bulletin (cmuomniclear.com, ex-HKMA) | yes | Indicative bid/offer from participating banks, RMB/HKD/USD, HTML, free to browse | verified |
| Hong Kong | HKEX debt securities | yes | 1,600+ listed, ~96% professional-investor-only (Chapter 37); quote page JS-rendered; bulk data paid | verified (rules), unverified (quotes) |
| Rating actions | S&P Global Ratings | — | Free registration for ratings content; RatingsXpress paid API/CSV; site blocks fetches | unverified |
| Rating actions | Moody's | — | Ratings, announcements and methodologies "freely available"; no public API stated | verified (FAQ) |
| Rating actions | Fitch | — | Public ratings and actions free on the site, deeper research subscriber-only; redistribution prohibited; API via S&P's Xpress marketplace | verified (terms), unverified (access tiers) |

## 3. Recommendation

1. **Do not buy a bond data subscription for coverage.** Neither IBKR nor any single feed adds the missing
   companies: the gap is structural (domestic JPY, onshore CNY, KRW, INR, TWD, HKD paper is not on TradingView
   and not on IBKR either) plus small caps that have no public bonds at all. The join fixes of 2026-09-23
   (docs/COVERAGE_GAP.md) recovered 309 families from data already held, which is more than any feed would add.
2. **Use IBKR for what it uniquely has: the executable bid/ask.** A later lane can stream quotes for the
   bench bond of each cockpit-joined family (≤ 100 simultaneous requests, streaming not snapshot, off-hours
   batches) to add Bid / Ask / Bid-ask % / Quote size columns and a liquidity flag — the FRM liquidity-risk
   measure the TRACE print cannot give. Decide after probe 2 shows whether EUR quotes and daily history arrive.
3. **Official feeds worth wiring, in order of value per effort:** JSDA (Japan; daily CSV, per issue, archive to
   2002, free — one parser, no login) → CIRO (Canada; T+2 corporate trades, free) → KRX data portal (Korea;
   per-issue prices, free download) → CCIL (India; government only) → MAS (Singapore; government only). China
   and Hong Kong domestic paper have no fetchable per-bond public feed. Each is a new source outside the
   TradingView-only rule and needs the owner's explicit approval before any code touches it.
4. **Rating actions:** the bond pages already supply S&P/Moody's/Fitch trails; the agencies' own sites add
   nothing machine-readable without a paid API.
