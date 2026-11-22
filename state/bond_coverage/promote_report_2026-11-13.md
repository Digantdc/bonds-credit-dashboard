# Bond-source promotion 2026-11-13 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 f7fa4aca, 3721 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,728 bonds, pack rows 3,713, losses {'dropped:missing': 1834, 'merged_twin': 257, 'matured': 66, 'moved': 11, 'dual_line': 113, 'dropped:under_usd50m': 143, 'capped': 20}, unexplained 1988, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (42203 rows/entries, md5 b3d4cd73), lei/company_lei.json (7843 rows/entries, md5 522966be), lei/group_leis.json (7398 rows/entries, md5 7d6ca11d), lei/group_listed_children.json (2 rows/entries, md5 2a8b7b17)

- gate: 21 unexplained losses vs the live pack

Candidate: master 45,985 bonds / 3,724 companies (control 45,728 bonds / 3,713 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,724; losses 2481 {'dropped:missing': 1853, 'merged_twin': 267, 'matured': 65, 'moved': 12, 'dual_line': 104, 'dropped:under_usd50m': 144, 'capped': 35, 'listed_child': 1}; FIRDS bonds 31,111, attribution errors 0 (control 0).

### New unexplained losses (21)

- AFG `US0259328807` 5.125% 15-DEC-2059: **dropped:missing**
- AFG `US0259328641` 4.5% 15-SEP-2060: **dropped:missing**
- AGM `US31424W6J60` 3.93% 13-JAN-2031: **dropped:missing**
- AGM `US31428JVY09` 5.23% 27-OCT-2031: **dropped:missing**
- AQN `US29164RAA95` 6.7% 15-NOV-2033: **dropped:missing**
- BCS `US06738ECF07` 5.829% 09-MAY-2027: **dropped:missing**
- BE `US093712AL17` 3% 01-JUN-2029: **dropped:missing**
- BPE.MI `IT0005598187` BperBanca FRN 28 10 2028 · 28-OCT-2028: **dropped:missing**
- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- GL `US37959E3009` 4.25% 15-JUN-2061: **dropped:missing**
- LLOY.L `US53944YAP88` 1.627% 11-MAY-2027: **dropped:missing**
- MFG `US60700JFW09` MIZUHO Float 11/16/26 · 16-NOV-2026: **dropped:missing**
- MFIC `US03761U6010` 8% 15-DEC-2028: **dropped:missing**
- MGPI `US55303JAA43` 1.875% 15-NOV-2041: **moved** -> CASK (lei_group)
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `US639057AG33` 7.472% 10-NOV-2026: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**
- PNC `US693475AQ81` 5% perpetual: **dropped:missing**
- TREL-B.ST `SE0013362886` Float 01-SEP-2028: **dropped:under_usd50m**
- UNM `US91529Y6014` 6.25% 15-JUN-2058: **dropped:missing**
- WYFI `US964715AA43` 4.5% 01-FEB-2031: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,562 | 20,874 | 20,739 |
| China | 443 | 443 | 1,938 | 1,930 |
| Taiwan | 236 | 235 | 1,414 | 1,404 |
| India | 208 | 208 | 2,432 | 2,419 |
| Canada | 135 | 136 | 1,024 | 1,122 |
| UK | 132 | 134 | 1,807 | 1,831 |
| Hong Kong | 112 | 114 | 966 | 968 |
| France | 105 | 105 | 3,004 | 3,019 |
| Japan | 101 | 101 | 2,078 | 2,128 |
| Sweden | 99 | 98 | 1,093 | 984 |
| Switzerland | 89 | 89 | 1,164 | 1,176 |
| Germany | 87 | 87 | 2,181 | 2,178 |
| Australia | 65 | 63 | 1,049 | 1,054 |
| Norway | 64 | 63 | 896 | 886 |
| Italy | 54 | 53 | 1,211 | 1,216 |
| Singapore | 48 | 48 | 303 | 304 |
| Spain | 42 | 41 | 516 | 519 |
| Korea | 33 | 34 | 633 | 630 |
| Finland | 31 | 31 | 438 | 434 |
| Poland | 28 | 28 | 139 | 140 |
| Netherlands | 26 | 26 | 215 | 218 |
| Denmark | 25 | 25 | 692 | 686 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->92; BMW.DE 85->84; HSBA.L 243->249; SIE.DE 45->45; AVB 16->17; EQR 12->11; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 1 unexplained losses vs the live pack

Candidate: master 45,748 bonds / 3,717 companies (control 45,728 bonds / 3,713 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,717; losses 2508 {'dropped:missing': 1835, 'merged_twin': 257, 'matured': 66, 'moved': 11, 'dual_line': 169, 'capped': 27, 'dropped:under_usd50m': 143}; FIRDS bonds 30,661, attribution errors 0 (control 0).

### New unexplained losses (1)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,559 | 20,874 | 20,498 |
| China | 443 | 442 | 1,938 | 1,925 |
| Taiwan | 236 | 239 | 1,414 | 1,425 |
| India | 208 | 208 | 2,432 | 2,419 |
| Canada | 135 | 134 | 1,024 | 1,238 |
| UK | 132 | 132 | 1,807 | 1,818 |
| Hong Kong | 112 | 112 | 966 | 962 |
| France | 105 | 105 | 3,004 | 2,989 |
| Japan | 101 | 101 | 2,078 | 2,114 |
| Sweden | 99 | 98 | 1,093 | 975 |
| Switzerland | 89 | 89 | 1,164 | 1,161 |
| Germany | 87 | 87 | 2,181 | 2,172 |
| Australia | 65 | 63 | 1,049 | 1,044 |
| Norway | 64 | 63 | 896 | 881 |
| Italy | 54 | 53 | 1,211 | 1,205 |
| Spain | 42 | 41 | 516 | 516 |
| Korea | 33 | 33 | 633 | 626 |
| Finland | 31 | 31 | 438 | 434 |
| Poland | 28 | 28 | 139 | 140 |
| Netherlands | 26 | 26 | 215 | 217 |
| Denmark | 25 | 25 | 692 | 686 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->92; BMW.DE 85->84; HSBA.L 243->241; SIE.DE 45->45; AVB 16->17; EQR 12->11; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53259 rows/entries, md5 6d15fbd1), ibkr_giants.json (252147 rows/entries, md5 ca2dd8f0)

- gate: 22 unexplained losses vs the live pack

Candidate: master 45,846 bonds / 3,714 companies (control 45,728 bonds / 3,713 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,714; losses 2633 {'dropped:missing': 1855, 'merged_twin': 298, 'capped': 166, 'moved': 12, 'matured': 45, 'dual_line': 113, 'dropped:under_usd50m': 143, 'listed_child': 1}; FIRDS bonds 30,636, attribution errors 0 (control 0).

### New unexplained losses (22)

- 003490.KS `KR6003492DB8` 5.397% 10-NOV-2026: **dropped:missing**
- 015760.KS `KR6063321DB6` 4.337% 10-NOV-2026: **dropped:missing**
- 0165.HK `CND10004PSH6` 3.2% 11-NOV-2026: **dropped:missing**
- 030200.KS `KR6095233EB3` 5.098% 10-NOV-2026: **dropped:missing**
- 030200.KS `KR6095234EB1` 5.098% 11-NOV-2026: **dropped:missing**
- 0883.HK `CND1000BH8T2` 1.39% 11-NOV-2026: **dropped:missing**
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 2882.TW `XS3463447410` 3.8% 10-NOV-2026: **dropped:missing**
- 601162.SS `XS3371221089` 4.5% 10-NOV-2026: **dropped:missing**
- 601995.SS `XS3465778358` 4.15% 10-NOV-2026: **dropped:missing**
- 7532.T `JP363965APB5` 0.44% 09-NOV-2026: **dropped:missing**
- 8593.T `XS3176435785` Float 09-NOV-2026: **dropped:missing**
- BBD `XS3377669273` 4.17% 09-NOV-2026: **dropped:missing**
- BBD `XS3469340692` 4.13% 09-NOV-2026: **dropped:missing**
- FHN `US337158DS50` 3.85% 09-NOV-2026: **dropped:missing**
- FHN `US337158DX46` 3.9% 09-NOV-2026: **dropped:missing**
- HIFS `US433323PS53` 3.7% 10-NOV-2026: **dropped:missing**
- KB `KR6060002G66` Float 09-NOV-2026: **dropped:missing**
- SHG `KR6000015G67` Float 11-NOV-2026: **dropped:missing**
- SHG `KR6055552BB0` 2.45% 11-NOV-2026: **dropped:missing**
- XP `XS3231736052` 3.6% 09-NOV-2026: **dropped:missing**
- XP `XS3438589908` 4.03% 09-NOV-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,560 | 20,874 | 20,654 |
| China | 443 | 442 | 1,938 | 1,929 |
| Taiwan | 236 | 235 | 1,414 | 1,406 |
| India | 208 | 208 | 2,432 | 2,419 |
| Canada | 135 | 134 | 1,024 | 1,110 |
| UK | 132 | 132 | 1,807 | 1,825 |
| Hong Kong | 112 | 112 | 966 | 964 |
| France | 105 | 105 | 3,004 | 2,992 |
| Japan | 101 | 101 | 2,078 | 2,138 |
| Sweden | 99 | 98 | 1,093 | 976 |
| Switzerland | 89 | 89 | 1,164 | 1,166 |
| Germany | 87 | 87 | 2,181 | 2,175 |
| Australia | 65 | 63 | 1,049 | 1,046 |
| Norway | 64 | 63 | 896 | 885 |
| Italy | 54 | 53 | 1,211 | 1,205 |
| Spain | 42 | 41 | 516 | 544 |
| Korea | 33 | 33 | 633 | 632 |
| Finland | 31 | 31 | 438 | 434 |
| Netherlands | 26 | 26 | 215 | 217 |
| Denmark | 25 | 25 | 692 | 687 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->92; BMW.DE 85->84; HSBA.L 243->241; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

