"""The loft stories of the two-story dwelling units: their floors, floor areas, stairs, and what is over the units.

A two-story unit is one room of the architectural model that rises through two stories (occupancy "Residential Two
Story": units 204, 405 and 406). Its upper story, the loft, is a finish floor of the model (data/export_floors.json,
revit/py/extract_floors.py) over part of the unit: unit 204 (L2) Finish Floor - Laminate on L3; unit 405 (L4) Finish
Floor - Laminate on L5 at -2'-4" (top el. 43.17 ft, on the structural model's concrete on metal deck at the same
height); unit 406 (L4) Finish Floor - Laminate on L5. loft_floor() finds it: a finish floor 7 ft or more above the
unit's floor and 1 ft or more below the top of the room, at least half of whose outline lies over the unit.

Floor area: NEC 220.11 (2020 edition, which the NYC Electrical Code adopts without amendment there; 220.12 in the 2017
edition): "The floor area for each floor shall be calculated from the outside dimensions of the building, dwelling
unit, or other area involved." The loft's area (outside_area) is the part of its floor over the unit (inside the
unit's room outline, which leaves out the shafts beside it: the 406 loft floor as drawn also runs over the elevator 2
core), taken out to the outside face of the walls that enclose it on the loft story, with the corner blocks where two
of them meet; along its open side (the guard over the story below) it ends at the edge of the floor. An enclosing wall
stands 4 ft or more within the 8 ft over the loft floor, and the loft floor lies within PROBE of its face with no
other wall between them, so a shaft wall behind the unit's own wall (the concrete core of elevator 2 behind the 3 1/8 in
chase walls of 204 and 406) is not one. Counted on a CELL raster.

The loft of unit 405 is drawn (E-104.3, E-204.3): its stair, landing and floor line (below) are read off the plans
and the wall data, for the luminaires (lighting.py unit section), the receptacles (devices.py) and the controls
(place.py) of the loft story.

Run: python3 calcs/lofts.py (prints each loft)
"""
import json
import math
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(name):
    p = os.path.join(ROOT, "data", name)
    return json.load(open(p)) if os.path.exists(p) else {}


_A = _load("export_Architectural.json")
_F = _load("export_floors.json")
_G = _load("export_glazing.json")
ROOMS = {r["number"]: r for r in _A.get("rooms", [])}
LEVEL_Z = {lv["name"]: lv["elev"] for lv in _A.get("levels", [])}
CELL = 0.05             # ft: raster of the area count
PROBE = 0.6             # ft: how far behind a wall face the loft floor may start (column pilasters in the wall line)
STORY = 8.0             # ft over the loft floor in which its walls stand
STAND = 4.0             # ft: a wall that stands at least this much of STORY encloses the loft story
JOIN = 1.5              # ft: two walls meet at a corner where their lines cross within this of both ends


def _loops(lps):
    return [[(p[0], p[1]) for p in (lp[:-1] if lp[0] == lp[-1] else lp)] for lp in lps if len(lp) >= 3]


def _pip(X, Y, loops):
    """Even-odd point-in-polygon over several loops, numpy arrays."""
    m = np.zeros(np.shape(X), dtype=bool)
    for lp in loops:
        n = len(lp)
        for i in range(n):
            (x0, y0), (x1, y1) = lp[i], lp[(i + 1) % n]
            if y0 == y1:
                continue
            m ^= ((y0 > Y) != (y1 > Y)) & (X < x0 + (Y - y0) * (x1 - x0) / (y1 - y0))
    return m


def room_floor(num):
    r = ROOMS[num]
    return LEVEL_Z[r["level"]] + ((r["params"].get("Base Offset") or [0.0])[0] or 0.0)


def two_story_units():
    return sorted((n for n, r in ROOMS.items()
                   if ((r["params"].get("Occupancy") or ["", ""])[1] or "") == "Residential Two Story"),
                  key=lambda n: int("".join(c for c in n if c.isdigit())))


def loft_floor(num):
    """The loft floor of two-story unit num: dict(id, type, level, off, z (top), loops)."""
    r = ROOMS[num]
    z0 = room_floor(num)
    top = z0 + r["height"]
    rl = _loops(r["loops"])
    found = []
    for f in (_F.get("links") or {}).get("Architectural", []):
        if f["kind"] != "floor" or not f["type"].startswith("Finish Floor") or f.get("offset") is None:
            continue
        z = f["level_elev"] + f["offset"]
        lps = _loops(f.get("loops") or [])
        if not lps or not z0 + 7.0 <= z <= top - 1.0:
            continue
        xs, ys = [p[0] for lp in lps for p in lp], [p[1] for lp in lps for p in lp]
        X, Y = np.meshgrid(np.arange(min(xs) + 0.25, max(xs), 0.5), np.arange(min(ys) + 0.25, max(ys), 0.5))
        on = _pip(X, Y, lps)
        if on.sum() and (on & _pip(X, Y, rl)).sum() >= 0.5 * on.sum():
            found.append(dict(id=f["id"], type=f["type"], level=f["level"], off=round(f["offset"], 4),
                              z=round(z, 4), loops=lps))
    assert len(found) == 1, f"unit {num}: {len(found)} loft floors found"
    return found[0]


def _walls(z):
    """Straight walls standing STAND ft or more within the STORY ft over a floor at elevation z."""
    out = []
    for w in _G.get("walls", []):
        bb, pts = w.get("bbox"), w.get("pts")
        hw = (w.get("width") or 0.0) / 2
        if not bb or not pts or w.get("curve") != "Line" or hw < 0.05:
            continue
        if min(bb[1][2], z + STORY) - max(bb[0][2], z) < STAND:
            continue
        (ax, ay), (bx, by) = pts[0][:2], pts[-1][:2]
        ln = math.hypot(bx - ax, by - ay)
        if ln <= 0.1:
            continue
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        # along the wall: half its width past each end, or for an axis-aligned wall its box, which reaches the face of
        # the wall it joins (walls.py _wall_rects)
        lo, hi = -hw, ln + hw
        if abs(ux) < 1e-6 or abs(uy) < 1e-6:
            if abs(uy) < 1e-6:
                e0, e1 = sorted(((bb[0][0] - ax) * ux, (bb[1][0] - ax) * ux))
            else:
                e0, e1 = sorted(((bb[0][1] - ay) * uy, (bb[1][1] - ay) * uy))
            lo, hi = max(min(e0, 0.0), -JOIN), min(max(e1, ln), ln + JOIN)
        out.append(dict(id=w["id"], type=w["type"], a=(ax, ay), u=(ux, uy), ln=ln, hw=hw, lo=lo, hi=hi))
    return out


def outside_area(num, floor=None):
    """Loft floor area of unit num from the outside dimensions (module docstring): ft2."""
    return float(outside_region(num, floor)[2].sum()) * CELL * CELL


def outside_region(num, floor=None):
    """(x cells, y cells, region, loft floor over the unit) of the loft of unit num on the CELL raster: the region the
    outside dimensions take in (module docstring)."""
    f = floor or loft_floor(num)
    lps = f["loops"]
    xs, ys = [p[0] for lp in lps for p in lp], [p[1] for lp in lps for p in lp]
    gx = np.arange(min(xs) - 2.0 + CELL / 2, max(xs) + 2.0, CELL)
    gy = np.arange(min(ys) - 2.0 + CELL / 2, max(ys) + 2.0, CELL)
    X, Y = np.meshgrid(gx, gy)
    base = _pip(X, Y, lps) & _pip(X, Y, _loops(ROOMS[num]["loops"]))

    def ij(qx, qy):
        return (np.clip(np.round((qy - gy[0]) / CELL).astype(int), 0, len(gy) - 1),
                np.clip(np.round((qx - gx[0]) / CELL).astype(int), 0, len(gx) - 1))

    walls = _walls(f["z"])
    bands = []
    for w in walls:
        s = (X - w["a"][0]) * w["u"][0] + (Y - w["a"][1]) * w["u"][1]
        t = -(X - w["a"][0]) * w["u"][1] + (Y - w["a"][1]) * w["u"][0]
        bands.append((s, t, (s >= w["lo"]) & (s <= w["hi"]) & (np.abs(t) <= w["hw"])))
    any_wall = np.zeros(X.shape, dtype=bool)
    for _, _, b in bands:
        any_wall |= b
    region = base.copy()
    enclosing = []
    steps = int(round(PROBE / CELL))
    for w, (s, t, b) in zip(walls, bands):
        # a cell of the wall's band counts where the loft floor lies behind its face along the normal, PROBE ft or less
        # away, with no other wall between; so do the cells between the face and the floor (a column pilaster in the
        # wall line)
        if not b.any():
            continue
        sb = s[b]
        fx, fy = w["a"][0] + w["u"][0] * sb, w["a"][1] + w["u"][1] * sb
        nx, ny = -w["u"][1], w["u"][0]
        hit = np.zeros(sb.shape, dtype=bool)
        outside = ~base[b]          # a wall standing on the loft floor (an inner partition) encloses nothing
        for side in (1.0, -1.0):
            first = np.zeros(sb.shape, dtype=int)
            blocked = ~outside
            path = []
            for k in range(1, steps + 1):
                d = side * (w["hw"] + k * CELL)
                i, j = ij(fx + nx * d, fy + ny * d)
                on = base[i, j]
                first[on & ~blocked & (first == 0)] = k
                blocked |= any_wall[i, j] & ~on
                path.append((i, j))
            for k, (i, j) in enumerate(path, 1):
                sel = first > k
                region[i[sel], j[sel]] = True
            hit |= first > 0
        if hit.any():
            m = np.zeros(X.shape, dtype=bool)
            m[b] = hit
            region |= m
            enclosing.append((w, s, t))
    # two enclosing walls that meet (their lines cross square within JOIN of both walls): each runs on to the outside
    # face of the other, through the corner (a gap at a column, or a wall drawn short of the corner)
    for i, (wa, sa, ta) in enumerate(enclosing):
        for wb, sb_, tb in enclosing[i + 1:]:
            cr = wa["u"][0] * wb["u"][1] - wa["u"][1] * wb["u"][0]
            if abs(cr) < 0.9:
                continue
            dx, dy = wb["a"][0] - wa["a"][0], wb["a"][1] - wa["a"][1]
            ka = (dx * wb["u"][1] - dy * wb["u"][0]) / cr
            kb = (dx * wa["u"][1] - dy * wa["u"][0]) / cr
            if not (wa["lo"] - JOIN <= ka <= wa["hi"] + JOIN and wb["lo"] - JOIN <= kb <= wb["hi"] + JOIN):
                continue
            for w, s, t, k, other in ((wa, sa, ta, ka, wb), (wb, sb_, tb, kb, wa)):
                region |= (np.abs(t) <= w["hw"]) & (s >= min(w["lo"], k - other["hw"])) & \
                          (s <= max(w["hi"], k + other["hw"])) & ((s < w["lo"]) | (s > w["hi"]))
            region |= (np.abs(ta) <= wa["hw"]) & (np.abs(tb) <= wb["hw"])
    return gx, gy, region, base


def floor_area(f):
    """Area of a floor's outline as drawn (even-odd over its loops), ft2."""
    a = 0.0
    for lp in f["loops"]:
        s = sum(lp[i][0] * lp[(i + 1) % len(lp)][1] - lp[(i + 1) % len(lp)][0] * lp[i][1] for i in range(len(lp)))
        a += abs(s) / 2
    return a


FLOORS = {n: loft_floor(n) for n in two_story_units()}
AREAS = {n: round(outside_area(n, f), 1) for n, f in FLOORS.items()}

# ---------------------------------------------------------------------------------- the loft drawn: unit 405 (E-104.3)
# What the export does not give is read off the plans of set r6 and the model data named.
# The stair: the export has no stairs, so it is read off the enlarged plan of the story below (E-104.2): a straight
# run x0 to x1 by y0 to y1, 3'-3 1/2" wide along the south face of the bathroom and kitchen core, rising from its foot
# (the end named) on the living room floor (L4) to the landing of the loft floor at the other end.
STAIRS = {"405": dict(x0=-16.68, x1=-0.17, y0=-16.43, y1=-13.14, foot="W")}
# The landing: the part of the loft floor outline (export_floors.json) beyond the top of the stair, x0, y0, x1, y1 (to
# the face of the exterior wall), and the inner edge where it meets the rest of the loft (y = y1 for 405).
LANDINGS = {"405": dict(box=(-0.156, -16.375, 3.094, -12.306), edge=("y", -12.306, 1.0))}
# The floor line of the loft (210.52(A)), from the top of the stair round to the stair again: vertices (x, y, edge),
# edge = what the line runs along from that vertex to the next: "wall", the face of a wall of the loft story, or
# "guard", the guard at an open edge of the loft floor, which is wall space (210.52(A)(2)(3)); None ends it. The
# guard follows the loft floor outline; the wall faces are those of the L5 walls (export_glazing.json): exterior
# 752690 and party 1995473 at x -19.76, partition 841004 at y 2.063, party 1995130 and exterior 752749 at x 3.094.
FLOOR_LINE = {"405": [(-0.156, -13.14, "guard"), (-0.156, -12.306, "guard"), (-19.76, -12.306, "wall"),
                      (-19.76, 2.063, "wall"), (3.094, 2.063, "wall"), (3.094, -16.375, "guard"),
                      (-0.156, -16.375, None)]}
DRAWN = sorted(FLOOR_LINE)              # lofts drawn with their luminaires, receptacles and controls (E-104.3, E-204.3)


def on_stair(num, x, y, grow=0.0):
    """True when (x, y) is over unit num's loft stair (its plan box grown by `grow`)."""
    s = STAIRS.get(num)
    return bool(s) and s["x0"] - grow <= x <= s["x1"] + grow and s["y0"] - grow <= y <= s["y1"] + grow


def clip(loop, axis, at, keep):
    """The part of polygon loop on one side of the line axis = at ("x" or "y"): keep = +1 the side above, -1 below
    (Sutherland-Hodgman, one edge)."""
    k = 0 if axis == "x" else 1
    out = []
    n = len(loop)
    for i in range(n):
        p, q = loop[i], loop[(i + 1) % n]
        ip, iq = (p[k] - at) * keep >= 0, (q[k] - at) * keep >= 0
        if ip:
            out.append(p)
        if ip != iq:
            t = (at - p[k]) / (q[k] - p[k])
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def main_floor(num):
    """The loft floor outline of unit num inside the unit's room box and without its stair landing: list of loops."""
    xs = [p[0] for lp in _loops(ROOMS[num]["loops"]) for p in lp]
    out = []
    for lp in FLOORS[num]["loops"]:
        lp = clip(clip(lp, "x", min(xs), 1), "x", max(xs), -1)
        if num in LANDINGS:
            axis, at, keep = LANDINGS[num]["edge"]
            lp = clip(lp, axis, at, keep)
        if len(lp) >= 3:
            out.append(lp)
    return out


def floor_line(num):
    """[(x0, y0, x1, y1, edge, length)] segments of the floor line of the loft of unit num."""
    v = FLOOR_LINE[num]
    return [(a[0], a[1], b[0], b[1], a[2], math.hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(v, v[1:])]


def at_line(num, s):
    """(x, y, edge, unit vector along) of the point s ft along the floor line of the loft of unit num."""
    for x0, y0, x1, y1, edge, ln in floor_line(num):
        if s <= ln + 1e-9:
            return x0 + (x1 - x0) * s / ln, y0 + (y1 - y0) * s / ln, edge, ((x1 - x0) / ln, (y1 - y0) / ln)
        s -= ln
    raise ValueError(f"loft {num}: {s:.2f} ft past the end of the floor line")


if __name__ == "__main__":
    for n, f in FLOORS.items():
        print(f"unit {n}: loft floor {f['id']} {f['type']} on {f['level']} at {f['off']:+.2f} ft (el. {f['z']:.2f}), "
              f"{floor_area(f):.1f} ft2 as drawn, {AREAS[n]:.1f} ft2 from the outside dimensions (220.11)")
