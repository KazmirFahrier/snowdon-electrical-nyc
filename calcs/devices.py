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


# Perimeter walks (perim): wall outlets every `spacing` ft along the outline of a room, `offset` ft into it, each on the
# wall nearest to it (wall_point, where place.py puts it). A point of the plain walk (_walk) can fall where no wall
# outlet belongs (outlet_ok): in a door opening or the swing of its leaf (walls.doors) or on the walls of a stair or
# under it (design.stair_boxes), each grown by PERIM_MARGIN; behind the room's casework read off the plans
# (design.CASEWORK, grown by PERIM_MARGIN; not where the outlets go above the counters, over_casework); in a passage,
# where a wall or counter faces the outlet nearer than PASSAGE in front of it or the floor is narrower than that along
# the wall, or within 1 ft of such a spot (the restroom corridor of cafe 101, the aisle behind its counter; not in a
# dwelling unit, whose hallways have receptacles, 210.52(H)); or within AVOID_GAP ft of the wall spot of an avoid point
# (a panel). The room keeps its outlet count, the yokes its panel's receptacle load counts (220.14(I)). The points that
# fit stay; each one that falls badly moves to the nearest spot of the parts of the outline that may hold an outlet
# (perim_parts; only in wall space 2 ft long or more, MIN_PART, as 210.52(A)(2) counts it) that is at least half the
# spacing (6 ft at most) from the others, or failing one within the spacing, AVOID_GAP from them: out of the door
# swing to the wall beside it, say. Where half of the walk or more
# falls badly, its spacing means little and all the outlets are spaced evenly along those parts instead (cafe 101,
# whose walk ran up the stair and round the restroom corridor and the counter). A moved point keeps its place in the
# list, so the receptacle circuits (6 to a circuit in list order, panels.py), the kitchen K numbers and the device
# keys of the others stay; spaced evenly, the list runs round the room in walk order. drop: boxes where the walk puts
# no outlet (a unit's bathroom, which has its own GFCI receptacle): its points there are left out and none moves in.
PERIM_MARGIN = 0.5
PASSAGE = 4.0
MIN_PART = 2.0
AVOID_GAP = 2.0
PERIM_STEP = 0.1


def _walk(num, spacing, offset):
    """The plain walk: (side index, ft along it, x, y, angle of the side) every spacing ft, the spacing carried round
    the corners, sides under 2 ft skipped, each point offset ft into the room."""
    import numpy as np
    import lighting as L
    pts = []
    loop = L.loops_xy(num)[0]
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
                if L.inside(np.array([qx]), np.array([qy]), L.loops_xy(num))[0]:
                    pts.append((i, s, qx, qy, math.atan2(uy, ux)))
                    break
            s += spacing
        carry = s - seg
    return pts


def _wall_spots(num, QX, QY):
    """wall_point for arrays of points: (x, y of the nearest point on a boundary segment of 0.5 ft or more of room num,
    that segment's start x, y, direction ux, uy and length, and the spot's distance along it)."""
    import numpy as np
    import lighting as L
    best = np.full(len(QX), np.inf)
    out = [np.zeros(len(QX)) for _ in range(8)]
    for loop in L.loops_xy(num):
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy)
            if ln < 0.5:
                continue
            t = np.clip(((QX - x0) * dx + (QY - y0) * dy) / ln ** 2, 0.0, 1.0)
            px, py = x0 + t * dx, y0 + t * dy
            d = np.hypot(QX - px, QY - py)
            m = d < best
            best = np.where(m, d, best)
            for k, v in enumerate((px, py, x0, y0, dx / ln, dy / ln, ln, t * ln)):
                out[k] = np.where(m, v, out[k])
    return out


def _narrow(loop, case, PX, PY, UX, UY, NX, NY, offset):
    """True where a wall spot (PX, PY) on a wall running (UX, UY), room side (NX, NY), is in a passage: a wall of the
    outline loop running the other way within 30 degrees, or casework, nearer than PASSAGE in front of it, or less than
    PASSAGE of floor along the wall offset ft in front of it (outline and casework)."""
    import numpy as np
    import lighting as L
    near = np.full(len(PX), np.inf)
    for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]):
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            continue
        den = NX * dy - NY * dx
        with np.errstate(divide="ignore", invalid="ignore"):
            t = ((ax - PX) * dy - (ay - PY) * dx) / den
            u = ((ax - PX) * NY - (ay - PY) * NX) / den
        hit = ((dx * UX + dy * UY) / ln < -math.cos(math.radians(30))) & (t > 0.05) & (u >= 0.0) & (u <= 1.0)
        near = np.where(hit, np.minimum(near, t), near)
    for x0, y0, x1, y1 in case:                     # slab test of the ray from the spot along the room side
        lo, hi = np.full(len(PX), -np.inf), np.full(len(PX), np.inf)
        for P, N, c0, c1 in ((PX, NX, x0, x1), (PY, NY, y0, y1)):
            flat = np.abs(N) < 1e-9
            with np.errstate(divide="ignore", invalid="ignore"):
                ta, tb = (c0 - P) / N, (c1 - P) / N
            t0, t1 = np.minimum(ta, tb), np.maximum(ta, tb)
            inside = (P > c0) & (P < c1)
            t0 = np.where(flat, np.where(inside, -np.inf, np.inf), t0)
            t1 = np.where(flat, np.where(inside, np.inf, -np.inf), t1)
            lo, hi = np.maximum(lo, t0), np.minimum(hi, t1)
        near = np.where((lo <= hi) & (hi > 0.05), np.minimum(near, np.maximum(lo, 0.0)), near)
    QX, QY = PX + NX * offset, PY + NY * offset
    run = np.zeros(len(PX))
    for sg in (1.0, -1.0):
        go, far = np.ones(len(PX), bool), np.zeros(len(PX))
        for d in np.arange(0.25, PASSAGE + 1e-9, 0.25):
            x, y = QX + sg * UX * d, QY + sg * UY * d
            go &= L.inside(x, y, [loop])
            for x0, y0, x1, y1 in case:
                go &= ~((x > x0) & (x < x1) & (y > y0) & (y < y1))
            far = np.where(go, d, far)
        run += far
    return (near < PASSAGE) | (run < PASSAGE)


def outlet_ok(num, QX, QY, offset=1.0, over_casework=False, avoid=(), drop=(), margin=PERIM_MARGIN):
    """True where a wall outlet of room num at the points (QX, QY), offset ft into the room from its wall, may go (see
    above), as an array. margin: how far the door, stair and casework boxes are grown."""
    import numpy as np
    import lighting as L
    import walls as WL
    QX, QY = np.asarray(QX, float), np.asarray(QY, float)
    level = ROOMS[num]["level"]
    loops = L.loops_xy(num)
    WX, WY, AX, AY, UX, UY, LN, T = _wall_spots(num, QX, QY)
    side = np.sign((QX - WX) * -UY + (QY - WY) * UX)
    side = np.where(side == 0, 1.0, side)
    NX, NY = -UY * side, UX * side
    ok = L.inside(QX, QY, loops)
    case = [] if over_casework else list(D.CASEWORK.get(num, []))
    g = margin
    for b in list(WL.doors(level)) + D.stair_boxes(level) + case:
        x0, y0, x1, y1 = b[0] - g, b[1] - g, b[2] + g, b[3] + g
        ok &= ~(((WX > x0) & (WX < x1) & (WY > y0) & (WY < y1)) | ((QX > x0) & (QX < x1) & (QY > y0) & (QY < y1)))
    for b in drop:
        ok &= ~((QX >= b[0]) & (QX <= b[2]) & (QY >= b[1]) & (QY <= b[3]))
    for x, y in avoid:
        sx, sy = wall_point(num, x, y)
        ok &= np.hypot(WX - sx, WY - sy) >= AVOID_GAP
    if num not in D.DU_NUMBERS:
        for d in (-1.0, -0.5, 0.0, 0.5, 1.0):
            t = np.clip(T + d, 0.0, LN)
            ok &= ~_narrow(loops[0], case, AX + UX * t, AY + UY * t, UX, UY, NX, NY, offset)
    return ok


def _runs(S, mask):
    """[(S[j], S[k])]: the runs of True in mask, by the positions S."""
    out, j = [], 0
    while j < len(S):
        if not mask[j]:
            j += 1
            continue
        k = j
        while k + 1 < len(S) and mask[k + 1]:
            k += 1
        out.append((float(S[j]), float(S[k])))
        j = k + 1
    return out


def perim_parts(num, offset=1.0, over_casework=False, avoid=(), drop=()):
    """[(side index, s0, s1)]: the parts of the sides of 2 ft or more of room num's outline where an outlet may go
    (outlet_ok) and is put on that side (its offset point is nearest that side), in wall space: a stretch of the side
    clear of the doors, stairs, casework and passages themselves (outlet_ok without margins or avoid points) MIN_PART
    ft long or more, or that runs on round a corner (to within 0.5 ft of an end of the side)."""
    import numpy as np
    import lighting as L
    loops = L.loops_xy(num)
    loop = loops[0]
    out = []
    for i in range(len(loop)):
        (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % len(loop)]
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 2.0:
            continue
        ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
        S = np.arange(0.0, seg + 1e-9, PERIM_STEP)
        PX, PY = x0 + ux * S, y0 + uy * S
        left = L.inside(PX - uy * offset, PY + ux * offset, loops)
        QX, QY = PX + np.where(left, -uy, uy) * offset, PY + np.where(left, ux, -ux) * offset
        WX, WY = _wall_spots(num, QX, QY)[:2]
        ok = outlet_ok(num, QX, QY, offset, over_casework, avoid, drop) & (np.hypot(WX - PX, WY - PY) < 0.05)
        wall = outlet_ok(num, QX, QY, offset, over_casework, (), drop, margin=0.0)
        for a, b in _runs(S, wall):
            if b - a >= MIN_PART or a <= 0.5 or b >= S[-1] - 0.5:
                out += [(i, c, d) for c, d in _runs(S, ok & (S >= a - 1e-9) & (S <= b + 1e-9))]
    return out


def perim(num, spacing, offset=1.0, over_casework=False, avoid=(), drop=()):
    """Wall outlet points (x, y, angle of the wall) of room num every `spacing` ft, `offset` ft into the room, in walk
    order: the plain walk, its points that fall where no outlet belongs moved (see above)."""
    import numpy as np
    import lighting as L
    pts = [p for p in _walk(num, spacing, offset)
           if not any(b[0] <= p[2] <= b[2] and b[1] <= p[3] <= b[3] for b in drop)]
    if not pts:
        return []
    fit = outlet_ok(num, [p[2] for p in pts], [p[3] for p in pts], offset, over_casework, avoid, drop)
    if fit.all():
        return [(x, y, a) for _, _, x, y, a in pts]
    loops = L.loops_xy(num)
    loop = loops[0]
    # the spots that may hold an outlet, every PERIM_STEP ft along the parts, in walk order: side, s, x, y, angle, and
    # the position on the parts laid end to end
    spots = []
    run = 0.0
    for i, a, b in perim_parts(num, offset, over_casework, avoid, drop):
        (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % len(loop)]
        seg = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
        S = np.arange(a, b + 1e-9, PERIM_STEP)
        PX, PY = x0 + ux * S, y0 + uy * S
        left = L.inside(PX - uy * offset, PY + ux * offset, loops)
        QX, QY = PX + np.where(left, -uy, uy) * offset, PY + np.where(left, ux, -ux) * offset
        spots += [(i, float(s_), float(qx), float(qy), math.atan2(uy, ux), run + float(s_) - a)
                  for s_, qx, qy in zip(S, QX, QY)]
        run += b - a
    assert spots and run >= len(pts) * MIN_PART, f"room {num}: {run:.1f} ft of wall for {len(pts)} outlets"
    bad = [p for p, f in zip(pts, fit) if not f]
    even = 2 * len(bad) >= len(pts)
    if even:
        # most of the walk is unusable: all the outlets evenly along the parts, as many as the walk had
        T = np.array([sp[5] for sp in spots])
        out = [spots[int(np.argmin(np.abs(T - (k + 0.5) * run / len(pts))))][:5] for k in range(len(pts))]
    else:
        # each point that falls badly: the nearest spot that may hold one and is at least spacing/2 (6 ft at most) from
        # every other outlet, by their wall spots, if there is one within the spacing; else the nearest one at least
        # AVOID_GAP from them (it stays in its wall space beside the door, say); else the spot farthest from them
        gap = min(spacing / 2, 6.0)
        SX, SY = _wall_spots(num, np.array([sp[2] for sp in spots]), np.array([sp[3] for sp in spots]))[:2]
        here = [wall_point(num, p[2], p[3]) for p, f in zip(pts, fit) if f]
        new = []
        for p in bad:
            bx, by = wall_point(num, p[2], p[3])
            clear = np.min([np.hypot(SX - hx, SY - hy) for hx, hy in here], axis=0) if here else np.full(len(SX), 1e9)
            dist = np.hypot(SX - bx, SY - by)
            far, near = np.where(clear >= gap, dist, np.inf), np.where(clear >= AVOID_GAP, dist, np.inf)
            k = int(np.argmin(far))
            if far[k] > spacing:
                k = int(np.argmin(near)) if np.isfinite(near).any() else k if np.isfinite(far[k]) else \
                    int(np.argmax(clear))
            new.append(spots[k][:5])
            here.append((SX[k], SY[k]))
        it = iter(new)
        out = [p if f else next(it) for p, f in zip(pts, fit)]
    how = "all spaced evenly" if even else "moved to the nearest wall clear of them and of the others"
    print(f"devices.py: room {num}: {len(bad)} of {len(pts)} perimeter outlets fell in a door, at a stair, in a "
          f"passage, behind casework or at a panel; {how} ({run:.1f} ft of wall may hold one)")
    return [(x, y, a) for _, _, x, y, a in out]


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


def off_walls(num, x, y, need):
    """Move a point of room num until it is at least need ft from every segment of the room's boundary. perim()
    offsets each point from the wall it walks along only, so a point near a corner can sit on the next wall: the K2
    range box was 0.22 ft from the north wall of kitchen 102 and printed on the wall line of E-202 (K7 0.23 ft, K11
    0.65 ft from the walls beside them). Each step moves the point straight away from the nearest segment."""
    import lighting as L
    import numpy as np
    loops = L.loops_xy(num)
    segs = [(a, b) for lp in loops for a, b in zip(lp, lp[1:] + lp[:1]) if math.hypot(b[0] - a[0], b[1] - a[1]) > 0.01]

    def nearest(px, py):
        best = None
        for (x0, y0), (x1, y1) in segs:
            dx, dy = x1 - x0, y1 - y0
            t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)))
            qx, qy = x0 + t * dx, y0 + t * dy
            d = math.hypot(px - qx, py - qy)
            if best is None or d < best[0]:
                best = (d, qx, qy)
        return best
    x0_, y0_ = x, y
    for _ in range(8):
        d, qx, qy = nearest(x, y)
        if d >= need - 0.01:
            break
        if d < 1e-6:
            break
        x, y = qx + (x - qx) * need / d, qy + (y - qy) * need / d
    if nearest(x, y)[0] < need - 0.01 or not L.inside(np.array([x]), np.array([y]), loops)[0]:
        print(f"devices.py: no point {need} ft clear of the walls of room {num} near ({x0_:.2f}, {y0_:.2f})")
        return x0_, y0_
    return x, y


# garage: EVSE at the four spaces nearest the EV panel, EV-capable stubs at twelve more, in the order of their distance
# from the former panel spot at door P01 (design.EV_RANK_XY), which keeps the device keys and circuits of the set


def ev_rank(xy):
    return sorted(ARCH["parking"], key=lambda p: math.hypot(p["loc"]["pt"][0] - xy[0], p["loc"]["pt"][1] - xy[1]))


spaces = ev_rank(D.EV_RANK_XY)
_near = ev_rank(D.EVP_XY)
for _k in (D.N_EVSE, D.N_EVSE + D.N_EV_CAPABLE):
    assert {id(p) for p in spaces[:_k]} == {id(p) for p in _near[:_k]}, \
        f"the {_k} garage spaces nearest EVP differ from those ranked from design.EV_RANK_XY"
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
# cafe 101: on the dining-room walls (perim: not on the stair, in the restroom corridor, at the doors or behind the
# counter, display case and back bar), 2 ft clear of the panel
kp101 = next(t["panel_xy"] for t in D.TENANT if t["panel"] == "KP-101")
for x, y, a in perim("101", 12.0, 1.0, avoid=[kp101]):
    pw("DUP", ROOMS["101"]["level"], x, y, "KP-101", "duplex receptacle, dining", "101")
# kitchen equipment connection boxes: every 5 ft around the room, 2 ft out from the walls (all of them: off_walls)
kx = [(*off_walls("102", x, y, 2.0), a)
      for x, y, a in perim("102", 5.0, 2.0, over_casework=True)[:len(D.KITCHEN) + len(D.KITCHEN_OTHER)]]
for (tag, desc, va, poles, brk), (x, y, a) in zip(D.KITCHEN, kx):
    pw("JBOX", ROOMS["102"]["level"], x, y, "KP-101", f"{tag} {desc}: {va / 1000:.1f} kW, {brk} A {poles}-pole", "102")
for (tag, desc, va, poles, brk, note), (x, y, a) in zip(D.KITCHEN_OTHER, kx[len(D.KITCHEN):]):
    # the walk-in evaporator is fed at its coil, high on the wall (8 ft); at the 2 ft default its box sat under the
    # kitchen shelving of the linked model and did not print on E-202
    kw = {"off": 8.0} if tag == "K9" else {}
    pw("JBOX", ROOMS["102"]["level"], x, y, "KP-101", f"{tag} {desc}: {va / 1000:.1f} kVA, {brk} A {poles}-pole", "102",
       **kw)
# kitchen receptacles (GFCI, 210.8(B)(2)). Those on a wall with a counter or work table of the linked model in front
# of them go above it at +44 in (E-701 detail 2: receptacle above counter); at the +18 in default they sat under the
# counters and sinks, which hid part of their symbols on E-202 (the receptacles behind the sinks on the north wall).
# The others (the north face of the core, the east wall) have no counter and stay at +18 in. KITCHEN_COUNTERS: plan
# boxes (x0, y0, x1, y1) of the north counter and sink run and the two south work tables, read from the linked model
# on E-202 (the export has no casework: design.CASEWORK); a receptacle is at a counter when its wall point is within
# 0.25 ft of one.
KITCHEN_COUNTERS = D.CASEWORK["102"]
for x, y, a in perim("102", 8.0, 1.0, over_casework=True)[::2]:
    wx, wy = wall_point("102", x, y)
    if any(x0 - 0.25 <= wx <= x1 + 0.25 and y0 - 0.25 <= wy <= y1 + 0.25 for x0, y0, x1, y1 in KITCHEN_COUNTERS):
        pw("GFCI", ROOMS["102"]["level"], x, y, "KP-101",
           "GFCI duplex, kitchen, +44 in above the counter (210.8(B)(2))", "102", off=round(44 / 12, 3))
    else:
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
    u = next(u for u in D.UNITS if u["number"] == num)
    for x, y, a in perim(num, 12.0, 1.0, drop=[b] if b else (), avoid=[u["panel_xy"]]):
        pw("DUP", "L4", x, y, f"U-{num}", "duplex receptacle, AFCI/TR (210.12, 406.12)", num)
    x, y, rot, h = BATH_REC[num]
    how = ", between the basins, horizontal" if num in BASIN2 else ""
    pw("GFCI", "L4", x, y, f"U-{num}", f"GFCI duplex receptacle, TR, bathroom{how}, +{h} in (210.8(A)(1), "
       "210.11(C)(3), 210.52(D))", num, rot=round(rot, 5), off=round(h / 12, 3), ckt="Bathroom receptacles")
    pw("PANEL", "L4", u["panel_xy"][0], u["panel_xy"][1], f"U-{num}", f"unit panel U-{num}, {u['panel_bus']} A", num)
for e in HVAC["mech_equipment"]:
    if e["level"] == "L4":
        x, y, z = e["loc"]["pt"]
        mark = e["params"]["Mark"][1]
        num = mark.replace("HRU", "")[:3]
        circ = f"U-{num}" if num.startswith("4") and num != "401" else "OP-401"
        pw("JBOX", "L4", x, y, circ, f"{mark} heat-recovery ventilator connection, 120 V 15 A", num)

# Unit 405 (enlarged unit plan E-204.2): an outlet or connection for every appliance and equipment circuit of its panel,
# at the equipment, each on its scheduled circuit (ckt, panels.py). The other L4 units are as unit 405 at their own
# appliances, on their own panels (E-204 note); their circuits stay schedule loads. Positions are from the linked
# models as E-204 shows them:
#  - kitchenette, along the east face of the core partition (x -2.073, family +Y faces +x), counter 36 in high, front
#    at about x 0 (architectural specialty equipment): refrigerator y -3.23 to -5.19, dishwasher -5.19 to -7.19, sink
#    of the kitchenette x -1.80 to -0.30, y -7.6 to -9.1, cooktop x -2.01 to -0.09, y -9.52 to -11.60;
#  - combination washer/dryer (24 in) in the north-west corner of the bathroom, against the west core wall (face
#    x -13.906), y -2.57 to -4.57;
#  - water heater of the plumbing model (mark 17) on the south wall (face y -4.26) of the closet off the entry,
#    x -5.13 to -3.63, 3.9 to 6.5 ft above the floor; its connection box is on that wall above it, facing into the
#    closet, at +84 in, in the middle of the closet (x -5.68 to -2.48), where its tag fits inside the closet. The
#    plumbing model's heater there is a 0.6 gal tankless family; the circuit is the design basis, a 50 gal heat-pump
#    water heater with a 4.5 kW element (design.py DU_APPL), and E-204 note 8 says so;
#  - not in the HVAC model: the heat-pump air handler, placed in the closet south of the shower (x -5.68 to -2.68,
#    y -10.85 to -9.27, open to the south), its connection in the south half so that its tag fits in the closet below
#    the shower partition (y -9.27 to -8.67); and the ERV, placed above the bathroom ceiling where HRU403 and HRU407
#    are in units 403 and 407 (same core: x -12.75 to -9.37, y -8.09 to -3.40 here), its junction box far enough
#    south that its tag clears the end of the washer-alcove partition (y -5.24 to -4.84).
# Countertop (210.52(C)): the counter behind the sink and the cooktop is not wall space, both standing within 12 in of
# the wall (210.52(C)(1) exception), nor is the 5 in between them (under 12 in). The one wall space, the 29 in from
# the refrigerator to the sink, above the dishwasher, gets a GFCI receptacle on each small-appliance circuit
# (210.52(B)(3)): every point within 24 in of one (210.52(C)(1)), at +44 in, 8 in above the counter (210.52(C)(3)).
# The dishwasher is cord-and-plug connected, its receptacle in the sink base beside it (422.16(B)(2): the space
# adjacent to the dishwasher's), with the disposer's; the cooktop is hardwired from a junction box in its base
# cabinet. The refrigerator, dishwasher, disposer and microwave receptacles are within 6 ft of the sink but not
# readily accessible, so their GFCI protection is at the panel (210.8(A)(7), 210.8(D); design.py
# unit_branch_circuits). The wall outlets are spaced so that each tag of E-204.2 sits beside its own symbol. A device
# given a facing is on a wall (place.py marks it, annotate.py facing): the cooktop box, between the disposer and
# microwave receptacles, is on the wall in their row, turned to face the kitchen as they do, and the water heater box
# faces into its closet, so their tags go on the room side.
K_WALL, L_WALL, FACE_E = -2.073, -13.906, -math.pi / 2
UNIT_APPL = {"405": [
    # kind, x, y, facing (rotation, on a wall; None: a free-standing box, rotation 0), inches above the floor,
    # scheduled circuit, note (place.py keeps 120 characters)
    ("DUP", K_WALL, -4.20, FACE_E, 44, "Refrigerator", "refrigerator receptacle behind the refrigerator, +44 in; "
                                                       "GFCI at the panel (210.8(A)(7))"),
    ("GFCI", K_WALL, -5.40, FACE_E, 44, "Kitchen countertop SA 1", "GFCI receptacle, TR, countertop, +44 in "
                                                                     "(210.52(B)(3), 210.52(C))"),
    ("GFCI", K_WALL, -6.70, FACE_E, 44, "Kitchen countertop SA 2", "GFCI receptacle, TR, countertop, +44 in "
                                                                     "(210.52(B)(3), 210.52(C))"),
    ("DUP", K_WALL, -7.70, FACE_E, 12, "Dishwasher", "dishwasher receptacle in the sink base beside it, +12 in "
                                                     "(422.16(B)(2)); GFCI at the panel (210.8(D))"),
    ("DUP", K_WALL, -8.90, FACE_E, 12, "Food waste disposer", "disposer receptacle in the sink base, +12 in, wall "
                                                              "switch at the counter; GFCI at the panel (210.8(A)(7))"),
    ("DUP", K_WALL, -11.00, FACE_E, 72, "Microwave and hood combination", "microwave/hood receptacle in the cabinet "
                                                                          "above, +72 in (422.16(B)(4)); GFCI at the "
                                                                          "panel"),
    ("EQ", K_WALL + 0.27, -9.75, FACE_E, 18, "Electric range (induction)", "induction cooktop 9.6 kW 208 V, hardwired, "
                                                                         "junction box in the base cabinet, +18 in; "
                                                                         "breaker lock-off (422.31(B))"),
    ("GFCI", L_WALL, -3.00, FACE_E, 44, "Laundry (washer)", "washer receptacle behind the washer/dryer, +44 in "
                                                            "(210.8(A)(10), 210.52(F))"),
    ("SP", L_WALL, -4.05, FACE_E, 44, "Clothes dryer", "dryer receptacle 30 A 125/250 V 3-pole 4-wire grounding, "
                                                       "NEMA 14-30R, +44 in; 2-pole GFCI breaker (210.8(A)(10))"),
    ("EQ", -4.00, -3.99, 0.0, 84, "Heat-pump water heater", "water heater connection, design basis 50 gal heat pump, "
                                                            "4.5 kW element, +84 in; breaker lock-off (422.31)"),
    ("EQ", -4.18, -10.55, None, 60, "Heat pump air handler", "heat-pump air handler in the closet (not in the HVAC "
                                                             "model), disconnect switch at the unit"),
    ("JBOX", -10.50, -6.40, None, 108, "Smoke/CO alarms, ERV", "ERV junction box above the bathroom ceiling (ERV not "
                                                               "in the HVAC model)"),
]}
# the appliances each outlet or connection serves, as the architectural model places them in the unit (a changed
# export shows up here): (family, x, y of the device, slack ft, True: inside the family's box, False: outside it).
# The dishwasher receptacle is beside the dishwasher, not behind it (422.16(B)(2)).
APPL_CHECK = {"405": [("Refrigerator", K_WALL, -4.20, 0.3, True), ("Dishwasher", K_WALL, -5.40, 0.3, True),
                      ("Dishwasher", K_WALL, -6.70, 0.3, True), ("Dishwasher", K_WALL, -7.70, 0.3, False),
                      ("Kitchenette - Medium", K_WALL, -7.70, 0.3, True),
                      ("Kitchenette - Medium", K_WALL, -8.90, 0.3, True),
                      ("Cook Top-4 Unit2", K_WALL, -11.00, 0.3, True),
                      ("Cook Top-4 Unit2", K_WALL + 0.27, -9.75, 0.0, True),
                      ("Washer_Dryer_Combo", L_WALL, -3.00, 0.3, True),
                      ("Washer_Dryer_Combo", L_WALL, -4.05, 0.3, True)]}
for num, rows in UNIT_APPL.items():
    u = next(u for u in D.UNITS if u["number"] == num)
    lvl = u["level"]
    loops = L.loops_xy(num)
    mine = [s for s in ARCH["specialty"] if s["level"] == lvl and
            L.inside(np.array([s["loc"]["pt"][0]]), np.array([s["loc"]["pt"][1]]), loops)[0]]
    for fam, x, y, slack, want in APPL_CHECK.get(num, []):
        boxes = [s["bbox"] for s in mine if s["family"] == fam]
        assert boxes, f"unit {num}: no {fam} in the architectural model"
        hit = any(b[0][0] - slack <= x <= b[1][0] + slack and b[0][1] - slack <= y <= b[1][1] + slack for b in boxes)
        assert hit == want, f"unit {num}: ({x}, {y}) is no longer {'at' if want else 'beside'} the {fam} of the " \
                            f"architectural model"
    for kind, x, y, rot, h, ckt, note in rows:
        assert len(note) <= 120, f"unit {num} {ckt}: note over the 120 characters place.py keeps"
        kw = dict(off=round(h / 12.0, 3), ckt=ckt)
        if rot is not None:
            kw["rot"] = round(rot, 5)
        pw(kind, lvl, x, y, u["panel"], note, num, **kw)

# Sinks (210.8(A)(7)): a receptacle installed within 6 ft of the top inside edge of a sink bowl is GFCI protected, the
# distance measured along the shortest path an appliance cord would follow without piercing a wall (210.8). The unit
# sink is part of the "Kitchenette - Medium" family: SINK_BOWL is its bowl's top inside edge in the family's own
# coordinates (E-204.2, unit 405: x -1.57 to -0.40, y -9.02 to -7.69). The cord path is taken as the straight line from
# the receptacle to the nearest point of that edge on the counter (36 in) where no wall stands between them (wall
# faces of export_glazing.json); behind a wall the cord path is longer. In a unit drawn with its appliances
# (UNIT_APPL), a general receptacle in that zone is a kitchen wall receptacle: it joins the small-appliance circuit
# with fewer outlets (210.52(B)(1)), whose breaker is GFCI (design.py). The check after it covers every unit.
GLZ = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))
LEVEL_FT = {lv["name"]: lv["elevation"] for lv in GLZ["levels"]}
SINK_BOWL = (0.48, -1.67, 1.81, -0.50)
COUNTER_FT = 3.0
RECEPTACLES = ("DUP", "GFCI", "CDUP", "SP")
SINK_NOTE = ("duplex receptacle, TR, small-appliance circuit (210.52(B)(1)); GFCI at the panel, sink within 6 ft "
             "(210.8(A)(7))")
assert len(SINK_NOTE) <= 120, "SINK_NOTE over the 120 characters place.py keeps"


def wall_faces(level, z=COUNTER_FT):
    """Both faces of every wall standing at z ft above the level, as segments (export_glazing.json)."""
    out = []
    for w in GLZ["walls"]:
        zb = LEVEL_FT.get(w["level"], 0.0) + (w.get("base_offset") or 0.0)
        if not zb <= LEVEL_FT[level] + z <= zb + (w.get("height") or 0.0):
            continue
        (xa, ya, _), (xb, yb, _) = w["pts"][0], w["pts"][-1]
        ln = math.hypot(xb - xa, yb - ya)
        if ln < 1e-6:
            continue
        nx, ny, h = -(yb - ya) / ln, (xb - xa) / ln, w["width"] / 2
        out += [((xa + nx * h, ya + ny * h), (xb + nx * h, yb + ny * h)),
                ((xa - nx * h, ya - ny * h), (xb - nx * h, yb - ny * h))]
    return out


def crosses(p, q, a, b):
    def side(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    return (side(a, b, p) > 0) != (side(a, b, q) > 0) and (side(p, q, a) > 0) != (side(p, q, b) > 0)


def sink_bowls(num, level):
    """Top inside edges of the kitchenette sink bowls in unit num: [(x0, y0, x1, y1)]."""
    loops = L.loops_xy(num)
    out = []
    for s in ARCH["specialty"]:
        px, py = s["loc"]["pt"][0], s["loc"]["pt"][1]
        if s["family"] != "Kitchenette - Medium" or s["level"] != level or \
                not L.inside(np.array([px]), np.array([py]), loops)[0]:
            continue
        c, n = math.cos(s["loc"].get("rot", 0.0)), math.sin(s["loc"].get("rot", 0.0))
        pts = [(px + c * x - n * y, py + n * x + c * y) for x in SINK_BOWL[0::2] for y in SINK_BOWL[1::2]]
        out.append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)))
    return out


def near_sink(d, bowls, faces):
    """True where receptacle d (devices.json; a perimeter receptacle goes on the wall at its nearest boundary point,
    as place.py snaps it) is within 6 ft of a sink bowl by the cord path above."""
    x, y = (d["x"], d["y"]) if "rot" in d else wall_point(d["room"], d["x"], d["y"])
    for x0, y0, x1, y1 in bowls:
        qx, qy = min(max(x, x0), x1), min(max(y, y0), y1)
        ln = math.hypot(qx - x, qy - y)
        if math.hypot(ln, COUNTER_FT - d.get("off", 1.5)) >= 6.0:
            continue
        # the receptacle is on a wall face: the path starts just off it and ends just short of the bowl edge
        ux, uy = ((qx - x) / ln, (qy - y) / ln) if ln > 1e-6 else (0.0, 0.0)
        p, q = (x + ux * 0.05, y + uy * 0.05), (qx - ux * 0.05, qy - uy * 0.05)
        if not any(crosses(p, q, a, b) for a, b in faces):
            return True
    return False


for u in D.UNITS:
    num, p = u["number"], u["panel"]
    bowls = sink_bowls(num, u["level"])
    mine = [d for d in POWER if d["circuit"] == p and d["kind"] in RECEPTACLES and d["room"] == num and
            d["level"] == u["level"]]          # the sinks of the unit story (not a loft story above them)
    if not bowls or not mine:
        continue
    faces = wall_faces(u["level"])
    ckts = {c["desc"]: c for c in D.unit_branch_circuits(u)}
    sa = sorted(c for c in ckts if c.startswith("Kitchen countertop SA"))
    for d in mine:
        if num in UNIT_APPL and d["kind"] == "DUP" and not d.get("ckt") and near_sink(d, bowls, faces):
            n_on = {c: sum(1 for e in POWER if e["circuit"] == p and e.get("ckt") == c) for c in sa}
            d["ckt"] = min(reversed(sa), key=n_on.get)
            d["note"] = SINK_NOTE
    bare = [d for d in mine if near_sink(d, bowls, faces) and d["kind"] != "GFCI" and
            "GFCI" not in ckts.get(d.get("ckt"), {}).get("prot", "")]
    assert not bare, f"unit {num}: receptacles within 6 ft of the sink without GFCI protection (210.8(A)(7)): " + \
        ", ".join(f"({d['x']}, {d['y']})" for d in bare)

# The loft story of unit 405 (lofts.DRAWN; E-204.3), on L5 above the loft floor (L5 -2'-4"), last in the list so the
# other devices keep their keys: receptacles spaced evenly along its floor line (lofts.FLOOR_LINE, from the top of the
# stair round to it again), as few as keep every point of the line within 6 ft of one (210.52(A)(1)). On a wall, a
# duplex on the wall face, 18 in to its center; along the
# guard at the open edge of the loft floor, which is wall space (210.52(A)(2)(3)), a floor box 1 ft in from the guard,
# within the 18 in that lets a floor receptacle count (210.52(A)(3)), moved along the guard as little as keeps it
# lofts.BEAM_CLEAR off the line of every beam under the floor (lofts.beams). Tamper resistant (406.12), AFCI
# (210.12(A)); they make the unit's "Receptacles 405 loft" circuits (panels.py).
import lofts as LF  # noqa: E402
LOFT_REC_FT = 1.5       # ft above the loft floor to the center of a wall receptacle (DEV_MAP "DUP" in place.py)


def loft_box(num, s):
    """Plan point of a floor box 1 ft in from the guard at s ft along the floor line of the loft of unit num."""
    x, y, _, (ux, uy) = LF.at_line(num, s)
    return x + uy * 1.0, y - ux * 1.0


for num in LF.DRAWN:
    f = LF.FLOORS[num]
    lz = D.LEVEL_ELEV[f["level"]]
    line = LF.floor_line(num)
    total = sum(sg[-1] for sg in line)
    n = math.ceil(total / 12.0)
    at = [total / n * (k + 0.5) for k in range(n)]
    beams = LF.beams(num)
    for k, s in enumerate(at):
        if LF.at_line(num, s)[2] == "wall":
            continue
        s2 = next((s + d for d in sorted({j * 0.01 * g for j in range(301) for g in (1, -1)}, key=lambda d: (abs(d), d))
                   if 0.0 <= s + d <= total and LF.at_line(num, s + d)[2] == "guard" and
                   min(LF.seg_dist(*loft_box(num, s + d), a, b) for a, b in beams) >= LF.BEAM_CLEAR), None)
        assert s2 is not None, f"loft {num}: no floor box spot clear of the beams near {s:.2f} ft along the floor line"
        at[k] = round(s2, 2)
    probe = [k * 0.25 for k in range(int(total / 0.25) + 1)] + [total]
    assert max(min(abs(p - a) for a in at) for p in probe) <= 6.0, \
        f"loft {num}: floor line point over 6 ft from a receptacle"
    for s in at:
        x, y, edge, (ux, uy) = LF.at_line(num, s)
        nx, ny = uy, -ux                    # toward the loft: right of the line's direction
        if edge == "wall":
            pw("DUP", f["level"], x, y, f"U-{num}",
               "duplex receptacle, AFCI/TR, loft story (210.12, 406.12, 210.52(A))", num,
               rot=round(math.atan2(-nx, ny), 5), off=round(f["z"] + LOFT_REC_FT - lz, 4))
        else:
            pw("FBOX", f["level"], x + nx * 1.0, y + ny * 1.0, f"U-{num}",
               "floor box, duplex receptacle, AFCI/TR, loft story, within 18 in of the guard (210.52(A)(2)(3), (A)(3))",
               num, off=round(f["z"] - lz, 4))

OUT = dict(fire_alarm=FA, power=POWER, ev_spaces=EV)
if __name__ == "__main__":
    json.dump(OUT, open(os.path.join(ROOT, "data", "devices.json"), "w"), indent=1)
    from collections import Counter
    print("FA", Counter(d["kind"] for d in FA))
    print("power", Counter((d["kind"], d["level"]) for d in POWER))
