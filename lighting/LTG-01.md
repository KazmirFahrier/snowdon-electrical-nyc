# LTG-01 Lighting report

Snowdon Towers, Brooklyn NY (assumed site). **Portfolio study - not for construction.**

## Method

Point-by-point horizontal illuminance on a 2 ft grid, 2 ft in from the walls (1 ft for the egress path), from the luminaires' LM-63 photometric files, plus a uniform interreflected component from the integrating-sphere estimate (ceiling 80 %, walls 50 %, floor 20 %). Light loss factor 0.85 (LED depreciation 0.90 x dirt 0.95). Room outlines come from the rooms in Autodesk's architectural model. DIALux evo was in the proposal; the hand method replaces its radiosity solution and gives slightly conservative averages in rooms with dark finishes. The photometric files are generic distributions written for this study (lighting/ies), to be replaced by the manufacturer's files at submittal.

Energy code: 2025 NYCECC, space-by-space method (C405.3.2.2), one method for the whole building. Dwelling units are outside the allowance (C405.3.2.2 item 2) and meet C405.3.3 instead (100 % high-efficacy luminaires, type L at 100 lm/W against 45 lm/W). COMcheck-Web was checked for a 2025 NYCECC option; the manual calculation below is the DOB-accepted alternative.

## Luminaire schedule

| Type | Description | Lumens | Watts | lm/W | Mounting |
|---|---|---:|---:|---:|---|
| A | LED flat panel, recessed 2x4, 0-10 V dimming | 4000 | 31 | 129 | recessed |
| B | LED downlight, 4 in aperture, recessed, 0-10 V dimming | 1500 | 14 | 107 | recessed |
| C | LED linear pendant 4 ft, direct/indirect 70/30, 0-10 V dimming | 4400 | 34 | 129 | pendant |
| D | LED vapor-tight linear 4 ft, garage, integral occupancy sensor (bi-level) | 5200 | 38 | 137 | surface |
| E | LED track head, retail accent, 25 deg | 1200 | 12 | 100 | track |
| F | LED troffer 2x2, gasketed (kitchen, back of house) | 3400 | 26 | 131 | recessed |
| G | LED surface wrap 4 ft, corridors and stairs, integral sensor (bi-level) | 2400 | 20 | 120 | surface |
| H | LED decorative pendant, cafe and mezzanine | 2000 | 19 | 105 | pendant |
| J | LED bollard, 42 in, pocket park | 900 | 11 | 82 | ground |
| K | LED wall sconce, exterior, full cutoff | 1800 | 16 | 112 | wall |
| L | LED surface round, dwelling units, 0-10 V dimming | 1800 | 18 | 100 | surface |
| X | LED exit sign, edge-lit, on central inverter | 0 | 2 | - | ceiling/wall |

## Interior lighting power, space by space (Table C405.3.2(2))

| Room | Space type | Type | Qty | W | Area ft2 | W/ft2 | Allowed W/ft2 | Allowed W | Avg fc | Min fc | Target fc |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 | Parking area, interior | D | 13 | 494 | 10307 | 0.05 | 0.11 | 1134 | 7.4 | 2.3 | 5 |
| P05 | Electrical/mechanical room | F | 7 | 182 | 493 | 0.37 | 0.39 | 192 | 41.6 | 16.2 | 30 |
| P02 | Electrical/mechanical room | F | 2 | 52 | 59 | 0.88 | 0.39 | 23 | 50.2 | 41.2 | 30 |
| P03 | Electrical/mechanical room | F | 2 | 52 | 57 | 0.91 | 0.39 | 22 | 50.5 | 41.6 | 30 |
| P04 | Storage room | F | 1 | 26 | 57 | 0.45 | 0.35 | 20 | 25.9 | 20.7 | 15 |
| 107 | Electrical/mechanical room | F | 4 | 104 | 369 | 0.28 | 0.39 | 144 | 30.8 | 15.7 | 30 |
| 106 | Lobby | H | 8 | 152 | 953 | 0.16 | 0.80 | 762 | 10.2 | 6.9 | 10 |
| 105 | Sales area | A | 14 | 434 | 1485 | 0.29 | 0.85 | 1262 | 36.6 | 19.6 | 30 |
| 108 | Sales area | C | 27 | 918 | 2303 | 0.40 | 0.85 | 1958 | 34.8 | 16.5 | 30 |
| 109 | Sales area | C | 13 | 442 | 1133 | 0.39 | 0.85 | 963 | 30.3 | 15.7 | 30 |
| 101 | Dining area, family | H | 9 | 171 | 643 | 0.27 | 0.52 | 334 | 19.6 | 6.7 | 15 |
| 102 | Food preparation area | F | 13 | 338 | 433 | 0.78 | 0.92 | 399 | 76.0 | 34.7 | 50 |
| 200 | Dining area, family | H | 11 | 209 | 848 | 0.25 | 0.52 | 441 | 19.5 | 7.5 | 15 |
| 201 | Corridor | G | 8 | 160 | 596 | 0.27 | 0.44 | 262 | 14.8 | 10.4 | 10 |
| 302 | Corridor | G | 6 | 120 | 657 | 0.18 | 0.44 | 289 | 10.5 | 5.1 | 10 |
| 402 | Corridor | G | 8 | 160 | 638 | 0.25 | 0.44 | 281 | 13.7 | 8.7 | 10 |
| 502 | Corridor | G | 8 | 160 | 812 | 0.20 | 0.44 | 357 | 12.7 | 5.5 | 10 |
| 301 | Office, open plan | C | 24 | 816 | 2425 | 0.34 | 0.56 | 1358 | 37.0 | 16.0 | 35 |
| 401 | Office, open plan | C | 25 | 850 | 2325 | 0.37 | 0.56 | 1302 | 39.5 | 16.9 | 35 |
| 501 | Office, open plan | C | 26 | 884 | 2234 | 0.40 | 0.56 | 1251 | 43.7 | 16.3 | 35 |
| S1 | Stairwell (1292 ft2 over all levels) | G | 14 | 280 | 1292 | 0.22 | 0.47 | 607 | | | |
| S2 | Stairwell (1351 ft2 over all levels) | G | 14 | 280 | 1351 | 0.21 | 0.47 | 635 | | | |
| S3 | Stairwell (1080 ft2 over all levels) | G | 12 | 240 | 1080 | 0.22 | 0.47 | 508 | | | |

**Total connected 7524 W against an allowance of 14505 W: 51.9 % of the allowance. Complies.**

Retail accent lighting (type E track, separately controlled per C405.2.5): 996 W against the additional allowance of 2718 W (C405.3.2.2.1, Equation 4-10 with all sales floor as Retail Area 1). Complies; the extra allowance is used only for the accent lighting.

## Illuminance results (IES recommended targets)

Targets: open office 30-40 fc at 2.5 ft (IES RP-1), retail sales 30 fc ambient plus accent (RP-2), parking garage 5 fc average with 1 fc minimum at the floor (RP-20 basic), corridors 10 fc, kitchen 50 fc.

![LTG-office-401.png](figures/LTG-office-401.png)

![LTG-retail-108.png](figures/LTG-retail-108.png)

![LTG-garage-P01.png](figures/LTG-garage-P01.png)

![LTG-egress-402.png](figures/LTG-egress-402.png)

## Egress lighting (Building Code 1008.3, NEC 700)

| Path | Luminaires on inverter | Avg fc | Min fc | Max/min | Result |
|---|---:|---:|---:|---:|---|
| Corridor 402 | 8 | 8.49 | 3.38 | 5.1 | complies |
| Corridor 201 | 8 | 9.1 | 3.89 | 4.4 | complies |

All corridor and stair luminaires are on the central lighting inverter ELI-1 (UL 924) through emergency panel LP-EM, with bi-level sensors that hold 50 % when unoccupied and go to full output on loss of normal power (UL 924 control relay). No interreflection is credited for the emergency check.

## Exterior lighting, Lighting Zone 2 (Table C405.5.2(2))

| Area | Basis | Type | Qty | W | Allowance W |
|---|---|---|---:|---:|---:|
| Pocket park 104 (plaza) | plaza 0.049 W/ft2 | J | 12 | 132 | 87 |
| Green roof hardscape R100 (plaza) | plaza 0.049 W/ft2 | J | 25 | 275 | 254 |
| Outdoor covered dining 103 | outdoor dining 0.273 W/ft2 | B | 10 | 140 | 184 |
| Bandstand R101 (canopy) | canopy 0.126 W/ft2 | B | 10 | 140 | 92 |
| Building entrances (6 doors, 6 ft each) | entrance 9.8 W/lf of door width | K | 6 | 96 | 353 |
| Base site allowance | | | | | 280 |
| **Total** | | | | **783** | **1250** |

Complies. Controls (C405.2.7): astronomical time switch and photocell, 50 % setback midnight to 6 am, facade and landscape off one hour after closing.

## Lighting control narrative

- P01 Parking Garage: integral occupancy sensors reduce >= 30 % in zones <= 3,600 ft2 (C405.2.9); time switch.
- P05 Utility: manual switch (C405.2.1 exc.).
- P02 Machine RM: manual switch.
- P03 Machine RM: manual switch.
- P04 Storage: occupancy sensor.
- 107 Utility: manual switch.
- 106 Residential Lobby: time switch, dimming (C405.2.2, C405.2.3).
- 105 Commercial/Retail: occupancy sensor + time switch, daylight zone at storefront, accent on own control.
- 108 Commercial/Retail: occupancy sensor + time switch, daylight zone at storefront, accent on own control.
- 109 Commercial/Retail: occupancy sensor + time switch, daylight zone at storefront, accent on own control.
- 101 Café: time switch, dimming, daylight zone.
- 102 Café Kitchen: manual-on occupancy sensor.
- 200 Mezzanine Dining: time switch, dimming.
- 201 Corridor: occupancy sensor, 50 % reduction (C405.2.1.3).
- 302 Corridor: occupancy sensor, 50 % reduction.
- 402 Corridor: occupancy sensor, 50 % reduction.
- 502 Corridor: occupancy sensor, 50 % reduction.
- 301 Office Unit: occupancy zones <= 600 ft2, daylight zones, dimming.
- 401 Office Unit: occupancy zones <= 600 ft2, daylight zones, dimming.
- 501 Office Unit: occupancy zones <= 600 ft2, daylight zones, dimming.
- Dwelling units: manual dimmers in living areas (C405.2.3), 100 % high efficacy.
- Garage entrance: daylight transition zone reduced 50 % sunset to sunrise (C405.2.9).

## Functional testing checklist (C408.2.3), to be completed by the approved agency

- [ ] Occupant sensors: placement and sensitivity cover the whole space; lights go off (or to the setback level) within 15 minutes of vacancy; manual-on or 50 % auto-on where required.
- [ ] Open office: each control zone is 600 ft2 or less and reduces to 20 % or off when unoccupied.
- [ ] Corridors and stairs: bi-level sensors reduce output at least 50 % after 15 minutes; full output on loss of normal power (UL 924 relay) - test by opening the inverter input breaker.
- [ ] Time switches: correct date, time and holiday schedule; override limited to 2 hours per 5,000 ft2 zone.
- [ ] Daylight-responsive controls: primary sidelit zones dim the correct luminaires; calibration at the design light level; no luminaires outside the zone respond.
- [ ] Garage: zones of 3,600 ft2 or less reduce at least 30 % when unoccupied; perimeter zones within 20 ft of openings reduce 50 % in daylight.
- [ ] Display lighting on its own control, separate from general lighting.
- [ ] Exterior: photocell off in daylight; 50 % setback midnight to 6 am; facade/landscape off after closing.
- [ ] Controlled receptacles (C405.13): marked, and switch off with the occupancy schedule.
- [ ] Documentation: as-built control zones, sequences and the test report to the owner within 90 days of the certificate of occupancy.
