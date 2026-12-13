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
  f"sconces, at doors 105C and 107C on the north facade, met wall air terminals of the sample's HVAC model, and slid "
  f"1 ft and 6 in along the wall (audit log, item 42). Since then the layout scripts keep every luminaire, ceiling "
  f"device and box high on a wall clear of the ducts, pipes, air terminals and equipment of the linked HVAC and "
  f"plumbing models before the model is built (LTG-01, clear of the linked HVAC and plumbing; calcs/place.py stops "
  f"the build on one that is not), those two sconces among them, so the moves the check found for them, for exit sign "
  f"102A and for the recessed luminaires of the earlier design ceilings of 102 and 105 are gone, as is the 1 ft drop "
  f"of the entrance light at door 102A: that door opens into the service passage behind it, which has its own "
  f"emergency luminaire, so it has no exterior landing and no sconce (LTG-01). This model has "
  f"{len(cl)} ({len(NUDGE)} moves in all: {n_l} luminaires and the track run, {n_w} wall-mounted items and devices, "
  f"{n_p} panel{'' if n_p == 1 else 's'}). Dedicated spaces checked: "
  f"{sum(1 for z in zones if z['kind'].startswith('dedicated'))}.")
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
# found while designing the kitchen lighting (LTG-01): the ceiling of cafe kitchen 102, a food preparation area the
# architect shows open to the structure (lighting.KITCHEN_RFI, which the E-102 kitchen note cites)
issues.append((LG.KITCHEN_RFI, "Cafe kitchen 102 is open to the structure in the architectural model (Ceiling Finish "
               "\"Open\"): the deck, joists, ducts and pipes are exposed over a food preparation area. NYC Health "
               "Code 81.17(e)(2) requires the walls and ceilings of such rooms to be smooth, non-absorbent, hard, "
               "impermeable, light colored and easily cleanable, and exposed utility service lines and pipes to be "
               "installed so they do not obstruct or prevent cleaning of the floors, walls or ceilings.", "102",
               "NYC Health Code 81.17(e)(2)",
               "Architect to confirm the ceiling of 102 against 81.17(e)(2): the exposed deck and joists finished "
               "smooth, light colored and easily cleanable, or a cleanable ceiling at the structure over the ducts "
               "and pipes, with the ducts and pipes installed so they do not obstruct cleaning, coordinated with the "
               "HVAC and plumbing designs. The electrical design does not depend on the answer: the type D2 "
               "luminaires hang on aircraft cable from the structure under the ductwork either way, and their "
               "81.19(a) results (E-102 kitchen note, LTG-01) take the exposed structure unpainted, "
               f"{LG.OPEN_RHO[0] * 100:.0f} % reflectance over the whole height to the deck, so a "
               "light-colored finish or ceiling only adds light.", "Architect", "Open"))
assert issues[-1][0] == f"RFI-{len(issues):02d}", f"lighting.KITCHEN_RFI is not the next RFI, RFI-{len(issues):02d}"
# found while setting the exit signs over the heads of their doors (LTG-01, lighting.py door_mep): linked ducts and
# pipes that hang in front of an exit door below the head of its frame, within 1 ft of the opening
for _s in json.load(open(os.path.join(ROOT, "data", "lighting.json")))["exit_signs"]:
    if not _s.get("door_mep"):
        continue
    _tr = sorted({"Plumbing" if ("pipe" in m["what"] or "plumbing" in m["what"]) else "HVAC" for m in _s["door_mep"]})
    _low = min(m["bottom"] for m in _s["door_mep"])
    issues.append((f"RFI-{len(issues) + 1:02d}", f"At exit door {_s['mark']} the linked {' and '.join(_tr)} model runs "
                   f"in front of the door, within 1 ft of the opening, below the head of the door's frame "
                   f"({_s['door_head']:.2f} ft above the floor): " + "; ".join(
                       f"{m['what']}, {m['bottom']:.2f} to {m['top']:.2f} ft above the floor"
                       for m in _s["door_mep"]) + ".", f"door {_s['mark']}", "Coordination (BC 1003.3.1, 1013.1)",
                   f"{' / '.join(_tr)} to raise or reroute it over the head of the door frame, clear of the door and "
                   f"its hardware. It leaves {_low * 12:.0f} in of headroom, over the 84 in of BC 1003.3.1, but it "
                   "hangs in front of the door below its head, where the exit sign over the door belongs. The exit "
                   f"sign is over the head of the frame, its bottom {_s['h']:.2f} ft above the floor, "
                   f"{LG.OH.MEP_CLEAR * 12:.0f} in or more clear of them (LTG-01).",
                   " / ".join(_tr), "Open"))
n = len(issues) + 1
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
    """The kitchen hood (calcs/design.py HOOD, the E-202 kitchen hood note) against the linked models. What the linked
    HVAC and plumbing models put inside its footprint from the floor to the ceiling of its room, but the hood's own
    parts: the plumbing fixtures where the cook line is and the piping and ductwork beside them, and, listed apart, a
    riser that goes on up through the ceiling (the hood, its grease duct and the cook line cannot share the space
    with it). The hood, grease duct and fans the linked HVAC model does not have. And the heat and moisture of the
    ventless dishwasher, which the E-202 hood note leaves to the kitchen HVAC design in place of a Type II hood (NYC MC
    507.3): asked always, so the note's reference to this RFI holds."""
    kit = json.load(open(os.path.join(ROOT, "data", "design.json"))).get("kitchen", {})
    hood = kit.get("hood")
    if not hood:
        return None
    desc = {k[0]: k[1].lower() for k in kit["appliances"] + kit["other"]}

    def tag(word):
        return next(t for t, d in desc.items() if word in d)

    line, fan, mua, dw = kit["hood_line"], tag("exhaust fan"), tag("make-up air"), tag("dishwasher")
    arch = json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))
    room = next(r for r in arch["rooms"] if r["number"] == hood["room"])
    z0 = next(lv["elev"] for lv in arch["levels"] if lv["name"] == room["level"])
    z1 = z0 + (room.get("height") or 10.0)
    bx = hood["box"]
    mep = json.load(open(os.path.join(ROOT, "data", "export_mep.json")))["links"]
    own = ("hood", "grease", "kitchen", "make-up", "makeup")        # the hood's own parts, once HVAC draws them

    def words(e):
        return " ".join(str(e.get(k) or "") for k in ("family", "type", "system")).lower()

    def inside(e):
        (ax, ay, az), (bx_, by, bz) = e["bbox"]
        return bx_ > bx[0] and ax < bx[2] and by > bx[1] and ay < bx[3] and bz > z0 and az < z1

    def touch(a, b, tol=0.05):
        (a0, a1), (b0, b1) = a["bbox"], b["bbox"]
        return all(a0[k] <= b1[k] + tol and b0[k] <= a1[k] + tol for k in range(3))

    def and_join(xs):
        xs = list(xs)
        return "".join(xs) if len(xs) < 2 else ", ".join(xs[:-1]) + " and " + xs[-1]

    def name(e):
        s = e["family"] if "floor sink" in str(e["family"]).lower() else e["type"]
        return str(s).replace("Plumb_", "").replace("_TM", "").replace(" Connection", "").lower()

    els = [(disc, e) for disc, es in mep.items() for e in es if e.get("bbox") and inside(e)
           and not (disc == "HVAC" and any(k in words(e) for k in own))]
    # the elements that touch, as runs (union-find); a run with a part above the ceiling is a riser
    up = list(range(len(els)))

    def root(i):
        while up[i] != i:
            i = up[i]
        return i

    for i in range(len(els)):
        for j in range(i):
            if touch(els[i][1], els[j][1]):
                up[root(i)] = root(j)
    runs = defaultdict(list)
    for i, de in enumerate(els):
        runs[root(i)].append(de)
    risers = [r for r in runs.values() if max(e["bbox"][1][2] for _, e in r) > z1 + 0.5]
    in_riser = {id(e) for r in risers for _, e in r}
    fix = sorted(set(name(e) for _, e in els if e["kind"] == "plumbing_fixture"))
    kind_word = {"pipe": "piping", "pipe_fitting": "piping", "pipe_accessory": "piping", "duct": "ductwork",
                 "duct_fitting": "ductwork", "flex_duct": "ductwork", "air_terminal": "air terminals"}
    other = defaultdict(set)              # (discipline, what) -> its systems
    for disc, e in els:
        if e["kind"] != "plumbing_fixture" and id(e) not in in_riser:
            other[(disc, kind_word.get(e["kind"], e["kind"].replace("_", " ")))].update(
                s.strip().lower() for s in str(e.get("system") or "").split(",") if s.strip())

    def stuff(disc):
        return and_join(f"{and_join(sorted(s))} {w}".strip() for (d, w), s in sorted(other.items()) if d == disc)

    import walls as WL                    # wall bands of the linked plans (calcs/walls.py)
    st = json.load(open(os.path.join(ROOT, "data", "export_Structural.json")))

    def face(p):
        """What the room's outline is at the point p: "the wall" where a wall band of the room's level is there;
        else "the column at grid 2/E" where beams of the linked structural model frame into a grid intersection
        within 2 ft (a room-bounding column); else None (a room separation line, say). Only a wall can take a
        riser moved into it."""
        if any(WL.poly_hits_box(c, (p[0] - 0.1, p[1] - 0.1, p[0] + 0.1, p[1] + 0.1))
               for c, _ in WL.bands(room["level"])):
            return "the wall"
        gs, best = st.get("grids", []), None
        for i, g in enumerate(gs):
            for h in gs[:i]:
                (ax, ay), (ux, uy) = g["p0"][:2], (g["p1"][0] - g["p0"][0], g["p1"][1] - g["p0"][1])
                (cx, cy), (vx, vy) = h["p0"][:2], (h["p1"][0] - h["p0"][0], h["p1"][1] - h["p0"][1])
                den = ux * vy - uy * vx
                if abs(den) < 1e-9:
                    continue
                t, u = ((cx - ax) * vy - (cy - ay) * vx) / den, ((cx - ax) * uy - (cy - ay) * ux) / den
                ix, iy = ax + t * ux, ay + t * uy
                if 0 <= t <= 1 and 0 <= u <= 1 and math.hypot(ix - p[0], iy - p[1]) <= 2.0 and (
                        best is None or math.hypot(ix - p[0], iy - p[1]) < best[0]):
                    best = (math.hypot(ix - p[0], iy - p[1]), ix, iy, "/".join(sorted((g["name"], h["name"]))))
        if best and sum(math.hypot(f["loc"][k][0] - best[1], f["loc"][k][1] - best[2]) <= 0.5
                        for f in st.get("framing", []) if f.get("loc") for k in ("p0", "p1")) >= 2:
            return f"the column at grid {best[3]}"
        return None

    def riser(r):
        """(what the riser is, its text, and the nearest face of the room's outline to it: ft, its side and the
        point)"""
        es = [e for _, e in r]
        lo = [min(e["bbox"][0][k] for e in es) for k in range(3)]
        hi = [max(e["bbox"][1][k] for e in es) for k in range(3)]
        top = max(es, key=lambda e: e["bbox"][1][2])
        sysn = str(top.get("system") or "").split(",")[0].strip().lower()
        what = "stack" if any(k in sysn for k in ("sanitary", "vent", "storm", "waste")) else "riser"
        edge = [n for n, a, b, v in (("west", lo[0], hi[0], bx[0]), ("south", lo[1], hi[1], bx[1]),
                                     ("east", lo[0], hi[0], bx[2]), ("north", lo[1], hi[1], bx[3])) if a < v < b]
        # the nearest face of the room's outline (walls, columns), sampled every 0.05 ft
        near = (9e9, "", None)
        for loop in room.get("loops") or []:
            for (px, py, *_), (qx, qy, *_) in zip(loop, loop[1:] + loop[:1]):
                n_ = max(1, int(math.hypot(qx - px, qy - py) / 0.05))
                for t in range(n_ + 1):
                    x, y = px + (qx - px) * t / n_, py + (qy - py) * t / n_
                    d = math.hypot(max(lo[0] - x, 0.0, x - hi[0]), max(lo[1] - y, 0.0, y - hi[1]))
                    if d < near[0]:
                        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
                        side = (("east" if x > cx else "west") if abs(x - cx) > abs(y - cy)
                                else ("north" if y > cy else "south"))
                        near = (d, side, (x, y))
        text = (f"a {' '.join(w for w in (str(top.get('type') or '').lower(), sysn) if w)} {what} of the linked "
                f"{r[0][0] if r[0][0] == 'HVAC' else r[0][0].lower()} model rises "
                + (f"on the hood's {' and '.join(edge)} edge" if edge else "inside the hood")
                + f" (x {lo[0]:.2f} to {hi[0]:.2f}, y {lo[1]:.2f} to {hi[1]:.2f}) from "
                + ("the floor" if lo[2] <= z0 + 0.1 else f"{lo[2] - z0:.1f} ft above the floor")
                + f" up through the ceiling, to {hi[2] - z0:.1f} ft above {room['level']}")
        return what, text, near

    hvac = [e for e in mep.get("HVAC", []) if e["kind"] == "mech_equipment" and any(
        k in (str(e["family"]) + " " + str(e["type"])).lower() for k in ("hood", "kitchen", "make-up", "makeup"))]
    said, act, by = [], [], []
    if fix:
        said.append("the linked plumbing model puts the " + and_join(fix) + " in the alcove, under the hood, where the "
                    "cook line is" + (", with " + stuff("Plumbing") if stuff("Plumbing") else ""))
        act.append("Architect to confirm the kitchen layout, the cook line under the hood in the alcove, and move the "
                   + ("sinks" if all("sink" in f for f in fix) else "plumbing fixtures")
                   + " out of the alcove; plumbing to follow with their piping.")
        by += ["Architect", "Plumbing"]
    elif stuff("Plumbing"):
        said.append(f"the linked plumbing model runs {stuff('Plumbing')} through the alcove, under the hood")
        act.append("Plumbing to route its piping out of the alcove, clear of the hood and the cook line.")
        by.append("Plumbing")
    if stuff("HVAC"):
        said.append(f"the linked HVAC model runs {stuff('HVAC')} through the alcove, under the hood")
        act.append(f"HVAC to route its {stuff('HVAC')} clear of the hood and the cook line.")
        by.append("HVAC")
    for r in risers:
        what, text, (d, side, p) = riser(r)
        said.append(text)
        disc = r[0][0]
        at = face(p) if d <= 0.5 else None       # the room's outline beside it: a wall takes it, a column does not
        act.append(f"{disc} to move the {what} out of the hood's footprint"
                   + (f" or into the wall {d * 12:.0f} in to its {side} (the architect to enclose it there)"
                      if at == "the wall" else f" ({at} is {d * 12:.0f} in to its {side})" if at else "")
                   + ", or HVAC to notch the hood around it, the hood still over the cook line with its 6 in "
                   "overhang on the open sides (MC 507.4.1).")
        by += [disc] + (["Architect"] if at == "the wall" else []) + ["HVAC"]
    if not hvac:
        said.append(f"the linked HVAC model has no Type I hood, grease duct, hood exhaust fan ({fan}) or make-up air "
                    f"unit ({mua})")
        act.append(f"HVAC to add the hood, its grease duct, {fan} and {mua}, controlled as the E-202 kitchen hood note "
                   "describes.")
    # the kitchen equipment on the roof over the kitchen and the walk-in cooler (design.py KITCHEN_ROOF, the E-202
    # kitchen roof equipment note): the set puts the fan on the green roof east of the hood alcove, the make-up air unit
    # and the walk-in condensing unit by the alcove, their circuits in a chase of their own and their service receptacle
    # beside them, and the walk-in evaporator's box on a kitchen wall; the linked models have neither the chase, the
    # grease duct nor the walk-in. Why the fan is not over the alcove: the walls standing on the roof round the pocket
    # there, higher than the fan's discharge (walls.py, named by the elevator or stair shaft each closes), and the
    # operable windows under the strip east of it (NYC MC 506.3.13.3); the clearances of its outlet where the set puts
    # it (design.py kitchen_fan_clearances). The make-up air unit's airflow decides its duct smoke detector (MC 606.2.4)
    roof = {c["tag"]: c for c in kit.get("roof", [])}
    if roof:
        cu, evap = tag("condensing unit"), tag("evaporator")
        devs = json.load(open(os.path.join(ROOT, "data", "devices.json")))
        k9 = next(d for d in devs["power"] if d.get("room") == hood["room"] and d["note"].startswith(evap + " "))
        side = {0.0: "south", round(math.pi, 5): "north", round(-math.pi / 2, 5): "west",
                round(math.pi / 2, 5): "east"}[round(float(k9["rot"]), 5)]
        dd = any(f["kind"] == "DD" and f"make-up air unit {mua} " in f["note"] for f in devs["fire_alarm"])
        fan_d, cl = kit["fan"], {k: v[0] for k, v in kit["fan"]["clear"].items()}
        z_roof = WL.LEVEL_Z[kit["roof_level"]]
        near = (bx[0] - 2.0, bx[1] - 2.0, bx[2] + 2.0, bx[3] + 2.0)
        tall = [(b, w["bbox"][1][2] - z_roof) for w in WL._G.get("walls", []) if w.get("bbox")
                and w["bbox"][1][2] > z_roof + fan_d["top"] for c, b in WL._wall_rects(w)
                if b[0] <= near[2] and b[2] >= near[0] and b[1] <= near[3] and b[3] >= near[1]]
        shafts = {}
        for r in arch["rooms"]:
            if r.get("loops") and r["number"][:1] in ("E", "S") and r["number"][1:].isdigit():
                xs = [p[0] for lp in r["loops"] for p in lp]
                ys = [p[1] for lp in r["loops"] for p in lp]
                if min(xs) <= near[2] and max(xs) >= near[0] and min(ys) <= near[3] and max(ys) >= near[1]:
                    shafts[r["number"]] = (f"elevator {r['number'][1:]}" if r["number"][0] == "E"
                                           else f"stair {r['number']}")
        assert tall and shafts, "the hood RFI names the walls standing on the roof round the hood alcove"
        bulk = and_join(shafts[k] for k in sorted(shafts)) + (" bulkheads" if len(shafts) > 1 else " bulkhead")
        bulk_h = max(h for _, h in tall)
        east = roof[fan]["xy"][0] - bx[2]
        said.append(f"the set puts the hood exhaust fan {fan} on the green roof ({kit['roof_level']}) {east:.0f} ft "
                    f"east of the hood alcove, not over it: over the alcove the roof is a pocket between the {bulk}, "
                    f"{bulk_h:.0f} ft over the roof, and the parapet, and the strip of roof east of it runs above "
                    "operable windows in the north wall below, so an outlet in either would be less than 5 ft, the "
                    "least the exception of MC 506.3.13.3 allows, from the bulkhead walls or from those windows; "
                    f"where the set puts it the outlet is {cl['tall']:.1f} ft from the nearest wall standing on the "
                    f"roof higher than its discharge, {cl['low']:.1f} ft from the nearest lower one, "
                    f"{cl['window']:.1f} ft from the nearest operable window and {cl['intake']:.1f} ft from the "
                    f"make-up air unit {mua}; {mua} and the "
                    f"walk-in condensing unit {cu} stand by the alcove; each has a disconnect, a service receptacle "
                    "stands within 25 ft of them and their circuits rise from the kitchen ceiling in a chase of their "
                    "own (E-202 kitchen roof equipment note)"
                    + (f"; the set shows a duct smoke detector in the supply of {mua}, taking it as over 2,000 cfm "
                       "(E-202 hood note)" if dd else "")
                    + "; the linked models have no such chase, no grease duct and no walk-in cooler, for which the "
                    f"set assumes the evaporator {evap} junction box on the {side} wall of the kitchen at "
                    f"+{kit['k9_off'] * 12:.0f} in")
        act.append("Architect and kitchen consultant to show the walk-in cooler (size, location, door) and confirm or "
                   f"move the {evap} box; architect to provide a chase from the kitchen to the roof for the circuits "
                   "and the walk-in refrigerant piping, apart from the grease duct enclosure (the enclosure may "
                   f"contain no other ducts, piping or wiring; MC 506.3.11), and a fenced service area for {fan} on "
                   f"the green roof. HVAC to confirm {fan} there and carry the grease duct to it from the hood's "
                   "enclosure, sloped back to the hood (MC 506.3.7) with cleanouts (506.3.9), the exterior duct "
                   "vertical wherever possible and insulated or shielded where it is within 24 in of a door or window "
                   "or readily accessible to the public (506.6); the outlet to discharge up, 40 in or more above the "
                   "roof surface (506.3.13.1), not less than 10 ft horizontally from parts of the same building (the "
                   f"{bulk}, {bulk_h:.0f} ft tall, and every other wall standing on the roof), adjacent buildings and "
                   "adjacent property lines, and not less than 10 ft horizontally from and not less than 3 ft above "
                   f"air intake openings into any building, the operable windows and {mua}'s intake among them (MC "
                   "506.3.13.3), and 2 ft or more from the parapet and the planter walls, lower than its discharge "
                   f"(506.5.5). HVAC to place {mua}'s intake 10 ft or more from lot lines (MC 401.4 item 1) and 10 ft "
                   "or more horizontally from the sanitary vent in the pocket and from the fan's outlet, or 3 ft or "
                   "more below them (401.4 items 3 and 4), and to give the supply airflow of "
                   f"{mua}: over 2,000 cfm it takes the duct smoke detector the set shows (MC 606.2.4), at 2,000 cfm "
                   "or less the detector is dropped. Where the equipment cannot stand where the set puts it, HVAC and "
                   "the architect to choose the spots, and the disconnects, circuits, receptacle and detector follow.")
        by += ["Architect", "Kitchen consultant", "HVAC"]
    said.append(f"the ventless dishwasher {dw} at the ware-washing counter has no Type II hood, on the E-202 kitchen "
                "hood note's condition that its heat and moisture gain to the room is in the kitchen HVAC design")
    act.append(f"HVAC to include the heat and moisture gain of {dw} to the room in the kitchen HVAC design and "
               "confirm it, from the approved unit's data (a typical 208 V ventless door-type machine with booster "
               "gives about 3,500 Btu/h sensible and 4,300 Btu/h latent; MC 507.3).")
    by.append("HVAC")
    order = ("Architect", "Kitchen consultant", "Plumbing", "HVAC")
    return (f"Type I hood over the west alcove of cafe kitchen {hood['room']} (E-202 kitchen hood note: the cook line "
            f"{line[0]} to {line[-1]} under it, no other connection or receptacle): " + "; ".join(said) + ".",
            hood["room"], "NYC MC " + ", ".join(
                (["401.4", "506.3.7", "506.3.9", "506.3.11", "506.3.13", "506.5.5"] if roof else []) + ["506.5.6"]
                + (["506.6"] if roof else []) + ["507.2", "507.3"] + (["507.4.1"] if risers else []) + ["508.1"]
                + (["606.2.4"] if roof else [])), " ".join(act),
            " / ".join(sorted(set(by), key=lambda b: (order.index(b) if b in order else len(order), b))), "Open")


_hood = hood_rfi()
if _hood:
    issues.append((f"RFI-{n:02d}",) + _hood)
    n += 1


def body_mid(e):
    """Plan centre of the body of luminaire e of place.json (annotate.local_rect, turned as placed). The body of the
    SNW Luminaire family lies off its insertion point (local_rect: to the family's -y side), so the insertion point of
    a luminaire on a wall is behind the wall face (lighting.py wall_spot, place_body)."""
    from annotate import corners, local_rect
    c = corners(dict(e, rot=e.get("rot") or 0.0), local_rect(e))
    return sum(p[0] for p in c) / 4, sum(p[1] for p in c) / 4


def on_encl_floor(E, zf, x, y):
    """True where (x, y) is on the floor of the enclosed room E (strobes.enclosures, its floor at elevation zf) out to
    its walls: a floor point of E (strobes.in_encl: the lattice point nearest (x, y), or one next to that) is seen
    from (x, y) across no wall that bounds a space on that floor (strobes._barriers, each line run on its half width
    past both ends, as the walls that block an STA's light). The floor points of E stop strobes.EDGE short of its
    walls, so the body of a luminaire on a wall of the room, its centre a quarter of a foot off the wall face, may be
    nearest a lattice point that is not one of them; a point past a wall of E is not seen from any of them."""
    import numpy as np
    import strobes as ST
    s = ST.FLOOR_STEP
    i0, j0 = ST._lattice(x), ST._lattice(y)
    near = sorted(((i * s + s / 2, j * s + s / 2) for i in (i0 - 1, i0, i0 + 1) for j in (j0 - 1, j0, j0 + 1)
                   if (i, j) in E["cells"]), key=lambda q: math.hypot(q[0] - x, q[1] - y))
    if not near:
        return False
    b = ST._barriers(zf)
    ln = np.hypot(b[:, 2] - b[:, 0], b[:, 3] - b[:, 1])
    ux, uy = (b[:, 2] - b[:, 0]) / ln, (b[:, 3] - b[:, 1]) / ln
    ax, ay, bx, by = b[:, 0] - ux * b[:, 4], b[:, 1] - uy * b[:, 4], b[:, 2] + ux * b[:, 4], b[:, 3] + uy * b[:, 4]

    def side(px, py, qx, qy, rx, ry):           # which side of the line p-q the point r is on
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    for qx, qy in near:
        if not np.any((side(ax, ay, bx, by, x, y) * side(ax, ay, bx, by, qx, qy) < 0) &
                      (side(x, y, qx, qy, ax, ay) * side(x, y, qx, qy, bx, by) < 0)):
            return True
    return False


def passage_rfis():
    """The rooms the set takes as service passages (strobes.passages: behind a door of an exterior type of a room with
    CO detection, enclosed in the architectural model with no other door or opening: the room behind kitchen door
    102A). The door is of an exterior type, but the model shows no way on out of the room. The set takes the door as
    the way out of its room through a service passage, with its exit sign (lighting.json; no landing light, the door
    opening into the passage, lighting.exterior_exit_doors) and
    the room's luminaire (place.json, on the panel of its circuit), and leaves the room without an amber CO strobe as a
    service passage or storage room, not an area occupied on a regular basis (NFPA 720 6.5.1.2, 3.3.19; E-301 note 7).
    The architect is asked to show the door out of the room or say what the room is: a storage room takes no egress
    (BC 1016.2 item 5), so the door's exit sign goes and the room's luminaire goes to the normal power
    of the tenant (its panel, design.TENANT); a room occupied on a regular basis takes an amber CO strobe, at the
    lowest wall setting whose room size takes in the room (strobes.rating). The room's luminaires are those whose
    bodies are on its floor (body_mid, on_encl_floor): the luminaire on a wall of the room has its insertion point in
    the wall. Where lighting.json lights the room (a space whose pocket has the door) and none is found, that is an
    error; a room with no luminaire is reported in the log and the RFI says nothing of its lighting."""
    import design as D
    import strobes as ST

    def both(xs):
        xs = list(xs)
        return "" if not xs else xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]

    lt = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
    doors = {(d["params"].get("Mark") or [""])[0]: d for d in D.ARCH.get("doors", [])}
    ckt = {k: c for c in P["circuits"] for k in c.get("keys", [])}
    out = []
    for num in sorted(P.get("sta_rooms", {})):
        z, zf = LG.LEVEL_ELEV[D.ROOMS[num]["level"]], ST._floor(num)
        for E in ST.passages(num):
            m, one = both(E["doors"]), len(E["doors"]) == 1
            room = f"{D.ROOMS[num]['name'].lower().replace('é', 'e')} {num}"
            tl = sorted({doors[k]["type"] for k in E["doors"] if k in doors})
            ext = lt.get("exterior", {}).get("items", [])
            land = sorted({it["type"] for it in ext if set(it.get("doors") or []) & set(E["doors"])})
            sign = any(s["mark"] in E["doors"] for s in lt.get("exit_signs", []))
            drawn = ([f"the exit sign over {m}"] if sign else []) + \
                ([f"the type {both(land)} landing light{'s' * (len(land) > 1)} of {m}"] if land else [])
            # the room's luminaires: their bodies on its floor, the exit signs and the door's landing lights
            # (lighting.json sconces, wherever they stand) left out, as they are on the door's own list
            at_door = [(s["level"], s["x"], s["y"]) for it in ext for s in it.get("sconces") or []
                       if s.get("mark") in E["doors"]]
            lums = [e for e in P["elements"] if e["cat"] == "luminaire" and e.get("type") != "Type X" and
                    abs(LG.LEVEL_ELEV.get(e["level"], 1e9) - z) < 1.0 and on_encl_floor(E, zf, *body_mid(e)) and
                    not any(lv == e["level"] and math.hypot(e["x"] - x, e["y"] - y) < 0.5 for lv, x, y in at_door)]
            lit = sorted(s["number"] for s in lt.get("spaces", []) if s.get("count") and
                         set((s.get("pocket") or {}).get("doors") or []) & set(E["doors"]))
            assert lums or not lit, (f"COORD-01: lighting.json lights the room behind {m} (space {both(lit)}), but no "
                                     "luminaire of place.json has its body on the room's floor")
            if not lums:
                print(f"COORD-01: no luminaire in the room behind {m} (place.json), so its RFI says nothing of its "
                      "lighting")
            on = sorted({ckt[e["key"]]["panel"] for e in lums if e["key"] in ckt})
            if lums:
                drawn.append(f"the room's type {both(sorted({e['type'].replace('Type ', '') for e in lums}))} "
                             f"luminaire{'s' * (len(lums) > 1)}" + (f" on {both(on)}" if on else ""))
            gone = [s for s in drawn if not s.startswith("the room's")]
            normal = [p for p in on if p != E["panel"]]
            then = (([both(gone) + (" is" if len(gone) == 1 else " are") + " deleted"] if gone else []) +
                    ([f"the room's luminaire{'s' * (len(lums) > 1)} {'go' if len(lums) > 1 else 'goes'} to normal "
                      f"power ({E['panel']})"] if normal else []))
            cd = ST.rating(max(E["box"][2] - E["box"][0], E["box"][3] - E["box"][1]))
            issue = (f"Door{'' if one else 's'} {m} of {room} {'is' if one else 'are'} "
                     + (f"of the exterior type{'s' * (len(tl) > 1)} {both(tl)}" if tl else "of an exterior type")
                     + f", but {'it opens' if one else 'they open'} into an enclosed room of {E['ft2']:.0f} ft2 that "
                     "has no room element, and the architectural model shows no other door or opening out of that "
                     f"room. The set takes {m} as the way out of {num} through a service passage"
                     + (" (" + both(drawn) + ")" if drawn else "") + ", and the room has no amber CO strobe: a "
                     "service passage or storage room is not an area occupied on a regular basis (NFPA 720 6.5.1.2, "
                     "3.3.19; E-301 note 7).")
            act = ("Architect to show the door out of the room, or to say what the room is. If it is a storage room, "
                   f"egress cannot pass through it (BC 1016.2 item 5) and {m} "
                   + ("is no exit access door" if one else "are no exit access doors")
                   + (": " + both(then) if then else "") + ". If it is occupied on a regular basis, an amber CO "
                   f"strobe ({cd} cd, the lowest wall setting that covers the room, NFPA 720 Table 6.5.5.4.1(a)) is "
                   "added in it.")
            out.append((issue, f"{num}, behind door {m}", "BC 1013.1, 1016.2 item 5; NFPA 720 3.3.19, 6.5.1.2", act,
                        "Architect", "Open"))
    return out


for _p in passage_rfis():
    issues.append((f"RFI-{n:02d}",) + _p)
    n += 1


def heater_rfi():
    """The electric water heaters of the linked plumbing model at street level (Water Heater - Tankless, with a power
    connector) against the design's water heating (LL154: heat-pump water heaters). Each dwelling unit's heater has its
    circuit on the unit panel (design.py DU_APPL WH, placed as the unit's equipment connection), and the cafe kitchen
    has its commercial heat-pump water heater (K7) on KP-101 where the kitchen layout puts it, in place of the model's
    kitchen heater. The model's heaters in the other street-level spaces (the retail tenants, the cafe's closet 101A,
    utility 107) have no circuit: plumbing is asked for their hot-water source. Rooms from the room outlines of the
    street-level blocks, the rooms with no room element first (lighting.pockets: closet 101A)."""
    import numpy as np
    des = json.load(open(os.path.join(ROOT, "data", "design.json")))
    kit = des.get("kitchen", {})
    whk = next((k for k in kit.get("appliances", []) + kit.get("other", []) if "water heater" in k[1].lower()), None)
    mep = json.load(open(os.path.join(ROOT, "data", "export_mep.json")))["links"].get("Plumbing", [])
    top = min(z for lv, z in LG.LEVEL_Z.items() if lv.startswith(("L2", "M1")))
    heaters = [e for e in mep if "water heater" in str(e.get("family")).lower() and
               "power" in str(e.get("system")).lower() and e["bbox"][0][2] < top]

    def room_of(x, y):
        for num, pk in LG.pockets().items():
            if LG.inside(np.array([x]), np.array([y]), LG.loops_xy(num))[0]:
                return num, (pk.get("name") or "room").lower(), pk["of"]
        for num, r in LG.ROOMS.items():
            if r["level"].startswith("L1") and num not in LG.EXTERIOR_ROOMS and \
                    LG.inside(np.array([x]), np.array([y]), LG.loops_xy(num))[0]:
                return num, (r.get("name") or "room").lower(), num
        return None, None, None
    tenant = {num: t["panel"] for t in des["tenants"] for num in t["rooms"]}
    kitchen = kit.get("hood", {}).get("room")
    served, none = [], []
    for e in heaters:
        (x0, y0, _), (x1, y1, _) = e["bbox"]
        num, name, of = room_of((x0 + x1) / 2, (y0 + y1) / 2)
        if num is None:
            continue
        name = name.replace("commercial/retail", "retail").replace("café", "cafe")
        rec = (f"{name} {num}", tenant.get(of, "LP-H"), num)
        (served if whk and num == kitchen else none).append(rec)
    if not none:
        return None
    served.sort(key=lambda r: r[2])
    none.sort(key=lambda r: r[2])

    def listed(rs):
        ws = [r[0] for r in rs]
        return ws[0] if len(ws) == 1 else ", ".join(ws[:-1]) + " and " + ws[-1]
    many = len(none) > 1
    issue = ("The linked plumbing model shows electric tankless water heaters (Water Heater - Tankless, 0.6 gal; "
             "domestic cold and hot water, exhaust air and power connectors) at street level in "
             + listed(served + none) + ". The design heats water with heat-pump water heaters "
             "(LL154, SPEC-01): each dwelling unit's heater has its circuit on the unit panel (E-204 note 8)"
             + (f", and the cafe kitchen has {whk[0]} ({whk[1][0].lower() + whk[1][1:]}) on KP-101 (E-202) in place "
                "of the model's kitchen heater" if served else "")
             + ". The heater" + ("s" if many else "") + " in " + listed(none)
             + (" have" if many else " has") + " no circuit in the design.")
    act = ("Plumbing to confirm the hot-water source of those fixtures. If the heaters stay as electric point-of-use "
           "heaters, each takes a circuit and a disconnect from its space's panel ("
           + ", ".join(sorted({r[1] for r in none})) + "), added to the panel schedules and CALC-01; if a heat-pump "
           "water heater serves them, plumbing to show it.")
    return issue, "street level", "NEC 422.10, 422.31; LL154", act, "Plumbing", "Open"


_wh = heater_rfi()
if _wh:
    issues.append((f"RFI-{n:02d}",) + _wh)
    n += 1


def erv_rfi():
    """The corridor make-up air ERV that the duct smoke detectors on R2 serve (devices.json: the unit of their fan
    shutdown relay; its load in panels.json, its circuit number in the Revit export qa_panels.json where that has it):
    the linked HVAC model has no such unit, so HVAC is asked to add it and confirm the locations the set assumes."""
    fa = json.load(open(os.path.join(ROOT, "data", "devices.json")))["fire_alarm"]
    rm = next((f for f in fa if f["kind"] == "RM" and f.get("unit")), None)
    if not rm:
        return None
    u = rm["unit"]
    hvac = json.load(open(os.path.join(ROOT, "data", "export_mep.json")))["links"].get("HVAC", [])
    words = ("erv", "energy recovery ventilator", "make-up air", "makeup air")
    if any(e.get("kind") == "mech_equipment" and any(w in f"{e.get('family')} {e.get('type')}".lower() for w in words)
           for e in hvac):
        return None
    dd = [f for f in fa if f["kind"] == "DD" and "ERV" in f["note"]]     # the ERV's own (devices.py)
    pan = json.load(open(os.path.join(ROOT, "data", "panels.json")))["panels"]
    name, c = next((pd["name"], c) for pd in pan for c in pd["circuits"] if c["desc"] == u["load"])
    _q = os.path.join(ROOT, "data", "qa_panels.json")
    num = next((q["ckt"] for q in (json.load(open(_q))["circuits"] if os.path.exists(_q) else [])
                if q["panel"] == name and u["load"].startswith(q["name"])), None)
    at = " and ".join(f"({f['x']:g}, {f['y']:g})" for f in dd)
    return (f"The corridor make-up air ERV ({u['cfm']:,} cfm; panel {name}" + (f" {num}" if num else "")
            + f", {c['poles']}-pole {c['a']} A) is not in the linked HVAC model, whose air units are heat recovery "
            f"units (HRU) only. The set assumes it on the roof ({u['level']}) at ({u['x']:g}, {u['y']:g}), its load "
            f"there, beside its duct smoke detectors at {at} (return and supply air, over 2,000 cfm), with its fan "
            f"shutdown relay at ({rm['x']:g}, {rm['y']:g}) at its control panel (E-304 duct detector note).",
            u["level"],
            "NYC MC 606.2.1, 606.2.4, 606.3, 606.4",
            "HVAC to add the ERV with its return and supply ducts to the model, and confirm the locations of the "
            "unit, its duct smoke detectors and their remote test stations, so the fire alarm plan and the unit's "
            "power connection follow. Outdoors, the set takes each detector in a listed watertight (NEMA 4) duct "
            "detector housing rated for the outdoor temperatures and the relay inside the ERV's control enclosure, "
            "else in a listed weatherproof enclosure that keeps it within its listed temperature range: HVAC to "
            "confirm the ERV's control enclosure has room for the relay and the housings fit the ducts.", "HVAC",
            "Open")


_erv = erv_rfi()
if _erv:
    issues.append((f"RFI-{n:02d}",) + _erv)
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
