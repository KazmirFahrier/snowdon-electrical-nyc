# QA-01 panel check: Revit model against CALC-01

Portfolio study - not for construction.

Each circuit in the Revit model (`revit/py/b6_qa.py`) is matched by panel and circuit name to the circuit list behind CALC-01 (`data/place.json`). Branch-circuit loads must agree within 0.5 %; feeder circuits are compared by name only, because Revit carries the downstream connected load on a feeder and CALC-01 carries the demand load. Spares are not modeled as circuits.

Panels: 38. Circuits in CALC-01 (no spares): 581. Circuits in the model: 581. Panels with a difference: 0.

| Panel | Circuits CALC-01 | Circuits model | Branch VA CALC-01 | Branch VA model | Largest circuit difference | OK |
|---|---|---|---|---|---|---|
| ELI-1 | 1 | 1 | 0 | 0 | 0.00 % | yes |
| EVP | 16 | 16 | 115,200 | 115,200 | 0.00 % | yes |
| HDP | 8 | 8 | 63,406 | 63,406 | 0.00 % | yes |
| KP-101 | 23 | 23 | 122,261 | 122,261 | 0.11 % | yes |
| LP-EM | 22 | 22 | 3,878 | 3,876 | 10.00 % | yes |
| LP-H | 28 | 28 | 26,706 | 26,704 | 0.34 % | yes |
| MC-C | 7 | 7 | 0 | 0 | 0.00 % | yes |
| MC-R | 21 | 21 | 0 | 0 | 0.00 % | yes |
| MP-H | 11 | 11 | 44,452 | 44,452 | 0.00 % | yes |
| MSB | 3 | 3 | 0 | 0 | 0.00 % | yes |
| OP-301 | 9 | 9 | 20,357 | 20,357 | 0.03 % | yes |
| OP-401 | 11 | 11 | 19,014 | 19,014 | 0.04 % | yes |
| OP-501 | 9 | 9 | 19,017 | 19,017 | 0.02 % | yes |
| RP-105 | 7 | 7 | 13,225 | 13,225 | 0.04 % | yes |
| RP-108 | 8 | 8 | 19,400 | 19,400 | 0.00 % | yes |
| RP-109 | 8 | 8 | 11,584 | 11,584 | 0.02 % | yes |
| RP-H | 3 | 3 | 21,360 | 21,360 | 0.00 % | yes |
| U-202 | 19 | 19 | 38,672 | 38,672 | 0.00 % | yes |
| U-203 | 18 | 18 | 36,370 | 36,370 | 0.00 % | yes |
| U-204 | 19 | 19 | 38,688 | 38,688 | 0.00 % | yes |
| U-205 | 19 | 19 | 39,910 | 39,910 | 0.00 % | yes |
| U-303 | 19 | 19 | 38,672 | 38,672 | 0.00 % | yes |
| U-304 | 18 | 18 | 36,370 | 36,370 | 0.00 % | yes |
| U-306 | 19 | 19 | 40,946 | 40,946 | 0.00 % | yes |
| U-307 | 19 | 19 | 39,910 | 39,910 | 0.00 % | yes |
| U-308 | 18 | 18 | 36,360 | 36,360 | 0.00 % | yes |
| U-309 | 18 | 18 | 37,526 | 37,526 | 0.00 % | yes |
| U-403 | 18 | 18 | 36,476 | 36,476 | 0.00 % | yes |
| U-404 | 18 | 18 | 35,216 | 35,216 | 0.00 % | yes |
| U-405 | 18 | 18 | 39,236 | 39,236 | 0.00 % | yes |
| U-406 | 18 | 18 | 36,376 | 36,376 | 0.00 % | yes |
| U-407 | 18 | 18 | 38,696 | 38,696 | 0.00 % | yes |
| U-408 | 18 | 18 | 37,856 | 37,856 | 0.00 % | yes |
| U-409 | 18 | 18 | 35,376 | 35,376 | 0.00 % | yes |
| U-410 | 18 | 18 | 36,596 | 36,596 | 0.00 % | yes |
| U-504 | 18 | 18 | 36,370 | 36,370 | 0.00 % | yes |
| U-506 | 19 | 19 | 39,910 | 39,910 | 0.00 % | yes |
| U-507 | 19 | 19 | 39,740 | 39,740 | 0.00 % | yes |
