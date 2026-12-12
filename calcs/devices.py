"""Fire alarm devices (E-301 to E-304) and power devices / equipment connections (E-2xx) for the detailed areas.

Fire alarm basis (2022 NYC Building Code, read December 2026):
  * 907.2.9 Group R-2 (21 units, units three or more stories above exit discharge): a fire alarm system
    WITHOUT alarm notification appliances, reporting to a central station; smoke detectors in each
    mechanical, electrical, transformer, telephone or similar room, in elevator machine rooms and elevator
    lobbies, and in air distribution systems per Mechanical Code 606. 907.2 exception 2: no manual fire
    alarm box in R-2 unless the Fire Department asks for one (not in a public area if provided).
  * 907.2.2 Group B (offices): occupant load well under 500 and under 100 above/below exit discharge,
    so no B-triggered system. 907.2.7 Group M (retail): fire areas under 12,000 ft2, not above the third
    story: none. 907.2.1 Group A-2 (restaurant): occupant load under 300: none.
  * 907.2.11 smoke alarms in every dwelling unit (sleeping areas, each story), hardwired with battery
    backup, interconnected; 915 carbon monoxide alarms (combination smoke/CO units used, 915.5.3).
    Photoelectric, listed to UL 217 (8th edition or later, required within 20 ft of a cooking appliance,
    907.2.11.6) and UL 2034 (915.5.3); not less than 6 ft from a cooking appliance (907.2.11.3 item 3).
  * 915.1.2 and 1 RCNY 915-01: the building has a fire alarm system and contains A-2, B and M occupancies, so
    CO detectors with sounder bases, monitored at the FACP, go in the A-2 and M spaces over the enclosed garage
    (915-01(c)(3)), each with an amber visual appliance within 10 ft (915-01(g)).
  * Sprinkler waterflow and valve supervisory switches report to the FACP (903.4); one exterior
    waterflow alarm device at the Fire Department connection (903.4.2).
  * Elevator recall (ASME A17.1 2.27.3.2) from the lobby and machine-room detectors; heat detectors in
    the hydraulic elevator machine rooms only where sprinklered (shunt trip not used for hydraulic). A landing
    open to the outdoors (the roof landings on the green roof) gets a weatherproof heat detector instead of a
    lobby smoke detector (A17.1 2.27.3.2.1 as modified by BC Appendix K; NFPA 72 21.3.9).
Run: python3 calcs/devices.py -> data/devices.json
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402

ROOT = D.ROOT
ARCH = D.ARCH
ROOMS = D.ROOMS
HVAC = json.load(open(os.path.join(ROOT, "data", "export_HVAC.json")))

LEVEL_ABOVE = {"L2": "L3", "L4": "L5"}          # loft story of the two-story units
COOKTOPS = [s for s in ARCH["specialty"] if s["family"].startswith("Cook Top")]


def centroid(num):
    return round(ROOMS[num]["pt"][0], 2), round(ROOMS[num]["pt"][1], 2)


FA = []


def fa(kind, level, x, y, note, z=None):
    FA.append(dict(kind=kind, level=level, x=round(x, 2), y=round(y, 2), note=note, z=z))


# FACP and annunciator at the residential lobby (FDNY response point), riser to every floor
lx, ly = centroid("106")
fa("FACP", "L1 - Block 37", lx + 6, ly - 12, "fire alarm control panel, central-station reporting (907.2.9)")
fa("ANN", "L1 - Block 37", lx + 6, ly - 16, "remote annunciator at the lobby entrance")
# smoke detectors: equipment rooms, machine rooms, elevator lobbies
for num, note in (("P05", "electrical/meter room"), ("P02", "elevator 1 machine room"), ("P03", "elevator 2 machine room"),
                  ("107", "L1 utility room: central inverter"), ("P04", "storage")):
    x, y = centroid(num)
    if num == "P04":
        continue
    fa("SD", ROOMS[num]["level"] if num != "107" else "L1 - Block 37", x, y, f"smoke detector, {note} (907.2.9 item 1/3)")
    if num in ("P02", "P03"):
        fa("HD", "Parking", x + 2.5, y, "heat detector, machine room (sprinklered), ASME A17.1 2.8.3")
# wall lines and widths of the linked architectural model: the hoistway wall at a landing (door_face)
GLAZ = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))


def landing_room(x, y, z):
    """The room at a landing point: its outline takes in (x, y) and its space takes in the landing floor at z (its
    level within 1.5 ft of z, or z + 1 ft inside its height); the room whose level is nearest z. None where no room
    is drawn there."""
    import numpy as np
    import lighting as L
    best = None
    for n, r in ROOMS.items():
        z0 = D.LEVEL_ELEV.get(r["level"], -1e9)
        if not (abs(z0 - z) <= 1.5 or z0 < z + 1.0 < z0 + (r.get("height") or 0.0)):
            continue
        if L.inside(np.array([x]), np.array([y]), L.loops_xy(n))[0] and \
                (best is None or abs(z0 - z) < abs(D.LEVEL_ELEV[ROOMS[best]["level"]] - z)):
            best = n
    return best


def outdoors(num):
    """A room open to the weather: its occupancy in the architectural model is Outdoor Public or Outdoor Private."""
    return bool(num) and str((ROOMS[num]["params"].get("Occupancy") or [None, ""])[1]).startswith("Outdoor")


def door_face(s, dx, dy):
    """How far the landing-side face of an elevator door's wall is from the door point along (dx, dy): the farthest of
    the door's own box and the walls of its level (data/export_glazing.json) that run along the door within 2 ft of
    its point, span it and stand above its head."""
    x, y, z = s["loc"]["pt"]
    (bx0, by0, _), (bx1, by1, _) = s["bbox"]
    face = max((cx - x) * dx + (cy - y) * dy for cx in (bx0, bx1) for cy in (by0, by1))
    for w in GLAZ["walls"]:
        (ax, ay, _), (ex, ey, _) = w["pts"][0], w["pts"][-1]
        ln = math.hypot(ex - ax, ey - ay)
        if w["level"] != s["level"] or w.get("curve") != "Line" or ln < 1.0 or w["bbox"][1][2] < z + 8.0:
            continue
        ux, uy = (ex - ax) / ln, (ey - ay) / ln
        off, t = (ax - x) * dx + (ay - y) * dy, (x - ax) * ux + (y - ay) * uy
        if abs(ux * dx + uy * dy) < 0.05 and abs(off) < 2.0 and 0.0 <= t <= ln:
            face = max(face, off + w["width"] / 2)
    return face


# elevator lobbies: a recall detector at every elevator landing (14 landings), on the landing's own level. In a lobby,
# a smoke detector 5 ft out from the door. A landing that opens onto an outdoor room (the two roof landings, on green
# roof R100: no enclosure, ceiling or roof over them) is open to the weather, below 32 F in winter, where smoke
# detectors are not suitable (NFPA 72 17.7.1.8). There the recall detector is a weatherproof heat detector, the
# "other automatic fire detector in environments not suitable for smoke detectors" of ASME A17.1 2.27.3.2.1 as
# modified by BC Appendix K, and the "other automatic fire detection" of NFPA 72 21.3.9 (2016 edition, as modified
# by BC Appendix Q: 21.3.3). It is on the hoistway wall above the door (FA_OFF in place.py: 9 ft above the level,
# over the 7 ft door), its center 0.3 ft off the wall face, and rated 194 F: sun heats the housing well above the
# outdoor air, and the rating must be at least 20 F above the highest expected ambient (NFPA 72 17.6.2.1). The device
# records its outdoor room ("outdoors"); sheetset.py writes the notes from it.
for s in ARCH["specialty"]:
    if s["family"].startswith("Elevator Door"):
        x, y, z = s["loc"]["pt"]
        rot = s["loc"].get("rot", 0.0)
        dx, dy = -math.sin(rot), math.cos(rot)
        # landing side: the side away from the hoistway (rooms E1/E2), not into the car
        hx, hy = min((ROOMS[e]["pt"] for e in ("E1", "E2")), key=lambda p: math.hypot(p[0] - x, p[1] - y))[:2]
        if (hx - x) * dx + (hy - y) * dy > 0:
            dx, dy = -dx, -dy
        room = landing_room(x + 5 * dx, y + 5 * dy, z)
        if outdoors(room):
            off = door_face(s, dx, dy) + 0.3
            fa("HD", s["level"], x + off * dx, y + off * dy,
               # within the 120 characters of SNW_DeviceNote (place.py), the code first and the room last
               f"heat detector, weatherproof, 194 F, over the door: recall (ASME A17.1 2.27.3.2.1) at the landing open "
               f"to {ROOMS[room]['name'].lower()} {room}", z=z)
            FA[-1]["outdoors"] = room
        else:
            fa("SD", s["level"], x + 5 * dx, y + 5 * dy,
               "smoke detector, elevator lobby, recall (907.2.9 item 3; ASME A17.1 2.27.3.2)", z=z)
# sprinkler floor control valves in stair S3, one on the floor landing of each level: waterflow + tamper. The floor
# landing is the end of the stair at that level's S3 door, as lighting.py stair_points() finds it: the north end on
# every level but the street level, where the S3 doors (S31A, S31B) are at the south end and on L1 - Block 43
# (el. 0.0 ft), the level of the stair's street floor. The pair at the south end mirrors the one at the north end.
import lighting as L  # noqa: E402
S3_X, S3_Y = ROOMS["S3"]["pt"][0], ROOMS["S3"]["pt"][1]
S3_LO = min(p[1] for p in L.loops_xy("S3")[0])
S3_HI = max(p[1] for p in L.loops_xy("S3")[0])
S3_DOOR = {}
for d_ in ARCH["doors"]:
    if re.match(r"^S3\d", L.door_mark(d_)) and L.door_xy(d_) and d_["level"] not in S3_DOOR:
        S3_DOOR[d_["level"]] = L.door_xy(d_)[1]
for lvl in ("Parking", "L1 - Block 43", "L2", "L3", "L4", "L5"):
    south = abs(S3_DOOR[lvl] - S3_LO) < abs(S3_DOOR[lvl] - S3_HI)
    y, dy = (S3_LO + S3_HI - S3_Y, -2) if south else (S3_Y, 2)
    fa("WF", lvl, S3_X - 2, y, "waterflow switch, floor control valve (903.4)")
    fa("TS", lvl, S3_X - 2, y + dy, "valve tamper switch (903.4)")
fa("BELL", "L1 - Block 43", 66.0, -30.0, "exterior waterflow alarm at the FDC (903.4.2)")
# duct detectors: HRUs are under 2,000 cfm (500 cfm each); corridor make-up ERV 2,400 cfm on the roof
fa("DD", "R2", 50.0, 14.0, "duct smoke detector, corridor make-up air unit > 2,000 cfm (MC 606.2.1)")
# CO detection (BC 915.1.2, 1 RCNY 915-01): A-2 and M spaces on the floor above the enclosed garage P01
for num in ("101", "102", "105", "108", "109"):
    x, y = centroid(num)
    lvl = ROOMS[num]["level"]
    fa("CO", lvl, x, y, f"CO detector with sounder base on the FACP, room {num} over garage P01 (915-01(c)(3), (f))")
    fa("STA", lvl, x + 3.0, y, f"amber CO visual appliance within 10 ft, marked CARBON MONOXIDE (915-01(g))")


def clear_of_cooktop(num, level, x, y, need=7.0):
    """Photoelectric smoke alarms not less than 6 ft (7 ft used) from a cooking appliance (907.2.11.3 item 3):
    keep the point if it is clear, else take the nearest point in the room that is. Alarms within 20 ft of a
    cooking appliance must be listed to UL 217 8th edition or later (907.2.11.6); every unit alarm is."""
    import numpy as np
    import lighting as L
    loops = L.loops_xy(num)
    tops = [c for c in COOKTOPS if c["level"] == level and c.get("bbox")
            and L.inside(np.array([c["loc"]["pt"][0]]), np.array([c["loc"]["pt"][1]]), loops)[0]]

    def gap(px, py):
        g = 99.0
        for c in tops:
            (x0, y0, _), (x1, y1, _) = c["bbox"]
            g = min(g, math.hypot(max(x0 - px, 0, px - x1), max(y0 - py, 0, py - y1)))
        return g
    if gap(x, y) >= need:
        return x, y
    xs, ys = [p[0] for p in loops[0]], [p[1] for p in loops[0]]
    X, Y = np.meshgrid(np.arange(min(xs), max(xs), 0.5), np.arange(min(ys), max(ys), 0.5))
    X, Y = X.ravel(), Y.ravel()
    ok = L.inside(X, Y, loops) & (L.dist_all(X, Y, loops) >= 1.5)
    best = min(((math.hypot(px - x, py - y), px, py) for px, py in zip(X[ok], Y[ok]) if gap(px, py) >= need),
               default=None)
    return (round(best[1], 2), round(best[2], 2)) if best else (x, y)


def entry_door(num, level):
    for d in ARCH["doors"]:
        mark = ((d["params"].get("Mark") or [None, ""])[1]) or ""
        if d["level"] == level and mark.startswith(num) and (d.get("loc") or {}).get("pt"):
            return d["loc"]["pt"][0], d["loc"]["pt"][1]
    return None


# dwelling units: photoelectric combination smoke/CO alarms listed to UL 217 (8th edition or later) and UL 2034,
# 120 V with battery, interconnected (not on the FACP)
for u in D.UNITS:
    num, lvl = u["number"], u["level"]
    x, y = clear_of_cooktop(num, lvl, ROOMS[num]["pt"][0], ROOMS[num]["pt"][1])
    fa("SCO", lvl, x, y, f"photoelectric smoke/CO alarm, UL 217 8th ed. and UL 2034, unit {num} (907.2.11.6, 915.5.3)")
    if num in D.LOFTS:
        # the loft is the unit's upper story: one alarm on that story (907.2.11.1 item 3), over the
        # corridor-side half of the unit (halfway from the entry door to the unit center)
        cx, cy = ROOMS[num]["pt"][0], ROOMS[num]["pt"][1]
        door = entry_door(num, lvl)
        lx, ly = ((cx + door[0]) / 2, (cy + door[1]) / 2) if door else (cx, cy)
        lx, ly = clear_of_cooktop(num, lvl, lx, ly)
        fa("SCO", LEVEL_ABOVE[lvl], lx, ly, f"photoelectric smoke/CO alarm, UL 217 8th ed. and UL 2034, loft story, "
                                            f"unit {num} (907.2.11.1 item 3)")

# -----------------------------------------------------------------------------------------------
# Power devices in the detailed areas
# -----------------------------------------------------------------------------------------------
POWER = []


def pw(kind, level, x, y, circuit, note, room="", **kw):
    """kw: rot (wall facing, place.py uses it as given), off (height above the level, ft) and ckt (the scheduled
    branch circuit of the panel that the device joins, panels.py)."""
    POWER.append(dict(kind=kind, level=level, x=round(x, 2), y=round(y, 2), circuit=circuit, note=note, room=room,
                      **kw))


def perim(num, spacing, offset=1.0):
    import lighting as L
    pts = []
    for loop in L.loops_xy(num)[:1]:
        n = len(loop)
        carry = spacing / 2
        for i in range(n):
            (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % n]
            seg = math.hypot(x1 - x0, y1 - y0)
            if seg < 2.0:
                continue
            ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
            s = carry
            while s <= seg:
                px, py = x0 + ux * s, y0 + uy * s
                for sg in (1, -1):
                    qx, qy = px - uy * offset * sg, py + ux * offset * sg
                    import numpy as np
                    if L.inside(np.array([qx]), np.array([qy]), L.loops_xy(num))[0]:
                        pts.append((qx, qy, math.atan2(uy, ux)))
                        break
                s += spacing
            carry = s - seg
    return pts


def wall_point(num, x, y):
    """Nearest point of room num's boundary, where place.py (wall_snap) puts a wall device, box or panel."""
    import lighting as L
    best = None
    for loop in L.loops_xy(num):
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            dx, dy = x1 - x0, y1 - y0
            if math.hypot(dx, dy) < 0.5:
                continue
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
            px, py = x0 + t * dx, y0 + t * dy
            if best is None or math.hypot(x - px, y - py) < best[0]:
                best = (math.hypot(x - px, y - py), px, py)
    return best[1], best[2]


def clear_of(num, x, y, a, avoid, gap=2.0, step=3.0):
    """Slide a perimeter device at (x, y), on a wall that runs at angle a, along that wall step ft at a time until
    its wall point is at least gap ft from the wall point of every avoid point (a panel or an EV box). place.py puts
    all of them on the wall, so two at one spot would be drawn on top of each other. It moves away from the nearest
    one, or the other way where that leaves the room."""
    import lighting as L
    import numpy as np
    ux, uy = math.cos(a), math.sin(a)
    spots = [wall_point(num, px, py) for px, py in avoid]
    for k in range(4):
        wx, wy = wall_point(num, x, y)
        near = sorted((math.hypot(wx - px, wy - py), px, py) for px, py in spots)
        if not near or near[0][0] >= gap:
            return x, y
        if k == 3:
            break
        _, px, py = near[0]
        s0 = 1.0 if (wx - px) * ux + (wy - py) * uy > 0 else -1.0
        for s in (s0, -s0):
            nx, ny = x + s * step * ux, y + s * step * uy
            if L.inside(np.array([nx]), np.array([ny]), L.loops_xy(num))[0]:
                x, y = nx, ny
                break
        else:
            break
    print(f"devices.py: no clear spot on the wall of room {num} near ({x:.2f}, {y:.2f})")
    return x, y


# garage: EVSE at the four spaces nearest the EV panel, EV-capable stubs at twelve more
spaces = sorted(ARCH["parking"], key=lambda p: math.hypot(p["loc"]["pt"][0] - D.EVP_XY[0],
                                                          p["loc"]["pt"][1] - D.EVP_XY[1]))
EV = []
for i, sp in enumerate(spaces):
    (x0, y0, _), (x1, y1, _) = sp["bbox"]
    # charger at the head of the space (the short side farthest from the drive aisle is not known: use the
    # end of the stall nearer the building edge, y extreme)
    hx = (x0 + x1) / 2
    hy = y0 + 0.75 if abs(y0) > abs(y1) else y1 - 0.75
    if i < D.N_EVSE:
        kind, note = "EVSE", f"Level 2 EVSE 32 A (40 A 2-pole circuit), space {sp['params']['Mark'][1]}"
    elif i < D.N_EVSE + D.N_EV_CAPABLE:
        kind, note = "EVCAP", f"EV-capable: 40 A circuit capacity, raceway and junction box, space {sp['params']['Mark'][1]}"
    else:
        continue
    EV.append(sp["params"]["Mark"][1])
    pw(kind, "Parking", hx, hy, "EVP", note, "P01")
# garage GFCIs keep 2 ft along the wall from the EV boxes (they were drawn on top of the P11 and P15 boxes)
ev_boxes = [(d["x"], d["y"]) for d in POWER if d["kind"] in ("EVSE", "EVCAP")]
for i, (x, y, a) in enumerate(perim("P01", 50.0, 1.0)):
    x, y = clear_of("P01", x, y, a, ev_boxes)
    pw("GFCI", "Parking", x, y, "LP-H", "GFCI duplex, garage (210.8(B))", "P01")
pw("MOTOR", "Parking", -108.0, 0.0, "MP-H", "garage exhaust fan EF-1, 5 hp, with disconnect", "P01")
pw("MOTOR", "Parking", 64.0, 38.0, "MP-H", "garage exhaust fan EF-2, 5 hp, with disconnect", "P01")
pw("MOTOR", "Parking", 48.0, -26.0, "MP-H", "domestic water booster pump set, 2 x 7.5 hp, with disconnects", "P01")
pw("MOTOR", "Parking", -60.0, -26.0, "MP-H", "duplex sump/ejector pumps, 2 x 2 hp, with control panel", "P01")
pw("DISC", "Parking", -95.0, 38.5, "HDP", "elevator 1 fused disconnect, shunt-trip not used (hydraulic)", "P02")
pw("DISC", "Parking", -1.0, 31.5, "HDP", "elevator 2 fused disconnect", "P03")

# street level: retail perimeter receptacles every 15 ft, kept 2 ft along the wall from the store's panel (one was
# drawn on top of RP-109); cafe and kitchen
for num in ("105", "108", "109"):
    panel = next(t["panel_xy"] for t in D.TENANT if t["panel"] == f"RP-{num}")
    for x, y, a in perim(num, 15.0, 1.0):
        x, y = clear_of(num, x, y, a, [panel])
        pw("DUP", ROOMS[num]["level"], x, y, f"RP-{num}", "duplex receptacle", num)
for x, y, a in perim("101", 12.0, 1.0):
    pw("DUP", ROOMS["101"]["level"], x, y, "KP-101", "duplex receptacle, dining", "101")
kx = perim("102", 5.0, 2.0)
for (tag, desc, va, poles, brk), (x, y, a) in zip(D.KITCHEN, kx):
    pw("JBOX", ROOMS["102"]["level"], x, y, "KP-101", f"{tag} {desc}: {va / 1000:.1f} kW, {brk} A {poles}-pole", "102")
for (tag, desc, va, poles, brk, note), (x, y, a) in zip(D.KITCHEN_OTHER, kx[len(D.KITCHEN):]):
    # the walk-in evaporator is fed at its coil, high on the wall (8 ft); at the 2 ft default its box sat under the
    # kitchen shelving of the linked model and did not print on E-202
    kw = {"off": 8.0} if tag == "K9" else {}
    pw("JBOX", ROOMS["102"]["level"], x, y, "KP-101", f"{tag} {desc}: {va / 1000:.1f} kVA, {brk} A {poles}-pole", "102",
       **kw)
for x, y, a in perim("102", 8.0, 1.0)[::2]:
    pw("GFCI", ROOMS["102"]["level"], x, y, "KP-101", "GFCI duplex, kitchen (210.8(B)(2))", "102")

# office 401: perimeter every 12 ft, floor boxes on a 20 ft grid, half controlled (C405.13)
import lighting as L  # noqa: E402
import numpy as np  # noqa: E402
for i, (x, y, a) in enumerate(perim("401", 12.0, 1.0)):
    pw("DUP" if i % 2 else "CDUP", "L4", x, y, "OP-401",
       "duplex receptacle" if i % 2 else "controlled duplex receptacle (C405.13, marked)", "401")
lp = L.loops_xy("401")
for x, y in L.layout(lp, "B", 20.0, 20.0, 8.0):
    pw("FBOX", "L4", x, y, "OP-401", "floor box: 1 standard + 1 controlled duplex, data", "401")

# typical residential floor L4: per-unit receptacles at 12 ft on the walls (210.52(A)), panel, HRU/ERV.
# The unit rooms take in the bathrooms. In 404, 406, 409 and 410 the bathroom is on the unit's outside walls, so the
# wall receptacles skip it (BATH, x0, y0, x1, y1 from the walls on E-204): a bathroom outlet is GFCI (210.8(A)(1)),
# on the 20 A bathroom circuit (210.11(C)(3)) and clear of the shower (406.9(C)). Each bathroom gets one GFCI
# receptacle on that circuit (BATH_REC: x, y, facing, inches above the floor to the center), on the mirror wall,
# within 3 ft of each basin (210.52(D)) and more than 3 ft from the shower: beside the mirror at +44 in. In the
# two-basin bathrooms of 403, 405, 407 and 408 (BASIN2) a receptacle beside the 54 in mirror reaches only one basin,
# and on the shower side it is within 3 ft of the shower, so the receptacle goes between the basins. The mirror comes
# down to +42 in, so it is mounted horizontally above the backsplash, below the mirror, at +40 in (a 34 in vanity
# with a 4 in backsplash; power note 5 on the plans).
BATH = {"404": (-39.12, 9.26, -30.20, 18.21), "406": (-15.50, 9.26, -5.25, 18.61),
        "409": (57.98, -7.38, 69.20, 2.24), "410": (41.74, 9.26, 50.66, 18.21)}
BATH_REC = {"403": (-35.48, -10.66, 0.0, 40), "405": (-9.13, -10.66, 0.0, 40), "407": (17.85, -10.66, 0.0, 40),
            "408": (27.69, 21.66, math.pi, 40), "404": (-30.20, 10.2, math.pi / 2, 44),
            "406": (-12.40, 9.26, 0.0, 44), "409": (57.98, 0.8, -math.pi / 2, 44),
            "410": (50.66, 10.2, math.pi / 2, 44)}
BASIN2 = ("403", "405", "407", "408")
for num in ("403", "404", "405", "406", "407", "408", "409", "410"):
    b = BATH.get(num)
    for x, y, a in perim(num, 12.0, 1.0):
        if b and b[0] <= x <= b[2] and b[1] <= y <= b[3]:
            continue
        pw("DUP", "L4", x, y, f"U-{num}", "duplex receptacle, AFCI/TR (210.12, 406.12)", num)
    x, y, rot, h = BATH_REC[num]
    how = ", between the basins, horizontal" if num in BASIN2 else ""
    pw("GFCI", "L4", x, y, f"U-{num}", f"GFCI duplex receptacle, TR, bathroom{how}, +{h} in (210.8(A)(1), "
       "210.11(C)(3), 210.52(D))", num, rot=round(rot, 5), off=round(h / 12, 3), ckt="Bathroom receptacles")
    u = next(u for u in D.UNITS if u["number"] == num)
    pw("PANEL", "L4", u["panel_xy"][0], u["panel_xy"][1], f"U-{num}", f"unit panel U-{num}, {u['panel_bus']} A", num)
for e in HVAC["mech_equipment"]:
    if e["level"] == "L4":
        x, y, z = e["loc"]["pt"]
        mark = e["params"]["Mark"][1]
        num = mark.replace("HRU", "")[:3]
        circ = f"U-{num}" if num.startswith("4") and num != "401" else "OP-401"
        pw("JBOX", "L4", x, y, circ, f"{mark} heat-recovery ventilator connection, 120 V 15 A", num)

OUT = dict(fire_alarm=FA, power=POWER, ev_spaces=EV)
if __name__ == "__main__":
    json.dump(OUT, open(os.path.join(ROOT, "data", "devices.json"), "w"), indent=1)
    from collections import Counter
    print("FA", Counter(d["kind"] for d in FA))
    print("power", Counter((d["kind"], d["level"]) for d in POWER))
