# Bond-source promotion 2026-12-17 - firds: HELD, taiwan: HELD, ibkr: HELD

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 9b403c7f, 3698 rows; web_public equal: False). Control (the sources live before this run, no candidate): 44,886 bonds, pack rows 3,690, losses {'matured': 71, 'dual_line': 101, 'moved': 6, 'dropped:under_usd50m': 64, 'capped': 8}, unexplained 70, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: HELD

Files: firds.json (41853 rows/entries, md5 5f3c97a5), lei/company_lei.json (7870 rows/entries, md5 ab4e8295), lei/group_leis.json (7430 rows/entries, md5 75d627a6), lei/group_listed_children.json (2 rows/entries, md5 e7056861)

- gate: 109 unexplained losses vs the live pack

Candidate: master 45,570 bonds / 3,713 companies (control 44,886 bonds / 3,690 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,715; losses 407 {'matured': 71, 'dual_line': 94, 'merged_twin': 22, 'capped': 43, 'moved': 7, 'dropped:under_usd50m': 63, 'listed_child': 1, 'dropped:missing': 106}; FIRDS bonds 30,900, attribution errors 0 (control 0).

### New unexplained losses (109)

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
- BCS `XS2194325770` 1% 15-DEC-2026: **dropped:missing**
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
- GL `US37959E3009` 4.25% 15-JUN-2061: **dropped:missing**
- HTGC `US4270968476` 6.25% 30-OCT-2033: **dropped:missing**
- IAG.AX `AU0000253197` 8.174% perpetual: **dropped:missing**
- IAG.AX `AU0000324014` 7.893% perpetual: **dropped:missing**
- IF.MI `XS2736450557` 5.5% 18-DEC-2026: **dropped:missing**
- IF.MI `XS2361258317` 8.089% 07-OCT-2031: **dropped:missing**
- KKR `US48251W6093` 6.875% 01-JUN-2065: **dropped:missing**
- LITE `US55024UAF66` 0.5% 15-JUN-2028: **dropped:missing**
- LITE `US55024UAG40` 1.5% 15-DEC-2029: **dropped:missing**
- LLC.AX `AU3CB0259224` 5.425% 07-DEC-2028: **dropped:missing**
- LLOY.L `US53944YAP88` 1.627% 11-MAY-2027: **dropped:missing**
- LUMN `US74913G8731` 0% 15-JUN-2057: **dropped:missing**
- METC `US75134P7096` 8.375% 30-NOV-2029: **dropped:missing**
- METC `US75134P8086` 8.25% 31-JUL-2030: **dropped:missing**
- MFA `US55272X7066` 8.875% 15-FEB-2029: **dropped:missing**
- MFIC `US03761U6010` 8% 15-DEC-2028: **dropped:missing**
- MGPI `US55303JAA43` 1.875% 15-NOV-2041: **moved** -> CASK (lei_group)
- MING.OL `NO0013152405` Float 16-AUG-2034: **dropped:under_usd50m**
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
- STB.OL `NO0013625368` Float 07-AUG-2028: **dropped:under_usd50m**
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
| United States | 1,552 | 1,554 | 20,407 | 20,647 |
| China | 434 | 434 | 1,876 | 1,878 |
| Taiwan | 234 | 232 | 1,374 | 1,293 |
| India | 206 | 206 | 2,365 | 2,360 |
| Canada | 132 | 142 | 1,104 | 1,135 |
| UK | 132 | 136 | 1,810 | 1,833 |
| Hong Kong | 116 | 115 | 954 | 951 |
| France | 105 | 105 | 2,969 | 3,020 |
| Japan | 100 | 101 | 2,105 | 2,108 |
| Sweden | 97 | 100 | 957 | 1,083 |
| Switzerland | 89 | 89 | 1,145 | 1,162 |
| Germany | 87 | 88 | 2,154 | 2,217 |
| Australia | 63 | 63 | 1,030 | 1,026 |
| Norway | 64 | 63 | 868 | 819 |
| Italy | 53 | 53 | 1,189 | 1,224 |
| Singapore | 48 | 48 | 299 | 300 |
| Spain | 42 | 41 | 510 | 518 |
| Korea | 33 | 34 | 618 | 622 |
| Finland | 31 | 31 | 429 | 428 |
| Poland | 28 | 28 | 130 | 135 |
| Netherlands | 27 | 27 | 218 | 220 |
| Denmark | 25 | 25 | 683 | 705 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->272; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->114; 7203.T 90->90; BMW.DE 82->86; HSBA.L 239->246; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

## taiwan: HELD

Files: taiwan.json (3647 rows/entries, md5 8d5f2982)

- gate: 18 unexplained losses vs the live pack

Candidate: master 44,931 bonds / 3,695 companies (control 44,886 bonds / 3,690 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,697; losses 284 {'matured': 71, 'dual_line': 108, 'moved': 6, 'capped': 17, 'dropped:missing': 18, 'dropped:under_usd50m': 64}; FIRDS bonds 30,187, attribution errors 0 (control 0).

### New unexplained losses (18)

- 2351.TW `TW0002351103` 0% 17-JUN-2028: **dropped:missing**
- 2455.TW `TW0002455201` 0% 23-JAN-2029: **dropped:missing**
- 2455.TW `TW0002455300` 0% 27-JAN-2029: **dropped:missing**
- 2883.TW `TW000B955608` 0.59% 20-DEC-2026: **dropped:missing**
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
| United States | 1,552 | 1,549 | 20,407 | 20,445 |
| China | 434 | 433 | 1,876 | 1,871 |
| Taiwan | 234 | 239 | 1,374 | 1,334 |
| India | 206 | 206 | 2,365 | 2,360 |
| Canada | 132 | 138 | 1,104 | 1,110 |
| UK | 132 | 132 | 1,810 | 1,808 |
| Hong Kong | 116 | 112 | 954 | 943 |
| France | 105 | 105 | 2,969 | 2,961 |
| Japan | 100 | 99 | 2,105 | 2,087 |
| Sweden | 97 | 97 | 957 | 947 |
| Switzerland | 89 | 89 | 1,145 | 1,141 |
| Germany | 87 | 87 | 2,154 | 2,150 |
| Australia | 63 | 64 | 1,030 | 1,025 |
| Norway | 64 | 62 | 868 | 804 |
| Italy | 53 | 53 | 1,189 | 1,185 |
| Spain | 42 | 41 | 510 | 509 |
| Korea | 33 | 33 | 618 | 617 |
| Finland | 31 | 31 | 429 | 425 |
| Poland | 28 | 28 | 130 | 129 |
| Netherlands | 27 | 26 | 218 | 216 |
| Denmark | 25 | 25 | 683 | 679 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->275; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->112; 7203.T 90->89; BMW.DE 82->82; HSBA.L 239->240; SIE.DE 45->45; AVB 17->17; EQR 11->11; 600036.SS 6->6; ROL 1->1

## ibkr: HELD

Files: ibkr.json (52466 rows/entries, md5 49565d65), ibkr_giants.json (232543 rows/entries, md5 e18adcc4)

- gate: 48 unexplained losses vs the live pack

Candidate: master 45,401 bonds / 3,698 companies (control 44,886 bonds / 3,690 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,699; losses 523 {'matured': 50, 'dual_line': 101, 'capped': 179, 'merged_twin': 74, 'dropped:missing': 45, 'moved': 9, 'dropped:under_usd50m': 64, 'listed_child': 1}; FIRDS bonds 30,161, attribution errors 0 (control 0).

### New unexplained losses (48)

- 0440.HK `XS3507612763` 4% 16-DEC-2026: **dropped:missing**
- 1882.HK `CND1000BF947` 1.5% 14-DEC-2026: **dropped:missing**
- 1928.HK `US80007RAG02` 4.375% 18-JUN-2030: **moved** -> LVS (tv_family)
- 600350.SS `CND1000BJLL8` 1.32% 16-DEC-2026: **dropped:missing**
- ALLY `US02006DA926` 1.75% 15-DEC-2026: **dropped:missing**
- ALLY `US02006DB593` 1.75% 15-DEC-2026: **dropped:missing**
- ALLY `US02006DB346` 1.8% 15-DEC-2026: **dropped:missing**
- ALLY `US02006DB759` 1.8% 15-DEC-2026: **dropped:missing**
- FFH.TO `CA303901AY83` 4.7% 16-DEC-2026: **dropped:missing**
- FHN `US337158DU07` 3.85% 14-DEC-2026: **dropped:missing**
- GFL `US36168QAF19` 5.125% 15-DEC-2026: **dropped:missing**
- KB `KR6060004G64` Float 16-DEC-2026: **dropped:missing**
- KGC `US496902AP26` 4.5% 15-JUL-2027: **dropped:missing**
- KRU.WA `PLKRK0000689` Float 16-DEC-2026: **dropped:missing**
- NAVI `XS0211497648` 2.76% 15-MAR-2035: **dropped:missing**
- NAVI `US78442FDW59` 6.465% 13-MAR-2036: **dropped:missing**
- NAVI `US78442FDZ80` 6.72% 13-JUN-2036: **dropped:missing**
- NAVI `US78442FEB04` 6.85% 07-JUL-2036: **dropped:missing**
- NBN `US66405SFZ83` 3.75% 16-DEC-2026: **dropped:missing**
- NBN `US66405SGL88` 4% 16-DEC-2026: **dropped:missing**
- NP3.ST `SE0020847424` Float 14-DEC-2026: **dropped:missing**
- NWE `US66807TAA07` 5.073% 21-MAR-2030: **moved** -> HZN (ibkr_family:firds_disagrees)
- PFBC `US740367WF05` 4.15% 14-DEC-2026: **dropped:missing**
- PRU `US74432BAN82` 4.45% 15-DEC-2026: **dropped:missing**
- SB1NO.OL `XS2567401927` 3.464% 15-DEC-2026: **dropped:missing**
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
- URI `US911365BK93` 6.5% 15-DEC-2026: **dropped:missing**
- UVE `US91359VAE74` 7.75% 30-JUN-2031: **dropped:missing**
- VEND.OL `NO0012484494` 3.95% 28-MAR-2029: **dropped:missing**

| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,552 | 1,558 | 20,407 | 20,632 |
| China | 434 | 433 | 1,876 | 1,883 |
| Taiwan | 234 | 232 | 1,374 | 1,325 |
| India | 206 | 206 | 2,365 | 2,360 |
| Canada | 132 | 138 | 1,104 | 1,117 |
| UK | 132 | 132 | 1,810 | 1,819 |
| Hong Kong | 116 | 112 | 954 | 997 |
| France | 105 | 105 | 2,969 | 2,977 |
| Japan | 100 | 99 | 2,105 | 2,128 |
| Sweden | 97 | 97 | 957 | 972 |
| Switzerland | 89 | 89 | 1,145 | 1,166 |
| Germany | 87 | 87 | 2,154 | 2,165 |
| Australia | 63 | 64 | 1,030 | 1,029 |
| Norway | 64 | 62 | 868 | 822 |
| Italy | 53 | 53 | 1,189 | 1,187 |
| Spain | 42 | 41 | 510 | 542 |
| Korea | 33 | 33 | 618 | 636 |
| Finland | 31 | 31 | 429 | 427 |
| Poland | 28 | 28 | 130 | 131 |
| Netherlands | 27 | 26 | 218 | 219 |
| Denmark | 25 | 25 | 683 | 682 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->279; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->112; 7203.T 90->89; BMW.DE 82->82; HSBA.L 239->239; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

