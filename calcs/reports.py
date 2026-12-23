"""SPEC-01 (basis of design + three specification sections) and QA-01, written from the design data so
the numbers agree with CALC-01 and the drawings.  Run: python3 calcs/reports.py
"""
import json
import math
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import nec  # noqa: E402
import sheetset as SS  # noqa: E402  shared note texts (capacity, lighting power, emergency list, monitoring)
from photometry import TYPES  # noqa: E402
import overhead as OH  # noqa: E402  the clearance of the luminaires from the linked MEP (26 51 00 3.1)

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


def hp_gfci_text():
    """The 2-pole GFCI breakers of the roof heat-pump circuits of 50 A or less (210.8(F), design.py), as SPEC-01 lists
    them after the dryer's."""
    amps = sorted({c["a"] for p in PAN.values() if p["name"].startswith("U-") for c in p["circuits"]
                   if c["desc"].endswith("(roof)") and "GFCI" in c["prot"]})
    if not amps:
        return ""
    return f" and 2-pole {'/'.join(map(str, amps))} A GFCI breakers for the roof heat pumps (210.8(F))"


def _hood_line():
    """The cook line under the kitchen hood (design.HOOD_LINE) with its breakers, from design.KITCHEN."""
    k = {t[0]: t for t in D.KITCHEN}
    return [k[t] for t in D.HOOD_LINE]


def _k_tag(word, loads=D.KITCHEN_OTHER):
    """The tag of the kitchen load (design.KITCHEN_OTHER, or the loads given) whose description has word in it."""
    return next(k[0] for k in loads if word in k[1])


def hood_text():
    """SPEC-01 4: the interlocks of the kitchen hood of cafe kitchen 102 (the E-202 note states the whole sequence)."""
    line = _hood_line()
    return (f"The cafe kitchen's cook line ({line[0][0]} to {line[-1][0]}) is under a Type I hood with a wet chemical "
            "fire-extinguishing system to NFPA 17A as modified by FC Appendix B, tested to UL 300 (NYC FC 904.3.8.1; BC "
            "904.12). Its breakers in KP-101 are shunt-trip "
            "breakers that the hood control panel trips when the system discharges, reset by hand (FC 904.3.8.3; BC "
            "904.12.2); each appliance is also fed through a contactor that closes only while the hood exhaust fan "
            f"{_k_tag('exhaust fan')} runs (MC 507.1.1, 506.5.6 item 3). The hood control panel ({D.HOOD_CP[0]}) "
            f"is on a {D.HOOD_CP[4]} A circuit of its own, not shunt-tripped: it starts the exhaust fan and the "
            f"make-up air unit {_k_tag('Make-up air')} with cooking and keeps the fan running through a discharge "
            f"(MC 506.5.6 item 1, 508.1; FC 609.5.2.1; E-202 note). The dishwasher {_k_tag('Dishwasher', D.KITCHEN)}, "
            "a ventless door-type machine at the ware-washing counter, is not under the hood: no Type II hood, "
            "provided its heat and moisture gain to the space (the approved unit's data) is included in the kitchen "
            "HVAC design (MC 507.3; HVAC RFI in COORD-01).")


def hood_fa_text():
    """SPEC-01 10: the hood's fire-extinguishing system on the building fire alarm system (devices.json MM)."""
    if not any(f["kind"] == "MM" for f in DEV["fire_alarm"]):
        return ""
    return ("The fire-extinguishing system of the cafe kitchen hood is monitored by the fire alarm system (NYC FC "
            "904.3.5; BC 904.3.5, 907.4.4): an addressable monitor module (MM) at its release cabinet in kitchen 102 "
            "on a contact of the release switch. A discharge is an alarm signal (BC 907.5 item 4) at the FACP, the "
            "annunciator and the central station, without occupant notification (907.2.9). The hood's own "
            "interlocks (section 4) do not depend on the fire alarm system. ")


def shunt_text():
    """26 24 16 2.2: the shunt-trip breakers of KP-101 for the cook line under the kitchen hood."""
    line = _hood_line()
    sizes = Counter((t[4], t[3]) for t in line)
    amps = SS.join([f"{n} x {a} A {p}-pole ({SS.join([t[0] for t in line if (t[4], t[3]) == (a, p)])})"
                    for (a, p), n in sorted(sizes.items(), reverse=True)])
    return (f"KP-101: {len(line)} shunt-trip breakers, {amps}, with 120 V shunt-trip coils, for the cook line under "
            "the kitchen hood, tripped by the hood control panel when the hood's fire-extinguishing system discharges, "
            "reset by hand (NYC FC 904.3.8.3; E-202 note).")


def gfci_422_text():
    """26 24 16 2.2: the Class A GFCI breakers of the appliances NEC 2020 422.5(A) lists (panels.py GFCI_422, the
    circuit notes); 422.5(B) also allows the GFCI in the supply circuit elsewhere or factory installed."""
    cs = [(p["name"], c) for p in PAN.values() for c in p["circuits"] if c["note"].startswith("Class A GFCI, 422.5(A)")]
    if not cs:
        return ""

    def what(c):
        tag, _, rest = c["desc"].partition(" ")
        return (f"{rest.split(',')[0].lower()} {tag}" if tag[:1] == "K" and tag[1:].isdigit()
                else c["desc"].split(" (")[0].lower())

    return (" Class A GFCI breakers (NEC 422.5(A), (B)(1)): " + SS.join(
        [f"{n}, {c['poles']}-pole {c['a']} A, {what(c)} ({c['note'].split(':')[0].split(', ')[1]})" for n, c in cs])
            + "; or, in place of the breaker, a listed Class A GFCI device in the supply circuit or one factory "
            "installed in the equipment (422.5(B)(2), (5)).")


def breaker_type_text():
    """26 24 16 2.7: the breaker types the panel schedules print after a load name (design.py BKR, panels.py bkr), the
    codes in use, in the order of design.BKR."""
    used = {c.get("bkr") for p in PAN.values() for c in p["circuits"] if c.get("bkr")}
    codes = [k for k in S["breaker_types"] if k in used]
    # the last sentence holds while every GFCI circuit without a breaker code is a receptacle circuit
    rec = [c["desc"] for p in PAN.values() for c in p["circuits"] if c.get("prot") == "GFCI" and not c.get("bkr")
           and "receptacle" not in (c["desc"] + " " + (c.get("note") or "")).lower()]
    assert not rec, f"GFCI circuits without a breaker code that are not receptacle circuits: {rec[:5]}"
    return ("2.7 Breaker types: the panel schedules (E-601 to E-610) print the breaker type in brackets after the load "
            "name where the breaker gives the protection: " + "; ".join(f"[{k}] {S['breaker_types'][k]}" for k in codes)
            + ". A breaker without a code is a standard thermal-magnetic breaker; on a circuit without a code whose "
            "loads need GFCI protection, GFCI receptacles give it.\n")


def unit_bus_text():
    """Section 26 24 16 2.1: the usual unit-panel bus and the panels scheduled with another rating."""
    bus = Counter(PAN[u["panel"]]["bus_a"] for u in S["units"])
    std = bus.most_common(1)[0][0]
    other = [f"{b} A for {SS.join(sorted(u['panel'] for u in S['units'] if PAN[u['panel']]['bus_a'] == b))}"
             for b in sorted(bus) if b != std]
    return f"copper bus {std} A" + (f" ({'; '.join(other)})" if other else "")


def mcr_entrance_text():
    """QA-01: the residential meter center under 110.26(C)(2), as the MSB is. Its bus is 1200 A or more and it is over
    6 ft wide, so with one entrance to the room it needs twice the depth of working space, 110.26(C)(2)(b), or a clear
    way out, (a). E-401 draws the 3 ft of 110.26(A). True of the plan while the text stands: the doubled space is inside
    the room, off the body of every other item in P05 and off the MSB's own 6 ft space."""
    w, dep, ws, _ = SS.EQUIP_P05["MC-R"]
    assert PAN["MC-R"]["bus_a"] >= 1200 and w > 6 and ws == 3.0, "MC-R is not under 110.26(C)(2), or is drawn deeper"

    def box(name, d0, d1):
        """The plan rectangle in front of an item of P05, from d0 to d1 ft off its back."""
        e = next(e for e in SS.PLACE["elements"] if e["cat"] == "panel" and e["params"]["panel_name"] == name)
        c, s, h = math.cos(e["rot"]), math.sin(e["rot"]), SS.EQUIP_P05[name][0] / 2
        return [(e["x"] + a * c - d * s, e["y"] + a * s + d * c) for a, d in ((-h, d0), (h, d0), (h, d1), (-h, d1))]

    room = next(r for r in json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))["rooms"]
                if r["number"] == "P05")
    twice = box("MC-R", dep, dep + 2 * ws)
    msb = SS.EQUIP_P05["MSB"]
    others = [box(n, 0, q[1]) for n, q in SS.EQUIP_P05.items() if n not in ("MC-R", "FA-SW")]
    others.append(box("MSB", msb[1], msb[1] + msb[2]))
    assert all(OH._poly_in(x, y, room["loops"][0]) for x, y in twice), "6 ft in front of MC-R is not inside P05"
    assert min(OH._poly_gap(twice, b) for b in others) > 0, "something stands in the 6 ft in front of MC-R"
    return (f"MC-R ({PAN['MC-R']['bus_a']} A bus, {w:g} ft wide) comes under 110.26(C)(2) too, and the plan is clear for "
            f"the same {2 * ws:g} ft in front of it, but E-401 draws {ws:g} ft and COORD-01 tests {ws:g} ft: both to "
            "change with the next model build.")


def submittal_rows(sub_a=125):
    """QA-01 bus and main-breaker rows for a submitted load center with a sub_a bus and main, checked panel by
    panel against the unit schedules (408.30: bus not less than the 220.82 calculated load)."""
    units = [(u["panel"], PAN[u["panel"]]["bus_a"], F[u["panel"]]) for u in S["units"]]
    big = [(p, b, f) for p, b, f in units if b > sub_a]
    mains = {}
    for p, b, f in units:
        mains.setdefault(f["ocpd"], []).append(p)
    ok = len(mains.get(sub_a, []))
    bus_act = "Revise and resubmit: copper bus specified" + "".join(
        f"; {p} needs the {b} A bus with a {f['ocpd']} A main, since its {f['amps']:.1f} A calculated load is more "
        f"than a {sub_a} A bus carries (408.30)" for p, b, f in big)
    main_act = [f"Accept only for the {ok} units scheduled at {sub_a} A"] + [
        f"furnish {a} A mains as scheduled at {SS.join(sorted(ps))} (resubmit if the product family has no {a} A main)"
        for a, ps in sorted(mains.items()) if a < sub_a] + [
        f"{a} A main at {SS.join(sorted(ps))} with the larger bus (bus row)" for a, ps in sorted(mains.items())
        if a > sub_a]
    res = (["bus material"] + [f"the {p} {b} A bus and {f['ocpd']} A main" for p, b, f in big]
           + [f"the scheduled {a} A mains" for a in sorted(mains) if a < sub_a] + ["the space count"])
    return ((f"2.1 {unit_bus_text()}", f"aluminum bus {sub_a} A", bus_act),
            (f"2.1 main breaker {min(mains)}-{max(mains)} A as scheduled", f"main breaker {sub_a} A",
             "; ".join(main_act)),
            SS.join(res))


def capacity_text():
    """DOB Electrical Plan Review (NYC EC 110.2(B)(1)) is set by capacity under 110.2(C), not by the demand."""
    c = SS.svc_capacity()
    lim = c.get("limit_kva", 1000)
    src = ", ".join(f"{s['name']} {s['kva']:.1f} kVA" for s in c["sources"])
    t = (f"DOB Electrical Plan Review (NYC EC 110.2(B)(1)) is set by the capacity of the installation, not by the "
         f"calculated demand. Under 110.2(C) the capacity is the sum of the service disconnect ratings at 208 V, the "
         f"{c['main_a']} A main ({c['main_kva']:.1f} kVA) and the {c['fa_a']} A fire-alarm switch ({c['fa_kva']:.1f} "
         f"kVA), plus the other sources at their maximum output rating ({src}): {c['total_kva']:.1f} kVA. ")
    if c["plan_review"]:
        return t + f"That is at or above {lim:,.0f} kVA, so the installation needs DOB Electrical Plan Review, and " \
                   "230.42(E) and 230.64 apply."
    a = SS.svc_trigger_a(c)
    return t + (f"That is below {lim:,.0f} kVA by {c['margin_kva']:.1f} kVA, so no DOB Electrical Plan Review is needed "
                f"and 230.42(E) and 230.64 do not apply. Only a larger service disconnect changes this: a main of about "
                f"{a:,.0f} A or more (in practice a {nec.std_ocpd_at_least(a)} A main, 240.6(A)) would reach "
                f"{lim:,.0f} kVA whatever the demand.")


def vd_text():
    """The voltage-drop limit in SPEC-01 (NYC EC 210.19(A), 215.2(A)(1); NYCECC C405.11), then only what CALC-01
    checks (feeders, roof heat-pump and LP-EM branch circuits where design.json and panels.json carry their drops)."""
    roof, em = SS.vd_branches()
    br = ["the roof heat-pump branch circuits"] * bool(roof) + ["the LP-EM branch circuits"] * bool(em)
    t = ("Voltage drop: service, feeder and branch circuit together 5 % or less (NYC EC 210.19(A), "
         "215.2(A)(1); NYCECC C405.11); the design budget is 3 % for service and feeders and 2 % for branch circuits. "
         "Checked: every feeder to its panel (E-502; CALC-01, Feeders)"
         + (f", and {SS.join(br)} (CALC-01, Branch VD)" if br else ""))
    if roof:
        top = max(roof, key=lambda r: r["total"])
        t += (f". Roof heat-pump totals {min(r['total'] for r in roof):.1f} to {top['total']:.1f} % (worst "
              f"{top['name']})")
    if em:
        t += f"; LP-EM branch drops up to {max(r['branch'] for r in em):.2f} %"
    return t + "."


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
      "and a 20-space garage. The dwelling unit areas are measured from the outside dimensions of each floor of the "
      "unit, the lofts included (NEC 220.11, 220.82(B)(1)), for the 3 VA/ft2 general lighting load; the heat pumps "
      "are sized on the conditioned area inside the walls. The tenant spaces and the garage are measured the same way "
      "(220.11) for the Table 220.12 lighting load and the 220.14(K) office receptacle load: their rooms and the rooms "
      "behind their own doors that have no room element in the model (the tenant toilet rooms, closet 101A, the room "
      "behind kitchen door 102A and the booster pump room off the garage), to the outside face of the exterior walls "
      "and the far face of the demising walls, a storefront at its glass line, each floor of a tenant on its own. "
      "Their heat pumps and receptacle allowances use the room areas inside the walls, and the lighting power "
      "allowances (NYCECC C405.3) the room areas of the architectural model. The storefronts of the three stores are "
      "show windows (NEC Article 100), at 200 VA per foot along the base (220.43(A)) with the 210.62 receptacle "
      "outlets; the cafe glazing faces its own covered dining and is not a window for the display of goods, so it is "
      "not a show window. "
      "Scope: service, distribution, lighting and controls, power, fire alarm design intent, emergency lighting. Out "
      "of scope: medium voltage, telecom and security design, cost, DOB filing.\n")
    w("## 2. Codes and standards\n")
    for c in ["2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments), in full effect December 21, 2025",
              "2025 NYC Energy Conservation Code, commercial provisions (C401.2.1; the 2025 NYC ASHRAE 90.1 path, "
              "C401.2.2, is not used; dwelling units meet C405.3.3)",
              "2022 NYC Building Code: 406.4.10 as amended by Local Law 55 of 2024 (EV), 907 (fire alarm), "
              "1008 (means-of-egress illumination), 2702 (emergency and standby power), 3002-3003 (elevators)",
              "NFPA 72 (fire alarm layout), NFPA 110/111 by reference from BC 2702.1",
              "Local Law 154 of 2021 (all-electric new buildings under seven stories from January 1, 2024)",
              "Con Edison Specifications for Electric Installations (Blue Book), 2026 edition",
              "IES Lighting Handbook / RP-1, RP-2, RP-20 recommended illuminances"]:
        w(f"- {c}")
    w("\n## 3. Utility service\n")
    w(f"Con Edison 120/208 V, 3-phase, 4-wire network service, entering the parking-level utility room P05. "
      f"Calculated demand {S['service_va'] / 1000:.1f} kVA ({S['service_a']:,.0f} A), so the service is "
      f"{S['service_ocpd']} A: main fused bolted-pressure switch with Class L fuses and shunt trip, {S['service_sets']} "
      f"sets of 4 x {S['service_size']} kcmil Cu, grounding electrode conductor {S['gec']} Cu (250.66), main bonding "
      f"jumper {MBJ:.0f} kcmil Cu (250.28(D)(1)). Arc energy reduction for fuses rated 1200 A and more (240.67): an "
      "active arc-flash mitigation system (240.67(B)(3)) set below the available arcing current trips the shunt-trip "
      "switch; the switchboard submittal documents the fuse location, arcing current and setting (240.67(A)), and the "
      f"system is performance tested at installation (240.67(C)). {capacity_text()} The one-line follows DOB's content "
      "list either way.\n")
    w("Fire pump: none is included. The sprinkler hydraulics are outside this study; if the fire protection design needs "
      "a pump, it has its own supply under NEC Article 695 and counts in the capacity above at 125 % of its full-load "
      "current (NYC EC 110.2(C)(1)). The booster pump of the house load is for domestic water.\n")
    w(f"Available fault current: {S['util_fault'] / 1000:.0f} kA symmetrical assumed at the service termination, the "
      "design value of Con Edison's 120/208 V network buses (EO-2080). Con Edison gives the actual value on written "
      f"request; it sets every interrupting rating, so it is stated on E-501. At the switchboard: "
      f"{S['msb_isc'] / 1000:.0f} kA.\n")
    l1 = [t for t in S["tenants"] if t["level"].startswith("L1")]
    w(f"Metering: one Con Edison meter per dwelling unit in the residential meter center MC-R (NYCECC C405.6.1) and one "
      f"Con Edison meter per commercial tenant in MC-C. NYCECC C405.6.2 requires a meter or sub-meter for each covered "
      f"tenant space, with the terms as defined in Admin Code 28-311.2. No tenancy exceeds 5,000 ft2 (the largest is "
      f"{max(t['area'] for t in S['tenants']):,.0f} ft2), so only the L1 multi-tenant floor "
      f"({S['pv']['conditioned']['Level 1 Gross']:,.0f} ft2 gross, {len(l1)} tenancies) can be a covered tenant space; "
      "Admin Code 28-311.3 accepts a separate, shared or whole-floor meter there, so the dedicated tenant meters comply "
      "and go beyond the minimum. CT metering for the house service in the switchboard (conductors larger than 4/0, "
      f"Blue Book), and the fire-alarm meter and {F['FACP']['ocpd']} A fused switch ahead of the main switch (NYC EC "
      "760.41(A)(1); NEC 230.82(5)), painted red, locked on and marked FIRE ALARM CIRCUIT (NYC EC 760.41(D)(2), (E)). "
      "That switch has Class J fuses rated 200 kA and is service equipment: the neutral is brought to it, it has its "
      f"own main bonding jumper (250.24(B), (C)) and its own #{SS.FA_GEC} Cu grounding electrode conductor from its "
      "neutral terminal to the grounding electrode system, not a tap to the MSB grounding electrode conductor (NYC EC "
      "760.33(A); 250.64(D)(2)), in raceway, a ferrous raceway bonded at both ends (250.64(B), (E)). The fire-alarm "
      f"branch circuit carries a #{F['FACP']['egc']} green insulated equipment grounding conductor (NYC EC 760.33(B)). "
      "Meters are in the cellar-level utility room, a common area (Blue Book).\n")
    w("## 4. Load summary (NEC Article 220)\n")
    w("| Part | Method | Demand kVA |\n|---|---|---:|")
    w(f"| 21 dwelling units | 220.84, connected {S['du_connected_va'] / 1000:.1f} kVA x {S['f_220_84']} | "
      f"{S['du_demand_va'] / 1000:.1f} |")
    w(f"| Retail, office, restaurant tenants | Part III: Table 220.12 on the 220.11 floor areas, show windows "
      f"(220.43(A)), display track at its current-limiter ratings (220.43(B) exception), sign circuits (220.14(F), "
      f"continuous by 600.5(C)), the kitchen hood control panel circuit (continuous), 220.44, 220.56 | "
      f"{S['tenant_demand_va'] / 1000:.1f} |")
    w(f"| House, elevators, EV charging | Part III, 620.14, 430.24, 220.14(A)/220.40, 625.42 | "
      f"{S['house_demand_va'] / 1000:.1f} |")
    w(f"| **Service** | | **{S['service_va'] / 1000:.1f}** |")
    w("\nThe building is all electric (LL154): heat pumps, heat-pump water heaters, induction ranges, electric dryers "
      "and an all-electric kitchen. Unit feeders are sized by 220.82 (each unit about "
      f"{min(u['demand_va'] for u in S['units']) / 1000:.0f} to "
      f"{max(u['demand_va'] for u in S['units']) / 1000:.0f} kVA, "
      f"{min(u['feeder_ocpd'] for u in S['units'])} to {max(u['feeder_ocpd'] for u in S['units'])} A). "
      + hood_text() + "\n")
    w("## 5. Distribution\n")
    w("| Feeder | Serves | OCPD A | Conductors | VD % (to panel) | Fault kA |\n|---|---|---:|---|---:|---:|")
    for name in ("MC-R", "MC-C", "HDP", "EVP", "LP-H", "MP-H", "RP-H", "EL-1", "EL-2", "ELI-1", "KP-101", "OP-401"):
        f = F[name]
        w(f"| {name} | {f['note']} | {f['ocpd']} | {f['sets']} x ({4 if f['neutral'] else 3}) {f['size']} + "
          f"{f['egc']} EGC, {f['conduit']} in EMT | {f['vd_total_feeder']} | {f['isc_a'] / 1000:.1f} |")
    sz = sorted({f["size"] for f in UF}, key=nec.SIZES.index)
    w(f"\nUnit feeders run from MC-R in conduit up a riser at the east end of the corridors (the route that sets the "
      f"feeder lengths; it is not an electrical room and is not drawn on the plans); their sizes are set by voltage "
      f"drop ({sz[0]} to {sz[-1]} AWG Cu for {min(f['ocpd'] for f in UF)}-{max(f['ocpd'] for f in UF)} A). "
      f"{vd_text()}\n")
    w("Air-conditioner receptacle outlets: the NYC EC asks for one on its own circuit in every living room, bedroom, "
      "dining room or similar room of a dwelling unit (210.52(J), 210.11(C)(5); 1,500 VA each, 220.14(N)), except in "
      "rooms served by a central air conditioning system. None are provided: each unit has its own heat pump with an air "
      "handler, taken as the central system of that exception. To be confirmed: the mechanical design serves every such "
      "room, and DOB accepts a system for one dwelling unit as central.\n")
    w(f"Selective coordination. Emergency system (700.32): the ELI-1 input device is a non-automatic switch, so its "
      f"overcurrent device is the {F['ELI-1']['ocpd']} A Class J fuse in HDP. The pairs are the {F['HDP']['ocpd']} A "
      f"Class L HDP feeder fuses over the {F['ELI-1']['ocpd']} A Class J ELI-1 input fuse, the {F['ELI-1']['ocpd']} A "
      f"Class J input fuse (normal operation) over the {SS.EM_BR} A Class J LP-EM branch fuses, and the {SS.ELI_OUT} A "
      f"Class J ELI-1 output fuse over the {SS.EM_BR} A Class J LP-EM branch fuses. Elevators, two driving-machine "
      f"disconnects on one source (620.62): {S['elev_fuse']} A Class J time-delay fuses under the {F['HDP']['ocpd']} A "
      f"Class L HDP fuses and the {S['service_ocpd']} A Class L service fuses. Service device of 1200 A or more over the "
      f"next device downstream, at 0.1 s and above (NYC EC 230.96): the {S['service_ocpd']} A Class L service fuses over "
      f"the {F['HDP']['ocpd']} A HDP, {F['MC-R']['ocpd']} A MC-R and {F['MC-C']['ocpd']} A MC-C Class L fuses. All "
      "pairs use fuse ratios of 2:1 or more "
      "(CALC-01, Coordination sheet).\n")
    w("## 6. EV charging (BC 406.4.10, LL55/2024)\n")
    ev_n = S["ev"]["evse"] + S["ev"]["capable"]
    ev_bkr = max(c["a"] for c in PAN["EVP"]["circuits"] if c["kind"] == "ev")
    ev_a = ev_bkr / 1.25                                  # largest continuous EVSE a breaker of that size supplies
    w(f"20 spaces: {S['ev']['evse']} Level 2 stations (20 %, the minimum) and {S['ev']['capable']} EV-capable spaces, "
      f"so {ev_n} of 20 spaces ({ev_n * 5} %) can charge, above the 60 % minimum. Each has a {ev_bkr} A 2-pole 208 V "
      f"circuit. The load calculation carries {S['ev']['va_each']:,.0f} VA per space, a design allowance above the "
      f"220.14(A) rating of the largest EVSE a {ev_bkr} A circuit can supply ({ev_a:.0f} A x 208 V = "
      f"{ev_a * 208:,.0f} VA), brought into the feeder and service calculation by 220.40 and treated as continuous at "
      f"125 % (625.41, 625.42). {S['ev']['va_each']:,.0f} VA is the EVSE minimum of the 2023 NEC, which the NYC EC "
      f"(NFPA 70-2020) has not adopted. Panel EVP serves all {ev_n}: the two-pole circuits split "
      f"{'/'.join(map(str, S['evp']['pairs']))} over A-B, B-C and C-A, so the heaviest line carries {S['evp']['line_a']:.0f} A; "
      f"at 125 % (625.42) that is {S['evp']['load_a']:.0f} A, served by a {F['EVP']['ocpd']} A main and feeder on a "
      f"{PAN['EVP']['bus_a']} A bus. No load management is assumed in the service size; an EVEMS (625.42) would allow "
      "more spaces later without a service change. EV charging is its own energy-monitoring category (C405.14).\n")
    w("## 7. Emergency power: comparison and choice\n")
    w("Required emergency loads: means-of-egress illumination and exit signs (BC 1008.3, NEC 700). The fire alarm "
      "system has its own batteries: the FACP and its NAC power supply (NPS) carry 24 hours of supervisory "
      "load followed by 15 minutes at full load, including the CO sounder bases, the amber CO visual appliances and "
      "the FDC waterflow bell (NYC EC 760.41(C)(2); 760.121(B)). The building is not high-rise, so the elevators need "
      "no standby power "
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
      "2702.1.1) or a gas service; air permits; far larger cost for 6 kW of required load (emergency and standby "
      "generators are excepted from LL154, Admin Code 28-506.1) |")
    w(f"\n**Chosen: central lighting inverter ELI-1 (6 kVA, 90 min) in L1 utility room 107**, fed from HDP through a "
      f"non-automatic input switch ({F['ELI-1']['ocpd']} A Class J fuse in HDP), serving emergency panel LP-EM. LP-EM "
      f"feeds the egress lighting for {SS.em_text()}; and the {SS.exit_text()} (BC 1013.1, 1013.5). Emergency load "
      f"{sum(c['va'] for c in PAN['LP-EM']['circuits']) / 1000:.1f} kVA. LP-EM is fusible with {SS.EM_BR} A Class J "
      f"branch fuses under the {SS.ELI_OUT} A Class J inverter output fuse (700.32). Bulletin 2026-013 "
      "(UPS for the fire alarm where there is no generator) is not needed because the FACP carries its own batteries.\n")
    w("## 8. Lighting and controls\n")
    p = SS.ltg_power()
    trk = ("the sum of the permanent current limiters, one on each track run (Equation 4-9 item 2)" if p["limiters"]
           else "taken at the specified head wattage (Equation 4-9)")
    w(f"LED throughout. Lighting follows the 2025 NYCECC commercial provisions (C401.2.1); the 2025 NYC ASHRAE 90.1 "
      f"path (C401.2.2) is not used. General lighting {p['general_w']:,.0f} W is {p['pct_general']:.1f} % of the "
      f"{p['allowance_w']:,.0f} W space-by-space allowance (C405.3.2.2). Retail display track (type E heads): TRK "
      f"{p['trk_w']:,.0f} W, {trk}; the additional retail display allowance is the lesser of TRK and Equation 4-10 "
      f"({p['eq410_w']:,.0f} W), so {p['extra_used_w']:,.0f} W (C405.3.2.2.1). Total interior lighting power "
      f"{p['tclp_w']:,.0f} W against {p['allowance_total_w']:,.0f} W ({p['pct_of_allowance']:.1f} %). "
      "Controls per NYCECC C405.2: occupant sensors, time "
      f"switches, {daylight_text()}, bi-level control ({integral_text()}; the corridors' room controllers), manual "
      "switches in the electrical rooms (NEC 110.26(D)), "
      "separate display controls, exterior astronomical time switch with setback. Demand-responsive control "
      "(C405.2.8): the office and retail general lighting (Group B and M, about 11,900 ft2, over the 10,000 ft2 "
      "exception) dims to 80 % or less within 15 minutes on a Con Edison demand-response signal through the building "
      "management system. Details in LTG-01.\n")
    w("## 9. Energy monitoring (C405.14) and PV (C405.15)\n")
    w(f"The building is over 10,000 ft2 gross conditioned, so C405.14 applies. {SS.monitoring_text()} Meters, CTs and "
      "the DAS appear on E-501 (note 6).\n")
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
    # elevator recall detectors (devices.json): a lobby smoke detector, or a heat detector where the landing is open to
    # the outdoors (E-301 note 3)
    land = [f for f in DEV["fire_alarm"] if f.get("outdoors") or "elevator lobby" in f["note"]]
    hd_out = [f for f in land if f.get("outdoors")]
    recall = (f"Each of the {len(land)} elevator landings has a recall detector on its own level: a smoke detector in "
              "the elevator lobby" + (
                  f" at {len(land) - len(hd_out)}, and at the {len(hd_out)} landings that open onto "
                  + SS.join(sorted({f"{D.ROOMS[f['outdoors']]['name'].lower()} {f['outdoors']}" for f in hd_out}))
                  + ", outdoors, where smoke detectors are not suitable (NFPA 72 17.7.1.8), a weatherproof 194 F heat "
                  "detector on the hoistway wall above the door (ASME A17.1 2.27.3.2.1; NFPA 72 21.3.9, 17.6.2.1)"
                  if hd_out else "") + ". Recall levels, as the Fire Department approves: "
              + "; ".join(f"elevator {e}, designated {SS.fa_levels_text([d]).lower()}, alternate "
                          f"{SS.fa_levels_text([a]).lower().replace('(m1)', '(M1)')}"
                          for e, (d, a) in sorted(SS.RECALL_LVL.items()))
              + ". The lobby detector at the designated level recalls its elevator to the alternate level "
              "(2.27.3.2.4), every other landing detector to the designated level (2.27.3.2.3(a)), the first detector to "
              "operate setting the recall level (2.27.3.2.5).")
    # the elevator machine rooms and the recall relays, the head end, the NACs and the duct detectors (devices.json,
    # place.json and sheetset.py NACS: E-301 notes 3 and 8, the E-302 and E-304 notes)
    rms = [f for f in DEV["fire_alarm"] if f["kind"] == "RM" and "elevator" in f["note"]]
    mrooms = sorted({f["room"] for f in rms})
    pits = [f for f in DEV["fire_alarm"] if f.get("pit")]
    recall += (f" The elevator machine rooms {SS.join(mrooms)} are not sprinklered (NYC BC 3005.5): the smoke detector "
               "of each is its machine-room recall detector (ASME A17.1 2.27.3.2.1(b)), with no heat detector. "
               + (f"Each hoistway holds the combustible fluid of a hydraulic elevator, so it has a sidewall sprinkler "
                  "in its pit not more than 2 ft above the pit floor (NFPA 13 8.15.5.1, 8.15.5.2) and a weatherproof "
                  f"135 F heat detector in the pit, {round(pits[0]['off'] * 12)} in above its floor, its hoistway "
                  "recall detector (2.27.3.2.1(c); the wet pit is not suitable for a smoke detector, NFPA 72 21.3.9); "
                  "below the designated landing, it sends the car to the alternate level (2.27.3.2.3(c) as BC "
                  "Appendix K modifies it). " if pits else "")
               + "No shunt trip of the elevator power: BC 3005.5 calls for one where required, and ASME A17.1 "
               "2.8.3.3.2 (as BC Appendix K modifies it) requires it where water from the sprinklers could cause "
               "unsafe elevator operation. "
               + ("The hoistway's only sprinkler is the one in its pit, not more than 24 in above the pit floor, and "
                  "the elevator equipment and wiring in the hoistway less than 48 in above the pit floor are "
                  "weatherproof and identified for wet locations (2.8.3.3.4), by the elevator contractor. "
                  if pits else "")
               + "The sprinkler waterflow alarm also initiates recall (2.27.3.2.2). "
               f"Each elevator controller has {len(rms) // len(mrooms)} addressable control relays within 3 ft of it "
               "(NFPA 72 21.2.4), separate outputs for primary recall, alternate-level recall and the machine "
               "room/hoistway visual signal in the car (NFPA 72 21.3.13 as BC Appendix Q modifies it; ASME A17.1 "
               "2.27.3.2.7, 2.27.3.1.6(h)). What each initiating device operates is in the sequence of operation "
               "matrix on E-304 (BC 907.1.1 item 11).") if rms else ""
    u = next((f["unit"] for f in DEV["fire_alarm"] if f["kind"] == "RM" and f.get("unit")), None)
    duct = (f" The corridor make-up air ERV ({u['cfm']:,} cfm) has a duct smoke detector in its return air and in its "
            "supply air (NYC MC 606.2.1, 606.2.4), each with a remote test station; either one shuts the ERV down "
            "through a control relay at its control panel (606.4) and is a visible and audible alarm signal at the "
            "FACP, sent to the central station (606.4.1; BC 907.3.1), and the fan restarts by hand only (606.4.3). "
            "They are outdoors: each detector in a listed watertight (NEMA 4) duct detector housing rated for the "
            "outdoor temperatures, the relay inside the ERV's control enclosure or in a listed weatherproof "
            "enclosure that keeps it within its listed temperature range. The ERV is not in the linked HVAC model: "
            "the set takes it to be on the roof beside its detectors; its location, the detectors', the test "
            "stations' and the relay's enclosure are for HVAC to confirm (COORD-01).") if u else ""
    nacs = "; ".join(f"NAC {c['n']} ({c['source']}, {SS.join(c['rooms']) if c['kind'] == 'STA' else 'the FDC bell'}"
                     + (f", {c['n_base']} sounder base{'s' * (c['n_base'] > 1)}" if c["n_base"] else "") + "): "
                     f"{c['ma'] / 1000:.2f} A, {c['v_far']:.1f} V at the farthest appliance" for c in SS.NACS)
    fh = SS.fa_head()
    head = (f"The FACP, its NAC power supply (NPS) and the annunciator are on the {fh['wall'].lower()} wall of "
            f"{D.ROOMS[fh['room']]['name'].lower()} {fh['room']}, the main building entrance, the annunciator (zoning "
            "indicator panel) by the entrance doors for responding "
            "Fire Department personnel (BC 907.6.3.1). The FACP is semi-flush in a trim ring, its backbox recessed "
            f"{fh['recess']} in into the {SS.FACP_WALL_HR}-hour party wall, the recess protected as for the recessed "
            "unit panels (E-001 code note 3); it, the NPS and the annunciator stand not more than 4 in out from the "
            "wall (BC 1003.3.3). The lobby is not continuously occupied, so a smoke detector is at the FACP and the "
            f"NPS (907.4.1): on the wall above and between them, its bottom {fh['sd_in']} in above the floor, "
            f"{fh['sd_in'] - fh['top']} in over their tops, as the NFPA 72 annex advises where the ceiling is over "
            "15 ft, as the lobby's atrium ceiling is. A dual-path communicator (IP and cellular) at the FACP "
            "reports to the central station (BC 907.6.5; NFPA 72 26.6.3.3, 26.6.4.1.4 as BC Appendix Q modifies them). "
            "The signaling line circuit (SLC) and the notification appliance circuits (NAC) are Class B, pathway "
            "survivability Level 0 (NFPA 72 12.4.1; no voice evacuation, relocation or partial evacuation), wired "
            "per NYC EC 760.130, in RMC, IMC or EMT in the hoistways (760.130(B)(3)). The amber strobes of each room, "
            "the sounder bases of its CO detectors and the FDC bell are on the NACs, #14 Cu: " + nacs +
            f" (E-301 note 8). The currents are the listed maximum currents of a typical amber wall "
            "strobe at its candela settings (System Sensor L-Series, data sheet AVDS871-03, UL maximum RMS current at "
            "16 to 33 V, the greater of DC and full-wave rectified), of a 24 VDC bell (System Sensor SSM24-10) and of "
            f"a sounder base at high volume, {SS.BASE_MA:.0f} mA at 16 V ({SS.BASE_MA_24:.0f} mA at 24 V; System "
            "Sensor B200S-LF, I56-4151), which takes its 24 VDC from the NAC of its room, as its listed instructions "
            "allow, powered when the room's CO alarm turns the NAC on, and draws nothing from the NAC in standby; the "
            f"voltage is from {SS.NAC_V0} V at the source (24 V batteries at the end of their discharge) with all the "
            "current at the farthest appliance, over the strobes' 17 V and the bell's and the sounder bases' 16 V "
            "lowest operating voltage. "
            f"The FACP carries {SS.NAC_LOAD['FACP']:.2f} A on NACs 1 to 4 and the NPS {SS.NAC_LOAD['NPS']:.2f} A on its "
            f"own, under the ratings of a typical listed FACP ({SS.FACP_NAC_A} A on a NAC, {SS.FACP_NAC_TOTAL} A in all: "
            f"Fire-Lite ES-200X, DF-60957:D) and NAC power supply ({SS.NPS_NAC_A} A on a NAC, {SS.NPS_NAC_TOTAL} A "
            "continuous: Fire-Lite FCPS-24FS6, DF-52301). The NPS turns on each of its NACs through an addressable "
            "control module in its cabinet and reports its trouble through a monitor module; the FACP synchronizes the "
            "strobes across its NACs and the NPS across its own, and no room of an NPS NAC has a door to a room of an "
            "FACP NAC. ")
    # the amber CO visual appliances: the coverage of NFPA 720 6.5 and the ratings (sheetset.py from place.json)
    # (the toilet rooms off these rooms, each with a strobe of its own; the closets, the stair and the room behind
    # kitchen door 102A left without: the spaces NFPA 720 6.5.2.1 asks to document, place.json sta_rooms and
    # strobes.passages)
    cds = [c for v in SS.STA_CD.values() for c in v] + [c for v in SS.STA_ENCL.values() for c in v]
    n_more = sum(1 for f in SS.FA if f["kind"] == "STA" and f.get("cover"))
    loo = sorted(SS.STA_ENCL)
    sr = SS.PLACE.get("sta_rooms", {})
    closets = sorted(k for r in sr.values() for k in r["closets"])
    stair = any(r["stair"] for r in sr.values())
    sta = (f"The amber CO visible notification covers the whole floor of these rooms by NFPA 720 (2015) 6.5 (1 RCNY "
           "3616-08 6.4.1.1)" + (f", the single-user toilet rooms off them included (behind doors {SS.join(loo)}), "
                                 "which are occupied on a regular basis, so occupiable areas (NFPA 720 6.5.1.2, "
                                 "3.3.19)" if loo else "") +
           f": {len(cds)} amber strobes, {n_more} of them past the one by each detector, " +
           (f"{n_more - len(loo)} where a room needs them and one in each toilet room, " if loo else
            "where a room needs them, ") +
           f"each at the wall setting ({min(cds)} to {max(cds)} cd) whose room size in NFPA 720 Table 6.5.5.4.1(a) "
           "covers the floor in its sight, its rating in its label on the fire alarm plans; the strobes of a room" +
           (", its toilet rooms included," if loo else "") +
           " are on one NAC and flash on an alarm of any CO detector of the room (915-01(g)(2)); those on the FACP's "
           "NACs flash in synchronization with each other, and those on the NPS's NACs with each other (NFPA 720 "
           "6.5.5.4.2). " +
           (f"Closet{'s' * (len(closets) > 1)} {SS.join(closets)} {'have' if len(closets) > 1 else 'has'} none, as "
            "a closet is not an occupiable area (NFPA 720 6.5.1.2, A.6.5.1.2). " if closets else "") +
           (SS.pass_text()[0].upper() + SS.pass_text()[1:] +
            (" has none, as a service passage or storage room, not an area" if len(SS.STA_PASS) == 1 else
             " have none, as service passages or storage rooms, not areas") +
            " occupied on a regular basis (NFPA 720 6.5.1.2, 3.3.19). " if SS.STA_PASS else "") +
           ("The cafe stair in 101 has none, on it or under its flight: it is a passage to mezzanine 200, not an area "
            "occupied on a regular basis (NFPA 720 3.3.19), the space under its flight is closed, and the floor at its "
            "foot is covered. " if stair else "") +
           "No other space has amber CO visible notification (NFPA 720 6.5.2.1; E-301 note 7). ") if cds else ""
    ft = SS.SCO_FT
    near = (f" Every alarm on a unit's cooktop story is within 20 ft of the cooktop ({min(ft):.0f} to {max(ft):.0f} "
            "ft), so the UL 217 8th edition listing is required (907.2.11.6)." if SS.SCO_OK else "")
    w("NYC BC 907.2.9 (Group R-2, more than 16 units and units three or more stories up) governs: a fire alarm "
      "system without notification appliances reporting to a central station, smoke detectors in electrical, "
      "mechanical and telephone rooms, elevator machine rooms and elevator lobbies, plus waterflow and tamper "
      "supervision. No manual boxes in R-2 public areas (907.2 exception 2). The B, M and A-2 portions stay below their "
      f"907.2 triggers. {recall} " + hood_fa_text() + "Units have 120 V "
      "photoelectric combination smoke/CO alarms listed to UL 217 (8th edition or later) and UL 2034 (BC 907.2.11.6, "
      "915.5.3), with battery backup, interconnected within each unit (907.2.11, 915) on unit circuits, one on each "
      f"story of the two-story units ({', '.join(sorted(D.LOFTS))}; 907.2.11.1 item 3), not less than 6 ft from "
      f"cooktops (907.2.11.3 item 3, photoelectric).{near} Because the building has a fire alarm "
      "system and A-2, B and M occupancies, CO detectors with sounder bases monitored at the FACP are installed in the "
      "A-2 and M spaces over the enclosed garage (101, 102, 105, 108, 109), each with an amber visual appliance within "
      "10 ft marked CARBON MONOXIDE (BC 915.1.2, 1 RCNY 915-01). " + sta + head + duct.lstrip() + " "
      "FACP and NPS power: a dedicated branch circuit from the fire-alarm meter and fused switch ahead of the service main "
      "(NYC EC 760.41(A)(1)); the switch is painted red, locked on and marked FIRE ALARM CIRCUIT (NYC EC 760.41(D)(2), "
      "(E)). Batteries in the FACP and the NPS are sized for 24 hours of supervisory load "
      "followed by 15 minutes at full load, full load including the NAC currents above: the amber CO visual "
      "appliances, the CO sounder bases on their NACs and the FDC waterflow bell (NYC EC 760.41(C)(2); 760.121(B)). "
      "The CO detection is on this combination (fire) "
      "system, so NFPA 720 4.5.6.2.3 also applies (4.5.6.2.1). The 15 minutes is more than the 5 minutes of alarm that "
      "its exception allows in place of 12 hours: the central station monitors the system and acts on a CO alarm "
      "signal as NFPA 720 7.2.2 requires.\n")
    w("## 11. Grounding\n")
    w(f"Grounding electrode system per 250.50: concrete-encased electrode (footing rebar, 250.52(A)(3)) and metal "
      f"underground water pipe within 5 ft of entry (250.52(A)(1)); GEC {S['gec']} Cu to the service neutral bar. "
      f"The fire-alarm service disconnect has its own #{SS.FA_GEC} Cu GEC from its neutral terminal to the grounding "
      "electrode system, not a tap to the MSB GEC (NYC EC 760.33(A); 250.64(D)(2)), in raceway, a ferrous raceway "
      "bonded at both ends (250.64(B), (E)). "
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


def daylight_text(spec=False):
    """Daylight-responsive control from lighting.json daylight (calcs/daylight.py): the SPEC-01 phrase, or (spec)
    Section 26 51 00 item 2.8."""
    dl = LT.get("daylight", [])
    req = sorted(d["number"] for d in dl if d["status"] == "required")
    ex = sorted(d["number"] for d in dl if d["status"] == "exempt")
    if spec:
        if not req:
            return "2.8 Daylight-responsive controls: none required (C405.2.4; LTG-01)."
        n_ch = sum(len(d["channels"]) for d in dl if d["status"] == "required")
        return (f"2.8 Daylight-responsive controls (NYCECC C405.2.4.1) in {SS.join(req)}: ceiling photosensors (type "
                f"PS) on the networked room controllers, one for each daylight channel ({n_ch} in all: the primary "
                "and the secondary sidelit zones of a space on separate channels; zones, channels and photosensor "
                "locations in LTG-01, dashed on the lighting plans). Dim the channel's luminaires continuously to "
                "15 % of full output or lower and off. Calibration from within the space by authorized personnel only "
                "(password-protected setup of the room controller at its LV station, with ready access). Daylight "
                "control never raises the lighting above the occupancy sensors' unoccupied level. The zones assume "
                "glazing with a visible transmittance of 0.20 or more (C405.2.4.2 item 6), to be confirmed against "
                "the architectural glazing submittals.")
    out = (f"daylight-responsive dimming in {SS.join(req)} (primary and secondary sidelit zones on separate channels, "
           "each channel with a ceiling photosensor, calibrated by authorized personnel only, C405.2.4)"
           if req else "no daylight-responsive control required (C405.2.4)")
    if ex:
        out += f", the first-floor Group A-2 and M sidelit zones of {SS.join(ex)} exempt (C405.2.4 exception 2)"
    return out


# what the specification calls the spaces of an LPD space type, where it names them all at once
WHERE = {"Parking area, interior": "garage", "Stairwell": "stair", "Corridor": "corridor"}


def integral_text():
    """The luminaires that have integral occupancy sensors (photometry TYPES integral_sensor) and where they are
    (lighting.json spaces and stairs), e.g. 'integral bi-level sensors in the garage, service passage and stair
    luminaires (types D and G)'."""
    integ = {}
    for sp in LT["spaces"] + LT["stairs"]:
        if TYPES[sp["type"]].get("integral_sensor"):
            # a room with no room element by its name (service passage 102A), not as the corridors
            integ.setdefault(sp["type"], set()).add(sp["name"].lower() if sp.get("pocket") else
                                                    WHERE.get(sp["space"], sp["space"].lower()))
    where = sorted({w_ for ws in integ.values() for w_ in ws})
    return (f"integral bi-level sensors in the {SS.join(where)} luminaires (type{'s' if len(integ) > 1 else ''} "
            f"{SS.join(sorted(integ))})" if integ else "no luminaire with an integral sensor")


def track_text():
    """Section 26 51 00 2.7: retail display track and its TRK basis (NYCECC C405.3.2.2, Equation 4-9). One current
    limiter on each track run, rated as in LTG-01, the panel circuit notes and E-601 fixture note 3."""
    acc = LT.get("accent", [])
    p = SS.ltg_power()
    if p["limiters"] and all(a.get("track_ft") for a in acc):
        per = []
        for a in acc:
            runs = a.get("runs") or []
            lims = [r["limiter_w"] for r in runs] or [a["limiter_w"]]
            s = "s" if len(lims) > 1 else ""
            per.append(f"{a['number']}: {a['track_ft']:.0f} ft of track"
                       + (f" in {len(runs)} run{s}" if runs else "")
                       + f", {a['count']} heads ({a['watts']:,.0f} W), current limiter{s} "
                       + " + ".join(f"{w:,.0f}" for w in lims) + " W")
        return (f"2.7 Retail display track for the type E heads: {'; '.join(per)}. Provide a permanent current limiter "
                f"on each track run, rated as listed. TRK is the sum of the limiter ratings, {p['trk_w']:,.0f} W in "
                "total (Equation 4-9 item 2). Heads added later stay within the limiter ratings.")
    stores = SS.join([f"{a['number']} ({a['count']})" for a in acc])
    return (f"2.7 Retail display track for the type E heads in {stores}: TRK is the specified head wattage, "
            f"{p['trk_w']:,.0f} W, and not less than 8 W per foot of installed track (Equation 4-9 item 1); track "
            "lengths are confirmed at shop drawings and TRK rechecked.")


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
        f"2.1 Dwelling-unit panels (U-xxx): 120/208 V single-phase 3-wire, {unit_bus_text()}, main breaker "
        f"{min(f['ocpd'] for f in UF)}-{max(f['ocpd'] for f in UF)} A "
        "as scheduled, 30 circuits minimum, plug-on combination AFCI breakers (210.12(A)) and GFCI breakers for the "
        "kitchenette receptacle circuits (210.8(A)(6), (A)(7), (D)), not AFCI (NYC EC 210.12(A) Exception No. 2), "
        f"2-pole 30 A GFCI breaker for the dryer (210.8(A)(10)){hp_gfci_text()}, short-circuit rating 10 kA minimum "
        "(fault current at "
        "the unit panels "
        f"{min(f['isc_a'] for f in UF) / 1000:.1f} to {max(f['isc_a'] for f in UF) / 1000:.1f} kA, CALC-01). Unit feeder "
        f"breakers in MC-R are fully rated {PAN['MC-R']['aic_ka']} kA as part of the meter-center assembly.",
        "2.2 Tenant and house panels: 208Y/120 V 3-phase 4-wire, copper bus, bolt-on breakers, main breaker or main "
        "lugs as scheduled, short-circuit rating at or above the value on E-501 (10, 14 or 22 kA). " + shunt_text()
        + gfci_422_text(),
        f"2.3 EV panel EVP: {PAN['EVP']['bus_a']} A bus, {F['EVP']['ocpd']} A main, {PAN['EVP']['aic_ka']} kA rating "
        f"(fault {F['EVP']['isc_a'] / 1000:.1f} kA), 40 A 2-pole breakers for {S['ev']['evse'] + S['ev']['capable']} "
        f"spaces, split {'/'.join(map(str, S['evp']['pairs']))} over A-B, B-C and C-A.",
        f"2.4 House distribution switchboard HDP: fusible, Class J fuses, main lugs (no main: fed by the "
        f"{F['HDP']['ocpd']} A Class L fused switch in the MSB), {PAN['HDP']['aic_ka']} kA, "
        f"{PAN['HDP']['bus_a']} A bus; {S['elev_fuse']} A Class J time-delay fuses for the elevator feeders (620.62); "
        f"PV backfed breaker at the far end of the bus (705.12(B)(3)(2)).",
        f"2.4.1 Emergency panel LP-EM: fusible, {SS.EM_BR} A Class J branch fuses, fed through the {SS.ELI_OUT} A Class J "
        f"output fuse of the central inverter ELI-1. The ELI-1 input device is a non-automatic switch; its overcurrent "
        f"device is the {F['ELI-1']['ocpd']} A Class J fuse in HDP. Selective coordination per 700.32, fuse ratio 2:1 "
        f"or more: {F['HDP']['ocpd']} A Class L HDP feeder fuses over the {F['ELI-1']['ocpd']} A Class J ELI-1 input "
        f"fuse; {F['ELI-1']['ocpd']} A Class J input fuse (normal operation) over the {SS.EM_BR} A Class J LP-EM branch "
        f"fuses; {SS.ELI_OUT} A Class J output fuse over the {SS.EM_BR} A Class J LP-EM branch fuses.",
        f"2.4.2 Service switchboard MSB (reference; full Section 26 24 13 not part of this study): {S['msb_bus']} A "
        f"bus, 200 kA fully rated, {S['service_ocpd']} A fused bolted-pressure main switch with Class L fuses and shunt "
        "trip, active arc-flash mitigation relay set below the available arcing current (240.67(B)(3)), documented "
        f"(240.67(A)) and performance tested at installation (240.67(C)); main bonding jumper {MBJ:.0f} kcmil Cu.",
        "2.5 Enclosures: NEMA 1 indoors; NEMA 3R in the garage where exposed to washdown.",
        "2.6 Directory: typed, identifying each circuit's load and location; source and available fault current "
        "labelled (110.24, 408.4).",
        breaker_type_text(),
        "## Part 3 Execution\n",
        "3.1 Install with working space per 110.26 (36 in. at 208 V, condition 1; width 30 in. or the equipment "
        "width; height 6.5 ft or the equipment height, whichever is greater (110.26(A)(3))) and dedicated equipment "
        "space above.",
        "3.2 Mount tops of operating handles no more than 6 ft 7 in. above the floor (240.24(A)).",
        "3.3 Balance phase loads within 10 %. Torque terminations to the manufacturer's values and record them.",
        "3.4 Arc-flash warning labels per 110.16.",
    ]
    write("specs/26-24-16-panelboards.md", s2)
    lay_in = [k for k, t in TYPES.items() if t["mount"] == "recessed" and "2x" in t["desc"]]
    # the support of each suspended type from its mounting (luminaires.json): pendants, the types that hang as a
    # pendant where they must (type L, surface or pendant: the two-story spaces of the loft units), and chain-hung
    pend = [k for k, t in TYPES.items() if t["mount"] == "pendant"]
    pend_alt = [k for k, t in TYPES.items() if "pendant" in t["mount"].split("/") and t["mount"] != "pendant"]
    chain = [k for k, t in TYPES.items() if t["mount"] == "chain-hung"]
    pend_units = sorted(u["number"] for u in LT["units"] if any(o.startswith("pendant") for o in u.get("on", [])))
    # the kitchen type (photometry TYPES: D2, cafe kitchen 102, NYC Health Code Article 81) and its rooms
    kit = {k: [s["number"] for s in LT["spaces"] if s["type"] == k] for k, t in TYPES.items() if "kitchen" in t["desc"]}
    mep_in = f"{OH.MEP_CLEAR * 12:.0f} in"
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
           f"2.5 Emergency: luminaires on the central inverter through UL 924 relays for {SS.em_text()}. A switched "
           "emergency luminaire comes on through its relay (automatic load control relay, NEC 700.26). An emergency "
           f"luminaire that is dimmed or reduced in normal operation ({integral_text()}; 0-10 V dimming by a room "
           "controller: occupancy reduction, daylight dimming, demand response) is a directly controlled luminaire: "
           "the luminaire and its bypass control are each listed for emergency use (UL 924), and the bypass brings it "
           "to full output on loss of normal power (NEC 700.24). "
           f"{SS.exit_text()[0].upper()}{SS.exit_text()[1:]}, edge-lit LED, 2 W, on the central inverter (BC 1013.1, "
           "1013.5).",
           "2.6 Demand response (NYCECC C405.2.8): networked lighting controls in the offices and retail accept a "
           "demand-response signal from the building management system and dim general lighting to 80 % or less "
           "within 15 minutes (C405.2.8.1).",
           track_text(),
           daylight_text(spec=True) + "\n",
           "## Part 3 Execution\n",
           "3.1 " + (f"Lay-in luminaires (types {SS.join(lay_in)}): fasten to the ceiling grid with bolts, screws, "
                     "rivets or listed clips, the grid supported from the structure (410.36(B)); in addition, as a "
                     "project requirement and for seismic restraint where the building code requires it, two slack "
                     "wires from each luminaire to the structure at opposite corners. " if lay_in else "")
           + f"Pendants (types {SS.join(pend)}"
           + (f"; type {SS.join(pend_alt)} where it hangs as a pendant, in the two-story spaces of units "
              f"{SS.join(pend_units)}" if pend_alt and pend_units else "")
           + ") on aircraft cable from the structure."
           + (f" Chain-hung luminaires (type{'s' if len(chain) > 1 else ''} {SS.join(chain)}) on chain from the "
              "structure." if chain else "")
           + " Supports go to the deck or the joists, or to a strut hung from them beside a duct or pipe, never to a "
           f"duct or pipe; each body at its LTG-01 height and position, {mep_in} or more clear of the ducts, pipes and "
           "equipment of the linked HVAC and plumbing models (LTG-01 lists the luminaires hung lower or moved for it)."
           + "".join(f" Kitchen luminaires (type {k}, {SS.join(rooms)}; NYC Health Code Article 81): vapor-tight, "
                     "gasketed and enclosed, listed for wet locations, the LEDs behind an impact-resistant lens closed "
                     "by end caps, so that nothing can break and fall onto food or food-contact surfaces (81.19(b)); a "
                     "smooth, easily cleanable housing (81.17(e)(3)), listed to NSF/ANSI 2; hung on stainless-steel "
                     "aircraft cable, not chain, which holds grease in its links. The lights of the Type I hood over "
                     "the cook line (E-202.4) are furnished by the hood manufacturer, listed with the hood for use in "
                     "it, shielded and encased (81.19(b)), and give at least 50 fc at the cooking surfaces "
                     "(81.19(a)(1)); the hood submittal includes their photometry."
                     for k, rooms in kit.items() if rooms),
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
    pc_txt = open(pc).read() if os.path.exists(pc) else ""
    # every panel agrees with CALC-01, and E-601 note 1 names the panels whose model totals are above their mains
    panels_ok = "Panels with a difference: 0." in pc_txt and "Sheet-note differences: 0." in pc_txt
    roof, em_vd = SS.vd_branches()
    vd_br = ["roof heat-pump"] * bool(roof) + ["LP-EM"] * bool(em_vd)
    lp = SS.ltg_power()
    em = SS.em_coverage()
    land = [f for f in DEV["fire_alarm"] if f.get("outdoors") or "elevator lobby" in f["note"]]
    n_hd = sum(1 for f in land if f.get("outdoors"))
    items = [
        ("Every sheet carries the title block, sheet number, date and the note \"Portfolio study - not for "
         "construction\".", True),
        ("Design criteria on E-001 match SPEC-01 (codes, service, fault current, EV counts).", True),
        ("Panel schedules (E-601 to E-610) are Revit panel schedule views of the model circuits, and every CALC-01 "
         "circuit is in the model with the same load (qa/panel-check.md). Their totals are connected load; the "
         "demand calculation is in CALC-01 (note on E-601).", panels_ok),
        ("Feeder sizes, breakers and fault-current ratings agree between E-501, E-502, E-601 and CALC-01.", True),
        ("Voltage drop, service + feeder + branch 5 % or less (NYC EC 210.19(A), 215.2(A)(1); C405.11): feeders on E-502 "
         "and in CALC-01" + (
            f"; {SS.join(vd_br)} branch circuits in CALC-01 (Branch VD)" if vd_br else "")
         + (f", worst roof heat-pump total {max(r['total'] for r in roof):.1f} %" if roof else "")
         + ("" if em_vd else "; LP-EM branch circuits not yet checked") + ".",
         bool(roof) and bool(em_vd) and all(r["total"] <= 5 for r in roof)),
        ("Working spaces drawn on E-401 per 110.26(A); 6 ft working space at the 2500 A MSB in place of a second "
         "entrance (110.26(C)(2)(b)); no foreign systems in the dedicated space (110.26(E), COORD-01). Open: the door "
         "to P05 must open out with panic hardware (110.26(C)(3)), RFI-01 to the architect; " + mcr_entrance_text(), False),
        (f"Interior lighting power: general lighting {lp['pct_general']:.1f} % of the space-by-space allowance; with "
         f"the retail display track (TRK {lp['trk_w']:,.0f} W) {lp['tclp_w']:,.0f} W = {lp['pct_of_allowance']:.1f} % "
         "of the allowance (C405.3.2.2, C405.3.2.2.1); dwelling-unit efficacy; controls per C405.2.",
         lp["pct_of_allowance"] <= 100),
        (f"Egress lighting on the emergency source with 1 fc average / 0.1 fc minimum / 40:1, checked point by point "
         f"in LTG-01 for {SS.join(em['checked'])}; stairs and exterior landings at the "
         f"{len(em['doors'])} exterior exit doors on LP-EM.", em["ok"]),
        (f"Fire alarm devices per BC 907.2.9 in every required room, elevator recall detectors at all {len(land)} "
         f"landings" + (f" ({n_hd} weatherproof heat detectors where the landing is open to the outdoors)" if n_hd else "")
         + "; smoke/CO alarms on every story of every unit; CO detectors per BC 915.1.2 over the garage.", True),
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
    bus_row, main_row, result = submittal_rows()
    rows = [
        ("2.1 120/208 V single-phase 3-wire (two phases of a wye)", "120/240 V single-phase 3-wire, also listed for "
         "120/208 V 3-wire use", "Accept: listing covers 208 V; confirm on the label"),
        bus_row,
        main_row,
        ("2.1 30 circuits minimum", "24 spaces / 48 circuits with tandems", "Revise: tandems not allowed for AFCI/GFCI "
         "breakers; provide 30 full-size spaces"),
        ("2.1 short-circuit rating 10 kA minimum", "22 kA fully rated",
         f"Accept (fault at the unit panels {min(f['isc_a'] for f in UF) / 1000:.1f}-"
         f"{max(f['isc_a'] for f in UF) / 1000:.1f} kA)"),
        ("2.1 combination AFCI and GFCI breakers", "plug-on CAFCI and GFCI breakers available", "Accept"),
        ("2.6 directory and 110.24 fault label", "directory card; label by installer", "Note: installer to field-mark "
         "the available fault current and date"),
    ]
    for a, b, c in rows:
        w(f"| {a} | {b} | {c} |")
    w(f"\n**Result: Revise and resubmit** ({result}).\n")
    w("## 3. Mock RFI and answer\n")
    u = F["U-504"]
    w(f"**RFI-001 (contractor):** The unit feeder for U-504 is shown as {u['size']} Cu for a {u['ocpd']} A breaker. "
      f"1 AWG would carry {u['ocpd']} A at 75 C. Can we use 1 AWG to save cost?\n")
    ze = lambda z: nec.R_STEEL[z] * 0.9 + nec.X_STEEL[z] * (1 - 0.81) ** 0.5
    vd1 = u["vd_pct"] * ze("1") / ze(u["size"])
    up = u["vd_total_feeder"] - u["vd_pct"]
    w(f"**Answer (engineer):** No. The {u['size']} size is set by voltage drop, not ampacity. The feeder is {u['length']} ft "
      f"long from the meter center; at the 220.82 demand of {u['amps']:.0f} A, 1 AWG gives about "
      f"{vd1:.1f} % drop, which with the {up:.1f} % upstream and the 2 % branch budget is {vd1 + up + 2:.1f} %, over "
      f"the 5 % limit (NYC EC 215.2(A)(1); NYCECC C405.11). Keep {u['size']} Cu with the #{u['egc']} equipment "
      "grounding conductor, "
      "increased in proportion (250.122(B)), as shown on E-502 and in CALC-01, Feeders sheet.\n")
    write("qa/QA-01.md", L)


if __name__ == "__main__":
    bod()
    sections()
    qa()
