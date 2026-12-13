"""The amber CO visual appliances (STA) of the spaces with CO detection: how many, where, and what each is rated.

Code basis (read December 2026):
  * 1 RCNY 915-01(c)(3): CO detectors with sounder bases in the spaces over the enclosed garage (A-2 and M: 101, 102,
    105, 108, 109). 915-01(g): "visual notification appliances required by Section 6.4.1.1 of NFPA 720 - 2015" are
    installed within 10 ft of any CO detector ((g)(1)); where several detectors are in the same zone, circuit activation
    is acceptable ((g)(2)); marked ALERT, EMERGENCY or CARBON MONOXIDE ((g)(3)), never FIRE ((g)(4)); amber lens
    ((g)(5)).
  * 1 RCNY 3616-08 replaces NFPA 720 6.4.1.1: visible notification "in accordance with Section 6.5 where the
    application is public mode", and in A-1, A-2, A-3, B and M occupancies "the use of a visible notification appliance
    shall be required to be installed where CO detection is required in subsection (c) of section 915-01" (item (1)).
    So visible notification is required in the spaces of 915-01(c), designed by NFPA 720 6.5 (public mode); the 10 ft
    of 915-01(g)(1) is a further rule for where one appliance goes, not the coverage.
  * NFPA 720 (2015) 6.5 (extracted from NFPA 72 18.5; BC Appendix Q Q107.1 adopts NFPA 72 (2016) with chapter 18
    unchanged): coverage in the occupiable areas (6.5.1.2, 3.3.19: "occupied by people on a regular basis"; A.6.5.1.2:
    not in closets); not over 1000 cd (6.5.3.4); polar dispersion of UL 1971 or equivalent (6.5.4); the whole lens 80
    to 96 in above the floor (6.5.5.1); room spacing by Table 6.5.5.4.1(a) (6.5.5.4.1), for an appliance at the
    halfway distance of its wall (6.5.5.4.3); off center or in a nonsquare room, the room size is the greater of the
    distance to the farthest wall and twice the distance to the farthest adjacent wall (6.5.5.4.4); a nonsquare room is
    encompassed by one square or subdivided into squares (6.5.5.4.5); several appliances in a room or in view flash in
    synchronization (6.5.5.4.2). A.6.5.5.4: irregular areas and areas with dividers or partitions need appliances
    placed so that light from the appliance is not blocked.

The rule (placement, the further STAs, the ratings and the check in place.py): an STA covers the square of Table
6.5.5.4.1(a) for its rating that lies in front of it, centered on it along its wall. A floor point at depth v in front
of the wall and w along it needs the room size max(v, 2|w|) (6.5.5.4.3, 6.5.5.4.4); the squares of the STAs of a
space together take in its whole floor (6.5.5.4.5). An STA sees a point unless a wall of the linked model stands
between them that reaches the bottom of the lens (LENS_LO over the floor) and is BLOCK_MIN or longer: a curtain wall or
storefront is glass, and a shorter piece is a column wrap or pilaster, not a partition. The floor of a space is the
FLOOR_STEP grid in its outline, EDGE or more in from it and out of the walls, less a stair in it (design.stair_boxes:
the flight of the cafe stair 101-ST rises from the cafe floor to the M1 landing, so it is no floor at the room's level,
where the lens heights and the room sizes are measured from; it is exit access, passed through rather than occupied),
plus the floor of each enclosed room off it (enclosures): a room behind a door of the space that is no room of the
linked model (the single-user toilet rooms of the cafe and the stores). Such a room is in the space that 915-01(c)(3)
names, so visible notification is required in it as well (3616-08 6.4.1.1 item (1)); it is occupied on a regular
basis, so it is an occupiable area (6.5.1.2, 3.3.19), and its full-height walls hide the STAs outside it, so it gets
its own. One smaller than CLOSET_MAX is a closet, not an occupiable area (A.6.5.1.2), and is documented as such
(6.5.2.1). A door of an exterior type is a way out of the building, not a door into a room of the space: behind 105C
and 108E is the outdoors, behind 109D a vestibule open to the street through the opening 109OPN. Kitchen door 102A is
of an exterior type too, but the model encloses the room behind it, with no other door or opening (passages): the set
takes it as a service passage on the kitchen's way out, and it is left out as a service passage or storage room, not
an area occupied on a regular basis (6.5.1.2, 3.3.19), as the cafe stair is, and documented as such (6.5.2.1; COORD-01
asks the architect what the room is). Every point of the floor must be seen by an STA whose rated square reaches it.
All the STAs of a space, those of its enclosed rooms too, are on one notification circuit and flash on an alarm of any
CO detector of the space (915-01(g)(2)), so a point may be covered by the STA of another HVAC zone of its space; all the
STAs flash in synchronization, across their circuits (6.5.5.4.2). The STAs by the detectors come first (915-01(g)(1));
where they leave points, further STAs go on the wall spots that cover the most of what is left (design). A spot is on a
tall solid wall of the space or of one of its enclosed rooms, clear of doors, windows, storefronts, the stair, the
kitchen hood (spot_ok) and the fittings of the linked model at the device's height (a mirror over a lavatory; a grab bar
far below the lens does not count). Each rating is a wall setting of a listed amber strobe (SETTINGS): of the sets of
settings that leave no point uncovered, the one with the least total candela (rate).
"""
import json
import math
import os
import re
from collections import deque

import numpy as np

import design as D
import lighting as L
import walls as WL
from annotate import FA_BOX, FA_SHAPE

ROOT = D.ROOT
ROOMS = D.ROOMS
_GLZ = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))
_HVAC = json.load(open(os.path.join(ROOT, "data", "export_HVAC.json")))

# Field-selectable wall settings of a typical listed strobe (System Sensor L-Series data sheet AVDS871: wall 15, 30, 75,
# 95, 110, 135 and 185 cd; amber lens, no derating), each with the largest room of Table 6.5.5.4.1(a) it covers: 15 cd
# 20 ft, 30 cd 28 ft (30 ft needs 34 cd), 75 cd 45 ft, 95 cd 50 ft (94 cd), 110 cd 54 ft, 135 cd 60 ft, 185 cd 70 ft
# (184 cd). All under the 1000 cd of 6.5.3.4.
SETTINGS = ((15, 20.0), (30, 28.0), (75, 45.0), (95, 50.0), (110, 54.0), (135, 60.0), (185, 70.0))
REACH = SETTINGS[-1][1]
LENS_LO = 80 / 12.0      # ft: the bottom of the lens over the floor (6.5.5.1); a wall that reaches it blocks the light
BLOCK_MIN = 3.0          # ft: a shorter wall (column wrap, pilaster) is not a partition and does not block
FLOOR_STEP = 0.5         # ft: the grid of floor points
EDGE = 0.25              # ft: floor points this far in from the room outline at least
SPOT_STEP = 1.0          # ft: spots tried along the walls for a further STA (design)
# CO detectors and STAs on the walls (place.py wall_pairs, cover_rooms): each pair on one wall, the STA CO_PAIR ft along
# it from its detector; CO_END from the end of a wall part, CO_CLEAR from a door's leaf and swing, a window or a curtain
# wall, CO_GAP from the plan symbol of another device; the wall stands WALL_UP over the floor at least (the STA lens
# tops out at 7'-2")
CO_PAIR = 3.0
CO_END = 1.0
CO_CLEAR = 1.0
CO_GAP = 1.5
WALL_UP = 8.0
RECT = {k: FA_BOX[FA_SHAPE.get(k, "round")] for k in ("CO", "STA")}     # plan symbols (annotate.local_rect)
_CURTAIN = [(WL._wall_rects(w), w["bbox"]) for w in _GLZ.get("walls", []) if w.get("kind") == "Curtain"]
# Enclosed rooms (enclosures): behind a door of the space, the floor that can be reached from the door without passing
# a wall that stands on the floor and reaches CUT_UP over it (the cut of the plans, walls.CUT), curtain walls too; more
# than ENCL_MAX sq ft, or a reach of ENCL_REACH ft from the door, is no enclosed room (a corridor, the outdoors). One of
# less than CLOSET_MAX sq ft is a closet.
CUT_UP = WL.CUT
ENCL_MAX = 300.0
ENCL_REACH = 30.0
CLOSET_MAX = 30.0
DOOR_OUT = 0.75          # ft past the face of a door's wall where its two sides are looked at
FRONT = 0.75             # ft in front of a wall face where the floor of an enclosed room is looked for (encl_runs)
# fittings of the linked model a wall CO device keeps CO_CLEAR from (spot_ok): architectural specialty equipment
# (mirrors, dispensers), mechanical and plumbing equipment, where the fitting reaches into FIT_BAND over the floor (the
# wall CO detector's center is 60 in, the STA lens 80 to 96 in: a mirror over a lavatory reaches up to 90 in; a grab
# bar at 33 to 36 in, a floor marking and a ceiling-hung unit do not)
FIT_BAND = (3.5, 8.5)
_FIT = [((bb[0][0], bb[0][1], bb[1][0], bb[1][1]), bb[0][2], bb[1][2], e.get("family") or "")
        for e in D.ARCH.get("specialty", []) + _HVAC.get("mech_equipment", []) +
        (json.load(open(os.path.join(ROOT, "data", "export_Plumbing.json"))).get("plumbing_equipment", [])
         if os.path.exists(os.path.join(ROOT, "data", "export_Plumbing.json")) else [])
        for bb in [e.get("bbox")] if bb]
# the fittings that make an enclosed room a toilet room (the sheet notes name it so)
TOILET_FIT = ("Grab Bar", "ADA Clear Space", "Wheel Chair Circle", "Water Closet", "Toilet", "Lavatory", "Urinal")


def rating(size):
    """The lowest wall setting (cd) whose room size of Table 6.5.5.4.1(a) is size ft or more; None past the largest."""
    return next((cd for cd, s in SETTINGS if s >= size - 1e-6), None)


def reach(cd):
    """The room size (ft) of a wall setting."""
    return dict(SETTINGS)[cd]


def units(num):
    """The heat recovery units of the HVAC model named for room num (HRU105A, HRU105B, ...): [(mark, (x, y))]."""
    return sorted((m, tuple(e["loc"]["pt"][:2])) for e in _HVAC["mech_equipment"]
                  for m in [(e["params"].get("Mark") or [""])[0]] if re.fullmatch(rf"HRU{num}[A-Z]?", m or ""))


def zone_at(num, X, Y):
    """The HVAC zone of each point (X, Y arrays) of room num: the unit it is nearest (devices.hvac_zones), the one unit
    or None where fewer than two are named for the room."""
    us = units(num)
    if len(us) < 2:
        return np.array([us[0][0] if us else None] * len(X), dtype=object)
    near = np.argmin(np.array([np.hypot(X - ux, Y - uy) for _, (ux, uy) in us]), axis=0)
    return np.array([us[i][0] for i in near], dtype=object)


def _stands(w, z):
    bb = w.get("bbox")
    return bool(bb) and bb[0][2] <= z + 4.0 and bb[1][2] > z + 0.05


def _seg_dist(X, Y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return np.hypot(X - ax, Y - ay)
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / l2, 0.0, 1.0)
    return np.hypot(X - ax - t * dx, Y - ay - t * dy)


def _floor(num):
    """Elevation of the floor of room num (its level plus its Base Offset)."""
    return L.daylight.room_base(ROOMS[num], L.LEVEL_ELEV)


def _lattice(v):
    """Index of the FLOOR_STEP lattice point nearest v (the lattice of room: points at (k + 1/2) FLOOR_STEP)."""
    return int(round((v - FLOOR_STEP / 2) / FLOOR_STEP))


_BAR = {}


def _barriers(z):
    """Lines of the walls that bound a space on the floor at z (enclosures): every wall of the linked model, curtain
    walls too, that stands on that floor and reaches CUT_UP over it, as rows x0, y0, x1, y1, hw."""
    k = round(z, 3)
    if k not in _BAR:
        out = []
        for w in _GLZ.get("walls", []):
            bb, pts = w.get("bbox"), w.get("tess") or w.get("pts")
            if not bb or not pts or bb[0][2] > z + CUT_UP or bb[1][2] < z + CUT_UP:
                continue
            hw = WL.CURTAIN_W / 2 if w.get("kind") == "Curtain" else (w.get("width") or 0.0) / 2
            out += [(p[0], p[1], q[0], q[1], hw) for p, q in zip(pts[:-1], pts[1:])
                    if math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-6]
        _BAR[k] = np.array(out, float).reshape(-1, 5)
    return _BAR[k]


def _room_on(z, x, y):
    """The room of the linked model whose floor is within CUT_UP of z and whose outline holds (x, y), or None."""
    for n, r in ROOMS.items():
        f = _floor(n)
        if f is not None and abs(f - z) <= CUT_UP and L.inside(np.array([x]), np.array([y]), L.loops_xy(n))[0]:
            return n
    return None


def _fill(z, sx, sy):
    """The lattice points (set of (i, j), the lattice of room) of the floor at z that can be reached from the point
    nearest (sx, sy) without coming within EDGE of a wall that bounds a space (_barriers); None where the reach runs
    ENCL_REACH ft from the seed, past ENCL_MAX sq ft or into a room of the linked model (no enclosed room)."""
    S, n = FLOOR_STEP, int(math.ceil(ENCL_REACH / FLOOR_STEP))
    i0, j0 = _lattice(sx), _lattice(sy)
    I, J = np.meshgrid(np.arange(i0 - n, i0 + n + 1), np.arange(j0 - n, j0 + n + 1), indexing="ij")
    X, Y = I * S + S / 2, J * S + S / 2
    free = np.ones(X.shape, bool)
    for ax, ay, bx, by, hw in _barriers(z):
        if max(ax, bx) < X[0, 0] - 2 or min(ax, bx) > X[-1, 0] + 2 or max(ay, by) < Y[0, 0] - 2 or \
                min(ay, by) > Y[0, -1] + 2:
            continue
        free &= _seg_dist(X, Y, ax, ay, bx, by) >= hw + EDGE
    seeds = sorted((math.hypot(X[a, b] - sx, Y[a, b] - sy), a, b) for a in range(n - 2, n + 3)
                   for b in range(n - 2, n + 3) if free[a, b])
    if not seeds or seeds[0][0] > DOOR_OUT:
        return None
    seen, todo = {(seeds[0][1], seeds[0][2])}, deque([(seeds[0][1], seeds[0][2])])
    while todo:
        a, b = todo.popleft()
        if a in (0, 2 * n) or b in (0, 2 * n) or len(seen) * S * S > ENCL_MAX:
            return None
        for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
            if (c, d) not in seen and free[c, d]:
                seen.add((c, d))
                todo.append((c, d))
    pts = [(int(I[a, b]), int(J[a, b])) for a, b in seen]
    PX, PY = np.array([p[0] for p in pts]) * S + S / 2, np.array([p[1] for p in pts]) * S + S / 2
    for nn in ROOMS:
        f = _floor(nn)
        if f is not None and abs(f - z) <= CUT_UP and L.inside(PX, PY, L.loops_xy(nn)).any():
            return None
    return set(pts)


_ENC = {}


def enclosures(num, exterior=False):
    """The enclosed rooms off room num: behind a door whose one side is in the outline of num and whose other side is
    in no room of the linked model, the floor that side reaches (_fill). A door of an exterior type is passed over: it
    is a way out of the building, not a door into a room of the space of 915-01(c) (module docstring: the outdoors
    behind 105C and 108E, the vestibule behind 109D open to the street through 109OPN; the room the model encloses
    behind kitchen door 102A is left out as a service passage or storage room, passages). exterior: the floor behind
    the doors of an exterior type instead (passages). [dict(key (its first door mark), doors (marks), cells (lattice
    points), X, Y (the floor points), box, area (sq ft of the grid), occupiable (CLOSET_MAX or more), toilet (a
    fitting of TOILET_FIT on its floor))]."""
    if (num, exterior) in _ENC:
        return _ENC[(num, exterior)]
    z, loops = _floor(num), L.loops_xy(num)
    bars = _barriers(z)
    out = []
    for d in D.ARCH.get("doors", []):
        loc, bb = d.get("loc"), d.get("bbox")
        # a door of an exterior type leads out of the building (109D: a vestibule open to the street through 109OPN),
        # not into a room of the space; the one the model shows leading into an enclosed room, kitchen door 102A, is
        # taken as the way out through a service passage, and the room is left out on the 3.3.19 basis (passages)
        if not loc or not loc.get("pt") or not bb or abs(bb[0][2] - z) > CUT_UP or \
                ("exterior" in (d.get("type") or "").lower()) != exterior:
            continue
        px, py = loc["pt"][:2]
        # the wall the door is in: the bounding wall line through the door point
        host = None
        for ax, ay, bx, by, hw in bars:
            ln = math.hypot(bx - ax, by - ay)
            ux, uy = (bx - ax) / ln, (by - ay) / ln
            t = (px - ax) * ux + (py - ay) * uy
            dist = abs((px - ax) * uy - (py - ay) * ux)
            if -0.1 <= t <= ln + 0.1 and dist <= hw + 0.1 and (host is None or dist < host[0]):
                host = (dist, ux, uy, hw)
        if host is None:
            continue
        _, ux, uy, hw = host
        sides = [(px - uy * s * (hw + DOOR_OUT), py + ux * s * (hw + DOOR_OUT)) for s in (1, -1)]
        ins = [bool(L.inside(np.array([x]), np.array([y]), loops)[0]) for x, y in sides]
        if ins.count(True) != 1:
            continue
        sx, sy = sides[ins.index(False)]
        if _room_on(z, sx, sy) is not None:
            continue
        mark = (d["params"].get("Mark") or [""])[0] or str(d.get("id"))
        cell = (_lattice(sx), _lattice(sy))
        known = next((e for e in out if any((cell[0] + a, cell[1] + b) in e["cells"] for a in (-1, 0, 1)
                                            for b in (-1, 0, 1))), None)
        if known is not None:
            known["doors"].append(mark)
            continue
        cells = _fill(z, sx, sy)
        if not cells:
            continue
        X = np.array(sorted(cells))[:, 0] * FLOOR_STEP + FLOOR_STEP / 2
        Y = np.array(sorted(cells))[:, 1] * FLOOR_STEP + FLOOR_STEP / 2
        box = (X.min() - EDGE, Y.min() - EDGE, X.max() + EDGE, Y.max() + EDGE)
        area = len(cells) * FLOOR_STEP * FLOOR_STEP
        toilet = any(any(t in fam for t in TOILET_FIT) and fb[0] < box[2] and box[0] < fb[2] and fb[1] < box[3] and
                     box[1] < fb[3] and ((X >= fb[0]) & (X <= fb[2]) & (Y >= fb[1]) & (Y <= fb[3])).any()
                     for fb, fz0, fz1, fam in _FIT if abs(fz0 - z) < CUT_UP)
        out.append(dict(key=mark, doors=[mark], cells=cells, X=X, Y=Y, box=box, area=area,
                        occupiable=area >= CLOSET_MAX, toilet=toilet))
    for e in out:
        e["doors"] = sorted(e["doors"])
        e["key"] = e["doors"][0]
    _ENC[(num, exterior)] = sorted(out, key=lambda e: e["key"])
    return _ENC[(num, exterior)]


def passages(num):
    """The rooms the STA design leaves out as service passages or storage rooms, not areas occupied on a regular basis
    (NFPA 720 6.5.1.2, 3.3.19): the enclosed rooms behind the doors of room num of an exterior type that are rooms of
    its own tenant space with no room element (design.TENANT pockets, lofts.py: every door into one opens to the space,
    and no other door or opening leads out of it), the room behind kitchen door 102A. A vestibule open to the street
    (109D, 109OPN) is no pocket. E-301 note 7 and SPEC-01 document them (6.5.2.1), COORD-01 asks the architect what
    each is. enclosures(num, exterior=True) records, each with its tenant's panel and its ft2 inside the walls
    (lofts.py) as panel and ft2."""
    pockets = [(t["panel"], p) for t in D.TENANT if num in t["rooms"] for p in t["pockets"]]
    out = []
    for E in enclosures(num, exterior=True):
        hit = next(((panel, p) for panel, p in pockets if set(p["doors"]) & set(E["doors"])), None)
        if hit is not None:
            out.append(dict(E, panel=hit[0], ft2=hit[1]["ft2"]))
    return out


def in_encl(E, x, y):
    """True where (x, y) is on the floor of the enclosed room E (its lattice point nearest is one of its cells)."""
    return (_lattice(x), _lattice(y)) in E["cells"]


def encl_at(num, x, y):
    """The occupiable enclosed room of room num whose floor holds (x, y), or None."""
    return next((E for E in enclosures(num) if E["occupiable"] and in_encl(E, x, y)), None)


_ROOM = {}


def room(num):
    """Geometry of room num, worked out once: z (floor elevation), loops, segs (the wall lines that block the light:
    x0, y0, x1, y1, each run on hw past both ends), X, Y (the floor points: in the outline less its stairs, then those of
    its occupiable enclosed rooms), part (None, or the key of the enclosed room of each point), zone (their HVAC zones)
    and stair (the points of the outline left out as a stair)."""
    if num in _ROOM:
        return _ROOM[num]
    z = _floor(num)
    loops = L.loops_xy(num)
    xs, ys = [p[0] for lp in loops for p in lp], [p[1] for lp in loops for p in lp]
    encs = [E for E in enclosures(num) if E["occupiable"]]
    box = (min([min(xs)] + [E["box"][0] for E in encs]) - 2.0, min([min(ys)] + [E["box"][1] for E in encs]) - 2.0,
           max([max(xs)] + [E["box"][2] for E in encs]) + 2.0, max([max(ys)] + [E["box"][3] for E in encs]) + 2.0)
    segs, bands = [], []
    for w in _GLZ.get("walls", []):
        pts = w.get("tess") or w.get("pts")
        bb = w.get("bbox")
        if not pts or not _stands(w, z) or w.get("kind") == "Curtain" or bb[1][0] < box[0] or bb[0][0] > box[2] or \
                bb[1][1] < box[1] or bb[0][1] > box[3]:
            continue
        hw = (w.get("width") or 0.0) / 2
        parts = [(p, q) for p, q in zip(pts[:-1], pts[1:]) if math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-6]
        bands += [(p[0], p[1], q[0], q[1], hw) for p, q in parts]
        if bb[1][2] < z + LENS_LO or sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in parts) < BLOCK_MIN:
            continue
        for p, q in parts:
            ln = math.hypot(q[0] - p[0], q[1] - p[1])
            ux, uy = (q[0] - p[0]) / ln, (q[1] - p[1]) / ln
            segs.append((p[0] - ux * hw, p[1] - uy * hw, q[0] + ux * hw, q[1] + uy * hw))
    x0 = math.floor(min(xs) / FLOOR_STEP) * FLOOR_STEP + FLOOR_STEP / 2
    y0 = math.floor(min(ys) / FLOOR_STEP) * FLOOR_STEP + FLOOR_STEP / 2
    X, Y = np.meshgrid(np.arange(x0, max(xs), FLOOR_STEP), np.arange(y0, max(ys), FLOOR_STEP))
    X, Y = X.ravel(), Y.ravel()
    m = L.inside(X, Y, loops)
    for lp in loops:
        for i in range(len(lp)):
            a, b = lp[i], lp[(i + 1) % len(lp)]
            m &= _seg_dist(X, Y, a[0], a[1], b[0], b[1]) >= EDGE
    for ax, ay, bx, by, hw in bands:
        m &= _seg_dist(X, Y, ax, ay, bx, by) >= hw
    # a stair in the room is no floor at its level: the flight of the cafe stair in 101 rises from the cafe floor to
    # the M1 landing, and the space under it is closed (walls on both sides and at its top end, the treads over it)
    stair = np.zeros(len(X), dtype=bool)
    for sx0, sy0, sx1, sy1 in D.stair_boxes(ROOMS[num]["level"]):
        stair |= m & (X >= sx0) & (X <= sx1) & (Y >= sy0) & (Y <= sy1)
    X, Y = X[m & ~stair], Y[m & ~stair]
    part = [None] * len(X)
    for E in encs:
        X, Y = np.concatenate([X, E["X"]]), np.concatenate([Y, E["Y"]])
        part += [E["key"]] * len(E["X"])
    _ROOM[num] = dict(z=z, loops=loops, segs=np.array(segs).reshape(-1, 4), X=X, Y=Y, part=np.array(part, dtype=object),
                      zone=zone_at(num, X, Y), stair=int(stair.sum()))
    return _ROOM[num]


def sees(num, x, y, rot):
    """Which floor points of room num an STA at (x, y) facing rot (its family +Y into the room) sees: no blocking wall
    line crosses the line from just in front of its lens (0.25 ft) to the point."""
    G = room(num)
    X, Y, S = G["X"], G["Y"], G["segs"]
    sx, sy = x - math.sin(rot) * 0.25, y + math.cos(rot) * 0.25
    if not len(S):
        return np.ones(len(X), bool)
    ax, ay, bx, by = S[:, 0][None], S[:, 1][None], S[:, 2][None], S[:, 3][None]
    ex, ey = bx - ax, by - ay
    d1 = ex * (sy - ay) - ey * (sx - ax)
    d2 = ex * (Y[:, None] - ay) - ey * (X[:, None] - ax)
    px, py = (X - sx)[:, None], (Y - sy)[:, None]
    d3 = px * (ay - sy) - py * (ax - sx)
    d4 = px * (by - sy) - py * (bx - sx)
    return ~((d1 * d2 < 0) & (d3 * d4 < 0)).any(axis=1)


_NEED = {}


def need(num, x, y, rot):
    """The room size (ft) each floor point of room num needs of an STA at (x, y) facing rot: max(v, 2|w|), v its depth
    in front of the wall and w its distance along it (6.5.5.4.3, 6.5.5.4.4); inf where the STA does not see it or it
    is behind the wall's line. Read only (kept for the next call)."""
    key = (num, round(x, 3), round(y, 3), round(rot, 4))
    if key not in _NEED:
        G = room(num)
        nx, ny = -math.sin(rot), math.cos(rot)
        v = (G["X"] - x) * nx + (G["Y"] - y) * ny
        w = (G["X"] - x) * ny - (G["Y"] - y) * nx
        out = np.maximum(v, 2 * np.abs(w))
        out[(v < -0.01) | ~sees(num, x, y, rot)] = np.inf
        _NEED[key] = out
    return _NEED[key]


RATE_ALL = 6             # up to this many STAs in a group, every set of ratings is tried (7 ** 6 sets)


def rate(num, stas):
    """Ratings of the STAs of room num at stas [(x, y, rot)], and the floor points none of them covers at its largest
    setting (a boolean array over room(num) X, Y): the set of settings with the least total candela (then the least
    highest one) under which every other point is seen and reached by an STA at its rating. The STAs fall into groups
    that share no point either can reach (an STA in an enclosed room and those outside it), and each group is rated
    alone, which gives the same least totals. In a group of up to RATE_ALL STAs every set is tried, in that order; past
    that, from the setting each STA needs for the points nearest it, each rating comes down one setting at a time,
    highest first, while the points it gives up are covered by the others."""
    S = np.vstack([need(num, *s) for s in stas]) if stas else np.full((1, len(room(num)["X"])), np.inf)
    lost = S.min(axis=0) > REACH + 1e-6
    if not stas:
        return [], lost
    near = S <= REACH + 1e-6
    group = list(range(len(stas)))

    def top(k):
        while group[k] != k:
            k = group[k]
        return k
    for i in range(len(stas)):
        for j in range(i + 1, len(stas)):
            if (near[i] & near[j]).any():
                group[top(j)] = top(i)
    out = [None] * len(stas)
    for g in sorted({top(k) for k in range(len(stas))}):
        ks = [k for k in range(len(stas)) if top(k) == g]
        for k, cd in zip(ks, _rate_group(S[ks][:, near[ks].any(axis=0)])):
            out[k] = cd
    return out, lost


def _rate_group(S):
    """Ratings (cd) of the STAs of the rows of S (room sizes they give each point of the columns, every point within
    REACH of one of them): see rate."""
    cover = [[np.packbits(S[k] <= s + 1e-6) for _, s in SETTINGS] for k in range(len(S))]
    want = np.packbits(np.ones(S.shape[1], bool))
    n = len(SETTINGS)
    if len(S) <= RATE_ALL:
        sets = sorted(np.ndindex(*([n] * len(S))),
                      key=lambda c: (sum(SETTINGS[i][0] for i in c), max(SETTINGS[i][0] for i in c), c))
        for c in sets:
            got = np.bitwise_or.reduce([cover[k][i] for k, i in enumerate(c)])
            if not (want & ~got).any():
                return [SETTINGS[i][0] for i in c]
    own = S.argmin(axis=0)
    idx = []
    for k in range(len(S)):
        mine = own == k
        top = S[k][mine].max() if mine.any() else 0.0
        idx.append(next(i for i, (_, s) in enumerate(SETTINGS) if s >= top - 1e-6))
    moved = True
    while moved:
        moved = False
        for k in sorted(range(len(S)), key=lambda k_: (-idx[k_], k_)):
            if idx[k] == 0:
                continue
            trial = idx[:k] + [idx[k] - 1] + idx[k + 1:]
            got = np.bitwise_or.reduce([cover[j][i] for j, i in enumerate(trial)])
            if not (want & ~got).any():
                idx[k] -= 1
                moved = True
    return [SETTINGS[i][0] for i in idx]


def uncovered(num, stas, cds):
    """The floor points of room num that no STA of stas [(x, y, rot)] at its rating cds sees and reaches."""
    ok = np.zeros(len(room(num)["X"]), bool)
    for s, cd in zip(stas, cds):
        ok |= need(num, *s) <= reach(cd) + 1e-6
    return ~ok


# ---- wall spots (the rules of place.py wall_edges, wall_snap and in_front; place.py checks that the copies agree)
def tall_walls(z):
    """The walls of the linked model, not curtain walls, that stand on the floor at elevation z and reach WALL_UP."""
    return [w for w in _GLZ.get("walls", []) if w.get("bbox") and w.get("kind") != "Curtain" and
            w["bbox"][0][2] <= z + 4.0 and w["bbox"][1][2] >= z + WALL_UP]


def edges(num, z, only):
    """Parts (a, b) of the outline of room num that lie along the face of one of the walls only, standing on the floor
    at z (place.py wall_edges)."""
    walls = []
    for w in only:
        bb, pts = w.get("bbox"), w.get("tess") or w.get("pts")
        if not bb or not pts or not _stands(w, z):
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


def facing(num, x, y):
    """The rotation that turns a wall device's +Y from the outline of room num, nearest (x, y), into the room, and the
    inward normal (place.py wall_snap)."""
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
    nx, ny = -uy, ux
    if not L.inside(np.array([px + nx * 0.5]), np.array([py + ny * 0.5]), L.loops_xy(num))[0]:
        nx, ny = -nx, -ny
    return math.atan2(-nx, ny), (nx, ny)


def in_front(num, x, y, rot, d=0.5):
    """True when the point d ft in front of a wall element (its family +Y) is inside room num or on the floor of one of
    its occupiable enclosed rooms."""
    fx, fy = x - math.sin(rot) * d, y + math.cos(rot) * d
    return bool(L.inside(np.array([fx]), np.array([fy]), L.loops_xy(num))[0]) or encl_at(num, fx, fy) is not None


def part_at(num, x, y, rot):
    """The key of the occupiable enclosed room of room num that a wall element at (x, y) facing rot is in (the floor
    in front of it), or None (in the room itself)."""
    E = encl_at(num, x - math.sin(rot) * FRONT, y + math.cos(rot) * FRONT)
    return E["key"] if E is not None else None


def plan_box(x, y, rot, rect, grow=0.0):
    c = WL.sym_corners(x, y, rot, rect)
    return (min(p[0] for p in c) - grow, min(p[1] for p in c) - grow, max(p[0] for p in c) + grow,
            max(p[1] for p in c) + grow)


def box_gap(a, b):
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0.0), max(a[1] - b[3], b[1] - a[3], 0.0))


def spot_ok(lvl, num, z, x, y, rot, rect):
    """True where a wall device (rect, facing rot) at (x, y) hangs on a wall of room num (or of one of its occupiable
    enclosed rooms), out of the wall on the plan, and CO_CLEAR from the doors, windows and curtain walls of its level,
    from the stairs on it (design.stair_boxes: not on a stair's walls, not under its flight), from the kitchen hoods on
    it (design.hood_boxes: the canopy of a Type I hood takes the walls it stands against from about 6.5 ft up, where a
    strobe's lens would be behind it) and from the fittings of the linked model that reach FIT_BAND over the floor
    (place.py co_clear checks the other symbols as well)."""
    if WL.in_wall(lvl, x, y, rot, rect) or not WL.backed(lvl, x, y, rot, rect) or not in_front(num, x, y, rot):
        return False
    b = plan_box(x, y, rot, rect)
    if WL.in_door(lvl, x, y, rot, rect, tol=-CO_CLEAR):
        return False
    for wi in _GLZ.get("windows", []):
        (wx0, wy0, wz0), (wx1, wy1, wz1) = wi["bbox"]
        if wz0 < z + WALL_UP and wz1 > z and box_gap(b, (wx0, wy0, wx1, wy1)) < CO_CLEAR:
            return False
    for rects, bb in _CURTAIN:
        if bb[0][2] < z + WALL_UP and bb[1][2] > z and any(box_gap(b, rb) < CO_CLEAR for _, rb in rects):
            return False
    if any(box_gap(b, sb) < CO_CLEAR for sb in D.stair_boxes(lvl)):
        return False
    if any(box_gap(b, hb) < CO_CLEAR for hb in D.hood_boxes(lvl)):
        return False
    # a fitting counts on the device's own side of its wall only (in front of the back of its symbol): a mirror on the
    # far face of the wall is in the next room
    nx, ny = -math.sin(rot), math.cos(rot)
    bx, by = x + nx * rect[1], y + ny * rect[1]
    return not any(fz1 > z + FIT_BAND[0] and fz0 < z + FIT_BAND[1] and box_gap(b, fb) < CO_CLEAR and
                   max((px - bx) * nx + (py - by) * ny for px in (fb[0], fb[2]) for py in (fb[1], fb[3])) > 0.0
                   for fb, fz0, fz1, _ in _FIT)


def wall_runs(num):
    """The parts of room num's outline along a tall solid wall, each (a, (ux, uy), length, rot, (nx, ny))."""
    z = room(num)["z"]
    out = []
    for a, b in edges(num, z, tall_walls(z)):
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        rot, n = facing(num, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        out.append((a, ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln), ln, rot, n))
    return out


def pair_spot(num, lvl, zx, zy, clear=None):
    """The spots of a CO detector and its STA on one wall of room num, CO_PAIR ft apart along it, both spot_ok and
    (clear(x, y, rot, rect, also) where given: the other symbols, also the boxes placed with it) clear of the others,
    the middle of the two nearest (zx, zy): (cx, cy, sx, sy, rot), or None (place.py wall_pairs)."""
    z = room(num)["z"]
    rc, rs = RECT["CO"], RECT["STA"]
    best = None
    for a, (ux, uy), ln, rot, (nx, ny) in wall_runs(num):
        t = CO_END
        while t <= ln - CO_END + 1e-6:
            for sg in (1, -1):
                ts = t + sg * CO_PAIR
                if not CO_END - 1e-6 <= ts <= ln - CO_END + 1e-6:
                    continue
                px, py = a[0] + ux * t, a[1] + uy * t
                cx, cy = px + nx * (-rc[1] + 0.02), py + ny * (-rc[1] + 0.02)
                sx, sy = a[0] + ux * ts + nx * (-rs[1] + 0.02), a[1] + uy * ts + ny * (-rs[1] + 0.02)
                score = math.hypot((cx + sx) / 2 - zx, (cy + sy) / 2 - zy)
                if best is not None and score >= best[0]:
                    continue
                if spot_ok(lvl, num, z, cx, cy, rot, rc) and spot_ok(lvl, num, z, sx, sy, rot, rs) and \
                        (clear is None or (clear(cx, cy, rot, rc, []) and
                                           clear(sx, sy, rot, rs, [plan_box(cx, cy, rot, rc)]))):
                    best = (score, cx, cy, sx, sy, rot)
            t += 0.25
    return best[1:] if best else None


def encl_runs(num):
    """The parts of the tall solid walls of the occupiable enclosed rooms of room num that face their floor (the face
    of the wall where the floor FRONT ft in front of it is the room's), each (a, (ux, uy), length, rot, (nx, ny)) as
    wall_runs gives them."""
    z = room(num)["z"]
    out = []
    for E in enclosures(num):
        if not E["occupiable"]:
            continue
        x0, y0, x1, y1 = E["box"]
        for w in tall_walls(z):
            bb, pts = w["bbox"], w.get("tess") or w.get("pts")
            if not pts or bb[1][0] < x0 - 1.0 or bb[0][0] > x1 + 1.0 or bb[1][1] < y0 - 1.0 or bb[0][1] > y1 + 1.0:
                continue
            hw = (w.get("width") or 0.0) / 2
            for p, q in zip(pts[:-1], pts[1:]):
                ln = math.hypot(q[0] - p[0], q[1] - p[1])
                if ln < 1e-6:
                    continue
                ux, uy = (q[0] - p[0]) / ln, (q[1] - p[1]) / ln
                ts = np.arange(0.0, ln + 1e-9, 0.25)
                for sg in (1, -1):
                    nx, ny = -uy * sg, ux * sg
                    ok = [in_encl(E, p[0] + ux * t + nx * (hw + FRONT), p[1] + uy * t + ny * (hw + FRONT)) for t in ts]
                    k = 0
                    while k < len(ts):
                        if not ok[k]:
                            k += 1
                            continue
                        j = k
                        while j + 1 < len(ts) and ok[j + 1]:
                            j += 1
                        a = (p[0] + ux * ts[k] + nx * hw, p[1] + uy * ts[k] + ny * hw)
                        out.append((a, (ux, uy), ts[j] - ts[k], math.atan2(-nx, ny), (nx, ny)))
                        k = j + 1
    return out


def sta_spots(num, lvl, step=SPOT_STEP):
    """Spots for an STA along the tall solid walls of room num and of its occupiable enclosed rooms, step ft apart from
    CO_END along each part to CO_END short of its end, that are spot_ok: [(x, y, rot)]."""
    z = room(num)["z"]
    rs = RECT["STA"]
    out = []
    for a, (ux, uy), ln, rot, (nx, ny) in wall_runs(num) + encl_runs(num):
        n = int(math.floor((ln - 2 * CO_END) / step + 1e-6))
        for k in range(n + 1):
            t = CO_END + k * step
            x, y = a[0] + ux * t + nx * (-rs[1] + 0.02), a[1] + uy * t + ny * (-rs[1] + 0.02)
            if spot_ok(lvl, num, z, x, y, rot, rs):
                out.append((round(x, 3), round(y, 3), round(rot, 4)))
    return out


def _reached(num, stas):
    ok = np.zeros(len(room(num)["X"]), bool)
    for s in stas:
        ok |= need(num, *s) <= REACH + 1e-6
    return ok


def design(num, fixed, spots):
    """Further STAs for room num, beyond fixed [(x, y, rot)] (the STAs within 10 ft of the detectors), from spots
    [(x, y, rot)] (sta_spots clear of the other symbols): while a floor point is left that no STA sees and reaches at
    the largest setting, the spot CO_GAP clear of the STAs so far that sees and reaches most of what is left, ties to
    the one that needs the smaller square for it; then, last chosen first, each one the others make needless is
    dropped. Returns [(x, y, rot)]; asserts that the floor gets covered."""
    rs = RECT["STA"]
    left = ~_reached(num, fixed)
    boxes = [plan_box(*s, rs) for s in fixed]
    out = []
    while left.any():
        best = None
        for s in spots:
            hit = left & (need(num, *s) <= REACH + 1e-6)
            n = int(hit.sum())
            if not n or any(box_gap(plan_box(*s, rs), b) < CO_GAP for b in boxes):
                continue
            key = (-n, float(need(num, *s)[hit].max()))
            if best is None or key < best[0]:
                best = (key, s)
        assert best is not None, f"room {num}: {int(left.sum())} floor points that no STA spot can see and reach"
        s = best[1]
        out.append(s)
        boxes.append(plan_box(*s, rs))
        left &= ~(need(num, *s) <= REACH + 1e-6)
    for s in out[::-1]:
        rest = [t for t in out if t != s]
        if _reached(num, fixed + rest).all():
            out = rest
    return out
