# Bond-source promotion 2026-12-18 - firds: PROMOTED, taiwan: PROMOTED, ibkr: PROMOTED

Baseline: the live pack https://markets.digantdc.com/data/company_bonds.json (md5 9b403c7f, 3698 rows; web_public equal: False). Control (the sources live before this run, no candidate): 44,866 bonds, pack rows 3,693, losses {'matured': 88, 'dual_line': 65, 'near_floor': 63, 'capped': 3}, unexplained 0, FIRDS attribution errors 0.

Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current sources already produce, and the master / pack do not shrink by more than 2% (pipeline/bond_promote.py). Held candidates stay in data/bond_sources_staged/.

## firds: PROMOTED

Files: firds.json (42259 rows/entries, md5 66fc9ff0), lei/company_lei.json (7870 rows/entries, md5 ab4e8295), lei/group_leis.json (7430 rows/entries, md5 75d627a6), lei/group_listed_children.json (2 rows/entries, md5 e7056861)


Candidate: master 45,531 bonds / 3,716 companies (control 44,866 bonds / 3,693 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,718; losses 292 {'matured': 88, 'merged_twin': 20, 'capped': 44, 'dual_line': 57, 'listed_child': 1, 'redeemed': 14, 'near_floor': 60, 'amount_cut': 6, 'reclassified': 2}; FIRDS bonds 31,086, attribution errors 0 (control 0).

Named by evidence (bond_qa.explain; rows in promote_qa_2026-12-18.json evidence_rows): {'dual_line': 48, 'near_floor': 60, 'redeemed': 14, 'matured': 11, 'amount_cut': 6, 'reclassified': 2}


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,552 | 1,564 | 20,407 | 20,321 |
| China | 434 | 431 | 1,876 | 1,875 |
| Taiwan | 234 | 233 | 1,374 | 1,368 |
| India | 206 | 206 | 2,365 | 2,360 |
| UK | 132 | 136 | 1,810 | 2,143 |
| Canada | 132 | 135 | 1,104 | 1,127 |
| Hong Kong | 116 | 119 | 954 | 965 |
| France | 105 | 105 | 2,969 | 3,027 |
| Japan | 100 | 101 | 2,105 | 2,103 |
| Sweden | 97 | 97 | 957 | 982 |
| Switzerland | 89 | 89 | 1,145 | 1,161 |
| Germany | 87 | 88 | 2,154 | 2,204 |
| Australia | 63 | 63 | 1,030 | 1,051 |
| Norway | 64 | 63 | 868 | 815 |
| Italy | 53 | 53 | 1,189 | 1,221 |
| Singapore | 48 | 48 | 299 | 300 |
| Spain | 42 | 41 | 510 | 518 |
| Korea | 33 | 34 | 618 | 622 |
| Finland | 31 | 31 | 429 | 425 |
| Netherlands | 27 | 28 | 218 | 225 |
| Poland | 28 | 28 | 130 | 132 |
| Denmark | 25 | 25 | 683 | 701 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->274; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->112; 7203.T 90->90; BMW.DE 82->86; HSBA.L 239->246; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

## taiwan: PROMOTED

Files: taiwan.json (3647 rows/entries, md5 8d5f2982)


Candidate: master 45,575 bonds / 3,721 companies (control 45,531 bonds / 3,718 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,723; losses 315 {'matured': 88, 'merged_twin': 20, 'capped': 54, 'dual_line': 46, 'redeemed': 18, 'listed_child': 7, 'dropped:missing': 22, 'near_floor': 60}; FIRDS bonds 31,086, attribution errors 0 (control 0).

Named by evidence (bond_qa.explain; rows in promote_qa_2026-12-18.json evidence_rows): {'dual_line': 37, 'near_floor': 60, 'redeemed': 18, 'matured': 11}


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,552 | 1,564 | 20,407 | 20,329 |
| China | 434 | 431 | 1,876 | 1,875 |
| Taiwan | 234 | 240 | 1,374 | 1,411 |
| India | 206 | 206 | 2,365 | 2,360 |
| UK | 132 | 136 | 1,810 | 2,157 |
| Canada | 132 | 135 | 1,104 | 1,127 |
| Hong Kong | 116 | 118 | 954 | 952 |
| France | 105 | 105 | 2,969 | 3,027 |
| Japan | 100 | 101 | 2,105 | 2,097 |
| Sweden | 97 | 97 | 957 | 982 |
| Switzerland | 89 | 89 | 1,145 | 1,161 |
| Germany | 87 | 88 | 2,154 | 2,204 |
| Australia | 63 | 63 | 1,030 | 1,051 |
| Norway | 64 | 63 | 868 | 815 |
| Italy | 53 | 53 | 1,189 | 1,221 |
| Singapore | 48 | 48 | 299 | 300 |
| Spain | 42 | 41 | 510 | 518 |
| Korea | 33 | 34 | 618 | 622 |
| Finland | 31 | 31 | 429 | 425 |
| Poland | 28 | 28 | 130 | 132 |
| Netherlands | 27 | 27 | 218 | 223 |
| Denmark | 25 | 25 | 683 | 701 |

Spot checks (n_all live -> candidate): CRWV 8->8; F 275->274; SUN 26->26; ET 64->64; 373220.KS 17->17; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->81; NGG 112->112; 7203.T 90->90; BMW.DE 82->86; HSBA.L 239->247; SIE.DE 45->45; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->1

## ibkr: PROMOTED

Files: ibkr.json (52516 rows/entries, md5 e883c917), ibkr_giants.json (231070 rows/entries, md5 8ff16b85)


Candidate: master 47,188 bonds / 3,728 companies (control 45,575 bonds / 3,723 rows: the sources as they stood when this unit was judged); pack rows 3,698 (live) -> 3,729; losses 616 {'matured': 88, 'capped': 274, 'merged_twin': 89, 'dual_line': 58, 'dropped:missing': 39, 'listed_child': 7, 'near_floor': 60, 'same_terms': 1}; FIRDS bonds 31,693, attribution errors 0 (control 0).

Named by evidence (bond_qa.explain; rows in promote_qa_2026-12-18.json evidence_rows): {'dual_line': 37, 'near_floor': 60, 'matured': 74, 'same_terms': 1}


| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |
|---|---:|---:|---:|---:|
| United States | 1,552 | 1,570 | 20,407 | 21,560 |
| China | 434 | 431 | 1,876 | 1,885 |
| Taiwan | 234 | 240 | 1,374 | 1,435 |
| India | 206 | 206 | 2,365 | 2,366 |
| UK | 132 | 136 | 1,810 | 2,201 |
| Canada | 132 | 135 | 1,104 | 1,162 |
| Hong Kong | 116 | 118 | 954 | 1,011 |
| France | 105 | 105 | 2,969 | 3,039 |
| Japan | 100 | 101 | 2,105 | 2,150 |
| Sweden | 97 | 97 | 957 | 999 |
| Switzerland | 89 | 89 | 1,145 | 1,174 |
| Germany | 87 | 88 | 2,154 | 2,221 |
| Australia | 63 | 63 | 1,030 | 1,057 |
| Norway | 64 | 63 | 868 | 832 |
| Italy | 53 | 53 | 1,189 | 1,230 |
| Singapore | 48 | 48 | 299 | 300 |
| Spain | 42 | 41 | 510 | 545 |
| Korea | 33 | 34 | 618 | 641 |
| Finland | 31 | 31 | 429 | 426 |
| Poland | 28 | 28 | 130 | 136 |
| Netherlands | 27 | 27 | 218 | 229 |
| Denmark | 25 | 25 | 683 | 704 |

Spot checks (n_all live -> candidate): CRWV 8->9; F 275->278; SUN 26->31; ET 64->67; 373220.KS 17->19; 051910.KS 15->15; H78.SI 20->20; VSNT 1->1; CMCSA 81->87; NGG 112->118; 7203.T 90->90; BMW.DE 82->86; HSBA.L 239->252; SIE.DE 45->46; AVB 17->17; EQR 11->13; 600036.SS 6->6; ROL 1->3

