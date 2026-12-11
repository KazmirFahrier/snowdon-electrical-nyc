"""SPEC-01 (basis of design + three specification sections) and QA-01, written from the design data so
the numbers agree with CALC-01 and the drawings.  Run: python3 calcs/reports.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
from photometry import TYPES  # noqa: E402

ROOT = D.ROOT
S = D.summary()
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
DEV = json.load(open(os.path.join(ROOT, "data", "devices.json")))
F = {f["name"]: f for f in S["feeders"]}
NOTE = "Portfolio study - not for construction"
os.makedirs(os.path.join(ROOT, "specs"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "qa"), exist_ok=True)


def write(path, lines):
    with open(os.path.join(ROOT, path), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote", path)


def bod():
    L = []
    w = L.append
    w("# SPEC-01 Basis of design: electrical\n")
    w(f"Snowdon Towers (Autodesk sample model), treated as if built in Brooklyn, New York. **{NOTE}.** "
      "Independent portfolio study; not professional work and not for filing.\n")
    w("## 1. Building and scope\n")
    w(f"Five-story mixed-use building over a one-level parking garage: {S['n_du']} dwelling units "
      f"({sum(u['area'] for u in S['units']):,.0f} ft2 including lofts), three office tenants "
      f"({sum(t['area'] for t in S['tenants'] if t['use'] == 'office'):,.0f} ft2), three retail tenants "
      f"({sum(t['area'] for t in S['tenants'] if t['use'] == 'retail'):,.0f} ft2), a cafe/restaurant with mezzanine "
      f"and a 20-space garage. Areas are measured from the rooms in the architectural model. Scope: service, "
      "distribution, lighting and controls, power, fire alarm design intent, emergency lighting. Out of scope: "
      "medium voltage, telecom and security design, cost, DOB filing.\n")
    w("## 2. Codes and standards\n")
    for c in ["2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments), in full effect December 21, 2025",
              "2025 NYC Energy Conservation Code (commercial chapter C4; dwelling units meet C405.3.3)",
              "2022 NYC Building Code: 406.4.10 as amended by Local Law 55 of 2024 (EV), 907 (fire alarm), "
              "1008 (means-of-egress illumination), 2702 (emergency and standby power), 3002-3003 (elevators)",
              "NFPA 72 (fire alarm layout), NFPA 110/111 by reference from BC 2702.1",
              "Local Law 154 of 2021 (all-electric new buildings under seven stories from January 1, 2024)",
              "Con Edison Specifications for Electric Installations (Blue Book), 2026 edition",
              "IES Lighting Handbook / RP-1, RP-2, RP-20 recommended illuminances"]:
        w(f"- {c}")
    w("\n## 3. Utility service\n")
    w(f"Con Edison 120/208 V, 3-phase, 4-wire network service, entering the parking-level utility room P05. "
      f"Calculated demand {S['service_va'] / 1000:.1f} kVA ({S['service_a']:.0f} A), so the service is "
      f"{S['service_ocpd']} A: main fused switch with Class L fuses, {S['service_sets']} sets of 4 x "
      f"{S['service_size']} kcmil Cu, grounding electrode conductor {S['gec']} Cu (250.66). The demand stays under "
      f"the 1,000 kVA threshold for DOB Electrical Plan Review with the EV load included (margin "
      f"{1000 - S['service_va'] / 1000:.0f} kVA); the one-line still follows DOB's content list.\n")
    w(f"Available fault current: {S['util_fault'] / 1000:.0f} kA symmetrical assumed at the service termination, the "
      "design value of Con Edison's 120/208 V network buses (EO-2080). Con Edison gives the actual value on written "
      f"request; it sets every interrupting rating, so it is stated on E-501. At the switchboard: "
      f"{S['msb_isc'] / 1000:.0f} kA.\n")
    w("Metering: one meter per dwelling unit (NYCECC C405.6) in the residential meter center MC-R, one per commercial "
      "tenant (Admin Code 28-311.2) in MC-C, CT metering for the house service in the switchboard (conductors larger "
      "than 4/0, Blue Book), and the fire-alarm meter and fused switch ahead of the main switch, marked FIRE ALARM "
      "in red (Blue Book; NEC 230.82(5)). Meters are in the cellar-level utility room, a common area (Blue Book).\n")
    w("## 4. Load summary (NEC Article 220)\n")
    w("| Part | Method | Demand kVA |\n|---|---|---:|")
    w(f"| 21 dwelling units | 220.84, connected {S['du_connected_va'] / 1000:.1f} kVA x {S['f_220_84']} | "
      f"{S['du_demand_va'] / 1000:.1f} |")
    w(f"| Retail, office, restaurant tenants | Part III, 220.44, 220.56 | {S['tenant_demand_va'] / 1000:.1f} |")
    w(f"| House, elevators, EV charging | Part III, 620.14, 430.24, 220.57 | {S['house_demand_va'] / 1000:.1f} |")
    w(f"| **Service** | | **{S['service_va'] / 1000:.1f}** |")
    w("\nThe building is all electric (LL154): heat pumps, heat-pump water heaters, induction ranges, electric dryers "
      "and an all-electric kitchen. Unit feeders are sized by 220.82 (each unit about 21 to 27 kVA, 110 to 150 A).\n")
    w("## 5. Distribution\n")
    w("| Feeder | Serves | OCPD A | Conductors | VD % (to panel) | Fault kA |\n|---|---|---:|---|---:|---:|")
    for name in ("MC-R", "MC-C", "HDP", "EVP", "LP-H", "MP-H", "RP-H", "EL-1", "EL-2", "ELI-1", "KP-101", "OP-401"):
        f = F[name]
        w(f"| {name} | {f['note']} | {f['ocpd']} | {f['sets']} x ({4 if f['neutral'] else 3}) {f['size']} + "
          f"{f['egc']} EGC, {f['conduit']} in EMT | {f['vd_total_feeder']} | {f['isc_a'] / 1000:.1f} |")
    w("\nUnit feeders run from MC-R up an electrical riser closet stacked at the east end of the corridors; their "
      "sizes are set by voltage drop (1 AWG to 3/0 Cu for 110-150 A). Voltage drop budget: service and feeders 3 %, "
      "branch circuits 2 %, within the NYCECC C405.11 limit of 5 % combined.\n")
    w("## 6. EV charging (BC 406.4.10, LL55/2024)\n")
    w(f"20 spaces: {S['ev']['evse']} Level 2 stations (20 %) and {S['ev']['capable']} EV-capable spaces (to 60 %), each "
      f"with a 40 A 2-pole 208 V circuit capacity ({S['ev']['va_each']:.0f} VA per 220.57). Panel EVP ({F['EVP']['ocpd']} "
      "A) serves all 16. No load management is assumed in the service size; an EVEMS (625.42) would allow more "
      "spaces later without a service change. EV charging is its own energy-monitoring category (C405.14).\n")
    w("## 7. Emergency power: comparison and choice\n")
    w("Required emergency loads: means-of-egress illumination and exit signs (BC 1008.3, NEC 700). The fire alarm "
      "system has its own batteries (NFPA 72). The building is not high-rise, so the elevators need no standby power "
      "(BC 3002.4.1; BC 1009.2.1 applies only to high-rise buildings), and the Group B 2702.2.20 triggers are not met "
      "(floors under 15,000 ft2).\n")
    w("| Option | For | Against |\n|---|---|---|")
    w("| Unit battery equipment (700.12(F)) | lowest first cost, no transfer room | about 70 battery units to test "
      "monthly and replace every 5-7 years; poor light quality; units in dwelling corridors are tamper-prone |")
    w("| Central lighting inverter, UL 924 (700.12(C)) | one battery system to maintain; normal luminaires used for "
      "egress; 90-minute runtime; no fuel | inverter and its transfer must be outside the service room (BC 2702.1.7.1): "
      "uses room 107; about 6 kVA |")
    w("| Generator (700.12(B)) | could also carry elevators and the booster pump | transfer switches in a 2-hour "
      "room apart from the service (BC 2702.1.7.1-2), generator room or roof enclosure, 6-hour fuel on site (BC "
      "2702.1.1) or a gas service; LL154 and air permits; far larger cost for 6 kW of required load |")
    w("\n**Chosen: central lighting inverter ELI-1 (6 kVA, 90 min) in L1 utility room 107**, fed from HDP, serving "
      "emergency panel LP-EM for all corridor, stair, lobby, garage-egress and exit-sign luminaires. Bulletin 2026-013 "
      "(UPS for the fire alarm where there is no generator) is not needed because the FACP carries its own batteries.\n")
    w("## 8. Lighting and controls\n")
    w(f"LED throughout. Interior lighting power {LT['tclp_w']} W against a space-by-space allowance of "
      f"{LT['allowance_w']:.0f} W ({LT['pct_of_allowance']} %). Controls per NYCECC C405.2: occupant sensors, time "
      "switches, daylight zones at the storefronts and office perimeters, bi-level garage and corridor luminaires, "
      "separate display controls, exterior astronomical time switch with setback. Details in LTG-01.\n")
    w("## 9. Energy monitoring (C405.14) and PV (C405.15)\n")
    w("The building is over 10,000 ft2 gross conditioned, so the house service is organized by end use: HVAC (RP-H, "
      "MP-H heaters and fans), interior lighting (LP-H, LP-EM), exterior lighting (LP-H circuits via a submeter), plug "
      "loads, service water heating (in units, metered with the units), EV charging (EVP) and building operations "
      "(elevators, pumps). Each category has a revenue-grade submeter reporting to a data acquisition server with 36 "
      "months of storage; meters and the DAS architecture appear on E-501.\n")
    pv = S["pv"]
    w(f"PV: 0.75 W/ft2 x {pv['three_largest_ft2']:,} ft2 (the three largest floors) = {pv['required_kw']} kW DC "
      f"required; {pv['modules']} x {pv['module_w']} W modules = {pv['kwdc']} kW DC on the upper roofs, one "
      f"{pv['inverter_kw']:.0f} kW 208 V inverter ({pv['inverter_a']} A), {pv['ocpd']} A breaker in the switchboard; "
      f"main + PV breaker within 120 % of the {S['msb_bus']} A bus (705.12(B)(3)(2)). Exception 2 (more than 80 % of "
      "the roof obstructed) was checked and does not apply (green roof about 71 %).\n")
    w("## 10. Fire alarm (design intent)\n")
    w("NYC BC 907.2.9 (Group R-2, more than 16 units and units three or more stories up) governs: a fire alarm "
      "system without notification appliances reporting to a central station, smoke detectors in electrical, "
      "mechanical and telephone rooms, elevator machine rooms and elevator lobbies, plus waterflow and tamper "
      "supervision. No manual boxes in R-2 public areas (907.2 exception 2). The B, M and A-2 portions stay below their "
      "907.2 triggers. Units have interconnected combination smoke/CO alarms (907.2.11, 908.7) on unit circuits. "
      "FACP and annunciator at the residential lobby. Fire-alarm power tapped ahead of the main.\n")
    w("## 11. Grounding\n")
    w(f"Grounding electrode system per 250.50: concrete-encased electrode (footing rebar), metal underground water "
      f"pipe within 5 ft of entry, building steel; GEC {S['gec']} Cu to the service neutral bar; bonding jumpers to "
      "water, sprinkler and gas-free building steel (250.104); separately derived systems: none. Details on E-701.\n")
    w("## 12. Comparison with Autodesk's electrical model\n")
    w("Autodesk's Snowdon Towers electrical model (a Pennsylvania-site software sample) shows two meter mains (1200 A "
      "and 1600 A), meter banks and 37 panelboards, with 31 tankless 3.6 kVA water heaters and HRU connections at "
      "7.2 kVA. This design differs: one 2500 A service sized by Article 220 with all-electric heating and EV loads, "
      "heat-pump water heaters, realistic HRU (ERV) loads of about 0.25 kVA, and NYC-specific metering and fire-alarm "
      "taps.\n")
    write("specs/SPEC-01-basis-of-design.md", L)


def sections():
    s1 = [
        "# Section 26 05 19 - Low-voltage electrical power conductors and cables\n",
        f"**{NOTE}.** Short-form section for the Snowdon Towers portfolio study.\n",
        "## Part 1 General\n",
        "1.1 Summary: building wire and cable rated 600 V and less for feeders and branch circuits.",
        "1.2 References: NFPA 70-2020 as amended (2025 NYC Electrical Code); UL 83 (thermoplastic wire), UL 44; "
        "NECA 1.",
        "1.3 Submittals: product data for each conductor type; field test reports (insulation resistance) for "
        "feeders 100 A and larger.\n",
        "## Part 2 Products\n",
        "2.1 Conductors: copper only, Class B stranded for 8 AWG and larger, solid or stranded for 10 AWG and smaller.",
        "2.2 Insulation: THHN/THWN-2, 90 C dry/wet, ampacity used at the 75 C column (110.14(C)).",
        "2.3 Minimum size: 12 AWG for power branch circuits; 14 AWG permitted for 15 A lighting circuits in dwelling "
        "units; 10 AWG for 20 A, 120 V home runs longer than 75 ft (voltage drop).",
        "2.4 Color coding (208Y/120 V): black, red, blue phases; white neutral; green equipment grounding conductor.",
        "2.5 Cable types not permitted: Type NM (NYC amendment), Type MC only for final connections to luminaires "
        "and devices in accessible ceilings, 6 ft maximum.\n",
        "## Part 3 Execution\n",
        "3.1 Raceways: EMT above grade; rigid PVC Schedule 40 encased in concrete below slab; LFMC for final "
        "connections to motors and vibrating equipment.",
        "3.2 Conductor sizes on the drawings are the minimum; sizes increased for voltage drop keep the equipment "
        "grounding conductor increased in proportion (250.122(B)).",
        "3.3 Parallel conductors (1/0 and larger) of equal length, same material and insulation, same raceway "
        "arrangement (310.10(G)).",
        "3.4 Field quality control: 1000 V megger test of each feeder, minimum 100 megohm; record results.",
    ]
    write("specs/26-05-19-conductors.md", s1)
    s2 = [
        "# Section 26 24 16 - Panelboards\n",
        f"**{NOTE}.**\n",
        "## Part 1 General\n",
        "1.1 Summary: lighting and appliance panelboards and power distribution panelboards, 208Y/120 V.",
        "1.2 References: UL 67, NEMA PB 1, NFPA 70 Article 408.",
        "1.3 Submittals: product data with bus rating, short-circuit rating, breaker types and trip curves; "
        "schedules matching E-601; series ratings are not accepted (fully rated equipment).\n",
        "## Part 2 Products\n",
        "2.1 Dwelling-unit panels (U-xxx): 120/208 V single-phase 3-wire, copper bus 125 A (150 A for U-405), main "
        "breaker, 30 circuits minimum, plug-on combination AFCI and dual-function breakers, short-circuit rating "
        "10 kA minimum (fault current at the unit panels 5 to 7 kA, CALC-01).",
        "2.2 Tenant and house panels: 208Y/120 V 3-phase 4-wire, copper bus, bolt-on breakers, main breaker or main "
        "lugs as scheduled, short-circuit rating at or above the value on E-501 (10, 14 or 22 kA).",
        "2.3 EV panel EVP: 400 A bus, 42 kA rating (fault 31.5 kA), 40 A 2-pole breakers for 16 spaces.",
        "2.4 House distribution panel HDP: fusible, Class J and L fuses, 200 kA, 1200 A bus.",
        "2.5 Enclosures: NEMA 1 indoors; NEMA 3R in the garage where exposed to washdown.",
        "2.6 Directory: typed, identifying each circuit's load and location; source and available fault current "
        "labelled (110.24, 408.4).\n",
        "## Part 3 Execution\n",
        "3.1 Install with working space per 110.26 (36 in. at 208 V, condition 1; width 30 in. or the equipment "
        "width; headroom 6.5 ft) and dedicated equipment space above.",
        "3.2 Mount tops of operating handles no more than 6 ft 7 in. above the floor (240.24(A)).",
        "3.3 Balance phase loads within 10 %. Torque terminations to the manufacturer's values and record them.",
        "3.4 Arc-flash warning labels per 110.16.",
    ]
    write("specs/26-24-16-panelboards.md", s2)
    s3 = ["# Section 26 51 00 - Interior lighting\n", f"**{NOTE}.**\n", "## Part 1 General\n",
          "1.1 Summary: LED luminaires, drivers, emergency lighting on the central inverter, lighting controls.",
          "1.2 References: UL 1598, UL 8750, UL 924, IES LM-79/LM-80/TM-21, 2025 NYCECC C405.",
          "1.3 Submittals: product data, LM-79 report and LM-63 photometric file for each type; the lighting "
          "calculations of LTG-01 re-run with the submitted files; control sequences.\n",
          "## Part 2 Products\n",
          "2.1 Luminaire types (performance basis; equal products with equal or better efficacy accepted):\n",
          "| Type | Description | Min. lumens | Max. watts | CCT |", "|---|---|---:|---:|---:|"]
    for k, t in TYPES.items():
        s3.append(f"| {k} | {t['desc']} | {t['lm']} | {t['w']} | {t['cct'] or '-'} |")
    s3 += ["\n2.2 LED: L80 at 60,000 h minimum (TM-21), CRI 80 minimum (90 for retail accent type E), 5-year warranty.",
           "2.3 Drivers: 0-10 V dimming to 10 %, THD under 20 %, power factor 0.9 minimum.",
           "2.4 Dwelling-unit luminaires: high efficacy (45 lm/W luminaire minimum, C405.3.3).",
           "2.5 Emergency: corridor, stair, lobby and garage-egress luminaires on the central inverter through "
           "UL 924 relays; exit signs edge-lit LED, 2 W.\n",
           "## Part 3 Execution\n",
           "3.1 Support luminaires independently of the ceiling grid (410.36(B)); pendants on aircraft cable.",
           "3.2 Aim and lock retail accent heads after the merchandise is in place.",
           "3.3 Functional testing per C408.2.3 using the LTG-01 checklist; report to the owner within 90 days of "
           "the certificate of occupancy."]
    write("specs/26-51-00-interior-lighting.md", s3)


def qa():
    L = []
    w = L.append
    w("# QA-01 QA/QC and construction-phase sample\n")
    w(f"**{NOTE}.** The submittal and RFI below are exercises written for this study; no real manufacturer "
      "document or contractor question is reproduced.\n")
    w("## 1. Issue checklist (applied before issue)\n")
    items = [
        "Every sheet carries the title block, sheet number, date and the note \"Portfolio study - not for construction\".",
        "Design criteria on E-001 match SPEC-01 (codes, service, fault current, EV counts).",
        "Panel schedules (E-601) total to the loads in CALC-01; every circuit on the plans appears in a schedule.",
        "Feeder sizes, breakers and fault-current ratings agree between E-501, E-601 and CALC-01.",
        "Voltage drop: service + feeder + branch 5 % or less (C405.11).",
        "Working clearances drawn on E-401 per 110.26; egress from the room (two exits at 1200 A and over, "
        "110.26(C)(3)); no foreign piping above the switchboard (110.26(E)).",
        "Interior LPD below the space-by-space allowance; dwelling-unit efficacy; controls per C405.2.",
        "Egress lighting on the emergency source with 1 fc average / 0.1 fc minimum.",
        "Fire alarm devices per BC 907.2.9 in every required room; smoke/CO alarms in every unit.",
        "EV: 4 stations and 12 EV-capable spaces with circuits on EVP.",
        "Interference check run against the linked HVAC, plumbing and structural models; issue log closed (COORD-01).",
        "Spelling, units, abbreviations; symbols match the legend.",
    ]
    for i in items:
        w(f"- [x] {i}")
    w("\n## 2. Submittal review: panelboard product data against Section 26 24 16\n")
    w("Item reviewed: an illustrative product data sheet for a 125 A, 120/240 V single-phase 3-wire main-breaker load "
      "center offered for the dwelling-unit panels (generic manufacturer data, not a specific product).\n")
    w("| Spec requirement (26 24 16) | Submitted | Action |\n|---|---|---|")
    rows = [
        ("2.1 120/208 V single-phase 3-wire (two phases of a wye)", "120/240 V single-phase 3-wire, also listed for "
         "120/208 V 3-wire use", "Accept: listing covers 208 V; confirm on the label"),
        ("2.1 copper bus 125 A", "aluminum bus 125 A", "Revise and resubmit: copper bus specified"),
        ("2.1 main breaker", "main breaker 125 A", "Accept"),
        ("2.1 30 circuits minimum", "24 spaces / 48 circuits with tandems", "Revise: tandems not allowed for AFCI/GFCI "
         "breakers; provide 30 full-size spaces"),
        ("2.1 short-circuit rating 10 kA minimum", "22 kA fully rated", "Accept (fault at the unit panels 5-7 kA)"),
        ("2.1 combination AFCI and dual-function breakers", "plug-on CAFCI and DF breakers available", "Accept"),
        ("2.6 directory and 110.24 fault label", "directory card; label by installer", "Note: installer to field-mark "
         "the available fault current and date"),
    ]
    for a, b, c in rows:
        w(f"| {a} | {b} | {c} |")
    w("\n**Result: Revise and resubmit** (bus material and space count).\n")
    w("## 3. Mock RFI and answer\n")
    w("**RFI-001 (contractor):** The unit feeder for U-504 is shown as 2/0 Cu for a 110 A breaker. 1 AWG would carry "
      "110 A at 75 C. Can we use 1 AWG to save cost?\n")
    u = F["U-504"]
    import nec
    ze = lambda z: nec.R_STEEL[z] * 0.9 + nec.X_STEEL[z] * (1 - 0.81) ** 0.5
    vd1 = u["vd_pct"] * ze("1") / ze(u["size"])
    up = u["vd_total_feeder"] - u["vd_pct"]
    w(f"**Answer (engineer):** No. The 2/0 size is set by voltage drop, not ampacity. The feeder is {u['length']} ft "
      f"long from the meter center; at the 220.82 demand of {u['amps']:.0f} A, 1 AWG gives about "
      f"{vd1:.1f} % drop, which with the {up:.1f} % upstream and the 2 % branch budget is {vd1 + up + 2:.1f} %, over "
      "the 5 % NYCECC C405.11 limit. Keep 2/0 Cu with the equipment grounding conductor increased in proportion "
      "(250.122(B)), as shown on E-501 and in CALC-01, Feeders sheet.\n")
    write("qa/QA-01.md", L)


if __name__ == "__main__":
    bod()
    sections()
    qa()
