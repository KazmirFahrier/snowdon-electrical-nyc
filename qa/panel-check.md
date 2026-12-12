# QA-01 panel check: Revit model against CALC-01

Portfolio study - not for construction.

Each circuit in the Revit model (`revit/py/b6_qa.py`) is matched by panel and circuit name to the circuit list behind CALC-01 (`data/place.json`). Branch-circuit loads must agree within 0.5 %; feeder circuits are compared by name only, because Revit carries the downstream connected load on a feeder and CALC-01 carries the demand load. Spares are matched by panel, poles and rating. Each schedule total must be the plain sum of its circuit loads, and E-601 note 1 must name every panel whose total is above its main rating. Each schedule view must show every slot of its circuits and spares, Supply From, no MCB rating on a panel without a main breaker, and the CALC-01 demand on a panel whose total is above its main. Where the model export carries the overcurrent device rating, it must equal the CALC-01 rating, and no LP-EM branch circuit may be above 15 A. The phase of each pole is read from the circuit number (slots 1-2 on A, 3-4 on B, 5-6 on C); the EVP two-pole circuits must sit on A-B, B-C and C-A as in CALC-01, and its heaviest line current must not exceed the CALC-01 value. A phase or rating problem counts as a difference.

Panels: 38. Circuits in CALC-01 (no spares): 584. Circuits in the model: 584. Spares in CALC-01: 1; in the model: 1. Panels with a difference: 0. Sheet-note differences: 0.

| Panel | Circuits CALC-01 | Circuits model | Branch VA CALC-01 | Branch VA model | Largest circuit difference | Ratings differing | OK |
|---|---|---|---|---|---|---|---|
| ELI-1 | 1 | 1 | 0 | 0 | 0.00 % | 0 | yes |
| EVP | 16 | 16 | 115,200 | 115,200 | 0.00 % | 0 | yes |
| HDP | 8 | 8 | 63,406 | 63,406 | 0.00 % | 0 | yes |
| KP-101 | 23 | 23 | 122,029 | 122,029 | 0.48 % | 0 | yes |
| LP-EM | 27 | 27 | 4,293 | 4,290 | 10.00 % | 0 | yes |
| LP-H | 27 | 27 | 25,150 | 25,148 | 0.34 % | 0 | yes |
| MC-C | 7 | 7 | 0 | 0 | 0.00 % | 0 | yes |
| MC-R | 21 | 21 | 0 | 0 | 0.00 % | 0 | yes |
| MP-H | 11 | 11 | 44,452 | 44,452 | 0.00 % | 0 | yes |
| MSB | 3 | 3 | 0 | 0 | 0.00 % | 0 | yes |
| OP-301 | 9 | 9 | 20,357 | 20,357 | 0.03 % | 0 | yes |
| OP-401 | 11 | 11 | 19,014 | 19,014 | 0.04 % | 0 | yes |
| OP-501 | 9 | 9 | 19,017 | 19,017 | 0.02 % | 0 | yes |
| RP-105 | 7 | 7 | 13,225 | 13,226 | 0.09 % | 0 | yes |
| RP-108 | 8 | 8 | 19,400 | 19,400 | 0.00 % | 0 | yes |
| RP-109 | 8 | 8 | 11,584 | 11,584 | 0.12 % | 0 | yes |
| RP-H | 3 | 3 | 21,360 | 21,360 | 0.00 % | 0 | yes |
| U-202 | 19 | 19 | 38,672 | 38,672 | 0.00 % | 0 | yes |
| U-203 | 18 | 18 | 36,370 | 36,370 | 0.00 % | 0 | yes |
| U-204 | 19 | 19 | 38,688 | 38,688 | 0.00 % | 0 | yes |
| U-205 | 19 | 19 | 39,910 | 39,910 | 0.00 % | 0 | yes |
| U-303 | 19 | 19 | 38,672 | 38,672 | 0.00 % | 0 | yes |
| U-304 | 18 | 18 | 36,370 | 36,370 | 0.00 % | 0 | yes |
| U-306 | 19 | 19 | 40,946 | 40,946 | 0.00 % | 0 | yes |
| U-307 | 19 | 19 | 39,910 | 39,910 | 0.00 % | 0 | yes |
| U-308 | 18 | 18 | 36,360 | 36,360 | 0.00 % | 0 | yes |
| U-309 | 18 | 18 | 37,526 | 37,526 | 0.00 % | 0 | yes |
| U-403 | 18 | 18 | 36,476 | 36,476 | 0.00 % | 0 | yes |
| U-404 | 17 | 17 | 34,856 | 34,856 | 0.00 % | 0 | yes |
| U-405 | 18 | 18 | 39,236 | 39,236 | 0.00 % | 0 | yes |
| U-406 | 18 | 18 | 36,016 | 36,016 | 0.00 % | 0 | yes |
| U-407 | 18 | 18 | 38,696 | 38,696 | 0.00 % | 0 | yes |
| U-408 | 18 | 18 | 37,856 | 37,856 | 0.00 % | 0 | yes |
| U-409 | 18 | 18 | 35,016 | 35,016 | 0.00 % | 0 | yes |
| U-410 | 18 | 18 | 36,236 | 36,236 | 0.00 % | 0 | yes |
| U-504 | 18 | 18 | 36,370 | 36,370 | 0.00 % | 0 | yes |
| U-506 | 19 | 19 | 39,910 | 39,910 | 0.00 % | 0 | yes |
| U-507 | 19 | 19 | 39,740 | 39,740 | 0.00 % | 0 | yes |

## EVP phase pairs

Two-pole circuits on A-B/B-C/C-A: model 6/5/5, CALC-01 6/5/5. Line currents in the model (phasor sums): A 330.2 A, B 330.2 A, C 299.8 A; heaviest 330.2 A, CALC-01 330.2 A.

| Circuit | Slots | Phases |
|---|---|---|
| EV-capable space P06 | 1,3 | AB |
| EV-capable space P11 | 2,4 | AB |
| EV-capable space P05 | 5,7 | CA |
| EV-capable space P12 | 6,8 | CA |
| EV-capable space P13 | 9,11 | BC |
| EV-capable space P04 | 10,12 | BC |
| EV-capable space P03 | 13,15 | AB |
| EV-capable space P14 | 14,16 | AB |
| EV-capable space P15 | 17,19 | CA |
| EV-capable space P16 | 18,20 | CA |
| EV-capable space P02 | 21,23 | BC |
| EV-capable space P17 | 22,24 | BC |
| EVSE P10 | 25,27 | AB |
| EVSE P09 | 26,28 | AB |
| EVSE P08 | 29,31 | CA |
| EVSE P07 | 34,36 | BC |

## Schedule views

| Panel | Template | Width (in) | Slots shown |
|---|---|---|---|
| ELI-1 | SNW Branch Panel - No Main | 13.75 | 52 |
| EVP | SNW Branch Panel | 13.75 | 52 |
| HDP | SNW Switchboard | 12.00 | 27 |
| KP-101 | SNW Branch Panel - 54 Slots | 13.75 | 64 |
| LP-EM | SNW Branch Panel - No Main | 13.75 | 52 |
| LP-H | SNW Branch Panel | 13.75 | 52 |
| MC-C | SNW Switchboard | 12.00 | 27 |
| MC-R | SNW Switchboard | 12.00 | 27 |
| MP-H | SNW Branch Panel | 13.75 | 52 |
| MSB | SNW Switchboard - Service | 12.00 | 27 |
| OP-301 | SNW Branch Panel | 13.75 | 52 |
| OP-401 | SNW Branch Panel | 13.75 | 52 |
| OP-501 | SNW Branch Panel | 13.75 | 52 |
| RP-105 | SNW Branch Panel | 13.75 | 52 |
| RP-108 | SNW Branch Panel | 13.75 | 52 |
| RP-109 | SNW Branch Panel | 13.75 | 52 |
| RP-H | SNW Branch Panel | 13.75 | 52 |
| U-202 | SNW Branch Panel | 13.75 | 52 |
| U-203 | SNW Branch Panel | 13.75 | 52 |
| U-204 | SNW Branch Panel | 13.75 | 52 |
| U-205 | SNW Branch Panel | 13.75 | 52 |
| U-303 | SNW Branch Panel | 13.75 | 52 |
| U-304 | SNW Branch Panel | 13.75 | 52 |
| U-306 | SNW Branch Panel | 13.75 | 52 |
| U-307 | SNW Branch Panel | 13.75 | 52 |
| U-308 | SNW Branch Panel | 13.75 | 52 |
| U-309 | SNW Branch Panel | 13.75 | 52 |
| U-403 | SNW Branch Panel | 13.75 | 52 |
| U-404 | SNW Branch Panel | 13.75 | 52 |
| U-405 | SNW Branch Panel | 13.75 | 52 |
| U-406 | SNW Branch Panel | 13.75 | 52 |
| U-407 | SNW Branch Panel | 13.75 | 52 |
| U-408 | SNW Branch Panel | 13.75 | 52 |
| U-409 | SNW Branch Panel | 13.75 | 52 |
| U-410 | SNW Branch Panel | 13.75 | 52 |
| U-504 | SNW Branch Panel | 13.75 | 52 |
| U-506 | SNW Branch Panel | 13.75 | 52 |
| U-507 | SNW Branch Panel | 13.75 | 52 |
