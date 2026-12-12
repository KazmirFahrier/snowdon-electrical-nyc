"""The loft stories of the two-story dwelling units: their floors, floor areas, stairs, and what is over the units.

A two-story unit is one room of the architectural model that rises through two stories (occupancy "Residential Two
Story": units 204, 405 and 406). Its upper story, the loft, is a finish floor of the model (data/export_floors.json,
revit/py/extract_floors.py) over part of the unit: unit 204 (L2) Finish Floor - Laminate on L3; unit 405 (L4) Finish
Floor - Laminate on L5 at -2'-4" (top el. 43.17 ft, on the structural model's concrete on metal deck at the same
height); unit 406 (L4) Finish Floor - Laminate on L5. loft_floor() finds it: a finish floor 7 ft or more above the
unit's floor and 1 ft or more below the top of the room, at least half of whose outline lies over the unit.

Floor area: NEC 220.11 (2020 edition, which the NYC Electrical Code adopts without amendment there; 220.12 in the 2017
edition): "The floor area for each floor shall be calculated from the outside dimensions of the building, dwelling
unit, or other area involved"; 220.82(B)(1) says the same for each floor of a dwelling unit. Every story of a unit is
measured that way (design.py, the 3 VA/ft2 load of 220.14(J), 220.82(B)(1) and 220.84(C)(1)):
  - the unit's own story (unit_area): the outline of its room (the outer loop, so the columns and chases standing
    inside the unit count) out to the outside faces of the walls that enclose it;
  - the loft (outside_area): the part of its floor over the unit (inside the unit's room outline, which leaves out the
    shafts beside it: the 406 loft floor as drawn also runs over the elevator 2 core), out to the outside faces of the
    walls that enclose it on the loft story; along its open side (the guard over the story below) it ends at the edge
    of the floor.
The outside face of every enclosing wall: exterior and corridor walls, and party walls to their far face, so a party
wall counts with both units it separates; where two of them meet, the corner block too. An enclosing wall stands 4 ft
or more within the 8 ft over the floor, and the floor lies within PROBE of its face with no other wall between them, so
a shaft wall behind the unit's own wall (the concrete core of elevator 2 behind the 3 1/8 in chase walls of 204 and
406) is not one, and a column pilaster in the wall line, which the room outline steps round, counts with the wall.
Counted on a CELL raster. The conditioned floor area inside the walls (the room area of the model plus INSIDE, the
loft floor over the unit) sizes the heat pump and the unit's branch-circuit allowances instead (design.py).

The other areas whose loads come from their floor area are measured by the same rule (space_area): each tenant space
(the Table 220.12 general lighting load and the 220.14(K) 1 VA/ft2 office receptacle load) and the garage (its Table
220.12 minimum, against the ELI-1 allowance). Each floor of the area is the union of its rooms on that floor (the outer
loop of each room, taken one room at a time; FLOOR_JOIN; the cafe mezzanine 200 is a floor of its own), with the rooms
of the area that have no room element in the model (pockets): an enclosed space behind a door of the area whose doors
all open into the area, as the toilet rooms of the stores, the cafe and the offices, the cafe closet 101A, the room
behind kitchen door 102A and the booster pump room behind garage door P01. A space with a room element of its own (a
stair, a corridor), or with a door or opening to anywhere else (the entry alcove of 109, open to the street through
109OPN), is not the area's. So a wall between two rooms of one tenant (cafe 101 and kitchen 102, a store and its toilet
room) counts once, out to the outside faces of the walls that enclose it: exterior walls, and the demising walls between
tenants, and between a tenant and the house spaces, to their far face. That is the party-wall rule of the dwelling
units: 220.11 measures "the area involved" from its outside dimensions, and the feeder of each tenant carries the whole
of its space, so a demising wall counts with both spaces it separates (a few square feet of lighting load counted twice
at the service, on the safe side). A storefront is a curtain wall with no thickness in the model, which the walls here
leave out: the floor ends at the room outline drawn along the glass (along the 105 storefront the model also has a chase
wall on the glass line, which counts to its outside face, 3/4 in past the glass; the recessed entries, outside the
glass, do not). The room areas inside the walls stay the basis of the tenant heat pumps and receptacle allowances
(design.py) and of the lighting power allowances (lighting.py, NYCECC C405.3).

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
_S = _load("export_Structural.json")
ROOMS = {r["number"]: r for r in _A.get("rooms", [])}
LEVEL_Z = {lv["name"]: lv["elev"] for lv in _A.get("levels", [])}
CELL = 0.05             # ft: raster of the area count
PROBE = 1.0             # ft: how far behind a wall face the floor may start (column pilasters in the wall line: the
#                         room outlines step 0.8 ft round those of the west walls of 202, 303 and 403)
STORY = 8.0             # ft over the floor in which its walls stand
STAND = 4.0             # ft: a wall that stands at least this much of STORY encloses the story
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


def _walls(z, box=None):
    """Straight walls standing STAND ft or more within the STORY ft over a floor at elevation z (only those whose box
    comes within 2 ft of the plan box (x0, y0, x1, y1), where one is given: the others take no cell of it)."""
    out = []
    for w in _G.get("walls", []):
        bb, pts = w.get("bbox"), w.get("pts")
        hw = (w.get("width") or 0.0) / 2
        if not bb or not pts or w.get("curve") != "Line" or hw < 0.05:
            continue
        if min(bb[1][2], z + STORY) - max(bb[0][2], z) < STAND:
            continue
        if box and (bb[0][0] > box[2] + 2.0 or bb[1][0] < box[0] - 2.0 or bb[0][1] > box[3] + 2.0 or
                    bb[1][1] < box[1] - 2.0):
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


def outside_area(num, floor=None, clip=True, added=None):
    """Floor area of the loft of unit num (or of the floor given) from the outside dimensions (module docstring):
    ft2."""
    return float(outside_region(num, floor, clip, added)[2].sum()) * CELL * CELL


def _pip_grid(gx, gy, loops):
    """_pip over the grid of x cells gx by y cells gy (rows y): the same cells, each edge worked only over the rows it
    spans (the others it leaves as they are)."""
    m = np.zeros((len(gy), len(gx)), dtype=bool)
    X = gx[None, :]
    for lp in loops:
        n = len(lp)
        for i in range(n):
            (x0, y0), (x1, y1) = lp[i], lp[(i + 1) % n]
            if y0 == y1:
                continue
            r0, r1 = np.searchsorted(gy, min(y0, y1), "left"), np.searchsorted(gy, max(y0, y1), "right")
            if r0 >= r1:
                continue
            Y = gy[r0:r1, None]
            m[r0:r1] ^= ((y0 > Y) != (y1 > Y)) & (X < x0 + (Y - y0) * (x1 - x0) / (y1 - y0))
    return m


def _label(m):
    """Connected parts (cells side by side) of the True cells of the boolean raster m, joined run by run along its
    rows: (labels, 0 off m and k = 1, 2, ... on part k; edge, edge[k] True where part k reaches the border of m)."""
    h, w = m.shape
    pad = np.zeros((h, w + 2), dtype=np.int8)
    pad[:, 1:-1] = m
    d = np.diff(pad, axis=1)
    r0, c0 = np.nonzero(d == 1)          # runs: first cell (row by row, left to right) ...
    c1 = np.nonzero(d == -1)[1]          # ... and one past the last, in the same order
    r0, c0, c1 = r0.tolist(), c0.tolist(), c1.tolist()
    first = np.searchsorted(np.array(r0, dtype=int), np.arange(h + 2)).tolist()
    parent = list(range(len(r0)))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for r in range(h - 1):
        i, i1, j, j1 = first[r], first[r + 1], first[r + 1], first[r + 2]
        while i < i1 and j < j1:
            if c0[i] < c1[j] and c0[j] < c1[i]:
                a, b = root(i), root(j)
                if a != b:
                    parent[b] = a
            if c1[i] < c1[j]:
                i += 1
            else:
                j += 1
    ids = {}
    part = [ids.setdefault(root(k), len(ids) + 1) for k in range(len(r0))]
    lab = np.zeros((h, w), dtype=np.int32)
    edge = np.zeros(len(ids) + 1, dtype=bool)
    for k, p in enumerate(part):
        lab[r0[k], c0[k]:c1[k]] = p
        if r0[k] in (0, h - 1) or c0[k] == 0 or c1[k] == w:
            edge[p] = True
    return lab, edge


FLOOR_JOIN = 1.0        # ft: rooms of one area whose floors are this close are one floor of it
DOOR_PROBE = 2.5        # ft each way from a door's location point, across its wall, within which its sides are found
DOOR_REACH = 0.5        # ft past the face of the door's wall within which the area's floor makes that side the floor
ROOM_IN = 1.0           # ft2: an enclosed space that takes in more than this of a room element is that room


def _doors():
    """The doors and openings of the architectural model that have a location point (curtain-wall doors, the
    storefronts, have none: they open to the street): mark, plan point, elevation and the unit vector across the wall
    (a door's rotation in the model is the direction of its host wall)."""
    out = []
    for d in _A.get("doors", []):
        loc = d.get("loc") or {}
        if not loc.get("pt"):
            continue
        r = loc.get("rot") or 0.0
        out.append(dict(mark=(d["params"].get("Mark") or [""])[0] or "", x=loc["pt"][0], y=loc["pt"][1],
                        z=loc["pt"][2], n=(-math.sin(r), math.cos(r))))
    return out


DOORS = _doors()


def _standing(z):
    """Rooms of the model standing on a floor at elevation z: their floor within FLOOR_JOIN of it, or rising through it
    (the stairs and elevator shafts, the two-story rooms)."""
    return [n for n, r in ROOMS.items() if room_floor(n) - FLOOR_JOIN <= z < room_floor(n) + r["height"]]


def pockets(f, gx, gy, base, any_wall):
    """The rooms of the area on floor f (space_floors) that have no room element in the model (module docstring), on
    the raster: (cells, [(marks of the doors into it, ft2)]). A part of the raster that is neither the area's floor nor
    a wall is one of them when a door of the floor leads into it from the area's floor (or from another of them) and
    every door into it opens to the area: it does not reach the border of the raster, takes in no room element of the
    model, and has no door or opening to anything else. A door's two sides are what lies past its wall across it (the
    area's floor within DOOR_REACH of the wall face, else the part of the raster there)."""
    lab, edge = _label(~base & ~any_wall)
    h, w = base.shape

    def cell(x, y):
        i, j = int(round((y - gy[0]) / CELL)), int(round((x - gx[0]) / CELL))
        return (i, j) if 0 <= i < h and 0 <= j < w else None

    def side(d, ux, uy):
        """What lies past the door's wall on the side (ux, uy): "floor", the part k of the raster, or None (the
        border of the raster, or a wall all the way)."""
        n = int(round(DOOR_PROBE / CELL))
        for k in range(n + 1):
            c = cell(d["x"] + ux * k * CELL, d["y"] + uy * k * CELL)
            if c is None:
                return None
            if any_wall[c]:
                continue
            for kk in range(k, min(n, k + int(round(DOOR_REACH / CELL))) + 1):
                cc = cell(d["x"] + ux * kk * CELL, d["y"] + uy * kk * CELL)
                if cc is None or any_wall[cc]:
                    break
                if base[cc]:
                    return "floor"
            return int(lab[c]) or None
        return None

    links, marks = {}, {}
    for d in DOORS:
        if abs(d["z"] - f["z"]) > FLOOR_JOIN or cell(d["x"], d["y"]) is None:
            continue
        a, b = side(d, *d["n"]), side(d, -d["n"][0], -d["n"][1])
        for p, q in ((a, b), (b, a)):
            if isinstance(p, int) and p != q:
                links.setdefault(p, set()).add(q)
                marks.setdefault(p, []).append(d["mark"])
    if not links:
        return np.zeros_like(base), []
    bad = {k for k, q in links.items() if edge[k] or None in q}
    other = np.zeros_like(base)
    for n in _standing(f["z"]):
        lps = _loops(ROOMS[n]["loops"])
        if n in f["rooms"] or not lps:
            continue
        xs, ys = [p[0] for lp in lps for p in lp], [p[1] for lp in lps for p in lp]
        if max(xs) < gx[0] or min(xs) > gx[-1] or max(ys) < gy[0] or min(ys) > gy[-1]:
            continue
        other |= _pip_grid(gx, gy, lps)
    bad |= {k for k in links if np.count_nonzero(other[lab == k]) * CELL * CELL > ROOM_IN}
    while True:            # a space that opens into one that is not the area's is not the area's either
        more = {k for k, q in links.items() if k not in bad and any(p in bad for p in q if isinstance(p, int))}
        if not more:
            break
        bad |= more
    good = set()
    while True:            # reached from the area's floor, through its doors
        more = {k for k, q in links.items() if k not in bad and k not in good and
                ("floor" in q or any(p in good for p in q if isinstance(p, int)))}
        if not more:
            break
        good |= more
    if not good:
        return np.zeros_like(base), []
    return np.isin(lab, sorted(good)), [(sorted(set(marks[k])), round(np.count_nonzero(lab == k) * CELL * CELL, 1))
                                        for k in sorted(good)]


def outside_region(num, floor=None, clip=True, added=None):
    """(x cells, y cells, region, floor inside the walls) of the loft of unit num (or of the floor given: loops,
    elevation z) on the CELL raster: the region the outside dimensions take in (module docstring). clip: only the part
    of the floor inside the unit's room outline (a loft floor); else the floor's loops alone (the unit's own story), or
    for the floor of an area of rooms (space_floors: rooms, groups) the union of its rooms with the rooms of the area
    that have no room element (pockets; added, a list, gets each of them). Each wall is worked over a window of the
    raster round it that holds every cell it can take (its band, run on JOIN and the width of the widest wall past its
    ends for a corner), so the cells are those of the whole raster in less time."""
    f = floor or loft_floor(num)
    lps = f["loops"]
    xs, ys = [p[0] for lp in lps for p in lp], [p[1] for lp in lps for p in lp]
    gx = np.arange(min(xs) - 2.0 + CELL / 2, max(xs) + 2.0, CELL)
    gy = np.arange(min(ys) - 2.0 + CELL / 2, max(ys) + 2.0, CELL)
    shape = (len(gy), len(gx))
    if f.get("groups"):
        # each room on its own, then together: even-odd over all the loops at once would leave out a room drawn
        # inside another (a stockroom in a sales floor) where both belong to the area
        base = np.zeros(shape, dtype=bool)
        for g in f["groups"]:
            base |= _pip_grid(gx, gy, g)
    else:
        base = _pip_grid(gx, gy, lps)
    if clip:
        base &= _pip_grid(gx, gy, _loops(ROOMS[num]["loops"]))

    def ij(qx, qy):
        return (np.clip(np.round((qy - gy[0]) / CELL).astype(int), 0, len(gy) - 1),
                np.clip(np.round((qx - gx[0]) / CELL).astype(int), 0, len(gx) - 1))

    walls = _walls(f["z"], (gx[0], gy[0], gx[-1], gy[-1]))
    ext = JOIN + 2.0 * max([w["hw"] for w in walls] + [0.0]) / 0.9 + 4 * CELL

    def window(w):
        """Rows and columns of the raster round wall w: its band, run on ext past both ends, one cell wider."""
        nx, ny = -w["u"][1], w["u"][0]
        cx = [w["a"][0] + w["u"][0] * s + nx * t for s in (w["lo"] - ext, w["hi"] + ext)
              for t in (-w["hw"] - CELL, w["hw"] + CELL)]
        cy = [w["a"][1] + w["u"][1] * s + ny * t for s in (w["lo"] - ext, w["hi"] + ext)
              for t in (-w["hw"] - CELL, w["hw"] + CELL)]
        r0, r1 = np.searchsorted(gy, min(cy) - CELL, "left"), np.searchsorted(gy, max(cy) + CELL, "right")
        c0, c1 = np.searchsorted(gx, min(cx) - CELL, "left"), np.searchsorted(gx, max(cx) + CELL, "right")
        return slice(r0, r1), slice(c0, c1)

    def st(w, win):
        """(s along, t across) wall w over the window win of the raster."""
        X, Y = gx[win[1]][None, :], gy[win[0]][:, None]
        return ((X - w["a"][0]) * w["u"][0] + (Y - w["a"][1]) * w["u"][1],
                -(X - w["a"][0]) * w["u"][1] + (Y - w["a"][1]) * w["u"][0])

    bands = []
    for w in walls:
        win = window(w)
        s, t = st(w, win)
        bands.append((win, s, t, (s >= w["lo"]) & (s <= w["hi"]) & (np.abs(t) <= w["hw"])))
    any_wall = np.zeros(shape, dtype=bool)
    for win, _, _, b in bands:
        any_wall[win] |= b
    if f.get("groups"):
        cells, found = pockets(f, gx, gy, base, any_wall)
        base |= cells
        if added is not None:
            added += [dict(z=f["z"], doors=m, ft2=a) for m, a in found]
    region = base.copy()
    enclosing = []
    steps = int(round(PROBE / CELL))
    for w, (win, s, t, b) in zip(walls, bands):
        # a cell of the wall's band counts where the loft floor lies behind its face along the normal, PROBE ft or less
        # away, with no other wall between; so do the cells between the face and the floor (a column pilaster in the
        # wall line)
        if not b.any():
            continue
        sb = s[b]
        fx, fy = w["a"][0] + w["u"][0] * sb, w["a"][1] + w["u"][1] * sb
        nx, ny = -w["u"][1], w["u"][0]
        hit = np.zeros(sb.shape, dtype=bool)
        outside = ~base[win][b]     # a wall standing on the loft floor (an inner partition) encloses nothing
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
            m = np.zeros(b.shape, dtype=bool)
            m[b] = hit
            region[win] |= m
            enclosing.append((w, win, s, t))
    # two enclosing walls that meet (their lines cross square within JOIN of both walls): each runs on to the outside
    # face of the other, through the corner (a gap at a column, or a wall drawn short of the corner)
    for i, (wa, wina, sa, ta) in enumerate(enclosing):
        for wb, winb, sb_, tb in enclosing[i + 1:]:
            cr = wa["u"][0] * wb["u"][1] - wa["u"][1] * wb["u"][0]
            if abs(cr) < 0.9:
                continue
            dx, dy = wb["a"][0] - wa["a"][0], wb["a"][1] - wa["a"][1]
            ka = (dx * wb["u"][1] - dy * wb["u"][0]) / cr
            kb = (dx * wa["u"][1] - dy * wa["u"][0]) / cr
            if not (wa["lo"] - JOIN <= ka <= wa["hi"] + JOIN and wb["lo"] - JOIN <= kb <= wb["hi"] + JOIN):
                continue
            for w, win, s, t, k, other in ((wa, wina, sa, ta, ka, wb), (wb, winb, sb_, tb, kb, wa)):
                region[win] |= (np.abs(t) <= w["hw"]) & (s >= min(w["lo"], k - other["hw"])) & \
                               (s <= max(w["hi"], k + other["hw"])) & ((s < w["lo"]) | (s > w["hi"]))
            # the corner block, where the two bands cross: inside both windows
            win = (slice(max(wina[0].start, winb[0].start), min(wina[0].stop, winb[0].stop)),
                   slice(max(wina[1].start, winb[1].start), min(wina[1].stop, winb[1].stop)))
            if win[0].start < win[0].stop and win[1].start < win[1].stop:
                ta_, tb_ = st(wa, win)[1], st(wb, win)[1]
                region[win] |= (np.abs(ta_) <= wa["hw"]) & (np.abs(tb_) <= wb["hw"])
    return gx, gy, region, base


def floor_area(f):
    """Area of a floor's outline as drawn (even-odd over its loops), ft2."""
    a = 0.0
    for lp in f["loops"]:
        s = sum(lp[i][0] * lp[(i + 1) % len(lp)][1] - lp[(i + 1) % len(lp)][0] * lp[i][1] for i in range(len(lp)))
        a += abs(s) / 2
    return a


def unit_floor(num):
    """The floor of unit num's own story: the outer loop of its room outline (the largest), at the room's floor."""
    lps = _loops(ROOMS[num]["loops"])
    return dict(loops=[max(lps, key=lambda lp: abs(floor_area(dict(loops=[lp]))))], z=room_floor(num))


def unit_area(num):
    """Floor area of unit num's own story from the outside dimensions (module docstring), ft2."""
    return round(outside_area(num, unit_floor(num), clip=False), 1)


def space_floors(nums):
    """The floors of the area made of rooms nums: [dict(rooms, loops, groups, z)], one for each floor level of its rooms
    (the rooms whose floors are within FLOOR_JOIN of each other share one), with the outer loop of each room's outline
    (groups: the loops of each room on its own, for the union)."""
    out = []
    for n in nums:
        z = room_floor(n)
        f = next((f for f in out if abs(f["z"] - z) <= FLOOR_JOIN), None)
        if f is None:
            f = dict(rooms=[], loops=[], groups=[], z=z)
            out.append(f)
        f["rooms"].append(n)
        f["loops"] += unit_floor(n)["loops"]
        f["groups"].append(unit_floor(n)["loops"])
    return out


def space_area(nums, added=None):
    """Floor area of the area made of rooms nums (a tenant space, the garage) from its outside dimensions, the way the
    dwelling units are measured (module docstring), ft2: each floor of it on its own (space_floors), its rooms on that
    floor taken together (their union) with its rooms that have no room element (pockets; added, a list, gets each of
    them: z, doors, ft2), so a wall between two of them counts once (cafe 101 and kitchen 102), out to the outside
    faces of the walls that enclose it, and a demising wall to its far face, as a party wall; along an open side (the
    guard of mezzanine 200) the floor ends at its edge."""
    return round(sum(outside_area(None, f, clip=False, added=added) for f in space_floors(nums)), 1)


SHOW_TOL = 1.0          # ft: a curtain wall with both ends this close to a room outline is on the edge of that room


def _to_loop(x, y, lp):
    """Distance from (x, y) to the outline lp, ft."""
    d = math.inf
    for i in range(len(lp)):
        (ax, ay), (bx, by) = lp[i], lp[(i + 1) % len(lp)]
        dx, dy = bx - ax, by - ay
        ll = dx * dx + dy * dy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / ll))
        d = min(d, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return d


def show_windows(nums):
    """The storefront glazing of the area made of rooms nums (NEC 220.43(A), 210.62): each straight curtain wall of
    export_glazing.json with glazed panels that stands in the story over a floor of the area (STAND of its STORY) with
    both ends within SHOW_TOL of the outline of one of its rooms (the storefronts, and the sides and back of a recessed
    entry). Its length along the base is the wall's length less the spans of its door, threshold and empty panels
    (the doors and the open bay of a recessed entry). [dict(id, length, base)], ft."""
    out = []
    for cw in _G.get("curtain_walls", []):
        bb, pts = cw.get("bbox"), cw.get("pts")
        if not bb or not pts or cw.get("curve") != "Line":
            continue
        (ax, ay), (bx, by) = pts[0][:2], pts[-1][:2]
        ln = math.hypot(bx - ax, by - ay)
        if ln < 0.1 or not any(p["type"] == "Glazed" and p.get("bbox") for p in cw["panels"]):
            continue
        on = [n for n in nums if min(bb[1][2], room_floor(n) + STORY) - max(bb[0][2], room_floor(n)) >= STAND
              and max(_to_loop(ax, ay, unit_floor(n)["loops"][0]), _to_loop(bx, by, unit_floor(n)["loops"][0]))
              <= SHOW_TOL]
        if not on:
            continue
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        spans = []
        for p in cw["panels"]:
            if not p.get("bbox") or not (p["category"] == "Doors" or p["type"] in ("Threshold", "Empty")):
                continue
            (x0, y0, _), (x1, y1, _) = p["bbox"]
            ss = [(x - ax) * ux + (y - ay) * uy for x in (x0, x1) for y in (y0, y1)]
            spans.append((max(0.0, min(ss)), min(ln, max(ss))))
        shut, end = 0.0, 0.0
        for s0, s1 in sorted(spans):             # the union of the open spans
            s0 = max(s0, end)
            if s1 > s0:
                shut += s1 - s0
                end = s1
        out.append(dict(id=cw["id"], length=round(ln, 2), base=round(ln - shut, 2)))
    return out


FLOORS = {n: loft_floor(n) for n in two_story_units()}
_REGIONS = {n: outside_region(n, f) for n, f in FLOORS.items()}
AREAS = {n: round(float(r[2].sum()) * CELL * CELL, 1) for n, r in _REGIONS.items()}       # outside dimensions
INSIDE = {n: round(float(r[3].sum()) * CELL * CELL, 1) for n, r in _REGIONS.items()}      # inside the walls

# ---------------------------------------------------------------------------------- the loft drawn: unit 405 (E-104.3)
# What the export does not give is read off the plans of set r6 and the model data named.
# The stair: the export has no stairs, so it is read off the enlarged plan of the story below (E-104.2): a straight
# run x0 to x1 by y0 to y1, 3'-3 1/2" wide along the south face of the bathroom and kitchen core, rising from its foot
# (the end named) on the living room floor (L4) to the landing of the loft floor at the other end, in `risers` equal
# risers (the 19 nosing lines of E-104.2, 11 in apart: 18 treads, 6.95 in risers over the 11 ft to the loft floor).
STAIRS = {"405": dict(x0=-16.68, x1=-0.17, y0=-16.43, y1=-13.14, foot="W", risers=19)}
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


def treads(num):
    """[(x0, y0, x1, y1, z)] of the treads of unit num's loft stair from the foot up: plan box and height of the tread
    above the unit's floor, the risers equal from that floor to the loft floor (the last riser steps onto the
    landing)."""
    s = STAIRS[num]
    n = s["risers"]
    rise = FLOORS[num]["z"] - room_floor(num)
    along_x = s["foot"] in ("W", "E")
    lo, hi = (s["x0"], s["x1"]) if along_x else (s["y0"], s["y1"])
    run = (hi - lo) / (n - 1)
    out = []
    for k in range(1, n):
        a = lo + (k - 1) * run if s["foot"] in ("W", "S") else hi - k * run
        box = (a, s["y0"], a + run, s["y1"]) if along_x else (s["x0"], a, s["x1"], a + run)
        out.append((*box, k * rise / n))
    return out


def foot_of(num):
    """Plan point at the foot of unit num's loft stair: the middle of its first riser."""
    s = STAIRS[num]
    return ({"W": s["x0"], "E": s["x1"]}.get(s["foot"], (s["x0"] + s["x1"]) / 2),
            {"S": s["y0"], "N": s["y1"]}.get(s["foot"], (s["y0"] + s["y1"]) / 2))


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


BEAM_CLEAR = 0.75       # ft from the line of a beam under the loft floor to a floor box in it, at least (9 in: the
#                         flange of the W14X30 is 6 3/4 in wide, the deck box about 4 in square)
BEAM_BAND = 3.0         # ft: the framing of the loft floor is that of the structural model within this of its top


def beams(num):
    """Plan lines [((x0, y0), (x1, y1))] of the framing under the loft floor of unit num: the members of the structural
    model (export_Structural.json framing) whose line lies within BEAM_BAND of the top of the floor (the model keeps
    the L5 beams over the unit at el. 45.0 ft, 1.83 ft over the loft floor of 405 at 43.17 ft) and whose plan box
    meets the floor's."""
    f = FLOORS[num]
    xs, ys = [p[0] for lp in f["loops"] for p in lp], [p[1] for lp in f["loops"] for p in lp]
    out = []
    for m in _S.get("framing", []):
        loc = m.get("loc") or {}
        a, b = loc.get("p0"), loc.get("p1")
        if not a or not b or max(abs(a[2] - f["z"]), abs(b[2] - f["z"])) > BEAM_BAND:
            continue
        if max(a[0], b[0]) < min(xs) or min(a[0], b[0]) > max(xs) or max(a[1], b[1]) < min(ys) or \
                min(a[1], b[1]) > max(ys):
            continue
        out.append(((a[0], a[1]), (b[0], b[1])))
    return out


def seg_dist(x, y, a, b):
    """Plan distance from (x, y) to the segment a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln2 = dx * dx + dy * dy
    t = 0.0 if ln2 < 1e-12 else min(1.0, max(0.0, ((x - a[0]) * dx + (y - a[1]) * dy) / ln2))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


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
              f"{floor_area(f):.1f} ft2 as drawn, {INSIDE[n]:.1f} ft2 over the unit inside its walls, {AREAS[n]:.1f} "
              f"ft2 from the outside dimensions (220.11); the unit's own story {ROOMS[n]['area']:.1f} ft2 (room), "
              f"{unit_area(n):.1f} ft2 from the outside dimensions")
    for n, s in STAIRS.items():
        t = treads(n)
        print(f"unit {n}: loft stair, {s['risers']} risers of {t[0][4] * 12:.2f} in, {len(t)} treads of "
              f"{(abs(t[0][2] - t[0][0]) if s['foot'] in 'WE' else abs(t[0][3] - t[0][1])) * 12:.2f} in")
