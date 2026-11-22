# Bond-source promotion 2026-11-19 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 a0d4b4af, 3713 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,586 bonds, pack rows 3,710, losses {'dual_line': 92, 'matured': 84, 'dropped:under_usd50m': 4, 'moved': 5}, unexplained 9, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (42203 rows/entries, md5 b3d4cd73), lei/company_lei.json (7843 rows/entries, md5 522966be), lei/group_leis.json (7398 rows/entries, md5 7d6ca11d), lei/group_listed_children.json (2 rows/entries, md5 2a8b7b17)

- gate: 28 unexplained losses vs the live pack

Candidate: master 45,844 bonds / 3,721 companies (control 45,586 bonds / 3,710 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,721; losses 248 {'dual_line': 92, 'matured': 83, 'capped': 19, 'dropped:under_usd50m': 5, 'listed_child': 1, 'dropped:missing': 18, 'merged_twin': 16, 'moved': 14}; FIRDS bonds 31,038, attribution errors 0 (control 0).

### New unexplained losses (28)

- 8411.T `US60700JFW09` MIZUHO Float 11/16/26 · 16-NOV-2026: **dropped:missing**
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
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**
- PNC `US693475AQ81` 5% perpetual: **dropped:missing**
- SMFG `XS1823484735` 4.01% 22-MAY-2028: **moved** -> 8316.T (lei_group)
- SMFG `XS1862483259` 1.54% 10-AUG-2028: **moved** -> 8316.T (lei_group)
- SMFG `JP389035AR86` 1.623% 29-AUG-2031: **moved** -> 8316.T (lei_group)
- SMFG `XS1662788139` 1.716% 18-AUG-2032: **moved** -> 8316.T (lei_group)
- SMFG `XS1765413692` 1.656% 07-FEB-2033: **moved** -> 8316.T (lei_group)
- SMFG `JP389035CP60` 1.2% 08-JUN-2034: **moved** -> 8316.T (lei_group)
- SMFG `JP389035CRA1` 1.813% 28-OCT-2035: **moved** -> 8316.T (lei_group)
- SMFG `JP389035AQ12` 1.844% perpetual: **moved** -> 8316.T (lei_group)
- TREL-B.ST `SE0013362886` Float 01-SEP-2028: **dropped:under_usd50m**
- UNM `US91529Y6014` 6.25% 15-JUN-2058: **dropped:missing**
- WYFI `US964715AA43` 4.5% 01-FEB-2031: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,559 | 1,557 | 20,616 | 20,767 |
| China | 442 | 442 | 1,925 | 1,918 |
| Taiwan | 235 | 234 | 1,404 | 1,321 |
| India | 208 | 208 | 2,419 | 2,408 |
| Canada | 134 | 136 | 1,114 | 1,122 |
| UK | 132 | 134 | 1,818 | 1,830 |
| Hong Kong | 112 | 116 | 962 | 971 |
| France | 105 | 105 | 2,989 | 3,017 |
| Japan | 101 | 101 | 2,121 | 2,126 |
| Sweden | 98 | 98 | 975 | 981 |
| Switzerland | 89 | 89 | 1,161 | 1,174 |
| Norway | 63 | 64 | 881 | 882 |
| Australia | 63 | 63 | 1,044 | 1,050 |
| Italy | 53 | 53 | 1,205 | 1,213 |
| Singapore | 48 | 48 | 303 | 302 |
| Spain | 41 | 41 | 516 | 517 |
| Korea | 33 | 34 | 626 | 630 |
| Poland | 28 | 28 | 140 | 135 |
| Netherlands | 26 | 27 | 217 | 219 |
| Denmark | 25 | 25 | 686 | 684 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 84->83; HSBA.L 241->249; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 1 unexplained losses vs the live pack

Candidate: master 45,606 bonds / 3,713 companies (control 45,586 bonds / 3,710 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,713; losses 251 {'dual_line': 151, 'matured': 84, 'dropped:under_usd50m': 4, 'capped': 8, 'dropped:missing': 1, 'moved': 3}; FIRDS bonds 30,587, attribution errors 0 (control 0).

### New unexplained losses (1)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,559 | 1,554 | 20,616 | 20,528 |
| China | 442 | 441 | 1,925 | 1,913 |
| Taiwan | 235 | 238 | 1,404 | 1,342 |
| India | 208 | 208 | 2,419 | 2,408 |
| Canada | 134 | 134 | 1,114 | 1,238 |
| UK | 132 | 132 | 1,818 | 1,817 |
| Hong Kong | 112 | 114 | 962 | 965 |
| France | 105 | 105 | 2,989 | 2,987 |
| Japan | 101 | 101 | 2,121 | 2,111 |
| Sweden | 98 | 98 | 975 | 972 |
| Switzerland | 89 | 89 | 1,161 | 1,159 |
| Germany | 87 | 87 | 2,172 | 2,165 |
| Norway | 63 | 64 | 881 | 877 |
| Australia | 63 | 63 | 1,044 | 1,040 |
| Italy | 53 | 53 | 1,205 | 1,202 |
| Singapore | 48 | 48 | 303 | 301 |
| Spain | 41 | 41 | 516 | 514 |
| Poland | 28 | 28 | 140 | 136 |
| Netherlands | 26 | 26 | 217 | 216 |
| Denmark | 25 | 25 | 686 | 684 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 84->83; HSBA.L 241->241; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53113 rows/entries, md5 f1cd7c89), ibkr_giants.json (250344 rows/entries, md5 c2aac03e)

- gate: 1 unexplained losses vs the live pack

Candidate: master 45,692 bonds / 3,710 companies (control 45,586 bonds / 3,710 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,710; losses 487 {'dual_line': 92, 'matured': 84, 'capped': 222, 'merged_twin': 78, 'moved': 6, 'dropped:under_usd50m': 4, 'listed_child': 1}; FIRDS bonds 30,561, attribution errors 0 (control 0).

### New unexplained losses (1)

- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,559 | 1,554 | 20,616 | 20,669 |
| China | 442 | 441 | 1,925 | 1,917 |
| Taiwan | 235 | 234 | 1,404 | 1,323 |
| India | 208 | 208 | 2,419 | 2,408 |
| Canada | 134 | 134 | 1,114 | 1,110 |
| UK | 132 | 132 | 1,818 | 1,824 |
| Hong Kong | 112 | 114 | 962 | 967 |
| France | 105 | 105 | 2,989 | 2,990 |
| Japan | 101 | 101 | 2,121 | 2,135 |
| Sweden | 98 | 98 | 975 | 973 |
| Switzerland | 89 | 89 | 1,161 | 1,165 |
| Germany | 87 | 87 | 2,172 | 2,168 |
| Norway | 63 | 64 | 881 | 881 |
| Australia | 63 | 63 | 1,044 | 1,042 |
| Italy | 53 | 53 | 1,205 | 1,202 |
| Singapore | 48 | 48 | 303 | 301 |
| Spain | 41 | 41 | 516 | 542 |
| Korea | 33 | 33 | 626 | 632 |
| Poland | 28 | 28 | 140 | 135 |
| Netherlands | 26 | 27 | 217 | 218 |
| Denmark | 25 | 25 | 686 | 685 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->279; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 84->83; HSBA.L 241->241; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

