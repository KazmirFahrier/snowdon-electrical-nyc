# RVT-01 - Revit model, template and families

Portfolio study - not for construction.

## Model

| Item | Value |
|---|---|
| Software | Revit 2027.4 (education license) in a Windows 11 VM on a Mac |
| Electrical model | `SNW-E.rvt`, started from Autodesk's Electrical-Default template (not in this repository) |
| Links | Snowdon Towers sample architecture, structure, HVAC and plumbing, origin to origin |
| Levels | 11 of the architectural model's 18 levels, copied into the electrical model (the five parapet levels and roofs R1 and R3 are left out) |
| Elements placed by script | 1,429: 568 luminaires (36 exit signs, 83 retail track heads, 42 stair luminaires and the exterior lights included), 251 devices and connections, 79 lighting controls (11 daylight photosensors included), 104 fire alarm devices, 38 panels and switchboards, plus 389 loads that appear only on panel schedules |
| Circuits | 599 power circuits and the CALC-01 spare on 38 panels, created through the API; the panel schedules are Revit panel schedule views of those circuits, on the SNW panel schedule templates (step 4). Each panel's mains type, main device rating, short-circuit rating, mounting, enclosure and schedule notes are written to its built-in parameters, and each breaker gets the smallest standard frame at or above its trip (fused switches on the MSB and HDP) |
| Views | 29 floor plans, 7 drafting views (legend, one-line, feeder schedule, fire alarm riser, fire alarm sequence of operation matrix, grounding riser, mounting heights), 3 schedules, 38 panel schedules |
| Sheets | 27: E-001 to E-701 on a 30 x 42 title block, panel schedules on E-601 to E-610 |

## Families (`revit/families`)

The 12 SNW families were built from Autodesk's family templates by `revit/py/b2_families.py`; nothing was taken from
a content library. The annotation tags (lighting fixture, fire alarm device, device panel-circuit and equipment panel
tags) are Autodesk's: `b3_place.py` copies any the template lacks from the Snowdon Towers sample electrical model.
Luminaire dimensions and descriptions come from `data/luminaires.json`, which is kept by hand; its types,
descriptions, lumens, watts, CCT, mountings and base types must match `TYPES` in `calcs/photometry.py`, which writes
the LM-63 files (`calcs/lighting.py` stops the build if they do not).

| Family | Category | Types | Notes |
|---|---|---|---|
| SNW Luminaire | Lighting Fixtures | B, C, D, D1, D2, E, G, G1, H, J, K, L and X (13) | Length, width and depth drive the box or round body through locked reference planes. One 120 V connector; apparent load = input watts / 0.9, at a power factor of 1.0 so the panel totals add like CALC-01. Each lighting type (all but exit sign X) points to its own LM-63 file (`lighting/ies/SNW-<type>.ies`, 12 files) with a 0.85 light loss factor and its CCT. Types D1 and G1 are types D (the garage's) and G (the stairs') without their integral sensors, D1 for the back-of-house rooms and G1 for the corridors, whose room controllers control them: the same bodies and photometry (`luminaires.json` "base": D, G). Where the loaded family was built before they were added, `b3_place.py` makes each in the project as a copy of its base type, and `b4_typemarks.py` gives it its mark, description, mounting and LM-63 file name; its light source is then its base type's, the same photometry. Efficacy is a family formula. The fixture schedule prints text copies of lumens, efficacy and CCT (`SNW_LumensText`, `SNW_EfficacyText`, `SNW_CCTText`), N/A for exit sign X. |
| SNW Wiring Device | Electrical Fixtures | Duplex, GFCI, Controlled, Floor box | Symbolic plan symbols; instance load. |
| SNW Lighting Control | Lighting Devices | Switch, Dimmer, LV station, Occupancy sensor, Photosensor | Plan symbols only. The photosensor (PS, a circle with the letter P) dims the luminaires of its sidelit daylight zone (C405.2.4.1). |
| SNW Fire Alarm Device | Fire Alarm Devices | SD, HD, DD, WF, TS, FACP, ANN, NPS, BELL, SCO, CO, STA, MM, RM | Shape per type by visibility parameters. CO is the carbon monoxide detector with sounder base on the FACP (BC 915.1.2); STA is the amber CO visual appliance marked CARBON MONOXIDE (1 RCNY 915-01). NPS is the NAC power supply beside the FACP, MM the monitor module on the kitchen hood system's release switch, RM the addressable control relay (elevator recall, fan shutdown). |
| SNW Load Connection | Electrical Fixtures | Junction box, Equipment connection, Motor connection, EVSE, EV-capable box, Disconnect, Floor box, Allowance, Special purpose receptacle | Instance load, voltage, poles and load class drive the connector, so one family covers every equipment connection. Special purpose receptacle (SP, the 30 A NEMA 14-30R dwelling dryer receptacle on a 2-pole circuit) shows a receptacle plan symbol from the wall face and a small receptacle body (hidden in plan, seen in 3D and by COORD-01) instead of the box, by the type visibility parameters Show Receptacle and Show Box. |
| SNW Panelboard 3PH / 1PH | Electrical Equipment | Standard, MLO | Panel name, mains, distribution system and slots set per instance. Mains type is a type parameter, so the main-lugs panel (LP-EM) gets its own MLO type. |
| SNW Switchboard MSB, SNW Distribution Switchboard HDP, SNW Meter Center MC-R / MC-C | Electrical Equipment | Standard | Part type Switchboard. |
| SNW Central Lighting Inverter | Electrical Equipment | Standard | Part type Panelboard so it has a panel name and feeds LP-EM. Main device: a non-automatic input switch; the input OCPD is the 30 A Class J fuse in HDP. |

## Shared parameters (`revit/SNW_SharedParameters.txt`, group "SNW Electrical")

`SNW_Lumens`, `SNW_InputWatts`, `SNW_Efficacy`, `SNW_CCT`, `SNW_Mounting`, `SNW_PhotometricFile`, `SNW_Emergency`,
`SNW_LumensText`, `SNW_EfficacyText`, `SNW_CCTText`, `SNW_DeviceNote`. They make the lighting fixture schedule and
the equipment connection schedule possible: plain family parameters cannot be scheduled.

## View templates and filters

- View templates: SNW Electrical Lighting Plan, SNW Electrical Power Plan, SNW Fire Alarm Plan, SNW Electrical
  Room Plan. Scale, view range and link display are left per view.
- Filters: emergency luminaires (Comments = EMERGENCY, solid gray), schedule-only loads (hidden), and one
  "not on this level" filter per plan level, because the street level is split across three levels. Mezzanine
  view E-102.4 shows two levels and has one two-level filter, "SNW - not on M1 or L2".
- The linked architecture is shown through clean background views made in the link (`b5_underlay.py`): walls,
  doors, stairs, casework, furniture and grids, with the sample's own tags, dimensions and entourage turned off.
  There is one for each plan level: Parking, the three L1 blocks, M1, L2, L3, L4, L5 and R2 (the levels of the
  plans in `data/sheetset.json` are added to that list). A plan whose level has none falls back to the sample's
  own floor plan, and `b5_views.py` logs an error for it. Each is cut 4 ft above its level and stops at the level,
  or lower where a plan of that level reaches lower (`"bottom"` in `data/sheetset.json`: the loft story of unit
  405, E-104.3 and E-204.3, 3 ft below L5 because the loft floor is 2'-4" below the level; the Parking fire alarm
  plan E-302.1, 4.5 ft below Parking, for the heat detectors in the elevator hoistway pits, 4 ft below the level).

## Template

`RVT-01 SNW Electrical Template.rte` is made by `b7_template.py` from the finished model: it keeps the families,
shared parameters, view templates, filters, text types, distribution systems, panel schedule templates, the legend
and the empty schedules, and drops the model content, circuits, sheets and links. It is kept with the Drive backup
and not in this repository, because it is derived from Autodesk's Electrical-Default template.

## Build sequence

The scripts run inside Revit through a small runner started from Dynamo (`revit/py/bootstrap.py`): it watches a queue
folder, runs each script with the open documents and its arguments, writes the result as JSON and rolls back any
transaction a failed script left open. From the Mac, `revit/vm/rvt.sh run <script>` pushes the script into the VM,
queues it and prints the result.

| Step | Script | What it does |
|---|---|---|
| 1 | `b1_project.py` | new project from the electrical template, levels, links, working plans |
| 2 | `b2_families.py` | builds and loads the families and the shared parameter file |
| 3 | `b3_place.py` | places the elements from `data/place.json` (written by `calcs/place.py`); first makes any luminaire type the loaded family lacks that has a base type in `data/luminaires.json` (D1, G1) as a copy of that type (`derived_types` in the log; `derived_type_errors` lists one that could not be made, and its elements are counted in `missing_symbols`) |
| 4 | `b4_circuits.py`, `b4_typemarks.py` | circuits and panel schedule views on the SNW panel schedule templates (copies of the Revit defaults: switchboards with a row for every circuit, Main OCPD in place of MCB Rating and CON EDISON as the MSB supply; branch panels 13.75 in wide, with no MCB rating row on ELI-1 and LP-EM and 54 slots on KP-101; `template_errors` in the log lists any change that did not take); two-pole EV circuits are moved in the EVP schedule until their phase pairs match the feeder basis in `data/design.json`; the CALC-01 spares in their first free slots; type marks and descriptions, and the mounting and LM-63 file name of each luminaire type from `data/luminaires.json` (`mounting_errors` and `photometric_errors` in the log list any that did not take) |
| 5 | `b5_underlay.py`, `b5_views.py`, `b5_sheets.py`, `b5_titleblock.py` | (5a) background views in the link; (5b) plans, tags, the dashed sidelit daylight zones and their labels on the lighting plans (`data/sheetset.json` "daylight", a step that logs a failure and goes on), drafting views, view templates; (5c) sheets and schedules; (5d) title block, which needs the sheets of 5c |
| 6 | `b6_coord.py`, `b6_qa.py`, `b6_export.py` | clash and NEC 110.26 checks (COORD-01), with a search for the nearest clear position of each clashing element (`calcs/nudges.py` keeps the moves in `data/nudges.json` for the layout scripts); circuit (load, rating, circuit or spare), panel and panel schedule view export for the model-against-CALC-01 check (`qa/panel-check.md`); PDF set, DWG and images |
| 7 | `b7_template.py` | RVT-01 template |

`reopen.py` closes and reopens the model if a session has to be recovered. `revit/vm/rebuild.sh` reruns `b3_place.py`
through `b5_sheets.py` and the PDF export in one go (about 10 minutes); steps 1, 2, 5a and 5d are one-time steps
(step 2 again when a family changes). Step 5a runs again, before 5b, when a plan view is added on a new level, as
M1 was for E-102.4 and L2, L3, L5 and R2 were for the fire alarm plans on E-303 and E-304:
`revit/vm/rvt.sh run b5_underlay.py`, then `revit/vm/rebuild.sh`. It runs again too when a plan reaches below its
level, as the L5 loft plans E-104.3 and E-204.3 and the Parking fire alarm plan E-302.1 (`"levels": ["Parking"]`)
do. It reads the depth from `data/sheetset.json` in the VM, which
`rebuild.sh` pushes only later, so push that file first:
`revit/vm/rvt.sh push data/sheetset.json 'C:\Users\Public\RVT\data\sheetset.json'`, then
`revit/vm/rvt.sh run b5_underlay.py '{"levels": ["L5"]}'`, then `revit/vm/rebuild.sh`.

The clash check runs in about 30 seconds: a bounding-box filter (a quick filter) goes ahead of the
`ElementIntersectsSolidFilter` (a slow one), so Revit only tests solids against the few linked elements near each
device. Without it the same check took 14 minutes.
