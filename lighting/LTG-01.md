# LTG-01 Lighting report

Snowdon Towers, Brooklyn NY (assumed site). **Portfolio study - not for construction.**

## Method

One method for every room: point-by-point horizontal illuminance from the luminaires' LM-63 photometric files on a 2 ft grid 2 ft in from the walls (where that leaves fewer than 9 points, in the smallest rooms, the grid and its inset halve until it does not: 1 ft in 101B, 101C, 102A, 105A, 105B, 108A, 108B, 109B, 109C, 301C, 401B, 501B, P01A, P02, P03 and P04; 0.25 ft in 101A; 1 ft in for the egress path), plus a uniform interreflected component from the integrating-sphere estimate. Under a ceiling of the model that component takes the ceiling at 80 % (walls 50 %, floor 20 %), its cavity to 1 ft over the luminaires, or the room's height where that is lower. Every room open to the structure (no ceiling of the model over more than 50 % of its floor) is computed to the deck: its cavity is the mean height of the floor, roof or structural deck over its floor, and the deck, joists, ducts and pipes exposed overhead are taken as they come, unpainted: 30 % (walls 50 %, floor 20 %). Those rooms, with their cavities in ft: P01 12.00; P05 16.07; P02 10.17; P03 12.63; P04 12.63; 107 11.04; 106 28.80; 105 11.04; 108 16.08; 109 18.33; 101 21.74; 102 10.92; 200 12.83; 301 12.83; 401 12.83; 501 12.83; 102A 11.17; 301C 12.83; 401B 12.83; 501B 12.83; P01A 16.08. Over kitchen 102 any finish the Health Code allows is light colored (81.17(e)(2), RFI-04) and only adds light. The layout loop sets each room's luminaire count: the spacing tightens until the room meets its target average and minimum and, where it is on the inverter, its egress test (Egress lighting, below). Light loss factor 0.85 (LED depreciation 0.90 x dirt 0.95). Room outlines come from the rooms in Autodesk's architectural model, and for the rooms it has no room element for from the walls round them (Rooms with no room element, below). DIALux evo was in the proposal; the hand method replaces its radiosity solution. The photometric files are generic distributions written for this study (lighting/ies), to be replaced by the manufacturer's files at submittal.

Layouts are coordinated with the linked structure, ducts and pipes in the Revit model (COORD-01): 8 luminaires were moved up to 3 ft to the nearest clear position found by the clash check; the electrical room P05 is laid out in two rows over the working spaces and clear of the switchboards (NEC 110.26(D)); every luminaire is at its design height above the floor under it or at what is over it (Mounting heights, below); and every one clears the ducts and pipes of the linked HVAC and plumbing models by 2 in, hung lower or moved where it must be (Clear of the linked HVAC and plumbing, below). The calculations use the moved positions, each luminaire at its own height, and each grid point on the floor under it.

Energy code: 2025 NYCECC, space-by-space method (C405.3.2.2), one method for the whole building. Dwelling units are outside the allowance (C405.3.2.2 item 2) and meet C405.3.3 instead (100 % high-efficacy luminaires, type L at 100 lm/W against 45 lm/W). COMcheck-Web was checked for a 2025 NYCECC option; the manual calculation below is the DOB-accepted alternative.

## Luminaire schedule

| Type | Description | Lumens | Watts | lm/W | Mounting | Qty |
|---|---|---:|---:|---:|---|---:|
| B | LED downlight, 4 in aperture, recessed, 0-10 V dimming | 1500 | 14 | 107 | recessed | 19 |
| C | LED linear pendant 4 ft, direct/indirect 70/30, 0-10 V dimming | 4400 | 34 | 129 | pendant | 150 |
| D | LED vapor-tight linear 4 ft, garage, integral bi-level sensor, UL 924 bypass | 5200 | 38 | 137 | chain-hung | 30 |
| D1 | LED vapor-tight linear 4 ft, back-of-house rooms, no integral sensor | 5200 | 38 | 137 | chain-hung | 13 |
| D2 | LED vapor-tight linear 4 ft, kitchen, end caps, NSF/ANSI 2, aircraft cable | 5200 | 38 | 137 | pendant | 10 |
| E | LED track head, retail accent, 25 deg | 1200 | 12 | 100 | track | 83 |
| G | LED surface wrap 4 ft, egress, integral bi-level sensor, UL 924 bypass | 2400 | 20 | 120 | surface | 43 |
| G1 | LED surface wrap 4 ft, corridors, 0-10 V dimming, no integral sensor | 2400 | 20 | 120 | surface | 32 |
| H | LED decorative pendant, cafe, mezzanine and residential lobby | 2000 | 19 | 105 | pendant | 33 |
| J | LED bollard, 42 in, pocket park, green roof hardscape and bandstand | 900 | 11 | 82 | ground | 46 |
| K | LED wall sconce, exterior, full cutoff | 1800 | 16 | 112 | wall | 15 |
| L | LED round, dwelling units, surface or pendant (two-story), 0-10 V dimming | 1800 | 18 | 100 | surface/pendant | 58 |
| X | LED exit sign, edge-lit, on central inverter | 0 | 2 | - | ceiling/wall | 36 |

Quantities are the luminaires laid out in this report, 568 in all. calcs/place.py places every one of them in the Revit model, so the E-601 schedule, a count of the placed instances, shows the same quantities. Type L is counted for the eight units laid out on the typical floor L4.

## Mounting heights

Each luminaire is mounted as its type's mounting says (E-601), at its design height above the floor under it where the space is tall enough, and otherwise at what is over it, and none is in the air. The floor under a luminaire is its room's floor (the level plus the room's Base Offset), or the slab under it where the floor is raised above that (the terrazzo of lobby 106, the storefront floor of retail 108, the beds of the green roof, the seating steps of the bandstand). What is over it is the lowest of: the underside of the next floor, roof or structural deck whose outline takes in the luminaire, a ceiling of its story whose extent does (the export gives a ceiling as its box: a ceiling whose box takes in whole rooms, as the corridor ceilings of L2 to L5 do, extends over those rooms only, not over the units beside them; over an outdoor space, a ceiling of any level: the Exterior Soffit of the floors over covered dining 103), and the beams and joists over it, their depths from the framing type names (AISC W and C shapes, SJI joist designations; a beam that carries joists sits 2.5 in below their top chord). A surface type is on a surface. In the corridors of L2 to L5, type G1 is on the ceiling the model has over the corridor, each luminaire wholly under it (lighting.py stops the build if one is not); in the stairs type G is on the wall (below), as it is in service passage 102A, at the stairs' height on its longer wall. The dwelling unit type L is on the furred ceiling of the unit where it is wholly under one, else on the structure, the top of its body at the underside of the deck or slab between the joists or at the bottom of a beam: one that falls on a joist line, or on the edge of a furred ceiling, moves up to 3 ft, wholly under the ceiling or onto the deck beside the joist, as the ceiling devices do. In the two-story spaces of the loft units, where the roof deck is more than 15 ft over the floor, type L hangs as a pendant 8.5 ft above the floor (E-601: surface/pendant). A recessed type (B) is only in a ceiling the model has over it, its face at the ceiling and its body above it, higher or lower than its design height. Every room the model gives no ceiling over most of its floor is open to the structure, as the architect shows it (P01, P05, P02, P03, P04, 107, 106, 105, 108, 109, 101, 102, 200, 301, 401, 501, 102A, 301C, 401B, 501B and P01A): no ceiling is added for the lighting. The garage and the back-of-house rooms have their chain-hung type (type D: P01; type D1: P01A, P02, P03, P04, P05 and 107), on chain from the structure to its design height (E-601: chain-hung), the pendants (C, D2 and H) hang on aircraft cable at theirs (the kitchen's type D2 among them: Cafe kitchen 102, below) and the track (E) at its height, each with its top no higher than what is over it, a pendant's cable shortened until the top of the body is at the underside, and each clear of the linked ducts and pipes (Clear of the linked HVAC and plumbing, below). A track run is one height: it is split where what is over its line steps by more than 2 ft, each part with its own current limiter. The stair luminaires and the sconces keep their design heights on their walls, except where the clash check moved one or the linked MEP sets one lower. An exit sign is centred on its door with its bottom 7.5 ft above the floor, or 2 in over the head of the door's frame where the door is taller (the 96 and 108 in doors and the storefront doors), and never under that head; where what is over it leaves no room there it moves off the wall into the room, hung from the structure. The heights are measured from the floor under each luminaire; calcs/place.py turns them into offsets from the Revit level each one is placed on. The illuminance and egress results take each luminaire at its own height and each grid point on the floor under it.

The ceiling devices (spot smoke and heat detectors, the dwelling unit smoke/CO alarms, occupancy sensors, photosensors) are on the ceiling of their room, the top of the device at it: the ceiling of the model wholly over them where there is one; else the structure, the underside of the deck or slab over them between the beams and joists: an open-web joist is not a ceiling, and a device that falls on a beam or joist line moves up to 3 ft to the deck beside it (NFPA 72 17.7.3.2.4, which 29.8.3.4(11) applies to smoke alarms); one within 2 in of a linked duct, pipe or terminal moves the same way (below). A room open to the structure has its devices on the structure. In a dwelling unit the smoke/CO alarm is on the furred ceiling over it where there is one, else on the deck or slab; in the two-story units (204, 405, 406) the lower story's alarm is on the ceiling or deck under the loft, not on the roof deck high over the two-story space, and the loft story's is on the ceiling or deck over the loft floor (E-301 note 6). The CO detectors and their amber visual appliances are on walls, the detector 60 in and the visual appliance 84 in above the floor to their centers, its lens 80 to 96 in (E-301 note 7, E-701.2); the other fire alarm devices are at their wall heights, under the room's ceiling. calcs/place.py checks every luminaire, sensor and fire alarm device it places against the floor under it and what is over it, every ceiling device and surface luminaire against the ceiling of its room, and the wall CO devices against their wall and heights, and stops the build if one is below its floor, reaches above what is over it, or has its top anywhere but a ceiling of the model or the structure (in the air, on the deck against a joist chord, or at the edge of a ceiling with part of its body beside it), or is a recessed luminaire whose face is at the edge of a ceiling of the model.

| Luminaires | Type, mounting | Qty | Design height, ft | Mounted, ft above the floor under each | Floor under, elevation ft | Not at the design height: what sets it |
|---|---|---:|---:|---:|---:|---|
| P01 Parking Garage | D, chain-hung | 30 | 9.00 | 9.00 | -16.92 | - |
| P05 Utility | D1, chain-hung | 5 | 9.00 | 9.00 | -16.92 | - |
| P02 Machine RM | D1, chain-hung | 1 | 9.00 | 9.00 | -16.92 | - |
| P03 Machine RM | D1, chain-hung | 1 | 9.00 | 9.00 | -16.92 | - |
| P04 Storage | D1, chain-hung | 1 | 9.00 | 9.00 | -16.92 | - |
| 107 Utility | D1, chain-hung | 4 | 8.50 | 8.50 | -3.46 | - |
| 106 Residential Lobby | H, pendant | 13 | 14.00 | 8.12 to 14.00 | -3.46 to -2.46 | 4: stem shortened, top at ceiling 5/8" GWB on Mtl. Stud (L1 - Block 43) |
| 105 Commercial/Retail | C, pendant | 17 | 8.00 | 8.00 | -3.46 | - |
| 108 Commercial/Retail | C, pendant | 28 | 14.00 | 8.00 to 14.00 | -3.46 to -1.46 | 13: stem shortened, top at 16K6 (top of steel 7.58); 2: 0.52 ft lower, 2 in under sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor; 1: 0.19 ft lower, 2 in under sanitary pipe (Pipe Types PVC - DWV), bottom 9.69 ft above the floor; 2: 1.08 ft lower, 2 in under supply air duct fitting (Round Elbow 1.5 D), bottom 8.42 ft above the floor |
| 109 Commercial/Retail | C, pendant | 16 | 13.00 | 13.00 | 0.00 | - |
| 101 Café | H, pendant | 9 | 11.00 | 8.42 to 11.00 | -5.92 | 2: stem shortened, top at 18LH04 (top of steel 5.00) |
| 102 Café Kitchen | D2, pendant | 10 | 7.75 | 7.75 | -5.92 | - |
| 200 Mezzanine Dining | H, pendant | 11 | 7.50 | 7.50 | 5.50 | - |
| 201 Corridor | G1, surface | 8 | 8.50 | 8.08 | 8.08 | 8: on ceiling 5/8" GWB on Mtl. Stud (L2) |
| 302 Corridor | G1, surface | 8 | 9.00 | 10.67 | 18.83 | 8: on ceiling 5/8" GWB on Mtl. Stud (L3) |
| 402 Corridor | G1, surface | 8 | 9.00 | 10.67 | 32.17 | 8: on ceiling 5/8" GWB on Mtl. Stud (L4) |
| 502 Corridor | G1, surface | 8 | 9.00 | 10.25 | 45.50 | 8: on ceiling 5/8" GWB on Mtl. Stud (L5) |
| 301 Office Unit | C, pendant | 31 | 9.00 | 8.62 to 9.00 | 18.83 | 1: 0.38 ft lower, 2 in under supply air duct (Round Duct Tees), bottom 9.04 ft above the floor |
| 401 Office Unit | C, pendant | 29 | 9.00 | 8.34 to 9.00 | 32.17 | 1: 0.66 ft lower, 2 in under supply air duct fitting (Round Elbow 1.5 D), bottom 8.76 ft above the floor |
| 501 Office Unit | C, pendant | 26 | 9.00 | 9.00 | 45.50 | - |
| 105B Toilet room | B, recessed | 1 | 9.00 | 9.00 | -3.46 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 37) |
| 105A Toilet room | B, recessed | 1 | 9.00 | 9.00 | -3.46 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 37) |
| 108A Toilet room | B, recessed | 1 | 9.00 | 9.00 | -3.46 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 37) |
| 108B Toilet room | B, recessed | 1 | 9.00 | 9.00 | -3.46 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 37) |
| 109B Toilet room | B, recessed | 1 | 9.00 | 9.00 | 0.00 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 43) |
| 109C Toilet room | B, recessed | 1 | 9.00 | 9.00 | 0.00 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 43) |
| 101C Toilet room | B, recessed | 1 | 9.00 | 9.00 | -5.92 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 35) |
| 101B Toilet room | B, recessed | 1 | 9.00 | 9.00 | -5.92 | 1: in ceiling 5/8" GWB on Mtl. Stud (L1 - Block 35) |
| 101A Closet | B, recessed | 1 | 8.00 | 8.00 | -5.92 | 1: in ceiling 5/8" GWB on Mtl. Furring (L1 - Block 35) |
| 102A Service passage | G, on the wall | 1 | 8.00 | 8.00 | -5.92 | - |
| 301C Toilet room | C, pendant | 1 | 9.00 | 9.00 | 18.83 | - |
| 401B Toilet room | C, pendant | 1 | 9.00 | 9.00 | 32.17 | - |
| 501B Toilet room | C, pendant | 1 | 9.00 | 9.00 | 45.50 | - |
| P01A Booster pump room | D1, chain-hung | 1 | 9.00 | 9.00 | -16.92 | - |
| S1 Stair | G, on the wall | 13 | 8.00 | 8.00 | -16.92 to 59.94 | - |
| S2 Stair | G, on the wall | 13 | 8.00 | 8.00 | -16.92 to 59.94 | - |
| S3 Stair | G, on the wall | 13 | 8.00 | 8.00 | -16.92 to 59.94 | - |
| 101-ST Cafe stair to mezzanine 200 | G, on the wall | 3 | 8.00 | 8.00 | -5.16 to 5.50 | - |
| 105 display track, 2 runs | E, track | 25 | 8.00 | 8.00 | -3.46 | - |
| 108 display track, 4 runs | E, track | 39 | 14.00 | 8.82 to 14.00 | -3.46 to -1.46 | 23 heads: run lowered, top at W18x55 (top of steel 7.58) |
| 109 display track, 1 run | E, track | 19 | 13.00 | 13.00 | 0.00 | - |
| Pocket park 104 (plaza) | J, ground | 12 | 0.00 | 0.00 | -5.92 to -3.92 | - |
| Green roof hardscape R100 (plaza) | J, ground | 25 | 0.00 | 0.00 | 59.92 to 60.58 | - |
| Outdoor covered dining 103 | B, recessed | 10 | 9.00 | 19.83 to 20.83 | -5.75 | 10: in ceiling Exterior Soffit (L2) |
| Bandstand R101 (plaza) | J, ground | 9 | 0.00 | 0.00 | 53.92 to 58.50 | - |
| Exit signs over their doors (bottom above the sill; 2 in over the frame of a taller door) | X, over the door | 36 | 7.50 | 7.50 to 9.40 | -16.92 to 60.08 | 2: over the head of its door frame (7.42 ft); 1: over the head of its door frame (7.50 ft); 1: over the head of its door frame (7.96 ft); 1: over the head of its door frame (8.00 ft); 4: over the head of its door frame (8.33 ft); 2: over the head of its door frame (8.79 ft); 3: over the head of its door frame (9.03 ft); 1: over the head of its door frame (9.23 ft), hung from the structure 0.25 ft off the wall |
| Sconces at the exterior exit doors (bottom above the sill) | K, wall | 15 | 8.00 | 8.00 | -5.92 to 0.00 | - |
| Dwelling units 403 to 410, on a ceiling of the model | L, surface/pendant | 10 | - | 7.67 | 32.17 | 10: on ceiling 5/8" GWB on Mtl. Furring (L4) |
| Dwelling units 403 to 410, on the deck or slab, open to the structure | L, surface/pendant | 42 | - | 9.88 to 12.50 | 32.17 to 43.17 | 18: top at floor Finish Floor - Laminate (Arch. L5); 1: top at floor Finish Floor - Polished Concrete (Brown) (Arch. L5); 20: top at floor NW Concrete on Metal Deck (Stru. L5); 3: top at floor NW Concrete on Metal Deck (Stru. R2 TOS) |
| Dwelling units 403 to 410, pendant, in the two-story spaces | L, surface/pendant | 6 | 8.50 | 8.50 | 32.17 | - |

Covered dining 103 is lit by type B downlights recessed in the Exterior Soffit of the floors over it, 19.83 to 20.83 ft over its deck, 9.3 fc average and 6.5 fc minimum on the deck (direct light only, light loss factor 0.85); the bandstand R101 by type J bollards around its seating steps and stage, 3 ft in from its edge. Nothing hangs from the bandstand canopy, which the linked model gives only as the bounding boxes of the canopy and its ribs. The exit sign and sconce heights are to the bottom of the body; E-701 gives their centerlines.

Ceiling devices as placed, top of the device in ft above the floor under it: occupancy sensors 8.00 to 18.33; photosensors 9.12 to 31.29; smoke/CO alarms 8.00 to 12.83; spot smoke detectors 8.33 to 16.08; on walls, center of the device in ft above the floor under it: CO detectors 5.00; CO visual appliances 7.00. The occupancy sensors and photosensors are types listed for the height they are mounted at: each occupancy sensor covers its zone from that height (in the open offices a zone of 600 ft2 or less), and each photosensor is aimed down at the work surface of its daylight zone, away from the glazing.


### Clear of the linked HVAC and plumbing

The ducts, pipes, fittings, air terminals, plumbing fixtures and equipment of the linked HVAC and plumbing models (data/export_mep.json; a sloped or diagonal run by its centerline and thickness, not its box) are in the layout. No luminaire's body comes within 2 in of one: a hung luminaire (pendant, chain-hung) or a wall one (exit sign, sconce, the stair type on its wall) goes lower, by up to 15 in, never with its bottom under 7 ft over its floor (BC 1003.3.1: 84 in headroom over any walking surface; the 80 in of 1003.3.3 limits how far an object projects, not the headroom), and an exit sign never under the head of its door's frame, where it would hang in front of the opening: where no height down to the head clears the MEP, the sign goes higher over the door, up to what is over it, or else off the wall, hung from the structure and still centred on the door (Mounting heights); where a duct or pipe itself hangs in front of an exit door below its head (door 102A), COORD-01 asks its trade to raise it over the head; a luminaire of a space that no such height clears moves in plan to the nearest clear spot within 4 ft, out of the walls, inside its room and clear of the hood, and a sconce to the next spot along its wall beside its door; a surface or recessed one, which has no other height, only moves; a track head slides along its run, the run moves across its line by up to 2 ft to keep its height, and only where no such line does it hang lower on its stems, down to 7 ft. The ceiling devices (detectors, alarms, sensors) move up to 3 ft to a clear spot of the deck or ceiling, as they do off a beam or joist; a box or device 6 ft or more above its floor moves up to 3 ft (along its wall where it is on one), and a lower one the same way where its body is in a duct, pipe or fitting (a receptacle in a sink base stays among the sink's connections, as designed); the sign outlets and show-window receptacles are set clear where devices.py places them, the wall CO devices where place.py does. calcs/place.py then checks every placed element against every linked MEP body and stops the build if one is in a duct or pipe, or if a luminaire, a ceiling device or an element 6 ft or more above its floor is within 2 in of one. The photometry takes each luminaire where it ends up. Supports go to the structure beside the ducts, never to a duct or pipe (26 51 00 3.1).

| Luminaire | From (x, y ft) | To | Lower, ft | Mounted, ft above the floor | Moved off | Hangs 2 in under |
|---|---|---|---:|---:|---|---|
| ltg:108:10 | 14.89, 2.03 | in place | 1.08 | 8.00 | - | supply air duct fitting (Round Elbow 1.5 D), bottom 8.42 ft above the floor |
| ltg:108:11 | 29.68, 2.03 | in place | 1.08 | 8.00 | - | supply air duct fitting (Round Elbow 1.5 D), bottom 8.42 ft above the floor |
| ltg:108:17 | 29.68, 16.46 | 29.43, 16.46 | 0.19 | 9.27 | sanitary pipe fitting (Tee Sanitary - PVC - Sch 40 - DWV Standard), bottom 9.67 ft above the floor, and under it supply air duct (Round Duct Tees), bottom 8.42 ft above the floor | sanitary pipe (Pipe Types PVC - DWV), bottom 9.69 ft above the floor |
| ltg:108:20 | 22.29, 23.67 | in place | 0.52 | 8.94 | - | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor |
| ltg:108:21 | 29.68, 23.67 | 29.18, 23.67 | 0.52 | 8.94 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor, and under it supply air duct (Round Duct Tees), bottom 8.42 ft above the floor | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor |
| ltg:108:25 | 29.68, 30.88 | 29.18, 30.88 | 0.00 | 9.46 | supply air duct (Round Duct Tees), bottom 8.90 ft above the floor, and under it supply air duct fitting (Round Elbow 1.5 D), bottom 8.42 ft above the floor | - |
| ltg:301:1 | -76.45, 0.73 | in place | 0.38 | 8.62 | - | supply air duct (Round Duct Tees), bottom 9.04 ft above the floor |
| ltg:401:5 | -53.79, 4.20 | in place | 0.66 | 8.34 | - | supply air duct fitting (Round Elbow 1.5 D), bottom 8.76 ft above the floor |
| ltg:105B:0 | -35.63, 24.35 | -35.63, 23.85 | 0.00 | 9.00 | supply air terminal (Supply Diffuser - Square - Hosted 12" x 12"), bottom 9.00 ft above the floor | - |
| ltg:105A:0 | -35.63, 32.10 | -35.13, 32.10 | 0.00 | 9.00 | supply air terminal (Supply Diffuser - Square - Hosted 12" x 12"), bottom 9.00 ft above the floor | - |
| ltg:108A:0 | 28.68, 38.18 | 28.68, 39.18 | 0.00 | 9.00 | supply air terminal (Supply Diffuser - Square - Hosted 12" x 12"), bottom 9.00 ft above the floor | - |
| ltg:108B:0 | 36.43, 38.18 | 36.43, 39.18 | 0.00 | 9.00 | supply air terminal (Supply Diffuser - Square - Hosted 12" x 12"), bottom 9.00 ft above the floor | - |
| ltg:109B:0 | 45.74, 30.27 | 46.49, 30.27 | 0.00 | 9.00 | supply air terminal (Supply Diffuser - Square - Hosted 12" x 12"), bottom 9.00 ft above the floor | - |
| ltg:109C:0 | 45.74, 38.02 | 46.49, 38.02 | 0.00 | 9.00 | supply air terminal (Supply Diffuser - Square - Hosted 12" x 12"), bottom 9.00 ft above the floor | - |
| trk:108:29 | 33.40, 3.53 | 34.40, 3.53 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:30 | 33.40, 6.43 | 34.40, 6.43 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:31 | 33.40, 9.33 | 34.40, 9.33 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:32 | 33.40, 12.23 | 34.40, 12.23 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:33 | 33.40, 15.13 | 34.40, 15.13 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:34 | 33.40, 18.03 | 34.40, 18.58 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor; sanitary pipe fitting (Tee Sanitary - PVC - Sch 40 - DWV Standard), bottom 8.13 ft above the floor | - |
| trk:108:35 | 33.40, 20.93 | 34.40, 20.93 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:36 | 33.40, 23.83 | 34.40, 23.83 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:37 | 33.40, 26.73 | 34.40, 26.73 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| trk:108:38 | 33.40, 29.63 | 34.40, 29.63 | 0.00 | 8.82 | sanitary pipe (Pipe Types PVC - DWV), bottom 9.36 ft above the floor | - |
| unit_ltg:404:0 | -34.52, 14.67 | -35.02, 14.67 | 0.00 | 7.67 | supply air terminal (Supply Diffuser - Square - Hosted 12" x 12"), bottom 8.00 ft above the floor | - |
| unit_ltg:404:1 | -34.52, 25.48 | -34.27, 25.48 | 0.00 | 12.50 | exhaust air duct (Round Duct Tees), bottom 12.27 ft above the floor | - |
| unit_ltg:404:3 | -34.52, 36.29 | -34.27, 36.29 | 0.00 | 12.50 | exhaust air duct (Round Duct Tees), bottom 12.27 ft above the floor | - |
| unit_ltg:407:1 | 17.83, -24.23 | 16.58, -24.23 | 0.00 | 12.50 | exhaust air duct (Round Duct Tees), bottom 12.37 ft above the floor | - |
| unit_ltg:407:5 | 17.83, -13.64 | 16.58, -13.89 | 0.00 | 12.50 | exhaust air duct (Round Duct Tees), bottom 12.13 ft above the floor (its own spot under a joist) | - |
| sconce 105C | -27.08, 36.33 | -28.08, 36.33 | 0.00 | 8.00 | exhaust air terminal (Air Terminal-Exhaust Cap-FB 4" DIA), bottom 7.58 ft above the floor | - |
| sconce 107C | -16.58, 36.33 | -15.08, 36.33 | 0.00 | 8.00 | supply air terminal (Air Terminal-Supply Cap-FB 4" DIA), bottom 7.58 ft above the floor | - |

31 luminaires moved or hang lower for it; ceiling devices and boxes moved off it: fa:7 (SD, +1.00, +0.00 ft, off return air HVAC equipment (HeatRecoveryUnit Heat Recovery Unit (HRU)), bottom 9.74 ft above the floor); fa:14 (SD, +0.00, +0.25 ft, off domestic cold water pipe (Pipe Types Copper), bottom 12.29 ft above the floor); fa:60 (SCO, -2.75, +0.00 ft, off exhaust air duct (Round Duct Tees), bottom 12.27 ft above the floor); fa:66 (SCO, -2.75, +0.00 ft, off exhaust air duct (Round Duct Tees), bottom 12.27 ft above the floor); os:501B:0 (Occupancy sensor, +0.50, +0.00 ft, off sanitary plumbing fixture (Roof Drain 12" Strainer - 6" Drain), bottom 11.93 ft above the floor); dev:5 (EV-capable box, -0.25, +0.00 ft, off sanitary pipe fitting (Tee Sanitary - PVC - Sch 40 - DWV Standard), bottom 3.45 ft above the floor); dev:45 (Duplex, -1.25, +0.00 ft, off sanitary pipe (Pipe Types Cast Iron), bottom -4.31 ft above the floor); dev:230 (Equipment connection, +0.25, +0.00 ft, off exhaust air duct (Round Duct Tees), bottom 6.50 ft above the floor).


## Interior lighting power, space by space (Table C405.3.2(2))

| Room | Space type | Type | Qty | W | Area ft2 | W/ft2 | Allowed W/ft2 | Allowed W | Avg fc | Min fc | Target fc |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 | Parking area, interior | D | 30 | 1140 | 10307 | 0.11 | 0.11 | 1134 | 13.3 | 4.0 | 5 |
| P05 | Electrical/mechanical room | D1 | 5 | 190 | 493 | 0.39 | 0.39 | 192 | 44.5 | 17.5 | 30 |
| P02 | Electrical/mechanical room | D1 | 1 | 38 | 59 | 0.64 | 0.39 | 23 | 35.3 | 27.4 | 30 |
| P03 | Electrical/mechanical room | D1 | 1 | 38 | 57 | 0.67 | 0.39 | 22 | 34.6 | 26.6 | 30 |
| P04 | Storage room | D1 | 1 | 38 | 57 | 0.66 | 0.35 | 20 | 34.5 | 26.6 | 15 |
| 107 | Electrical/mechanical room | D1 | 4 | 152 | 369 | 0.41 | 0.39 | 144 | 41.3 | 19.5 | 30 |
| 106 | Lobby | H | 13 | 247 | 953 | 0.26 | 0.80 | 762 | 14.4 | 9.2 | 10 |
| 105 | Sales area | C | 17 | 578 | 1485 | 0.39 | 0.85 | 1262 | 34.4 | 22.8 | 30 |
| 108 | Sales area | C | 28 | 952 | 2303 | 0.41 | 0.85 | 1958 | 34.6 | 12.0 | 30 |
| 109 | Sales area | C | 16 | 544 | 1133 | 0.48 | 0.85 | 963 | 33.6 | 14.5 | 30 |
| 101 | Dining area, family | H | 9 | 171 | 643 | 0.27 | 0.52 | 334 | 18.8 | 4.4 | 15 |
| 102 | Food preparation area | D2 | 10 | 380 | 433 | 0.88 | 0.92 | 399 | 92.4 | 41.0 | 50 |
| 200 | Dining area, family | H | 11 | 209 | 848 | 0.25 | 0.52 | 441 | 19.7 | 4.2 | 15 |
| 201 | Corridor | G1 | 8 | 160 | 596 | 0.27 | 0.44 | 262 | 16.2 | 11.3 | 10 |
| 302 | Corridor | G1 | 8 | 160 | 657 | 0.24 | 0.44 | 289 | 11.7 | 7.7 | 10 |
| 402 | Corridor | G1 | 8 | 160 | 638 | 0.25 | 0.44 | 281 | 11.8 | 7.7 | 10 |
| 502 | Corridor | G1 | 8 | 160 | 812 | 0.20 | 0.44 | 357 | 11.4 | 5.4 | 10 |
| 301 | Office, open plan | C | 31 | 1054 | 2425 | 0.43 | 0.56 | 1358 | 40.1 | 14.1 | 35 |
| 401 | Office, open plan | C | 29 | 986 | 2325 | 0.42 | 0.56 | 1302 | 38.3 | 11.9 | 35 |
| 501 | Office, open plan | C | 26 | 884 | 2234 | 0.40 | 0.56 | 1251 | 36.4 | 9.1 | 35 |
| 105B | Restroom | B | 1 | 14 | 52 | 0.27 | 0.74 | 38 | 21.3 | 15.5 | 15 |
| 105A | Restroom | B | 1 | 14 | 52 | 0.27 | 0.74 | 38 | 21.2 | 14.3 | 15 |
| 108A | Restroom | B | 1 | 14 | 52 | 0.27 | 0.74 | 38 | 20.5 | 12.5 | 15 |
| 108B | Restroom | B | 1 | 14 | 52 | 0.27 | 0.74 | 38 | 20.5 | 12.5 | 15 |
| 109B | Restroom | B | 1 | 14 | 52 | 0.27 | 0.74 | 38 | 20.9 | 13.4 | 15 |
| 109C | Restroom | B | 1 | 14 | 52 | 0.27 | 0.74 | 38 | 20.9 | 13.4 | 15 |
| 101C | Restroom | B | 1 | 14 | 51 | 0.27 | 0.74 | 38 | 21.2 | 14.4 | 15 |
| 101B | Restroom | B | 1 | 14 | 51 | 0.27 | 0.74 | 38 | 21.2 | 14.4 | 15 |
| 101A | Electrical/mechanical room | B | 1 | 14 | 6 | 2.26 | 0.39 | 2 | 44.8 | 41.3 | 30 |
| 102A | Corridor | G | 1 | 20 | 70 | 0.29 | 0.44 | 31 | 12.3 | 6.2 | 10 |
| 301C | Restroom | C | 1 | 34 | 50 | 0.68 | 0.74 | 37 | 25.2 | 21.8 | 15 |
| 401B | Restroom | C | 1 | 34 | 50 | 0.68 | 0.74 | 37 | 25.2 | 21.8 | 15 |
| 501B | Restroom | C | 1 | 34 | 50 | 0.68 | 0.74 | 37 | 25.2 | 21.8 | 15 |
| P01A | Electrical/mechanical room | D1 | 1 | 38 | 70 | 0.55 | 0.39 | 27 | 31.7 | 22.8 | 30 |
| S1 | Stairwell (185 ft2 x 7 levels) | G | 13 | 260 | 1292 | 0.20 | 0.47 | 607 | | | |
| S2 | Stairwell (193 ft2 x 7 levels) | G | 13 | 260 | 1351 | 0.19 | 0.47 | 635 | | | |
| S3 | Stairwell (180 ft2 x 7 levels) | G | 13 | 260 | 1260 | 0.21 | 0.47 | 592 | | | |
| 101-ST | Stairwell (M1 landing; the flight is in 101) | G | 3 | 60 | 42 | 1.41 | 0.47 | 20 | | | |
| 105 | Display track, TRK at the current limiters | E | 25 | 400 | | | | | | | |
| 108 | Display track, TRK at the current limiters | E | 39 | 650 | | | | | | | |
| 109 | Display track, TRK at the current limiters | E | 19 | 300 | | | | | | | |

General lighting 9,367 W against the space-by-space allowance of 15,085 W (62.1 %).

**Total connected lighting power (Equation 4-9, general lighting plus TRK) 10,717 W against 16,435 W, the space-by-space allowance plus the merchandise allowance of 1,350 W: 65.2 % of the allowance. Complies.**

Retail display track (type E heads, 12 W, on their own control per C405.2.5): 105, 25 heads on 2 runs (79 ft), limiters 200 + 200 W; 108, 39 heads on 4 runs (113 ft), limiters 150 + 200 + 150 + 150 W; 109, 19 heads on 1 run (55 ft), limiters 300 W. Each run has a permanent current limiter rated at its heads' load at 0.9 power factor, rounded up to 50 W, so TRK is the limiters' 1,350 W (Equation 4-9, TRK item 2). Item 1, the heads' 996 W but not less than 8 W per foot of track, would give 1,978 W. The additional allowance for merchandise highlighting is the lesser of TRK and Equation 4-10 (750 W + 0.40 W/ft2 x 4,921 ft2 of sales floor, all as Retail Area 1, = 2,718 W): 1,350 W (C405.3.2.2.1 item 1). It covers only the track. In the feeder calculation the track counts at the limiter ratings, not at 150 VA per 2 ft (NEC 220.43(B) exception). Each run lies between two columns of its store's general luminaires, at least 2 ft from their bodies in plan (2.71 ft at the closest), so the heads aim clear of the pendants; the 109 run is at x 59.91, the middle of the gap between two pendant columns, not on its first line at x 56.2, where the layout computed to the deck puts a column.

## Illuminance results (IES recommended targets)

Targets: open office 30-40 fc at 2.5 ft (IES RP-1), retail sales 30 fc ambient plus accent (RP-2), parking garage 5 fc average with 1 fc minimum at the floor (RP-20 basic), corridors 10 fc, the toilet rooms 15 fc at 30 in (the IES recommendation for the wash area of a restroom), service passage 102A 10 fc at 30 in (NYC BC 1205.3.2, the average every room needs), the electrical and mechanical rooms 30 fc at 2.5 ft; the kitchen by work zone to NYC Health Code 81.19(a) (below).

The averages are of the calculation grid, which leaves out the 2 ft along the walls, the darkest part of a room. Over the whole floor, by the same calculation on a 0.5 ft grid, the open-plan offices 301, 401 and 501 average 36, 35 and 33 fc, against 40, 38 and 36 fc on the grid.

![LTG-office-401.png](figures/LTG-office-401.png)

![LTG-retail-108.png](figures/LTG-retail-108.png)

![LTG-garage-P01.png](figures/LTG-garage-P01.png)

![LTG-egress-402.png](figures/LTG-egress-402.png)

![LTG-egress-P01.png](figures/LTG-egress-P01.png)

### Cafe kitchen 102 (NYC Health Code Article 81)

Cafe kitchen 102 is lit as a kitchen, zone by zone, to NYC Health Code 81.19(a): at least 50 fc at the surfaces where food workers prepare food and work with utensils or equipment (81.19(a)(1)), taken as every counter and work table of the plan at 3.0 ft above the floor but the pot sink, so the prep tables are among them; and at least 20 fc 30 in above the floor where hands and wares are washed and equipment and utensils are stored (81.19(a)(2)), taken as the pot sink (ware washing) and the rest of the kitchen, so the light is there wherever the equipment layout puts the dishwasher, the sinks and the reach-ins. Type D2 (10, 5200 lm, 38 W) is the vapor-tight linear 4 ft of the garage and the back-of-house rooms without the integral sensor: gasketed and enclosed for a wet location, its LEDs behind an impact-resistant lens closed by end caps, so that nothing can break and fall onto food or food-contact surfaces (81.19(b): shielded and encased, with end caps), listed to NSF/ANSI 2, its housing smooth and easily cleanable (81.17(e)(3)). It hangs on stainless-steel aircraft cable, not chain, whose links and hooks hold grease, from the structure under the ductwork, 7.75 ft above the floor, in 3 rows over the front edges of the counters, where a cook stands (3 at y 40.35, 3 at y 33.35, 4 at y 28.35), each clear of the linked ducts and pipes. The room is open to the structure as the architect shows it. The results below take the exposed deck, joists, ducts and pipes over it as they come, unpainted: 30 % reflectance (walls 50 %, floor 20 %), the reflected light taken over the whole 10.92 ft to the deck, not 1 ft over the luminaires as under a ceiling. Any finish the Health Code allows over them is light colored (81.17(e)(2)) and only adds light, so the 81.19(a) results do not depend on it; RFI-04 asks the architect for that finish (COORD-01), and the luminaires hang under the ductwork either way.

The cook line (K1 to K4) is under the Type I hood over the whole west alcove (x -99.07 to -90.10, y 34.65 to 41.70; drawn on E-202.4). Its own lights light the cook line, and the documents require of them (E-102 kitchen note, 26 51 00 3.1): by the hood manufacturer and listed with the hood for use in it, shielded and encased (81.19(b)), at least 50 fc at the cooking surfaces of K1 to K4 (81.19(a)(1)), with their photometry in the hood submittal. No general luminaire's body is within 0.5 ft of the hood (the nearest is 0.6 ft from it), and the hood area is left out of the calculation below. The hood lights are part of the listed hood, installed by its manufacturer, so they are not in the connected lighting power (NYCECC C405.3.1 item 8). The calculation takes each luminaire at the middle of its body, turned as it is placed, at its own height, the full-height core partition blocking the light (a counter on one side of it is lit by its own row), on a 0.5 ft grid 0.25 ft in from the edges of each counter at its work plane and over the rest of the kitchen, off the counters and the hood, at 30 in; light loss factor 0.85, plus the interreflected component of the Method taken to the deck, as above.

| Work zone | Work plane, ft | Required, fc | Points | Avg fc | Min fc | Max fc | Max/min | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| north counter, prep tables | 3.0 | 50 (81.19(a)(1)) | 88 | 71.6 | 55.4 | 84.9 | 1.5 | complies |
| north counter, pot sink (ware washing) | 2.5 | 20 (81.19(a)(2)) | 56 | 51.4 | 40.8 | 68.9 | 1.7 | complies |
| partition counter | 3.0 | 50 (81.19(a)(1)) | 288 | 101.9 | 57.9 | 125.0 | 2.2 | complies |
| south counter, west | 3.0 | 50 (81.19(a)(1)) | 70 | 98.9 | 56.7 | 125.6 | 2.2 | complies |
| south counter, east | 3.0 | 50 (81.19(a)(1)) | 138 | 102.0 | 64.9 | 130.9 | 2.0 | complies |
| the rest of the kitchen (washing, storage, aisles) | 2.5 | 20 (81.19(a)(2)) | 776 | 65.1 | 24.6 | 121.4 | 4.9 | complies |

The whole room, off the hood, on the 2 ft grid of the other spaces at 3.0 ft: 92.4 fc average, 41.0 fc minimum, 131.2 fc maximum. Lighting power 380 W, 0.88 W/ft2 against 0.92 W/ft2 for a food preparation area (399 W, Table C405.3.2(2)).

### Rooms with no room element in the model

The architectural model has no room element for 14 rooms behind the doors of the tenant spaces and the garage. calcs/lofts.py finds them from the walls round them, and each is named by the door into it (the toilet room behind door 101B of cafe 101 is 101B; the booster pump room behind garage door P01, whose door has the garage's number, is P01A). They are lit, calculated, placed, circuited and listed as the other rooms are (the tables above and below), their luminaires and sensors clear of the walls, the door swings, the linked ducts and pipes and the structure by the same rules.

| Room | Door, off room | Area ft2 | Over it | Type, mounting, ft above the floor | Qty | Avg / min fc (target, work plane ft) | Panel | Controls |
|---|---|---:|---|---|---:|---|---|---|
| 105B Toilet room | 105B, 105 | 51.5 | a ceiling of the model | B, recessed, 9.00 | 1 | 21.3 / 15.5 (15, 2.5) | RP-105 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 105A Toilet room | 105A, 105 | 51.5 | a ceiling of the model | B, recessed, 9.00 | 1 | 21.2 / 14.3 (15, 2.5) | RP-105 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 108A Toilet room | 108A, 108 | 51.5 | a ceiling of the model | B, recessed, 9.00 | 1 | 20.5 / 12.5 (15, 2.5) | RP-108 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 108B Toilet room | 108B, 108 | 51.5 | a ceiling of the model | B, recessed, 9.00 | 1 | 20.5 / 12.5 (15, 2.5) | RP-108 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 109B Toilet room | 109B, 109 | 51.5 | a ceiling of the model | B, recessed, 9.00 | 1 | 20.9 / 13.4 (15, 2.5) | RP-109 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 109C Toilet room | 109C, 109 | 51.5 | a ceiling of the model | B, recessed, 9.00 | 1 | 20.9 / 13.4 (15, 2.5) | RP-109 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 101C Toilet room | 101C, 101 | 51.1 | a ceiling of the model | B, recessed, 9.00 | 1 | 21.2 / 14.4 (15, 2.5) | KP-101 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 101B Toilet room | 101B, 101 | 51.1 | a ceiling of the model | B, recessed, 9.00 | 1 | 21.2 / 14.4 (15, 2.5) | KP-101 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 101A Closet | 101A, 101 | 6.2 | a ceiling of the model | B, recessed, 8.00 | 1 | 44.8 / 41.3 (30, 2.5) | KP-101 | vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 210.70(C)) |
| 102A Service passage | 102A, 102 | 69.9 | open to the structure, 11.2 ft | G, on the wall, 8.00 | 1 | 12.3 / 6.2 (10, 2.5) | LP-EM | integral bi-level sensor, 50 % reduction (C405.2.1.4); on the inverter (egress) |
| 301C Toilet room | 301C, 301 | 50.1 | open to the structure, 12.8 ft | C, pendant, 9.00 | 1 | 25.2 / 21.8 (15, 2.5) | OP-301 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 401B Toilet room | 401B, 401 | 50.1 | open to the structure, 12.8 ft | C, pendant, 9.00 | 1 | 25.2 / 21.8 (15, 2.5) | OP-401 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| 501B Toilet room | 501B, 501 | 50.1 | open to the structure, 12.8 ft | C, pendant, 9.00 | 1 | 25.2 / 21.8 (15, 2.5) | OP-501 | occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1) |
| P01A Booster pump room | P01, P01 | 69.5 | open to the structure, 16.1 ft | D1, chain-hung, 9.00 | 1 | 31.7 / 22.8 (30, 2.5) | LP-H | vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 210.70(C)) |

The toilet rooms (11, a water closet of the linked plumbing model in each) are restrooms of Table C405.3.2(2), lit to 15 fc at 30 in. Where the model has a ceiling over the whole room (105B, 105A, 108A, 108B, 109B, 109C, 101C and 101B: the gypsum board ceilings 9 ft over the street-floor toilet rooms) the room has type B, the recessed downlight, in that ceiling: the recessed type goes in a ceiling of the model, and one downlight lights a room this size. Where a joist over the ceiling leaves no room for its body it moves off the joist, inside the room. Where the room is open to the structure (301C, 401B and 501B: the deck 12.8 ft over the floor, the ducts and pipes under it), no type has a ceiling to go in or on: a surface type of a space goes only where a ceiling of the model is wholly over it, and the chain-hung vapor-tight types are the garage's and the back-of-house rooms'. Each has the pendant of the room its door opens from (301, 401 and 501), type C at that room's 9.0 ft, on aircraft cable from the structure. Each toilet room has a ceiling occupancy sensor (C405.2.1 item 11) that turns its light on as someone enters and off within 15 minutes of vacancy, with no manual control (C405.2.1.1 item 1; exception 1 allows full automatic-on and no manual control in restrooms). With that sensor it needs no time switch (C405.2.2) and no light-reduction control (C405.2.3 item 11). The toilet rooms are on the lighting circuits of their tenants' panels.

Service passage 102A (69.9 ft2 behind kitchen door 102A, walled by the kitchen, the cafe toilet rooms, the north exterior wall and the stair S2 core, under the M1 floor and the cafe stair landing) is on the kitchen's way out as the set draws it (the exit sign over door 102A): an exit-access passage, lit as a corridor of Table C405.3.2(2). Its 1 luminaire is egress lighting on LP-EM (BC 1008.3), shaded on the plans: type G, the stair luminaire, on its longer wall 8.0 ft over the floor as on the stairs, since the room has no ceiling: the M1 floor and the cafe stair landing over it are 11.2 ft over its floor on average. 12.3 fc average and 6.2 fc minimum at 30 in on normal power (BC 1205.3.2: 10 fc average); on the inverter alone 5.81 fc average, 3.23 fc minimum on the floor, max/min 2.7 (BC 1008.3.5). Its integral bi-level sensor (C405.2.1 item 15, corridors; C405.2.1.1 exception 1) takes it down to 50 % within 15 minutes of vacancy (C405.2.1.4), never under 1 fc on the floor (BC 1008.2.1, 1008.2.3), and its listed UL 924 bypass takes it to full output when normal power fails.

Booster pump room P01A (69.5 ft2 behind garage door P01) houses the domestic water booster pump, duplex 2 x 7.5 hp (one standby) of the design (house load BP, CALC-01), its motor connection in the room (Domestic water booster pump set, 2 x 7.5 hp, with disconnects, on MP-H). The linked plumbing model shows only the domestic water main there (domestic cold water: 2 pipe runs, 1 pipe fitting and a Gate Valve - 2-12 Inch 6", 3.0 to 4.8 ft over the floor), not the pump set. The pumps are equipment requiring servicing, so a lighting outlet at or near them and a point of control at the usual point of entry (NEC 210.70(C)). Its 1 type D1, the vapor-tight back-of-house luminaire, is chain-hung 9.0 ft over the floor as in storage P04 and the elevator machine rooms, 30 fc at 2.5 ft as the other mechanical rooms, on house lighting panel LP-H. A room of 300 ft2 or less enclosed by full-height walls, it has a vacancy sensor (C405.2.1 item 17; manual on, off within 15 minutes, C405.2.1.1) whose switch is beside its door.

Closet 101A (6.2 ft2 behind door 101A of cafe 101) holds the Water Heater - Tankless 0.6 Gallon of the linked plumbing model (element 1426502; its connectors domestic cold water, domestic hot water, exhaust air and power), 3.9 to 6.5 ft over the floor, with exhaust air: 2 duct runs and 1 duct fitting; domestic cold water: 6 pipe runs, 4 pipe fittings and a Ball Valve - 2-6 Inch 1"; domestic hot water: 2 pipe runs and 1 pipe fitting. Equipment requiring servicing: a lighting outlet at or near it and a point of control at the usual point of entrance (NEC 210.70(C)). BC 1205.1 asks for artificial light in every room and space, and its exception 2 (under 40 ft2, used exclusively for storage or for mechanical facilities containing no rotating or moving parts, no combustion equipment and no other hazardous equipment) is not taken: nothing in the export shows that the equipment has no moving parts, no combustion and nothing else hazardous, and it has an exhaust air connection, a vent. Its 1 type B (recessed) is in the ceiling the model has 8.0 ft over its floor, clear of the equipment, ducts and pipes by 2 in or more (Clear of the linked HVAC and plumbing, below): 44.8 fc average and 41.3 fc minimum at 2.5 ft (30 fc as the other mechanical rooms). A room of 300 ft2 or less enclosed by full-height walls, it has a vacancy sensor on its ceiling (C405.2.1 item 17; manual on, off within 15 minutes, C405.2.1.1) and its switch inside the door, on the wall beside it, and it is on a lighting circuit of cafe 101 on KP-101, ahead of that room's controls.

## Egress lighting (Building Code 1008.3, NEC 700)

| Space | Luminaires on the inverter | Avg fc | Min fc | Max/min | Result |
|---|---:|---:|---:|---:|---|
| 201 Corridor | 8 of 8 (all) | 10.04 | 4.12 | 4.8 | complies |
| 302 Corridor | 8 of 8 (all) | 7.3 | 3.08 | 4.4 | complies |
| 402 Corridor | 8 of 8 (all) | 7.18 | 3.07 | 4.4 | complies |
| 502 Corridor | 8 of 8 (all) | 7.22 | 1.41 | 8.1 | complies |
| 106 Residential Lobby | 13 of 13 (all) | 11.28 | 5.39 | 3.4 | complies |
| P01 Parking Garage | 30 of 30 (all) | 10.85 | 1.46 | 14.9 | complies |
| P05 Utility | 5 of 5 (all) | 28.78 | 7.65 | 5.8 | complies |
| 107 Utility | 4 of 4 (all) | 22.76 | 4.49 | 7.0 | complies |
| 108 Commercial/Retail | 10 of 28 (every third) | 7.9 | 2.07 | 8.8 | complies |
| 101 Café | 5 of 9 (every second) | 6.62 | 0.54 | 24.0 | complies |
| 200 Mezzanine Dining | 6 of 11 (every second) | 7.1 | 0.49 | 29.5 | complies |
| 102A Service passage | 1 of 1 (all) | 5.81 | 3.23 | 2.7 | complies |
| 101-ST Cafe stair to mezzanine 200 | 3 of 3 (all) | 10.71 | 7.2 | 2.2 | complies |

The whole floor of each space is checked as the path of egress, on a grid 1 ft in from the walls, with the emergency luminaires alone and no interreflection credit; that is stricter than BC 1008.3.5, which applies along the egress path. Emergency luminaires: corridors, service passage 102A on the kitchen's way out (its one luminaire; the exit sign over door 102A marks that way, and the door, opening into the passage, has no exterior landing and so no type K sconce), the residential lobby, all stairs and the garage, the electrical rooms P05 (it holds the service disconnect) and 107 (it holds the central inverter ELI-1 and panel LP-EM), BC 1008.3.3 item 1, and every third luminaire in retail 108, whose occupant load of 77 (2,303 ft2 at 30 ft2 per person, Table 1004.1.3) is over the 74 allowed with one exit (Table 1006.2.1), so two exits and lit aisles are required (BC 1008.3.1). The garage layout was tightened from 13 to 30 luminaires so that the emergency check passes everywhere, including the path from P05 to stair S3.

Cafe 101 carries its own 43 occupants and the 57 of mezzanine dining 200, which egresses through it (BC 1004.1.1.1.2; 15 ft2 net per person for tables and chairs, Table 1004.1.3): 100 in all, over the 74 allowed with one exit. Every second luminaire in 101 and 200 is therefore on the inverter, for the cafe aisles and the mezzanine path (BC 1008.3.1 items 1 and 3). The open stair from the cafe up to the mezzanine (101-ST) is the mezzanine's only way out. The cafe and mezzanine layouts leave it dark, so it has its own 3 type G luminaires on LP-EM, at the foot, over the middle of the flight and over the M1 landing. With no other light they give 10.71 fc average and 7.2 fc minimum on the treads and the landing (max/min 2.2): BC 1008.3.5 on emergency power, and at least 1 fc at the walking surface under normal power (BC 1008.2.1).

Stairs S1, S2, S3: one type G at every floor landing and every intermediate landing, 13 per stair, 7 levels each, all on LP-EM (BC 1008.3.2 item 2). Wall sconces (type K) on LP-EM light the exterior landings of all 15 exit doors at street level (109D, 101D, 105C, 107C, 108E, S22A, S11B, 105D, 106C, 106D, 106B, 109A, 108D, 108C, S31B), including the stair discharge doors and the cafe door 101D to the pocket park (BC 1008.3.2 item 5).

Exit signs (BC 1013.1): 36 edge-lit LED signs on LP-EM, one circuit per level: 35 over the stair doors on every level and the exterior exit doors at street level, including 101D and kitchen door 102A to the service passage, and a directional sign at the head of the cafe stair on M1, where the exit is out of sight from the mezzanine.

All of these are fed from the central lighting inverter ELI-1 (UL 924, 90 min) through emergency panel LP-EM: 4,548 VA on 28 circuits against the inverter's 6,000 VA (1,452 VA spare). Each LP-EM branch circuit is checked for voltage drop on a route estimate (home run to the nearest load, then a rectilinear tree through the rest; 120 V, copper in steel conduit): the worst is 1.97 % on #12, Lighting P01 Parking Garage (1), within the 2 % branch share of the C405.11 limit (5 % for feeders and branch circuits together). In normal operation some are reduced when unoccupied (those in the garage (type D) and the service passage 102A and stairs (type G) by their integral bi-level sensors; those in the corridors (type G1) by their room controllers and ceiling sensors: C405.2.1.4, C405.2.1.5, C405.2.9) and others are dimmed by their room controllers. On loss of normal power every one goes to full output: the UL 924 relays bring on the switched circuits (automatic load control relays, NEC 700.26), and a luminaire dimmed or reduced in normal operation, by its integral sensor or by 0-10 V from a room controller, is a directly controlled luminaire: the luminaire and its bypass control are each listed for emergency use (UL 924), and the bypass brings it to full output (NEC 700.24; 26 51 00 2.5).

RFI to the architect: the cafe's design occupant load of 100 needs two exits (Table 1006.2.1), but the model shows one, door 101D. The kitchen door 102A cannot be the second (egress does not pass through kitchens, BC 1016.2 item 5), and the storefront to the covered dining 103 has no door. The emergency path and the exit signs will follow the second exit the architect provides.

## Exterior lighting, Lighting Zone 2 (Table C405.5.2(2))

| Area | Basis | Type | Qty | W | Allowance W |
|---|---|---|---:|---:|---:|
| Pocket park 104 (plaza) | plaza 0.049 W/ft2 | J | 12 | 132 | 87 |
| Green roof hardscape R100 (plaza) | plaza 0.049 W/ft2 | J | 25 | 275 | 254 |
| Outdoor covered dining 103 | outdoor dining 0.273 W/ft2 | B | 10 | 140 | 184 |
| Bandstand R101 (plaza) | plaza 0.049 W/ft2 | J | 9 | 99 | 36 |
| Building entrances and exit landings (15 doors, 60 ft of door width) | entrance 9.8 W/lf of door width | K | 15 | 240 | 593 |
| Base site allowance | | | | | 280 |
| **Total** | | | | **886** | **1434** |

Complies. Controls (C405.2.7): astronomical time switch and photocell, 50 % setback midnight to 6 am, facade and landscape off one hour after closing.

## Lighting control narrative

- P01 Parking Garage: integral occupancy sensors reduce >= 30 % in zones <= 3,600 ft2 (C405.2.9); time switch.
- P05 Utility: manual switch (C405.2 exception 1: automatic shutoff could endanger safety; NEC 110.26(D)).
- P02 Machine RM: vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 620.23(B)).
- P03 Machine RM: vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 620.23(B)).
- P04 Storage: occupancy sensor: manual on, off within 15 min (C405.2.1.1).
- 107 Utility: manual switch (C405.2 exception 1: automatic shutoff could endanger safety; NEC 110.26(D)).
- 106 Residential Lobby: time switch, dimming (C405.2.2, C405.2.3); daylight dimming: primary and secondary sidelit zones on separate channels, ceiling photosensors (C405.2.4).
- 105 Commercial/Retail: occupancy sensor + time switch, accent on own control; no daylight control: sidelit zones on the first floor above grade in Group M (C405.2.4 exception 2).
- 108 Commercial/Retail: occupancy sensor + time switch, accent on own control; no daylight control: sidelit zones on the first floor above grade in Group M (C405.2.4 exception 2).
- 109 Commercial/Retail: occupancy sensor + time switch, accent on own control; no daylight control: sidelit zones on the first floor above grade in Group M (C405.2.4 exception 2).
- 101 Café: time switch, dimming; no daylight control: sidelit zones on the first floor above grade in Group A-2 (C405.2.4 exception 2).
- 102 Café Kitchen: manual-on occupancy sensor.
- 200 Mezzanine Dining: time switch, dimming; daylight dimming: primary and secondary sidelit zones on separate channels, ceiling photosensors (C405.2.4).
- 201 Corridor: occupancy sensor, 50 % reduction (C405.2.1.4, C405.2.1.5).
- 302 Corridor: occupancy sensor, 50 % reduction.
- 402 Corridor: occupancy sensor, 50 % reduction.
- 502 Corridor: occupancy sensor, 50 % reduction; daylight dimming: primary sidelit zone on its own channel, ceiling photosensor (C405.2.4).
- 301 Office Unit: occupancy zones <= 600 ft2, dimming; daylight dimming: primary and secondary sidelit zones on separate channels, ceiling photosensors (C405.2.4).
- 401 Office Unit: occupancy zones <= 600 ft2, dimming; daylight dimming: primary and secondary sidelit zones on separate channels, ceiling photosensors (C405.2.4).
- 501 Office Unit: occupancy zones <= 600 ft2, dimming; daylight dimming: primary and secondary sidelit zones on separate channels, ceiling photosensors (C405.2.4).
- 105B Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 105A Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 108A Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 108B Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 109B Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 109C Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 101C Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 101B Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 101A Closet: vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 210.70(C)).
- 102A Service passage: integral bi-level sensor, 50 % reduction (C405.2.1.4); on the inverter (egress).
- 301C Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 401B Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- 501B Toilet room: occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, C405.2.1.1 exception 1).
- P01A Booster pump room: vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 210.70(C)).
- Dwelling units: manual dimmers in living areas (C405.2.3), 100 % high efficacy.
- Unit 405 loft stair (18 treads): its 3 loft luminaires and 1 of the story below near its foot on a circuit of their own, on multi-location dimmers at the top and the foot of the stair that dim over the full range (NEC 210.70(A)(2)(3), (4)). At full output the least illuminance on each tread run is 1.7 to 6.4 fc (1 fc required, NYC BC 1205.3.3; direct light, none through the loft floor).
- Garage entrance: daylight transition zone reduced 50 % sunset to sunrise (C405.2.9).
- Demand-responsive control (C405.2.8): the Group B offices and Group M retail total 11,904 ft2, over the 10,000 ft2 of exception 1, and the garage is exempt (exception 3). General lighting in 105, 108, 109, 301, 401, 501 (100 % of that area, at least 75 % required) is on the networked lighting controls, which take a Con Edison demand-response signal through the building management system and dim to 80 % or less of full or trimmed output within 15 minutes, then return to normal at the end of the event (C405.2.8.1).

## Daylight-responsive controls (C405.2.4)

Sidelit daylight zones (C405.2.4.2) were worked out for every lighting space next to exterior glazing, from the glazing of the linked architectural model: windows, the glazed panels of the storefronts and curtain walls, and glazed doors are fenestration; opaque and solar panels and louvers are not. With H the height from the floor to the top of the glazing, the primary zone runs H into the space and the secondary zone on to 2 H, both 0.5 H past each side of the glazing (items 1 and 3); a zone stops at the nearest full-height wall (a point counts only where the straight line from it to the glazing stays in the room), the zones of a space are merged, and a point in any primary zone is primary. Glazing counts when it has 24 ft2 or more (item 4), glazing whose primary zones touch taken as one, and when the projection factor of any overhang (Equation 4-4) is 1.0 or less facing within 45 degrees of north and 1.5 or less otherwise (item 7). Taken as given and to be confirmed with the architect: no building or landform close enough to block the daylight (item 5; the glazing faces the streets and the pocket park), visible transmittance 0.20 or more (item 6), and plan north as true north. A luminaire wholly or partly in a zone counts in it, the primary zone first; general lighting only (display track and exit signs are not general lighting). Dwelling units are outside C405.2 (C405.1 exception) and interior exit stairways need no lighting controls (C405.2 exception 2), so neither is part of this check.

H is measured from the floor of the space, not from its level: 108 Commercial/Retail, -1.33 ft, the floor at its glazing (part of the room steps down to its base, -3.50 ft); 200 Mezzanine Dining, +5.50 ft (room on L2, +8.08 ft, with its base offset).

Exception 2 (sidelit zones on the first floor above grade in Groups A-2 and M) is applied to the street-level spaces on the L1 levels only. 200 Mezzanine Dining (Group A-2, floor +5.5 ft) is on a floor above the street level and is not taken as the first floor above grade, so the thresholds apply (the conservative reading: control that might not be required is always allowed).

### Glazing

| Space | Facade | Glazing | Units (counted) | Width ft | Head ft | Area ft2 | Projection factor (limit) |
|---|---|---|---:|---:|---:|---:|---:|
| 106 Residential Lobby | south | glass doors | 3 (3) | 12.5 | 9.0 to 10.0 | 106.5 | 0.14 (1.5) |
| 106 Residential Lobby | south | storefront / curtain-wall glazing | 8 (8) | 34.5 | 10.0 to 13.7 | 185.8 | 0.15 (1.5) |
| 106 Residential Lobby | south | windows | 5 (5) | 14.3 | 26.1 to 26.3 | 111.3 | 0.00 (1.5) |
| 105 Commercial/Retail | east | storefront / curtain-wall glazing | 1 (1) | 1.6 | 8.0 | 8.2 | 0.00 (1.5) |
| 105 Commercial/Retail | south | glass doors | 1 (1) | 6.0 | 8.0 | 47.0 | 0.00 (1.5) |
| 105 Commercial/Retail | south | storefront / curtain-wall glazing | 10 (10) | 29.5 | 8.0 to 9.4 | 98.7 | 0.00 (1.5) |
| 105 Commercial/Retail | west | storefront / curtain-wall glazing | 1 (1) | 1.6 | 8.0 | 8.2 | 0.00 (1.5) |
| 108 Commercial/Retail | east | storefront / curtain-wall glazing | 4 (4) | 7.2 | 7.9 to 8.7 | 23.9 | 0.00 (1.5) |
| 108 Commercial/Retail | south | glass doors | 2 (2) | 12.0 | 8.7 | 104.0 | 0.00 (1.5) |
| 108 Commercial/Retail | south | storefront / curtain-wall glazing | 36 (36) | 93.7 | 7.9 to 17.5 | 308.0 | 0.00 (1.5) |
| 108 Commercial/Retail | west | storefront / curtain-wall glazing | 4 (4) | 7.2 | 7.9 to 8.7 | 23.9 | 0.00 (1.5) |
| 109 Commercial/Retail | east | storefront / curtain-wall glazing | 2 (2) | 3.7 | 6.6 to 7.3 | 9.1 | 0.00 (1.5) |
| 109 Commercial/Retail | south | glass doors | 1 (1) | 6.8 | 9.2 | 62.3 | 0.00 (1.5) |
| 109 Commercial/Retail | south | storefront / curtain-wall glazing | 16 (16) | 45.8 | 6.6 to 16.2 | 125.8 | 0.00 (1.5) |
| 109 Commercial/Retail | west | storefront / curtain-wall glazing | 2 (2) | 3.7 | 6.6 to 7.3 | 9.1 | 0.00 (1.5) |
| 101 Café | south | storefront / curtain-wall glazing | 24 (24) | 113.8 | 6.6 to 19.3 | 632.1 | 1.09 (1.5) |
| 200 Mezzanine Dining | north | windows | 4 (4) | 16.7 | 10.2 | 111.1 | 0.00 (1.0) |
| 502 Corridor | south | storefront / curtain-wall glazing | 9 (6; 3 under 24 ft2) | 25.2 | 4.1 to 10.1 | 60.9 | 0.00 (1.5) |
| 502 Corridor | south | windows | 2 (2) | 6.5 | 8.6 | 41.2 | 0.00 (1.5) |
| 301 Office Unit | north | windows | 2 (2) | 8.3 | 7.7 | 41.7 | 0.00 (1.0) |
| 301 Office Unit | south | storefront / curtain-wall glazing | 6 (6) | 18.4 | 5.2 to 11.2 | 52.7 | 0.00 (1.5) |
| 301 Office Unit | south | windows | 6 (6) | 19.5 | 9.9 | 123.5 | 0.00 (1.5) |
| 401 Office Unit | north | windows | 2 (0; 2 under 24 ft2) | 8.3 | 8.0 | 41.7 | 0.00 (1.0) |
| 401 Office Unit | south | storefront / curtain-wall glazing | 6 (6) | 18.4 | 4.1 to 11.2 | 59.5 | 0.00 (1.5) |
| 401 Office Unit | south | windows | 6 (6) | 19.5 | 9.2 | 123.5 | 0.00 (1.5) |
| 501 Office Unit | north | windows | 3 (2; 1 under 24 ft2) | 12.5 | 8.0 | 62.5 | 0.00 (1.0) |
| 501 Office Unit | south | storefront / curtain-wall glazing | 6 (6) | 18.4 | 4.1 to 10.1 | 52.7 | 0.00 (1.5) |
| 501 Office Unit | south | windows | 6 (6) | 19.5 | 8.6 | 123.5 | 0.00 (1.5) |

Area ft2 is the sum over the units of the row. A unit counts when it has 24 ft2 or more together with the glazing whose primary zones touch its own (item 4), its projection factor is within the limit (item 7) and its primary zone reaches into the space.

### Zones, threshold check and controls

| Space | Occupancy, level | Primary zone | Secondary zone | C405.2.4 (over 75 W primary or 150 W in all) | Control |
|---|---|---|---|---|---|
| 106 Residential Lobby | R-2, L1 - Block 37 | 599 ft2; 9 x H, 171 W | 344 ft2; 4 x H, 76 W | required: 171 W primary and 247 W in all | 106-P: 9 x H, 171 W, PS; 106-S: 4 x H, 76 W, PS |
| 105 Commercial/Retail | M, L1 - Block 37 | 250 ft2; 3 x C, 102 W | 255 ft2; 3 x C, 102 W | exempt: first floor above grade, Group M (exception 2); 102 W primary, 204 W in all | none (exempt) |
| 108 Commercial/Retail | M, L1 - Block 43 | 663 ft2; 6 x C, 204 W | 626 ft2; 6 x C, 204 W | exempt: first floor above grade, Group M (exception 2); 204 W primary, 408 W in all | none (exempt) |
| 109 Commercial/Retail | M, L1 - Block 43 | 311 ft2; 6 x C, 204 W | 224 ft2; 3 x C, 102 W | exempt: first floor above grade, Group M (exception 2); 204 W primary, 306 W in all | none (exempt) |
| 101 Café | A-2, L1 - Block 35 | 577 ft2; 9 x H, 171 W | 40 ft2; 0 x H, 0 W | exempt: first floor above grade, Group A-2 (exception 2); 171 W primary, 171 W in all | none (exempt) |
| 200 Mezzanine Dining | A-2, L2 | 306 ft2; 3 x H, 57 W | 247 ft2; 5 x H, 95 W | required: 152 W in all | 200-P: 3 x H, 57 W, PS; 200-S: 5 x H, 95 W, PS |
| 502 Corridor | -, L5 | 305 ft2; 4 x G1, 80 W | 45 ft2; 0 x G1, 0 W | required: 80 W primary | 502-P: 4 x G1, 80 W, PS |
| 301 Office Unit | B, L3 | 839 ft2; 11 x C, 374 W | 710 ft2; 12 x C, 408 W | required: 374 W primary and 782 W in all | 301-P: 11 x C, 374 W (north 68 W, south 306 W), PS; 301-S: 12 x C, 408 W (north 68 W, south 340 W), PS |
| 401 Office Unit | B, L4 | 663 ft2; 10 x C, 340 W | 543 ft2; 7 x C, 238 W | required: 340 W primary and 578 W in all | 401-P: 10 x C, 340 W, PS; 401-S: 7 x C, 238 W, PS |
| 501 Office Unit | B, L5 | 755 ft2; 10 x C, 340 W | 645 ft2; 9 x C, 306 W | required: 340 W primary and 646 W in all | 501-P: 10 x C, 340 W (north 68 W, south 272 W), PS; 501-S: 9 x C, 306 W (north 68 W, south 238 W), PS |

Where control is required, the luminaires in the primary zone are on their own dimming channel, separate from those in the secondary zone (C405.2.4.1 item 2); the secondary zone of 502 holds no luminaires, so it has a primary channel only. Each channel has a ceiling photosensor (PS) in the zone it controls, clear of the luminaires, the occupancy sensors and the walls, nearest the middle of the channel's luminaires. It is on the ceiling of its space, as the occupancy sensors are: the ceiling the model has over its spot, else the underside of the deck or slab over it, between the beams and joists, clear of the linked ducts and pipes (Mounting heights) (106-P: +31.96 ft above its level, its top at ceiling 5/8" GWB on Mtl. Stud (L3); 106-S: +8.79 ft above its level, its top at ceiling 5/8" GWB on Mtl. Stud (L1 - Block 43); 200-P: +9.92 ft above its level, its top at floor Finish Floor - Polished Concrete (Grey) (Arch. L3); 200-S: +9.92 ft above its level, its top at floor Finish Floor - Polished Concrete (Grey) (Arch. L3); 502-P: +10.17 ft above its level, its top at ceiling 5/8" GWB on Mtl. Stud (L5); 301-P: +12.50 ft above its level, its top at floor Finish Floor - Polished Concrete (Grey) (Arch. L4); 301-S: +12.50 ft above its level, its top at floor Finish Floor - Polished Concrete (Grey) (Arch. L4); 401-P: +12.50 ft above its level, its top at floor Finish Floor - Polished Concrete (Grey) (Arch. L5); 401-S: +12.50 ft above its level, its top at floor Finish Floor - Polished Concrete (Grey) (Arch. L5); 501-P: +12.50 ft above its level, its top at floor NW Concrete on Metal Deck (Stru. R2); 501-S: +12.50 ft above its level, its top at floor NW Concrete on Metal Deck (Stru. R2)). The channels dim continuously to 15 % of full output or lower and switch off (items 5 and 6). Only authorized personnel can calibrate them, from within the space, through the password-protected setup of the networked room controller at the LV station, which has ready access (items 3 and 4). Once the occupancy sensors have set the unoccupied level, daylight control goes on adjusting but does not raise the lighting above it (item 7).

Cardinal orientations (item 8): in 301 the north primary zone (68 W) is on channel 301-P with the south primary zone and the north secondary zone (68 W) is on channel 301-S with the south secondary zone; in 501 the north primary zone (68 W) is on channel 501-P with the south primary zone and the north secondary zone (68 W) is on channel 501-S with the south secondary zone, as exceptions 1 and 2 allow for 100 W or less of a zone.

The zones are dashed and labeled on the lighting plans E-102.1 (101), E-102.2 (105 and 106), E-102.3 (108 and 109), E-102.4 (200) and E-103.1 (401); the photosensors of 106, 200 and 401 are shown there too. 301, 501 and 502 are on no lighting plan in this set: the plan figures below show their zones, the glazing and its head height H, the luminaires by channel and the photosensors, as the plans would (NYCECC 103.2.2 item 14).

![LTG-daylight-301.png](figures/LTG-daylight-301.png)

![LTG-daylight-501.png](figures/LTG-daylight-501.png)

![LTG-daylight-502.png](figures/LTG-daylight-502.png)

## Functional testing checklist (C408.3.1), to be completed by the approved agency

- [ ] Occupant sensors: placement and sensitivity cover the whole space; lights go off (or to the setback level) within 15 minutes of vacancy; manual-on or 50 % auto-on where required. Include the manual-on sensors in P02, P03, P04, 102, 101A and P01A; the switches of elevator machine rooms P02 and P03 are at the point of entry (NEC 620.23(B)); the switches of 101A and P01A are at their doors, their luminaires at the equipment (NEC 210.70(C)); the sensors of toilet rooms 105B, 105A, 108A, 108B, 109B, 109C, 101C, 101B, 301C, 401B and 501B turn the light on as someone enters, with no manual control (C405.2.1.1 exception 1).
- [ ] Electrical rooms P05 and 107: lighting on a manual switch only, with no occupant sensor or time switch (NEC 110.26(D); C405.2 exception 1); their luminaires come on at full output with the switch off in the emergency lighting test below.
- [ ] Open office: each control zone is 600 ft2 or less and reduces to 20 % or off when unoccupied.
- [ ] Corridors (room controllers and ceiling sensors) and stairs and service passage 102A (integral bi-level sensors): output reduces at least 50 % within 15 minutes of vacancy; with it reduced, open the inverter's non-automatic input switch (the input is protected by the 30 A Class J fuses in HDP): each luminaire goes to full output (its listed bypass, NEC 700.24).
- [ ] Time switches: correct date, time and holiday schedule; override limited to 2 hours per 5,000 ft2 zone.
- [ ] Daylight-responsive controls in 106, 200, 301, 401, 501 and 502 (C408.3.1.3): (1) each photosensor is where the daylight section shows it, field calibrated, with its setpoints and threshold light levels set to the design levels; (2) the luminaires of each channel in the zones table, and no others, follow the available daylight to those setpoints, primary and secondary separately, dimming continuously to 15 % or less and then off, and with the space unoccupied and the lighting at its setback level, daylight does not raise it; (3) the calibration adjustment, the room controller's setup at the LV station in the space, has ready access for authorized personnel only (password-protected).
- [ ] Garage: zones of 3,600 ft2 or less reduce at least 30 % when unoccupied; perimeter zones within 20 ft of openings reduce 50 % in daylight.
- [ ] Display lighting on its own control, separate from general lighting; each track run has its permanent current limiter installed, rated as scheduled (Equation 4-9 TRK item 2).
- [ ] Exterior: photocell off in daylight; 50 % setback midnight to 6 am; facade/landscape off after closing.
- [ ] Controlled receptacles (C405.13): marked, and switch off with the occupancy schedule.
- [ ] Demand response (C405.2.8.1): a test signal dims the controlled office and retail lighting to 80 % or less within 15 minutes, and the lighting returns to its normal settings when the signal ends.
- [ ] Emergency lighting: open the inverter's non-automatic input switch (the input is protected by the 30 A Class J fuses in HDP); every LP-EM luminaire and exit sign comes on at full output. Spot-check 1 fc average and 0.1 fc minimum on the egress paths, including the garage, P05, the cafe aisles, the cafe stair and the mezzanine, and service passage 102A.
- [ ] Documentation: as-built control zones, sequences and the test report to the owner within 90 days of the certificate of occupancy.
