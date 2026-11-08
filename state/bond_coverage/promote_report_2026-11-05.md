# Bond-source promotion 2026-11-05 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 528aad9f, 3718 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,985 bonds, pack rows 3,718, losses {'dual_line': 103, 'dropped:missing': 2174, 'matured': 46, 'merged_twin': 1423, 'moved': 34, 'capped': 45, 'listed_child': 3}, unexplained 2208, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41772 rows/entries, md5 2a868eae), lei/company_lei.json (7807 rows/entries, md5 8ca8b036), lei/group_leis.json (7373 rows/entries, md5 cf718ad5), lei/group_listed_children.json (2 rows/entries, md5 bf2e8b33)

- gate: 3 unexplained losses vs the live pack

Candidate: master 46,055 bonds / 3,722 companies (control 45,985 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,722; losses 3837 {'dual_line': 103, 'dropped:missing': 2177, 'matured': 46, 'merged_twin': 1429, 'moved': 34, 'capped': 45, 'listed_child': 3}; FIRDS bonds 31,027, attribution errors 0 (control 0).

### New unexplained losses (3)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,559 | 22,116 | 20,944 |
| China | 448 | 442 | 1,971 | 1,940 |
| India | 205 | 207 | 2,363 | 2,388 |
| Canada | 131 | 135 | 1,027 | 1,031 |
| UK | 130 | 133 | 1,814 | 1,816 |
| Hong Kong | 113 | 112 | 950 | 967 |
| France | 104 | 105 | 2,998 | 3,010 |
| Japan | 101 | 101 | 2,120 | 2,076 |
| Sweden | 100 | 100 | 1,095 | 1,093 |
| Switzerland | 89 | 89 | 1,173 | 1,169 |
| Germany | 87 | 87 | 2,169 | 2,184 |
| Australia | 63 | 65 | 1,037 | 1,052 |
| Norway | 63 | 64 | 894 | 896 |
| Italy | 54 | 54 | 1,216 | 1,218 |
| Spain | 42 | 42 | 518 | 516 |
| Korea | 33 | 33 | 635 | 634 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 26 | 27 | 214 | 213 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->82; HSBA.L 242->243; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 2 unexplained losses vs the live pack

Candidate: master 46,005 bonds / 3,720 companies (control 45,985 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 3853 {'dual_line': 110, 'dropped:missing': 2175, 'matured': 46, 'merged_twin': 1423, 'moved': 33, 'capped': 63, 'listed_child': 3}; FIRDS bonds 30,920, attribution errors 0 (control 0).

### New unexplained losses (2)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**
- BBVA.MC `XS3307266521` 0% 23-MAR-2033: **moved** -> BBVA (registry_code)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,557 | 22,116 | 20,789 |
| China | 448 | 442 | 1,971 | 1,937 |
| Taiwan | 235 | 239 | 1,336 | 1,357 |
| India | 205 | 207 | 2,363 | 2,388 |
| Canada | 131 | 135 | 1,027 | 1,154 |
| UK | 130 | 132 | 1,814 | 1,813 |
| Hong Kong | 113 | 111 | 950 | 965 |
| France | 104 | 105 | 2,998 | 3,002 |
| Japan | 101 | 101 | 2,120 | 2,069 |
| Sweden | 100 | 100 | 1,095 | 1,094 |
| Switzerland | 89 | 89 | 1,173 | 1,166 |
| Germany | 87 | 87 | 2,169 | 2,180 |
| Australia | 63 | 65 | 1,037 | 1,049 |
| Norway | 63 | 64 | 894 | 897 |
| Italy | 54 | 54 | 1,216 | 1,213 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 41 | 518 | 515 |
| Korea | 33 | 33 | 635 | 632 |
| Netherlands | 26 | 26 | 214 | 213 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->82; HSBA.L 242->243; SIE.DE 45->45; AVB 15->16; EQR 14->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53845 rows/entries, md5 cc2bcab5), ibkr_giants.json (259013 rows/entries, md5 817906b5)

- gate: 4 unexplained losses vs the live pack

Candidate: master 46,113 bonds / 3,720 companies (control 45,985 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,720; losses 4023 {'dual_line': 64, 'dropped:missing': 2174, 'matured': 46, 'merged_twin': 1500, 'capped': 198, 'moved': 38, 'listed_child': 3}; FIRDS bonds 30,895, attribution errors 0 (control 0).

### New unexplained losses (4)

- 005490.KS `US73730EAE32` 5.875% 17-JAN-2033: **moved** -> PKX (tv_family)
- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,562 | 1,559 | 22,116 | 20,970 |
| China | 448 | 442 | 1,971 | 1,965 |
| Taiwan | 235 | 235 | 1,336 | 1,338 |
| India | 205 | 207 | 2,363 | 2,388 |
| Canada | 131 | 134 | 1,027 | 1,012 |
| UK | 130 | 132 | 1,814 | 1,820 |
| Hong Kong | 113 | 112 | 950 | 943 |
| France | 104 | 105 | 2,998 | 3,005 |
| Japan | 101 | 101 | 2,120 | 2,091 |
| Switzerland | 89 | 89 | 1,173 | 1,172 |
| Germany | 87 | 87 | 2,169 | 2,183 |
| Australia | 63 | 65 | 1,037 | 1,051 |
| Norway | 63 | 64 | 894 | 901 |
| Italy | 54 | 54 | 1,216 | 1,213 |
| Singapore | 48 | 48 | 304 | 303 |
| Spain | 42 | 42 | 518 | 544 |
| Korea | 33 | 33 | 635 | 636 |
| Netherlands | 26 | 27 | 214 | 215 |
| Denmark | 25 | 25 | 694 | 695 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 281->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 95->95; BMW.DE 87->82; HSBA.L 242->243; SIE.DE 45->45; AVB 15->15; EQR 14->13; 600036.SS 6->6; ROL 1->1

