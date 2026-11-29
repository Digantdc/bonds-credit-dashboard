# Bond-source promotion 2026-11-28 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 a5090d56, 3713 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,411 bonds, pack rows 3,706, losses {'matured': 82, 'dual_line': 99, 'moved': 40, 'dropped:under_usd50m': 1, 'merged_twin': 60, 'capped': 1}, unexplained 41, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41964 rows/entries, md5 bae74dbe), lei/company_lei.json (7861 rows/entries, md5 4dbd8848), lei/group_leis.json (7416 rows/entries, md5 8a397a5d), lei/group_listed_children.json (2 rows/entries, md5 3fc9d145)

- gate: 96 unexplained losses vs the live pack

Candidate: master 45,878 bonds / 3,724 companies (control 45,411 bonds / 3,706 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,724; losses 426 {'matured': 81, 'dual_line': 91, 'capped': 39, 'listed_child': 1, 'dropped:missing': 96, 'merged_twin': 77, 'moved': 40, 'dropped:under_usd50m': 1}; FIRDS bonds 31,040, attribution errors 0 (control 0).

### New unexplained losses (96)

- 8411.T `US60700JFY64` MIZUHO Float 12/10/26 · 10-DEC-2026: **dropped:missing**
- ADAM `US6496048322` 9.125% 01-JUL-2029: **dropped:missing**
- AFG `US0259328070` 5.875% 30-MAR-2059: **dropped:missing**
- AFG `US0259328807` 5.125% 15-DEC-2059: **dropped:missing**
- AFG `US0259328724` 5.625% 01-JUN-2060: **dropped:missing**
- AFG `US0259328641` 4.5% 15-SEP-2060: **dropped:missing**
- AGM `US31424W6J60` 3.93% 13-JAN-2031: **dropped:missing**
- AGM `US31428JVY09` 5.23% 27-OCT-2031: **dropped:missing**
- AGN.AS `US00775V1044` 5.1% 15-DEC-2049: **dropped:missing**
- AIZ `US04621X3061` 5.25% 15-JAN-2061: **dropped:missing**
- AMG `US0082528508` 5.875% 30-MAR-2059: **dropped:missing**
- AMG `US0082528433` 4.75% 30-SEP-2060: **dropped:missing**
- AMG `US0082528359` 4.2% 30-SEP-2061: **dropped:missing**
- APO `US03769M2052` 7.625% 15-SEP-2053: **dropped:missing**
- AQN `US29164RAA95` 6.7% 15-NOV-2033: **dropped:missing**
- AQN `US0158578080` 8.367% 01-JUL-2079: **dropped:missing**
- ASB `US0454876006` 6.625% 01-MAR-2033: **dropped:missing**
- BC `US1170436042` 6.375% 15-APR-2049: **dropped:missing**
- BE `US093712AL17` 3% 01-JUN-2029: **dropped:missing**
- BEN.AX `AU0000113839` 8.474% perpetual: **dropped:missing**
- BEN.AX `AU0000323230` 7.872% perpetual: **dropped:missing**
- BEP-UN.TO `US11259P1093` 4.625% perpetual: **dropped:missing**
- BN.TO `US11271L1026` 4.625% 16-OCT-2080: **dropped:missing**
- BOQ.AX `AU0000247926` 8.074% perpetual: **dropped:missing**
- BOQ.AX `AU0000120214` 8.307% perpetual: **dropped:missing**
- BPE.MI `IT0005598187` BperBanca FRN 28 10 2028 · 28-OCT-2028: **dropped:missing**
- BTU `US704551AD21` 3.25% 01-MAR-2028: **dropped:missing**
- CBA.AX `AU0000247348` 7.524% perpetual: **dropped:missing**
- CBA.AX `AU0000215618` 7.424% perpetual: **dropped:missing**
- CBA.AX `AU0000061327` 7.674% perpetual: **dropped:missing**
- CBA.AX `AU0000279804` 7.674% perpetual: **dropped:missing**
- CGF.AX `AU0000270662` 8.086% perpetual: **dropped:missing**
- CMS `US1258968528` 5.875% 15-OCT-2078: **dropped:missing**
- CNO `US12621E3018` 5.125% 25-NOV-2060: **dropped:missing**
- COF `US254709AM01` 4.1% 09-FEB-2027: **dropped:missing**
- CUBI `US23204G8033` 5.375% 30-DEC-2034: **dropped:missing**
- DTE `US2333318598` 5.25% 01-DEC-2077: **dropped:missing**
- DTE `US2333318267` 4.375% 15-OCT-2080: **dropped:missing**
- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- ETR `US29364D1000` 4.875% 01-SEP-2066: **dropped:missing**
- GL `US37959E3009` 4.25% 15-JUN-2061: **dropped:missing**
- HTGC `US4270968476` 6.25% 30-OCT-2033: **dropped:missing**
- IAG.AX `AU0000253197` 8.174% perpetual: **dropped:missing**
- IAG.AX `AU0000324014` 7.893% perpetual: **dropped:missing**
- KKR `US48251W6093` 6.875% 01-JUN-2065: **dropped:missing**
- LITE `US55024UAF66` 0.5% 15-JUN-2028: **dropped:missing**
- LITE `US55024UAG40` 1.5% 15-DEC-2029: **dropped:missing**
- LLOY.L `US53944YAP88` 1.627% 11-MAY-2027: **dropped:missing**
- LUMN `US74913G8731` 0% 15-JUN-2057: **dropped:missing**
- METC `US75134P7096` 8.375% 30-NOV-2029: **dropped:missing**
- METC `US75134P8086` 8.25% 31-JUL-2030: **dropped:missing**
- MFA `US55272X7066` 8.875% 15-FEB-2029: **dropped:missing**
- MFIC `US03761U6010` 8% 15-DEC-2028: **dropped:missing**
- MGPI `US55303JAA43` 1.875% 15-NOV-2041: **moved** -> CASK (lei_group)
- MQG.AX `AU0000350043` 7.331% perpetual: **dropped:missing**
- MQG.AX `AU0000040172` 8.816% perpetual: **dropped:missing**
- MQG.AX `AU0000231011` 8.372% perpetual: **dropped:missing**
- MQG.AX `AU0000136442` 7.587% perpetual: **dropped:missing**
- MQG.AX `AU0000170284` 7.513% perpetual: **dropped:missing**
- MQG.AX `AU0000088429` 9.426% perpetual: **dropped:missing**
- NA.TO `CA63306AJB31` 3.637% 07-OCT-2027: **dropped:missing**
- NAB.AX `AU0000124042` 8.193% perpetual: **dropped:missing**
- NAB.AX `AU0000226961` 7.843% perpetual: **dropped:missing**
- NAB.AX `AU0000293813` 7.493% perpetual: **dropped:missing**
- NEWT `US6525268073` 8% 01-SEP-2028: **dropped:missing**
- NEWT `US6525268727` 8.625% 15-OCT-2029: **dropped:missing**
- NWG.L `XS3522018715` NATIONAL WESTMINSTER BANK PL · 22-SEP-2032: **dropped:missing**
- ORA.PA `XS2240463757` 4% 18-SEP-2027: **dropped:missing**
- ORA.PA `XS2397086252` 4% 18-SEP-2027: **dropped:missing**
- ORA.PA `XS2254183499` 4% 18-SEP-2027: **dropped:missing**
- ORA.PA `XS2240463674` 4% 18-SEP-2027: **dropped:missing**
- ORA.PA `XS2809218238` 5.75% 30-APR-2029: **dropped:missing**
- ORA.PA `XS2809217263` 5.75% 30-APR-2029: **dropped:missing**
- PI `US453204AD18` 1.125% 15-MAY-2027: **dropped:missing**
- PMT `US70931T7072` 9% 15-FEB-2030: **dropped:missing**
- PMT `US70931T8062` 9% 15-JUN-2030: **dropped:missing**
- PNC `US693475AQ81` 5% perpetual: **dropped:missing**
- RGA `US7593518852` 7.125% 15-OCT-2052: **dropped:missing**
- RILY `US05580M7939` 5% 31-DEC-2026: **dropped:missing**
- RY `CA780086UA00` 2.14% 03-NOV-2031: **dropped:missing**
- SF `US8606306079` 5.2% 15-OCT-2047: **dropped:missing**
- SRE `US8168516040` 5.75% 01-JUL-2079: **dropped:missing**
- SUN.AX `AU0000173551` 7.593% perpetual: **dropped:missing**
- SUN.AX `AU0000329104` 7.493% perpetual: **dropped:missing**
- TMUS `US87264A1051` 6.25% 01-SEP-2069: **dropped:missing**
- TMUS `US87264A2042` 5.5% 01-MAR-2070: **dropped:missing**
- TMUS `US87264A3032` 5.5% 01-JUN-2070: **dropped:missing**
- UNM `US91529Y6014` 6.25% 15-JUN-2058: **dropped:missing**
- WBC.AX `AU0000306557` 7.831% perpetual: **dropped:missing**
- WBC.AX `AU0000172470` 7.626% perpetual: **dropped:missing**
- WBC.AX `AU0000114837` 8.131% perpetual: **dropped:missing**
- WBC.AX `AU0000229452` 8.131% perpetual: **dropped:missing**
- WRB `US0844237067` 5.7% 30-MAR-2058: **dropped:missing**
- WRB `US0844238057` 5.1% 30-DEC-2059: **dropped:missing**
- WRB `US0844238883` 4.25% 30-SEP-2060: **dropped:missing**
- WYFI `US964715AA43` 4.5% 01-FEB-2031: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,553 | 20,540 | 20,366 |
| China | 441 | 437 | 1,908 | 1,901 |
| Taiwan | 235 | 233 | 1,397 | 1,310 |
| India | 208 | 207 | 2,406 | 2,394 |
| Canada | 134 | 138 | 1,113 | 1,126 |
| UK | 132 | 135 | 1,816 | 2,167 |
| Hong Kong | 111 | 121 | 959 | 969 |
| France | 105 | 105 | 2,986 | 3,028 |
| Japan | 101 | 102 | 2,125 | 2,120 |
| Sweden | 98 | 100 | 972 | 1,092 |
| Switzerland | 89 | 89 | 1,158 | 1,172 |
| Germany | 87 | 88 | 2,163 | 2,202 |
| Norway | 64 | 64 | 874 | 884 |
| Australia | 63 | 63 | 1,038 | 1,029 |
| Italy | 53 | 53 | 1,202 | 1,232 |
| Spain | 43 | 42 | 516 | 522 |
| Korea | 33 | 34 | 625 | 625 |
| Finland | 31 | 31 | 433 | 436 |
| Netherlands | 27 | 28 | 218 | 221 |
| Poland | 28 | 28 | 135 | 138 |
| Denmark | 25 | 25 | 684 | 693 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->273; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 83->84; HSBA.L 241->248; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3678 rows/entries, md5 fb7dbba3)

- gate: 14 unexplained losses vs the live pack

Candidate: master 45,443 bonds / 3,709 companies (control 45,411 bonds / 3,706 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,709; losses 370 {'matured': 81, 'dual_line': 159, 'capped': 15, 'dropped:missing': 11, 'moved': 43, 'dropped:under_usd50m': 1, 'merged_twin': 60}; FIRDS bonds 30,513, attribution errors 0 (control 0).

### New unexplained losses (14)

- 2455.TW `TW0002455201` 0% 23-JAN-2029: **dropped:missing**
- 2455.TW `TW0002455300` 0% 27-JAN-2029: **dropped:missing**
- 2891.TW `TW000F012D24` S25CTBC120 114-123 31.86% 20 · 24-NOV-2026: **dropped:missing**
- 2891.TW `TW000F012EP8` 19.52% 03-DEC-2026: **dropped:missing**
- 2891.TW `TW000F012EQ6` 23.72% 03-DEC-2026: **dropped:missing**
- 2891.TW `TW000F012GC1` S26CTBC96 115-100 26.91% 202 · 25-JAN-2027: **dropped:missing**
- 4958.TW `XS3170882131` 0% 25-SEP-2030: **dropped:missing**
- 6209.TW `TW0006209307` 0% 23-OCT-2028: **dropped:missing**
- 6547.TWO `TW0006547201` 0% 19-MAR-2029: **dropped:missing**
- 8027.TWO `TW0008027301` 0% 13-JUL-2027: **dropped:missing**
- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**
- INGA.AS `XS2911644982` 5.7% 08-MAY-2035: **moved** -> ING (registry_code)
- INGA.AS `XS2911640998` 5% 07-JAN-2036: **moved** -> ING (registry_code)
- SAN.MC `XS2431022438` 0% 26-JAN-2062: **moved** -> SAN (registry_code)

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,551 | 20,540 | 20,132 |
| China | 441 | 437 | 1,908 | 1,896 |
| Taiwan | 235 | 238 | 1,397 | 1,341 |
| India | 208 | 207 | 2,406 | 2,394 |
| Canada | 134 | 136 | 1,113 | 1,263 |
| UK | 132 | 132 | 1,816 | 2,132 |
| Hong Kong | 111 | 117 | 959 | 963 |
| France | 105 | 105 | 2,986 | 2,980 |
| Japan | 101 | 100 | 2,125 | 2,103 |
| Sweden | 98 | 97 | 972 | 968 |
| Switzerland | 89 | 89 | 1,158 | 1,154 |
| Germany | 87 | 87 | 2,163 | 2,159 |
| Australia | 63 | 64 | 1,038 | 1,036 |
| Norway | 64 | 64 | 874 | 872 |
| Italy | 53 | 53 | 1,202 | 1,200 |
| Singapore | 48 | 48 | 301 | 300 |
| Spain | 43 | 41 | 516 | 514 |
| Korea | 33 | 33 | 625 | 621 |
| Finland | 31 | 31 | 433 | 432 |
| Poland | 28 | 28 | 135 | 134 |
| Netherlands | 27 | 26 | 218 | 216 |
| Denmark | 25 | 25 | 684 | 683 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->275; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 83->82; HSBA.L 241->240; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (53346 rows/entries, md5 d9295cc7), ibkr_giants.json (242577 rows/entries, md5 b47b16ee)

- gate: 63 unexplained losses vs the live pack

Candidate: master 45,935 bonds / 3,715 companies (control 45,411 bonds / 3,706 rows: the sources as they stood when this unit was judged); pack rows 3,713 (live) -> 3,715; losses 568 {'dropped:missing': 60, 'dual_line': 99, 'capped': 182, 'merged_twin': 134, 'matured': 48, 'moved': 43, 'dropped:under_usd50m': 1, 'listed_child': 1}; FIRDS bonds 30,488, attribution errors 0 (control 0).

### New unexplained losses (63)

- 0001.HK `XS0276103156` 5.625% 24-NOV-2026: **dropped:missing**
- 0165.HK `CND1000784D4` 3.21% 23-NOV-2026: **dropped:missing**
- 024110.KS `KR310514GBB6` 2.32% 26-NOV-2026: **dropped:missing**
- 030200.KS `KR6095237EB4` 4.931% 27-NOV-2026: **dropped:missing**
- 030200.KS `KR6095239F27` 4.454% 27-NOV-2026: **dropped:missing**
- 1788.HK `CND10007C1P3` 2.95% 24-NOV-2026: **dropped:missing**
- 1788.HK `CND10009ZTZ4` 1.72% 27-NOV-2026: **dropped:missing**
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 2007.HK `TH9326076B09` 7% 23-NOV-2026: **dropped:missing**
- 3698.HK `CND100077528` 2.78% 22-NOV-2026: **dropped:missing**
- 600350.SS `CND1000BFN39` 1.44% 25-NOV-2026: **dropped:missing**
- 7267.T `XS2264545273` 0.75% 25-NOV-2026: **dropped:missing**
- 8591.T `JP320045APB8` 0.43% 27-NOV-2026: **dropped:missing**
- 8591.T `MYBUG2303355` 4.03% 27-NOV-2026: **dropped:missing**
- 8593.T `XS2411217982` 2.002% 26-NOV-2026: **dropped:missing**
- 8601.T `XS3468286334` 4.08% 24-NOV-2026: **dropped:missing**
- 8601.T `JP350220APB0` 0.575% 27-NOV-2026: **dropped:missing**
- EDN `AR0140482933` 9.75% 22-NOV-2026: **dropped:missing**
- FHN `US337158DH95` 3.8% 27-NOV-2026: **dropped:missing**
- HEIM-PREF.ST `XS2412106853` Float 23-NOV-2026: **dropped:missing**
- HIFS `US433323QA37` 3.8% 23-NOV-2026: **dropped:missing**
- ISN.SW `CH1568297597` 0.5% 27-NOV-2026: **dropped:missing**
- KGC `US496902AP26` 4.5% 15-JUL-2027: **dropped:missing**
- MRX `XS2428205509` 0% 23-NOV-2026: **dropped:missing**
- NAVI `XS0211497648` 2.76% 15-MAR-2035: **dropped:missing**
- NAVI `US78442FDW59` 6.465% 13-MAR-2036: **dropped:missing**
- NAVI `US78442FDZ80` 6.72% 13-JUN-2036: **dropped:missing**
- NAVI `US78442FEB04` 6.85% 07-JUL-2036: **dropped:missing**
- NBN `US66405SGQ75` 3.9% 27-NOV-2026: **dropped:missing**
- NWE `US66807TAA07` 5.073% 21-MAR-2030: **moved** -> HZN (ibkr_family:firds_disagrees)
- PEO.WA `PLO234801176` 0% 26-NOV-2026: **dropped:missing**
- PFBC `US740367WW38` 3.6% 27-NOV-2026: **dropped:missing**
- PFBC `US740367XC64` 3.65% 27-NOV-2026: **dropped:missing**
- PFBC `US740367XD48` 3.7% 27-NOV-2026: **dropped:missing**
- PFBC `US740367XP77` 3.75% 27-NOV-2026: **dropped:missing**
- PFBC `US740367YK71` 3.9% 27-NOV-2026: **dropped:missing**
- SLM `US78490FA413` 6% 15-DEC-2026: **dropped:missing**
- SLM `US78490FZQ52` 6% 15-DEC-2026: **dropped:missing**
- SLM `US78490GAF46` 6% 15-MAR-2027: **dropped:missing**
- SLM `US78490FDS56` 5% 15-JUN-2028: **dropped:missing**
- SLM `US78490FES48` 5.25% 15-DEC-2028: **dropped:missing**
- SLM `US78490FJJ93` 6% 15-MAR-2029: **moved** -> NAVI (lei_group)
- SLM `US78490FKA65` 5.75% 15-MAR-2029: **dropped:missing**
- SLM `US78490FKS73` 5.7% 15-MAR-2029: **dropped:missing**
- SLM `US78490FLW76` 6% 15-JUN-2029: **dropped:missing**
- SLM `US78490FLY33` 6% 15-JUN-2029: **dropped:missing**
- SLM `US78490FMQ99` 6.25% 15-JUN-2029: **dropped:missing**
- SLM `US78490FVN67` 5.5% 15-DEC-2030: **dropped:missing**
- SLM `US78490FYW30` 6.5% 15-SEP-2031: **dropped:missing**
- SLM `US78490FZC66` 6.35% 15-SEP-2031: **dropped:missing**
- SLM `US78490FA587` 6.05% 15-DEC-2031: **dropped:missing**
- SLM `US78490FZL65` 6.2% 15-DEC-2031: **dropped:missing**
- SLM `US78490FC724` 5.8% 15-MAR-2032: **dropped:missing**
- SLM `US78490FC492` 5.65% 15-MAR-2032: **dropped:missing**
- SLM `US78490GAH02` 5.85% 15-MAR-2032: **dropped:missing**
- SLM `US78490GAJ67` 6% 15-MAR-2037: **dropped:missing**
- TPR `US876030AC11` 7% 27-NOV-2026: **dropped:missing**
- UVE `US91359VAE74` 7.75% 30-JUN-2031: **dropped:missing**
- VEND.OL `NO0012484494` 3.95% 28-MAR-2029: **dropped:missing**
- XP `XS3245685907` 3.67% 23-NOV-2026: **dropped:missing**
- XP `XS3430666860` 3.92% 23-NOV-2026: **dropped:missing**
- XP `XS3456346900` 4.06% 23-NOV-2026: **dropped:missing**
- XP `XS3486683314` 3.8% 24-NOV-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,557 | 1,560 | 20,540 | 20,462 |
| China | 441 | 437 | 1,908 | 1,908 |
| Taiwan | 235 | 233 | 1,397 | 1,343 |
| India | 208 | 207 | 2,406 | 2,394 |
| Canada | 134 | 136 | 1,113 | 1,122 |
| UK | 132 | 132 | 1,816 | 2,144 |
| Hong Kong | 111 | 117 | 959 | 1,022 |
| France | 105 | 105 | 2,986 | 2,996 |
| Japan | 101 | 100 | 2,125 | 2,147 |
| Sweden | 98 | 97 | 972 | 993 |
| Switzerland | 89 | 89 | 1,158 | 1,180 |
| Germany | 87 | 87 | 2,163 | 2,174 |
| Australia | 63 | 64 | 1,038 | 1,040 |
| Norway | 64 | 64 | 874 | 890 |
| Singapore | 48 | 48 | 301 | 300 |
| Spain | 43 | 42 | 516 | 548 |
| Korea | 33 | 33 | 625 | 640 |
| Finland | 31 | 31 | 433 | 434 |
| Poland | 28 | 28 | 135 | 139 |
| Netherlands | 27 | 27 | 218 | 221 |
| Denmark | 25 | 25 | 684 | 686 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->279; SUN 26->26; ET 65->65; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 114->114; 7203.T 92->92; BMW.DE 83->82; HSBA.L 241->240; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

