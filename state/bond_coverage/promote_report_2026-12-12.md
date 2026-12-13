# Bond-source promotion 2026-12-12 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 820785ff, 3698 rows; web_public equal: False). Control (the sources live before this run, no candidate): 45,101 bonds, pack rows 3,698, losses {'matured': 87, 'dual_line': 12, 'moved': 82, 'dropped:missing': 3, 'capped': 1}, unexplained 85, FIRDS attribution errors 1.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41896 rows/entries, md5 6f099aa7), lei/company_lei.json (7859 rows/entries, md5 50c9d67a), lei/group_leis.json (7419 rows/entries, md5 44d46b37), lei/group_listed_children.json (2 rows/entries, md5 557283b1)

- gate: 105 unexplained losses vs the live pack

Candidate: master 45,738 bonds / 3,719 companies (control 45,101 bonds / 3,698 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,721; losses 347 {'matured': 86, 'merged_twin': 21, 'capped': 37, 'dual_line': 12, 'listed_child': 1, 'dropped:missing': 106, 'moved': 83, 'dropped:under_usd50m': 1}; FIRDS bonds 31,018, attribution errors 0 (control 1).

### New unexplained losses (105)

- 8411.T `US60700JFY64` MIZUHO Float 12/10/26 · 10-DEC-2026: **dropped:missing**
- 8411.T `US60700JFZ30` MIZUHO Float 12/21/26 · 21-DEC-2026: **dropped:missing**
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
- BCS `US06738ECF07` 5.829% 09-MAY-2027: **dropped:missing**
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
- DNB.OL `NO0011151672` DNBNO Float 02/17/32 BOND · 17-FEB-2032: **dropped:missing**
- DNB.OL `XS2408970759` DNBNO Float 02/17/32 BOND · 17-FEB-2032: **dropped:missing**
- DTE `US2333318598` 5.25% 01-DEC-2077: **dropped:missing**
- DTE `US2333318267` 4.375% 15-OCT-2080: **dropped:missing**
- EBP.WA `PLBZ00000358` EBP0927 · 30-SEP-2027: **dropped:missing**
- ETR `US29364D1000` 4.875% 01-SEP-2066: **dropped:missing**
- FPAR-A.ST `SE0013886264` Float 06-FEB-2031: **dropped:under_usd50m**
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
- NA.TO `XS2334864001` NatlBankCanada  29 04 2031   · 29-APR-2031: **dropped:missing**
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
- ORA.PA `XS2397243887` 5.125% 30-SEP-2029: **dropped:missing**
- ORA.PA `XS2397198487` 5.125% 30-SEP-2029: **dropped:missing**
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
- WBC.AX `XS3200096777` WSTP Float 09/26/30 · 26-SEP-2030: **dropped:missing**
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
| United States | 1,549 | 1,557 | 20,531 | 20,602 |
| China | 437 | 435 | 1,888 | 1,883 |
| Taiwan | 233 | 234 | 1,303 | 1,375 |
| India | 207 | 206 | 2,379 | 2,365 |
| UK | 132 | 136 | 1,811 | 1,836 |
| Canada | 139 | 135 | 1,118 | 1,124 |
| Hong Kong | 112 | 119 | 950 | 961 |
| France | 105 | 105 | 2,974 | 3,026 |
| Japan | 100 | 102 | 2,105 | 2,109 |
| Sweden | 97 | 100 | 960 | 1,089 |
| Switzerland | 89 | 89 | 1,149 | 1,167 |
| Germany | 87 | 88 | 2,158 | 2,211 |
| Norway | 63 | 64 | 870 | 880 |
| Australia | 63 | 62 | 1,035 | 1,031 |
| Italy | 53 | 53 | 1,192 | 1,229 |
| Singapore | 48 | 48 | 299 | 300 |
| Spain | 41 | 42 | 509 | 519 |
| Korea | 33 | 34 | 620 | 623 |
| Finland | 31 | 31 | 430 | 432 |
| Netherlands | 26 | 28 | 216 | 222 |
| Poland | 28 | 28 | 132 | 136 |
| Denmark | 25 | 25 | 683 | 711 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->272; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->114; 7203.T 91->90; BMW.DE 82->84; HSBA.L 240->246; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3654 rows/entries, md5 4346cda7)

- gate: 20 unexplained losses vs the live pack

Candidate: master 45,136 bonds / 3,700 companies (control 45,101 bonds / 3,698 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,702; losses 215 {'matured': 85, 'capped': 8, 'dropped:missing': 23, 'dual_line': 12, 'listed_child': 7, 'moved': 80}; FIRDS bonds 30,354, attribution errors 0 (control 1).

### New unexplained losses (20)

- 2351.TW `TW0002351103` 0% 17-JUN-2028: **dropped:missing**
- 2455.TW `TW0002455201` 0% 23-JAN-2029: **dropped:missing**
- 2455.TW `TW0002455300` 0% 27-JAN-2029: **dropped:missing**
- 2880.TW `TW000B926021` 0.96% 08-DEC-2026: **dropped:missing**
- 2883.TW `TW000B955608` 0.59% 20-DEC-2026: **dropped:missing**
- 2891.TW `TW000F012GU3` 13.68% 09-DEC-2026: **dropped:missing**
- 2891.TW `TW000F012GC1` S26CTBC96 115-100 26.91% 202 · 25-JAN-2027: **dropped:missing**
- 2891.TW `TW000F012FH2` 18.01% 02-JUN-2027: **dropped:missing**
- 2891.TW `TW000F012FX9` 14.29% 16-JUN-2027: **dropped:missing**
- 2891.TW `TW000F012G39` 23.48% 16-JUN-2027: **dropped:missing**
- 2891.TW `TW000F012G47` S26CTBC88 115-94 26.98% 2027 · 16-JUN-2027: **dropped:missing**
- 2891.TW `TW000F012GG2` 19.33% 20-JUL-2027: **dropped:missing**
- 2891.TW `TW000F012GR9` 12.36% 09-AUG-2027: **dropped:missing**
- 4958.TW `XS3170882131` 0% 25-SEP-2030: **dropped:missing**
- 6209.TW `TW0006209307` 0% 23-OCT-2028: **dropped:missing**
- 6547.TWO `TW0006547201` 0% 19-MAR-2029: **dropped:missing**
- 8027.TWO `TW0008027301` 0% 13-JUL-2027: **dropped:missing**
- 8091.TWO `TW0008091406` 0% 15-AUG-2027: **dropped:missing**
- 8422.TW `TW0008422106` 0% 22-NOV-2027: **dropped:missing**
- 8422.TW `TW0008422205` 0% 07-APR-2030: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,549 | 1,552 | 20,531 | 20,416 |
| China | 437 | 434 | 1,888 | 1,876 |
| Taiwan | 233 | 239 | 1,303 | 1,409 |
| India | 207 | 206 | 2,379 | 2,365 |
| UK | 132 | 132 | 1,811 | 1,810 |
| Canada | 139 | 132 | 1,118 | 1,104 |
| Hong Kong | 112 | 116 | 950 | 954 |
| France | 105 | 105 | 2,974 | 2,969 |
| Japan | 100 | 100 | 2,105 | 2,098 |
| Sweden | 97 | 97 | 960 | 957 |
| Switzerland | 89 | 89 | 1,149 | 1,145 |
| Germany | 87 | 87 | 2,158 | 2,154 |
| Norway | 63 | 64 | 870 | 868 |
| Australia | 63 | 63 | 1,035 | 1,030 |
| Italy | 53 | 53 | 1,192 | 1,189 |
| Spain | 41 | 42 | 509 | 510 |
| Korea | 33 | 33 | 620 | 618 |
| Finland | 31 | 31 | 430 | 429 |
| Poland | 28 | 28 | 132 | 130 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->275; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->112; 7203.T 91->90; BMW.DE 82->82; HSBA.L 240->239; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (52699 rows/entries, md5 a813c86f), ibkr_giants.json (234509 rows/entries, md5 99895699)

- gate: 62 unexplained losses vs the live pack

Candidate: master 45,615 bonds / 3,706 companies (control 45,101 bonds / 3,698 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,707; losses 463 {'matured': 54, 'capped': 175, 'merged_twin': 74, 'dropped:missing': 62, 'moved': 85, 'dual_line': 12, 'listed_child': 1}; FIRDS bonds 30,328, attribution errors 1 (control 1).

### New unexplained losses (62)

- 006800.KS `KR6006801DC5` 4.123% 08-DEC-2026: **dropped:missing**
- 030200.KS `KR6095233EC1` 4.759% 11-DEC-2026: **dropped:missing**
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 2882.TW `XS3503172952` 3.7% 11-DEC-2026: **dropped:missing**
- 3360.HK `CND1000BCZP4` 1.45% 07-DEC-2026: **dropped:missing**
- 3866.HK `CND100077684` 2.84% 06-DEC-2026: **dropped:missing**
- 4755.T `JP396721CKC8` 0.42% 11-DEC-2026: **dropped:missing**
- 601162.SS `XS3485434073` 4.2% 09-DEC-2026: **dropped:missing**
- 6301.T `XS2418150137` 1.8% 07-DEC-2026: **dropped:missing**
- 8593.T `XS2725836923` Float 07-DEC-2026: **dropped:missing**
- 8593.T `XS2092419600` 2.798% 11-DEC-2026: **dropped:missing**
- AKTIA.HE `XS2417407652` 0.4025% 08-DEC-2026: **dropped:missing**
- BCVN.SW `CH1404099959` 0% 09-DEC-2026: **dropped:missing**
- ENTRA.OL `NO0013769430` 4.98% 10-DEC-2026: **dropped:missing**
- FGR.PA `FR0128955087` Float 07-DEC-2026: **dropped:missing**
- FHN `US337158CV98` 3.8% 11-DEC-2026: **dropped:missing**
- HIFS `US433323PK28` 3.7% 11-DEC-2026: **dropped:missing**
- HIFS `US433323PQ97` 3.7% 10-DEC-2026: **dropped:missing**
- KB `KR6060001FC0` Float 09-DEC-2026: **dropped:missing**
- KB `KR6060002EC1` 2.92% 06-DEC-2026: **dropped:missing**
- KGC `US496902AP26` 4.5% 15-JUL-2027: **dropped:missing**
- KTB `KR103502G6C4` 1.5% 10-DEC-2026: **dropped:missing**
- KTB `KR103501GDC8` 3.875% 10-DEC-2026: **dropped:missing**
- NAVI `XS0211497648` 2.76% 15-MAR-2035: **dropped:missing**
- NAVI `US78442FDW59` 6.465% 13-MAR-2036: **dropped:missing**
- NAVI `US78442FDZ80` 6.72% 13-JUN-2036: **dropped:missing**
- NAVI `US78442FEB04` 6.85% 07-JUL-2036: **dropped:missing**
- NWE `US66807TAA07` 5.073% 21-MAR-2030: **moved** -> HZN (ibkr_family:firds_disagrees)
- ORK.OL `NO0013769554` 4.67% 09-DEC-2026: **dropped:missing**
- PEO.WA `PLO234800988` Float 08-DEC-2026: **dropped:missing**
- PEO.WA `PLO234801184` 0% 08-DEC-2026: **dropped:missing**
- PFBC `US740367XJ18` 3.7% 11-DEC-2026: **dropped:missing**
- PFBC `US740367YQ42` 3.95% 11-DEC-2026: **dropped:missing**
- ROGS.OL `NO0013091850` Float 07-DEC-2026: **dropped:missing**
- SHG `KR6000012FC0` Float 11-DEC-2026: **dropped:missing**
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
- UVE `US91359VAE74` 7.75% 30-JUN-2031: **dropped:missing**
- VEND.OL `NO0012484494` 3.95% 28-MAR-2029: **dropped:missing**
- WIHL.ST `SE0022420386` Float 10-DEC-2026: **dropped:missing**
- WKBN.SW `CH1568297092` 0.06% 07-DEC-2026: **dropped:missing**
- WKBN.SW `CH1525112509` 0.2% 11-DEC-2026: **dropped:missing**
- XP `XS3412687538` 4.11% 08-DEC-2026: **dropped:missing**
- XP `XS3503275094` 4.14% 09-DEC-2026: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,549 | 1,561 | 20,531 | 20,600 |
| China | 437 | 434 | 1,888 | 1,888 |
| Taiwan | 233 | 234 | 1,303 | 1,407 |
| India | 207 | 206 | 2,379 | 2,365 |
| UK | 132 | 132 | 1,811 | 1,822 |
| Canada | 139 | 132 | 1,118 | 1,111 |
| Hong Kong | 112 | 116 | 950 | 1,008 |
| France | 105 | 105 | 2,974 | 2,985 |
| Japan | 100 | 100 | 2,105 | 2,140 |
| Sweden | 97 | 97 | 960 | 982 |
| Switzerland | 89 | 89 | 1,149 | 1,170 |
| Germany | 87 | 87 | 2,158 | 2,169 |
| Norway | 63 | 64 | 870 | 886 |
| Australia | 63 | 63 | 1,035 | 1,034 |
| Italy | 53 | 53 | 1,192 | 1,191 |
| Spain | 41 | 42 | 509 | 543 |
| Korea | 33 | 33 | 620 | 637 |
| Finland | 31 | 31 | 430 | 431 |
| Poland | 28 | 28 | 132 | 133 |
| Netherlands | 26 | 27 | 216 | 221 |
| Denmark | 25 | 25 | 683 | 686 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->279; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->112; 7203.T 91->90; BMW.DE 82->82; HSBA.L 240->239; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

