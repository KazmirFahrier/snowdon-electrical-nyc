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
    unchanged): coverage in the occupiable areas (6.5.1.2, 3.3.19); not over 1000 cd (6.5.3.4); polar dispersion of UL
    1971 or equivalent (6.5.4); the whole lens 80 to 96 in above the floor (6.5.5.1); room spacing by Table
    6.5.5.4.1(a) (6.5.5.4.1), for an appliance at the halfway distance of its wall (6.5.5.4.3); off center or in a
    nonsquare room, the room size is the greater of the distance to the farthest wall and twice the distance to the
    farthest adjacent wall (6.5.5.4.4); a nonsquare room is encompassed by one square or subdivided into squares
    (6.5.5.4.5); several appliances in a room or in view flash in synchronization (6.5.5.4.2). A.6.5.5.4: irregular
    areas and areas with dividers or partitions need appliances placed so that light from the appliance is not
    blocked.

The rule (placement, the further STAs, the ratings and the check in place.py): an STA covers the square of Table
6.5.5.4.1(a) for its rating that lies in front of it, centered on it along its wall. A floor point at depth v in front
of the wall and w along it needs the room size max(v, 2|w|) (6.5.5.4.3, 6.5.5.4.4); the squares of the STAs of a
space together take in its whole floor (6.5.5.4.5). An STA sees a point unless a wall of the linked model stands
between them that reaches the bottom of the lens (LENS_LO over the floor) and is BLOCK_MIN or longer: a curtain wall or
storefront is glass, and a shorter piece is a column wrap or pilaster, not a partition. Every point of the floor of a
space (the FLOOR_STEP grid in its outline, EDGE or more in from it and out of the walls) must be seen by an STA whose
rated square reaches it. All the STAs of a space are on one notification circuit and flash on an alarm of any CO
detector of the space (915-01(g)(2)), so a point may be covered by the STA of another HVAC zone of its space; all the
STAs flash in synchronization, across their circuits (6.5.5.4.2). The STAs by the detectors come first
(915-01(g)(1)); where they leave points, further STAs go on the wall spots that cover the most of what is left
(design). Each rating is a wall setting of a listed amber strobe (SETTINGS): of the sets of settings that leave no
point uncovered, the one with the least total candela (rate).
"""
import json
import math
import os
import re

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


_ROOM = {}


def room(num):
    """Geometry of room num, worked out once: z (floor elevation), loops, segs (the wall lines that block the light:
    x0, y0, x1, y1, each run on hw past both ends), X, Y (the floor points) and zone (their HVAC zones)."""
    if num in _ROOM:
        return _ROOM[num]
    z = L.daylight.room_base(ROOMS[num], L.LEVEL_ELEV)
    loops = L.loops_xy(num)
    xs, ys = [p[0] for lp in loops for p in lp], [p[1] for lp in loops for p in lp]
    box = (min(xs) - 2.0, min(ys) - 2.0, max(xs) + 2.0, max(ys) + 2.0)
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
    X, Y = X[m], Y[m]
    _ROOM[num] = dict(z=z, loops=loops, segs=np.array(segs).reshape(-1, 4), X=X, Y=Y, zone=zone_at(num, X, Y))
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


RATE_ALL = 6             # up to this many STAs in a room, every set of ratings is tried (7 ** 6 sets)


def rate(num, stas):
    """Ratings of the STAs of room num at stas [(x, y, rot)], and the floor points none of them covers at its largest
    setting (a boolean array over room(num) X, Y): the set of settings with the least total candela (then the least
    highest one) under which every other point is seen and reached by an STA at its rating. Every set is tried, in that
    order, up to RATE_ALL STAs; past that, from the setting each STA needs for the points nearest it, each rating comes
    down one setting at a time, highest first, while the points it gives up are covered by the others."""
    S = np.vstack([need(num, *s) for s in stas]) if stas else np.full((1, len(room(num)["X"])), np.inf)
    lost = S.min(axis=0) > REACH + 1e-6
    if not stas:
        return [], lost
    cover = [[np.packbits(S[k] <= s + 1e-6) for _, s in SETTINGS] for k in range(len(stas))]
    want = np.packbits(~lost)
    n = len(SETTINGS)
    if len(stas) <= RATE_ALL:
        sets = sorted(np.ndindex(*([n] * len(stas))),
                      key=lambda c: (sum(SETTINGS[i][0] for i in c), max(SETTINGS[i][0] for i in c), c))
        for c in sets:
            got = np.bitwise_or.reduce([cover[k][i] for k, i in enumerate(c)])
            if not (want & ~got).any():
                return [SETTINGS[i][0] for i in c], lost
    own = S.argmin(axis=0)
    idx = []
    for k in range(len(stas)):
        mine = (own == k) & ~lost
        top = S[k][mine].max() if mine.any() else 0.0
        idx.append(next(i for i, (_, s) in enumerate(SETTINGS) if s >= top - 1e-6))
    moved = True
    while moved:
        moved = False
        for k in sorted(range(len(stas)), key=lambda k_: (-idx[k_], k_)):
            if idx[k] == 0:
                continue
            trial = idx[:k] + [idx[k] - 1] + idx[k + 1:]
            got = np.bitwise_or.reduce([cover[j][i] for j, i in enumerate(trial)])
            if not (want & ~got).any():
                idx[k] -= 1
                moved = True
    return [SETTINGS[i][0] for i in idx], lost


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
    """True when the point d ft in front of a wall element (its family +Y) is inside room num."""
    return bool(L.inside(np.array([x - math.sin(rot) * d]), np.array([y + math.cos(rot) * d]), L.loops_xy(num))[0])


def plan_box(x, y, rot, rect, grow=0.0):
    c = WL.sym_corners(x, y, rot, rect)
    return (min(p[0] for p in c) - grow, min(p[1] for p in c) - grow, max(p[0] for p in c) + grow,
            max(p[1] for p in c) + grow)


def box_gap(a, b):
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0.0), max(a[1] - b[3], b[1] - a[3], 0.0))


def spot_ok(lvl, num, z, x, y, rot, rect):
    """True where a wall device (rect, facing rot) at (x, y) hangs on a wall of room num, out of the wall on the plan,
    and CO_CLEAR from the doors, windows and curtain walls of its level (place.py wall_spot_ok checks the other symbols
    as well)."""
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
    return True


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


def sta_spots(num, lvl, step=SPOT_STEP):
    """Spots for an STA along the tall solid walls of room num, step ft apart from CO_END along each part to CO_END
    short of its end, that are spot_ok: [(x, y, rot)]."""
    z = room(num)["z"]
    rs = RECT["STA"]
    out = []
    for a, (ux, uy), ln, rot, (nx, ny) in wall_runs(num):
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
