# Lane SOV_B — who holds each government's debt, and who owns whom  (bonds-dashboard)
Read first: ../../SOVEREIGN_DEBT_STATE.md (contract, rules, core ISO list). Repo root for this lane: `Trading View/bonds-dashboard`.
Report: state/LANE_SOV_B.md (≤ 40 lines). Do not edit shared files. Lane A writes `pipeline/sovereign/common.py` (ISO maps,
cached GET, meta builder) at the same time — if it exists when you start, import it; if not, write your helpers in
`pipeline/sovereign/holders_common.py` and the main session reconciles.

## Deliverables
1. `pipeline/sovereign/holders.py` → `web/data/sovereign/holders.json` per contract (6 holder types: central bank, domestic
   banks, domestic non-banks, foreign official, foreign banks, foreign non-banks; plus domestic/foreign totals; quarterly
   history; yoy). Sources, in priority order, with the chosen one recorded per country in `source`:
   - IMF Sovereign Debt Investor Base (Arslanalp & Tsuda; advanced economies + emerging markets, quarterly, exactly these 6
     types in USD bn and %). Find the CURRENT download (IMF Data portal dataset or the Excel behind the "Tracking Global
     Demand for Advanced Economy / Emerging Market Sovereign Debt" pages; try `https://api.imf.org/external/sdmx/2.1/dataflow`
     for a flow with "Investor" in its name first, then the publication pages). Record the URL and date; parse once, cache the
     raw file in data/sovereign/raw/. If it cannot be fetched without a login, say so and fall back per country below.
   - Eurostat `gov_10dd_ggd` (JSON-stat; dimensions freq, na_item=GD, sector=S13, sector2 = HOLDER sector: S121 central bank,
     S122_S123 banks, S124-S129 other financial, S11_S14_S15 non-financial + households, S2 rest of world (check the exact
     code in the dimension list), unit MIO_EUR + PC_GDP, maturity TOTAL) → EU core members DE FR IT ES NL FI DK SE PL (+ NO
     if present). Annual; use as the domestic-type split and as the cross-check for the IMF set.
   - United States: Treasury Bulletin ownership (OFS-2) is PDF/xlsx and awkward — build the US split from: FiscalData
     debt_to_penny (intragov = government accounts), NY Fed SOMA (`https://markets.newyorkfed.org/api/soma/summary.json`,
     Treasuries held by the Fed), TIC foreign total and foreign official (mfh.txt "Foreign Official" line), remainder =
     domestic private (banks + non-banks together if no finer split; mark the basis).
   - Japan / UK / others outside the IMF set: BoJ flow-of-funds and UK DMO/ONS are allowed as official statistics if a
     no-login CSV/JSON exists; otherwise leave the country with domestic/foreign only from IMF/BIS and note it.
2. `pipeline/sovereign/bilateral.py` → `web/data/sovereign/bilateral.json` per contract:
   - US Treasuries: TIC `https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/mfh.txt` (current 13
     months, incl. "Grand Total", "Of which: For. Official", "Treasury Bills") and `mfhhis01.txt` (history by year). Parse the
     fixed-width text robustly (country names with spaces; "Of which" lines; footnotes). Map country names → ISO3
     (Cayman Islands CYM, Luxembourg LUX, Belgium BEL, Ireland IRL … keep all ~40 lines; "All Other" as OTH).
   - Every other issuer: IMF Portfolio Investment Positions by Counterpart Economy (flow `PIP`, the CPIS successor) via the
     SDMX 2.1 API at `https://api.imf.org/external/sdmx/2.1/` — fetch the datastructure for PIP first, find the dimensions
     for holder economy, counterpart (issuer) economy, instrument = debt securities (long-term), and SECTOR OF ISSUER if it
     exists (general government); pull the latest two year-ends for the core 22 as issuers and as holders. If the issuer-
     sector split is absent, ship "all debt securities" and say so in meta.notes + `instrument`.
   - EM debtors (IND, CHN as creditor; also POL if present): World Bank IDS creditor-country split, e.g.
     `https://api.worldbank.org/v2/sources/6/country/<ISO3>/series/DT.DOD.BLAT.CD/counterpart-area/all/time/YR2023?format=json`
     (bilateral by creditor; counterpart 730 = China). Add as edges with instrument "loans_bilateral".
   Edges carry holder, issuer, usd_bn, period, source, instrument, sector; holders_of / holdings_by are the top-15 lists with
   12m change where two periods exist.
3. Tests `tests/test_sovereign_holders.py`: TIC fixed-width parser on a saved mfh.txt fixture (Japan, China, UK, Cayman, the
   Grand Total and Foreign Official lines), Eurostat JSON-stat index arithmetic on a saved small response, share sums = 100 ± 0.5.
4. Run for real; write the numbers in the report: US (foreign ≈ $9 tn, Japan ≈ $1.2 tn, China ≈ $0.7 tn, Fed share, intragov),
   Japan (BoJ ≈ 45–50% if the IMF set is live), Italy (foreign ≈ 25–30%), one EM. Say what each country's numbers come from
   and the as-of date; list countries with NO holder split.

## Traps
- IMF's old `dataservices.imf.org` SDMX_JSON API was retired in 2025 — use api.imf.org/external/sdmx/2.1 or the DataMapper.
- TIC "China, Mainland" vs "Hong Kong" separate; Belgium/Luxembourg/Cayman are custodial, label them so (`custodial: true`).
- Cache every raw response in data/sovereign/raw/<source>_<date>.<ext>; polite (one request per second to a host).
- No absolute local paths or vendor/client names in repo files. Python 3.13 at the path run_all.sh uses.
