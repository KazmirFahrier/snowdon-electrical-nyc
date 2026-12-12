"""COORD-01: clash report and issue log from the Revit model check (revit/py/b6_coord.py -> data/coord.json).

Pull data/coord.json from the VM first, then:  python3 calcs/coord_report.py  -> coordination/COORD-01.md
"""
import json
import math
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = json.load(open(os.path.join(ROOT, "data", "coord.json")))
P = json.load(open(os.path.join(ROOT, "data", "place.json")))
EL = {e["key"]: e for e in P["elements"]}
ROOMH = {r["number"]: r.get("height") for r in json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))["rooms"]}
_NP = os.path.join(ROOT, "data", "nudges.json")
NUDGE = json.load(open(_NP)) if os.path.exists(_NP) else {}
OUT = os.path.join(ROOT, "coordination", "COORD-01.md")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
CAT = {"luminaire": "Luminaire", "panel": "Panel / switchboard", "device": "Wiring device / connection",
       "fa": "Fire alarm device"}
FIRST_RUN = 97          # hard clashes in the first run, before the electrical layout was corrected (audit log 15)
SECOND_RUN = 74         # after the layout corrections, before the coordination moves (audit log 28)
THIRD_RUN = (21, 32)    # clashes and moves after the first round of coordination moves (audit log 28)
FOURTH_RUN = (12, 37)   # after the second round and the L2 corridor ceiling (audit log 28)
FIFTH_RUN = 17          # once the retail track heads and the stair luminaires were modeled (audit log 35)
SIXTH_RUN = 12          # after the west track run in 105 moved (audit log 35)
SEVENTH_RUN = (13, 12)  # after the sheet-review fixes moved unit panels and fixtures, then after the 102A sconce
                        # was lowered (audit log 41)
EIGHTH_RUN = 14         # after the exit signs and entrance sconces were set on their door faces (audit log 42)
P05 = {"MSB", "MC-R", "MC-C", "HDP", "LP-H", "MP-H", "FA-SW"}


def short(link):
    return link.replace("Snowdon Towers Sample ", "")


def where(c):
    """Room, panel or device description for a clash."""
    k = c["key"]
    head, _, rest = k.partition(":")
    if head in ("ltg", "unit_ltg", "os"):
        return f"room {rest.split(':')[0]}"
    if head == "panel":
        return f"panel {rest}"
    if head == "exit":
        return f"exit sign, {c['level']}"
    if head == "ext":
        return f"exterior light, {c['level']}"
    note = EL.get(k, {}).get("params", {}).get("SNW_DeviceNote", "")
    return (note.split(",")[0][:48] or c["type"]) + f", {c['level']}"


def zrange(items, i):
    zs = [c["link_z"][i] for c in items if c.get("link_z") and c["link_z"][i] is not None]
    return (min(zs), max(zs)) if zs else (None, None)


def ft(a, b=None):
    if a is None:
        return "n/a"
    return f"{a:.1f} ft" if b is None or abs(b - a) < 0.05 else f"{a:.1f} to {b:.1f} ft"


cl = C["clashes"]
groups = defaultdict(list)
for c in cl:
    groups[(CAT.get(c["cat"], c["cat"]), short(c["link"]), c["link_cat"])].append(c)
zones = C["zones"]
z_p05 = [z for z in zones if z["equipment"] in P05]
z_other = [z for z in zones if z["equipment"] not in P05]

L = []
w = L.append
w("# COORD-01 - Coordination: clash report and issue log")
w("")
w("Portfolio study - not for construction. Electrical design for the Autodesk Snowdon Towers sample building on an "
  "assumed Brooklyn, NY site.")
w("")
w("## Method")
w("")
w("The check runs inside Revit 2027 on the electrical model with the architectural, structural, HVAC and plumbing "
  "models linked origin to origin (`revit/py/b6_coord.py`). Each modeled luminaire, panel, wiring device and fire "
  "alarm device is tested against the linked elements with an `ElementIntersectsSolidFilter` (after a quick "
  "bounding-box filter), so a clash means the solids overlap (zero tolerance). Loads that appear only on panel "
  "schedules are skipped. NEC 110.26 is checked with solids built by the script:")
w("")
w("- working space, 110.26(A), for the equipment in the main electrical room P05: 3 ft deep (6 ft at the MSB, "
  "110.26(C)(2)(b)), the width of the equipment or 30 in, and from the floor to 6.5 ft or to the top of the equipment "
  "if greater (the MSB, HDP, MC-R and MC-C tops include their 4 in housekeeping pads); tested "
  "against walls, doors, casework, columns, beams, ducts and pipes;")
w("- dedicated electrical space, 110.26(E)(1)(a), for every panelboard, switchboard and the inverter in the building: "
  "the equipment footprint from the floor to 6 ft above the equipment or the structural ceiling, whichever is lower; "
  "tested against ducts, pipes, sprinklers and mechanical equipment.")
w("")
w("For every element that still clashes, the script also looks for the nearest position where all of its solids are "
  "clear: up to 3 ft in plan for ceiling luminaires, and along the wall or lower for wall-mounted items. For a panel "
  "with something foreign in its dedicated space it slides the panel along its wall until the dedicated space is "
  "clear and the 3 ft working space in front meets no new wall, door or casework. `calcs/nudges.py` keeps the moves "
  "in `data/nudges.json`, the layout scripts apply them (so the lighting calculations in LTG-01 use the moved "
  "positions), and the model is rebuilt and checked again.")
w("")
n_l = sum(1 for k in NUDGE if k.startswith(("ltg:", "unit_ltg:", "trk:", "stair:")))
n_p = sum(1 for k in NUDGE if k.startswith("panel:"))
n_w = len(NUDGE) - n_l - n_p
w(f"Elements checked: {C['checked']}. Hard clashes: {FIRST_RUN} in the first run; {SECOND_RUN} after the electrical "
  f"layout was corrected (audit log, item 15); {THIRD_RUN[0]} after the first round of coordination moves "
  f"({THIRD_RUN[1]} moves); {FOURTH_RUN[0]} after the second round and the L2 corridor ceiling held at 8.5 ft under "
  f"the joists ({FOURTH_RUN[1]} moves; audit log, item 28); {FIFTH_RUN} once the retail track heads and the stair "
  f"luminaires were modeled, and {SIXTH_RUN} after the west track run in 105 moved 6 in east, clear of a joist, and "
  f"one head slid 6 in along its track (audit log, item 35). After the sheet-review fixes moved unit panels and "
  f"fixtures the check found {SEVENTH_RUN[0]}, and {SEVENTH_RUN[1]} once an exterior entrance light was lowered 1 ft "
  f"(audit log, item 41). With the exit signs and entrance sconces set on their door faces it found {EIGHTH_RUN}: two "
  f"sconces, at doors 105C and 107C on the north facade, met wall air terminals of the sample's HVAC model, and {len(cl)} once they "
  f"slid 1 ft and 6 in along the wall (audit log, item 42; {len(NUDGE)} moves in all: {n_l} luminaires and the track "
  f"run, {n_w} wall-mounted items and devices, "
  f"{n_p} panel{'' if n_p == 1 else 's'}). Dedicated spaces checked: {sum(1 for z in zones if z['kind'].startswith('dedicated'))}.")
w("")
w("## Hard clashes by element and linked category")
w("")
if groups:
    w("| Electrical element | Linked model | Linked category | Count | Types | Where |")
    w("|---|---|---|---|---|---|")
    for (cat, link, lcat), items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        types = ", ".join(sorted(set(str(i["type"]) for i in items)))[:60]
        locs = ", ".join(sorted(set(where(i) for i in items)))[:160]
        w(f"| {cat} | {link} | {lcat} | {len(items)} | {types} | {locs} |")
else:
    w("None.")
w("")
w("## NEC 110.26 checks")
w("")
w("Main electrical room P05:")
w("")
w("| Equipment | Check | Intrusions | Linked elements |")
w("|---|---|---|---|")
for z in z_p05:
    names = "; ".join(sorted(set(f"{h['link_cat']}: {h['link_name']}" for h in z["hits"])))[:240] or "none"
    w(f"| {z['equipment']} | {z['kind']} | {len(z['hits'])} | {names} |")
w("")
if any(z["equipment"] == "FA-SW" for z in z_p05):
    w("FA-SW, the fire alarm meter and 30 A fused service switch ahead of the main, is drawn on E-401 but not modeled; "
      "its working space is checked like the others. A fused switch has no dedicated space under 110.26(E), which "
      "covers switchboards, switchgear, panelboards and motor control centers.")
    w("")
hit_other = [z for z in z_other if z["hits"]]
w(f"Other panelboards and the inverter: {len(z_other)} dedicated spaces checked, {len(hit_other)} with an intrusion.")
w("")
if hit_other:
    w("| Panel | Level | Intrusions | Linked elements (height above the floor) |")
    w("|---|---|---|---|")
    for z in hit_other:
        names = "; ".join(sorted(set(f"{h['link_cat']}: {h['link_name']} ({ft(*h['link_z'])})" for h in z["hits"])))
        w(f"| {z['equipment']} | {z.get('level', '')} | {len(z['hits'])} | {names[:300]} |")
    w("")

# ---- issue log -------------------------------------------------------------------------------------------------
ACTION = {
    ("luminaire", "Structural Framing"): ("Model clash", "Electrical",
        "Shift each luminaire in plan to fall between the joists, keeping the row spacing; where the ceiling sits "
        "tight to the joists, use a shallow (2 in) housing."),
    ("luminaire", "Floors"): ("Model clash", "Electrical / Architect",
        "The housing reaches the slab above: confirm the ceiling height with the architect, then use a surface or "
        "shallow housing."),
    ("luminaire", "Ducts"): ("Model clash", "Electrical / HVAC",
        "Shift the luminaire clear of the duct in plan; where the duct runs at the ceiling line, HVAC to raise it."),
    ("luminaire", "Duct Fittings"): ("Model clash", "Electrical / HVAC",
        "Shift the luminaire clear of the fitting in plan."),
    ("luminaire", "Air Terminals"): ("Model clash", "Electrical / HVAC",
        "Luminaire and diffuser share a ceiling tile: shift the luminaire to the next tile."),
    ("luminaire", "Mechanical Equipment"): ("Model clash", "Electrical / HVAC",
        "Shift the luminaire clear of the unit and its service access."),
    ("luminaire", "Pipes"): ("Model clash", "Electrical / Plumbing", "Shift the luminaire clear of the pipe in plan."),
    ("luminaire", "Pipe Fittings"): ("Model clash", "Electrical / Plumbing", "Shift the luminaire clear of the fitting."),
    ("luminaire", "Structural Columns"): ("Model clash", "Electrical", "Move the luminaire off the column."),
    ("panel", "Pipes"): ("NEC 110.26(E)(1)(a)", "Plumbing / Electrical",
        "Piping passes through the panel location. Piping foreign to the electrical installation is not permitted "
        "in the dedicated space: plumbing to reroute, or the panel to move along the wall."),
    ("panel", "Pipe Fittings"): ("NEC 110.26(E)(1)(a)", "Plumbing / Electrical",
        "As above: plumbing to reroute, or the panel to move along the wall."),
    ("panel", "Structural Framing"): ("Model clash", "Electrical", "Lower or move the panel clear of the beam."),
    ("device", "Structural Columns"): ("Model clash", "Electrical", "Mount the device on the column face."),
    ("device", "Pipes"): ("Model clash", "Electrical / Plumbing", "Move the device clear of the pipe."),
    ("device", "Pipe Fittings"): ("Model clash", "Electrical / Plumbing", "Move the device clear of the fitting."),
    ("device", "Structural Framing"): ("Model clash", "Electrical", "Move the device clear of the beam."),
    ("fa", "Structural Framing"): ("NFPA 72 17.6.3", "Fire alarm",
        "Move the detector off the joist, between joists, within the listed spacing."),
}
issues = [
    ("RFI-01", "Door to P05 swings into the room, and equipment rated 800 A or more (MSB 2500 A, HDP 1000 A, "
               "MC-R 800 A) is in the room.", "P05", "NEC 110.26(C)(3)",
     "Architect to reverse the swing to open out of the room and provide listed panic hardware.", "Architect",
     "Open"),
    ("RFI-02", "MSB is rated 2500 A and is over 6 ft wide; the room has one entrance.", "P05", "NEC 110.26(C)(2)",
     "Closed in the electrical layout: 6 ft working space in front of the MSB (110.26(C)(2)(b)). See E-401.",
     "Electrical", "Closed"),
]
# found while laying out the egress lighting (LTG-01): the cafe and the mezzanine that egresses through it
import lighting as LG  # noqa: E402
_AREA = {s["number"]: s["area"] for s in json.load(open(os.path.join(ROOT, "data", "lighting.json")))["spaces"]}
_OCC = {k: math.ceil(_AREA[k] / LG.OCC_FT2[k]) for k in ("101", "200")}
issues.append(("RFI-03", f"Cafe 101 has a design occupant load of {_OCC['101'] + _OCC['200']} ({_OCC['101']} in 101 and "
               f"{_OCC['200']} from mezzanine dining 200, which egresses through it), more than the 74 allowed with one "
               "exit, but the model shows one exit, door 101D. The kitchen door 102A cannot serve as the second "
               "(BC 1016.2 item 5) and the storefront to the covered dining 103 has no door.", "101 / 200",
               "BC Table 1006.2.1, 1016.2",
               "Architect to provide a second exit. The egress lighting, exit signs and their LP-EM circuits follow it "
               "(LTG-01).", "Architect", "Open"))
n = 4
for z in zones:
    if not z["hits"]:
        continue
    cats = ", ".join(sorted(set(h["link_cat"] for h in z["hits"])))
    if z["kind"].startswith("dedicated"):
        issues.append((f"RFI-{n:02d}", f"{cats} in the dedicated electrical space of {z['equipment']}.",
                       z.get("level", "Parking"), "NEC 110.26(E)(1)(a)",
                       "Mechanical/plumbing to reroute outside the zone, or the panel to move.", "HVAC / Plumbing",
                       "Open"))
    else:
        issues.append((f"RFI-{n:02d}", f"{cats} in the working space of {z['equipment']}.", "P05", "NEC 110.26(A)",
                       "Move the equipment or the obstruction to keep the working space clear.", "Electrical", "Open"))
    n += 1
# remaining clashes, one row per element: the obstructions it meets and whether the search found a clear position
FIX = C.get("fixes", {})
by_el = defaultdict(list)
for c in cl:
    by_el[c["key"]].append(c)
TRADE = {"Structural": "Structural", "HVAC": "HVAC", "Plumbing": "Plumbing"}
for key, items in sorted(by_el.items(), key=lambda kv: (-len(kv[1]), kv[0])):
    e0 = items[0]
    obs = sorted(set((i["link_cat"], i["link_name"], i["link_z"][0] if i.get("link_z") else None) for i in items),
                 key=lambda t: (t[2] if t[2] is not None else 99))
    obs_txt = "; ".join(f"{lc.lower()} {ln}" + (f" (underside {lz:.2f} ft)" if lz is not None else "") for lc, ln, lz in obs)
    trades = sorted(set(TRADE.get(short(i["link"]), short(i["link"])) for i in items))
    low = [lz for _, _, lz in obs if lz is not None and lz < e0["z_off"] - 0.05]
    kind = CAT.get(e0["cat"], e0["cat"]).lower()
    if FIX.get(key):
        dx, dy, dz = FIX[key][0]
        issues.append((f"CL-{n:02d}", f"{e0['type']} {kind} at {e0['z_off']:g} ft meets {obs_txt}.", where(e0),
                       "Model clash", f"Clear position found {dx:+.1f}, {dy:+.1f} ft in plan" +
                       (f", {dz:+.1f} ft vertically" if dz else "") + ": apply at the next model update.",
                       "Electrical", "Open"))
    elif low:
        rn = key.split(":")[1] if key.startswith(("ltg:", "unit_ltg:")) else None
        rh = f" (the architectural model gives room {rn} a height of {ROOMH[rn]:.2f} ft)" if rn and ROOMH.get(rn) else ""
        issues.append((f"RFI-{n:02d}", f"{e0['type']} {kind} at {e0['z_off']:g} ft meets {obs_txt}. No clear position "
                       f"within 3 ft: the obstructions reach down to {min(low):.2f} ft, below the {e0['z_off']:g} ft "
                       f"ceiling line{rh}.", where(e0), "Model clash (linked models)",
                       "Raise or reroute the obstruction above the ceiling, or drop the ceiling locally (soffit); the "
                       "luminaire stays on the lighting layout.", "Architect / " + " / ".join(trades), "Open"))
    else:
        issues.append((f"RFI-{n:02d}", f"{e0['type']} {kind} at {e0['z_off']:g} ft meets {obs_txt}. No clear position "
                       "within 3 ft.", where(e0), "Model clash (linked models)",
                       "Coordinate the ceiling space with the other trades; the luminaire stays on the lighting layout.",
                       " / ".join(["Electrical"] + trades), "Open"))
    n += 1


def hood_rfi():
    """The kitchen hood (calcs/design.py HOOD, the E-202 kitchen hood note): the plumbing fixtures the linked plumbing
    model puts in the room under the hood, where the cook line is, and the hood, grease duct and fans the linked HVAC
    model does not have. None when the linked models agree with the hood."""
    hood = json.load(open(os.path.join(ROOT, "data", "design.json"))).get("kitchen", {}).get("hood")
    if not hood:
        return None
    arch = json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))
    room = next(r for r in arch["rooms"] if r["number"] == hood["room"])
    z0 = next(lv["elev"] for lv in arch["levels"] if lv["name"] == room["level"])
    z1 = z0 + (room.get("height") or 10.0)
    bx = hood["box"]
    mep = json.load(open(os.path.join(ROOT, "data", "export_mep.json")))["links"]

    def under(e):
        (ax, ay, az), (bx_, by, bz) = e["bbox"]
        return bx_ > bx[0] and ax < bx[2] and by > bx[1] and ay < bx[3] and bz > z0 and az < z1

    def name(e):
        s = e["family"] if "floor sink" in str(e["family"]).lower() else e["type"]
        return str(s).replace("Plumb_", "").replace("_TM", "").replace(" Connection", "").lower()

    fix = sorted(set(name(e) for e in mep.get("Plumbing", []) if e["kind"] == "plumbing_fixture" and e.get("bbox")
                     and under(e)))
    hvac = [e for e in mep.get("HVAC", []) if e["kind"] == "mech_equipment" and any(
        k in (str(e["family"]) + " " + str(e["type"])).lower() for k in ("hood", "kitchen", "make-up", "makeup"))]
    if not fix and hvac:
        return None
    said = []
    if fix:
        said.append("the linked plumbing model puts the " + (fix[0] if len(fix) < 2 else ", ".join(fix[:-1]) +
                    " and " + fix[-1]) + " in the alcove, under the hood, where the cook line is")
    if not hvac:
        said.append("the linked HVAC model has no Type I hood, grease duct, hood exhaust fan (K10) or make-up air "
                    "unit (K11)")
    act = []
    if fix:
        act.append("Architect to confirm the kitchen layout, the cook line under the hood in the alcove, and move the "
                   "sinks out of the alcove; plumbing to follow.")
    if not hvac:
        act.append("HVAC to add the hood, its grease duct, K10 and K11, controlled as the E-202 kitchen hood note "
                   "describes, and to take the heat and moisture of the ventless dishwasher K5 into the kitchen HVAC "
                   "design (MC 507.3).")
    return (f"Type I hood over the west alcove of cafe kitchen {hood['room']} (E-202 kitchen hood note: the cook line "
            "K1 to K4 under it, no other connection or receptacle): " + "; ".join(said) + ".", hood["room"],
            "NYC MC 506.5.6, 507.2, 507.3, 508.1", " ".join(act),
            " / ".join((["Architect", "Plumbing"] if fix else []) + ([] if hvac else ["HVAC"])), "Open")


_hood = hood_rfi()
if _hood:
    issues.append((f"RFI-{n:02d}",) + _hood)
    n += 1

w("## Issue log")
w("")
w("| No. | Issue | Location | Reference | Action | By | Status |")
w("|---|---|---|---|---|---|---|")
for no, issue, loc, ref, act, by, st in issues:
    w(f"| {no} | {issue} | {loc} | {ref} | {act} | {by} | {st} |")
w("")
w("## Limits of this check")
w("")
w("- The linked models are an Autodesk software sample used as the building for this study; their ducts, pipes and "
  "structure were not designed around this electrical layout, so clashes with them are logged here for the other "
  "trades rather than fixed in the linked models.")
w("- Conduit, cable tray and branch wiring are not modeled, so raceway routing is not checked.")
w("- Soft clearances (for example service space around luminaires) are not tested, and the panel dedicated spaces "
  "outside P05 use a typical 20 in x 6 in panelboard footprint.")
open(OUT, "w").write("\n".join(L) + "\n")
print(OUT, len(cl), "clashes,", len(issues), "issues,", len(hit_other), "other panels with intrusions")
