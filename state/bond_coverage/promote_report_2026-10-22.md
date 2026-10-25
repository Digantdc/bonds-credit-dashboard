# Bond-source promotion 2026-10-22 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 31d99ba7, 3718 rows; web_public equal: False). Control (the sources live before this run, no candidate): 47,640 bonds, pack rows 3,723, losses {'dropped:missing': 1883, 'merged_twin': 329, 'matured': 41, 'moved': 15, 'dual_line': 102, 'capped': 14, 'listed_child': 1}, unexplained 1898, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41740 rows/entries, md5 df007dee), lei/company_lei.json (7800 rows/entries, md5 dd580d14), lei/group_leis.json (7365 rows/entries, md5 b1d8519f), lei/group_listed_children.json (2 rows/entries, md5 3bc6323c)

- gate: 4 unexplained losses vs the live pack

Candidate: master 47,652 bonds / 3,724 companies (control 47,640 bonds / 3,723 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,724; losses 2391 {'dropped:missing': 1886, 'merged_twin': 332, 'matured': 41, 'moved': 16, 'dual_line': 102, 'capped': 13, 'listed_child': 1}; FIRDS bonds 31,077, attribution errors 0 (control 0).

### New unexplained losses (4)

- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- LAC.TO `US53680QAA67` 1.75% 15-JAN-2027: **moved** -> LAR.TO (lei_group)
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,562 | 22,978 | 22,444 |
| China | 454 | 452 | 1,980 | 1,997 |
| Taiwan | 236 | 236 | 1,352 | 1,347 |
| India | 204 | 203 | 2,405 | 2,377 |
| Canada | 135 | 133 | 1,050 | 1,026 |
| UK | 131 | 131 | 1,810 | 1,814 |
| Hong Kong | 111 | 113 | 977 | 958 |
| France | 104 | 104 | 3,003 | 3,001 |
| Japan | 101 | 101 | 2,124 | 2,123 |
| Sweden | 99 | 100 | 1,099 | 1,094 |
| Switzerland | 89 | 89 | 1,017 | 1,183 |
| Germany | 87 | 88 | 2,188 | 2,176 |
| Australia | 64 | 63 | 1,052 | 1,039 |
| Norway | 64 | 63 | 900 | 897 |
| Italy | 54 | 54 | 1,227 | 1,226 |
| Singapore | 48 | 48 | 306 | 307 |
| Poland | 28 | 28 | 140 | 138 |
| Netherlands | 26 | 26 | 214 | 215 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->96; BMW.DE 93->87; HSBA.L 242->242; SIE.DE 45->45; AVB 17->15; EQR 12->14; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3682 rows/entries, md5 4e080ab9)

- gate: 2 unexplained losses vs the live pack

Candidate: master 47,644 bonds / 3,723 companies (control 47,640 bonds / 3,723 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,723; losses 2422 {'dropped:missing': 1885, 'merged_twin': 329, 'matured': 40, 'moved': 15, 'dual_line': 136, 'capped': 16, 'listed_child': 1}; FIRDS bonds 31,041, attribution errors 0 (control 0).

### New unexplained losses (2)

- 2891.TW `TW000F012CK3` 9% 21-OCT-2026: **dropped:missing**
- 5880.TW `TW000G124416` 0.42% 29-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,562 | 22,978 | 22,298 |
| China | 454 | 451 | 1,980 | 1,995 |
| Taiwan | 236 | 236 | 1,352 | 1,351 |
| India | 204 | 203 | 2,405 | 2,377 |
| Canada | 135 | 133 | 1,050 | 1,165 |
| UK | 131 | 131 | 1,810 | 1,815 |
| Hong Kong | 111 | 113 | 977 | 956 |
| Japan | 101 | 101 | 2,124 | 2,123 |
| Sweden | 99 | 100 | 1,099 | 1,095 |
| Switzerland | 89 | 89 | 1,017 | 1,181 |
| Germany | 87 | 88 | 2,188 | 2,173 |
| Australia | 64 | 63 | 1,052 | 1,039 |
| Norway | 64 | 63 | 900 | 898 |
| Italy | 54 | 54 | 1,227 | 1,226 |
| Korea | 33 | 33 | 642 | 641 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 215 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->96; BMW.DE 93->87; HSBA.L 242->242; SIE.DE 45->45; AVB 17->15; EQR 12->14; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53669 rows/entries, md5 e0e66d68), ibkr_giants.json (262893 rows/entries, md5 edaebb6a)

- gate: 14 unexplained losses vs the live pack

Candidate: master 47,638 bonds / 3,722 companies (control 47,640 bonds / 3,723 rows: the sources as they stood when this unit was judged); pack rows 3,718 (live) -> 3,722; losses 2473 {'dropped:missing': 1891, 'merged_twin': 357, 'moved': 21, 'dual_line': 102, 'matured': 33, 'capped': 68, 'listed_child': 1}; FIRDS bonds 31,012, attribution errors 0 (control 0).

### New unexplained losses (14)

- 0012.HK `XS0693971235` 5.2% 20-OCT-2026: **dropped:missing**
- 015760.KS `US50064YAW30` 4.5% 16-JUN-2031: **moved** -> KEP (tv_family)
- 047050.KS `US736918AA16` 5.125% 29-JUN-2031: **moved** -> PKX (tv_family)
- 0883.HK `CND1000BFVJ9` 1.37% 21-OCT-2026: **dropped:missing**
- 1171.HK `CND1000BB9C2` 1.39% 21-OCT-2026: **dropped:missing**
- 1788.HK `XS3213413571` 3.91% 20-OCT-2026: **dropped:missing**
- 1928.HK `US80007RAD70` 5.4% 08-AUG-2028: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 7532.T `JP363965AMA4` 0.13% 21-OCT-2026: **dropped:missing**
- ERO.TO `US296006AA71` 6.5% 15-FEB-2030: **moved** -> ERO (tv_family)
- HIFS `US433323PB29` 3.6% 21-OCT-2026: **dropped:missing**
- HIFS `US433323PG16` 3.7% 21-OCT-2026: **dropped:missing**
- XP `XS3359681239` 4.2% 20-OCT-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,553 | 1,562 | 22,978 | 22,444 |
| China | 454 | 451 | 1,980 | 1,995 |
| Taiwan | 236 | 236 | 1,352 | 1,347 |
| India | 204 | 203 | 2,405 | 2,377 |
| Canada | 135 | 132 | 1,050 | 1,021 |
| UK | 131 | 131 | 1,810 | 1,815 |
| Hong Kong | 111 | 113 | 977 | 953 |
| Japan | 101 | 101 | 2,124 | 2,123 |
| Sweden | 99 | 100 | 1,099 | 1,095 |
| Switzerland | 89 | 89 | 1,017 | 1,181 |
| Germany | 87 | 88 | 2,188 | 2,173 |
| Australia | 64 | 63 | 1,052 | 1,040 |
| Norway | 64 | 63 | 900 | 898 |
| Italy | 54 | 54 | 1,227 | 1,226 |
| Korea | 33 | 33 | 642 | 639 |
| Poland | 28 | 28 | 140 | 139 |
| Netherlands | 26 | 26 | 214 | 215 |
| Denmark | 25 | 25 | 693 | 694 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 282->281; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 99->96; BMW.DE 93->87; HSBA.L 242->242; SIE.DE 45->45; AVB 17->15; EQR 12->14; 600036.SS 6->6; ROL 1->1

