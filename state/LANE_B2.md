# LANE B2 - APAC bond registries (bond-coverage engagement), 2026-10-14

Files (all new; no shared file edited):
- pipeline/apac_bonds.py - one fetcher per market -> data/bond_sources/<market>.json (common row contract, price null)
- tests/test_apac_bonds.py + tests/fixtures/apac/{taiwan_india,china_hk_jp_sg}.json (recorded 2026-10-14)
- state/bond_coverage/B2_apac_state.md - checkpoint / resume notes; raw cache state/bond_coverage/apac_cache/<m>/

Run: python3 pipeline/apac_bonds.py taiwan|india|china|hongkong|japan|singapore|all [--offline]
Tests: python3 -m pytest -q tests/test_apac_bonds.py -> 23 passed (offline)

Results (live bonds / Cockpit companies joined, home market vs baseline):
- Taiwan   TPEx OpenAPI bond_ISSBD2-10 + intl lists   3,679 / 235 TW (baseline 2); TSMC 79 bonds; ISIN derived
- India    Bond Central api (SEBI database)             15,439 / 192 (baseline 22); HDFCBANK 39, LT 4
- China    SSE + SZSE lists (PARTIAL, crawl running)    7,818 / 412 (baseline 13); SZSE CBs 135/138 joined
- HongKong HKEX debt list + quote records               1,311 / 51 HK + 16 China A-share parents (baseline 32)
- Japan    JPX TOKYO PRO-BOND list                      72 / 3 (JPX Group + 2 foreign); TSE lists no CBs
- Singapore SGX retailbonds                             15 / 4 (baseline 7, mostly wholesale bonds absent)
- Korea    BLOCKED: KRX data portal needs login; FSC data.go.kr needs key (owner sign-up, KOGL-2)
- Australia nothing public (ASX debt list absent; ReferencePoint gated)

Join methods: TW IssuerCode = stock code (+ FHC subsidiary -> parent table); IN ISIN[:7] = equity ISIN[:7]
(TV scanner) + exact-name fallback; CN issuer legal name = SSE list / SZSE profile full name, SZSE CB conversion
stock code, SZSE short-name core (3+ chars, flag abbr_match); HK/JP/foreign Formosa: eu_bonds.match_strict.

Open issues:
- China crawl still running (logs/apac_bonds_china.log; SSE throttles to ~12 s/page): corporate 178/842 pages,
  private 0/1142, ~6 h; it rewrites china.json at the end. Interbank (CFETS) not covered: list 403s after 2 calls,
  details redact issuer/ISIN/coupon. PetroChina/CATL: 0 so far (interbank MTNs / none on exchanges).
- Subsidiary -> parent mapping only for Taiwan; China/HK finance vehicles (Sinopec Group, State Grid) unjoined.
- Licences: TPEx = OGDL v1 (attribution); Bond Central none stated; SSE/SZSE/HKEX/JPX/SGX site terms -> owner.
- Registries that publish prices (ignored): TPEx, SSE/SZSE, HKEX, SGX. Bond Central / JPX TPBM: none.
- Bulk files listed, not downloaded: HKEX ListOfSecurities.xlsx (1.36 MB, not needed); JSDA ES csv (consent).
- HK uses the public widget token embedded in the HKEX page (no login); owner may want to confirm.
