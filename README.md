# Snowdon Towers electrical design study (Revit, NYC codes)

**Portfolio study - not for construction.** An independent practice design, not professional engineering work and not
for filing with any authority.

The building is Autodesk's *Snowdon Towers* Revit sample, treated as if it were built in Brooklyn, New York. The
electrical design (service, distribution, lighting, power, fire alarm intent, emergency lighting) is new and is
checked against the 2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments), the 2025 NYC Energy Conservation
Code and the 2022 NYC Building Code, including Local Law 55 of 2024 for EV charging.

## Results at a glance

| Item | Result |
|---|---|
| Service | Con Edison 120/208 V 3-phase 4-wire, 2,500 A, 780 kVA demand (under the 1,000 kVA DOB plan-review trigger) |
| Dwelling units | 21 units, all electric (LL154), NEC 220.84 |
| EV charging | 4 Level 2 stations + 12 EV-capable spaces on panel EVP |
| Emergency | central lighting inverter (UL 924) for egress lighting; no elevator standby (not high-rise) |
| Interior lighting power | 52 % of the NYCECC space-by-space allowance |
| PV | 25.4 kW DC (NYCECC C405.15.1) |

## Contents

| Folder | What is in it |
|---|---|
| `drawings/` | PDF set E-001 to E-701, exported from Revit |
| `cad/` | DWG exports of E-401 (electrical room) and E-501 (one-line) |
| `calcs/` | CALC-01 workbook (xlsx with live formulas, and PDF), time-current overlay, Python calculation modules |
| `lighting/` | LTG-01 lighting report, illuminance figures, LM-63 photometric files written for this study |
| `coordination/` | COORD-01 interference report against the linked models |
| `specs/` | SPEC-01 basis of design and sections 26 05 19, 26 24 16, 26 51 00 |
| `qa/` | QA-01 checklist, submittal review and mock RFI |
| `revit/` | RVT-01 model notes, the Revit API build scripts and the VM-side Dynamo runner |
| `data/` | room, level and equipment data exported from the sample models, and the design outputs |
| `docs/` | audit log |

## Substitutions from the proposal

- **AutoCAD MEP for E-401 and E-501**: drawn in Revit instead and exported to DWG.
- **DIALux evo**: replaced by a point-by-point calculation from LM-63 files (see LTG-01, Method).
- **COMcheck**: replaced by the manual space-by-space calculation in LTG-01 and CALC-01.

## Rebuilding

`python3 calcs/design.py`, `calcs/lighting.py`, `calcs/devices.py`, `calcs/workbook.py`, `calcs/tcc.py`,
`calcs/ltg_report.py` and `calcs/reports.py` regenerate the data, workbook and reports. The Revit model is built by the
scripts in `revit/py` (b1 to b7), run inside Revit 2027 through the Dynamo runner described in RVT-01. The `.rvt`
files are not in this repository.

## Credit

The building model is Autodesk's Snowdon Towers sample project, used under Autodesk's terms for sample content.
The Autodesk sample files are not redistributed here; download them from Autodesk. All electrical design content in
this repository is original to the study.
