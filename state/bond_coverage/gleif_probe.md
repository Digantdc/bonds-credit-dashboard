# L4 probe: can an official LEI join list all of a company's bonds? (2026-10-14)

## Verdict
- **The issuer LEI is the right join key, but the GLEIF ISIN-to-LEI map is not the right source of bonds.** Use it to
  resolve companies, and use **ESMA FIRDS** to list the bonds.
- **Company to LEI works.** 37 of 38 test companies resolved: 22 from GLEIF's ISIN map, 11 from the issuer LEI on
  the FIRDS equity record, and 4 by name in GLEIF. Kweichow Moutai is the only miss, because its LEI has only a
  Chinese legal name.
- **GLEIF Level 2 (parent/child links) is essential and has holes.** Most bonds sit in finance subsidiaries
  (Siemens Financieringsmaatschappij, BMW Finance, Volvo Treasury, Ford Credit, B.A.T Capital, Nestle Holdings,
  Hyundai Capital America, RCI Banque). Some issuers report their parent as "non-public", so the tree misses them.
  TSMC Arizona and TSMC Global are examples: 19 bond ISINs in GLEIF and 26 in FIRDS are cut off from TSMC.
- **The GLEIF ISIN-to-LEI map recalls only about 50% of live bonds we already know about** (968 of 1,928, Santander
  excluded). It is close to complete for some US issuers (ORCL 57/57, OR.PA 18/18, 4005.T 7/7) but very low for
  others: CRWV 0/14, CHTR 1/45, BMW 2/50, Volvo 2/44, DBS 6/119, HDFC 2/24, L&T 0/10. Its US content is mostly
  **commercial paper**: AAPL has 949 mapped ISINs, of which 900 are CP (issuer 03785C). Nestle and Hyundai Capital
  each have about 900 CP ISINs. GLEIF's own page says the map holds only *new* ISINs from *early-mover* numbering
  agencies, with no legacy ISINs. No CN, IN, KR or TW domestic ISINs appear at all. JP ISINs do appear (Toyota 11,
  Sumitomo Chemical 19).
- **FIRDS queried by issuer LEI is the strongest official source.** It gives CFI, maturity, coupon, amount and
  seniority. Results for the test set:
  - CRWV: 14 live notes (the Cockpit has 2), including the whole 144A/RegS high-yield stack.
  - Others: CCL 32 vs 11, BMW 50 vs 19, Toyota 99 vs 61, BRK 153+ vs 31, Hyundai Motor 188 vs 0, ICBC 176 vs 10,
    DBS 119 vs 10.
  - Across the 37 companies (excluding the HK duplicate and the Santander outlier), the live total is 1,987 against
    the Cockpit's 695. 963 of those 1,987 are already on TradingView.
  - It misses bonds that trade only at home (Chinese A-share names, TSMC's domestic bonds, most Japanese domestic
    bonds, Korean domestic bonds).
- **Two traps in FIRDS:**
  1. The `lei` field means "issuer *or trading-venue operator*". When a venue does not know the issuer, Bloomberg
     MTF and MarketAxess file their own LEI, so the BNSF bonds were filed under the venues' LEIs.
  2. Bank issuers bring thousands of structured notes. Santander has 6,008 "live bonds", of which 5,287 come from
     Santander International Products. HSBC has more than 25k venue records.

  Fixes: filter to CFI DB/DC/DT/DW, require an amount of at least USD 100M (Santander drops 6,008 to 381), and
  drop LEIs that belong to venue operators (GLEIF MIC-LEI file).

## Method (probes/gleif_probe.py, public APIs only, no bulk downloads)
1. **Equity ISIN**: one TradingView `global/scan` call with the column `isin`. It worked for all 38 companies.
2. **Company to LEI**, tried in this order:
   - GLEIF `lei-records?filter[isin]=<equity ISIN>`.
   - The `lei` on the FIRDS equity record (`isin:<ISIN>`).
   - GLEIF `filter[fulltext]` on the TV name: exact match after normalising (legal or other names), plus the home
     country.
3. **Group**: the union of GLEIF `ultimate-children` and `direct-children` (Level 2).
4. **Path A (GLEIF map)**: `lei-records/{LEI}/isins` for the parent plus up to 120 children (finance-named children
   first), at most 2,000 ISINs per LEI. Each ISIN was then classified:
   - FIRDS CFI code (`isin:(…)`, 50 ISINs per query).
   - Present on the TradingView bond scanner (`isin in_range`, 500 per query).
   - OpenFIGI, sampled.
   - For US/CA ISINs, a CUSIP issue-number heuristic.
5. **Path B (FIRDS by LEI)**: `lei:(L1 OR … L25)` with `gnr_cfi_code:d*`, `latest_received_flag:1` and
   `type_s:parent`. Results were deduplicated by ISIN.
   - "Live" means maturity on or after today, or no maturity (perpetual).
   - Classes: bond = DB/DC/DT/DW/DM; abs = DA/DG; structured = DS/DE.
6. **Comparison**: Cockpit `company_bonds.json` rows[...]`n`, taking the best of the company's own lines (BRK-A,
   TM, TSM, BTI, SAN, CNQ, 601398.SS, HSBA.L).

Mid-caps added to the set: CZR, LUMN (US high yield), TKA.DE, RNO.PA and 4005.T. Two companies have no bonds today:
SHOP has no live debt, and thyssenkrupp AG has no live bonds in FIRDS (10 matured ones).

## Per-company results
Columns:
- **Kids (queried)**: Level 2 children (how many had their ISINs fetched).
- **GLEIF ISINs**: ISINs mapped to the parent plus children. A trailing `+` means truncated by the caps.
- **US/CA unclassified**: fixed-income-looking CUSIP ISINs that no classifier knew. These are commercial paper and
  CDs; OpenFIGI returned nothing for any sampled one.
- **GLEIF live bonds**: mapped ISINs that FIRDS or TV confirm are live bonds.
- **GLEIF recall**: the share of known live bonds (FIRDS-by-LEI, plus TV-listed mapped ISINs) that the GLEIF map
  contains.
- **FIRDS live bonds (own)**: the group total, with the parent's own count in brackets.
- **Union live**: Path A plus Path B.
- **in TV**: how many of the union TradingView lists (prices exist).
- **Cockpit n**: today's count, with the line it was taken from.
| Sym | Mkt | LEI via | Kids (queried) | GLEIF ISINs own+kids | US/CA unclassified | GLEIF live bonds | GLEIF recall of known live | FIRDS live bonds (own) | FIRDS >=$100M | Union live | in TV | Cockpit n (line) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CRWV | United States | firds_isin | 4 (4) | 0+0 | 0 | 0 | 0/14 | 14 (14) | 14 | 14 | 2 | 2 |
| F | United States | gleif_isin | 33 (33) | 33+2005+ | 1907 | 91 | 91/151 | 133 (17) | 75 | 151 | 96 | 117 |
| ORCL | United States | gleif_isin | 28 (28) | 60+7 | 1 | 57 | 57/57 | 57 (57) | 56 | 57 | 55 | 55 |
| AAPL | United States | gleif_isin | 20 (20) | 949+0 | 903 | 44 | 44/52 | 52 (52) | 52 | 52 | 49 | 49 |
| CCL | United States | firds_isin | 2 (2) | 136+4 | 105 | 26 | 26/32 | 32 (27) | 31 | 32 | 11 | 11 |
| CHTR | United States | gleif_isin | 2 (2) | 4+2 | 0 | 2 | 1/45 | 45 (0) | 44 | 46 | 32 | 31 |
| GOOG | United States | gleif_isin | 50 (50) | 952+900 | 1800 | 47 | 47/80 | 78 (78) | 77 | 80 | 71 | 71 |
| BRK-B | United States | gleif_isin | 128 (120) | 991+1437+ | 1985 | 132 | 129/193 | 153 (46) | 139 | 196 | 123 | 31 (BRK-A) |
| SIE.DE | Germany | gleif_isin | 572 (120) | 4+20+ | 0 | 18 | 18/46 | 46 (0) | 46 | 46 | 37 | 34 |
| BMW.DE | Germany | gleif_isin | 65 (65) | 4+12 | 0 | 2 | 2/50 | 50 (0) | 47 | 50 | 31 | 19 |
| OR.PA | France | gleif_isin | 60 (60) | 32+2 | 0 | 18 | 18/18 | 18 (18) | 18 | 18 | 16 | 0 |
| HSBA.L | UK | gleif_isin | 463 (120) | 118+5722+ | 5287 | 134 | 144/245 | 200+ (2) | 34 | 300 | 91 | 131 |
| BATS.L | UK | gleif_isin | 119 (119) | 2+1955 | 1904 | 46 | 46/65 | 65 (4) | 65 | 65 | 53 | 26 (BTI) |
| NESN.SW | Switzerland | gleif_isin | 97 (97) | 7+1890 | 1805 | 75 | 75/86 | 86 (6) | 86 | 86 | 41 | 0 |
| VOLV-B.ST | Sweden | gleif_isin | 14 (14) | 3+3 | 0 | 2 | 2/44 | 44 (0) | 40 | 44 | 34 | 0 |
| SAN.MC | Spain | gleif_isin | 214 (120) | 2000+3465+ | 5047 | 135 | 143/6002 | 6008 (433) | 381 | 6011 | 161 | 61 (SAN) |
| 7203.T | Japan | gleif_isin | 42 (42) | 22+1790 | 1772 | 21 | 21/99 | 99 (16) | 78 | 99 | 37 | 61 (TM) |
| 6501.T | Japan | firds_isin | 123 (120) | 1+5+ | 0 | 0 | 0/1 | 1 (1) | 1 | 1 | 0 | 0 |
| 9983.T | Japan | firds_isin | 7 (7) | 0+0 | 0 | 0 | 0/2 | 2 (2) | 2 | 2 | 0 | 0 |
| 601857.SS | China | gleif_name | 5 (5) | 1+0 | 0 | 0 | 0/0 | 0 (0) | 0 | 0 | 0 | 0 |
| 600519.SS | China | none | - | - | - | - | - | - | - | - | - | 0 |
| 300750.SZ | China | firds_isin | 0 (0) | 0+0 | 0 | 0 | 0/0 | 0 (0) | 0 | 0 | 0 | 0 |
| 1398.HK | Hong Kong | firds_isin | 28 (28) | 1287+1749 | 2971 | 40 | 40/176 | 176 (28) | 31 | 176 | 11 | 10 (601398.SS) |
| 0005.HK | Hong Kong | gleif_isin | 463 (120) | 118+5722+ | 5287 | 134 | 144/245 | 200+ (2) | 34 | 300 | 91 | 131 (HSBA.L) |
| HDFCBANK.NS | India | gleif_name | 5 (5) | 5+0 | 0 | 2 | 2/24 | 24 (13) | 12 | 24 | 4 | 0 |
| LT.NS | India | gleif_name | 20 (20) | 4+1 | 0 | 0 | 0/10 | 10 (0) | 0 | 10 | 0 | 0 |
| 2330.TW | Taiwan | firds_isin | 2 (2) | 2+0 | 0 | 0 | 0/0 | 0 (0) | 0 | 0 | 0 | 7 (TSM) |
| 005930.KS | Korea | firds_isin | 22 (22) | 15+1 | 0 | 2 | 2/2 | 2 (2) | 0 | 2 | 0 | 0 |
| 005380.KS | Korea | gleif_name | 15 (15) | 1+4000+ | 3903 | 95 | 101/188 | 188 (0) | 155 | 188 | 84 | 0 |
| D05.SI | Singapore | firds_isin | 9 (9) | 2000+2000+ | 3993 | 6 | 6/119 | 119 (28) | 52 | 119 | 11 | 10 |
| BHP.AX | Australia | gleif_isin | 13 (13) | 902+16 | 901 | 15 | 15/28 | 28 (0) | 27 | 28 | 20 | 13 |
| CNQ.TO | Canada | firds_isin | 1 (1) | 916+0 | 900 | 15 | 15/22 | 22 (22) | 20 | 22 | 13 | 10 (CNQ) |
| SHOP.TO | Canada | firds_isin | 1 (1) | 0+0 | 0 | 0 | 0/0 | 0 (0) | 0 | 0 | 0 | 0 |
| CZR | United States | gleif_isin | 0 (0) | 13+0 | 0 | 6 | 6/10 | 10 (10) | 10 | 10 | 3 | 2 |
| LUMN | United States | gleif_isin | 1 (1) | 37+13 | 12 | 19 | 19/25 | 24 (17) | 18 | 25 | 9 | 0 |
| TKA.DE | Germany | gleif_isin | 71 (71) | 9+5 | 0 | 0 | 0/0 | 0 (0) | 0 | 0 | 0 | 0 |
| RNO.PA | France | gleif_isin | 41 (41) | 51+71 | 0 | 34 | 34/37 | 37 (7) | 35 | 37 | 29 | 5 |
| 4005.T | Japan | gleif_isin | 6 (6) | 18+4 | 0 | 7 | 7/7 | 7 (7) | 5 | 7 | 0 | 0 |

### Coverage by market (probe numbers)
| Market | Cos | LEI found | GLEIF ISINs | cos w/ GLEIF live bonds | GLEIF live bonds | cos w/ FIRDS | FIRDS live bonds | FIRDS >=$100M | Union live | in TV | Cockpit n |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Australia | 1 | 1 | 918 | 1 | 15 | 1 | 28 | 27 | 28 | 20 | 13 |
| Canada | 2 | 2 | 916 | 1 | 15 | 1 | 22 | 20 | 22 | 13 | 10 |
| China | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| France | 2 | 2 | 156 | 2 | 52 | 2 | 55 | 53 | 55 | 45 | 5 |
| Germany | 3 | 3 | 54 | 2 | 20 | 2 | 96 | 93 | 96 | 68 | 53 |
| Hong Kong | 2 | 2 | 8876 | 2 | 174 | 2 | 376 | 65 | 476 | 102 | 141 |
| India | 2 | 2 | 10 | 1 | 2 | 2 | 34 | 12 | 34 | 4 | 0 |
| Japan | 4 | 4 | 1840 | 2 | 28 | 4 | 109 | 86 | 109 | 37 | 61 |
| Korea | 2 | 2 | 4017 | 2 | 97 | 2 | 190 | 155 | 190 | 84 | 0 |
| Singapore | 1 | 1 | 4000 | 1 | 6 | 1 | 119 | 52 | 119 | 11 | 10 |
| Spain | 1 | 1 | 5465 | 1 | 135 | 1 | 6008 | 381 | 6011 | 161 | 61 |
| Sweden | 1 | 1 | 6 | 1 | 2 | 1 | 44 | 40 | 44 | 34 | 0 |
| Switzerland | 1 | 1 | 1897 | 1 | 75 | 1 | 86 | 86 | 86 | 41 | 0 |
| Taiwan | 1 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 7 |
| UK | 2 | 2 | 7797 | 2 | 180 | 2 | 265 | 99 | 365 | 144 | 157 |

The Hong Kong row double-counts HSBC (0005.HK is the same LEI as HSBA.L). Santander's FIRDS count is mostly retail
structured notes from Santander International Products plc. HSBC's FIRDS pull was truncated at 30k venue records.

## Coverage by market (what each source sees)
| Market | Equity to LEI | GLEIF ISIN map (bonds) | FIRDS by LEI | Gap |
|---|---|---|---|---|
| US | 10/10 | CUSIP bond ISINs **are** mapped (ORCL 57/57, AAPL 44/52, GOOG 47/80, F 91/151), but not CRWV, CHTR's Charter Operating or most 144A notes; about 90% of mapped ISINs are CP/CDs | 598 live vs Cockpit 369 | US-only retail notes (Ford InterNotes, NYSE baby bonds) are TV/TRACE-only and are found through GLEIF or TV, not FIRDS |
| Europe (DE/FR/UK/CH/SE/ES) | 10/10 | weak: Siemens 18/46, BMW 2/50, Volvo 2/44; good for L'Oreal, Renault, Nestle | strong (all Eurobonds, XS) | UK-venue-only bonds are in **FCA FIRDS**, a separate register |
| Japan | 4/4 | JP ISINs mapped for some issuers (Toyota 11, Sumitomo Chem 19) | Euro and US issues; few JP domestic (Hitachi 1, Fast Retailing 2) | domestic JGB-style corporates: needs a JSDA/JPX source (L2 research) |
| China / HK | 4/5 (Moutai fails) | **no CN ISINs**; ICBC's 3,028 are US CDs | ICBC 176 (XS 125, CN 9); PetroChina, CATL 0 | onshore CIBC/exchange bonds: needs ChinaBond/CFETS/exchange source |
| India | 2/2 (by name) | none of INE debt | HDFC 24 (16 IN), L&T 10 (IN) | NSDL/NSE debt lists |
| Korea | 2/2 | none of KR | Hyundai 188 (KR 34 via Hyundai Capital), Samsung 2 | KRX/KOFIA domestic bonds |
| Taiwan | 1/1 | none | 0 (TSMC Arizona/Global cut off by Level 2) | TPEx; name-family fallback |
| Singapore / AU / CA | 4/4 | DBS 6/119; BHP 15/28; CNQ 15/22 | DBS 119, BHP 28, CNQ 22 | SGX domestic MTN only partial |

**Do US CUSIP bond ISINs appear in GLEIF? Yes, partially.** CUSIP Global Services participates. The mapped set is
dominated by commercial paper (about 900 rolling CP ISINs per programme), and recent 144A high-yield issues are often
absent. **Chinese, Indian, Korean and Taiwanese local bonds: not mapped at all. Japanese: some.**

## Data-quality findings
1. **FIRDS `lei` can be the venue operator, not the issuer.**
   - Bloomberg Trading Facility (549300ROEJDDAXM6LU05, 254900QBKK4WBSO3GE51) and MarketAxess Europe
     (549300TTHIODYMGND828) appear as the "issuer" of BNSF bonds.
   - Fix: run a second pass by ISIN (CUSIP issuer prefix from known bonds), and blacklist venue-operator LEIs using
     the GLEIF MIC-LEI file.
2. **The GLEIF ISIN map is not always the legal issuer.** BNSF bond US12189LAJ08 is mapped to Berkshire Hathaway
   Inc. That helps a group roll-up, but don't treat it as "issuer".
3. **Level 2 holes.**
   - Issuers that file a NON_PUBLIC parent exception drop out of the tree. TSMC Arizona and TSMC Global are the
     confirmed cases.
   - Fix: a name-family fallback, flagged as lower confidence, plus an overrides file.
4. **Bank structured notes swamp counts** (Santander, HSBC). Keep the bond CFI classes only, with a size floor of
   at least USD 100M, or a "benchmark" flag. Also show the abs (DA/DG) count separately: BMW 23, ICBC 92, DBS 23.
5. **ISIN count is not bond count.** One deal often has 144A, RegS and exchanged ISINs; CRWV's 14 ISINs are about
   8 deals. Deduplicate by (issuer LEI, coupon, maturity) for display.

## Which classifier works best
| Classifier | Official? | What it gives | Verdict |
|---|---|---|---|
| **ESMA FIRDS** (Solr `isin:`/`lei:`) | yes (EU regulator) | CFI, maturity, coupon, amount, seniority, currency, issuer LEI | **Best.** It is authoritative for anything traded in the EU, which includes most USD 144A/RegS and all Eurobonds |
| TradingView bond scanner (`isin in_range`) | no (price source) | presence and price for listed or TRACE bonds | best for "priced"; covers 48% of the union excluding Santander (963/1,987) |
| OpenFIGI mapping | no (Bloomberg open symbology) | marketSector, securityType | useful only for Asia domestic bonds that FIRDS and TV lack (classified 16 Toyota and 12 Sumitomo Chemical JP bonds); returns nothing for CP; 25 req/min, 10 ISINs per request without a key (a key needs owner sign-up) |
| CUSIP issue-number heuristic | n/a | "fixed income?" | not usable alone: cannot separate CP/CDs from bonds |

## Recommended join design
1. **Company to LEI** (one-off build, refreshed weekly):
   - First, the GLEIF ISIN-LEI bulk file on the equity ISIN.
   - Then the FIRDS/FCA-FIRDS equity record LEI, ignoring venue-operator LEIs.
   - Then a GLEIF Level 1 name match (normalised name, plus country, plus ACTIVE status).
   - Finally a `lei_overrides.json` for the residue, such as Chinese-only legal names.
   - Store `{symbol: lei, method}`.
2. **LEI to group**:
   - From the GLEIF Level 2 relationship file, take ultimate and direct children of the listed LEI. A listed parent
     whose own parent sits above it is not walked upward.
   - Add a **name-family fallback** for issuers with a non-public-parent exception whose legal name carries the
     group brand.
   - Store `group_leis[lei]`.
3. **Group to bonds**, from the weekly FULINS_D files plus daily DLTINS:
   - From **ESMA FIRDS** and **FCA FIRDS**, keep the CFI bond classes (DB/DC/DT/DW) whose issuer LEI is in the
     group, and drop matured ones.
   - Add GLEIF ISIN-map ISINs for the group that FIRDS lacks, but only when TV or FIRDS confirms them as bonds. That
     covers US-only retail notes and venue-LEI misfiles.
   - Add TV-scanner bonds already joined by the Cockpit's current family logic.
4. **Bond master keyed by ISIN**. Each bond carries:
   - Terms from FIRDS first, then TV.
   - A price from TV/IBKR only, otherwise "unpriced".
   - `source` (firds_esma, firds_fca, gleif_map, tv) and `match` (lei, child_lei, name_family).
   - A benchmark flag for amount of at least USD 100M.
5. **Asia domestic bonds stay out of reach** of all three official global sources here. They need the national
   sources from L2: ChinaBond/CFETS, JPX/JSDA, KRX/KOFIA, NSDL/NSE, TPEx and SGX.

## Bulk files (for the owner's download approval; none downloaded)
| File | URL | Size (zipped) | Cadence |
|---|---|---|---|
| GLEIF ISIN-LEI map `isin-lei-20261013T071511.zip` | `https://mapping.gleif.org/api/v2/isin-lei/latest` gives the `downloadLink` (currently `…/isin-lei/51ead4af-2c33-476b-a759-7c076afa10da/download`) | **not advertised** (chunked; HEAD has no Content-Length; ranges unsupported) | daily |
| GLEIF Level 1 golden copy CSV `20261014-0000-gleif-goldencopy-lei2-golden-copy.csv.zip` | `https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest` gives `lei2.full_file.csv.url` | 504,209,266 B (480.9 MB); 3,461,138 records | 3x daily; delta files exist |
| GLEIF Level 2 relationships CSV `…-gleif-goldencopy-rr-golden-copy.csv.zip` | same endpoint, `rr.full_file.csv.url` | 24,477,343 B (23.3 MB); 491,025 relationships | 3x daily |
| GLEIF reporting exceptions CSV (optional) `…-repex-golden-copy.csv.zip` | same endpoint, `repex` | 62,184,684 B (59.3 MB); 6,415,694 records | 3x daily |
| GLEIF MIC-LEI map (venue blacklist) `LEI-MIC-20261012.zip` | `https://mapping.gleif.org/api/v2/mic-lei/latest` | not checked (small) | periodic |
| ESMA FIRDS full debt `FULINS_D_20261010_01of04.zip` … `04of04.zip` | `https://firds.esma.europa.eu/firds/<name>`; listing at `registers.esma.europa.eu/solr/esma_registers_firds_files/select?q=file_type:FULINS&fq=publication_date:[…]` | 17,163,284 + 8,834,606 + 15,500,439 + 10,720,784 B = **52.2 MB** | weekly (Sat) full + daily DLTINS (e.g. `DLTINS_20261013_01of04.zip` 13.1 MB) |
| FCA FIRDS full debt (UK venues) `FULINS_D_20261010_01of03.zip` … `03of03.zip` | `https://data.fca.org.uk/artefacts/FIRDS/<name>`; listing at `api.data.fca.org.uk/fca_data_firds_files?q=…` | 78,028,292 + 75,078,315 + 8,466,464 B = **161.6 MB** | weekly + daily deltas |

## Rate limits and terms observed
- **GLEIF API**: returns no RateLimit headers. 1,718 requests at a 1.1 s gap (about 55/min) gave 0 errors and
  0 HTTP 429s. The brief's figure of about 60/min could not be confirmed (the docs page is JavaScript-only).
  - Page size of 200 works.
  - `filter[isin]` takes a comma-separated list, but it returns LEI records without saying which ISIN matched.
  - There is no batch ISIN listing across LEIs (`/isins?filter[lei]` returns 404).
  - Terms: LEI data is GLEIF open data. The licence of the ISIN-map files is not named on their page, so check the
    LEI Data Terms of Use.
- **ESMA FIRDS Solr**: returns no rate headers.
  - It has a **20 s gateway**: heavy queries return HTTP 504. A server-side date-range filter always timed out, so
    filter maturity on the client.
  - 814 requests at a 1 s or longer gap gave 2 × 504 (retried successfully); the slowest call took 68 s (payload).
  - Reuse is authorised with acknowledgement (ESMA legal notice).
- **OpenFIGI**: `ratelimit-limit: 25` per 60 s with no key, and 10 ISINs per request. 78 requests, no 429s.
- **TradingView scanner**: 209 requests, none throttled.
- Runtime: 44.5 min for the main pass plus 3.3 min for the re-resolve passes, run detached.

## Files and how to re-run
- `probes/gleif_probe.py run` runs the probe; it is resumable because everything is cached. Run it detached with
  nohup. `probes/gleif_probe.py report` prints the tables above.
- Outputs:
  - `state/bond_coverage/gleif_probe_results.json`: per-company metrics, including top issuers, ISIN prefixes and
    the FIGI sample.
  - `state/bond_coverage/gleif_probe_cache.json`: parsed API answers, 14 MB.
  - `state/bond_coverage/gleif_probe.log`.
