# SPEC-01 Basis of design: electrical

Snowdon Towers (Autodesk sample model), treated as if built in Brooklyn, New York. **Portfolio study - not for construction.** Independent portfolio study; not professional work and not for filing.

## 1. Building and scope

Five-story mixed-use building over a one-level parking garage: 21 dwelling units (18,430 ft2 including lofts), three office tenants (6,984 ft2), three retail tenants (4,921 ft2), a cafe/restaurant with mezzanine and a 20-space garage. Areas are measured from the rooms in the architectural model. Scope: service, distribution, lighting and controls, power, fire alarm design intent, emergency lighting. Out of scope: medium voltage, telecom and security design, cost, DOB filing.

## 2. Codes and standards

- 2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments), in full effect December 21, 2025
- 2025 NYC Energy Conservation Code (commercial chapter C4; dwelling units meet C405.3.3)
- 2022 NYC Building Code: 406.4.10 as amended by Local Law 55 of 2024 (EV), 907 (fire alarm), 1008 (means-of-egress illumination), 2702 (emergency and standby power), 3002-3003 (elevators)
- NFPA 72 (fire alarm layout), NFPA 110/111 by reference from BC 2702.1
- Local Law 154 of 2021 (all-electric new buildings under seven stories from January 1, 2024)
- Con Edison Specifications for Electric Installations (Blue Book), 2026 edition
- IES Lighting Handbook / RP-1, RP-2, RP-20 recommended illuminances

## 3. Utility service

Con Edison 120/208 V, 3-phase, 4-wire network service, entering the parking-level utility room P05. Calculated demand 836.6 kVA (2322 A), so the service is 2500 A: main fused bolted-pressure switch with Class L fuses and shunt trip, 6 sets of 4 x 600 kcmil Cu, grounding electrode conductor 3/0 Cu (250.66), main bonding jumper 450 kcmil Cu (250.28(D)(1)). Arc energy reduction for fuses rated 1200 A and more (240.67): an active arc-flash mitigation system (240.67(B)(3)) set below the available arcing current trips the shunt-trip switch; the switchboard submittal documents the fuse location, arcing current and setting (240.67(A)), and the system is performance tested at installation (240.67(C)). The demand stays under the 1,000 kVA threshold for DOB Electrical Plan Review with the EV load included (margin 163 kVA); the one-line still follows DOB's content list.

Available fault current: 200 kA symmetrical assumed at the service termination, the design value of Con Edison's 120/208 V network buses (EO-2080). Con Edison gives the actual value on written request; it sets every interrupting rating, so it is stated on E-501. At the switchboard: 154 kA.

Metering: one meter per dwelling unit (NYCECC C405.6) in the residential meter center MC-R, one per commercial tenant (Admin Code 28-311.2) in MC-C, CT metering for the house service in the switchboard (conductors larger than 4/0, Blue Book), and the fire-alarm meter and fused switch ahead of the main switch, marked FIRE ALARM in red (Blue Book; NEC 230.82(5)). That 30 A switch has Class J fuses rated 200 kA and is service equipment: the neutral is brought to it, it has its own main bonding jumper (250.24(B), (C)) and a #8 Cu GEC tap to the MSB grounding electrode conductor (250.64(D)(1)). Meters are in the cellar-level utility room, a common area (Blue Book).

## 4. Load summary (NEC Article 220)

| Part | Method | Demand kVA |
|---|---|---:|
| 21 dwelling units | 220.84, connected 756.7 kVA x 0.37 | 280.0 |
| Retail, office, restaurant tenants | Part III, 220.44, 220.56 | 232.0 |
| House, elevators, EV charging | Part III, 620.14, 430.24, 220.57 | 324.6 |
| **Service** | | **836.6** |

The building is all electric (LL154): heat pumps, heat-pump water heaters, induction ranges, electric dryers and an all-electric kitchen. Unit feeders are sized by 220.82 (each unit about 21 to 27 kVA, 110 to 150 A).

## 5. Distribution

| Feeder | Serves | OCPD A | Conductors | VD % (to panel) | Fault kA |
|---|---|---:|---|---:|---:|
| MC-R | 220.84 demand of all units; meter center bus in P05 | 800 | 3 x (4) 300 + 1/0 EGC, 2-1/2 in EMT | 0.62 | 104.5 |
| MC-C | tenant meter center in P05 | 700 | 2 x (4) 400 + 1/0 EGC, 3 in EMT | 0.63 | 94.7 |
| HDP | house distribution panel, CT-metered house service | 1000 | 3 x (4) 400 + 2/0 EGC, 3 in EMT | 0.55 | 117.2 |
| EVP | EV charging panel in the garage: 4 EVSE circuits + 12 EV-capable spaces; heaviest line 330 A x 1.25 = 413 A (6/5/5 two-pole circuits on A-B/B-C/C-A) | 450 | 1 x (4) 600 + 2 EGC, 3-1/2 in EMT | 1.21 | 35.1 |
| LP-H | house lighting and receptacle panel | 110 | 1 x (4) 2 + 6 EGC, 1-1/4 in EMT | 1.59 | 11.1 |
| MP-H | house mechanical panel (pumps, fans, unit heaters) | 150 | 1 x (4) 1 + 6 EGC, 1-1/2 in EMT | 1.48 | 15.0 |
| RP-H | roof panel for common-area heat pumps | 70 | 1 x (4) 3 + 6 EGC, 1-1/4 in EMT | 2.59 | 3.7 |
| EL-1 | elevator 1 disconnect, 125 % FLA (620.13); conductors 430.22 (125 % x 88 A = 110 A), 175 A Class J time-delay fuses (Table 430.52, 175 % FLA, next size up) | 175 | 1 x (3) 1/0 + 3 EGC, 1-1/2 in EMT | 2.92 | 4.2 |
| EL-2 | elevator 2 disconnect, 125 % FLA (620.13); conductors 430.22 (125 % x 88 A = 110 A), 175 A Class J time-delay fuses (Table 430.52, 175 % FLA, next size up) | 175 | 1 x (3) 2 + 6 EGC, 1-1/4 in EMT | 2.73 | 4.7 |
| ELI-1 | central lighting inverter input (in L1 utility room 107, BC 2702.1.7.1) | 30 | 1 x (4) 6 + 6 EGC, 1 in EMT | 1.9 | 1.7 |
| KP-101 | restaurant tenant | 300 | 1 x (4) 600 + 1 EGC, 3-1/2 in EMT | 2.81 | 11.2 |
| OP-401 | office tenant | 70 | 1 x (4) 1 + 4 EGC, 1-1/2 in EMT | 2.79 | 3.8 |

Unit feeders run from MC-R up an electrical riser closet stacked at the east end of the corridors; their sizes are set by voltage drop (1 to 3/0 AWG Cu for 110-150 A). Voltage drop budget: service and feeders 3 %, branch circuits 2 %, within the NYCECC C405.11 limit of 5 % combined; the roof heat-pump branch circuits are checked one by one in CALC-01.

Selective coordination: the emergency system (700.32: 30 A Class J fuses ahead of the inverter, a 30 A Class J output fuse over 15 A Class J LP-EM branch fuses) and the two elevators (620.62: 175 A Class J time-delay fuses under the 1000 A Class L HDP fuses and the 2500 A Class L service fuses) use fuse ratios of 2:1 or more (CALC-01, Coordination sheet).

## 6. EV charging (BC 406.4.10, LL55/2024)

20 spaces: 4 Level 2 stations (20 %, the minimum) and 12 EV-capable spaces, so 16 of 20 spaces (80 %) can charge, above the 60 % minimum. Each has a 40 A 2-pole 208 V circuit capacity (7200 VA per 220.57). Panel EVP serves all 16: the two-pole circuits split 6/5/5 over A-B, B-C and C-A, so the heaviest line carries 330 A; at 125 % (625.42) that is 413 A, served by a 450 A main and feeder on a 600 A bus. No load management is assumed in the service size; an EVEMS (625.42) would allow more spaces later without a service change. EV charging is its own energy-monitoring category (C405.14).

## 7. Emergency power: comparison and choice

Required emergency loads: means-of-egress illumination and exit signs (BC 1008.3, NEC 700). The fire alarm system has its own batteries (NFPA 72). The building is not high-rise, so the elevators need no standby power (BC 3002.4.1; BC 1009.2.1 applies only to high-rise buildings), and the Group B 2702.2.20 triggers are not met (floors under 15,000 ft2).

| Option | For | Against |
|---|---|---|
| Unit battery equipment (700.12(I)) | lowest first cost, no transfer room | about 70 battery units to test monthly and replace every 5-7 years; poor light quality; units in dwelling corridors are tamper-prone |
| Central lighting inverter, UL 924 (700.12(C)) | one battery system to maintain; normal luminaires used for egress; 90-minute runtime; no fuel | inverter and its transfer must be outside the service room (BC 2702.1.7.1): uses room 107; about 6 kVA |
| Generator (700.12(D)) | could also carry elevators and the booster pump | transfer switches in a 2-hour room apart from the service (BC 2702.1.7.1-2), generator room or roof enclosure, 6-hour fuel on site (BC 2702.1.1) or a gas service; LL154 and air permits; far larger cost for 6 kW of required load |

**Chosen: central lighting inverter ELI-1 (6 kVA, 90 min) in L1 utility room 107**, fed from HDP, serving emergency panel LP-EM for the corridor, stair, lobby, garage, electrical room P05 (BC 1008.3.3), retail 108 aisle (every third luminaire, BC 1008.3.1), exterior exit landing (BC 1008.3.2) and exit-sign luminaires; emergency load 3.9 kVA. LP-EM is fusible with 15 A Class J branch fuses under the 30 A Class J inverter output fuse (700.32). Bulletin 2026-013 (UPS for the fire alarm where there is no generator) is not needed because the FACP carries its own batteries.

## 8. Lighting and controls

LED throughout. Interior lighting power 8170 W against a space-by-space allowance of 14505 W (56.3 %). Controls per NYCECC C405.2: occupant sensors, time switches, daylight zones at the storefronts and office perimeters, bi-level garage and corridor luminaires, separate display controls, exterior astronomical time switch with setback. Demand-responsive control (C405.2.8): the office and retail general lighting (Group B and M, about 11,900 ft2, over the 10,000 ft2 exception) dims to 80 % or less within 15 minutes on a Con Edison demand-response signal through the building management system. Details in LTG-01.

## 9. Energy monitoring (C405.14) and PV (C405.15)

The building is over 10,000 ft2 gross conditioned, so the house service is organized by end use: HVAC (RP-H, MP-H heaters and fans), interior lighting (LP-H, LP-EM), exterior lighting (LP-H circuits via a submeter), plug loads, service water heating (in units, metered with the units), EV charging (EVP) and building operations (elevators, pumps). Each category has a revenue-grade submeter reporting to a data acquisition server with 36 months of storage; meters and the DAS architecture appear on E-501.

Renewable energy (C405.15). Without an exception, C405.15.1 would require 0.75 W/ft2 x 33,466 ft2 (the three largest floors) = 25.1 kW DC on site. The roof is 7,292 ft2 of green roof at R2, 2,118 ft2 of occupied terraces at L5 and 1,430 ft2 of upper bulkhead roofs, so 86.8 % is vegetated or occupied terrace. That is over 80 %, so exception 2 applies and the building complies with C405.15.2: the owner attests to off-site renewable energy procurement (power purchase agreement, community renewable energy or a green retail tariff) of TREoff = (1.35 x 0.75 x 33,466 - IREon) x 15 = 322,505 kWh (Equation 4-11).

Voluntary on-site PV, credited as IREon: 24 x 430 W modules = 10.32 kW DC (about 516 ft2 of panels on the 1,430 ft2 of upper roofs, clear of access pathways and roof equipment), about 12,384 kWh a year at 1,200 kWh/kW (assumed yield), one 10 kW 208 V inverter (27.8 A), 35 A backfed breaker at the far end of the house distribution switchboard HDP, on the load side of the house CT meter: 125 % of the inverter current plus the 1000 A HDP supply fuses is 1,035 A, within 120 % of the 1200 A HDP bus (1,440 A, 705.12(B)(3)(2)). Con Edison interconnection under its SIR process; rapid shutdown per 690.12.

## 10. Fire alarm (design intent)

NYC BC 907.2.9 (Group R-2, more than 16 units and units three or more stories up) governs: a fire alarm system without notification appliances reporting to a central station, smoke detectors in electrical, mechanical and telephone rooms, elevator machine rooms and elevator lobbies, plus waterflow and tamper supervision. No manual boxes in R-2 public areas (907.2 exception 2). The B, M and A-2 portions stay below their 907.2 triggers. Elevator-lobby detectors are at all 14 landings, each on its own level. Units have interconnected combination smoke/CO alarms (907.2.11, 915) on unit circuits, one on each story of the two-story units (204, 405, 406) and at least 6 ft from cooktops (907.2.11.3). Because the building has a fire alarm system and A-2, B and M occupancies, CO detectors with sounder bases monitored at the FACP are installed in the A-2 and M spaces over the enclosed garage (101, 102, 105, 108, 109), each with an amber visual appliance within 10 ft marked CARBON MONOXIDE (BC 915.1.2, 1 RCNY 915-01). FACP and annunciator at the residential lobby. Fire-alarm power tapped ahead of the main.

## 11. Grounding

Grounding electrode system per 250.50: concrete-encased electrode (footing rebar, 250.52(A)(3)) and metal underground water pipe within 5 ft of entry (250.52(A)(1)); GEC 3/0 Cu to the service neutral bar. Structural steel is bonded (250.104(C)), not used as an electrode: 250.52(A)(2) covers only steel in direct contact with the earth for 10 ft or more. Main bonding jumpers: 450 kcmil Cu in the MSB and one in the fire-alarm service disconnect; no neutral-to-ground bond downstream of the service. Bonding jumpers to the water and sprinkler piping (250.104). Separately derived systems: none. Details on E-701.

## 12. Comparison with Autodesk's electrical model

Autodesk's Snowdon Towers electrical model (a Pennsylvania-site software sample) shows two meter mains (1200 A and 1600 A), meter banks and 37 panelboards, with 31 tankless 3.6 kVA water heaters and HRU connections at 7.2 kVA. This design differs: one 2500 A service sized by Article 220 with all-electric heating and EV loads, heat-pump water heaters, realistic HRU (ERV) loads of about 0.25 kVA, and NYC-specific metering and fire-alarm taps.

