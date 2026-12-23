# Snowdon Towers electrical design study (Revit, NYC codes)

**Portfolio study - not for construction.** An independent practice design, not professional engineering work and not
for filing with any authority.

The building is Autodesk's *Snowdon Towers* Revit sample, treated as if it were built in Brooklyn, New York. The
electrical design (service, distribution, lighting, power, fire alarm intent, emergency lighting, EV charging) is new
and is checked against the 2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments), the 2025 NYC Energy
Conservation Code and the 2022 NYC Building Code, including Local Law 55 of 2024 for EV charging. The drawings, panel
schedules and schedules come out of a Revit 2027 model that was built entirely by script.

![Electrical model in the linked architecture](docs/screenshots/3d-electrical.png)

| | |
|---|---|
| ![E-101 garage lighting](docs/screenshots/E-101.png) | ![E-104 residential lighting](docs/screenshots/E-104.png) |
| ![E-401 electrical room](docs/screenshots/E-401.png) | ![E-501 one-line](docs/screenshots/E-501.png) |
| ![E-301 fire alarm](docs/screenshots/E-301.png) | ![E-601 schedules](docs/screenshots/E-601.png) |

## Results at a glance

| Item | Result |
|---|---|
| Service | Con Edison 120/208 V 3-phase 4-wire network, 2,500 A fused main, 851.4 kVA (2,363 A) calculated demand; service capacity 922.9 kVA by NYC EC 110.2(C) (main, fire-alarm switch, PV and inverter ratings), under the 1,000 kVA DOB plan-review trigger |
| Available fault current | 200 kA at the service (Con Edison EO-2080 network design value), 153.6 kA at the main switchboard by point-to-point |
| Distribution | 38 panels and switchboards: main switchboard MSB, residential and commercial meter centers, house distribution switchboard HDP, house panels LP-H, MP-H and RP-H, 21 dwelling-unit panels, 7 tenant panels, EV panel, emergency lighting inverter ELI-1 and its panel LP-EM |
| Dwelling units | 21 units, all electric (LL154), NEC 220.84 optional method |
| EV charging | 4 Level 2 stations and 12 EV-capable spaces, 80 % of the 20 garage spaces (Local Law 55), on panel EVP sized on its heaviest line at 125 % (625.42): 413 A on a 450 A main |
| Emergency | central lighting inverter (UL 924, 6 kVA, 90 min) feeding its own fusible panel, selectively coordinated (700.32): corridors, stairs, lobby, the garage route to the exits, the electrical and inverter rooms, retail aisles, the café and mezzanine dining with the stair between them, and all 15 exterior exit doors; the 13 egress spaces checked point by point on emergency power alone for 1 fc average, 0.1 fc minimum and 40:1 (BC 1008.3.5), and every emergency branch circuit checked for voltage drop |
| Fire alarm | addressable FACP on a service-side tap with its own grounding electrode conductor (NYC EC 760.33(A)), on the lobby 106 wall with its NAC power supply and the annunciator by the entrance; plans for every level, a riser with its NACs, loads and relays, and a sequence of operation matrix; elevator recall from smoke detection at all 14 elevator landings and the machine rooms, with heat detectors in the hoistway pits; photoelectric smoke/CO alarms listed to UL 217 8th edition and UL 2034 in the units; CO detection with amber CO strobes designed for coverage in the commercial spaces (BC 915, 1 RCNY 915-01, NFPA 720) |
| Interior lighting power | 65.2 % of the NYCECC allowance: 10,717 W, including 1,350 W of retail display track on current limiters (Eq 4-9), against 16,435 W (space-by-space plus the retail display allowance, C405.3.2.2.1); demand-response dimming for the 11,904 ft2 of office and retail (C405.2.8) |
| Renewable energy | green roof and occupied terraces cover 87 % of the roof, so NYCECC C405.15.1 exception 2 applies: 322,505 kWh of off-site renewable energy (C405.15.2), net of a voluntary 10.3 kW DC array on the upper roofs |
| Coordination | clash check in Revit against the linked structure, HVAC and plumbing: 97 hard clashes in the first run and 0 in the last; the layout scripts keep every luminaire, ceiling device and high box clear of the linked ducts, pipes and framing before the model is built, and 12 coordination moves found by a search in the model remain; NEC 110.26 working space clear at all 7 items in P05, the fire alarm switch included; dedicated space clear at 36 of 38 panels, with a duct tee above U-309 and U-410; 11 RFIs to the other trades in COORD-01, 10 open and RFI-02 closed |

## Revit model in numbers

| Item | Count |
|---|---|
| Elements placed by script | 1,429 (568 luminaires, 251 devices and equipment connections, 79 lighting controls, 104 fire alarm devices, 38 panels, 389 schedule-only loads) |
| Power circuits | 599 and 1 spare, on 38 Revit panel schedules |
| Luminaire types | 13 in one parametric family: 12 lighting types, each with its own LM-63 photometric file, plus exit sign X |
| Sheets | 27 (E-001 to E-701), exported to one PDF; E-401 and E-501 also to DWG |
| Scripts | 25 Revit API scripts (Python 3 in Dynamo) and 24 calculation modules |

## Contents

| Folder | What is in it |
|---|---|
| `drawings/` | PDF set E-001 to E-701, exported from Revit |
| `cad/` | DWG exports of E-401 (electrical room) and E-501 (one-line) |
| `calcs/` | CALC-01 workbook (xlsx with live formulas, and PDF), time-current overlay, Python calculation modules |
| `lighting/` | LTG-01 lighting report, illuminance figures, LM-63 photometric files written for this study |
| `coordination/` | COORD-01 interference and NEC 110.26 report with its issue log |
| `specs/` | SPEC-01 basis of design and sections 26 05 19, 26 24 16, 26 51 00 |
| `qa/` | QA-01 checklist, submittal review and mock RFI; the model-against-CALC-01 panel check; the final sheet review and its status |
| `revit/` | RVT-01 model notes, the families, the shared parameter file, the Revit API build scripts and the VM-side runner |
| `data/` | room, level and equipment data exported from the sample models, and the design outputs |
| `docs/` | audit log, research notes, screenshots |

## Substitutions from the proposal

- **AutoCAD MEP for E-401 and E-501**: drawn in Revit instead and exported to DWG.
- **DIALux evo**: replaced by a point-by-point calculation from LM-63 files (see LTG-01, Method).
- **COMcheck**: replaced by the manual space-by-space calculation in LTG-01 and CALC-01.
- **Navisworks**: the interference check runs inside Revit against the linked models (COORD-01).

## How it was built

1. Room, level and equipment data were exported from the four Snowdon Towers sample models.
2. Python modules in `calcs/` size everything: Article 220 loads, the service, feeders and branch circuits, fault
   current, voltage drop, lighting layouts and illuminance, fire alarm and power devices, and the position of every
   tag and label on the plan views (`annotate.py`). They write JSON in `data/`, the CALC-01 workbook and the reports.
3. Scripts in `revit/py` build the Revit model from that JSON: families and shared parameters, element placement,
   circuits and panel schedules, views, drafting views, sheets and exports. Revit runs in a Windows 11 VM; a small
   runner started from Dynamo picks scripts up from a queue folder, so every step is driven from the Mac
   (`revit/vm/rvt.sh`).
4. The model is checked back against the linked models and the calculations: the interference and 110.26 check
   writes COORD-01 and finds the nearest clear position for anything that clashes; `calcs/nudges.py` keeps those
   moves and the layout scripts apply them before the next rebuild. The circuit export is compared with CALC-01
   (`qa/panel-check.md`).

## Rebuilding

```bash
cd calcs && python3 photometry.py && python3 lighting.py && python3 design.py && python3 devices.py && python3 panels.py && python3 place.py && python3 sheetset.py
```

```bash
cd calcs && python3 workbook.py && soffice --headless --convert-to pdf CALC-01.xlsx && python3 tcc.py && python3 ltg_report.py && python3 reports.py
```

`photometry.py` writes the LM-63 files in `lighting/ies`. `data/luminaires.json` (luminaire sizes and descriptions
for the Revit family types and the fixture schedule) is kept by hand and must match `TYPES` in `photometry.py`.
LibreOffice (`soffice`) calculates the workbook's formulas when it prints CALC-01.pdf; `workbook.py` also uses it,
when it is on the PATH, to give each formula cell a number format sized to its result.

The Revit steps are listed in `revit/RVT-01.md` (b1 to b7); `revit/vm/rebuild.sh` runs the model rebuild and the
PDF export. After `b6_coord.py` and `b6_qa.py`, pull `data/coord.json` and `data/qa_panels.json` from the VM and run
`calcs/coord_report.py` and `calcs/qa_panels.py`, then `calcs/reports.py` again so QA-01 picks up the panel check;
`calcs/nudges.py` turns new clear positions into layout moves.
The `.rvt` files are not in this repository.

## Model backup

The `.rvt` and `.rte` files are kept out of this repository. A separate backup of the final model, made after the
last build on 2026-12-13, is in the owner's Google Drive (folder "Revit Snowdon Electrical Backup", files dated
2026-12-13): `SNW-E.rvt` together with its four linked Snowdon Towers models, relinked with relative paths so the
folder opens anywhere with every link loaded (`revit/vm/backup.sh`, `revit/py/backup_relink.py`), the RVT-01
template, the PDF set and a git bundle of this repository, with a manifest of SHA-256 checksums. Before upload the
backup was opened in Revit 2027.4 from a different folder: all four links loaded from that folder and all 27 sheets
held their views and schedules (`revit/py/verify_restore.py`). The linked models are Autodesk's sample content and
stay in that private folder only.

## Lessons learned

- **The breaker may round up, the conductor may not.** An early feeder routine picked the conductor that the
  breaker protects under 240.4(B) and never compared it with the load, so a 584 A meter-center feeder landed on two
  sets of 250 kcmil (510 A). The audit caught it; the routine now checks ampacity against the load first, and the
  feeder schedule prints load amps beside conductor ampacity.
- **EV charging is a continuous load, and two-pole chargers do not balance.** The design carries 7,200 VA per space,
  above the 6,656 VA rating of a 32 A charger (220.14(A)); 7,200 VA is the 2023 NEC figure, which NYC has not adopted,
  so it stays a design allowance and not a code citation. 625.42 makes the load continuous. Sixteen two-pole circuits
  on a three-phase panel split 6/5/5 across the phase pairs at best, so the heaviest line carries 330 A, not the
  320 A a balanced calculation gives; at 125 % that is 413 A on a 450 A main. Revit filled the slots in order and
  landed 6/4/6: 360 A on the heaviest line, 450 A at 125 %, more than the feeder carries. The build script now moves
  circuits in the panel schedule until the phase pairs match the calculation, and the panel check compares them.
- **A threshold can be set by ratings, not load.** The DOB plan-review trigger (NYC EC 110.2) counts service
  capacity: the rating of every service disconnect plus other sources such as the PV and lighting inverters, 923 kVA
  here, not the 851 kVA demand. The margin is 77 kVA, and only a larger main, not more load, would cross it.
- **Display lighting is lighting power.** Only display windows behind ceiling-height partitions are exempt; sales-floor
  track counts under Equation 4-9 at the larger of its heads or 8 W per foot unless a current limiter caps it. A
  limiter on each run holds the retail track at 1,350 W, and the extra retail allowance is the lesser of that and
  Equation 4-10.
- **Check what an exception is measured against.** The first pass compared the green roof with a floor area, got
  71 % and sized a 25 kW array for 1,430 ft2 of upper roofs. NYCECC C405.15.1 exception 2 is measured against the
  roof: green roof and occupied terraces are 87 % of it, so the building complies through off-site renewable energy
  (C405.15.2) and keeps a smaller voluntary array.
- **Emergency lighting is a photometric check, not a circuit assignment.** Every garage luminaire was on the
  inverter, but nobody had checked the light along the path to the exits: 0.7 fc average on the path from electrical
  room P05 to stair S3 and 86:1, against 1 fc and 40:1. The layout routine now checks the egress path of every
  emergency space and adds luminaires until it passes (the garage went from 13 to 30).
- **Every landing is a story.** Snowdon Towers splits the street floor into three levels plus a mezzanine, and some
  units have loft stories. Checks that run per story (a smoke detector in each elevator lobby, a smoke alarm on each
  story of a unit) have to run on each of those levels, or devices land on the wrong one.
- **Revit panel schedules are not a load calculation.** They total connected load at 100 %, so the main switchboard
  schedule shows 1.30 MVA on a service sized for 851 kVA of demand. The demand calculation stays in CALC-01, and a
  note on E-601 says which number is which.
- **Linked sample models bring their annotations.** Showing the architecture "by linked view" carried the sample's
  tags, reference planes and named layout grids onto every plan. Clean background views made inside the link, plus
  annotation crop, fixed it.
- **Revit API from Python 3 (PythonNet in Dynamo) has its own rules.** Out parameters come back as tuples,
  collectors must be copied to a list before deleting, a new view needs its template cleared before its detail
  level can change, shared family parameters cannot drive view filters, and a failed script must roll back its open
  transaction or the next one cannot start.
- **Revit has no headless mode.** Starting Dynamo from a journal file and letting a Python timer poll a queue folder
  turned an interactive program into something a script on another machine can drive.

## Resume bullets

- Designed the electrical systems of a mixed-use building (21 dwelling units, retail, restaurant, office, 20-space
  garage) to the 2025 NYC Electrical Code: 2,500 A 120/208 V network service (851 kVA demand), 38 panels,
  599 circuits, 200 kA fault-current study, voltage drop under 5 %, and fuse selectivity for the emergency system
  (700.32) and the elevators (620.62).
- Built the Revit 2027 model by script with the Revit API in Python: 1,429 elements, 13 parametric luminaire types
  with IES photometry, 38 panel schedules and a 27-sheet drawing set exported to PDF and DWG.
- Calculated lighting point by point from LM-63 files and checked it against NYCECC: 65 % of the lighting power
  allowance, demand-response controls, and egress lighting checked on emergency power alone for 1 fc average,
  0.1 fc minimum and 40:1 on a UL 924 central inverter.
- Applied the NYC Building Code to fire alarm and CO detection (BC 907, 915 and 1 RCNY 915-01) and NYCECC C405.15
  to the renewable energy requirement, including the green-roof exception and the off-site procurement calculation.
- Ran an interference check against the linked structural, HVAC and plumbing models and NEC 110.26 working-space
  solids, and logged the results as an issue log with RFIs (COORD-01).

## Credit

The building model is Autodesk's Snowdon Towers sample project, used under Autodesk's terms for sample content.
The Autodesk sample files are not redistributed here; download them from Autodesk. All electrical design content in
this repository (calculations, the 12 SNW families, model content, drawings and reports) is original to the study.
The annotation tag families in the model are Autodesk's, copied from the same sample.
