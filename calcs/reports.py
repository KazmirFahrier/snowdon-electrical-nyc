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
PAN = {p["name"]: p for p in json.load(open(os.path.join(ROOT, "data", "panels.json")))["panels"]}
UF = [F[u["panel"]] for u in S["units"]]
MBJ = -(-0.125 * S["service_sets"] * int(S["service_size"]) // 50) * 50          # Table 250.102(C)(1) note 1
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
      f"{S['service_ocpd']} A: main fused bolted-pressure switch with Class L fuses and shunt trip, {S['service_sets']} "
      f"sets of 4 x {S['service_size']} kcmil Cu, grounding electrode conductor {S['gec']} Cu (250.66), main bonding "
      f"jumper {MBJ:.0f} kcmil Cu (250.28(D)(1)). Arc energy reduction for fuses rated 1200 A and more (240.67): an "
      "active arc-flash mitigation system (240.67(B)(3)) set below the available arcing current trips the shunt-trip "
      "switch; the switchboard submittal documents the fuse location, arcing current and setting (240.67(A)), and the "
      "system is performance tested at installation (240.67(C)). The demand stays under "
      f"the 1,000 kVA threshold for DOB Electrical Plan Review with the EV load included (margin "
      f"{1000 - S['service_va'] / 1000:.0f} kVA); the one-line still follows DOB's content list.\n")
    w(f"Available fault current: {S['util_fault'] / 1000:.0f} kA symmetrical assumed at the service termination, the "
      "design value of Con Edison's 120/208 V network buses (EO-2080). Con Edison gives the actual value on written "
      f"request; it sets every interrupting rating, so it is stated on E-501. At the switchboard: "
      f"{S['msb_isc'] / 1000:.0f} kA.\n")
    w("Metering: one meter per dwelling unit (NYCECC C405.6) in the residential meter center MC-R, one per commercial "
      "tenant (Admin Code 28-311.2) in MC-C, CT metering for the house service in the switchboard (conductors larger "
      "than 4/0, Blue Book), and the fire-alarm meter and fused switch ahead of the main switch, marked FIRE ALARM "
      "in red (Blue Book; NEC 230.82(5)). That 30 A switch has Class J fuses rated 200 kA and is service equipment: "
      "the neutral is brought to it, it has its own main bonding jumper (250.24(B), (C)) and a #8 Cu GEC tap to the "
      "MSB grounding electrode conductor (250.64(D)(1)). Meters are in the cellar-level utility room, a common area "
      "(Blue Book).\n")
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
    import nec
    sz = sorted({f["size"] for f in UF}, key=nec.SIZES.index)
    w(f"\nUnit feeders run from MC-R up an electrical riser closet stacked at the east end of the corridors; their "
      f"sizes are set by voltage drop ({sz[0]} to {sz[-1]} AWG Cu for {min(f['ocpd'] for f in UF)}-"
      f"{max(f['ocpd'] for f in UF)} A). Voltage drop budget: service and feeders 3 %, branch circuits 2 %, within the "
      "NYCECC C405.11 limit of 5 % combined; the roof heat-pump branch circuits are checked one by one in CALC-01.\n")
    w(f"Selective coordination: the emergency system (700.32: {F['ELI-1']['ocpd']} A Class J fuses ahead of the "
      "inverter, a 30 A Class J output fuse over 15 A Class J LP-EM branch fuses) and the two elevators (620.62: "
      f"{S['elev_fuse']} A Class J time-delay fuses under the {F['HDP']['ocpd']} A Class L HDP fuses and the "
      f"{S['service_ocpd']} A Class L service fuses) use fuse ratios of 2:1 or more (CALC-01, Coordination sheet).\n")
    w("## 6. EV charging (BC 406.4.10, LL55/2024)\n")
    ev_n = S["ev"]["evse"] + S["ev"]["capable"]
    w(f"20 spaces: {S['ev']['evse']} Level 2 stations (20 %, the minimum) and {S['ev']['capable']} EV-capable spaces, "
      f"so {ev_n} of 20 spaces ({ev_n * 5} %) can charge, above the 60 % minimum. Each has a 40 A 2-pole 208 V circuit "
      f"capacity ({S['ev']['va_each']:.0f} VA per 220.57). Panel EVP serves all {ev_n}: the two-pole circuits split "
      f"{'/'.join(map(str, S['evp']['pairs']))} over A-B, B-C and C-A, so the heaviest line carries {S['evp']['line_a']:.0f} A; "
      f"at 125 % (625.42) that is {S['evp']['load_a']:.0f} A, served by a {F['EVP']['ocpd']} A main and feeder on a "
      f"{PAN['EVP']['bus_a']} A bus. No load management is assumed in the service size; an EVEMS (625.42) would allow "
      "more spaces later without a service change. EV charging is its own energy-monitoring category (C405.14).\n")
    w("## 7. Emergency power: comparison and choice\n")
    w("Required emergency loads: means-of-egress illumination and exit signs (BC 1008.3, NEC 700). The fire alarm "
      "system has its own batteries (NFPA 72). The building is not high-rise, so the elevators need no standby power "
      "(BC 3002.4.1; BC 1009.2.1 applies only to high-rise buildings), and the Group B 2702.2.20 triggers are not met "
      "(floors under 15,000 ft2).\n")
    w("| Option | For | Against |\n|---|---|---|")
    w("| Unit battery equipment (700.12(I)) | lowest first cost, no transfer room | about 70 battery units to test "
      "monthly and replace every 5-7 years; poor light quality; units in dwelling corridors are tamper-prone |")
    w("| Central lighting inverter, UL 924 (700.12(C)) | one battery system to maintain; normal luminaires used for "
      "egress; 90-minute runtime; no fuel | inverter and its transfer must be outside the service room (BC 2702.1.7.1): "
      "uses room 107; about 6 kVA |")
    w("| Generator (700.12(D)) | could also carry elevators and the booster pump | transfer switches in a 2-hour "
      "room apart from the service (BC 2702.1.7.1-2), generator room or roof enclosure, 6-hour fuel on site (BC "
      "2702.1.1) or a gas service; LL154 and air permits; far larger cost for 6 kW of required load |")
    w("\n**Chosen: central lighting inverter ELI-1 (6 kVA, 90 min) in L1 utility room 107**, fed from HDP, serving "
      "emergency panel LP-EM for the corridor, stair, lobby, garage, electrical room P05 (BC 1008.3.3), retail 108 "
      "aisle (every third luminaire, BC 1008.3.1), exterior exit landing (BC 1008.3.2) and exit-sign luminaires; "
      f"emergency load {sum(c['va'] for c in PAN['LP-EM']['circuits']) / 1000:.1f} kVA. LP-EM is fusible with 15 A "
      "Class J branch fuses under the 30 A Class J inverter output fuse (700.32). Bulletin 2026-013 "
      "(UPS for the fire alarm where there is no generator) is not needed because the FACP carries its own batteries.\n")
    w("## 8. Lighting and controls\n")
    w(f"LED throughout. Interior lighting power {LT['tclp_w']} W against a space-by-space allowance of "
      f"{LT['allowance_w']:.0f} W ({LT['pct_of_allowance']} %). Controls per NYCECC C405.2: occupant sensors, time "
      "switches, daylight zones at the storefronts and office perimeters, bi-level garage and corridor luminaires, "
      "separate display controls, exterior astronomical time switch with setback. Demand-responsive control "
      "(C405.2.8): the office and retail general lighting (Group B and M, about 11,900 ft2, over the 10,000 ft2 "
      "exception) dims to 80 % or less within 15 minutes on a Con Edison demand-response signal through the building "
      "management system. Details in LTG-01.\n")
    w("## 9. Energy monitoring (C405.14) and PV (C405.15)\n")
    w("The building is over 10,000 ft2 gross conditioned, so the house service is organized by end use: HVAC (RP-H, "
      "MP-H heaters and fans), interior lighting (LP-H, LP-EM), exterior lighting (LP-H circuits via a submeter), plug "
      "loads, service water heating (in units, metered with the units), EV charging (EVP) and building operations "
      "(elevators, pumps). Each category has a revenue-grade submeter reporting to a data acquisition server with 36 "
      "months of storage; meters and the DAS architecture appear on E-501.\n")
    pv = S["pv"]
    w(f"Renewable energy (C405.15). Without an exception, C405.15.1 would require 0.75 W/ft2 x "
      f"{pv['flra_ft2']:,} ft2 (the three largest floors) = {pv['required_kw']} kW DC on site. The roof is "
      f"{pv['roof_green_ft2']:,.0f} ft2 of green roof at R2, {pv['roof_terrace_ft2']:,.0f} ft2 of occupied terraces at L5 "
      f"and {pv['roof_upper_ft2']:,.0f} ft2 of upper bulkhead roofs, so {pv['roof_obstructed_pct']} % is vegetated or "
      "occupied terrace. That is over 80 %, so exception 2 applies and the building complies with C405.15.2: the owner "
      "attests to off-site renewable energy procurement (power purchase agreement, community renewable energy or a "
      f"green retail tariff) of TREoff = (1.35 x 0.75 x {pv['flra_ft2']:,} - IREon) x 15 = "
      f"{pv['tre_off_kwh']:,} kWh (Equation 4-11).\n")
    w(f"Voluntary on-site PV, credited as IREon: {pv['modules']} x {pv['module_w']} W modules = {pv['kwdc']} kW DC "
      f"(about {pv['modules'] * pv['module_ft2']:,.0f} ft2 of panels on the {pv['roof_upper_ft2']:,.0f} ft2 of upper "
      f"roofs, clear of access pathways and roof equipment), about {pv['ire_on_kwh']:,} kWh a year at "
      f"{pv['yield_kwh_per_kw']:,.0f} kWh/kW (assumed yield), one "
      f"{pv['inverter_kw']:.0f} kW 208 V inverter ({pv['inverter_a']} A), {pv['ocpd']} A backfed breaker at the far end "
      f"of the house distribution switchboard HDP, on the load side of the house CT meter: 125 % of the inverter current "
      f"plus the {pv['panel_main']} A HDP supply fuses is {1.25 * pv['inverter_a'] + pv['panel_main']:,.0f} A, within "
      f"120 % of the {pv['panel_bus']} A HDP bus ({1.2 * pv['panel_bus']:,.0f} A, 705.12(B)(3)(2)). Con Edison "
      "interconnection under its SIR process; rapid shutdown per 690.12.\n")
    w("## 10. Fire alarm (design intent)\n")
    w("NYC BC 907.2.9 (Group R-2, more than 16 units and units three or more stories up) governs: a fire alarm "
      "system without notification appliances reporting to a central station, smoke detectors in electrical, "
      "mechanical and telephone rooms, elevator machine rooms and elevator lobbies, plus waterflow and tamper "
      "supervision. No manual boxes in R-2 public areas (907.2 exception 2). The B, M and A-2 portions stay below their "
      "907.2 triggers. Elevator-lobby detectors are at all 14 landings, each on its own level. Units have "
      "interconnected combination smoke/CO alarms (907.2.11, 915) on unit circuits, one on each story of the two-story "
      "units (204, 405, 406) and at least 6 ft from cooktops (907.2.11.3). Because the building has a fire alarm "
      "system and A-2, B and M occupancies, CO detectors with sounder bases monitored at the FACP are installed in the "
      "A-2 and M spaces over the enclosed garage (101, 102, 105, 108, 109), each with an amber visual appliance within "
      "10 ft marked CARBON MONOXIDE (BC 915.1.2, 1 RCNY 915-01). FACP and annunciator at the residential lobby. "
      "Fire-alarm power tapped ahead of the main.\n")
    w("## 11. Grounding\n")
    w(f"Grounding electrode system per 250.50: concrete-encased electrode (footing rebar, 250.52(A)(3)) and metal "
      f"underground water pipe within 5 ft of entry (250.52(A)(1)); GEC {S['gec']} Cu to the service neutral bar. "
      "Structural steel is bonded (250.104(C)), not used as an electrode: 250.52(A)(2) covers only steel in direct "
      f"contact with the earth for 10 ft or more. Main bonding jumpers: {MBJ:.0f} kcmil Cu in the MSB and one in the "
      "fire-alarm service disconnect; no neutral-to-ground bond downstream of the service. Bonding jumpers to the "
      "water and sprinkler piping (250.104). Separately derived systems: none. Details on E-701.\n")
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
        f"2.1 Dwelling-unit panels (U-xxx): 120/208 V single-phase 3-wire, copper bus 125 A "
        f"({PAN['U-405']['bus_a']} A bus for U-405), main breaker {min(f['ocpd'] for f in UF)}-{max(f['ocpd'] for f in UF)} A "
        "as scheduled, 30 circuits minimum, plug-on combination AFCI and dual-function breakers, 2-pole 30 A GFCI "
        "breaker for the dryer (210.8(A)(10)), short-circuit rating 10 kA minimum (fault current at the unit panels "
        f"{min(f['isc_a'] for f in UF) / 1000:.1f} to {max(f['isc_a'] for f in UF) / 1000:.1f} kA, CALC-01). Unit feeder "
        f"breakers in MC-R are fully rated {PAN['MC-R']['aic_ka']} kA as part of the meter-center assembly.",
        "2.2 Tenant and house panels: 208Y/120 V 3-phase 4-wire, copper bus, bolt-on breakers, main breaker or main "
        "lugs as scheduled, short-circuit rating at or above the value on E-501 (10, 14 or 22 kA).",
        f"2.3 EV panel EVP: {PAN['EVP']['bus_a']} A bus, {F['EVP']['ocpd']} A main, {PAN['EVP']['aic_ka']} kA rating "
        f"(fault {F['EVP']['isc_a'] / 1000:.1f} kA), 40 A 2-pole breakers for {S['ev']['evse'] + S['ev']['capable']} "
        f"spaces, split {'/'.join(map(str, S['evp']['pairs']))} over A-B, B-C and C-A.",
        f"2.4 House distribution switchboard HDP: fusible, Class J and L fuses, {PAN['HDP']['aic_ka']} kA, "
        f"{PAN['HDP']['bus_a']} A bus; {S['elev_fuse']} A Class J time-delay fuses for the elevator feeders (620.62); "
        f"PV backfed breaker at the far end of the bus (705.12(B)(3)(2)).",
        "2.4.1 Emergency panel LP-EM: fusible, 15 A Class J branch fuses, fed through the 30 A Class J output fuse of "
        "the central inverter ELI-1; selective coordination per 700.32 at a 2:1 fuse ratio.",
        f"2.4.2 Service switchboard MSB (reference; full Section 26 24 13 not part of this study): {S['msb_bus']} A "
        f"bus, 200 kA fully rated, {S['service_ocpd']} A fused bolted-pressure main switch with Class L fuses and shunt "
        "trip, active arc-flash mitigation relay set below the available arcing current (240.67(B)(3)), documented "
        f"(240.67(A)) and performance tested at installation (240.67(C)); main bonding jumper {MBJ:.0f} kcmil Cu.",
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
           "2.5 Emergency: corridor, stair, lobby, garage and electrical room P05 luminaires, every third luminaire in "
           "retail 108 and the exterior exit-landing sconces on the central inverter through UL 924 relays; exit signs "
           "edge-lit LED, 2 W.",
           "2.6 Demand response (NYCECC C405.2.8): networked lighting controls in the offices and retail accept a "
           "demand-response signal from the building management system and dim general lighting to 80 % or less "
           "within 15 minutes (C405.2.8.1).\n",
           "## Part 3 Execution\n",
           "3.1 Support luminaires independently of the ceiling grid (410.36(B)); pendants on aircraft cable.",
           "3.2 Aim and lock retail accent heads after the merchandise is in place.",
           "3.3 Functional testing per C408.3.1 using the LTG-01 checklist; report to the owner within 90 days of "
           "the certificate of occupancy."]
    write("specs/26-51-00-interior-lighting.md", s3)


def qa():
    L = []
    w = L.append
    w("# QA-01 QA/QC and construction-phase sample\n")
    w(f"**{NOTE}.** The submittal and RFI below are exercises written for this study; no real manufacturer "
      "document or contractor question is reproduced.\n")
    w("## 1. Issue checklist (applied before issue)\n")
    pc = os.path.join(ROOT, "qa", "panel-check.md")
    panels_ok = os.path.exists(pc) and "Panels with a difference: 0." in open(pc).read()
    items = [
        ("Every sheet carries the title block, sheet number, date and the note \"Portfolio study - not for "
         "construction\".", True),
        ("Design criteria on E-001 match SPEC-01 (codes, service, fault current, EV counts).", True),
        ("Panel schedules (E-601 to E-610) are Revit panel schedule views of the model circuits, and every CALC-01 "
         "circuit is in the model with the same load (qa/panel-check.md). Their totals are connected load; the "
         "demand calculation is in CALC-01 (note on E-601).", panels_ok),
        ("Feeder sizes, breakers and fault-current ratings agree between E-501, E-502, E-601 and CALC-01.", True),
        ("Voltage drop: service + feeder + branch 5 % or less (C405.11).", True),
        ("Working spaces drawn on E-401 per 110.26(A); 6 ft working space at the 2500 A MSB in place of a second "
         "entrance (110.26(C)(2)(b)); no foreign systems in the dedicated space (110.26(E), COORD-01). Open: the door "
         "to P05 must open out with panic hardware (110.26(C)(3)), RFI-01 to the architect.", False),
        ("Interior LPD below the space-by-space allowance; dwelling-unit efficacy; controls per C405.2.", True),
        ("Egress lighting on the emergency source with 1 fc average / 0.1 fc minimum / 40:1, checked in LTG-01 for the "
         "corridors, lobby, garage, P05 and retail 108; exterior landings at every exit door.", True),
        ("Fire alarm devices per BC 907.2.9 in every required room, elevator-lobby detectors at all 14 landings; "
         "smoke/CO alarms on every story of every unit; CO detectors per BC 915.1.2 over the garage.", True),
        ("EV: 4 stations and 12 EV-capable spaces with circuits on EVP.", True),
        ("Interference check run against the linked HVAC, plumbing and structural models; open items carried in the "
         "COORD-01 issue log.", True),
        ("Spelling, units, abbreviations; symbols match the legend.", True),
    ]
    for i, done in items:
        w(f"- [{'x' if done else ' '}] {i}")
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
        ("2.1 short-circuit rating 10 kA minimum", "22 kA fully rated",
         f"Accept (fault at the unit panels {min(f['isc_a'] for f in UF) / 1000:.1f}-"
         f"{max(f['isc_a'] for f in UF) / 1000:.1f} kA)"),
        ("2.1 combination AFCI and dual-function breakers", "plug-on CAFCI and DF breakers available", "Accept"),
        ("2.6 directory and 110.24 fault label", "directory card; label by installer", "Note: installer to field-mark "
         "the available fault current and date"),
    ]
    for a, b, c in rows:
        w(f"| {a} | {b} | {c} |")
    w("\n**Result: Revise and resubmit** (bus material and space count).\n")
    w("## 3. Mock RFI and answer\n")
    u = F["U-504"]
    w(f"**RFI-001 (contractor):** The unit feeder for U-504 is shown as {u['size']} Cu for a {u['ocpd']} A breaker. "
      f"1 AWG would carry {u['ocpd']} A at 75 C. Can we use 1 AWG to save cost?\n")
    import nec
    ze = lambda z: nec.R_STEEL[z] * 0.9 + nec.X_STEEL[z] * (1 - 0.81) ** 0.5
    vd1 = u["vd_pct"] * ze("1") / ze(u["size"])
    up = u["vd_total_feeder"] - u["vd_pct"]
    w(f"**Answer (engineer):** No. The {u['size']} size is set by voltage drop, not ampacity. The feeder is {u['length']} ft "
      f"long from the meter center; at the 220.82 demand of {u['amps']:.0f} A, 1 AWG gives about "
      f"{vd1:.1f} % drop, which with the {up:.1f} % upstream and the 2 % branch budget is {vd1 + up + 2:.1f} %, over "
      f"the 5 % NYCECC C405.11 limit. Keep {u['size']} Cu with the #{u['egc']} equipment grounding conductor, "
      "increased in proportion (250.122(B)), as shown on E-502 and in CALC-01, Feeders sheet.\n")
    write("qa/QA-01.md", L)


if __name__ == "__main__":
    bod()
    sections()
    qa()
