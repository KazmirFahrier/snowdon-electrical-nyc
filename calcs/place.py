"""Placement list for the Revit build -> data/place.json.

Every element the Revit model needs (luminaires, exit signs, receptacles and connections, fire alarm devices,
lighting controls, panels and equipment, and one load connection for each circuit that has no modeled device) gets a
stable key, a family/type, a level, a position, a mounting height and a rotation. Circuits refer to element keys, so
revit/py/b3_place.py places the elements and revit/py/b4_circuits.py builds the circuits and panel schedules from
this one file.   Run after panels.py:  python3 calcs/place.py
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import lighting as L  # noqa: E402
import overhead as OH  # noqa: E402  the floor under a point and the lowest thing over it (mounting heights)
import panels as P  # noqa: E402
import strobes as ST  # noqa: E402  the amber CO visual appliances: their walls, coverage and ratings
import walls as WL  # noqa: E402
# plan symbols at the size b2_families.py draws them
from annotate import FA_SHAPE, FACING, bbox, corners, local_rect, overlap  # noqa: E402

ROOT = D.ROOT
ARCH = D.ARCH
ROOMS = D.ROOMS
LT, DEV = P.LT, P.DEV
FA = DEV["fire_alarm"]
ELEMS = []
KEYS = set()
LINEAR = L.LINEAR      # photometry.LINEAR: linear bodies, turned along the room's longer side


_NP = os.path.join(ROOT, "data", "nudges.json")
NUDGE = json.load(open(_NP)) if os.path.exists(_NP) else {}


def el(key, cat, family, typ, level, x, y, off, rot=0.0, **params):
    assert key not in KEYS, key
    # Stair S2 stands in the Block 37 part of the street level, but its street door S22A is hosted on L1 - Block 43,
    # so lighting.py puts the S2 street landings and the S22A exit sign and sconce on that level. The Block 37 plan
    # shows only elements on L1 - Block 37 and the Block 43 plan starts at x 0.8 (sheetset.py AREAS), so these are
    # hosted on L1 - Block 37 at the same elevation and appear on E-102.
    if level == "L1 - Block 43" and x < 0.8:
        off += L.LEVEL_Z["L1 - Block 43"] - L.LEVEL_Z["L1 - Block 37"]
        level = "L1 - Block 37"
    # coordination moves (calcs/nudges.py); room luminaires are moved in lighting.py and panels in the panel loop. A
    # move in plan only (no dz) holds wherever the element's height is now set (LTG-01 mounting heights: a track run
    # under the beams); a move with a dz only from the height it was found at
    n = NUDGE.get(key)
    if n and not key.startswith(("ltg:", "unit_ltg:", "panel:")) and abs(n["orig"][0] - x) < 0.3 and \
            abs(n["orig"][1] - y) < 0.3 and (n["d"][2] == 0 or abs(n["orig"][2] - off) < 0.3):
        x, y, off = x + n["d"][0], y + n["d"][1], off + n["d"][2]
    KEYS.add(key)
    ELEMS.append(dict(key=key, cat=cat, family=family, type=typ, level=level, x=round(x, 3), y=round(y, 3),
                      off=round(off, 3), rot=round(rot, 4), params=params))


# Wall-mounted devices, boxes and controls are inserted on the boundary of their room (wall_snap), facing the room
# (family +Y), with the plan symbol in front of the insertion point. The boundary is not always the face of the wall:
# the garage P01 boundary runs on the centreline of the south foundation wall and the retail boundaries on the outer
# face of the storefront base, so the symbols of GFCI dev:17 and the storefront receptacles were drawn in the wall.
# off_wall moves such a symbol clear of the wall bands of the linked plan of its level (walls.py), out from its wall
# to the wall face, or along the wall, keeping it on a wall, out of the door swings it was clear of, and the point
# in front of it in its room. It runs before el(), so nudges.json keeps matching (its "orig" is the position
# place.json gives).
WALL_MOVES = []


def off_wall(key, level, room, x, y, rot, rect, log=True):
    import numpy as np
    inside = None
    if room in ROOMS or room in L.pockets():
        loops = L.loops_xy(room)
        fx, fy = -math.sin(rot) * 0.5, math.cos(rot) * 0.5

        def inside(px, py):
            return bool(L.inside(np.array([px + fx]), np.array([py + fy]), loops)[0])
    nx, ny, moved = WL.clear_of_walls(level, x, y, rot, rect, inside)
    if moved and WL.in_wall(level, round(nx, 3), round(ny, 3), round(rot, 4), rect):
        # el() keeps 3 decimals, and the first clear spot, at the face of the wall band, can fall back into the band
        # when rounded (storefront receptacle dev:72 of retail 109, on the pier by the entrance door): 0.01 ft further
        # out it stays clear
        nx, ny = nx - math.sin(rot) * 0.01, ny + math.cos(rot) * 0.01
    if log and moved is None:
        print(f"place.py: {key} is in a wall of the linked plan and no clear spot was found near it")
    elif log and moved:
        WALL_MOVES.append((key, round(nx - x, 2), round(ny - y, 2)))
    return nx, ny, moved


def control_spot(key, num, typ, cx, cy, px, py, rot):
    """A wall control goes 2.5 ft along the wall from its door (cx, cy; px, py is the door's point on the wall), which
    can pass a corner into the next wall: the LV station of 107 and the dimmer of unit 409 were drawn in the wall
    beside the door. Such a control is kept clear of the walls (off_wall) where a move of up to 0.5 ft does it, else
    it goes to the same spot on the other side of the door where that is clear of the walls and the door swing, backed
    by a wall and facing into its room, else to the nearest clear spot on either side."""
    lvl = L.room(num)["level"]
    rect = local_rect(dict(cat="control", family="SNW Lighting Control", type=typ))
    a = off_wall(key, lvl, num, cx, cy, rot, rect, log=False)
    if a[2] is False:
        return cx, cy
    mx, my = 2 * px - cx, 2 * py - cy
    b = off_wall(key, lvl, num, mx, my, rot, rect, log=False)
    for pick, x0, y0 in ((a if a[2] and math.hypot(a[0] - cx, a[1] - cy) <= 0.5 else None, cx, cy),
                         (b if b[2] is False and not WL.in_door(lvl, mx, my, rot, rect) and
                          WL.backed(lvl, mx, my, rot, rect) and in_front(num, mx, my, rot) else None, mx, my),
                         (a if a[2] else None, cx, cy), (b if b[2] else None, mx, my)):
        if pick is not None:
            WALL_MOVES.append((key, round(pick[0] - cx, 2), round(pick[1] - cy, 2)))
            return pick[0], pick[1]
    print(f"place.py: {key} is in a wall of the linked plan and no clear spot was found near it")
    return cx, cy


def along_outline(num, px, py, ux, uy, dist):
    """(x, y, rot): the point `dist` ft along the outline of room num from (px, py) on it, setting off along (ux, uy)
    (wall_snap's direction of that edge, or its reverse) and turning at the corners, and the rotation that faces a
    wall element there into the room (wall_snap)."""
    for loop in L.loops_xy(num):
        n = len(loop)
        for i in range(n):
            (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % n]
            ln = math.hypot(x1 - x0, y1 - y0)
            if ln < 1e-9 or abs((px - x0) * (y1 - y0) - (py - y0) * (x1 - x0)) / ln > 1e-3 or \
                    not -1e-3 <= ((px - x0) * (x1 - x0) + (py - y0) * (y1 - y0)) / ln <= ln + 1e-3:
                continue
            fwd = (x1 - x0) * ux + (y1 - y0) * uy > 0
            pts = loop if fwd else loop[::-1]
            k = (i + 1) % n if fwd else (n - 1 - i) % n       # index in pts of the corner ahead
            x, y, left = px, py, dist
            for _ in range(n):
                nx_, ny_ = pts[k]
                d = math.hypot(nx_ - x, ny_ - y)
                if d >= left:
                    x, y = x + (nx_ - x) * left / d, y + (ny_ - y) * left / d
                    return x, y, wall_snap(num, x, y)[2]
                x, y, left, k = nx_, ny_, left - d, (k + 1) % n
    return None


def pocket_control_spot(key, num, typ, px, py, ux, uy, keep=()):
    """The wall control of a room with no room element whose wall from its door is shorter than the 2.5 ft that
    control_spot takes along it (utility closet 101A, 2.95 by 2.1 ft): 2.5 ft along its outline from the door's point
    on it, round the corner onto the next wall, facing into the room there, on a side of the door where it is clear
    of the walls of the linked plan (off_wall, up to 0.5 ft) and of the door swing, backed by a wall: the first such
    side whose plan symbol is clear of the symbols in keep (boxes: the room's luminaires and ceiling sensors; in 101A
    the vacancy sensor is east of the luminaire, and a switch on the east wall was drawn on it), else the first such
    side. (x, y, rot), or None."""
    lvl = L.room(num)["level"]
    rect = local_rect(dict(cat="control", family="SNW Lighting Control", type=typ))
    found = []
    for sgn in (1.0, -1.0):
        at = along_outline(num, px, py, sgn * ux, sgn * uy, 2.5)
        if at is None:
            continue
        x0, y0, rot = at
        a = off_wall(key, lvl, num, x0, y0, rot, rect, log=False)
        if a[2] is None or math.hypot(a[0] - x0, a[1] - y0) > 0.5:
            continue
        x, y = (a[0], a[1]) if a[2] else (x0, y0)
        if not WL.in_door(lvl, x, y, rot, rect) and WL.backed(lvl, x, y, rot, rect) and in_front(num, x, y, rot):
            found.append((x, y, rot, bool(a[2]), x0, y0))
    clear = [f for f in found if not any(overlap(bbox(corners(dict(x=f[0], y=f[1], rot=f[2]), rect)), b)
                                         for b in keep)]
    if not found:
        return None
    x, y, rot, moved, x0, y0 = (clear or found)[0]
    if moved:
        WALL_MOVES.append((key, round(x - x0, 2), round(y - y0, 2)))
    return x, y, rot


def outline_gap(num, x, y):
    """Distance from (x, y) to the outline of room num."""
    best = None
    for loop in L.loops_xy(num):
        for i in range(len(loop)):
            (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % len(loop)]
            dx, dy = x1 - x0, y1 - y0
            ln2 = dx * dx + dy * dy
            t = 0.0 if ln2 < 1e-12 else max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / ln2))
            d = math.hypot(x - x0 - t * dx, y - y0 - t * dy)
            best = d if best is None else min(best, d)
    return best


def room_dims(num):
    loops = L.loops_xy(num)
    xs = [p[0] for p in loops[0]]
    ys = [p[1] for p in loops[0]]
    return max(xs) - min(xs), max(ys) - min(ys)


def wall_snap(num, x, y):
    """Nearest point on the room boundary and the rotation that turns the family's +Y toward the room."""
    best = None
    for loop in L.loops_xy(num):
        n = len(loop)
        for i in range(n):
            (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % n]
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy)
            if ln < 0.5:
                continue
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (ln * ln)))
            px, py = x0 + t * dx, y0 + t * dy
            dist = math.hypot(x - px, y - py)
            if best is None or dist < best[0]:
                best = (dist, px, py, dx / ln, dy / ln)
    _, px, py, ux, uy = best
    # inward normal: test both sides
    import numpy as np
    loops = L.loops_xy(num)
    nx, ny = -uy, ux
    if not L.inside(np.array([px + nx * 0.5]), np.array([py + ny * 0.5]), loops)[0]:
        nx, ny = -nx, -ny
    return px, py, math.atan2(-nx, ny), (nx, ny), (ux, uy)


def in_front(num, x, y, rot, d=0.5):
    """True when the point d ft in front of a wall element (its family +Y) is inside room num."""
    import numpy as np
    return bool(L.inside(np.array([x - math.sin(rot) * d]), np.array([y + math.cos(rot) * d]), L.loops_xy(num))[0])


# the floor an element is measured from (lighting.py floor_ref, also the LTG-01 mounting table's)
ROOMS_ON, FLOOR_SUNK, floor_ref = L.ROOMS_ON, L.FLOOR_SUNK, L.floor_ref


def encl(num):
    """The params of an element in a room with no room element (lighting.py POCKET, pocket_rooms): encl, that room,
    which its label keeps to (annotate.py encl_of; place.json pockets)."""
    return {"encl": num} if num not in ROOMS and num in L.pockets() else {}


def room_floor(num):
    """The floor of room num (elevation): its level plus its Base Offset; a room with no room element, the floor of
    the room its door opens from (lighting.py pocket_rooms)."""
    if num not in ROOMS and num in L.pockets():
        return L.pockets()[num]["floor"]
    return L.daylight.room_base(ROOMS[num], L.LEVEL_ELEV)


def body(e):
    """(plan rectangle in the element's axes, height of its body above the insertion point) of a placed element."""
    if e["cat"] == "luminaire":
        return local_rect(e), L.LUM[e["type"].replace("Type ", "")]["D"]
    if e["cat"] == "fa":
        return local_rect(e), OH.FA_DEPTH[FA_SHAPE.get(e["type"], "round")]
    return local_rect(e), OH.CONTROL_DEPTH


def out_rect(e):
    """The plan rectangle of the part of an element that stands out of its wall: a semi-flush device (params recess,
    ft: the FACP in its trim ring, devices.py FACP_RECESS) has the back of its body that far into the wall."""
    r = local_rect(e)
    return (r[0], r[1] + e["params"].get("recess", 0.0), r[2], r[3])


# ------------------------------------------------------------------------------------------------ luminaires
# Mounting heights (LTG-01): lighting.py sets each luminaire's height above the floor under it, or lower where what
# is over it is lower (mounts: floor, h, and "off", the offset above the level the element is placed on); place.py
# takes that offset. A layout without mounts keeps the space's one height above its level.
EM = P.EM_EVERY
# the luminaires of the rooms lit from their wall (lighting.py POCKET_ROOMS wall: service passage 102A, its stair
# luminaire G on its wall as on the stairs), checked and drawn as the other wall luminaires (WALL_KEYS)
POCKET_WALL = tuple(f"ltg:{s['number']}:" for s in LT["spaces"] if (s.get("pocket") or {}).get("wall"))
for s in LT["spaces"]:
    num, t = s["number"], s["type"]
    rot = s.get("rot")
    if rot is None:
        rot = 0.0
        if t in LINEAR:
            w, h = room_dims(num)
            rot = math.pi / 2 if h > w else 0.0
    mts = s.get("mounts") or [dict(off=s["mount_ft"])] * len(s["points"])
    for i, ((x, y), m) in enumerate(zip(s["points"], mts)):
        el(f"ltg:{num}:{i}", "luminaire", "SNW Luminaire", f"Type {t}", s["level"], x, y, m["off"], m.get("rot", rot),
           SNW_Emergency=1 if num in EM and i % EM[num] == 0 else 0, **encl(num))
for u in LT["units"]:
    # level and height of each (lighting.py unit_layout, unit_mount): the unit story on its level, the loft of unit 405
    # on L5; each on the furred ceiling or the structure over it, or a pendant 8'-6" above its floor in a two-story
    # space
    for i, (x, y) in enumerate(u["points"]):
        lvl, off = u["mount"][i] if "mount" in u else ("L4", 8.5)
        el(f"unit_ltg:{u['number']}:{i}", "luminaire", "SNW Luminaire", f"Type {u['type']}", lvl, x, y, off)

# The dwelling unit luminaires (SETTLE), which lighting.py mounts by their own rule (unit_mount), are checked here
# against the same rule as the others: where the body would reach above what is over it, it is lowered until its top
# is at the underside (none is: SETTLED, printed below).
HEIGHT_TOL = 0.02
SETTLE = ("unit_ltg:",)
SETTLED = []


def centre(e, rect):
    pts = OH.foot(e["x"], e["y"], e["rot"], rect)
    return pts, sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


for e in [e for e in ELEMS if e["key"].startswith(SETTLE)]:
    rect, depth = body(e)
    pts, cx, cy = centre(e, rect)
    z = L.LEVEL_Z[e["level"]] + e["off"]
    fz, _ = OH.floor_at(cx, cy, floor_ref(e["level"], cx, cy))
    head, what = OH.head_at(cx, cy, fz, pts)
    if head is not None and z + depth > head + HEIGHT_TOL:
        e["off"] = round(head - depth - L.LEVEL_Z[e["level"]], 3)
        SETTLED.append((e["key"], round(head - depth - z, 2), what))

# The ceiling of each room, for its ceiling devices (the ceiling fire alarm devices below, the occupancy sensors;
# daylight.ps_mount for the photosensors; overhead.ceiling_at, on_ceiling): a ceiling of the model over the device
# where there is one; else the structure, the underside of the deck or slab over the device between the beams and
# joists, as in every room the architectural model leaves open to the structure (cafe 101, kitchen 102 and the stores
# 105, 108 and 109 among them: their luminaires are pendants, chain-hung or track). Either way the device moves off
# a beam or joist, and off the linked ducts and pipes (overhead.MEP_CLEAR), where it would be on one (on_ceiling).
# There is no typical ceiling: in a dwelling unit a smoke or CO alarm is on the furred ceiling over it where there is
# one, else on the deck or slab.


def spot_ok(level, room, rect, keep=None):
    """Where a ceiling device may move to come clear of a beam or joist: its body inside its room (where it has one)
    and out of the walls of the linked plan of its level; for a dwelling unit alarm (devices.py alarm_spot: keep), its
    body inside the outline it stays in (the loft floor it is under or over) and its center clear of the areas it
    keeps out of (boxes [x0, y0, x1, y1, ft]: the cooktop's area of exclusion, the doors inside the unit, the
    partitions of its story, so it stays in the unit's main space)."""
    loops = L.loops_xy(room) if (room in ROOMS and ROOMS[room].get("loops")) or room in L.pockets() else None
    keep = keep or {}
    within, avoid = keep.get("within"), keep.get("avoid", [])

    def ok(x, y):
        if WL.in_wall(level, x, y, 0.0, rect):
            return False
        c = OH.foot(x, y, 0.0, rect, shrink=0.0)
        cx, cy = np.array([p[0] for p in c]), np.array([p[1] for p in c])
        if within and not L.inside(cx, cy, within).all():
            return False
        if any(math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1)) < d - 1e-6
               for x0, y0, x1, y1, d in avoid):
            return False
        return loops is None or bool(L.inside(cx, cy, loops).all())
    return ok


CEILING_MOVES = []      # (key, dx, dy, the linked MEP it moved off: "" where it moved off a beam or joist only)

# stair luminaires (LTG-01): one at every floor landing and every intermediate landing, all on LP-EM, each STAIR_MOUNT
# above its landing or lower where what is over it is lower (z_off above the level it is listed with)
for s in LT["stairs"]:
    for p in s.get("points", []):
        el(f"stair:{s['number']}:{p['level']}:{p['i']}", "luminaire", "SNW Luminaire", "Type G", p["level"], p["x"],
           p["y"], p["z_off"], p["rot"], SNW_Emergency=1)
# display track heads (LTG-01 TRK), spaced along each track run; a run is at one height (lighting.py accent)
for a in LT["accent"]:
    i = 0
    for r in a.get("runs", []):
        rot = math.atan2(r["y1"] - r["y0"], r["x1"] - r["x0"])
        for _ in range(r["heads"]):
            x, y = a["points"][i]
            el(f"trk:{a['number']}:{i}", "luminaire", "SNW Luminaire", "Type E", a["level"], x, y,
               r.get("off", a["mount_ft"]), rot, SNW_Emergency=0)
            i += 1

# exit signs (lighting.json, BC 1013.1): over the stair doors on every level, at the exterior exit doors at street
# level, and a directional sign at the head of the cafe stair on M1; 7.5 ft above the floor at the door, or 2 in over
# the head of a taller door's frame, never under that head (lighting.py sign_over_door, "off" above the sign's level)
EXITS = LT["exit_signs"]
for k, e in enumerate(EXITS):
    note = dict(SNW_DeviceNote="DIRECTIONAL EXIT SIGN, CHEVRON TOWARD THE CAFE STAIR") \
        if e.get("kind") == "directional" else {}
    el(f"exit:{k}", "luminaire", "SNW Luminaire", "Type X", e["level"], e["x"], e["y"], e.get("off", 7.5), e["rot"],
       SNW_Emergency=1, **note)

# exterior luminaires (LTG-01 exterior allowance): bollards, canopy downlights, entrance sconces. Each is placed on the
# level of its room (lighting.py EXT_MOUNT) at its own offset: its height above the floor under it (the walk, bed,
# deck, stage or seating step), as lighting.json exterior "mounts" gives it
EXT_GROUPS = {"Pocket park": ("park", "L1 - Block 35", "J", 0.0), "Green roof": ("roof", "Green Roof Hardscape", "J", 0.0),
              "covered dining": ("canopy", "L1 - Block 35", "B", 9.0), "Bandstand": ("band", "Green Roof Hardscape", "J", 0.0)}
EXT_KEYS = {}
for label, (grp, lvl, typ, off) in EXT_GROUPS.items():
    EXT_KEYS[label] = []
    lvl = LT["exterior"].get("levels", {}).get(grp, lvl)
    typ = LT["exterior"].get("types", {}).get(grp, typ)
    mts = LT["exterior"].get("mounts", {}).get(grp) or [dict(off=off)] * len(LT["exterior"]["points"][grp])
    for i, ((x, y), m) in enumerate(zip(LT["exterior"]["points"][grp], mts)):
        k = f"ext:{grp}:{i}"
        el(k, "luminaire", "SNW Luminaire", f"Type {typ}", lvl, x, y, m["off"])
        EXT_KEYS[label].append(k)
# type K landing sconces beside the exterior exit doors, clear of the exit signs (lighting.py entrance_sconces), 8 ft
# above the ground or landing outside the door, or lower under a lower soffit
EXT_KEYS["entrances"] = []
for i, s in enumerate(LT["exterior"]["items"][-1]["sconces"]):
    k = f"ext:ent:{i}"
    el(k, "luminaire", "SNW Luminaire", "Type K", s["level"], s["x"], s["y"], s.get("off", 8.0), s["rot"],
       SNW_Emergency=1)
    EXT_KEYS["entrances"].append(k)

# ------------------------------------------------------------------------------------------------ linked MEP
# OPEN4, the linked HVAC and plumbing models (data/export_mep.json, overhead.MEP): no element's body is in a duct,
# pipe, fitting, terminal or piece of equipment, and every luminaire, every ceiling device and every element whose
# body is HIGH or more above the floor under it keeps overhead.MEP_CLEAR from all of them. lighting.py hangs the
# luminaires lower or moves them (LTG-01), on_ceiling moves the ceiling devices, devices.py sets the sign outlets and
# show-window receptacles clear (mount), co_clear keeps the wall CO devices clear; a junction box or equipment
# connection HIGH or more up (the HRU, ERV and water heater connections) moves here by up to MEP_SLIDE ft to the
# nearest spot where it is clear, along its wall where it is on one, else in plan, out of the walls of the plan, in
# its room and clear of the other elements (mep_slide). A lower device or box moves the same way only where its body
# is in an MEP body (an EV box in a garage drain's fitting, a receptacle in a sanitary stack), to where it clears it
# by MEP_CLEAR. The check after the mounting height check stops the build on any that is left; an element under HIGH
# within MEP_CLEAR of a pipe or duct (a receptacle beside a sink's drain) is listed there, not moved, and none may be
# in one. The one exception is a receptacle in a sink base (SINK_BASE: the disposer and dishwasher receptacles of a
# unit kitchen, 422.16(B)(1) and (2)): it is under the sink among its trap and supplies, inside the body of the
# plumbing model's sink connection, as designed; it is listed, not moved.
HIGH = OH.MEP_HIGH      # ft: an element whose body is this high or more above the floor under it keeps MEP_CLEAR
MEP_SLIDE = 3.0         # ft: the farthest a device or box moves to come clear of the linked MEP
MEP_MOVES = []          # (key, dx, dy, what it moved off)
SINK_BASE = "in the sink base"      # devices.py note of a receptacle in a sink base (see above)


def sink_base(note):
    """A receptacle in a sink base, by its device note (devices.py): inside the sink connection of the plumbing model
    by design (see above)."""
    return SINK_BASE in (note or "")


def mep_slide(key, level, room, x, y, off, rot, rect, depth, wall):
    """(x, y) of a device or box of HIGH or more above its floor, moved off the linked MEP it is within MEP_CLEAR of,
    or of a lower one whose body is in an MEP body (see above); its own spot where it is clear, or lower than HIGH and
    in none. A wall one slides along its wall (still backed by it, facing its room); another moves in plan. The spot is
    out of the walls of the plan, in its room where it has one, clear of the linked MEP by MEP_CLEAR and of the bodies
    of the elements placed so far."""
    z = L.LEVEL_Z[level] + off
    fz = OH.floor_at(x, y, floor_ref(level, x, y))[0]
    pts = OH.foot(x, y, rot, rect, shrink=0.0)
    hits = OH.mep_hits(pts, z, z + depth, OH.MEP_CLEAR if z - fz >= HIGH - HEIGHT_TOL else 0.0)
    if not hits:
        return x, y
    loops = L.loops_xy(room) if room in ROOMS and ROOMS[room].get("loops") else None
    ux, uy = math.cos(rot), math.sin(rot)
    n = int(round(MEP_SLIDE / 0.25))
    if wall:
        steps = sorted(((abs(k), k * ux * 0.25, k * uy * 0.25) for k in range(-n, n + 1) if k), key=lambda s: s[0])
    else:
        steps = sorted((i * i + j * j, i * 0.25, j * 0.25) for i in range(-n, n + 1) for j in range(-n, n + 1)
                       if 0 < i * i + j * j <= n * n)
    box = WL.sym_corners

    def free(px, py):
        c = OH.foot(px, py, rot, rect, shrink=0.0)
        if WL.in_wall(level, px, py, rot, rect) or (wall and not WL.backed(level, px, py, rot, rect)):
            return False
        # in its room: the footprint drawn in a hair (foot), as a wall device's back edge is on the room's outline
        ci = OH.foot(px, py, rot, rect)
        if loops is not None and not L.inside(np.array([p[0] for p in ci]), np.array([p[1] for p in ci]), loops).all():
            return False
        if OH.mep_hits(c, z, z + depth):
            return False
        mine = box(px, py, rot, rect)
        for o in ELEMS:
            if o["level"] not in L.LEVEL_Z or abs(o["x"] - px) > 6.0 or abs(o["y"] - py) > 6.0 or \
                    o["params"].get("Comments") == "SCHEDULE LOAD":
                continue
            orect, odepth = body(o)
            oz = L.LEVEL_Z[o["level"]] + o["off"]
            if oz < z + depth and z < oz + odepth and WL.polys_hit(mine, box(o["x"], o["y"], o["rot"], orect), 0.01):
                return False
        return True
    for _, dx, dy in steps:
        if free(x + dx, y + dy):
            MEP_MOVES.append((key, round(dx, 2), round(dy, 2), OH.mep_text(hits, fz)))
            return round(x + dx, 3), round(y + dy, 3)
    return x, y                 # left where it is: the check below lists it and stops the build


# ------------------------------------------------------------------------------------------------ devices
DEV_MAP = {"DUP": ("SNW Wiring Device", "Duplex", 1.5), "GFCI": ("SNW Wiring Device", "GFCI", 1.5),
           "CDUP": ("SNW Wiring Device", "Controlled", 1.5), "FBOX": ("SNW Wiring Device", "Floor box", 0.0),
           "EVSE": ("SNW Load Connection", "EVSE", 4.0), "EVCAP": ("SNW Load Connection", "EV-capable box", 5.0),
           "MOTOR": ("SNW Load Connection", "Motor connection", 2.0),
           "DISC": ("SNW Load Connection", "Disconnect", 5.0),
           # dwelling-unit appliances (devices.py UNIT_APPL): hardwired equipment, and the 30 A dryer receptacle, a
           # receptacle symbol on the wall like the wiring devices (b2_families.py)
           "EQ": ("SNW Load Connection", "Equipment connection", 2.0),
           "SP": ("SNW Load Connection", "Special purpose receptacle", 3.5),
           # the sign outlet box over each tenant entrance (600.5(A)) and the show-window receptacles (210.62):
           # devices.py gives each its facing and height (rot, off), checked below (SIGN_FAIL)
           "SIGN": ("SNW Load Connection", "Junction box", 9.0), "SWR": ("SNW Wiring Device", "Duplex", 9.0)}
WALL_RCPT = ("Special purpose receptacle",)      # SNW Load Connection types drawn from the wall face, not centred
for i, d in enumerate(DEV["power"]):
    if d["kind"] == "PANEL":
        continue
    if d["kind"] == "JBOX":
        kitchen = d["circuit"] == "KP-101"
        fam, typ, off = "SNW Load Connection", "Equipment connection" if kitchen else "Junction box", 2.0 if kitchen else 9.0
    else:
        fam, typ, off = DEV_MAP[d["kind"]]
    rot, x, y = d.get("rot", 0.0), d["x"], d["y"]
    off = d.get("off", off)
    room = d.get("room")
    # a device that comes with its facing (unit bathroom GFCI, devices.py BATH_REC) is on an inner wall of its room:
    # snapping it to the room boundary would move it to the outside wall
    wall = "rot" in d
    if "rot" not in d and room in ROOMS and d["kind"] in ("DUP", "GFCI", "CDUP", "EVSE", "EVCAP", "DISC", "SP"):
        try:
            x, y, rot, (nx, ny), _ = wall_snap(room, d["x"], d["y"])
            wall = True
            if fam == "SNW Load Connection" and typ not in WALL_RCPT:
                # surface-mounted boxes: the family body is centered on its origin, so pull it off the wall or
                # column face by half its depth (COORD-01: EVSE were half inside the garage columns)
                x, y = x + nx * 0.27, y + ny * 0.27
        except Exception:
            rot = 0.0
    rect = local_rect(dict(cat="device", family=fam, type=typ))
    if room in ROOMS and typ in FACING:
        x, y, _ = off_wall(f"dev:{i}", d["level"], room, x, y, rot, rect)
    elif room in ROOMS and fam == "SNW Load Connection" and WL.in_wall(d["level"], x, y, rot, rect):
        # an equipment, motor or junction box connection keeps its rotation (0 unless devices.py gives one), but its
        # symbol is kept out of the walls the same way: the facing devices.py gives, else that of the nearest wall
        # of its room (wall_snap), only gives the way out
        try:
            way = d["rot"] if "rot" in d else wall_snap(room, x, y)[2]
            x, y, _ = off_wall(f"dev:{i}", d["level"], room, x, y, way, rect)
        except Exception as ex:
            print(f"place.py: dev:{i} ({typ}) not moved out of the walls: {ex}")
    # off the linked MEP where it is HIGH or more up, or out of an MEP body it is in where it is lower (the sign outlets
    # and show-window receptacles are set clear of it by devices.py and stay where it puts them: SIGN_CHECKED; a
    # receptacle in a sink base stays among the sink's connections: SINK_BASE)
    if d["kind"] not in ("SIGN", "SWR") and not sink_base(d["note"]):
        x, y = mep_slide(f"dev:{i}", d["level"], room, x, y, off, rot, rect, OH.CONTROL_DEPTH, wall)
    # wall=1: on a wall, family +Y toward the room it serves (a facing from devices.py, or snapped here); annotate.py
    # puts its tag on that side. b3_place.py does not read it.
    el(f"dev:{i}", "device", fam, typ, d["level"], x, y, off, rot, SNW_DeviceNote=d["note"][:120],
       **({"wall": 1} if wall else {}))

# ------------------------------------------------------------------------------------------------ fire alarm
# Heights above the floor under the device (floor_ref, then overhead.floor_at for a raised floor). The ceiling devices
# (FA_CEILING: spot smoke and heat detectors, the dwelling unit smoke/CO alarms) go on the ceiling of their room
# (overhead.ceiling_at, on_ceiling), the top of the body at it: NFPA 72 (2016) puts spot smoke detectors on the ceiling
# or on a sidewall within 12 in of it (17.7.3.2.1) and smoke alarms on the ceiling or on a wall no farther than 12 in
# from it (29.8.3.3), and spot heat detectors go on the ceiling or 4 to 12 in down a sidewall (17.6.3.1.3.1). The
# ceiling of the room is a ceiling of the model over the device, else the structure: the deck or slab between the
# beams and joists (17.7.3.2.4.2), moved off a beam or joist line, and off the linked ducts and pipes, where needed
# (spot_ok: in its room, clear of the walls and, for a unit alarm, of the areas devices.py keeps it out of). The CO
# detectors and their amber visual appliances (FA_WALL) are wall devices, placed with the panels in (wall_pairs,
# below). The others are FA_OFF above that floor, or lower where what is over them is lower: among them the
# weatherproof heat detectors of the two roof landings open to the outdoors (devices.py 'outdoors'), on the hoistway
# wall over the elevator door with nothing over them (wall=1), and the smoke detector of BC 907.4.1 on the wall above
# the FACP in the lobby 106 atrium (devices.py: a ceiling detector with a facing, rot, goes on its wall). The heat
# detectors of the hoistway pits (devices.py PIT_HD) are their own height ("off", ft) above the pit floor ("floor", ft
# elevation: no pit slab is modeled), on the side wall of the pit.
FA_OFF = {"SD": 9.0, "HD": 9.0, "SCO": 8.5, "DD": 1.0, "WF": 7.0, "TS": 7.0, "FACP": 2.0, "ANN": 4.6, "BELL": 10.0}
FA_CEILING = ("SD", "HD", "SCO")
REG_GAPS = []           # (key, plan ft from the nearest supply register of its story): the dwelling unit alarms
FA_WALL = ("CO", "STA")
# A device devices.py gives a facing (rot) hangs on that wall, facing its room: the monitor module of the kitchen hood's
# fire-extinguishing system (MM) on the wall over the system's release cabinet, FA_OFF above the floor as the tamper
# switches, or lower where what is over it is lower. It is drawn on its wall (wall=1, as the outdoor heat detectors:
# annotate.py puts the tag on the room side) with its body turned to the room (rot), set after el below.
FA_OFF["MM"] = 6.5
# The others devices.py hangs on a wall with a facing: the FACP, its NAC power supply (NPS) and the annunciator on the
# east wall of lobby 106, the ANN 4.6 ft up so its 0.8 ft body is centered 60 in above the floor (E-701.2) and the NPS
# with its top level with the FACP's (5 ft); the sprinkler waterflow and tamper switches on the walls of a stair S3
# landing, both 7 ft (84 in) up, the headroom of a means of egress (NYC BC 1003.3.1); the control relays (RM) of the
# elevator recall by each controller, 4 ft up. The ERV's relay on the roof stands at the unit, 4 ft up as well.
FA_OFF["NPS"] = 5.0 - OH.FA_DEPTH[FA_SHAPE["NPS"]]
FA_OFF["RM"] = 4.0
for i, f in enumerate(FA):
    e = dict(cat="fa", family="SNW Fire Alarm Device", type=f["kind"])
    rect, depth = body(e)
    x, y, lvl = f["x"], f["y"], f["level"]
    room = L.room_at(lvl, x, y)
    if f["kind"] in FA_CEILING and not f.get("outdoors") and "rot" not in f:
        m = OH.on_ceiling(x, y, rect, floor_ref(lvl, x, y), depth, ok=spot_ok(lvl, room, rect, f.get("keep")),
                          outdoor=room in L.DAYLIGHT_OUTDOOR, h=FA_OFF[f["kind"]])
        if m["moved"]:
            CEILING_MOVES.append((f"fa:{i}", round(m["x"] - x, 2), round(m["y"] - y, 2), m["off"]))
        x, y, z = m["x"], m["y"], m["z"]
        # a dwelling unit alarm, moved or not, keeps every keep-out of devices.py alarm_spot: the cooktop, the doors
        # inside the unit and the partitions of its story (it is in the main space, not behind a door)
        assert all(math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1)) >= d - 1e-6
                   for x0, y0, x1, y1, d in (f.get("keep") or {}).get("avoid", [])), \
            f"fa:{i} ({f['note'][:60]}) at ({x}, {y}) is in an area it keeps out of"
        # and 36 in from every supply register of its story, out of their direct airflow (NFPA 72 29.8.3.4(6), E-301
        # note 6: the supply grilles and diffusers of the linked HVAC model, devices.py supply_zones, the airflow
        # among the areas above)
        regs = (f.get("keep") or {}).get("registers")
        if regs and regs["boxes"]:
            gap = min(math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1))
                      for x0, y0, x1, y1 in regs["boxes"])
            assert gap >= regs["clear"] - 1e-6, f"fa:{i} ({f['note'][:60]}) at ({x}, {y}) is {gap * 12:.0f} in from " \
                f"a supply register, under the {regs['clear'] * 12:.0f} in of NFPA 72 29.8.3.4(6)"
            REG_GAPS.append((f"fa:{i}", gap))
    elif f["kind"] in FA_WALL:
        # held here, in device order, and put on its wall by wall_pairs once the panels are placed
        z = OH.floor_at(x, y, floor_ref(lvl, x, y))[0] + f["cl_in"] / 12.0 - depth / 2
    elif "rot" in f:
        # on its wall with the body turned to the room (the MM over the release cabinet, above); a pit heat detector
        # from the pit floor
        z = OH.mount(x, y, f["rot"], rect, f.get("floor", floor_ref(lvl, x, y)), f.get("off", FA_OFF[f["kind"]]), depth,
                     zone=False)["z"]
    else:
        z = OH.mount(x, y, 0.0, rect, floor_ref(lvl, x, y), FA_OFF[f["kind"]], depth, zone=False)["z"]
    el(f"fa:{i}", "fa", "SNW Fire Alarm Device", f["kind"], lvl, x, y, round(z - L.LEVEL_Z[lvl], 3), 0.0,
       SNW_DeviceNote=f["note"][:120], **({"wall": 1} if f.get("outdoors") else {}),
       **({"recess": f["recess"]} if f.get("recess") else {}))
    if "rot" in f:
        # its facing and its wall (above)
        ELEMS[-1]["rot"] = round(f["rot"], 4)
        ELEMS[-1]["params"]["wall"] = 1

# ------------------------------------------------------------------------------------------------ lighting controls
# The SNW Lighting Control body is 4 in tall above its insertion point (b2_families). Inserted 44 in above the floor,
# its centerline is at 46 in and its top at 48 in, the top of the accessible reach range (ICC A117.1 309.3; E-701
# detail 2).
CTRL_OFF = 44 / 12.0
CTRL_NOTE = 250       # a control's note is its room's whole control string, daylight clause included (lighting.py);
#                       no schedule shows the notes of lighting controls, so they are not cut to 120 like the others
CTRL_DONE = set()


def wall_control(ctl):
    """A space has a wall control by its door (an LV station, switch or dimmer) unless the integral sensors of its
    luminaires are its only control, as on the stairs (garage P01, service passage 102A), or its sensor has no manual
    control (the toilet rooms: C405.2.1.1 exception 1)."""
    return "integral" not in ctl and "no manual control" not in ctl


for s in LT["spaces"] + [dict(number=u["number"], controls="dimmer") for u in LT["units"]]:
    num = s["number"]
    pk = L.pockets().get(num) if num not in ROOMS else None
    for d in ARCH["doors"] if wall_control(s.get("controls", "")) else []:
        mark = L.door_mark(d)
        # a room of the model: a door whose mark starts with its number; a room with no room element: the door into it
        if not ((mark in pk["doors"]) if pk else (mark.startswith(num) and num in ROOMS)) or num in CTRL_DONE:
            continue
        if L.door_xy(d) is None:
            continue
        x, y, _ = L.door_xy(d)
        try:
            px, py, rot, (nx, ny), (ux, uy) = wall_snap(num, x, y)
        except Exception:
            continue
        cx, cy = px + ux * 2.5, py + uy * 2.5
        ctl = s.get("controls", "")
        if num in [u["number"] for u in LT["units"]] or ctl == "dimmer":
            typ = "Dimmer"
        elif ctl.startswith("manual switch") or "point of entry" in ctl:
            typ = "Switch"
        else:
            typ = "LV station"
        spot = None
        if pk and outline_gap(num, cx, cy) > 0.05:
            # a room with no room element whose wall from the door is shorter than 2.5 ft (utility closet 101A): the
            # control goes round the corner, at the usual point of entrance (NEC 210.70(C)), inside the room, its
            # symbol clear of those of the room's luminaires (placed above) and ceiling sensors (placed below, at
            # lighting.py's sensor points)
            sens = local_rect(dict(cat="control", family="SNW Lighting Control", type="Occupancy sensor"))
            keep = [bbox(corners(e, local_rect(e))) for e in ELEMS if e["key"].startswith(f"ltg:{num}:")] + \
                [bbox(corners(dict(x=x, y=y, rot=0.0), sens)) for x, y in L.sensor_points(s)]
            spot = pocket_control_spot(f"ctrl:{num}", num, typ, px, py, ux, uy, keep)
            if spot is None:
                print(f"place.py: ctrl:{num}: no spot 2.5 ft along the outline of {num} from its door")
        if spot is not None:
            cx, cy, rot = spot
        else:
            cx, cy = control_spot(f"ctrl:{num}", num, typ, cx, cy, px, py, rot)      # clear of the walls (LBL)
        # 44 in above the room's floor: its level plus its base offset (Retail 108 stands 3'-6" below its level); a
        # room with no room element, the floor of the room its door opens from
        zf = room_floor(num)
        lvl = L.room(num)["level"]
        off = CTRL_OFF + (zf - L.LEVEL_Z[lvl] if zf is not None else 0.0)
        el(f"ctrl:{num}", "control", "SNW Lighting Control", typ, lvl, cx, cy, round(off, 3), rot,
           SNW_DeviceNote=ctl[:CTRL_NOTE], **encl(num))
        CTRL_DONE.add(num)
        break
    ctl = s.get("controls", "")
    # ceiling occupancy sensors on the ceiling of their room, as the ceiling fire alarm devices
    for j, (x, y) in enumerate(L.sensor_points(s) if num in ROOMS or pk else []):
        lvl = L.room(num)["level"]
        rect, depth = body(dict(cat="control", family="SNW Lighting Control", type="Occupancy sensor"))
        m = OH.on_ceiling(x, y, rect, room_floor(num), depth, ok=spot_ok(lvl, num, rect), h=s.get("mount_ft", 9.0))
        if m["moved"]:
            CEILING_MOVES.append((f"os:{num}:{j}", round(m["x"] - x, 2), round(m["y"] - y, 2), m["off"]))
        el(f"os:{num}:{j}", "control", "SNW Lighting Control", "Occupancy sensor", lvl,
           m["x"], m["y"], round(m["z"] - L.LEVEL_Z[lvl], 3), SNW_DeviceNote=ctl[:CTRL_NOTE], **encl(num))
# A space with no door of its own gets its LV station where people come in. Mezzanine dining 200 opens onto the top
# landing of the cafe stair (lighting.py CAFE_STAIR), so its station goes on its own wall nearest that landing: the
# manual dimming control within the room (C405.2.3.1) and the daylight calibration from within the space (C405.2.4.1
# items 3 and 4). Only parts of the room outline that run along the face of a wall of the linked model count (a room
# separation line holds no station), 0.5 ft clear of their ends, and the station sits 44 in above the room's floor.
_GLZ = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))


def wall_edges(num, z, only=None):
    """Parts (a, b) of the outline of room num that lie along the face of a wall of the linked model standing on the
    floor at elevation z (a wall that spans from the floor up to 4 ft above it); only: those walls alone."""
    walls = []
    for w in (_GLZ.get("walls", []) if only is None else only):
        bb, pts = w.get("bbox"), w.get("tess") or w.get("pts")
        if not bb or not pts or not (bb[0][2] <= z + 4.0 and bb[1][2] > z + 0.05):
            continue
        hw = 0.25 if w.get("kind") == "Curtain" else (w.get("width") or 0.0) / 2
        walls += [((p[0], p[1]), (q[0], q[1]), hw) for p, q in zip(pts[:-1], pts[1:])]
    out = []
    for loop in L.loops_xy(num):
        for i in range(len(loop)):
            a, b = loop[i], loop[(i + 1) % len(loop)]
            ln = math.hypot(b[0] - a[0], b[1] - a[1])
            if ln < 1.0:
                continue
            ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            for p, q, hw in walls:
                wl = math.hypot(q[0] - p[0], q[1] - p[1])
                if wl < 1e-6:
                    continue
                wx, wy = (q[0] - p[0]) / wl, (q[1] - p[1]) / wl
                t = (mx - p[0]) * wx + (my - p[1]) * wy
                if abs(ux * wy - uy * wx) < 0.05 and -0.1 <= t <= wl + 0.1 and \
                        abs(abs((mx - p[0]) * wy - (my - p[1]) * wx) - hw) < 0.15:
                    out.append((a, b))
                    break
    return out


for s in LT["spaces"]:
    num = s["number"]
    if num in CTRL_DONE or num == "P01" or num not in ROOMS:
        continue
    st = L.CAFE_STAIR
    z = L.daylight.room_base(ROOMS[num], L.LEVEL_ELEV)
    if z is None or abs(L.LEVEL_Z[st["top"]] - z) > 0.5:
        continue
    (lx0, lx1), (ly0, ly1) = st["landing"]
    lx, ly = (lx0 + lx1) / 2, (ly0 + ly1) / 2
    best = None
    for a, b in wall_edges(num, z):
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
        t = max(0.5, min(ln - 0.5, (lx - a[0]) * ux + (ly - a[1]) * uy))
        px, py = a[0] + t * ux, a[1] + t * uy
        dist = math.hypot(lx - px, ly - py)
        if best is None or dist < best[0]:
            best = (dist, px, py)
    if best is None or best[0] > max(lx1 - lx0, ly1 - ly0):
        continue
    px, py, rot, _, _ = wall_snap(num, best[1], best[2])
    el(f"ctrl:{num}", "control", "SNW Lighting Control", "LV station", ROOMS[num]["level"], px, py,
       round(CTRL_OFF + z - L.LEVEL_Z[ROOMS[num]["level"]], 3), rot, SNW_DeviceNote=s.get("controls", "")[:CTRL_NOTE])
    CTRL_DONE.add(num)
# ceiling photosensors of the daylight-responsive channels (lighting.json daylight, calcs/daylight.py): one in each
# channel's zone, on the ceiling of its space like the occupancy sensors (daylight.ps_mount, overhead.on_ceiling;
# mount_ft above the room's level)
for dz in LT.get("daylight", []):
    for j, ps in enumerate(dz["sensors"]):
        el(f"ps:{dz['number']}:{j}", "control", "SNW Lighting Control", "Photosensor", ROOMS[dz["number"]]["level"],
           ps["x"], ps["y"], ps["mount_ft"],
           SNW_DeviceNote=(f"photosensor, {ps['kind']} sidelit daylight zone {ps['channel']} "
                           f"({', '.join(L.daylight.FACADE[f] for f in ps['facades'])} glazing): dims the luminaires "
                           "in that zone (C405.2.4.1)")[:CTRL_NOTE])
# The loft stair of unit 405 (lofts.DRAWN): the luminaires that light it, the loft ones and the one of the story below
# at its foot (Lighting 2 of the unit panel, panels.py; lighting.py unit_layout: 1 fc on every tread, BC 1205.3.3), on
# a pair of multi-location dimmers, a master and a companion that each dim over the full range (210.70(A)(2)(4)): one
# at the top of the stair, on the exterior wall of the landing, and one at its foot, on the party wall west of the
# first step, so the stair lighting is controlled at each floor level (210.70(A)(2)(3)). Each 44 in above its floor.
import lofts as LOFTS  # noqa: E402
LOFT_CTRL = {"405": [("top", "loft", 3.094, -15.40, math.pi / 2), ("foot", "unit", -19.76, -14.80, -math.pi / 2)]}
for num, spots in LOFT_CTRL.items():
    lf = LOFTS.FLOORS[num]
    for tag, story, x, y, rot in spots:
        lvl = lf["level"] if story == "loft" else ROOMS[num]["level"]
        zf = lf["z"] if story == "loft" else L.daylight.room_base(ROOMS[num], L.LEVEL_ELEV)
        rect = local_rect(dict(cat="control", family="SNW Lighting Control", type="Dimmer"))
        x, y, _ = off_wall(f"ctrl:{num}:{tag}", lvl, num, x, y, rot, rect)
        el(f"ctrl:{num}:{tag}", "control", "SNW Lighting Control", "Dimmer", lvl, x, y,
           round(zf + CTRL_OFF - L.LEVEL_Z[lvl], 3), rot,
           SNW_DeviceNote=f"multi-location dimmer, {'top' if tag == 'top' else 'foot'} of the loft stair, loft and "
                          f"stair luminaires (210.70(A)(2)(3), (4))")

# ------------------------------------------------------------------------------------------------ panels
FAMILY = {"switchboard": "SNW Switchboard MSB", "distribution": "SNW Distribution Switchboard HDP",
          "panelboard": "SNW Panelboard 3PH", "unit_panel": "SNW Panelboard 1PH",
          "inverter": "SNW Central Lighting Inverter"}
PANEL_ROOM = {"MSB": "P05", "MC-R": "P05", "MC-C": "P05", "HDP": "P05", "LP-H": "P05", "MP-H": "P05",
              "EVP": "P01", "ELI-1": "107", "LP-EM": "107"}
# E-401: service room layout (y positions along the walls of P05; see E-401 for the 110.26 working spaces)
P05_LAYOUT = {"MSB": (51.2, -18.0), "HDP": (51.2, -6.0), "MC-R": (68.6, -16.0), "MC-C": (67.4, -7.0),
              "LP-H": (66.2, -0.8), "MP-H": (66.6, -3.4)}
PANEL_POS = {}
PANEL_ROOMS = {}      # the room each panel is kept in (place.json panels 'room'; nudges.py checks against it)
for p in P.PANELS.values():
    name = p["name"]
    fam = FAMILY.get(p["family"])
    if p["family"] == "meter_center":
        fam = "SNW Meter Center " + name
    room = PANEL_ROOM.get(name)
    if room is None:
        if name.startswith("U-"):
            room = name[2:]
        elif p["family"] == "panelboard" and name not in ("RP-H",):
            room = next(t for t in D.TENANT if t["panel"] == name)["rooms"][0]
    x, y = P05_LAYOUT.get(name, (p["x"], p["y"]))
    rot = 0.0
    if room is not None:
        x, y, rot, _, _ = wall_snap(room, x, y)
        PANEL_ROOMS[name] = room
    # a tenant panel's spot is checked in design.py (panel_spot: 110.26 working and dedicated space, a wall behind,
    # no door, stair or structure in the way, 240.24); it stands on the floor under it, as panel_spot takes it (retail
    # 108 is 3.458 ft below its level: floor_ref, overhead.floor_at), so its top is 6.5 ft above that floor
    off = 0.0
    if room is not None:
        fx, fy = x - math.sin(rot) * 0.25, y + math.cos(rot) * 0.25
        off = round(OH.floor_at(fx, fy, floor_ref(p["level"], fx, fy))[0] - L.LEVEL_Z[p["level"]], 3)
    n = NUDGE.get(f"panel:{name}")
    if n and abs(n["orig"][0] - x) < 0.3 and abs(n["orig"][1] - y) < 0.3:
        # a stored move must keep the point 0.5 ft in front of the panel in its room; nudges.py refuses the same
        # moves, so nudges.json never keeps one that is not applied here
        if room is None or in_front(room, x + n["d"][0], y + n["d"][1], rot):
            x, y = x + n["d"][0], y + n["d"][1]
        else:
            print(f"place.py: coordination move of panel {name} not applied: it would leave room {room}")
    # NEC 240.24(B): a unit panel stays in its own unit, where the occupant can reach it
    assert not name.startswith("U-") or in_front(room, x, y, rot), f"panel {name} is not in unit {room}"
    PANEL_POS[name] = (x, y, rot)
    dist = "120/208 1PH 3W" if p["phases"] == 1 else "120/208 Wye"
    el(f"panel:{name}", "panel", fam, "Standard", p["level"], x, y, off, rot, panel_name=name, mains=p["bus_a"],
       mcb=p["mains_a"] if p["mcb"] else 0, aic_ka=p["aic_ka"] or 10, distribution=dist, note=p["note"])
# Every panelboard on a wall of a room but the service room P05 (its own layout, E-401) is checked again where it now
# stands, its coordination move included (design.panel_fails: 110.26 working and dedicated space, a wall behind it
# from its bottom to its top, no door, stair, casework, lighting control or structure in the way, 240.24); no wall
# device, control or fire alarm device placed above is in the face of a panel, its plan symbol 0.25 ft clear of the
# panel's sides between the panel's bottom and top (the controls go by the doors and do not see the panels); and no
# two recessed (1PH) panels stand back to back across a wall: BACK_TO_BACK ft apart along it at least (the 24 in that
# BC 714.3.2 exception 1.1 asks of boxes on the two faces of a rated wall, kept for the panel cabinets, whose
# openings exception 6 protects with listed putty pads or other listed methods, and for the sound rating of a wall
# between units). b6_coord.py takes the height of each one's dedicated space from dedicated_top (ft over the panel's
# floor: 6 ft over its top, or to the underside of the structure over it where lower, the M1 mezzanine included).
BACK_TO_BACK = 2.0
WALL_PANEL = {"SNW Panelboard 3PH": "panelboard", "SNW Panelboard 1PH": "unit_panel"}


def check_wall_panels():
    panels = [e for e in ELEMS if e["cat"] == "panel" and e["family"] in WALL_PANEL and
              PANEL_ROOMS.get(e["params"]["panel_name"]) not in (None, "P05")]
    for e in panels:
        name, kind = e["params"]["panel_name"], WALL_PANEL[e["family"]]
        room, (w, dep, z0) = PANEL_ROOMS[name], D.PANEL_BODY[kind]
        u, n = (math.cos(e["rot"]), math.sin(e["rot"])), (-math.sin(e["rot"]), math.cos(e["rot"]))
        why = D.panel_fails(room, e["x"], e["y"], u, n, kind)
        assert not why, f"panel {name} in room {room}: {', '.join(why)} (110.26, 240.24; design.panel_spot)"
        fz, head, _ = D.panel_head(room, e["x"], e["y"], u, n, kind)
        e["params"]["dedicated_top"] = round(min(D.PANEL_TOP + D.DEDICATED_OVER,
                                                 head - fz if head is not None else 99.0), 2)
        for c in ELEMS:
            if c["cat"] not in ("device", "control", "fa") or c["level"] != e["level"]:
                continue
            r = local_rect(c)
            a = (c["x"] - e["x"]) * u[0] + (c["y"] - e["y"]) * u[1]
            d = (c["x"] - e["x"]) * n[0] + (c["y"] - e["y"]) * n[1]
            assert not (abs(a) < w / 2 + max(-r[0], r[2]) + 0.25 and -0.2 < d < dep + 0.5 and
                        c["off"] + 0.34 > e["off"] + z0 and c["off"] < e["off"] + D.PANEL_TOP), \
                f"{c['key']} ({c['type']}) in the face of panel {name} ({a:+.2f} ft along it)"
    for i, a in enumerate(panels):
        for b in panels[i + 1:]:
            if a["level"] != b["level"] or not a["family"] == b["family"] == "SNW Panelboard 1PH" or \
                    math.cos(a["rot"] - b["rot"]) > -0.99:
                continue
            dx, dy = b["x"] - a["x"], b["y"] - a["y"]
            across = -dx * math.sin(a["rot"]) + dy * math.cos(a["rot"])      # b behind a: through the wall
            gap = abs(dx * math.cos(a["rot"]) + dy * math.sin(a["rot"])) - D.PANEL_BODY["unit_panel"][0]
            assert not (-2.0 < across < 0.0 and gap < BACK_TO_BACK), \
                f"panels {a['params']['panel_name']} and {b['params']['panel_name']} back to back, {gap:.2f} ft apart"


check_wall_panels()
# NEC 110.26(D): automatic means shall not control all the illumination of the working space of a switchboard or
# panelboard, so a house electrical room that holds one (P05, 107) has its lighting on a manual switch, with no
# automatic shutoff (lighting.py EQ_ROOM_CONTROLS; C405.2 exception 1)
for _pn, _room in PANEL_ROOMS.items():
    _sp = next((s for s in LT["spaces"] if s["number"] == _room), None)
    assert _sp is None or _sp["space"] != "Electrical/mechanical room" or _sp["controls"].startswith("manual switch"), \
        f"panel {_pn} is in {_room}, whose lighting is not on a manual switch ({_sp['controls']}): NEC 110.26(D)"

# ------------------------------------------------------------------------------------------------ CO on the walls
# Each CO detector and its amber visual appliance (devices.py: wall=1, cl_in) go on a solid wall of their room, the
# STA ST.CO_PAIR ft along the wall from the detector, at the spot nearest the middle of their HVAC zone of the room
# (devices.py x, y; hvac_zones) where both are (strobes.pair_spot): on a part of the room outline along the face of a
# wall that is not a curtain wall or storefront and stands at least ST.WALL_UP over the floor, ST.CO_END from the end
# of that part; backed by the wall and out of it on the plan; ST.CO_CLEAR from the leaf and swing of every door, from
# every window and from every curtain wall, from a stair and from the fittings of the linked model at their height
# (strobes.spot_ok); and ST.CO_GAP from the plan symbols of the other devices, controls, fire alarm devices, panels and
# wall-mounted luminaires (co_others). Each faces its room (family +Y), its center cl_in above the floor under it
# (hang).
# Then the visual appliances of each of these rooms, by NFPA 720 (2015) 6.5, which 1 RCNY 3616-08 6.4.1.1 and 1 RCNY
# 915-01(g) apply (strobes.py has the code basis and the rule): while the STAs so far leave a point of the room's
# floor that none of them sees and reaches at the largest wall setting, a further STA goes on the spot of the room's
# walls, clear as above, that covers the most of what is left (strobes.design, sta_spots), as fa:<n> after the
# devices of devices.json (params cover=1, room, zone: the HVAC zone it is in), at the STA height of devices.py. The
# floor of a room is its outline less the stair in it, plus its enclosed rooms (strobes.enclosures: the toilet rooms
# behind its doors that are no rooms of the linked model), each of which gets an STA on its own walls (params encl:
# its door). Then every STA of the room gets its wall setting (params cd): the set with the least total candela under
# which every floor point of every HVAC zone of the room is seen by an STA and within the square room size its rating
# covers (strobes.rate). The STAs of a room are on one notification circuit and flash on an alarm of any CO detector of
# the room (915-01(g)(2)), so a point may be covered by the STA of another HVAC zone; all of them flash in
# synchronization (NFPA 720 6.5.5.4.2).
STA_NOTE = "{cd} cd amber CO strobe, wall, lens 80-96 in AFF, {where} (NFPA 720 6.5), marked CARBON MONOXIDE"


def co_others(lvl, skip=()):
    """Plan boxes of the symbols on level lvl that a wall CO device keeps ST.CO_GAP from (all but the keys skip)."""
    return [ST.plan_box(e["x"], e["y"], e["rot"], local_rect(e)) for e in ELEMS
            if e["level"] == lvl and e["key"] not in skip and e["params"].get("Comments") != "SCHEDULE LOAD"
            and (e["cat"] in ("device", "control", "fa", "panel", "load")
                 or e["key"].startswith(("exit:", "ext:ent:", "stair:") + POCKET_WALL))]


def co_clear(others, num=None, heights=None):
    """The test strobes.pair_spot takes: a symbol (rect at x, y, facing rot) ST.CO_GAP from others and from also; and,
    for the symbols heights gives ({plan rect: (type, center height above the floor ft)}: the CO detector and the STA
    of room num), its body at its height (hang) clear of the linked MEP by OH.MEP_CLEAR (OPEN4: an STA's lens is 80
    to 96 in up)."""
    def clear(x, y, rot, rect, also=()):
        b = ST.plan_box(x, y, rot, rect)
        if not all(ST.box_gap(b, o) >= ST.CO_GAP for o in list(others) + list(also)):
            return False
        if heights and tuple(rect) in heights:
            typ, cl = heights[tuple(rect)]
            depth = body(dict(cat="fa", family="SNW Fire Alarm Device", type=typ))[1]
            z0 = OH.floor_at(x, y, co_floor(num))[0] + cl - depth / 2
            return not OH.mep_hits(OH.foot(x, y, rot, rect, shrink=0.0), z0, z0 + depth)
        return True
    return clear


def co_floor(num):
    """The floor a wall CO device of room num is measured from, before a raised floor under it (overhead.floor_at):
    the floor of its room, which its enclosed rooms share (the toilet rooms of 108 are on the L1 - Block 37 slab, at
    the 108 floor 3'-6" below the L1 - Block 43 level; lighting.floor_ref finds no room of that level there and takes
    the level itself)."""
    return ST.room(num)["z"]


def hang(e, x, y, rot, cl_in, num):
    """Put the wall CO device e of room num at (x, y), facing rot, its center cl_in above the floor under it."""
    fz, _ = OH.floor_at(x, y, co_floor(num))
    e.update(x=round(x, 3), y=round(y, 3), rot=round(rot, 4),
             off=round(fz + cl_in / 12.0 - body(e)[1] / 2 - L.LEVEL_Z[e["level"]], 3))
    e["params"]["wall"] = 1
    CO_WALL.append(e["key"])


def check_port(num):
    """strobes.py keeps its own copy of wall_edges and of the facing of wall_snap (this script cannot be imported):
    the two give the same walls of room num, facing the same way."""
    z = ST.room(num)["z"]
    tall = ST.tall_walls(z)
    assert ST.edges(num, z, tall) == wall_edges(num, z, tall), f"room {num}: strobes.edges is not wall_edges"
    for a, (ux, uy), ln, rot, _ in ST.wall_runs(num):
        r = wall_snap(num, a[0] + ux * ln / 2, a[1] + uy * ln / 2)[2]
        assert math.cos(r - rot) > 1 - 1e-9, f"room {num}: strobes.facing is not wall_snap at {a}"


def wall_pairs():
    """Put each CO detector and its STA (consecutive in devices.py) on a wall of their room (see above)."""
    fa = [e for e in ELEMS if e["cat"] == "fa"]
    for co, sta in [(a, b) for a, b in zip(fa, fa[1:]) if a["type"] == "CO" and b["type"] == "STA"]:
        f, fs = FA[int(co["key"].split(":")[1])], FA[int(sta["key"].split(":")[1])]
        lvl, num = co["level"], f.get("room") or L.room_at(co["level"], f["x"], f["y"])
        assert num in ROOMS and fs.get("room", num) == num, f"{co['key']}: no room for its CO detector and STA"
        check_port(num)
        spot = ST.pair_spot(num, lvl, f["x"], f["y"], co_clear(
            co_others(lvl, (co["key"], sta["key"])), num,
            {tuple(ST.RECT["CO"]): ("CO", f["cl_in"] / 12.0), tuple(ST.RECT["STA"]): ("STA", fs["cl_in"] / 12.0)}))
        assert spot is not None, f"{co['key']}: no wall of room {num} takes its CO detector and STA"
        cx, cy, sx, sy, rot = spot
        hang(co, cx, cy, rot, f["cl_in"], num)
        hang(sta, sx, sy, rot, fs["cl_in"], num)
        CO_ROOM[co["key"]] = CO_ROOM[sta["key"]] = num


def cover_rooms():
    """Add the further STAs each room with CO detectors needs and rate every STA of the room (see above):
    {room: dict(sta=[keys], more=[keys], cd=[ratings], points=floor points, zones={zone: floor points},
    encl={enclosed room: (floor points, [its STAs])}, closets=[the enclosed rooms too small to be occupiable],
    stair=floor points of the outline left out as a stair)}."""
    out = {}
    for num in sorted(set(CO_ROOM.values())):
        stas = [e for e in ELEMS if CO_ROOM.get(e["key"]) == num and e["type"] == "STA"]
        lvl, cl_in = stas[0]["level"], FA[int(stas[0]["key"].split(":")[1])]["cl_in"]
        assert all(e["level"] == lvl for e in stas), f"room {num}: its STAs are on more than one level"
        clear = co_clear(co_others(lvl), num, {tuple(ST.RECT["STA"]): ("STA", cl_in / 12.0)})
        spots = [s for s in ST.sta_spots(num, lvl) if clear(*s, ST.RECT["STA"])]
        encs = {E["key"]: E for E in ST.enclosures(num)}
        # numbered the room's own first, then those of its enclosed rooms (each list in the order design chose them)
        for x, y, rot in sorted(ST.design(num, [(e["x"], e["y"], e["rot"]) for e in stas], spots),
                                key=lambda s: ST.part_at(num, *s) is not None):
            key = f"fa:{len(FA) + len(STA_MORE)}"
            zone = ST.zone_at(num, np.array([x]), np.array([y]))[0]
            part = ST.part_at(num, x, y, rot)
            el(key, "fa", "SNW Fire Alarm Device", "STA", lvl, x, y, 0.0, rot, cover=1, room=num, zone=zone,
               cl_in=cl_in, **({"encl": part, "toilet": int(encs[part]["toilet"])} if part else {}))
            e = ELEMS[-1]
            assert e["key"] == key and e["level"] == lvl, f"{key}: placed on {e['level']}, not {lvl}"
            hang(e, x, y, rot, cl_in, num)
            STA_MORE.append(key)
            CO_ROOM[key] = num
            stas.append(e)
        pts = [(e["x"], e["y"], e["rot"]) for e in stas]
        cds, lost = ST.rate(num, pts)
        G, left = ST.room(num), ST.uncovered(num, pts, cds)
        zones = {}
        for zn in sorted(set(G["zone"]), key=str):
            m = G["zone"] == zn
            # every floor point of every HVAC zone of the room, its enclosed rooms included, is seen by an STA whose
            # rating covers it
            assert not (left & m).any() and not (lost & m).any(), \
                f"room {num}, HVAC zone {zn}: {int((left & m).sum())} floor points no STA sees and covers at its rating"
            zones[zn] = int(m.sum())
        for e, cd in zip(stas, cds):
            part = e["params"].get("encl")
            where = (f"{'toilet' if e['params'].get('toilet') else 'enclosed'} room {part} of {num}" if part else
                     f"room {num} coverage")
            note = STA_NOTE.format(cd=cd, where=where) if e["key"] in STA_MORE else \
                f"{cd} cd {FA[int(e['key'].split(':')[1])]['note']}"
            assert len(note) <= 120 and ST.rating(ST.reach(cd)) == cd, note
            e["params"].update(cd=cd, SNW_DeviceNote=note)
        # each occupiable enclosed room has an STA of its own on its walls, and the pairs stay in the room itself
        encl = {k: (int((G["part"] == k).sum()), [e["key"] for e in stas if e["params"].get("encl") == k])
                for k, E in encs.items() if E["occupiable"]}
        assert all(n and s for n, s in encl.values()), f"room {num}: an enclosed room without floor points or an STA"
        assert not any(e["params"].get("encl") for e in stas if e["key"] not in STA_MORE), num
        out[num] = dict(sta=[e["key"] for e in stas], more=[e["key"] for e in stas if e["key"] in STA_MORE], cd=cds,
                        points=len(G["X"]), zones=zones, encl=encl,
                        closets=[k for k, E in encs.items() if not E["occupiable"]], stair=G["stair"])
    return out


def co_zones(num):
    """The HVAC zones of room num as devices.py hvac_zones names them (the heat recovery units named for the room)."""
    us = [m for m, _ in ST.units(num)]
    return us if len(us) > 1 else us[:1] or [None]


CO_WALL, CO_ROOM, STA_MORE = [], {}, []
wall_pairs()
STA_ROOMS = cover_rooms()
# every CO detector and visual appliance is on a wall: one of a pair, or a further STA of its room (a lone one would
# skip the wall checks below)
assert sorted(CO_WALL) == sorted(e["key"] for e in ELEMS if e["cat"] == "fa" and e["type"] in FA_WALL), \
    "a CO detector or visual appliance (STA) is not on a wall"
# one CO detector in each HVAC zone of each of these rooms (devices.py hvac_zones; 1 RCNY 3616-08 5.8.5.3.1(2)), on a
# wall of its own zone, and every CO detector with a visual appliance (STA) within CO_STA ft of it, measured in 3-D
# (1 RCNY 915-01(g)(1))
CO_STA = 10.0
_FA_EL = [e for e in ELEMS if e["cat"] == "fa"]
_CO_ZONE = {}
for co in [e for e in _FA_EL if e["type"] == "CO"]:
    f, num = FA[int(co["key"].split(":")[1])], CO_ROOM[co["key"]]
    _CO_ZONE.setdefault((num, f.get("zone")), []).append(co["key"])
    at = ST.zone_at(num, np.array([co["x"]]), np.array([co["y"]]))[0]
    assert at == f.get("zone"), f"{co['key']}: the CO detector of HVAC zone {f.get('zone')} is in zone {at} of {num}"
    pc = (co["x"], co["y"], L.LEVEL_Z[co["level"]] + co["off"])
    d = min((math.dist(pc, (st["x"], st["y"], L.LEVEL_Z[st["level"]] + st["off"])) for st in _FA_EL
             if st["type"] == "STA"), default=math.inf)
    assert d <= CO_STA, f"{co['key']}: CO detector {d:.1f} ft from the nearest visual appliance (STA), over {CO_STA}"
assert sorted(_CO_ZONE, key=str) == sorted(((num, z) for num in STA_ROOMS for z in co_zones(num)), key=str) and \
    all(len(k) == 1 for k in _CO_ZONE.values()), "not one CO detector in each HVAC zone of each room"
# the further STAs keep the faces of the panels clear as well
check_wall_panels()

# ------------------------------------------------------------------------------------------------ circuits
CLASS = {"ltg": "Lighting", "rec": "Power", "hvac": "HVAC", "motor": "HVAC", "kitchen": "Power", "appl": "Power",
         "ev": "Power", "other": "Other", "feeder": "Power", "pv": "Other", "spare": "Other"}
LOAD_TYPE = {"ltg": "Allowance", "rec": "Allowance", "hvac": "Equipment connection", "motor": "Motor connection",
             "kitchen": "Equipment connection", "appl": "Equipment connection", "ev": "EVSE", "other": "Junction box",
             "feeder": "Equipment connection", "pv": "Equipment connection", "spare": "Allowance"}


# A roof unit whose place devices.py sets (a fire alarm device's "unit": the corridor make-up air ERV, at its duct
# detectors on R2, devices.py ERV_AT) has its load there; the point is on the roof (a room of the roof levels) and the
# name is that of a scheduled circuit (panels.py).
ROOF_UNITS = {f["unit"]["load"]: f["unit"] for f in FA if f.get("unit")}
for _n, _u in ROOF_UNITS.items():
    assert any(c["desc"] == _n for p in P.PANELS.values() for c in p["circuits"]), f"roof unit {_n}: no such circuit"
    assert any(L.room_at(_lv, _u["x"], _u["y"]) for _lv in (_u["level"], "Green Roof Hardscape")), \
        f"roof unit {_n} at ({_u['x']}, {_u['y']}) is not on the roof"


def load_spot(panel, k, c):
    """Location for a load connection that stands for a circuit with no modeled device."""
    desc = c["desc"]
    if desc.startswith("Exterior:"):
        return "L1 - Block 43", 60.0 - 3 * k, -32.0, 9.0
    if desc in ROOF_UNITS:
        return ROOF_UNITS[desc]["level"], ROOF_UNITS[desc]["x"], ROOF_UNITS[desc]["y"], 0.0
    if "(roof)" in desc or "VRF" in desc:
        x, y, _ = PANEL_POS[panel]
        return "R2", x, y, 0.0
    x, y, rot = PANEL_POS[panel]
    lvl = P.PANELS[panel]["level"]
    # a row 3 ft in front of the panel, 1.5 ft apart along the wall
    nx, ny = -math.sin(rot), math.cos(rot)
    ux, uy = math.cos(rot), math.sin(rot)
    row, col = divmod(k, 8)
    off = (col - 3.5) * 1.5
    return lvl, x + nx * (3.0 + 1.5 * row) + ux * off, y + ny * (3.0 + 1.5 * row) + uy * off, 1.0


CIRCUITS = []
for p in P.PANELS.values():
    nload = 0
    for ci, c in enumerate(p["circuits"]):
        keys = []
        for e in c["elems"]:
            if e["src"] == "ltg":
                keys.append(f"ltg:{e['space']}:{e['i']}")
            elif e["src"] == "unit_ltg":
                keys.append(f"unit_ltg:{e['unit']}:{e['i']}")
            elif e["src"] == "dev":
                keys.append(f"dev:{e['i']}")
            elif e["src"] == "panel":
                keys.append(f"panel:{e['name']}")
            elif e["src"] == "stair":
                keys.append(f"stair:{e['stair']}:{e['level']}:{e['i']}")
            elif e["src"] == "trk":
                keys.append(f"trk:{e['room']}:{e['i']}")
            elif e["src"] == "exit":
                keys.append(f"exit:{e['i']}")
            elif e["src"] == "ent":
                keys.append(f"ext:ent:{e['i']}")
        if c["desc"].startswith("Exterior:") and not keys:
            keys = next(v for lab, v in EXT_KEYS.items() if lab in c["desc"])
        if c["kind"] == "spare":
            CIRCUITS.append(dict(panel=p["name"], n=ci, desc=c["desc"], name=c.get("name", c["desc"]),
                                 bkr=c.get("bkr", ""), va=0, poles=c["poles"], a=c["a"], volts=c["volts"],
                                 kind="spare", prot=c["prot"], note=c["note"], keys=[]))
            continue
        if not keys:
            lvl, x, y, off = load_spot(p["name"], nload, c)
            k = f"load:{p['name']}:{ci}"
            el(k, "load", "SNW Load Connection", LOAD_TYPE[c["kind"]], lvl, x, y, off, 0.0,
               SNW_DeviceNote=c["desc"][:120], Comments="SCHEDULE LOAD")
            keys = [k]
            nload += 1
        for k in keys:
            e = next(x for x in ELEMS if x["key"] == k)
            if e["family"] == "SNW Wiring Device":
                e["params"].update(load_va=round(c["va"] / len(keys), 1))
            if e["family"] == "SNW Load Connection":
                e["params"].update(load_va=round(c["va"] / len(keys), 1), volts=c["volts"], poles=c["poles"],
                                   load_class=CLASS[c["kind"]])
        # name: the load name the panel schedule prints (panels.py: the description and the breaker type, bkr)
        CIRCUITS.append(dict(panel=p["name"], n=ci, desc=c["desc"], name=c.get("name", c["desc"]),
                             bkr=c.get("bkr", ""), va=c["va"], poles=c["poles"], a=c["a"], volts=c["volts"],
                             kind=c["kind"], prot=c["prot"], note=c["note"], keys=keys))
# A circuit of luminaires carried above their load: the display track at the ratings of its current limiters (panels.py,
# NEC 220.43(B) exception). Revit adds up the connector loads of a circuit's elements, and a luminaire's is its type's
# input watts / 0.9 (b2_families.py), so a schedule load connection holds the rest and the model circuit carries its
# CALC-01 load (QA-01 panel check). It takes the next places in the row in front of the panel (load_spot), after the
# panel's other schedule loads, which keep theirs.
LUM_VA = {"Type " + t: lum["w"] / P.PF_LED for t, lum in L.LUM.items()}
BY_KEY = {e["key"]: e for e in ELEMS}
for c in CIRCUITS:
    es = [BY_KEY[k] for k in c["keys"]]
    if c["kind"] == "spare" or not es or any(e["family"] != "SNW Luminaire" for e in es):
        continue
    rest = c["va"] - sum(LUM_VA[e["type"]] for e in es)
    if rest < 0.5:
        continue
    k = f"load:{c['panel']}:{c['n']}"
    lvl, x, y, off = load_spot(c["panel"], sum(1 for e in ELEMS if e["key"].startswith(f"load:{c['panel']}:")), c)
    el(k, "load", "SNW Load Connection", "Allowance", lvl, x, y, off, 0.0,
       SNW_DeviceNote=f"{c['desc']}: load above its luminaires"[:120], Comments="SCHEDULE LOAD",
       load_va=round(rest, 1), volts=c["volts"], poles=c["poles"], load_class=CLASS[c["kind"]])
    c["keys"].append(k)
# LP-EM branch circuits are on 15 A Class J fuses (700.32): no branch may be rated above them
assert all(c["a"] <= P.EM_A for c in CIRCUITS if c["panel"] == "LP-EM" and c["kind"] != "feeder"), "LP-EM rating"

# Symbols still drawn in a wall of the linked plan of their level (a check, it does not stop the build): what
# off_wall and control_spot could not move, and anything placed on a wall that is not moved at all. The load
# connections that only stand for a circuit in a row in front of their panel (SCHEDULE LOAD) are left out, and so
# are the luminaires that are mounted on a wall (WALL_KEYS: the exit signs over their doors, the landing sconces at
# the exterior exit doors, the stair lights on the stair walls and the one on the wall of service passage 102A,
# POCKET_WALL), whose symbols are drawn on the wall they hang on: those are counted only. Every other luminaire (the
# room luminaires, ceiling types) is reported.
WALL_KEYS = ("exit:", "ext:ent:", "stair:") + POCKET_WALL
IN_WALL, ON_WALL = [], []
for e in ELEMS:
    if e["params"].get("Comments") == "SCHEDULE LOAD":
        continue
    try:
        hit = WL.in_wall(e["level"], e["x"], e["y"], e["rot"], out_rect(e))
    except Exception:
        hit = False
    if hit and e["cat"] == "luminaire" and e["key"].startswith(WALL_KEYS):
        ON_WALL.append(e)
    elif hit:
        IN_WALL.append(e)
        print(f"place.py: {e['key']} ({e['type']}) symbol is in a wall of the linked plan")

# Mounting height check (LTG-01): no luminaire, occupancy sensor, photosensor or fire alarm device may reach above
# what is over it or sit below the floor under it, and every ceiling device and surface luminaire is on the ceiling
# of its room. The floor is that of its room or level there (floor_ref; for a wall CO device, the floor of its room,
# which its toilet rooms share: co_floor; for the heat detector of a hoistway pit, the pit floor of devices.py) with a
# raised floor taken in (overhead.floor_at); what is over it is the lowest floor, roof, deck, ceiling or framing member over its body
# (overhead.head_at, the members where they are over the body, no joist zone; in an outdoor space a ceiling of any
# level), above the ceiling for a recessed luminaire whose face is in a ceiling of the model (it fails where that
# ceiling is over part of its face only). The ceiling of a room (overhead.ceiling_at) is a ceiling of the model over
# the whole device, else the structure: the underside of the deck or slab between the beams and joists, or the bottom
# of a beam over it. A ceiling device
# (CEILING_DEV) or a surface luminaire (lighting.mode "surface", not one hung on a wall: WALL_KEYS) fails where its top
# is anywhere else: in the air (nothing over it, below its ceiling, or at the edge of a ceiling of the model that is
# over part of it only) or on the deck against the chord of a joist. A type L luminaire under structure more than
# lighting.UNIT_PENDANT over its floor (a two-story space) is a pendant, its bottom lighting.UNIT_MH above the floor.
# A CO detector on a wall (CO_WALL) has its center at least as high as a light switch and its top CO_BELOW under the
# ceiling; an amber CO visual appliance on a wall has its whole lens STA_LENS above the floor (NFPA 720 6.5.5.1); both
# hang on a wall, and neither is over a stair. Any element that fails stops the build, listed.
CEILING_DEV = ("Occupancy sensor", "Photosensor") + FA_CEILING
STA_LENS = (80 / 12.0, 96 / 12.0)      # ft above the floor, the whole lens of a wall-mounted visual appliance
SWITCH_CL = 46 / 12.0                  # ft: a light switch's center (E-701.2)
CO_BELOW = 0.5                         # ft: a wall CO detector at least 6 in below the ceiling (System Sensor CO1224T)
HEIGHT_FAIL = []
HEIGHT_CHECKED = [e for e in ELEMS if e["cat"] in ("luminaire", "fa") or e["type"] in ("Occupancy sensor", "Photosensor")]
# the heat detectors of the hoistway pits stand on the pit floor of devices.py (no pit slab is modeled)
PIT_FLOOR = {f"fa:{i}": f["floor"] for i, f in enumerate(FA) if f.get("pit")}
ON_CEILINGS = {}                       # ceiling devices and surface luminaires: what their top is on (printed below)
for e in HEIGHT_CHECKED:
    rect, depth = body(e)
    pts, cx, cy = centre(e, rect)
    z = L.LEVEL_Z[e["level"]] + e["off"]
    fz, _ = OH.floor_at(cx, cy, co_floor(CO_ROOM[e["key"]]) if e["key"] in CO_ROOM else
                        PIT_FLOOR.get(e["key"], floor_ref(e["level"], cx, cy)))
    room = L.room_at(e["level"], cx, cy)
    # a photosensor counts a ceiling of a higher story where nothing lower is over it, as daylight.ps_mount mounts it
    # (the lobby 106 atrium ceiling, on L3)
    outdoor = room in L.DAYLIGHT_OUTDOOR or e["type"] == "Photosensor"
    head, what = OH.head_at(cx, cy, fz, pts, outdoor=outdoor)
    tag = e["type"].replace("Type ", "") if e["cat"] == "luminaire" else None
    if tag and L.mode(tag) == "recessed" and what.startswith("ceiling ") and abs(z - head) <= HEIGHT_TOL:
        if OH.ceiling_at(cx, cy, fz, pts, outdoor)[2] == "edge":
            HEIGHT_FAIL.append(f"{e['key']} ({e['type']}, {e['level']}): recessed, partly under {what}, the rest of "
                               "its face in the air beside it")
        head, what = OH.head_at(cx, cy, fz, pts, ceilings=False, outdoor=outdoor)
    tell = f"{e['key']} ({e['type']}, {e['level']})"
    surface = tag is not None and L.mode(tag) == "surface" and not e["key"].startswith(WALL_KEYS)
    if z < fz - HEIGHT_TOL:
        HEIGHT_FAIL.append(f"{tell}: insertion {z:.2f} ft is {fz - z:.2f} ft below the floor under it ({fz:.2f} ft)")
    elif head is not None and z + depth > head + HEIGHT_TOL:
        HEIGHT_FAIL.append(f"{tell}: top {z + depth:.2f} ft is {z + depth - head:.2f} ft above the underside of {what} "
                           f"({head:.2f} ft)")
    elif (e["type"] in CEILING_DEV and e["cat"] in ("fa", "control") and not e["params"].get("wall")) or surface:
        top, on, kind = OH.ceiling_at(cx, cy, fz, pts, outdoor)
        if tag == "L" and kind not in ("ceiling", None) and top - fz > L.UNIT_PENDANT:
            ON_CEILINGS[e["key"]] = "pendant"
            if abs(z - fz - L.UNIT_MH) > HEIGHT_TOL:
                HEIGHT_FAIL.append(f"{tell}: a pendant under {on} {top - fz:.2f} ft over its floor, its bottom "
                                   f"{z - fz:.2f} ft above the floor, not {L.UNIT_MH}")
        elif kind is None:
            HEIGHT_FAIL.append(f"{tell}: nothing over it, its top {z + depth:.2f} ft is in the air")
        elif kind == "joist":
            HEIGHT_FAIL.append(f"{tell}: on the deck against the chord of a joist ({on})")
        elif kind == "edge":
            HEIGHT_FAIL.append(f"{tell}: partly under {on}, the rest of it in the air beside it")
        elif abs(z + depth - top) > HEIGHT_TOL:
            HEIGHT_FAIL.append(f"{tell}: top {z + depth:.2f} ft is not on the ceiling of its room, {on} "
                               f"({top:.2f} ft): in the air")
        else:
            ON_CEILINGS[e["key"]] = kind
    elif e["key"] in CO_WALL:
        if not WL.backed(e["level"], e["x"], e["y"], e["rot"], rect):
            HEIGHT_FAIL.append(f"{tell}: not on a wall")
        # floor_at sees the slab, not the treads: a wall CO device over a stair (design.stair_boxes) would pass the
        # heights below against a floor that is not under it
        if any(ST.box_gap(ST.plan_box(e["x"], e["y"], e["rot"], rect), sb) <= 0.0 for sb in D.stair_boxes(e["level"])):
            HEIGHT_FAIL.append(f"{tell}: on the walls of a stair or under its flight (design.stair_boxes)")
        if e["type"] == "STA" and not (STA_LENS[0] - HEIGHT_TOL <= z - fz and
                                       z + depth - fz <= STA_LENS[1] + HEIGHT_TOL):
            HEIGHT_FAIL.append(f"{tell}: lens {12 * (z - fz):.0f} to {12 * (z + depth - fz):.0f} in above the floor, "
                               "not within 80 to 96 in (NFPA 720 6.5.5.1)")
        if e["type"] == "CO" and (z + depth / 2 - fz < SWITCH_CL - HEIGHT_TOL or
                                  (head is not None and head - (z + depth) < CO_BELOW - HEIGHT_TOL)):
            HEIGHT_FAIL.append(f"{tell}: center {12 * (z + depth / 2 - fz):.0f} in above the floor: below a light "
                               "switch or within 6 in of the ceiling")
# The sign outlet boxes over the tenant entrances (600.5(A)) and the show-window receptacles (210.62), devices.py: each
# body (its symbol, as body() takes it) is above the floor under it and under what is over it: the structure
# (overhead.head_at without ceilings) and a ceiling of the model of its own story that is the ceiling of whole rooms
# or a soffit whose box has its middle in the device's room (the box of the skewed soffit over the 109 entry recess
# reaches past the storefront into the store); no other element's body is in it, whatever level the other is placed
# on (the luminaires of mezzanine 200 are on L2, its elevator landing on M1); one devices.py puts on a wall ("wall")
# has a wall of the plan behind it (walls.backed) and one hung from a ceiling ("ceiling") or from the structure of a
# room open to it ("structure") has its top at what is over it. A sign outlet's bottom is at or over its door head; a
# show-window receptacle's centre is within 18 in of the top of the glazing. Any that fails stops the build, with the
# others.
SIGN_FAIL = []
SIGN_CHECKED = [(f"dev:{i}", d) for i, d in enumerate(DEV["power"]) if d["kind"] in ("SIGN", "SWR")]


def lid_of(e, room, rect, fz):
    pts = OH.foot(e["x"], e["y"], e["rot"], rect)
    zs = [OH.head_at(e["x"], e["y"], fz, pts, ceilings=False)[0]]
    for c in OH.CEILINGS:
        if c["level_z"] is None or c["bottom"] <= fz + OH.MIN_GAP or abs(c["level_z"] - fz) > OH.STORY:
            continue
        if not c["rooms"] and not L.in_rooms((c["box"][0] + c["box"][2]) / 2, (c["box"][1] + c["box"][3]) / 2, [room]):
            continue
        if any(OH.ceiling_over(c, px, py) for px, py in [(e["x"], e["y"])] + pts):
            zs.append(c["bottom"])
    zs = [z for z in zs if z is not None]
    return min(zs) if zs else None


for k, d in SIGN_CHECKED:
    e = BY_KEY[k]
    rect, depth = body(e)
    pts, cx, cy = centre(e, rect)
    z = L.LEVEL_Z[e["level"]] + e["off"]
    fz, _ = OH.floor_at(cx, cy, floor_ref(e["level"], cx, cy))
    lid = lid_of(e, d["room"], rect, fz)
    tell = f"{k} ({d['kind']} {d.get('door', '')}, {e['type']}, {e['level']})"
    if z < fz - HEIGHT_TOL:
        SIGN_FAIL.append(f"{tell}: bottom {z:.2f} ft is below the floor under it ({fz:.2f} ft)")
    if lid is not None and z + depth > lid + HEIGHT_TOL:
        SIGN_FAIL.append(f"{tell}: top {z + depth:.2f} ft is above what is over it ({lid:.2f} ft)")
    if d.get("on") == "wall" and not WL.backed(e["level"], e["x"], e["y"], e["rot"], rect):
        SIGN_FAIL.append(f"{tell}: on a wall, but no wall is behind it")
    if d.get("on") in ("ceiling", "structure") and (lid is None or abs(z + depth - lid) > HEIGHT_TOL):
        SIGN_FAIL.append(f"{tell}: hung from the {d['on']}, but its top {z + depth:.2f} ft is not at it ({lid})")
    if d["kind"] == "SIGN" and z < d["door_head"] - HEIGHT_TOL:
        SIGN_FAIL.append(f"{tell}: bottom {z:.2f} ft is below the head of door {d['door']} ({d['door_head']:.2f} ft)")
    if d["kind"] == "SWR" and abs(z + depth / 2 - d["sw_top"]) > 1.5 + HEIGHT_TOL:
        SIGN_FAIL.append(f"{tell}: centre {z + depth / 2 - d['sw_top']:+.2f} ft from the top of the glazing "
                         f"({d['sw_top']:.2f} ft): not within 18 in (210.62)")
    box = WL.sym_corners(e["x"], e["y"], e["rot"], rect)
    for o in ELEMS:
        if o is e or o["params"].get("Comments") == "SCHEDULE LOAD" or o["level"] not in L.LEVEL_Z or \
                abs(o["x"] - e["x"]) > 6.0 or abs(o["y"] - e["y"]) > 6.0:
            continue
        orect, odepth = body(o)
        oz = L.LEVEL_Z[o["level"]] + o["off"]
        if oz < z + depth - HEIGHT_TOL and z < oz + odepth - HEIGHT_TOL and \
                WL.polys_hit(box, WL.sym_corners(o["x"], o["y"], o["rot"], orect), 0.01):
            SIGN_FAIL.append(f"{tell}: its body is in that of {o['key']} ({o['type']}, {oz:.2f} to "
                             f"{oz + odepth:.2f} ft)")
HEIGHT_FAIL += SIGN_FAIL
# Fire alarm devices against the walls and doors of the plan of their level (walls.py): none has its symbol in the
# leaf and swing box of a door (walls.in_door); one on a wall (wall=1: the CO detectors and amber strobes, the devices
# devices.py gives a facing, the outdoor landing heat detectors) has a wall right behind it (walls.backed) and is out of
# the wall bands (walls.in_wall). One devices.py hangs in a room it names (the FACP, NPS and annunciator in lobby 106,
# the elevator recall relays) has its back within FA_FACE of the wall face (its center within half its body depth and
# FA_FACE of it) and that room in front of it. The waterflow and tamper switches of the S3 landings keep the headroom of
# a means of egress under them (NYC BC 1003.3.1: 84 in). Any that fails stops the build.
FA_FACE = 0.05                         # ft
EGRESS_HEAD = 84 / 12.0                # ft
FA_DOOR_FAIL = []
for e in ELEMS:
    if e["cat"] != "fa":
        continue
    f = FA[int(e["key"].split(":")[1])] if int(e["key"].split(":")[1]) < len(FA) else {}
    rect = out_rect(e)
    tell = f"{e['key']} ({e['type']}, {e['level']}) at ({e['x']}, {e['y']})"
    if WL.in_door(e["level"], e["x"], e["y"], e["rot"], rect):
        FA_DOOR_FAIL.append(f"{tell}: in the leaf and swing of a door")
    if e["params"].get("wall"):
        if not WL.backed(e["level"], e["x"], e["y"], e["rot"], rect):
            FA_DOOR_FAIL.append(f"{tell}: on no wall")
        if WL.in_wall(e["level"], e["x"], e["y"], e["rot"], rect):
            FA_DOOR_FAIL.append(f"{tell}: in a wall")
    if f.get("room") and "rot" in f and e["type"] not in FA_WALL:
        nx, ny = -math.sin(e["rot"]), math.cos(e["rot"])
        if not WL.backed(e["level"], e["x"], e["y"], e["rot"], rect, depth=FA_FACE):
            FA_DOOR_FAIL.append(f"{tell}: its back more than {FA_FACE} ft off the wall face")
        front = (e["x"] + nx * (rect[3] + 0.5), e["y"] + ny * (rect[3] + 0.5))
        if L.room_at(e["level"], *front) != f["room"]:
            FA_DOOR_FAIL.append(f"{tell}: room {L.room_at(e['level'], *front)} in front of it, not {f['room']}")
    if e["type"] in ("WF", "TS"):
        _, cx, cy = centre(e, rect)
        fz, _ = OH.floor_at(cx, cy, floor_ref(e["level"], cx, cy))
        if L.LEVEL_Z[e["level"]] + e["off"] - fz < EGRESS_HEAD - HEIGHT_TOL:
            FA_DOOR_FAIL.append(f"{tell}: bottom {12 * (L.LEVEL_Z[e['level']] + e['off'] - fz):.0f} in above the "
                                "landing, under the 84 in headroom of BC 1003.3.1")
# Horizontal projections (NYC BC 1003.3.3: nothing may project more than 4 in from a wall over a walking surface
# between 27 and 80 in above it). Every fire alarm device on a wall that is drawn as its enclosure (a box shape of
# annotate.FA_SHAPE: the FACP, NPS, annunciator, relays, modules, strobes and switches), wherever it is, stairs
# included, and has any of its body in that band over the floor in front of it, stands FA_PROJ_IN or less out from the
# wall face: the gap from the face to its back (walls.backed, found in WALL_STEP steps) plus the depth of the part out
# of the wall (out_rect: less the recess of the semi-flush FACP). The round symbols are spot detectors and sounder
# bases, drawn as the disc of a ceiling device; the ones on walls in the band are the CO detectors (E-701.2, 60 in to
# center), whose depth on the wall is that of the detector in its sounder base, not of the disc.
FA_PROJ_IN, PROJ_BAND, WALL_STEP = 4.0, (27 / 12.0, 80 / 12.0), 0.002
FA_PROJ = []                           # (key, type, projection in)
for e in ELEMS:
    if e["cat"] != "fa" or not e["params"].get("wall") or FA_SHAPE.get(e["type"], "round") == "round":
        continue
    rect, depth = out_rect(e), body(e)[1]
    nx, ny = -math.sin(e["rot"]), math.cos(e["rot"])
    px, py = e["x"] + nx * (rect[3] + 0.5), e["y"] + ny * (rect[3] + 0.5)
    # the floor in front of it, as the mounting height check takes it (a toilet room's strobe: the floor of its room)
    fz, _ = OH.floor_at(px, py, co_floor(CO_ROOM[e["key"]]) if e["key"] in CO_ROOM else
                        PIT_FLOOR.get(e["key"], floor_ref(e["level"], px, py)))
    z0 = L.LEVEL_Z[e["level"]] + e["off"] - fz
    if z0 + depth <= PROJ_BAND[0] or z0 >= PROJ_BAND[1]:
        continue
    gap = next((k * WALL_STEP for k in range(int(0.2 / WALL_STEP) + 1)
                if WL.backed(e["level"], e["x"], e["y"], e["rot"], rect, depth=k * WALL_STEP + 1e-4)), None)
    tell = f"{e['key']} ({e['type']}, {e['level']}) at ({e['x']}, {e['y']})"
    if gap is None:
        FA_DOOR_FAIL.append(f"{tell}: no wall face within 0.2 ft behind it to measure its projection from")
        continue
    proj = 12 * (gap + rect[3] - rect[1])
    FA_PROJ.append((e["key"], e["type"], round(proj, 2)))
    if proj > FA_PROJ_IN + 0.01:
        FA_DOOR_FAIL.append(f"{tell}: {proj:.1f} in out from its wall, {12 * z0:.0f} to {12 * (z0 + depth):.0f} in "
                            f"above the floor: over the {FA_PROJ_IN:.0f} in of BC 1003.3.3")
print(f"place.py: {len(FA_PROJ)} wall-mounted fire alarm enclosures within 27 to 80 in above the floor, "
      + ", ".join(f"{t} {p:.2f} in" for t, p in sorted({(t, p) for _, t, p in FA_PROJ}))
      + f" out from the wall (BC 1003.3.3: {FA_PROJ_IN:.0f} in)")
for msg in FA_DOOR_FAIL:
    print("place.py: fire alarm device:", msg)
assert not FA_DOOR_FAIL, f"{len(FA_DOOR_FAIL)} fire alarm devices in a door swing, off their wall or under headroom"
for msg in HEIGHT_FAIL:
    print(f"place.py: HEIGHT {msg}")
assert not HEIGHT_FAIL, f"{len(HEIGHT_FAIL)} elements above what is over them or below their floor (listed above)"

# The linked MEP (see "linked MEP" above): every element's body against every MEP body, at no clearance (none may be
# in one) and at OH.MEP_CLEAR (every luminaire, ceiling device and element HIGH or more above the floor under it).
# A luminaire or device on a ceiling of the model is checked as lighting.py and on_ceiling put it (overhead.mep_on:
# what is above the ceiling is behind it, a terminal hosted in the ceiling counts). Any that fails stops the build;
# the lower elements within MEP_CLEAR are listed (MEP_NEAR).
MEP_FAIL, MEP_NEAR, MEP_CHECKED = [], [], 0
for e in ELEMS:
    if e["level"] not in L.LEVEL_Z or e["params"].get("Comments") == "SCHEDULE LOAD" or e["cat"] == "panel":
        continue
    rect, depth = body(e)
    pts = OH.foot(e["x"], e["y"], e["rot"], rect, shrink=0.0)
    z = L.LEVEL_Z[e["level"]] + e["off"]
    fz = OH.floor_at(e["x"], e["y"], co_floor(CO_ROOM[e["key"]]) if e["key"] in CO_ROOM else
                     floor_ref(e["level"], e["x"], e["y"]))[0]
    tell = f"{e['key']} ({e['type']}, {e['level']}, {z - fz:.2f} ft above the floor)"
    inside = OH.mep_hits(pts, z, z + depth, 0.0)
    on = ON_CEILINGS.get(e["key"])
    if on == "ceiling":
        inside = OH.mep_on(pts, z + depth, depth, "ceiling", 0.0)
    if inside and sink_base(e["params"].get("SNW_DeviceNote")) and z - fz < HIGH - HEIGHT_TOL:
        MEP_NEAR.append(f"{e['key']} ({e['type']}, {z - fz:.2f} ft above the floor) in a sink base, in "
                        f"{OH.mep_text(inside, fz)} (SINK_BASE)")
        continue
    if inside:
        MEP_FAIL.append(f"{tell}: in {OH.mep_text(inside, fz)}")
        continue
    scope = e["cat"] == "luminaire" or (e["type"] in CEILING_DEV and not e["params"].get("wall")) or \
        z - fz >= HIGH - HEIGHT_TOL
    near = OH.mep_on(pts, z + depth, depth, "ceiling") if on == "ceiling" else OH.mep_hits(pts, z, z + depth)
    MEP_CHECKED += scope
    if near and scope:
        MEP_FAIL.append(f"{tell}: within {OH.MEP_CLEAR * 12:.0f} in of {OH.mep_text(near, fz)}")
    elif near:
        MEP_NEAR.append(f"{e['key']} ({e['type']}, {z - fz:.2f} ft above the floor) within "
                        f"{OH.MEP_CLEAR * 12:.0f} in of {OH.mep_text(near, fz)}")
for msg in MEP_FAIL:
    print(f"place.py: MEP {msg}")
assert not MEP_FAIL, f"{len(MEP_FAIL)} elements in or too near the linked ducts and pipes (listed above)"

OUT = dict(elements=ELEMS, circuits=CIRCUITS,
           panels=[dict(name=p["name"], fed_from=p["fed_from"], phases=p["phases"], mains=p["bus_a"],
                        mcb=p["mains_a"], aic_ka=p["aic_ka"], family=p["family"], room=PANEL_ROOMS.get(p["name"]))
                   for p in P.PANELS.values()],
           # the rooms with CO detection, for the notes (sheetset.py co_note): their enclosed rooms with the STAs in
           # each, the closets left out as not occupiable, and the floor points left out as a stair; and for the labels
           # (annotate.py), the plan box of the floor of each enclosed room (its floor points, each the middle of a
           # ST.FLOOR_STEP square)
           sta_rooms={num: dict(encl={k: s for k, (_, s) in r["encl"].items()}, closets=r["closets"], stair=r["stair"],
                                boxes={E["key"]: [round(E["box"][0] - ST.FLOOR_STEP / 2, 3),
                                                  round(E["box"][1] - ST.FLOOR_STEP / 2, 3),
                                                  round(E["box"][2] + ST.FLOOR_STEP / 2, 3),
                                                  round(E["box"][3] + ST.FLOOR_STEP / 2, 3)]
                                       for E in ST.enclosures(num) if E["occupiable"]})
                      for num, r in STA_ROOMS.items()},
           # the ceiling devices, high boxes and devices in a duct or pipe moved off the linked MEP (LTG-01 Mounting
           # heights): key, plan move ft, what it moved off (the ceiling devices moved off a beam or joist only are
           # left out)
           mep_moves=[dict(key=k, dx=dx, dy=dy, what=w) for k, dx, dy, w in CEILING_MOVES + MEP_MOVES if w],
           # the rooms with no room element that the lighting design lights (lighting.py pocket_rooms), for the labels
           # of their luminaires and controls (annotate.py encl_of, pocket_rooms: a toilet room takes no other tag):
           # name, level, outline loops, the doors into them and the room those open from
           pockets={num: dict(name=pk["name"], level=pk["level"], loops=pk["loops"], doors=pk["doors"], of=pk["of"])
                    for num, pk in L.pockets().items()})
if __name__ == "__main__":
    json.dump(OUT, open(os.path.join(ROOT, "data", "place.json"), "w"), indent=0)
    from collections import Counter
    print(Counter(e["cat"] for e in ELEMS), len(CIRCUITS), "circuits,", len(EXITS), "exit signs")
    print(Counter((e["family"], e["type"]) for e in ELEMS if e["cat"] in ("device", "load", "control")))
    print(f"{len(WALL_MOVES)} wall devices and controls moved out of the walls of the linked plans:",
          ", ".join(f"{k} ({dx:+.2f}, {dy:+.2f})" for k, dx, dy in WALL_MOVES))
    print(f"{len(IN_WALL)} symbols still in a wall of the linked plans" +
          (": " + ", ".join(f"{e['key']} ({e['type']})" for e in IN_WALL) if IN_WALL else "") +
          f"; {len(ON_WALL)} wall-mounted luminaires (exit signs, landing sconces, stair lights) drawn on the wall "
          "they hang on, as expected")
    print(f"{len(CEILING_MOVES)} ceiling devices moved clear of the beams and joists to the deck between them, or off "
          "the linked ducts and pipes:", ", ".join(f"{k} ({dx:+.2f}, {dy:+.2f}" + (f", off {w}" if w else "") + ")"
                                                   for k, dx, dy, w in CEILING_MOVES))
    print(f"mounting height check: {len(HEIGHT_CHECKED)} luminaires, sensors and fire alarm devices, "
          f"{len(HEIGHT_FAIL)} above what is over them, below their floor or off their ceiling; {len(SETTLED)} placed "
          "at one height lowered to what is over them" +
          (": " + ", ".join(f"{k} ({dz:+.2f} ft, {w})" for k, dz, w in SETTLED) if SETTLED else ""))
    print(f"linked MEP check: {MEP_CHECKED} luminaires, ceiling devices and elements {HIGH:.0f} ft or more above "
          f"their floor clear by {OH.MEP_CLEAR * 12:.0f} in, none in a duct or pipe but in a sink base; "
          f"{len(MEP_MOVES)} "
          f"box{'' if len(MEP_MOVES) == 1 else 'es'} and devices moved off them: " +
          ", ".join(f"{k} ({dx:+.2f}, {dy:+.2f}, off {w})" for k, dx, dy, w in MEP_MOVES) +
          f"; {len(MEP_NEAR)} lower elements within {OH.MEP_CLEAR * 12:.0f} in, not moved: " + "; ".join(MEP_NEAR))
    if REG_GAPS:
        print(f"dwelling unit smoke/CO alarms: {len(REG_GAPS)} with supply registers on their story, each 36 in or "
              f"more from every one and out of their direct airflow (NFPA 72 29.8.3.4(6)); nearest "
              f"{min(g for _, g in REG_GAPS) * 12:.0f} in (" +
              ", ".join(f"{k} {g * 12:.0f} in" for k, g in REG_GAPS) + ")")
    from collections import Counter as _C
    print("ceiling devices and surface luminaires on:", dict(_C(ON_CEILINGS.values())),
          f"; {len(CO_WALL)} CO detectors and visual appliances on walls")
    print(f"amber CO visual appliances (NFPA 720 6.5): {sum(len(r['sta']) for r in STA_ROOMS.values())}, "
          f"{len(STA_MORE)} of them past the one by each CO detector, "
          f"{sum(len(s) for r in STA_ROOMS.values() for _, s in r['encl'].values())} of those in the enclosed rooms; "
          "every floor point of each HVAC zone seen and covered: " +
          "; ".join(f"{num} {len(r['sta'])} ({len(r['more'])} more) {'/'.join(str(c) for c in r['cd'])} cd, "
                    f"{r['points']} points" +
                    (" (enclosed rooms " + ", ".join(f"{k} {n} points {'/'.join(s)}" for k, (n, s) in r["encl"].items())
                     + ")" if r["encl"] else "") +
                    (f" (closets, not occupiable: {', '.join(r['closets'])})" if r["closets"] else "") +
                    (f" ({r['stair']} points of the outline left out as a stair)" if r["stair"] else "")
                    for num, r in STA_ROOMS.items()))
    print(f"sign outlet and show-window receptacle check: {len(SIGN_CHECKED)} devices, {len(SIGN_FAIL)} failing; " +
          ", ".join(f"{k} {d['kind']} {d.get('door') or d['room']} on the {d.get('on')} "
                    f"{BY_KEY[k]['off'] + L.LEVEL_Z[BY_KEY[k]['level']]:.2f} ft" for k, d in SIGN_CHECKED))
