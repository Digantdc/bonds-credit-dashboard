# B5 QA - bond master with FIRDS vs the published pack v1 (2026-10-15)

Verdict: **PASS** - 0 unexplained losses, 0 FIRDS attribution errors. firds.json is LIVE in data/bond_sources/; bond_master.py + export_company_pack.py re-run (pack 2,841 -> 3,690 rows, 5.79 -> 7.35 MB). Gate: `python3 -I pipeline/bond_qa.py` (baseline = state/bond_coverage/company_bonds.published_2026-10-14.json; full JSON in B5_qa.json).

## What was wrong and what changed

- firds_bonds.py: GLEIF groups kept LISTED children (Sunoco LP in Energy Transfer's group, LG Energy Solution in LG Chem's, Hongkong Land in Jardine's, Versant in Comcast's) and firds.json carried each bond under parent AND child; bond_master broke the tie alphabetically (ET < SUN). Now a child LEI that is another Cockpit company's LEI leaves the parent's group with its subtree unless the symbols are lines of one company (dup_lines): 173 groups, 1,252 LEIs; rows tagged child_of; data/group_listed_children.json records it. Gap rows that IBKR files under another company are dropped (RTX 7.1% 2027 -> CARR).
- bond_master.py company rule: TV family > registry > IBKR as before FIRDS (first Cockpit symbol wins, so a conflict never drops a bond); FIRDS re-files a bond only onto a listed child (FMX -> KOF, 2 bonds); FIRDS naming another line of the same company keeps the pre-FIRDS line (NGG, BIDU, 600036.SS, CDE.TO, SKM); other disagreements keep the pre-FIRDS company and are logged (39 bonds, below). FIRDS-only bonds: strongest link, then the company's home line, then market cap.
- FIRDS issue size 0 = not reported (was read as < USD 50M: ROL, Apple, Enel, Vodafone hybrids dropped).
- Name-and-size same-company pairs are vetoed when both LEIs are known, differ and are unrelated (CNQ.TO ~ CM filed Canadian Natural's bonds under CIBC).
- lei_overrides.json blocks 0133.HK, 6785.T, 0934.HK, BBBY (wrong automatic LEIs: CMB, Suzuki Motor, Sinopec Group, old BBBY).
- Without firds.json the new code reproduces v1 byte-for-byte (2,841/2,841 rows) at as_of 2026-10-14; the 17 'drops' of the no-FIRDS re-run were bonds maturing 2026-10-15 (not company_lei/group_leis: bond_master never read them).
- Pack cap (80 shown): register-only (FIRDS-only) bonds fill last, after bonds a broker/exchange also lists.

## Losses vs v1 (bond ids no longer shown on the v1 company)

314 bonds at 110 companies: {'merged_twin': 95, 'matured': 17, 'capped': 200, 'listed_child': 2}; unexplained **0**.
- matured: bond matured 2026-10-15. merged_twin: same coupon/maturity/currency line pair (144A/Reg S, registered or exchange-offer twin, e.g. Apache/APA notes) now one bond shown under the other line's ISIN (FIRDS supplied the official line). capped: still counted in n_all, outside the 80 shown (bigger known-size bonds rank first). listed_child: re-filed to the listed subsidiary.

**matured** (17): 1303.TW TW000B401DK0 0.75% 15-OCT-2026; 600029.SS SH:110075 0.2% 15-OCT-2026; AKTIA.HE XS2399231948 0.25% 15-OCT-2026; AVB US05348EAY59 2.9% 15-OCT-2026; BDC XS1500600280 4.125% 15-OCT-2026; CCNE US126128AA57 5.75% 15-OCT-2026; CCSI US20848VAA35 6% 15-OCT-2026; DBD US253651AH65 8.5% 15-OCT-2026; ENB FINRA:ENB4412481 3.375% 15-OCT-2026; HBR.L US411618AB75 5.5% 15-OCT-2026; IRFC.NS INE053F08304 7.23% 15-OCT-2026; IRFC.NS INE053F08312 7.41% 15-OCT-2026; NPO US29355XAF42 5.75% 15-OCT-2026; OXY US674599DN25 7.5% 15-OCT-2026; TIGO US600814AP20 6.625% 15-OCT-2026; VTR US92277GAJ67 3.25% 15-OCT-2026; XIFR US65342QAL68 3.875% 15-OCT-2026

**listed_child** (2): FMX MX91KO0000D5 7.35% 28-JAN-2028 -> KOF; FMX US191241AF58 5.25% 26-NOV-2043 -> KOF

**merged_twin** (95 bonds / 73 cos): APA 7, RELIANCE.NS 4, DIS 3, RTX 3, BHP.AX 2, CHTR 2, CLF 2, COP 2, GLP 2, KMI 2, SMG 2, SUN 2, TDG 2, 0992.HK 1, 1024.HK 1, 1128.HK 1, 1918.HK 1, 2282.HK 1, 3690.HK 1, 4755.T 1, 6287.T 1, AA 1, ABX.TO 1, ADM 1, AES 1, AMC 1, AMX 1, APTV 1, ARCO 1, ARI 1, BDC 1, BMY 1, BUD 1, BZH 1, CCS 1, CI 1, CMP 1, CNP 1, DTE 1, ENB 1, ENR 1, FE 1, FUN 1, GEO 1, HLN.L 1, HLT 1, HROW 1, IIFL.NS 1, LUMN 1, MPC 1, MTCH 1, NI 1, NIC.AX 1, NRG 1, NXPI 1, OKE 1, PAM 1, PEP 1, PH 1, POR 1, PPC 1, PTEN 1, QVCG 1, RSG 1, SBB-B.ST 1, SHW 1, SKYD 1, STLD 1, TV 1, UNP 1, UU..L 1, VMC 1, VVV 1

**capped** (200 bonds / 23 cos): UCG.MI 40, NGG 35, SBNOR.OL 34, 8306.T 11, RY 11, EXC 9, TSM 7, DE 6, ENGI.PA 6, MBG.DE 6, BRK-A 5, SAMMAANCAP.NS 5, 2317.TW 4, AEP 4, D 4, ENB 4, ENEL.MI 2, PBB.DE 2, 2881.TW 1, 9020.T 1, 9432.T 1, CMCSA 1, NTPC.NS 1

Rows whose shown count or n_all fell: only the matured ones (HBR.L, XIFR, OXY, 1303.TW, CCNE, CCSI, NPO; 600029.SS row gone: its one convertible matured) and POR 7 -> 6 (an IBKR 144A line = the TradingView bond's twin, no longer double-counted).

## FIRDS attribution

- 32,307 bonds carry a FIRDS line; errors **0** (issuer LEI outside the holder's group when FIRDS decided, or a listed child's issuer sitting with its listed parent).
- Warnings, TradingView family decides (bonds build family join, unchanged here): ANA.MC holds ANE.MC's (4), ENEL.MI holds ENIC's (2), FMX holds KOF's (3), LVS holds 1928.HK's (4), SAN holds BSAC's (1).
- Kept against FIRDS (pre-FIRDS company kept, review list in B4_conflicts.json by '...:firds_disagrees', 39 bonds): APC (FIRDS: OXY) 8, SKYD (FIRDS: PSKY) 7, AVB (FIRDS: EQR,VMRK) 4, H78.SI (FIRDS: J36.SI) 4, 1788.HK (FIRDS: 2611.HK,601211.SS) 3, VTRS (FIRDS: PFE) 2, RNWH.L (FIRDS: RNW) 2, CATY (FIRDS: 2882.TW) 1, 6287.T (FIRDS: BALD-B.ST) 1, WMB (FIRDS: D) 1, D (FIRDS: ENB,ENB.TO) 1, CEG (FIRDS: EXC) 1, HOS (FIRDS: HLX) 1, DOW (FIRDS: PRU) 1, WBS (FIRDS: SAN) 1, SKYD (FIRDS: WBD) 1.
- 192 FIRDS bonds sit where TV/registry/IBKR placed them although FIRDS names another group (incl. the list above; e.g. TV family 'APC' = ARKO holds Anadarko's notes - a TV family-join issue, not FIRDS).

## Before / after by market (pack rows with bonds; bonds = n_all)

| Market | Rows v1 | Rows now | Bonds v1 | Bonds now |
|---|---:|---:|---:|---:|
| United States | 1,307 | 1,532 | 16,068 | 21,343 |
| China | 450 | 449 | 1,807 | 1,875 |
| Taiwan | 234 | 236 | 1,293 | 1,301 |
| India | 197 | 204 | 2,348 | 2,455 |
| Canada | 42 | 132 | 456 | 1,053 |
| UK | 95 | 130 | 1,127 | 1,889 |
| Hong Kong | 56 | 119 | 349 | 662 |
| France | 89 | 103 | 1,271 | 3,011 |
| Japan | 39 | 101 | 1,101 | 1,492 |
| Sweden | 32 | 99 | 437 | 986 |
| Switzerland | 51 | 89 | 558 | 1,128 |
| Germany | 74 | 87 | 1,487 | 2,179 |
| Norway | 24 | 64 | 365 | 687 |
| Australia | 38 | 62 | 445 | 1,096 |
| Italy | 15 | 54 | 292 | 1,134 |
| Singapore | 11 | 48 | 73 | 282 |
| Spain | 18 | 40 | 235 | 519 |
| Finland | 29 | 31 | 198 | 447 |
| Korea | 7 | 31 | 78 | 378 |
| Poland | 5 | 28 | 19 | 98 |
| Netherlands | 13 | 26 | 86 | 204 |
| Denmark | 15 | 25 | 226 | 585 |
| **All** | 2,841 | 3,690 | 30,319 | 44,804 |

## Spot checks (n_all v1 -> now, shown now, sources now)

- CRWV: 7 -> 9 (shown 9) {'ibkr': 4, 'firds': 3, 'tv': 2}
- F: 279 -> 280 (shown 80) {'ibkr': 161, 'tv': 117, 'firds': 2}
- SUN: 25 -> 25 (shown 25) {'firds': 15, 'tv': 8, 'ibkr': 2}
- ET: 54 -> 64 (shown 64) {'tv': 46, 'firds': 16, 'ibkr': 2}
- 373220.KS: 17 -> 17 (shown 17) {'tv': 8, 'ibkr': 5, 'firds': 4}
- 051910.KS: 0 -> 7 (shown 7) {'firds': 7}
- H78.SI: 20 -> 20 (shown 20) {'ibkr': 13, 'firds': 4, 'tv': 3}
- J36.SI: 0 -> 0 (shown 0) 
- VSNT: 1 -> 1 (shown 1) {'firds': 1}
- CMCSA: 79 -> 81 (shown 80) {'tv': 70, 'firds': 7, 'ibkr': 3, 'tpex': 1}
- NGG: 68 -> 115 (shown 80) {'firds': 63, 'ibkr': 48, 'tv': 4}
- 7203.T: 26 -> 102 (shown 80) {'firds': 76, 'tv': 26}
- BMW.DE: 19 -> 87 (shown 80) {'firds': 68, 'tv': 19}
- HSBA.L: 141 -> 243 (shown 80) {'tv': 131, 'firds': 104, 'tpex': 8}
- SIE.DE: 46 -> 46 (shown 46) {'tv': 39, 'ibkr': 7}
- AVB: 16 -> 16 (shown 16) {'tv': 12, 'firds': 4}
- 600036.SS: 2 -> 6 (shown 6) {'firds': 6}
- ROL: 1 -> 1 (shown 1) {'firds': 1}
