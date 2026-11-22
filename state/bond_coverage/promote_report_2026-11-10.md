# Bond-source promotion 2026-11-10 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 f7fa4aca, 3721 rows; web_public equal: True). Control (the sources live before this run, no candidate): 45,937 bonds, pack rows 3,721, losses {'dropped:missing': 1275, 'merged_twin': 157, 'dual_line': 105, 'matured': 37, 'moved': 42, 'capped': 19}, unexplained 1317, FIRDS attribution errors 1.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (42203 rows/entries, md5 b3d4cd73), lei/company_lei.json (7843 rows/entries, md5 522966be), lei/group_leis.json (7398 rows/entries, md5 7d6ca11d), lei/group_listed_children.json (2 rows/entries, md5 2a8b7b17)

- gate: 19 unexplained losses vs the live pack

Candidate: master 46,194 bonds / 3,732 companies (control 45,937 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,732; losses 1678 {'dropped:missing': 1294, 'merged_twin': 167, 'dual_line': 105, 'matured': 36, 'moved': 42, 'capped': 33, 'listed_child': 1}; FIRDS bonds 31,335, attribution errors 0 (control 1).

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
| United States | 1,558 | 1,560 | 20,874 | 20,776 |
| China | 443 | 442 | 1,938 | 1,923 |
| Taiwan | 236 | 235 | 1,414 | 1,408 |
| India | 208 | 207 | 2,432 | 2,401 |
| Canada | 135 | 137 | 1,024 | 1,117 |
| UK | 132 | 134 | 1,807 | 1,829 |
| Hong Kong | 112 | 118 | 966 | 991 |
| France | 105 | 105 | 3,004 | 3,029 |
| Japan | 101 | 101 | 2,078 | 2,123 |
| Sweden | 99 | 100 | 1,093 | 1,109 |
| Switzerland | 89 | 89 | 1,164 | 1,180 |
| Germany | 87 | 87 | 2,181 | 2,190 |
| Australia | 65 | 64 | 1,049 | 1,054 |
| Italy | 54 | 54 | 1,211 | 1,221 |
| Spain | 42 | 42 | 516 | 521 |
| Korea | 33 | 34 | 633 | 634 |
| Finland | 31 | 31 | 438 | 440 |
| Poland | 28 | 28 | 139 | 140 |
| Netherlands | 26 | 27 | 215 | 219 |
| Denmark | 25 | 25 | 692 | 690 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->94; BMW.DE 85->85; HSBA.L 243->252; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 2 unexplained losses vs the live pack

Candidate: master 45,959 bonds / 3,723 companies (control 45,937 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,723; losses 1697 {'dropped:missing': 1276, 'merged_twin': 157, 'dual_line': 153, 'matured': 37, 'moved': 41, 'capped': 26, 'listed_child': 7}; FIRDS bonds 30,884, attribution errors 0 (control 1).

### New unexplained losses (2)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**
- SAN.MC `XS2431022438` 0% 26-JAN-2062: **moved** -> SAN (registry_code)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,557 | 20,874 | 20,540 |
| China | 443 | 442 | 1,938 | 1,919 |
| Taiwan | 236 | 239 | 1,414 | 1,429 |
| India | 208 | 207 | 2,432 | 2,401 |
| Canada | 135 | 135 | 1,024 | 1,230 |
| UK | 132 | 132 | 1,807 | 1,815 |
| Hong Kong | 112 | 115 | 966 | 983 |
| France | 105 | 105 | 3,004 | 3,006 |
| Japan | 101 | 101 | 2,078 | 2,117 |
| Sweden | 99 | 100 | 1,093 | 1,095 |
| Switzerland | 89 | 89 | 1,164 | 1,165 |
| Germany | 87 | 87 | 2,181 | 2,182 |
| Australia | 65 | 64 | 1,049 | 1,045 |
| Norway | 64 | 64 | 896 | 891 |
| Singapore | 48 | 48 | 303 | 302 |
| Spain | 42 | 41 | 516 | 514 |
| Korea | 33 | 33 | 633 | 630 |
| Netherlands | 26 | 26 | 215 | 216 |
| Denmark | 25 | 25 | 692 | 691 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->94; BMW.DE 85->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->16; EQR 12->12; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53845 rows/entries, md5 cc2bcab5), ibkr_giants.json (259013 rows/entries, md5 817906b5)

- gate: 12 unexplained losses vs the live pack

Candidate: master 46,070 bonds / 3,724 companies (control 45,937 bonds / 3,721 rows: the sources as they stood when this unit was judged); pack rows 3,721 (live) -> 3,724; losses 1949 {'dropped:missing': 1275, 'merged_twin': 235, 'dual_line': 144, 'matured': 37, 'capped': 203, 'moved': 54, 'listed_child': 1}; FIRDS bonds 30,859, attribution errors 1 (control 1).

### New unexplained losses (12)

- 005490.KS `US73730EAH62` 4.5% 16-JAN-2031: **moved** -> PKX (tv_family)
- 015760.KS `XS3219365635` 4% 04-MAY-2031: **moved** -> KEP (ibkr_family)
- 1928.HK `US80007RAP01` 2.85% 08-MAR-2029: **moved** -> LVS (tv_family)
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 601155.SS `XS3099012406` 11.88% 26-JUN-2028: **moved** -> 1030.HK (ibkr_family)
- 7267.T `US02665WGE57` HNDA Float 07/09/27 BOND · 09-JUL-2027: **moved** -> HMC (ibkr_family)
- AVB `US26884ABH59` 4% 01-AUG-2047: **moved** -> EQR (ibkr_family)
- DKL `US24665FAG72` 6.875% 01-JUN-2034: **moved** -> DK (ibkr_family:firds_disagrees)
- OXY `US674599DU67` 7.95% 15-APR-2029: **moved** -> APC (ibkr_family:firds_disagrees)
- OXY `US674599DX07` 7.5% 01-NOV-2096: **moved** -> APC (ibkr_family:firds_disagrees)
- SKYD `US92553PAZ53` 4.85% 15-DEC-2034: **moved** -> PSKY (ibkr_family:firds_disagrees)
- SKYD `US92553PAC68` 6.75% 05-OCT-2037: **moved** -> PSKY (ibkr_family:firds_disagrees)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,558 | 1,560 | 20,874 | 20,720 |
| China | 443 | 442 | 1,938 | 1,947 |
| Taiwan | 236 | 235 | 1,414 | 1,410 |
| India | 208 | 207 | 2,432 | 2,401 |
| Canada | 135 | 134 | 1,024 | 1,088 |
| UK | 132 | 132 | 1,807 | 1,822 |
| Hong Kong | 112 | 116 | 966 | 962 |
| France | 105 | 105 | 3,004 | 3,009 |
| Japan | 101 | 101 | 2,078 | 2,140 |
| Sweden | 99 | 100 | 1,093 | 1,096 |
| Switzerland | 89 | 89 | 1,164 | 1,171 |
| Germany | 87 | 87 | 2,181 | 2,185 |
| Australia | 65 | 64 | 1,049 | 1,047 |
| Norway | 64 | 64 | 896 | 895 |
| Singapore | 48 | 48 | 303 | 302 |
| Spain | 42 | 42 | 516 | 543 |
| Korea | 33 | 33 | 633 | 634 |
| Netherlands | 26 | 27 | 215 | 218 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 62->62; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 93->94; BMW.DE 85->85; HSBA.L 243->243; SIE.DE 45->45; AVB 16->15; EQR 12->13; 600036.SS 6->6; ROL 1->1

