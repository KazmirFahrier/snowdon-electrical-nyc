# COORD-01 - Coordination: clash report and issue log

Portfolio study - not for construction. Electrical design for the Autodesk Snowdon Towers sample building on an assumed Brooklyn, NY site.

## Method

The check runs inside Revit 2027 on the electrical model with the architectural, structural, HVAC and plumbing models linked origin to origin (`revit/py/b6_coord.py`). Each modeled luminaire, panel, wiring device and fire alarm device is tested against the linked elements with an `ElementIntersectsSolidFilter` (after a quick bounding-box filter), so a clash means the solids overlap (zero tolerance). Loads that appear only on panel schedules are skipped. NEC 110.26 is checked with solids built by the script:

- working space, 110.26(A), for the equipment in the main electrical room P05: 3 ft deep (6 ft at the MSB, 110.26(C)(2)(b)), the width of the equipment or 30 in, and from the floor to 6.5 ft or to the top of the equipment if greater (the MSB, HDP, MC-R and MC-C tops include their 4 in housekeeping pads); tested against walls, doors, casework, columns, beams, ducts and pipes;
- dedicated electrical space, 110.26(E)(1)(a), for every panelboard, switchboard and the inverter in the building: the equipment footprint from the floor to 6 ft above the equipment or the structural ceiling, whichever is lower; tested against ducts, pipes, sprinklers and mechanical equipment.

For every element that still clashes, the script also looks for the nearest position where all of its solids are clear: up to 3 ft in plan for ceiling luminaires, and along the wall or lower for wall-mounted items. For a panel with something foreign in its dedicated space it slides the panel along its wall until the dedicated space is clear and the 3 ft working space in front meets no new wall, door or casework. `calcs/nudges.py` keeps the moves in `data/nudges.json`, the layout scripts apply them (so the lighting calculations in LTG-01 use the moved positions), and the model is rebuilt and checked again.

Elements checked: 856. Hard clashes: 97 in the first run; 74 after the electrical layout was corrected (audit log, item 15); 21 after the first round of coordination moves (32 moves); 12 after the second round and the L2 corridor ceiling held at 8.5 ft under the joists (37 moves; audit log, item 28); 17 once the retail track heads and the stair luminaires were modeled, and 12 after the west track run in 105 moved 6 in east, clear of a joist, and one head slid 6 in along its track (audit log, item 35). After the sheet-review fixes moved unit panels and fixtures the check found 13, and 12 once an exterior entrance light was lowered 1 ft (audit log, item 41). With the exit signs and entrance sconces set on their door faces it found 14: two sconces, at doors 105C and 107C on the north facade, met wall air terminals of the sample's HVAC model, and 12 once they slid 1 ft and 6 in along the wall (audit log, item 42; 37 moves in all: 30 luminaires and the track run, 6 wall-mounted items and devices, 1 panel). Dedicated spaces checked: 38.

## Hard clashes by element and linked category

| Electrical element | Linked model | Linked category | Count | Types | Where |
|---|---|---|---|---|---|
| Luminaire | HVAC | Ducts | 5 | Type A | room 105 |
| Luminaire | Structural | Structural Framing | 3 | Type A | room 105 |
| Luminaire | HVAC | Duct Fittings | 2 | Type A | room 105 |
| Luminaire | Plumbing | Pipes | 1 | Type A | room 105 |
| Luminaire | Plumbing | Pipe Fittings | 1 | Type A | room 105 |

## NEC 110.26 checks

Main electrical room P05:

| Equipment | Check | Intrusions | Linked elements |
|---|---|---|---|
| MSB | working space 110.26(A) | 0 | none |
| MC-R | working space 110.26(A) | 0 | none |
| MC-C | working space 110.26(A) | 0 | none |
| HDP | working space 110.26(A) | 0 | none |
| LP-H | working space 110.26(A) | 0 | none |
| MP-H | working space 110.26(A) | 0 | none |
| FA-SW | working space 110.26(A) | 0 | none |
| MSB | dedicated space 110.26(E)(1)(a) | 0 | none |
| MC-R | dedicated space 110.26(E)(1)(a) | 0 | none |
| MC-C | dedicated space 110.26(E)(1)(a) | 0 | none |
| HDP | dedicated space 110.26(E)(1)(a) | 0 | none |
| LP-H | dedicated space 110.26(E)(1)(a) | 0 | none |
| MP-H | dedicated space 110.26(E)(1)(a) | 0 | none |

FA-SW, the fire alarm meter and 30 A fused service switch ahead of the main, is drawn on E-401 but not modeled; its working space is checked like the others. A fused switch has no dedicated space under 110.26(E), which covers switchboards, switchgear, panelboards and motor control centers.

Other panelboards and the inverter: 32 dedicated spaces checked, 2 with an intrusion.

| Panel | Level | Intrusions | Linked elements (height above the floor) |
|---|---|---|---|
| U-309 | L3 | 1 | Ducts: Tees (10.7 to 11.0 ft) |
| U-410 | L4 | 1 | Ducts: Tees (10.7 to 11.0 ft) |

## Issue log

| No. | Issue | Location | Reference | Action | By | Status |
|---|---|---|---|---|---|---|
| RFI-01 | Door to P05 swings into the room, and equipment rated 800 A or more (MSB 2500 A, HDP 1000 A, MC-R 800 A) is in the room. | P05 | NEC 110.26(C)(3) | Architect to reverse the swing to open out of the room and provide listed panic hardware. | Architect | Open |
| RFI-02 | MSB is rated 2500 A and is over 6 ft wide; the room has one entrance. | P05 | NEC 110.26(C)(2) | Closed in the electrical layout: 6 ft working space in front of the MSB (110.26(C)(2)(b)). See E-401. | Electrical | Closed |
| RFI-03 | Cafe 101 has a design occupant load of 100 (43 in 101 and 57 from mezzanine dining 200, which egresses through it), more than the 74 allowed with one exit, but the model shows one exit, door 101D. The kitchen door 102A cannot serve as the second (BC 1016.2 item 5) and the storefront to the covered dining 103 has no door. | 101 / 200 | BC Table 1006.2.1, 1016.2 | Architect to provide a second exit. The egress lighting, exit signs and their LP-EM circuits follow it (LTG-01). | Architect | Open |
| RFI-04 | Ducts in the dedicated electrical space of U-309. | L3 | NEC 110.26(E)(1)(a) | Mechanical/plumbing to reroute outside the zone, or the panel to move. | HVAC / Plumbing | Open |
| RFI-05 | Ducts in the dedicated electrical space of U-410. | L4 | NEC 110.26(E)(1)(a) | Mechanical/plumbing to reroute outside the zone, or the panel to move. | HVAC / Plumbing | Open |
| RFI-06 | Type A luminaire at 9.5 ft meets ducts Tees (underside 8.89 ft); structural framing W18x55 (underside 9.33 ft); duct fittings 1.5 D (underside 9.47 ft); pipes PVC - DWV (underside 9.52 ft); pipe fittings Standard (underside 9.56 ft); structural framing 16K6 (underside 9.71 ft). No clear position within 3 ft: the obstructions reach down to 8.89 ft, below the 9.5 ft ceiling line (the architectural model gives room 105 a height of 9.54 ft). | room 105 | Model clash (linked models) | Raise or reroute the obstruction above the ceiling, or drop the ceiling locally (soffit); the luminaire stays on the lighting layout. | Architect / HVAC / Plumbing / Structural | Open |
| RFI-07 | Type A luminaire at 9.5 ft meets ducts Tees (underside 8.89 ft); structural framing W18x55 (underside 9.33 ft); duct fittings 1.5 D (underside 9.34 ft); ducts Tees (underside 9.67 ft). No clear position within 3 ft: the obstructions reach down to 8.89 ft, below the 9.5 ft ceiling line (the architectural model gives room 105 a height of 9.54 ft). | room 105 | Model clash (linked models) | Raise or reroute the obstruction above the ceiling, or drop the ceiling locally (soffit); the luminaire stays on the lighting layout. | Architect / HVAC / Structural | Open |

## Limits of this check

- The linked models are an Autodesk software sample used as the building for this study; their ducts, pipes and structure were not designed around this electrical layout, so clashes with them are logged here for the other trades rather than fixed in the linked models.
- Conduit, cable tray and branch wiring are not modeled, so raceway routing is not checked.
- Soft clearances (for example service space around luminaires) are not tested, and the panel dedicated spaces outside P05 use a typical 20 in x 6 in panelboard footprint.
