# Bond-source promotion 2026-11-11 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 f7fa4aca, 3721 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,975 bonds, pack rows 3,722, losses {'dropped:missing': 1313, 'merged_twin': 241, 'dual_line': 66, 'matured': 43, 'moved': 55, 'capped': 15}, unexplained 1368, FIRDS attribution errors 1.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (42203 rows/entries, md5 b3d4cd73), lei/company_lei.json (7843 rows/entries, md5 522966be), lei/group_leis.json (7398 rows/entries, md5 7d6ca11d), lei/group_listed_children.json (2 rows/entries, md5 2a8b7b17)

- gate: 19 unexplained losses vs the live pack

Candidate: master 46,237 bonds / 3,733 companies (control 45,975 bonds / 3,722 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,733; losses 1779 {'dropped:missing': 1332, 'merged_twin': 251, 'dual_line': 66, 'matured': 42, 'moved': 55, 'listed_child': 1, 'capped': 32}; FIRDS bonds 31,332, attribution errors 0 (control 1).

### New unexplained losses (19)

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
- MFIC `US03761U6010` 8% 15-DEC-2028: **dropped:missing**
- MGPI `US55303JAA43` 1.875% 15-NOV-2041: **moved** -> CASK (lei_group)
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NWG.L `US639057AG33` 7.472% 10-NOV-2026: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**
- PNC `US693475AQ81` 5% perpetual: **dropped:missing**
- UNM `US91529Y6014` 6.25% 15-JUN-2058: **dropped:missing**
- WYFI `US964715AA43` 4.5% 01-FEB-2031: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,557 | 20,874 | 20,801 |
| China | 443 | 443 | 1,938 | 1,932 |
| Taiwan | 236 | 235 | 1,414 | 1,408 |
| India | 208 | 208 | 2,432 | 2,423 |
| Canada | 135 | 141 | 1,024 | 1,122 |
| UK | 132 | 134 | 1,807 | 1,814 |
| Hong Kong | 112 | 118 | 966 | 992 |
| France | 105 | 105 | 3,004 | 3,028 |
| Japan | 101 | 101 | 2,078 | 2,125 |
| Sweden | 99 | 99 | 1,093 | 1,107 |
| Switzerland | 89 | 89 | 1,164 | 1,178 |
| Germany | 87 | 87 | 2,181 | 2,191 |
| Australia | 65 | 65 | 1,049 | 1,058 |
| Norway | 64 | 64 | 896 | 895 |
| Italy | 54 | 54 | 1,211 | 1,222 |
| Singapore | 48 | 48 | 303 | 304 |
| Spain | 42 | 41 | 516 | 520 |
| Korea | 33 | 34 | 633 | 630 |
| Finland | 31 | 31 | 438 | 440 |
| Poland | 28 | 28 | 139 | 140 |
| Netherlands | 26 | 26 | 215 | 217 |
| Denmark | 25 | 25 | 692 | 690 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->93; BMW.DE 85->86; HSBA.L 243->252; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 1 unexplained losses vs the live pack

Candidate: master 45,997 bonds / 3,726 companies (control 45,975 bonds / 3,722 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,726; losses 1796 {'dropped:missing': 1314, 'merged_twin': 241, 'dual_line': 114, 'matured': 43, 'moved': 55, 'capped': 22, 'listed_child': 7}; FIRDS bonds 30,879, attribution errors 0 (control 1).

### New unexplained losses (1)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,554 | 20,874 | 20,556 |
| China | 443 | 443 | 1,938 | 1,928 |
| Taiwan | 236 | 239 | 1,414 | 1,429 |
| India | 208 | 208 | 2,432 | 2,423 |
| Canada | 135 | 139 | 1,024 | 1,236 |
| UK | 132 | 132 | 1,807 | 1,801 |
| Hong Kong | 112 | 115 | 966 | 985 |
| France | 105 | 105 | 3,004 | 3,000 |
| Japan | 101 | 101 | 2,078 | 2,119 |
| Switzerland | 89 | 89 | 1,164 | 1,163 |
| Germany | 87 | 87 | 2,181 | 2,186 |
| Australia | 65 | 65 | 1,049 | 1,048 |
| Norway | 64 | 64 | 896 | 890 |
| Spain | 42 | 41 | 516 | 516 |
| Korea | 33 | 33 | 633 | 626 |
| Netherlands | 26 | 26 | 215 | 216 |
| Denmark | 25 | 25 | 692 | 691 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->93; BMW.DE 85->86; HSBA.L 243->244; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53276 rows/entries, md5 197cf5b5), ibkr_giants.json (252375 rows/entries, md5 95afa2ad)

- gate: 18 unexplained losses vs the live pack

Candidate: master 46,092 bonds / 3,722 companies (control 45,975 bonds / 3,722 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,722; losses 1919 {'dropped:missing': 1329, 'merged_twin': 282, 'dual_line': 69, 'capped': 154, 'moved': 57, 'matured': 27, 'listed_child': 1}; FIRDS bonds 30,851, attribution errors 1 (control 1).

### New unexplained losses (18)

- 003490.KS `KR6003492DB8` 5.397% 10-NOV-2026: **dropped:missing**
- 015760.KS `KR6063321DB6` 4.337% 10-NOV-2026: **dropped:missing**
- 015760.KS `US50064YAW30` 4.5% 16-JUN-2031: **moved** -> KEP (tv_family)
- 030200.KS `KR6095233EB3` 5.098% 10-NOV-2026: **dropped:missing**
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
- XP `XS3231736052` 3.6% 09-NOV-2026: **dropped:missing**
- XP `XS3438589908` 4.03% 09-NOV-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,554 | 20,874 | 20,712 |
| China | 443 | 443 | 1,938 | 1,932 |
| Taiwan | 236 | 235 | 1,414 | 1,410 |
| India | 208 | 208 | 2,432 | 2,423 |
| Canada | 135 | 139 | 1,024 | 1,105 |
| UK | 132 | 132 | 1,807 | 1,808 |
| Hong Kong | 112 | 115 | 966 | 987 |
| France | 105 | 105 | 3,004 | 3,003 |
| Japan | 101 | 101 | 2,078 | 2,143 |
| Sweden | 99 | 99 | 1,093 | 1,094 |
| Switzerland | 89 | 89 | 1,164 | 1,169 |
| Germany | 87 | 87 | 2,181 | 2,189 |
| Australia | 65 | 65 | 1,049 | 1,050 |
| Norway | 64 | 64 | 896 | 894 |
| Spain | 42 | 41 | 516 | 544 |
| Korea | 33 | 33 | 633 | 631 |
| Poland | 28 | 28 | 139 | 138 |
| Netherlands | 26 | 26 | 215 | 216 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->93; BMW.DE 85->86; HSBA.L 243->244; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

