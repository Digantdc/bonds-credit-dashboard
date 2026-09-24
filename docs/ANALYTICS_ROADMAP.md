# Bond analytics roadmap — what the CFA / FRM curriculum lets us compute here

Written 2026-09-23 against the data the dashboard actually holds. The test for every line is the owner's
standard: computable from TradingView / IBKR data, empirically checkable, and useful for a decision
(select an issuer or bond, avoid one, or read the tape). Nothing is a fair-value column; every model is
stated as *implied vs delivered* (what the market or the model says versus what the agencies / the
fundamentals say), the same inversion the Capital tab uses.

## 1. Data on hand (the constraint everything below is graded against)

| Layer | Fields | Depth |
|---|---|---|
| Bond, daily | clean price, change, TRACE volume, coupon, maturity, issue date, YTM / YTW / YTC, G / Z / F spread, Macaulay + modified duration, **convexity, DV01, accrued, DTS, rates-vs-credit price split (added 2026-09-23)**, outstanding, ISIN / CUSIP, currency, venue, secured flag, S&P / Moody's / Fitch current rating | 28,305 bonds (24k US TRACE, 4.3k European venues) |
| Family, daily | outstanding-weighted price / spread / yield / duration, market-implied rating, notch gap, bench bond, siblings, distressed face, last action per agency | 3,546 families, 1,743 joined to a cockpit stock |
| Ratings history | S&P trails back years for ~1,880 issuers, Fitch trails for ~790, Moody's current only (accumulates forward) | 7,900 S&P actions |
| Curves / FX | US Treasury 1M–30Y, Bund, Gilt, CHF, SEK, NOK, DKK curves; USD crosses | daily |
| Time series | family snapshot appended daily since 2026-09-22; ~1 year of price + yield for the bench bond of the top 150 families and their stocks (websocket seed) | thin — the binding constraint |
| Equity side (cockpit) | price history, market cap, float, returns / momentum, ATR, fundamentals (debt, EBITDA, FCF, interest, margins, ROIC − WACC), sector axis | 16k names, 22 markets |
| Not held | bid / ask, call schedules, swap curve, CDS, loan / CP data, domestic Asian bonds, Moody's history | — |

## 2. Concept-by-concept assessment

Legend — **Now**: arithmetic on data already in the build. **Model**: needs a validated model card
(build-validate-models process, its own repo, named by use case). **History**: blocked until the daily
snapshots or an external history source cover ≥ 2 quarters. **No**: data not obtainable from allowed sources.

### CFA Level I — fixed-income basics

| Concept | Status | What it adds to the dashboard |
|---|---|---|
| Price / yield, YTM, current yield, accrued, clean vs dirty | Now (done) | Accrued closes the 1-point gap between TradingView's dirty-price yield and the clean print; DV01 in $ becomes exact |
| Macaulay / modified duration, convexity, money duration, DV01 | Now (done 2026-09-23) | Rates-vs-credit split of a discount: "82 = par − 14 rates − 4 credit" ends the duration-or-distress question per issuer |
| Spot / forward / par curves (bootstrapping) | Now | Bootstrapped forwards from the Treasury par tenors give rolldown and the "riding the curve" return below |
| G-spread, Z-spread | Now (have) | Already the core of implied rating |
| I-spread, swap spread, TED | No | No swap curve on the allowed sources |
| OAS for callables | Partial | YTC / YTW flag optionality; a full OAS needs call schedules + a rate-vol model. Cheap proxy: YTM − YTW as "optionality drag" per bond |
| Four Cs / credit ratios (leverage, coverage, FCF / debt) | Now, from cockpit fundamentals | A fundamentals-implied rating band beside the agency and market-implied ones — the third leg of the triangle (see Model E) |

### CFA Level II — valuation and credit models

| Concept | Status | What it adds |
|---|---|---|
| Term-structure models (Ho-Lee / BDT trees) | Partial, low value | Only needed for OAS; the curve itself is observed |
| Structural model (Merton / KMV distance-to-default) | **Model D** — Now | Equity cap + equity vol + debt ⇒ PD ⇒ equity-implied rating. Validate its rank agreement with agency and market-implied ratings; disagreements are the watch list (equity sees stress the bonds do not, or the reverse) |
| Reduced-form: hazard rate from spread, λ ≈ s ÷ (1 − R), R = 40 % | Now | "The market prices a 5-year default probability of X %" per family — plain-English translation of a spread; cheap |
| Credit scoring (Altman Z, ratio bands) | **Model E** — Now | Fundamentals-implied notch; accuracy vs agencies within ±1 notch is the validation stat |
| Rating migration / transition matrix | Now (statistics) | Empirical 1-year notch-transition matrix from our own S&P trails; feeds expected loss. Caveat: trails exist only for issuers still alive with bonds outstanding, so default rows are understated |
| CDS pricing, CDS-bond basis | No | No CDS data |
| ABS / MBS, covered-bond structures | Out of scope | Corporate issuers only; covered bonds are already excluded from ratings |

### CFA Level III — portfolio and strategy

| Concept | Status | What it adds |
|---|---|---|
| Carry + rolldown expected return (issuer's own curve and the government curve) | Now, families with ≥ 3 bonds | "Hold 1 year, unchanged curve ⇒ +X %" per bond — the honest base case for a buy |
| Credit excess return XR ≈ s·t − Δs·SD − t·p·L | Now (p from hazard or transition matrix, SD ≈ modified duration, L = 60 %) | Spread minus migration cost minus default cost: which spreads actually pay after expected losses |
| Duration-times-spread (DTS) as the credit risk measure | Now (done) | A 2-year 300 bp bond and a 6-year 100 bp bond carry the same 600 DTS; sector / market DTS ranks where credit risk sits |
| Spread curves by sector / rating; rich-cheap vs the curve | Now (have 1-D) → **Model B** for the multi-factor version | see Model B |
| Issuer spread-curve slope / inversion | Now | Short paper wider than long paper is the classic distress tell (the market wants out before maturity); one flag per family |
| Fallen angels / rising stars, notching, split ratings | Now (have) | Already boards |
| Currency-hedged yield of foreign paper | Now | EUR / GBP / CHF bonds restated as USD-hedged yields (local yield − rate differential) so European and US paper compare on one axis |
| Liquidity assessment | Now, partial | TRACE volume ÷ outstanding, days since last print, price staleness ⇒ a liquidity score per bond. Bid / ask itself needs IBKR (see SOURCES_ASSESSMENT.md) |
| Liability-driven investing, immunisation, benchmark tracking | Not applicable | No liabilities or portfolio here |

### FRM Part I — valuation and risk models

| Concept | Status | What it adds |
|---|---|---|
| Bond math, DV01 hedge ratios, key-rate duration | Now (DV01 done; KRD = bucket the family's DV01 by maturity) | "$ per bp" per family and per market; a +100 bp parallel shift in dollars |
| Rating agencies, internal ratings, transition matrices | Now | as above |
| Expected loss = PD × LGD × EAD | Now | per family, PD from hazard or transitions |
| Country risk premia | Now | Sovereign curve minus Treasury curve per currency is already computed for spreads |
| VaR / ES of a bond position | History | Needs return history; parametric VaR from DV01 × yield vol is possible once yield history exists |

### FRM Part II — market, credit, liquidity risk

| Concept | Status | What it adds |
|---|---|---|
| Scenario / stress: parallel shift, steepener, one-notch downgrade | Now | $ loss per family for +100 bp; price hit of a one-notch cut = SD × (next notch's median spread − own spread) from the calibration table |
| Spread VaR, credit VaR (CreditMetrics single-name) | History for VaR; migration VaR computable now | Migration VaR per family from the transition matrix and the calibration spreads |
| Counterparty risk, CVA, wrong-way risk | Not applicable | — |
| Liquidity risk (LVaR, liquidity-adjusted spreads) | Partial | Score now; LVaR needs bid / ask |

## 3. Model candidates (each gets a card before it ships)

| Id | Model | Trainable today? | Validation stat | Use |
|---|---|---|---|---|
| B | Cross-sectional spread model: log spread ~ rating notch + maturity + sector + secured + currency + coupon + age + size + liquidity (gradient boosting, issuer effects) | Yes, 23k priced bonds | Out-of-sample R² vs the current rating × maturity calibration; then forward: do rich / cheap residuals mean-revert over 4–12 weeks | Bonds cheap for their risk (buy list); issuer-level residual = a sharper implied rating |
| D | Merton distance-to-default → PD → equity-implied rating | Yes, needs equity vol from cockpit history | Spearman vs agency and market-implied ratings; hit rate on subsequent downgrades once history exists | The equity-vs-credit disagreement list |
| E | Fundamentals credit score (ratio bands / Altman-type) | Yes | ±1-notch accuracy vs agencies, by sector | Fundamentals-implied rating; the third leg |
| A | Downgrade-in-90 / 180-days classifier (gap, spread change, curve slope, equity drawdown, DTS, fundamentals) | Labels yes (S&P / Fitch trails); features need spread history | AUC / precision at top decile, walk-forward | The rating-action pipeline, which is the owner's original goal |
| C | Equity-momentum → bond-return spillover (Gebhardt-Hvidkjaer-Swaminathan 2005 effect) and rich / cheap timing | Not yet — bond return history required (IBKR daily history would unblock it, see SOURCES_ASSESSMENT.md) | Long-short bond return spread, t-stat, after a realistic 0.5–1 point round-trip cost | The only genuine "buy / sell at the right time" model; must clear execution costs |

Honest verdict on timing: retail corporate-bond execution costs a 0.5–2 point round trip. Most timing
signals in the literature are smaller than that at a 1–3 month horizon, so selection (Models B, D, E) and
event avoidance (Model A) are where the data can earn its keep; timing (Model C) is a measured claim to make
only after history and costs are in the test.

## 4. Priority order

1. **Now, arithmetic** (a day each): hazard-implied PD, issuer curve inversion flag, liquidity score,
   carry + rolldown, hedged yields, +100 bp and one-notch stress in $, transition matrix + expected loss.
2. **Now, models with cards**: B (rich / cheap), D (Merton), E (fundamentals score). Together with the
   agency rating and the market-implied rating they give a five-way read per issuer.
3. **After history** (≥ 2 quarters of snapshots, or an external daily bond history): A (downgrade
   classifier), C (timing), spread / credit VaR.
4. **Not from allowed sources**: I-spread / swap spread, OAS with real call schedules, CDS basis,
   bid / ask-based liquidity (IBKR could supply the last one).

Every model above is stated implied-vs-delivered, gets a MODEL_CARD, a named repo (by use case), and a
validation report before its columns appear on any tab.
