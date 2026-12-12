# SPEC-01 Basis of design: electrical

Snowdon Towers (Autodesk sample model), treated as if built in Brooklyn, New York. **Portfolio study - not for construction.** Independent portfolio study; not professional work and not for filing.

## 1. Building and scope

Five-story mixed-use building over a one-level parking garage: 21 dwelling units (18,430 ft2 including lofts), three office tenants (6,984 ft2), three retail tenants (4,921 ft2), a cafe/restaurant with mezzanine and a 20-space garage. Areas are measured from the rooms in the architectural model. Scope: service, distribution, lighting and controls, power, fire alarm design intent, emergency lighting. Out of scope: medium voltage, telecom and security design, cost, DOB filing.

## 2. Codes and standards

- 2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments), in full effect December 21, 2025
- 2025 NYC Energy Conservation Code, commercial provisions (C401.2.1; the 2025 NYC ASHRAE 90.1 path, C401.2.2, is not used; dwelling units meet C405.3.3)
- 2022 NYC Building Code: 406.4.10 as amended by Local Law 55 of 2024 (EV), 907 (fire alarm), 1008 (means-of-egress illumination), 2702 (emergency and standby power), 3002-3003 (elevators)
- NFPA 72 (fire alarm layout), NFPA 110/111 by reference from BC 2702.1
- Local Law 154 of 2021 (all-electric new buildings under seven stories from January 1, 2024)
- Con Edison Specifications for Electric Installations (Blue Book), 2026 edition
- IES Lighting Handbook / RP-1, RP-2, RP-20 recommended illuminances

## 3. Utility service

Con Edison 120/208 V, 3-phase, 4-wire network service, entering the parking-level utility room P05. Calculated demand 825.0 kVA (2,290 A), so the service is 2500 A: main fused bolted-pressure switch with Class L fuses and shunt trip, 6 sets of 4 x 600 kcmil Cu, grounding electrode conductor 3/0 Cu (250.66), main bonding jumper 450 kcmil Cu (250.28(D)(1)). Arc energy reduction for fuses rated 1200 A and more (240.67): an active arc-flash mitigation system (240.67(B)(3)) set below the available arcing current trips the shunt-trip switch; the switchboard submittal documents the fuse location, arcing current and setting (240.67(A)), and the system is performance tested at installation (240.67(C)). DOB Electrical Plan Review (NYC EC 110.2(B)(1)) is set by the capacity of the installation, not by the calculated demand. Under 110.2(C) the capacity is the sum of the service disconnect ratings at 208 V, the 2500 A main (900.7 kVA) and the 30 A fire-alarm switch (6.2 kVA), plus the other sources at their maximum output rating (PV inverter INV-1 10.0 kVA, Central lighting inverter ELI-1 6.0 kVA): 922.9 kVA. That is below 1,000 kVA by 77.1 kVA, so no DOB Electrical Plan Review is needed and 230.42(E) and 230.64 do not apply. Only a larger service disconnect changes this: a main of about 2,714 A or more (in practice a 3000 A main, 240.6(A)) would reach 1,000 kVA whatever the demand. The one-line follows DOB's content list either way.

Available fault current: 200 kA symmetrical assumed at the service termination, the design value of Con Edison's 120/208 V network buses (EO-2080). Con Edison gives the actual value on written request; it sets every interrupting rating, so it is stated on E-501. At the switchboard: 154 kA.

Metering: one Con Edison meter per dwelling unit in the residential meter center MC-R (NYCECC C405.6.1) and one Con Edison meter per commercial tenant in MC-C. NYCECC C405.6.2 requires a meter or sub-meter for each covered tenant space, with the terms as defined in Admin Code 28-311.2. No tenancy exceeds 5,000 ft2 (the largest is 2,425 ft2), so only the L1 multi-tenant floor (10,220 ft2 gross, 4 tenancies) can be a covered tenant space; Admin Code 28-311.3 accepts a separate, shared or whole-floor meter there, so the dedicated tenant meters comply and go beyond the minimum. CT metering for the house service in the switchboard (conductors larger than 4/0, Blue Book), and the fire-alarm meter and 30 A fused switch ahead of the main switch (NYC EC 760.41(A)(1); NEC 230.82(5)), painted red, locked on and marked FIRE ALARM CIRCUIT (NYC EC 760.41(D)(2), (E)). That switch has Class J fuses rated 200 kA and is service equipment: the neutral is brought to it, it has its own main bonding jumper (250.24(B), (C)) and its own #8 Cu grounding electrode conductor from its neutral terminal to the grounding electrode system, not a tap to the MSB grounding electrode conductor (NYC EC 760.33(A); 250.64(D)(2)), in raceway, a ferrous raceway bonded at both ends (250.64(B), (E)). The fire-alarm branch circuit carries a #10 green insulated equipment grounding conductor (NYC EC 760.33(B)). Meters are in the cellar-level utility room, a common area (Blue Book).

## 4. Load summary (NEC Article 220)

| Part | Method | Demand kVA |
|---|---|---:|
| 21 dwelling units | 220.84, connected 756.7 kVA x 0.37 | 280.0 |
| Retail, office, restaurant tenants | Part III, 220.44, 220.56 | 232.0 |
| House, elevators, EV charging | Part III, 620.14, 430.24, 220.14(A)/220.40, 625.42 | 312.9 |
| **Service** | | **825.0** |

The building is all electric (LL154): heat pumps, heat-pump water heaters, induction ranges, electric dryers and an all-electric kitchen. Unit feeders are sized by 220.82 (each unit about 21 to 27 kVA, 110 to 150 A).

## 5. Distribution

| Feeder | Serves | OCPD A | Conductors | VD % (to panel) | Fault kA |
|---|---|---:|---|---:|---:|
| MC-R | 220.84 demand of all units; meter center bus in P05 | 800 | 3 x (4) 300 + 1/0 EGC, 2-1/2 in EMT | 0.62 | 104.5 |
| MC-C | tenant meter center in P05 | 700 | 2 x (4) 400 + 1/0 EGC, 3 in EMT | 0.63 | 94.7 |
| HDP | house distribution panel, CT-metered house service (house demand less the FA tap) | 1000 | 3 x (4) 400 + 2/0 EGC, 3 in EMT | 0.54 | 117.2 |
| EVP | EV charging panel in the garage: 4 EVSE circuits + 12 EV-capable spaces; heaviest line 330 A x 1.25 = 413 A (6/5/5 two-pole circuits on A-B/B-C/C-A) | 450 | 1 x (4) 600 + 2 EGC, 3-1/2 in EMT | 1.19 | 35.1 |
| LP-H | house lighting and receptacle panel | 80 | 1 x (4) 4 + 8 EGC, 1-1/4 in EMT | 1.64 | 7.4 |
| MP-H | house mechanical panel (pumps, fans, unit heaters) | 150 | 1 x (4) 1 + 6 EGC, 1-1/2 in EMT | 1.46 | 15.0 |
| RP-H | roof panel for common-area heat pumps | 70 | 1 x (4) 3 + 6 EGC, 1-1/4 in EMT | 2.58 | 3.7 |
| EL-1 | elevator 1 disconnect, 125 % FLA (620.13); conductors 430.22 (125 % x 88 A = 110 A), 175 A Class J time-delay fuses (Table 430.52, 175 % FLA, next size up) | 175 | 1 x (3) 1/0 + 3 EGC, 1-1/2 in EMT | 2.9 | 4.2 |
| EL-2 | elevator 2 disconnect, 125 % FLA (620.13); conductors 430.22 (125 % x 88 A = 110 A), 175 A Class J time-delay fuses (Table 430.52, 175 % FLA, next size up) | 175 | 1 x (3) 2 + 6 EGC, 1-1/4 in EMT | 2.71 | 4.7 |
| ELI-1 | central lighting inverter input (in L1 utility room 107, BC 2702.1.7.1); this fuse is the input OCPD, non-automatic switch at the inverter | 30 | 1 x (4) 6 + 6 EGC, 1 in EMT | 1.88 | 1.7 |
| KP-101 | restaurant tenant | 300 | 1 x (4) 600 + 1 EGC, 3-1/2 in EMT | 2.81 | 11.2 |
| OP-401 | office tenant | 70 | 1 x (4) 1 + 4 EGC, 1-1/2 in EMT | 2.78 | 3.8 |

Unit feeders run from MC-R in conduit up a riser at the east end of the corridors (the route that sets the feeder lengths; it is not an electrical room and is not drawn on the plans); their sizes are set by voltage drop (1 to 3/0 AWG Cu for 110-150 A). Voltage drop: service, feeder and branch circuit together 5 % or less (NYCECC C405.11); the design budget is 3 % for service and feeders and 2 % for branch circuits. Checked: every feeder to its panel (E-502; CALC-01, Feeders), and the roof heat-pump branch circuits and the LP-EM branch circuits (CALC-01, Branch VD). Roof heat-pump totals 3.9 to 4.9 % (worst U-403); LP-EM branch drops up to 1.97 %.

Selective coordination. Emergency system (700.32): the ELI-1 input device is a non-automatic switch, so its overcurrent device is the 30 A Class J fuse in HDP. The pairs are the 1000 A Class L HDP feeder fuses over the 30 A Class J ELI-1 input fuse, the 30 A Class J input fuse (normal operation) over the 15 A Class J LP-EM branch fuses, and the 30 A Class J ELI-1 output fuse over the 15 A Class J LP-EM branch fuses. Elevators, two driving-machine disconnects on one source (620.62): 175 A Class J time-delay fuses under the 1000 A Class L HDP fuses and the 2500 A Class L service fuses. All pairs use fuse ratios of 2:1 or more (CALC-01, Coordination sheet).

## 6. EV charging (BC 406.4.10, LL55/2024)

20 spaces: 4 Level 2 stations (20 %, the minimum) and 12 EV-capable spaces, so 16 of 20 spaces (80 %) can charge, above the 60 % minimum. Each has a 40 A 2-pole 208 V circuit. The load calculation carries 7,200 VA per space, a design allowance above the 220.14(A) rating of the largest EVSE a 40 A circuit can supply (32 A x 208 V = 6,656 VA), brought into the feeder and service calculation by 220.40 and treated as continuous at 125 % (625.41, 625.42). 7,200 VA is the EVSE minimum of the 2023 NEC, which the NYC EC (NFPA 70-2020) has not adopted. Panel EVP serves all 16: the two-pole circuits split 6/5/5 over A-B, B-C and C-A, so the heaviest line carries 330 A; at 125 % (625.42) that is 413 A, served by a 450 A main and feeder on a 600 A bus. No load management is assumed in the service size; an EVEMS (625.42) would allow more spaces later without a service change. EV charging is its own energy-monitoring category (C405.14).

## 7. Emergency power: comparison and choice

Required emergency loads: means-of-egress illumination and exit signs (BC 1008.3, NEC 700). The fire alarm system has its own batteries: the FACP and the NAC and auxiliary power supplies carry 24 hours of supervisory load followed by 15 minutes at full load, including the CO sounder bases, the amber CO visual appliances and the FDC waterflow bell (NYC EC 760.41(C)(2); 760.121(B)). The building is not high-rise, so the elevators need no standby power (BC 3002.4.1; BC 1009.2.1 applies only to high-rise buildings), and the Group B 2702.2.20 triggers are not met (floors under 15,000 ft2).

| Option | For | Against |
|---|---|---|
| Unit battery equipment (700.12(I)) | lowest first cost, no transfer room | about 70 battery units to test monthly and replace every 5-7 years; poor light quality; units in dwelling corridors are tamper-prone |
| Central lighting inverter, UL 924 (700.12(C)) | one battery system to maintain; normal luminaires used for egress; 90-minute runtime; no fuel | inverter and its transfer must be outside the service room (BC 2702.1.7.1): uses room 107; about 6 kVA |
| Generator (700.12(D)) | could also carry elevators and the booster pump | transfer switches in a 2-hour room apart from the service (BC 2702.1.7.1-2), generator room or roof enclosure, 6-hour fuel on site (BC 2702.1.1) or a gas service; air permits; far larger cost for 6 kW of required load (emergency and standby generators are excepted from LL154, Admin Code 28-506.1) |

**Chosen: central lighting inverter ELI-1 (6 kVA, 90 min) in L1 utility room 107**, fed from HDP through a non-automatic input switch (30 A Class J fuse in HDP), serving emergency panel LP-EM. LP-EM feeds the egress lighting for corridors 201, 302, 402 and 502, residential lobby 106 and parking garage P01; every second luminaire in café 101, every second luminaire in mezzanine dining 200 and every third luminaire in retail 108 (BC 1008.3.1); stairs S1, S2 and S3 at all landings and the café stair to mezzanine 200 (BC 1008.3.1 item 3, 1008.3.2); electrical room P05 and electrical room 107 (BC 1008.3.3); the landings at the 16 exterior exit doors (BC 1008.3.2 item 5); and the exit signs at the stair doors and the exterior exit doors, including café exit 101D (BC 1013.1, 1013.5). Emergency load 4.3 kVA. LP-EM is fusible with 15 A Class J branch fuses under the 30 A Class J inverter output fuse (700.32). Bulletin 2026-013 (UPS for the fire alarm where there is no generator) is not needed because the FACP carries its own batteries.

## 8. Lighting and controls

LED throughout. Lighting follows the 2025 NYCECC commercial provisions (C401.2.1); the 2025 NYC ASHRAE 90.1 path (C401.2.2) is not used. General lighting 8,210 W is 56.2 % of the 14,609 W space-by-space allowance (C405.3.2.2). Retail display track (type E heads): TRK 1,250 W, the sum of the permanent current limiters, one on each track run (Equation 4-9 item 2); the additional retail display allowance is the lesser of TRK and Equation 4-10 (2,718 W), so 1,250 W (C405.3.2.2.1). Total interior lighting power 9,460 W against 15,859 W (59.6 %). Controls per NYCECC C405.2: occupant sensors, time switches, daylight zones at the storefronts and office perimeters, bi-level garage and corridor luminaires, separate display controls, exterior astronomical time switch with setback. Demand-responsive control (C405.2.8): the office and retail general lighting (Group B and M, about 11,900 ft2, over the 10,000 ft2 exception) dims to 80 % or less within 15 minutes on a Con Edison demand-response signal through the building management system. Details in LTG-01.

## 9. Energy monitoring (C405.14) and PV (C405.15)

The building is over 10,000 ft2 gross conditioned, so C405.14 applies. House energy monitoring (NYCECC C405.14) is by circuit: submeters with current sensors accurate to within 2 % (C405.14.3) on the EVP, EL-1 and EL-2 feeders, which each serve one end-use category, and multi-circuit CT meters with a CT on each circuit of LP-H, MP-H, RP-H and LP-EM, which serve more than one, so no category carries load from another (C405.14.2 allows 5 %). The data acquisition system (DAS) in P05 totals each Table C405.14.2 category, in connected VA: HVAC 58,832 (LP-H 4,800, MP-H 33,032, RP-H 21,000); interior lighting 4,154 (LP-H 145, LP-EM 4,009); exterior lighting 1,049 (LP-H 765, LP-EM 284); plug loads 12,240 (LP-H 11,880, RP-H 360); building operations 82,386 (LP-H 7,560, MP-H 11,420, HDP 63,406); EV charging 115,200 (EVP 115,200). Fans count as HVAC; the elevators, the elevator car, machine-room and pit circuits, telecom, access control and the booster and sump pumps as building operations; the LP-EM entrance and exit-landing circuit as exterior lighting. Process load and electric water heating: none on the house service (the kitchen equipment and the water heaters are on the tenant and dwelling-unit meters). The DAS stores hourly data for 36 months (C405.14.4) and produces the graphical energy report (C405.14.5). A PV production meter on the INV-1 output reports hourly to the DAS (C405.14.6). Meters, CTs and the DAS appear on E-501 (note 6).

Renewable energy (C405.15). Without an exception, C405.15.1 would require 0.75 W/ft2 x 33,466 ft2 (the three largest floors) = 25.1 kW DC on site. The roof is 7,292 ft2 of green roof at R2, 2,118 ft2 of occupied terraces at L5 and 1,430 ft2 of upper bulkhead roofs, so 86.8 % is vegetated or occupied terrace. That is over 80 %, so exception 2 applies and the building complies with C405.15.2: the owner attests to off-site renewable energy procurement (power purchase agreement, community renewable energy or a green retail tariff) of TREoff = (1.35 x 0.75 x 33,466 - IREon) x 15 = 322,505 kWh (Equation 4-11).

Voluntary on-site PV, credited as IREon: 24 x 430 W modules = 10.32 kW DC (about 516 ft2 of panels on the 1,430 ft2 of upper roofs, clear of access pathways and roof equipment), about 12,384 kWh a year at 1,200 kWh/kW (assumed yield), one 10 kW 208 V inverter (27.8 A), 35 A backfed breaker at the far end of the house distribution switchboard HDP, on the load side of the house CT meter: 125 % of the inverter current plus the 1000 A HDP supply fuses is 1,035 A, within 120 % of the 1200 A HDP bus (1,440 A, 705.12(B)(3)(2)). Con Edison interconnection under its SIR process; rapid shutdown per 690.12.

## 10. Fire alarm (design intent)

NYC BC 907.2.9 (Group R-2, more than 16 units and units three or more stories up) governs: a fire alarm system without notification appliances reporting to a central station, smoke detectors in electrical, mechanical and telephone rooms, elevator machine rooms and elevator lobbies, plus waterflow and tamper supervision. No manual boxes in R-2 public areas (907.2 exception 2). The B, M and A-2 portions stay below their 907.2 triggers. Elevator-lobby detectors are at all 14 landings, each on its own level. Units have 120 V photoelectric combination smoke/CO alarms listed to UL 217 (8th edition or later) and UL 2034 (BC 907.2.11.6, 915.5.3), with battery backup, interconnected within each unit (907.2.11, 915) on unit circuits, one on each story of the two-story units (204, 405, 406; 907.2.11.1 item 3), not less than 6 ft from cooktops (907.2.11.3 item 3, photoelectric). Every alarm on a unit's cooktop story is within 20 ft of the cooktop (7 to 14 ft), so the UL 217 8th edition listing is required (907.2.11.6). Because the building has a fire alarm system and A-2, B and M occupancies, CO detectors with sounder bases monitored at the FACP are installed in the A-2 and M spaces over the enclosed garage (101, 102, 105, 108, 109), each with an amber visual appliance within 10 ft marked CARBON MONOXIDE (BC 915.1.2, 1 RCNY 915-01). FACP and annunciator at the residential lobby. FACP power: a dedicated branch circuit from the fire-alarm meter and fused switch ahead of the service main (NYC EC 760.41(A)(1)); the switch is painted red, locked on and marked FIRE ALARM CIRCUIT (NYC EC 760.41(D)(2), (E)). Batteries in the FACP and the NAC and auxiliary power supplies are sized for 24 hours of supervisory load followed by 15 minutes at full load, full load including the CO sounder bases, the amber CO visual appliances and the FDC waterflow bell (NYC EC 760.41(C)(2); 760.121(B)).

## 11. Grounding

Grounding electrode system per 250.50: concrete-encased electrode (footing rebar, 250.52(A)(3)) and metal underground water pipe within 5 ft of entry (250.52(A)(1)); GEC 3/0 Cu to the service neutral bar. The fire-alarm service disconnect has its own #8 Cu GEC from its neutral terminal to the grounding electrode system, not a tap to the MSB GEC (NYC EC 760.33(A); 250.64(D)(2)), in raceway, a ferrous raceway bonded at both ends (250.64(B), (E)). Structural steel is bonded (250.104(C)), not used as an electrode: 250.52(A)(2) covers only steel in direct contact with the earth for 10 ft or more. Main bonding jumpers: 450 kcmil Cu in the MSB and one in the fire-alarm service disconnect; no neutral-to-ground bond downstream of the service. Bonding jumpers to the water and sprinkler piping (250.104). Separately derived systems: none. Details on E-701.

## 12. Comparison with Autodesk's electrical model

Autodesk's Snowdon Towers electrical model (a Pennsylvania-site software sample) shows two meter mains (1200 A and 1600 A), meter banks and 37 panelboards, with 31 tankless 3.6 kVA water heaters and HRU connections at 7.2 kVA. This design differs: one 2500 A service sized by Article 220 with all-electric heating and EV loads, heat-pump water heaters, realistic HRU (ERV) loads of about 0.25 kVA, and NYC-specific metering and fire-alarm taps.

