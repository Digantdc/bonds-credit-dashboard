# Bond-source promotion 2026-11-21 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 a0d4b4af, 3713 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,534 bonds, pack rows 3,713, losses {'dual_line': 8, 'matured': 106, 'dropped:under_usd50m': 5, 'merged_twin': 106, 'capped': 3, 'moved': 13, 'dropped:missing': 80}, unexplained 98, FIRDS attribution errors 1.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (42203 rows/entries, md5 b3d4cd73), lei/company_lei.json (7843 rows/entries, md5 522966be), lei/group_leis.json (7398 rows/entries, md5 7d6ca11d), lei/group_listed_children.json (2 rows/entries, md5 2a8b7b17)

- gate: 20 unexplained losses vs the live pack

Candidate: master 45,795 bonds / 3,724 companies (control 45,534 bonds / 3,713 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,724; losses 374 {'dual_line': 8, 'matured': 105, 'dropped:under_usd50m': 6, 'listed_child': 1, 'dropped:missing': 98, 'merged_twin': 122, 'capped': 20, 'moved': 14}; FIRDS bonds 31,017, attribution errors 0 (control 1).

### New unexplained losses (20)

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
- TREL-B.ST `SE0013362886` Float 01-SEP-2028: **dropped:under_usd50m**
- UNM `US91529Y6014` 6.25% 15-JUN-2058: **dropped:missing**
- WYFI `US964715AA43` 4.5% 01-FEB-2031: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,559 | 1,560 | 20,616 | 20,673 |
| China | 442 | 441 | 1,925 | 1,912 |
| Taiwan | 235 | 235 | 1,404 | 1,397 |
| India | 208 | 208 | 2,419 | 2,406 |
| Canada | 134 | 136 | 1,114 | 1,121 |
| UK | 132 | 134 | 1,818 | 1,829 |
| Hong Kong | 112 | 114 | 962 | 966 |
| France | 105 | 105 | 2,989 | 3,017 |
| Japan | 101 | 101 | 2,121 | 2,125 |
| Sweden | 98 | 98 | 975 | 981 |
| Switzerland | 89 | 89 | 1,161 | 1,173 |
| Germany | 87 | 87 | 2,172 | 2,170 |
| Norway | 63 | 64 | 881 | 879 |
| Australia | 63 | 63 | 1,044 | 1,048 |
| Italy | 53 | 53 | 1,205 | 1,213 |
| Singapore | 48 | 48 | 303 | 302 |
| Spain | 41 | 43 | 516 | 519 |
| Korea | 33 | 34 | 626 | 629 |
| Finland | 31 | 31 | 434 | 433 |
| Poland | 28 | 28 | 140 | 134 |
| Netherlands | 26 | 27 | 217 | 219 |
| Denmark | 25 | 25 | 686 | 684 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->275; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 84->83; HSBA.L 241->249; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3680 rows/entries, md5 03d18c8c)

- gate: 1 unexplained losses vs the live pack

Candidate: master 45,554 bonds / 3,714 companies (control 45,534 bonds / 3,713 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,714; losses 384 {'dual_line': 60, 'matured': 106, 'dropped:under_usd50m': 5, 'capped': 10, 'dropped:missing': 81, 'listed_child': 7, 'merged_twin': 106, 'moved': 9}; FIRDS bonds 30,565, attribution errors 0 (control 1).

### New unexplained losses (1)

- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,559 | 1,557 | 20,616 | 20,426 |
| China | 442 | 441 | 1,925 | 1,908 |
| Taiwan | 235 | 239 | 1,404 | 1,418 |
| India | 208 | 208 | 2,419 | 2,406 |
| Canada | 134 | 134 | 1,114 | 1,237 |
| UK | 132 | 132 | 1,818 | 1,816 |
| Hong Kong | 112 | 111 | 962 | 959 |
| France | 105 | 105 | 2,989 | 2,986 |
| Japan | 101 | 101 | 2,121 | 2,118 |
| Sweden | 98 | 98 | 975 | 972 |
| Switzerland | 89 | 89 | 1,161 | 1,158 |
| Germany | 87 | 87 | 2,172 | 2,163 |
| Norway | 63 | 64 | 881 | 874 |
| Australia | 63 | 63 | 1,044 | 1,038 |
| Italy | 53 | 53 | 1,205 | 1,202 |
| Singapore | 48 | 48 | 303 | 301 |
| Spain | 41 | 41 | 516 | 514 |
| Korea | 33 | 33 | 626 | 625 |
| Finland | 31 | 31 | 434 | 433 |
| Poland | 28 | 28 | 140 | 135 |
| Netherlands | 26 | 26 | 217 | 216 |
| Denmark | 25 | 25 | 686 | 684 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->275; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 84->83; HSBA.L 241->241; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (52756 rows/entries, md5 74fb36ef), ibkr_giants.json (246262 rows/entries, md5 b65a3299)

- gate: 49 unexplained losses vs the live pack

Candidate: master 45,643 bonds / 3,713 companies (control 45,534 bonds / 3,713 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,713; losses 603 {'dual_line': 8, 'matured': 58, 'capped': 207, 'merged_twin': 182, 'dropped:missing': 128, 'moved': 14, 'dropped:under_usd50m': 5, 'listed_child': 1}; FIRDS bonds 30,539, attribution errors 1 (control 1).

### New unexplained losses (49)

- 0066.HK `HK0000967940` 5.12% 16-NOV-2026: **dropped:missing**
- 015760.KS `KR6068175BB5` 2.578% 20-NOV-2026: **dropped:missing**
- 1882.HK `CND1000B5RT0` 1.73% 18-NOV-2026: **dropped:missing**
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 2882.TW `XS3475872811` 3.78% 20-NOV-2026: **dropped:missing**
- 3360.HK `CND1000BC944` 1.51% 20-NOV-2026: **dropped:missing**
- 3900.HK `CND10008MJS0` 4.12% 20-NOV-2026: **dropped:missing**
- 600350.SS `CND10004QHR6` 3.14% 15-NOV-2026: **dropped:missing**
- 601162.SS `XS3481539271` 4.17% 18-NOV-2026: **dropped:missing**
- 6301.T `XS2404885233` 1.68% 18-NOV-2026: **dropped:missing**
- 8591.T `KR6149141DB6` 4.967% 20-NOV-2026: **dropped:missing**
- 8593.T `XS2408589245` 1.73% 16-NOV-2026: **dropped:missing**
- ALLY `US02006DYU98` 1.6% 15-NOV-2026: **dropped:missing**
- ALLY `US02006DA355` 1.6% 15-NOV-2026: **dropped:missing**
- ALLY `US02006DA504` 1.55% 15-NOV-2026: **dropped:missing**
- ALLY `US02006DA769` 1.65% 15-NOV-2026: **dropped:missing**
- AMC `US00165CAA27` 5.875% 15-NOV-2026: **dropped:missing**
- AMP.AX `AU3FN0104915` Float 19-NOV-2026: **dropped:missing**
- BLX `XS2720003958` 1.35% 16-NOV-2026: **dropped:missing**
- CAT `XS2719278603` 0.565% 17-NOV-2026: **dropped:missing**
- CON.DE `US212015AU57` 2.268% 15-NOV-2026: **dropped:missing**
- ENTRA.OL `NO0013759316` 4.92% 20-NOV-2026: **dropped:missing**
- FCX `US35671DAC92` 7.2% 15-NOV-2026: **dropped:missing**
- HIFS `US433323PF33` 3.65% 20-NOV-2026: **dropped:missing**
- HIFS `US433323PE67` 3.6% 20-NOV-2026: **dropped:missing**
- HIFS `US433323QD75` 3.85% 20-NOV-2026: **dropped:missing**
- ISN.SW `CH1568297340` 0.4% 20-NOV-2026: **dropped:missing**
- K71U.SI `SGXZ74442500` 3.72% 15-NOV-2026: **dropped:missing**
- KB `KR6060004EB9` 3.23% 14-NOV-2026: **dropped:missing**
- KB `XS3231971139` Float 20-NOV-2026: **dropped:missing**
- NBN `US66405SGK06` 4% 16-NOV-2026: **dropped:missing**
- ORK.OL `NO0013770149` 4.66% 16-NOV-2026: **dropped:missing**
- ORSTED.CO `TW000F156013` 0.92% 19-NOV-2026: **dropped:missing**
- PBB.DE `DE000A2YNVS5` 0.96% 19-NOV-2026: **dropped:missing**
- PEO.WA `PLO234801150` 0% 20-NOV-2026: **dropped:missing**
- PEO.WA `PLO246102381` 0% 17-NOV-2026: **dropped:missing**
- PFBC `US740367YW10` 3.9% 16-NOV-2026: **dropped:missing**
- SOBI.ST `SE0013885308` Float 19-NOV-2026: **dropped:missing**
- SPSN.SW `CH1537606829` 0.2525% 18-NOV-2026: **dropped:missing**
- TDW `NO0011129587` 8.5% 16-NOV-2026: **dropped:missing**
- TDW `NO0011129579` 8.5% 16-NOV-2026: **dropped:missing**
- TEO `AR0849737462` 0% 17-NOV-2026: **dropped:missing**
- TOWN `US89214PFM68` 3.65% 18-NOV-2026: **dropped:missing**
- TOWN `US89214PFL85` 3.6% 18-NOV-2026: **dropped:missing**
- UNH `CL0002585264` 2.7% 15-NOV-2026: **dropped:missing**
- XP `XS3388348024` 4.2% 16-NOV-2026: **dropped:missing**
- XP `XS3388347992` 4.24% 16-NOV-2026: **dropped:missing**
- XP `XS3237568640` 3.9% 19-NOV-2026: **dropped:missing**
- XP `XS3391114306` 4.1% 19-NOV-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,559 | 1,557 | 20,616 | 20,568 |
| China | 442 | 441 | 1,925 | 1,912 |
| Taiwan | 235 | 235 | 1,404 | 1,399 |
| India | 208 | 208 | 2,419 | 2,406 |
| Canada | 134 | 134 | 1,114 | 1,109 |
| UK | 132 | 132 | 1,818 | 1,823 |
| Hong Kong | 112 | 111 | 962 | 961 |
| Japan | 101 | 101 | 2,121 | 2,142 |
| Sweden | 98 | 98 | 975 | 973 |
| Switzerland | 89 | 89 | 1,161 | 1,164 |
| Germany | 87 | 87 | 2,172 | 2,166 |
| Norway | 63 | 64 | 881 | 878 |
| Australia | 63 | 63 | 1,044 | 1,040 |
| Italy | 53 | 53 | 1,205 | 1,202 |
| Singapore | 48 | 48 | 303 | 301 |
| Spain | 41 | 43 | 516 | 544 |
| Korea | 33 | 33 | 626 | 631 |
| Finland | 31 | 31 | 434 | 433 |
| Poland | 28 | 28 | 140 | 134 |
| Netherlands | 26 | 27 | 217 | 218 |
| Denmark | 25 | 25 | 686 | 685 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 279->275; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 84->83; HSBA.L 241->241; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

