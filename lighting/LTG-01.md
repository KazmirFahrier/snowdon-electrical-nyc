# LTG-01 Lighting report

Snowdon Towers, Brooklyn NY (assumed site). **Portfolio study - not for construction.**

## Method

Point-by-point horizontal illuminance on a 2 ft grid, 2 ft in from the walls (1 ft for the egress path), from the luminaires' LM-63 photometric files, plus a uniform interreflected component from the integrating-sphere estimate (ceiling 80 %, walls 50 %, floor 20 %). Light loss factor 0.85 (LED depreciation 0.90 x dirt 0.95). Room outlines come from the rooms in Autodesk's architectural model. DIALux evo was in the proposal; the hand method replaces its radiosity solution and gives slightly conservative averages in rooms with dark finishes. The photometric files are generic distributions written for this study (lighting/ies), to be replaced by the manufacturer's files at submittal.

Layouts are coordinated with the linked structure, ducts and pipes in the Revit model (COORD-01): 29 luminaires were moved up to 3 ft to the nearest clear position found by the clash check; the electrical room P05 is laid out in two rows over the working spaces and clear of the switchboards (NEC 110.26(D)); the mezzanine pendants in 200 hang at 7.5 ft, below the beams; and the L2 corridor 201 ceiling is held at 8.5 ft, below the joists. The calculations use the moved positions and heights.

Energy code: 2025 NYCECC, space-by-space method (C405.3.2.2), one method for the whole building. Dwelling units are outside the allowance (C405.3.2.2 item 2) and meet C405.3.3 instead (100 % high-efficacy luminaires, type L at 100 lm/W against 45 lm/W). COMcheck-Web was checked for a 2025 NYCECC option; the manual calculation below is the DOB-accepted alternative.

## Luminaire schedule

| Type | Description | Lumens | Watts | lm/W | Mounting | Qty |
|---|---|---:|---:|---:|---|---:|
| A | LED flat panel, recessed 2x4, 0-10 V dimming | 4000 | 31 | 129 | recessed | 14 |
| B | LED downlight, 4 in aperture, recessed, 0-10 V dimming | 1500 | 14 | 107 | recessed | 20 |
| C | LED linear pendant 4 ft, direct/indirect 70/30, 0-10 V dimming | 4400 | 34 | 129 | pendant | 115 |
| D | LED vapor-tight linear 4 ft, garage, integral occupancy sensor (bi-level) | 5200 | 38 | 137 | surface | 30 |
| E | LED track head, retail accent, 25 deg | 1200 | 12 | 100 | track | 83 |
| F | LED troffer 2x2, gasketed (kitchen, back of house) | 3400 | 26 | 131 | recessed | 29 |
| G | LED surface wrap 4 ft, corridors and stairs, integral sensor (bi-level) | 2400 | 20 | 120 | surface | 72 |
| H | LED decorative pendant, cafe, mezzanine and residential lobby | 2000 | 19 | 105 | pendant | 28 |
| J | LED bollard, 42 in, pocket park and green roof hardscape | 900 | 11 | 82 | ground | 37 |
| K | LED wall sconce, exterior, full cutoff | 1800 | 16 | 112 | wall | 16 |
| L | LED surface round, dwelling units, 0-10 V dimming | 1800 | 18 | 100 | surface | 55 |
| X | LED exit sign, edge-lit, on central inverter | 0 | 2 | - | ceiling/wall | 36 |

Quantities are the luminaires laid out in this report, 535 in all. calcs/place.py places every one of them in the Revit model, so the E-601 schedule, a count of the placed instances, shows the same quantities. Type L is counted for the eight units laid out on the typical floor L4.

## Interior lighting power, space by space (Table C405.3.2(2))

| Room | Space type | Type | Qty | W | Area ft2 | W/ft2 | Allowed W/ft2 | Allowed W | Avg fc | Min fc | Target fc |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 | Parking area, interior | D | 30 | 1140 | 10307 | 0.11 | 0.11 | 1134 | 15.9 | 6.6 | 5 |
| P05 | Electrical/mechanical room | F | 7 | 182 | 493 | 0.37 | 0.39 | 192 | 43.3 | 20.7 | 30 |
| P02 | Electrical/mechanical room | F | 2 | 52 | 59 | 0.88 | 0.39 | 23 | 50.2 | 41.2 | 30 |
| P03 | Electrical/mechanical room | F | 2 | 52 | 57 | 0.91 | 0.39 | 22 | 50.5 | 41.6 | 30 |
| P04 | Storage room | F | 1 | 26 | 57 | 0.45 | 0.35 | 20 | 25.9 | 20.7 | 15 |
| 107 | Electrical/mechanical room | F | 4 | 104 | 369 | 0.28 | 0.39 | 144 | 30.8 | 15.7 | 30 |
| 106 | Lobby | H | 8 | 152 | 953 | 0.16 | 0.80 | 762 | 10.2 | 6.9 | 10 |
| 105 | Sales area | A | 14 | 434 | 1485 | 0.29 | 0.85 | 1262 | 36.0 | 19.4 | 30 |
| 108 | Sales area | C | 27 | 918 | 2303 | 0.40 | 0.85 | 1958 | 34.8 | 16.5 | 30 |
| 109 | Sales area | C | 13 | 442 | 1133 | 0.39 | 0.85 | 963 | 30.3 | 15.7 | 30 |
| 101 | Dining area, family | H | 9 | 171 | 643 | 0.27 | 0.52 | 334 | 19.6 | 6.7 | 15 |
| 102 | Food preparation area | F | 13 | 338 | 433 | 0.78 | 0.92 | 399 | 76.1 | 35.3 | 50 |
| 200 | Dining area, family | H | 11 | 209 | 848 | 0.25 | 0.52 | 441 | 22.7 | 7.2 | 15 |
| 201 | Corridor | G | 8 | 160 | 596 | 0.27 | 0.44 | 262 | 15.5 | 10.9 | 10 |
| 302 | Corridor | G | 6 | 120 | 657 | 0.18 | 0.44 | 289 | 10.5 | 5.1 | 10 |
| 402 | Corridor | G | 8 | 160 | 638 | 0.25 | 0.44 | 281 | 13.7 | 8.7 | 10 |
| 502 | Corridor | G | 8 | 160 | 812 | 0.20 | 0.44 | 357 | 12.7 | 5.5 | 10 |
| 301 | Office, open plan | C | 24 | 816 | 2425 | 0.34 | 0.56 | 1358 | 37.0 | 15.8 | 35 |
| 401 | Office, open plan | C | 25 | 850 | 2325 | 0.37 | 0.56 | 1302 | 39.5 | 16.4 | 35 |
| 501 | Office, open plan | C | 26 | 884 | 2234 | 0.40 | 0.56 | 1251 | 43.7 | 16.3 | 35 |
| S1 | Stairwell (185 ft2 x 7 levels) | G | 13 | 260 | 1292 | 0.20 | 0.47 | 607 | | | |
| S2 | Stairwell (193 ft2 x 7 levels) | G | 13 | 260 | 1351 | 0.19 | 0.47 | 635 | | | |
| S3 | Stairwell (180 ft2 x 7 levels) | G | 13 | 260 | 1260 | 0.21 | 0.47 | 592 | | | |
| 101-ST | Stairwell (M1 landing; the flight is in 101) | G | 3 | 60 | 42 | 1.41 | 0.47 | 20 | | | |
| 105 | Display track, TRK at the current limiters | E | 25 | 400 | | | | | | | |
| 108 | Display track, TRK at the current limiters | E | 39 | 550 | | | | | | | |
| 109 | Display track, TRK at the current limiters | E | 19 | 300 | | | | | | | |

General lighting 8,210 W against the space-by-space allowance of 14,609 W (56.2 %).

**Total connected lighting power (Equation 4-9, general lighting plus TRK) 9,460 W against 15,859 W, the space-by-space allowance plus the merchandise allowance of 1,250 W: 59.6 % of the allowance. Complies.**

Retail display track (type E heads, 12 W, on their own control per C405.2.5): 105, 25 heads on 2 runs (79 ft), limiters 200 + 200 W; 108, 39 heads on 2 runs (120 ft), limiters 300 + 250 W; 109, 19 heads on 1 run (56 ft), limiters 300 W. Each run has a permanent current limiter rated at its heads' load at 0.9 power factor, rounded up to 50 W, so TRK is the limiters' 1,250 W (Equation 4-9, TRK item 2). Item 1, the heads' 996 W but not less than 8 W per foot of track, would give 2,034 W. The additional allowance for merchandise highlighting is the lesser of TRK and Equation 4-10 (750 W + 0.40 W/ft2 x 4,921 ft2 of sales floor, all as Retail Area 1, = 2,718 W): 1,250 W (C405.3.2.2.1 item 1). It covers only the track. In the feeder calculation the track counts at the limiter ratings, not at 150 VA per 2 ft (NEC 220.43(B) exception).

## Illuminance results (IES recommended targets)

Targets: open office 30-40 fc at 2.5 ft (IES RP-1), retail sales 30 fc ambient plus accent (RP-2), parking garage 5 fc average with 1 fc minimum at the floor (RP-20 basic), corridors 10 fc, kitchen 50 fc.

![LTG-office-401.png](figures/LTG-office-401.png)

![LTG-retail-108.png](figures/LTG-retail-108.png)

![LTG-garage-P01.png](figures/LTG-garage-P01.png)

![LTG-egress-402.png](figures/LTG-egress-402.png)

![LTG-egress-P01.png](figures/LTG-egress-P01.png)

## Egress lighting (Building Code 1008.3, NEC 700)

| Space | Luminaires on the inverter | Avg fc | Min fc | Max/min | Result |
|---|---:|---:|---:|---:|---|
| 201 Corridor | 8 of 8 (all) | 9.59 | 4.02 | 4.6 | complies |
| 302 Corridor | 6 of 6 (all) | 6.66 | 1.45 | 11.3 | complies |
| 402 Corridor | 8 of 8 (all) | 8.49 | 3.38 | 5.1 | complies |
| 502 Corridor | 8 of 8 (all) | 8.1 | 1.26 | 10.8 | complies |
| 106 Residential Lobby | 8 of 8 (all) | 6.41 | 2.32 | 3.7 | complies |
| P01 Parking Garage | 30 of 30 (all) | 10.85 | 1.46 | 14.9 | complies |
| P05 Utility | 7 of 7 (all) | 24.29 | 7.55 | 4.5 | complies |
| 107 Utility | 4 of 4 (all) | 15.73 | 2.8 | 7.5 | complies |
| 108 Commercial/Retail | 9 of 27 (every third) | 6.79 | 0.62 | 17.8 | complies |
| 101 Café | 5 of 9 (every second) | 6.24 | 0.55 | 18.3 | complies |
| 200 Mezzanine Dining | 6 of 11 (every second) | 7.1 | 0.49 | 29.5 | complies |
| 101-ST Cafe stair to mezzanine 200 | 3 of 3 (all) | 10.71 | 7.2 | 2.2 | complies |

The whole floor of each space is checked as the path of egress, on a grid 1 ft in from the walls, with the emergency luminaires alone and no interreflection credit; that is stricter than BC 1008.3.5, which applies along the egress path. Emergency luminaires: corridors, the residential lobby, all stairs and the garage, the electrical rooms P05 (it holds the service disconnect) and 107 (it holds the central inverter ELI-1 and panel LP-EM), BC 1008.3.3 item 1, and every third luminaire in retail 108, whose occupant load of 77 (2,303 ft2 at 30 ft2 per person, Table 1004.1.3) is over the 74 allowed with one exit (Table 1006.2.1), so two exits and lit aisles are required (BC 1008.3.1). The garage layout was tightened from 13 to 30 luminaires so that the emergency check passes everywhere, including the path from P05 to stair S3.

Cafe 101 carries its own 43 occupants and the 57 of mezzanine dining 200, which egresses through it (BC 1004.1.1.1.2; 15 ft2 net per person for tables and chairs, Table 1004.1.3): 100 in all, over the 74 allowed with one exit. Every second luminaire in 101 and 200 is therefore on the inverter, for the cafe aisles and the mezzanine path (BC 1008.3.1 items 1 and 3). The open stair from the cafe up to the mezzanine (101-ST) is the mezzanine's only way out. The cafe and mezzanine layouts leave it dark, so it has its own 3 type G luminaires on LP-EM, at the foot, over the middle of the flight and over the M1 landing. With no other light they give 10.71 fc average and 7.2 fc minimum on the treads and the landing (max/min 2.2): BC 1008.3.5 on emergency power, and at least 1 fc at the walking surface under normal power (BC 1008.2.1).

Stairs S1, S2, S3: one type G at every floor landing and every intermediate landing, 13 per stair, 7 levels each, all on LP-EM (BC 1008.3.2 item 2). Wall sconces (type K) on LP-EM light the exterior landings of all 16 exit doors at street level (109D, 102A, 101D, 105C, 107C, 108E, S22A, S11B, 105D, 106C, 106D, 106B, 109A, 108D, 108C, S31B), including the stair discharge doors and the cafe door 101D to the pocket park (BC 1008.3.2 item 5).

Exit signs (BC 1013.1): 36 edge-lit LED signs on LP-EM, one circuit per level: 35 over the stair doors on every level and the exterior exit doors at street level, including 101D, and a directional sign at the head of the cafe stair on M1, where the exit is out of sight from the mezzanine.

All of these are fed from the central lighting inverter ELI-1 (UL 924, 90 min) through emergency panel LP-EM: 4,293 VA on 27 circuits against the inverter's 6,000 VA (1,707 VA spare). Each LP-EM branch circuit is checked for voltage drop on a route estimate (home run to the nearest load, then a rectilinear tree through the rest; 120 V, copper in steel conduit): the worst is 1.97 % on #12, Lighting P01 Parking Garage (1), within the 2 % branch share of the C405.11 limit (5 % for feeders and branch circuits together). Bi-level sensors hold 50 % when unoccupied and go to full output on loss of normal power (UL 924 control relay, C405.2.1.5).

Open item, RFI to the architect: the cafe's design occupant load of 100 needs two exits (Table 1006.2.1), but the model shows one, door 101D. The kitchen door 102A cannot be the second (egress does not pass through kitchens, BC 1016.2 item 5), and the storefront to the covered dining 103 has no door. The emergency path and the exit signs will follow the second exit the architect provides.

## Exterior lighting, Lighting Zone 2 (Table C405.5.2(2))

| Area | Basis | Type | Qty | W | Allowance W |
|---|---|---|---:|---:|---:|
| Pocket park 104 (plaza) | plaza 0.049 W/ft2 | J | 12 | 132 | 87 |
| Green roof hardscape R100 (plaza) | plaza 0.049 W/ft2 | J | 25 | 275 | 254 |
| Outdoor covered dining 103 | outdoor dining 0.273 W/ft2 | B | 10 | 140 | 184 |
| Bandstand R101 (canopy) | canopy 0.126 W/ft2 | B | 10 | 140 | 92 |
| Building entrances and exit landings (16 doors, 64 ft of door width) | entrance 9.8 W/lf of door width | K | 16 | 256 | 627 |
| Base site allowance | | | | | 280 |
| **Total** | | | | **943** | **1525** |

Complies. Controls (C405.2.7): astronomical time switch and photocell, 50 % setback midnight to 6 am, facade and landscape off one hour after closing.

## Lighting control narrative

- P01 Parking Garage: integral occupancy sensors reduce >= 30 % in zones <= 3,600 ft2 (C405.2.9); time switch.
- P05 Utility: manual switch (C405.2 exception 1: automatic shutoff could endanger safety).
- P02 Machine RM: vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 620.23(B)).
- P03 Machine RM: vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 620.23(B)).
- P04 Storage: occupancy sensor.
- 107 Utility: occupancy sensor: manual on, off within 15 min (C405.2.1.1).
- 106 Residential Lobby: time switch, dimming (C405.2.2, C405.2.3).
- 105 Commercial/Retail: occupancy sensor + time switch, daylight zone at storefront, accent on own control.
- 108 Commercial/Retail: occupancy sensor + time switch, daylight zone at storefront, accent on own control.
- 109 Commercial/Retail: occupancy sensor + time switch, daylight zone at storefront, accent on own control.
- 101 Café: time switch, dimming, daylight zone.
- 102 Café Kitchen: manual-on occupancy sensor.
- 200 Mezzanine Dining: time switch, dimming.
- 201 Corridor: occupancy sensor, 50 % reduction (C405.2.1.4, C405.2.1.5).
- 302 Corridor: occupancy sensor, 50 % reduction.
- 402 Corridor: occupancy sensor, 50 % reduction.
- 502 Corridor: occupancy sensor, 50 % reduction.
- 301 Office Unit: occupancy zones <= 600 ft2, daylight zones, dimming.
- 401 Office Unit: occupancy zones <= 600 ft2, daylight zones, dimming.
- 501 Office Unit: occupancy zones <= 600 ft2, daylight zones, dimming.
- Dwelling units: manual dimmers in living areas (C405.2.3), 100 % high efficacy.
- Garage entrance: daylight transition zone reduced 50 % sunset to sunrise (C405.2.9).
- Demand-responsive control (C405.2.8): the Group B offices and Group M retail total 11,904 ft2, over the 10,000 ft2 of exception 1, and the garage is exempt (exception 3). General lighting in 105, 108, 109, 301, 401, 501 (100 % of that area, at least 75 % required) is on the networked lighting controls, which take a Con Edison demand-response signal through the building management system and dim to 80 % or less of full or trimmed output within 15 minutes, then return to normal at the end of the event (C405.2.8.1).

## Functional testing checklist (C408.3.1), to be completed by the approved agency

- [ ] Occupant sensors: placement and sensitivity cover the whole space; lights go off (or to the setback level) within 15 minutes of vacancy; manual-on or 50 % auto-on where required. Include the manual-on sensors in elevator machine rooms P02 and P03, whose switches are at the point of entry (NEC 620.23(B)), and in 107.
- [ ] Open office: each control zone is 600 ft2 or less and reduces to 20 % or off when unoccupied.
- [ ] Corridors and stairs: bi-level sensors reduce output at least 50 % after 15 minutes; full output on loss of normal power (UL 924 relay) - test by opening the inverter's non-automatic input switch (the input is protected by the 30 A Class J fuses in HDP).
- [ ] Time switches: correct date, time and holiday schedule; override limited to 2 hours per 5,000 ft2 zone.
- [ ] Daylight-responsive controls: primary sidelit zones dim the correct luminaires; calibration at the design light level; no luminaires outside the zone respond.
- [ ] Garage: zones of 3,600 ft2 or less reduce at least 30 % when unoccupied; perimeter zones within 20 ft of openings reduce 50 % in daylight.
- [ ] Display lighting on its own control, separate from general lighting; each track run has its permanent current limiter installed, rated as scheduled (Equation 4-9 TRK item 2).
- [ ] Exterior: photocell off in daylight; 50 % setback midnight to 6 am; facade/landscape off after closing.
- [ ] Controlled receptacles (C405.13): marked, and switch off with the occupancy schedule.
- [ ] Demand response (C405.2.8.1): a test signal dims the controlled office and retail lighting to 80 % or less within 15 minutes, and the lighting returns to its normal settings when the signal ends.
- [ ] Emergency lighting: open the inverter's non-automatic input switch (the input is protected by the 30 A Class J fuses in HDP); every LP-EM luminaire and exit sign comes on at full output. Spot-check 1 fc average and 0.1 fc minimum on the egress paths, including the garage, P05, the cafe aisles, the cafe stair and the mezzanine.
- [ ] Documentation: as-built control zones, sequences and the test report to the owner within 90 days of the certificate of occupancy.
