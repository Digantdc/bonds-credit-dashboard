# Bond-source promotion 2026-11-06 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 d9e59e8b, 3718 rows; web_public equal: True). Control (the sources live before this run, no candidate): 46,046 bonds, pack rows 3,721, losses {'dual_line': 13, 'merged_twin': 175, 'dropped:missing': 273, 'moved': 75, 'capped': 37, 'matured': 6}, unexplained 348, FIRDS attribution errors 1.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41772 rows/entries, md5 2a868eae), lei/company_lei.json (7807 rows/entries, md5 8ca8b036), lei/group_leis.json (7373 rows/entries, md5 cf718ad5), lei/group_listed_children.json (2 rows/entries, md5 bf2e8b33)

- gate: 3 unexplained losses vs the live pack

Candidate: master 46,112 bonds / 3,725 companies (control 46,046 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,725; losses 592 {'dual_line': 13, 'merged_twin': 181, 'capped': 41, 'dropped:missing': 276, 'moved': 75, 'matured': 6}; FIRDS bonds 31,022, attribution errors 1 (control 1).

### New unexplained losses (3)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,558 | 20,904 | 20,959 |
| China | 442 | 443 | 1,937 | 1,938 |
| Taiwan | 235 | 235 | 1,336 | 1,335 |
| India | 207 | 208 | 2,388 | 2,433 |
| Canada | 135 | 136 | 1,030 | 1,030 |
| UK | 132 | 133 | 1,813 | 1,799 |
| Hong Kong | 111 | 115 | 965 | 984 |
| France | 105 | 105 | 3,002 | 3,011 |
| Japan | 101 | 101 | 2,076 | 2,080 |
| Sweden | 100 | 99 | 1,094 | 1,092 |
| Switzerland | 89 | 89 | 1,166 | 1,167 |
| Germany | 87 | 87 | 2,180 | 2,187 |
| Australia | 65 | 65 | 1,049 | 1,052 |
| Norway | 64 | 64 | 897 | 895 |
| Italy | 54 | 54 | 1,213 | 1,217 |
| Singapore | 48 | 48 | 303 | 304 |
| Spain | 42 | 42 | 516 | 515 |
| Korea | 33 | 33 | 632 | 635 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 27 | 26 | 215 | 213 |
| Denmark | 25 | 25 | 694 | 692 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 82->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 2 unexplained losses vs the live pack

Candidate: master 46,066 bonds / 3,724 companies (control 46,046 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,724; losses 648 {'dual_line': 64, 'merged_twin': 175, 'dropped:missing': 274, 'capped': 46, 'moved': 76, 'listed_child': 7, 'matured': 6}; FIRDS bonds 30,916, attribution errors 0 (control 1).

### New unexplained losses (2)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**
- BBVA.MC `XS3307266521` 0% 23-MAR-2033: **moved** -> BBVA (registry_code)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,556 | 20,904 | 20,803 |
| China | 442 | 442 | 1,937 | 1,934 |
| Taiwan | 235 | 239 | 1,336 | 1,356 |
| India | 207 | 208 | 2,388 | 2,433 |
| Canada | 135 | 136 | 1,030 | 1,153 |
| UK | 132 | 132 | 1,813 | 1,796 |
| Hong Kong | 111 | 115 | 965 | 983 |
| France | 105 | 105 | 3,002 | 3,005 |
| Japan | 101 | 101 | 2,076 | 2,073 |
| Sweden | 100 | 99 | 1,094 | 1,093 |
| Switzerland | 89 | 89 | 1,166 | 1,164 |
| Germany | 87 | 87 | 2,180 | 2,183 |
| Australia | 65 | 65 | 1,049 | 1,050 |
| Norway | 64 | 64 | 897 | 896 |
| Italy | 54 | 54 | 1,213 | 1,212 |
| Spain | 42 | 41 | 516 | 514 |
| Korea | 33 | 33 | 632 | 633 |
| Netherlands | 27 | 26 | 215 | 215 |
| Denmark | 25 | 25 | 694 | 692 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 82->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53845 rows/entries, md5 cc2bcab5), ibkr_giants.json (259013 rows/entries, md5 817906b5)

- gate: 12 unexplained losses vs the live pack

Candidate: master 46,173 bonds / 3,722 companies (control 46,046 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,722; losses 900 {'dual_line': 53, 'capped': 226, 'merged_twin': 255, 'moved': 87, 'dropped:missing': 273, 'matured': 6}; FIRDS bonds 30,890, attribution errors 1 (control 1).

### New unexplained losses (12)

- 005490.KS `US73730EAH62` 4.5% 16-JAN-2031: **moved** -> PKX (tv_family)
- 005490.KS `US73730EAE32` 5.875% 17-JAN-2033: **moved** -> PKX (tv_family)
- 015760.KS `XS3219365635` 4% 04-MAY-2031: **moved** -> KEP (ibkr_family)
- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- AVB `US26884ABH59` 4% 01-AUG-2047: **moved** -> EQR (ibkr_family)
- DKL `US24665FAG72` 6.875% 01-JUN-2034: **moved** -> DK (ibkr_family:firds_disagrees)
- OXY `US674599DU67` 7.95% 15-APR-2029: **moved** -> APC (ibkr_family:firds_disagrees)
- OXY `US674599DX07` 7.5% 01-NOV-2096: **moved** -> APC (ibkr_family:firds_disagrees)
- SKYD `US92553PAZ53` 4.85% 15-DEC-2034: **moved** -> PSKY (ibkr_family:firds_disagrees)
- SKYD `US92553PAC68` 6.75% 05-OCT-2037: **moved** -> PSKY (ibkr_family:firds_disagrees)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,558 | 20,904 | 20,983 |
| China | 442 | 442 | 1,937 | 1,963 |
| Taiwan | 235 | 235 | 1,336 | 1,337 |
| India | 207 | 208 | 2,388 | 2,433 |
| Canada | 135 | 135 | 1,030 | 1,011 |
| UK | 132 | 132 | 1,813 | 1,803 |
| Hong Kong | 111 | 115 | 965 | 960 |
| France | 105 | 105 | 3,002 | 3,008 |
| Japan | 101 | 101 | 2,076 | 2,096 |
| Sweden | 100 | 99 | 1,094 | 1,094 |
| Switzerland | 89 | 89 | 1,166 | 1,170 |
| Germany | 87 | 87 | 2,180 | 2,186 |
| Australia | 65 | 65 | 1,049 | 1,052 |
| Norway | 64 | 64 | 897 | 900 |
| Italy | 54 | 54 | 1,213 | 1,212 |
| Spain | 42 | 42 | 516 | 543 |
| Korea | 33 | 33 | 632 | 636 |
| Netherlands | 27 | 26 | 215 | 215 |
| Denmark | 25 | 25 | 694 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->94; BMW.DE 82->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->15; EQR 12->13; 600036.SS 6->6; ROL 1->1

