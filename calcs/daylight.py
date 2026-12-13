"""Sidelit daylight zones and daylight-responsive controls (2025 NYCECC C405.2.4) -> lighting.json "daylight".

lighting.py calls analyse() with its space layouts. For every lighting space next to vertical fenestration the
result gives the zones, the luminaires and watts in each, whether daylight-responsive control is required, the
control channels and their photosensors, and the zone lines and label regions that sheetset.py draws on the plans.

Fenestration (data/export_glazing.json, data/export_Architectural.json): the windows of the linked architecture (the
schematic opening cuts are the facade model's windows; louvers, and the cuts that hold them, are not glazing), the
glazed panels and doors of its curtain walls (opaque, solar and empty panels are not fenestration) and the glazed
exterior doors that are not curtain-wall doors (full-lite storefront doors, the revolving door). A unit belongs to a
space when it overlaps the space in height, the space is within 3 ft on one side of it and the other side is
outdoors: no other room, or one of the outdoor rooms (lighting.py DAYLIGHT_OUTDOOR: the pocket park, the covered
dining, the green roofs, the patio and the bandstand).

Zones (C405.2.4.2), for each unit, with H the height from the floor to the top of the unit, capped at the top of the
space. The floor is the room's own base (its level plus its Base Offset: mezzanine 200 stands on M1, 2'-7" below its
level L2), except where FLOOR gives the floor at the glazing. The primary sidelit zone runs from the wall face H
into the space and 0.5 H past each edge of the unit (item 1); the secondary zone runs on from H to 2 H with the same
width (item 3). Both stop at the nearest full-height wall: a point counts only if the straight line from it to the
unit stays inside the room outline (room boundaries run on the wall faces; columns and holes under 3 ft across do
not stop the zone). A unit counts when its fenestration, taken together with the units whose primary zones touch its
own, is at least 24 ft2 (item 4), and when its projection factor (Equation 4-4, C402.5.3) from the exterior soffits
of the model is 1.0 or less facing within 45 degrees of north, 1.5 or less otherwise (item 7). The bottom of the
glazing for B is the lowest glazing of the window, door or curtain wall the unit is part of. Taken as given: no
building or landform near enough to block the daylight (item 5: the windows face the streets and the pocket park),
visible transmittance 0.20 or more (item 6, Section 26 51 00 item 2.8), and plan north as true north. Zones of
different units are merged; a point in a primary zone of any unit is primary.

A luminaire is in a zone when any part of its body (as b2_families.py draws it and place.py turns it) is in the
zone, the primary zone first; the code does not say whether a luminaire partly inside counts, so it does, for the
thresholds as well. General lighting only: display track heads and exit signs are not general lighting (C405.1).
Daylight-responsive control is required where the general lighting in the primary sidelit zones is over 75 W or in
all sidelit zones over 150 W (C405.2.4 items 1, 2), except for sidelit zones on the first floor above grade in Group
A-2 and Group M occupancies (exception 2): the street-level spaces on the L1 levels (FIRST_FLOOR). Mezzanine 200 has
its own floor on M1, 11'-5" above the floor of cafe 101 that it overlooks, and a larger floor area than the cafe, so
it is taken as a floor of its own, not part of the first floor: exception 2 is not applied to it (the conservative
reading). Channels (C405.2.4.1): primary separate from secondary (item 2) and each cardinal facade separate (item
8), except that up to 100 W of a zone may go with the zone of another orientation (item 8 exceptions 1 and 2). One
ceiling photosensor per channel, in the zone it serves, clear of the luminaires, the occupancy sensors and the
walls, nearest the middle of the channel's luminaires, mounted as the occupancy sensors are, on the ceiling of its
space (ps_mount, overhead.on_ceiling): a ceiling of the model over it (the north part of lobby 106 is under the
ceiling below the L2 corridor); else, in a space open to the structure, the underside of the deck or slab over it,
between the beams and joists, and clear of the linked ducts and pipes.
"""
import json
import math
import os
from collections import defaultdict, deque

import numpy as np

import illum

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLAZING = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))
CELL = 0.25                 # ft: raster cell of the zones (areas to 1/16 ft2 a cell)
REACH = 3.0                 # ft: a unit belongs to a room within this distance of it
MIN_HOLE = 3.0              # ft: holes in a room outline smaller than this (columns) do not stop a zone
MIN_AREA = 24.0             # ft2: item 4
PF_MAX = {"N": 1.0, "other": 1.5}   # item 7
PRIMARY_W, SIDELIT_W = 75.0, 150.0  # C405.2.4 items 1 and 2
MIXED_W = 100.0             # C405.2.4.1 item 8 exceptions 1 and 2
# exception 2: sidelit zones on the first floor above grade in Group A-2 and Group M occupancies
FIRST_FLOOR = ("L1 - Block 35", "L1 - Block 37", "L1 - Block 43")
# the floor at the glazing where it is not the room's base (level + Base Offset), ft: retail 108 steps down about
# 2 ft behind its storefront (the 2 ft walls at y -6.5): the room base (-3'-6") is the floor of the back part, and the
# front part, where the storefront glazing is, has its floor at the storefront door sills (-1'-4", the top of the
# threshold panels; its walls and storefronts start at -1'-8")
FLOOR = {"108": -1.33}
OCCUPANCY = {"101": "A-2", "102": "A-2", "200": "A-2", "105": "M", "108": "M", "109": "M", "301": "B", "401": "B",
             "501": "B", "106": "R-2"}
EXEMPT_GROUPS = ("A-2", "M")
ROUND = {"B": 0.33, "E": 0.17, "H": 0.75, "J": 0.3, "L": 0.58}   # b2_families.py ROUND: round bodies, radius
from photometry import LINEAR  # noqa: E402  linear bodies, turned along the long side (as place.py places them)
FACADE = {"N": "north", "E": "east", "S": "south", "W": "west"}
LINE_TOL = 0.3              # ft: zone lines simplified to this (Douglas-Peucker)
WALL_GAP = 0.35             # ft: zone edges this close to a wall are the wall itself and are not drawn
JOG = (1.5, 0.75)           # ft: a zone line piece shorter than this with both ends this close to walls is the
                            # shadow of a wall jog or niche under a foot deep, not drawn


# ------------------------------------------------------------------------------------------------ geometry helpers
def loops_of(room):
    return [[(p[0], p[1]) for p in lp[:-1]] if lp[0] == lp[-1] else [(p[0], p[1]) for p in lp]
            for lp in room["loops"]]


def inside(X, Y, loops):
    m = np.zeros(np.shape(X), dtype=bool)
    for lp in loops:
        m ^= illum.point_in_poly(X, Y, lp)
    return m


def wall_dist(X, Y, loops):
    return np.min([illum.dist_to_poly(X, Y, lp) for lp in loops], axis=0)


def dedupe(lp):
    out = []
    for p in lp:
        if not out or abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) > 1e-6:
            out.append(p)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1]) <= 1e-6:
        out.pop()
    return out


def fill_pilasters(lp, loops):
    """The outline with its pilasters cut off: a rectangular bump into the room no more than MIN_HOLE wide and deep
    (A-B-C-D with A-B and C-D the sides, A and D on the wall line) is a column against the wall, not a full-height
    wall, so it does not stop a zone. Niches (bumps out of the room) are kept."""
    pts = dedupe(lp)
    i = 0
    while i < len(pts) and len(pts) > 4:
        n = len(pts)
        A, B, C, D = (pts[(i + k) % n] for k in range(4))
        ab, bc, cd = (B[0] - A[0], B[1] - A[1]), (C[0] - B[0], C[1] - B[1]), (D[0] - C[0], D[1] - C[1])
        lab, lbc, lcd = math.hypot(*ab), math.hypot(*bc), math.hypot(*cd)
        if (0 < lab <= MIN_HOLE and 0 < lcd <= MIN_HOLE and 0 < lbc <= MIN_HOLE and abs(lab - lcd) < 0.25
                and (ab[0] * cd[0] + ab[1] * cd[1]) / (lab * lcd) < -0.95
                and abs(ab[0] * bc[0] + ab[1] * bc[1]) / (lab * lbc) < 0.2
                and not inside(np.array([(A[0] + B[0] + C[0] + D[0]) / 4]),
                               np.array([(A[1] + B[1] + C[1] + D[1]) / 4]), loops)[0]):
            drop = {(i + 1) % n, (i + 2) % n}
            pts = [p for k, p in enumerate(pts) if k not in drop]
            i = max(0, i - 3)
            continue
        i += 1
    return pts


def wall_segs(loops):
    """Segments that stop a zone: the outer outline and the holes at least MIN_HOLE across, pilasters cut off."""
    out = []
    for lp in loops:
        xs, ys = [p[0] for p in lp], [p[1] for p in lp]
        if lp is not loops[0] and max(max(xs) - min(xs), max(ys) - min(ys)) < MIN_HOLE:
            continue
        lp = fill_pilasters(lp, loops)
        for i in range(len(lp)):
            (x0, y0), (x1, y1) = lp[i], lp[(i + 1) % len(lp)]
            if abs(x1 - x0) + abs(y1 - y0) > 1e-6:
                out.append((x0, y0, x1, y1))
    return np.array(out, dtype=float).reshape(-1, 4)


def visible(BX, BY, PX, PY, segs, chunk=4000):
    """True where the segment B-P crosses none of the wall segments (proper crossings)."""
    ok = np.ones(len(PX), dtype=bool)
    if not len(segs):
        return ok
    qx0, qy0, qx1, qy1 = (segs[None, :, k] for k in range(4))
    for i in range(0, len(PX), chunk):
        bx, by = BX[i:i + chunk, None], BY[i:i + chunk, None]
        px, py = PX[i:i + chunk, None], PY[i:i + chunk, None]
        d1 = (px - bx) * (qy0 - by) - (py - by) * (qx0 - bx)
        d2 = (px - bx) * (qy1 - by) - (py - by) * (qx1 - bx)
        d3 = (qx1 - qx0) * (by - qy0) - (qy1 - qy0) * (bx - qx0)
        d4 = (qx1 - qx0) * (py - qy0) - (qy1 - qy0) * (px - qx0)
        ok[i:i + chunk] = ~((d1 * d2 < 0) & (d3 * d4 < 0)).any(axis=1)
    return ok


def cardinal(nx, ny):
    """N, E, S or W for an outward normal (plan north = +y = true north); within 45 degrees of north is N."""
    az = math.degrees(math.atan2(nx, ny))
    if -45.0 <= az <= 45.0:
        return "N"
    if 45.0 < az < 135.0:
        return "E"
    if -135.0 < az < -45.0:
        return "W"
    return "S"


def simplify(pts, tol):
    """Douglas-Peucker on an open polyline of (x, y)."""
    if len(pts) < 3:
        return list(pts)
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy)
    best, k = -1.0, 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        d = abs(dy * (px - x0) - dx * (py - y0)) / n if n > 1e-9 else math.hypot(px - x0, py - y0)
        if d > best:
            best, k = d, i
    if best <= tol:
        return [pts[0], pts[-1]]
    return simplify(pts[:k + 1], tol)[:-1] + simplify(pts[k:], tol)


def chains(edges):
    """Join unit grid edges (pairs of integer vertices) into polylines: open chains between vertices that are not
    simple joints, then closed loops (first vertex repeated at the end)."""
    adj = defaultdict(list)
    for p, q in edges:
        adj[p].append(q)
        adj[q].append(p)
    used = set()
    out = []

    def walk(start, nxt):
        line = [start, nxt]
        used.add(frozenset((start, nxt)))
        prev, cur = start, nxt
        while len(adj[cur]) == 2:
            a, b = adj[cur]
            nx_ = b if a == prev else a
            e = frozenset((cur, nx_))
            if e in used:
                break
            used.add(e)
            line.append(nx_)
            prev, cur = cur, nx_
        return line

    for v in sorted(adj):
        if len(adj[v]) != 2:
            for q in adj[v]:
                if frozenset((v, q)) not in used:
                    out.append(walk(v, q))
    for v in sorted(adj):
        for q in adj[v]:
            if frozenset((v, q)) not in used:
                out.append(walk(v, q))
    return out


# ------------------------------------------------------------------------------------------------ fenestration
def fenestration(arch, level_elev):
    """Glazed units: dict(id, asm, kind, a, b, z0, z1, area)."""
    lv = {x["name"]: x["elevation"] for x in GLAZING["levels"]}
    louvers = [w for w in GLAZING["windows"] if "Louver" in w["family"]]
    out = []
    for w in GLAZING["windows"]:
        if "Louver" in w["family"]:
            continue
        bb = w.get("bbox")
        if "Opening Cut" in w["family"] and bb and any(
                bb[0][0] - 2.0 <= lw["pt"][0] <= bb[1][0] + 2.0 and bb[0][1] - 2.0 <= lw["pt"][1] <= bb[1][1] + 2.0
                and bb[0][2] - 0.2 <= lw["pt"][2] <= bb[1][2] + 0.2 for lw in louvers):
            continue                     # the opening of a louver (set in the facade, up to 2 ft out of the cut)
        z0, z1 = lv[w["level"]] + w["sill"], lv[w["level"]] + w["head"]
        px, py = w["pt"][0], w["pt"][1]
        hx, hy = w["hand"][0], w["hand"][1]
        h = w["width"] / 2
        out.append(dict(id=w["id"], asm=w["id"], kind="window", a=(px - hx * h, py - hy * h), b=(px + hx * h, py + hy * h),
                        z0=z0, z1=z1, area=w["width"] * (z1 - z0)))
    for cw in GLAZING["curtain_walls"]:
        (x0, y0, _), (x1, y1, _) = cw["pts"][0], cw["pts"][-1]
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 0.1 or cw.get("curve") != "Line":
            continue
        ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
        for p in cw["panels"]:
            glazed = (p["family"], p["type"]) == ("System Panel", "Glazed") or p["category"] == "Doors"
            if not glazed or not p.get("bbox"):
                continue
            (bx0, by0, bz0), (bx1, by1, bz1) = p["bbox"]
            ss = [(cx - x0) * ux + (cy - y0) * uy for cx in (bx0, bx1) for cy in (by0, by1)]
            s0, s1 = max(0.0, min(ss)), min(ln, max(ss))
            if s1 - s0 < 0.05:
                continue
            out.append(dict(id=p["id"], asm=cw["id"], kind="door" if p["category"] == "Doors" else "storefront",
                            a=(x0 + ux * s0, y0 + uy * s0), b=(x0 + ux * s1, y0 + uy * s1), z0=bz0, z1=bz1,
                            area=(s1 - s0) * (bz1 - bz0)))
    for d in arch["doors"]:
        glazed = "Full Glass" in d["family"] or "Full_Lite" in d["family"]
        loc = d.get("loc") or {}
        if not glazed or "Curtain-Wall" in d["family"] or not loc.get("pt"):
            continue
        try:
            wi, hi = [float(x.strip().strip('"')) for x in d["type"].split(" ")[0:3:2]]
        except ValueError:
            continue
        w, h = wi / 12.0, hi / 12.0
        ux, uy = math.cos(loc["rot"]), math.sin(loc["rot"])
        px, py, pz = loc["pt"]
        out.append(dict(id=d["id"], asm=d["id"], kind="door", a=(px - ux * w / 2, py - uy * w / 2),
                        b=(px + ux * w / 2, py + uy * w / 2), z0=pz, z1=pz + h, area=w * h))
    return out


def soffits(arch):
    """Exterior soffits of the model (the undersides of the floors that overhang the facades): plan box and
    underside elevation."""
    out = []
    for c in arch["ceilings"]:
        bb = c.get("bbox")
        if bb and "Exterior" in c["type"]:
            out.append(((bb[0][0], bb[0][1]), (bb[1][0], bb[1][1]), bb[0][2]))
    return out


def projection_factor(u, z_bottom, sofs):
    """Equation 4-4: A, from the glazing to the farthest continuous extremity of the overhang over the unit (soffit
    pieces joined where they are within 3 ft of each other), over B, from the bottom of the glazing to the underside
    of the overhang. 0 when nothing overhangs the unit."""
    (ax, ay), (bx, by) = u["a"], u["b"]
    w = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / w, (by - ay) / w
    ox, oy = -u["n_in"][0], -u["n_in"][1]
    pieces = []
    for (x0, y0), (x1, y1), zs in sofs:
        if zs < u["z1"] - 0.5:
            continue                    # below the head of the unit: not an overhang of it
        cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        out = [(cx - ax) * ox + (cy - ay) * oy for cx, cy in cs]
        along = [(cx - ax) * ux + (cy - ay) * uy for cx, cy in cs]
        if max(out) <= 0.1 or max(along) <= 0.0 or min(along) >= w:
            continue
        pieces.append((min(out), max(out), zs))
    reach, zmin = None, None
    for lo, hi, zs in sorted(pieces):
        if lo > (reach if reach is not None else 0.0) + 3.0:
            break
        reach = hi if reach is None else max(reach, hi)
        zmin = zs if zmin is None else min(zmin, zs)
    if reach is None or zmin - z_bottom <= 0.1:
        return 0.0
    return reach / (zmin - z_bottom)


# ------------------------------------------------------------------------------------------------ the room grid
class Grid:
    def __init__(self, loops):
        xs = [p[0] for lp in loops for p in lp]
        ys = [p[1] for lp in loops for p in lp]
        self.x0 = math.floor(min(xs) / CELL) * CELL - CELL
        self.y0 = math.floor(min(ys) / CELL) * CELL - CELL
        self.nx = int(math.ceil((max(xs) - self.x0) / CELL)) + 1
        self.ny = int(math.ceil((max(ys) - self.y0) / CELL)) + 1
        gx = self.x0 + (np.arange(self.nx) + 0.5) * CELL
        gy = self.y0 + (np.arange(self.ny) + 0.5) * CELL
        self.X, self.Y = np.meshgrid(gx, gy)
        self.room = inside(self.X.ravel(), self.Y.ravel(), loops).reshape(self.X.shape)

    def cells(self, x, y):
        """(iy, ix) index arrays of the points, and which of them are on the grid."""
        ix = np.floor((np.asarray(x) - self.x0) / CELL).astype(int)
        iy = np.floor((np.asarray(y) - self.y0) / CELL).astype(int)
        ok = (ix >= 0) & (ix < self.nx) & (iy >= 0) & (iy < self.ny)
        return iy.clip(0, self.ny - 1), ix.clip(0, self.nx - 1), ok

    def vertex(self, i, j):
        return round(float(self.x0 + int(i) * CELL), 3), round(float(self.y0 + int(j) * CELL), 3)


def dilate(m):
    o = m.copy()
    o[1:, :] |= m[:-1, :]
    o[:-1, :] |= m[1:, :]
    o[:, 1:] |= m[:, :-1]
    o[:, :-1] |= m[:, 1:]
    return o


def erode(m, n=1):
    for _ in range(n):
        o = m.copy()
        o[1:, :] &= m[:-1, :]
        o[:-1, :] &= m[1:, :]
        o[:, 1:] &= m[:, :-1]
        o[:, :-1] &= m[:, 1:]
        o[0, :] = o[-1, :] = False
        o[:, 0] = o[:, -1] = False
        m = o
    return m


def shift(m, dj, di):
    """m moved by dj rows and di columns, the cells moved in from outside False."""
    o = np.zeros_like(m)
    ny, nx = m.shape
    o[max(dj, 0):ny + min(dj, 0), max(di, 0):nx + min(di, 0)] = m[max(-dj, 0):ny - max(dj, 0),
                                                                   max(-di, 0):nx - max(di, 0)]
    return o


def near(m, r):
    """Cells within r ft of a cell of m (m grown by a disk of radius r)."""
    n = int(math.ceil(r / CELL))
    out = m.copy()
    for dj in range(-n, n + 1):
        for di in range(-n, n + 1):
            if (dj or di) and (dj * dj + di * di) * CELL * CELL <= r * r + 1e-9:
                out |= shift(m, dj, di)
    return out


def components(mask):
    """4-connected components of a boolean grid: list of (iy array, ix array)."""
    seen = np.zeros_like(mask)
    out = []
    ny, nx = mask.shape
    for j0, i0 in zip(*np.nonzero(mask)):
        if seen[j0, i0]:
            continue
        q = deque([(j0, i0)])
        seen[j0, i0] = True
        js, is_ = [], []
        while q:
            j, i = q.popleft()
            js.append(j)
            is_.append(i)
            for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a, b = j + dj, i + di
                if 0 <= a < ny and 0 <= b < nx and mask[a, b] and not seen[a, b]:
                    seen[a, b] = True
                    q.append((a, b))
        out.append((np.array(js), np.array(is_)))
    return out


def edges_of(lab, g, loops=None):
    """Grid edges between cells of different label: [((i, j), (i, j))]. With loops, the edges within WALL_GAP of a
    wall are left out."""
    pad = np.pad(lab, 1)
    dv = pad[1:-1, :-1] != pad[1:-1, 1:]           # (ny, nx + 1): vertical edge at vertex column i, rows j..j+1
    dh = pad[:-1, 1:-1] != pad[1:, 1:-1]           # (ny + 1, nx): horizontal edge at vertex row j, columns i..i+1
    ev = [((i, j), (i, j + 1)) for j, i in zip(*np.nonzero(dv))]
    eh = [((i, j), (i + 1, j)) for j, i in zip(*np.nonzero(dh))]
    edges = ev + eh
    if loops is None or not edges:
        return edges
    mx = np.array([g.x0 + (p[0] + q[0]) / 2 * CELL for p, q in edges])
    my = np.array([g.y0 + (p[1] + q[1]) / 2 * CELL for p, q in edges])
    keep = wall_dist(mx, my, loops) >= WALL_GAP
    return [e for e, k in zip(edges, keep) if k]


def polylines(edges, g, tol, loops=None):
    """The zone lines: chained edges simplified to tol, without the wall-jog pieces (JOG) where loops are given,
    1 ft long or more."""
    out = []
    for ch in chains(edges):
        pts = [g.vertex(*v) for v in ch]
        closed = ch[0] == ch[-1]
        if closed and len(pts) > 3:
            # split the loop at its far point so both halves simplify as open lines
            far = max(range(len(pts)), key=lambda k: math.hypot(pts[k][0] - pts[0][0], pts[k][1] - pts[0][1]))
            sp = simplify(pts[:far + 1], tol)[:-1] + simplify(pts[far:], tol)
        else:
            sp = simplify(pts, tol)
        runs = [sp]
        if loops is not None and len(sp) >= 2:
            wd = wall_dist(np.array([p[0] for p in sp]), np.array([p[1] for p in sp]), loops)
            runs, cur = [], [sp[0]]
            for k in range(1, len(sp)):
                a, b = sp[k - 1], sp[k]
                if math.hypot(b[0] - a[0], b[1] - a[1]) < JOG[0] and wd[k - 1] < JOG[1] and wd[k] < JOG[1]:
                    runs.append(cur)
                    cur = [b]
                else:
                    cur.append(b)
            runs.append(cur)
        for sp in runs:
            if len(sp) >= 2 and sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(sp[:-1], sp[1:])) >= 1.0:
                out.append([[round(float(x), 2), round(float(y), 2)] for x, y in sp])
    return out


# ------------------------------------------------------------------------------------------------ luminaires
def body_samples(tag, x, y, rot, lum, step=0.1):
    """Points over the plan body of a luminaire: b2_families.py draws the box from the SNW Left and SNW Front
    reference planes (x -2, y -1) and the round types as a circle at the insertion point."""
    if tag in ROUND:
        r = ROUND[tag]
        n = max(3, int(math.ceil(2 * r / step)) + 1)
        a = np.linspace(-r, r, n)
        U, V = np.meshgrid(a, a)
        m = U ** 2 + V ** 2 <= r * r + 1e-9
        U, V = U[m], V[m]
    else:
        L, W = lum[tag]["L"], lum[tag]["W"]
        U, V = np.meshgrid(np.linspace(-2.0, -2.0 + L, max(2, int(math.ceil(L / step)) + 1)),
                           np.linspace(-1.0, -1.0 + W, max(2, int(math.ceil(W / step)) + 1)))
        U, V = U.ravel(), V.ravel()
    c, s = math.cos(rot), math.sin(rot)
    return x + U * c - V * s, y + U * s + V * c


def lum_rot(tag, loops):
    """place.py: linear types turn along the long side of the room."""
    if tag not in LINEAR:
        return 0.0
    xs, ys = [p[0] for p in loops[0]], [p[1] for p in loops[0]]
    return math.pi / 2 if max(ys) - min(ys) > max(xs) - min(xs) else 0.0


# ------------------------------------------------------------------------------------------------ one space
def room_units(num, room, rooms, units, level_elev, outdoor):
    """The fenestration units of a space, with their inward normal and distance to the room face."""
    loops = loops_of(room)
    base = (room["params"].get("Base Offset") or [0.0])[0] or 0.0
    z_lo = level_elev[room["level"]] + base
    z_hi = z_lo + (room.get("height") or 10.0)
    floor = FLOOR.get(num, z_lo)              # H is measured from the room's own floor, not from its level
    others = []
    for n, r in rooms.items():
        if n == num or n in outdoor or not r.get("loops"):
            continue
        b = (r["params"].get("Base Offset") or [0.0])[0] or 0.0
        z0 = level_elev.get(r["level"], -1e9) + b
        others.append((z0, z0 + (r.get("height") or 10.0), loops_of(r)))
    out = []
    for u in units:
        if min(u["z1"], z_hi) - max(u["z0"], z_lo) < 0.1:
            continue
        (ax, ay), (bx, by) = u["a"], u["b"]
        ln = math.hypot(bx - ax, by - ay)
        if ln < 0.2:
            continue
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        mx, my = (ax + bx) / 2, (ay + by) / 2
        ds = np.arange(0.1, REACH + 0.01, 0.1)
        side = None
        for d in ds:
            for sgn in (1, -1):
                if inside(np.array([mx - sgn * uy * d]), np.array([my + sgn * ux * d]), loops)[0]:
                    side = (-sgn * uy, sgn * ux, float(d))
                    break
            if side:
                break
        if side is None:
            continue
        nx_, ny_, dface = side
        # the other side must be outdoors: no other room there at the height of the unit
        po = [(mx - nx_ * d, my - ny_ * d) for d in (0.5, 1.0, 1.5, 2.0, 3.0, 4.0)]
        px, py = np.array([p[0] for p in po]), np.array([p[1] for p in po])
        if any(min(u["z1"], z1) - max(u["z0"], z0) > 0.1 and inside(px, py, lps).any() for z0, z1, lps in others):
            continue
        H = min(u["z1"], z_hi) - floor
        if H < 1.0:
            continue
        out.append(dict(u, n_in=(nx_, ny_), d_face=dface, H=H, w=ln, u=(ux, uy),
                        facing=cardinal(-nx_, -ny_)))
    return out, loops, floor


def unit_zones(u, g, loops, segs):
    """Primary and secondary cells of one unit, and the depth of every cell (ft from the room face)."""
    (ax, ay) = u["a"]
    ux, uy = u["u"]
    nx_, ny_ = u["n_in"]
    w, H, d0 = u["w"], u["H"], u["d_face"]
    S = (g.X - ax) * ux + (g.Y - ay) * uy
    T = (g.X - ax) * nx_ + (g.Y - ay) * ny_ - d0
    cand = g.room & (S >= -0.5 * H) & (S <= w + 0.5 * H) & (T > -d0) & (T <= 2.0 * H)
    prim = np.zeros_like(cand)
    sec = np.zeros_like(cand)
    if not cand.any():
        return prim, sec, T
    # points on the inside face of the unit, from which a zone point must be in sight
    ks = np.linspace(0.05 * w, 0.95 * w, max(2, min(41, int(w / 0.25) + 1)))
    dd = np.arange(0.05, REACH + 0.51, 0.05)
    KX = (ax + ux * ks[:, None] + nx_ * dd[None, :]).ravel()
    KY = (ay + uy * ks[:, None] + ny_ * dd[None, :]).ravel()
    ins = inside(KX, KY, loops).reshape(len(ks), len(dd))
    good = ins.any(axis=1)
    if not good.any():
        return prim, sec, T
    first = ins.argmax(axis=1)
    bdd = dd[np.minimum(first + 1, len(dd) - 1)]
    ks_, bx_, by_ = ks[good], (ax + ux * ks + nx_ * bdd)[good], (ay + uy * ks + ny_ * bdd)[good]
    idx = np.flatnonzero(cand.ravel())
    s = S.ravel()[idx]
    k = np.abs(np.clip(s, ks_[0], ks_[-1])[:, None] - ks_[None, :]).argmin(axis=1)
    vis = visible(bx_[k], by_[k], g.X.ravel()[idx], g.Y.ravel()[idx], segs)
    t = T.ravel()[idx]
    pf = prim.ravel()
    sf = sec.ravel()
    pf[idx[vis & (t <= H)]] = True
    sf[idx[vis & (t > H)]] = True
    return pf.reshape(prim.shape), sf.reshape(sec.shape), T


def room_base(r, level_elev):
    """Elevation of a room's floor: its level plus its Base Offset (None for a level not in the list)."""
    lv = level_elev.get(r["level"])
    return None if lv is None else lv + ((r["params"].get("Base Offset") or [0.0])[0] or 0.0)


def ps_mount(num, room, rooms, level_elev, x, y, ok=None):
    """Mounting of a ceiling photosensor at x, y on the ceiling of its space, as the occupancy sensors and the ceiling
    fire alarm devices are (overhead.on_ceiling): on a ceiling of the model over it; else, where the space is open to
    the structure, on the underside of the deck or slab over it, moved clear of the beams and joists and of the linked
    ducts and pipes (to a spot where ok(x, y) holds: in its daylight zone). Returns (offset above its space's level
    ft, what over it sets the height or None, x, y). A ceiling of a higher story counts where nothing lower is over the
    sensor (outdoor=True in overhead: an atrium, as the ceiling of lobby 106's atrium, hosted on L3 about 29 ft over
    the lobby floor, with the L4 deck above it): the sensor is on that ceiling, where it sees the space, not on the
    deck above it. Over a room with a floor or deck of its own story nothing changes: that is lower."""
    import overhead
    from annotate import CONTROL           # plan body of the photosensor, as b2_families.py draws it
    m = overhead.on_ceiling(x, y, CONTROL["Photosensor"], room_base(room, level_elev), overhead.CONTROL_DEPTH, ok=ok,
                            outdoor=True)
    assert not m["mep"], f"photosensor of {num} at ({x}, {y}): within {overhead.MEP_CLEAR * 12:.0f} in of " \
        f"{m['mep']}, and no spot in its zone within {overhead.SHIFT} ft clears it"
    return round(m["z"] - level_elev[room["level"]], 2), (m["what"] or None), m["x"], m["y"]


def analyse_room(s, room, rooms, units, level_elev, outdoor, lum, watts, sofs, os_pts):
    num = s["number"]
    rus, loops, floor = room_units(num, room, rooms, units, level_elev, outdoor)
    if not rus:
        return None
    g = Grid(loops)
    segs = wall_segs(loops)
    # projection factor per unit, B from the lowest glazing of its window, door or curtain wall in this space
    zb = defaultdict(lambda: 1e9)
    for u in rus:
        zb[u["asm"]] = min(zb[u["asm"]], u["z0"])
    for u in rus:
        u["pf"] = projection_factor(u, zb[u["asm"]], sofs)
        u["pf_max"] = PF_MAX["N"] if u["facing"] == "N" else PF_MAX["other"]
        u["prim"], u["sec"], u["T"] = unit_zones(u, g, loops, segs)
    live = [u for u in rus if u["pf"] <= u["pf_max"] and u["prim"].any()]
    # item 4: units whose primary zones touch are one fenestration for the 24 ft2 test
    parent = list(range(len(live)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    grown = [dilate(u["prim"]) for u in live]
    for i in range(len(live)):
        for j in range(i + 1, len(live)):
            if root(i) != root(j) and (grown[i] & live[j]["prim"]).any():
                parent[root(i)] = root(j)
    area = defaultdict(float)
    for i, u in enumerate(live):
        area[root(i)] += u["area"]
    for i, u in enumerate(live):
        u["group_area"] = area[root(i)]
    qual = [u for u in live if u["group_area"] >= MIN_AREA - 1e-6]
    for u in rus:
        u["counts"] = any(u is q for q in qual)
    P = np.zeros_like(g.room)
    S_all = np.zeros_like(g.room)
    tp = np.full(g.room.shape, np.inf)
    ts = np.full(g.room.shape, np.inf)
    op = np.full(g.room.shape, "", dtype=object)
    os_ = np.full(g.room.shape, "", dtype=object)
    for u in qual:
        P |= u["prim"]
        S_all |= u["prim"] | u["sec"]
        m = u["prim"] & (u["T"] < tp)
        tp[m], op[m] = u["T"][m], u["facing"]
        m = u["sec"] & (u["T"] < ts)
        ts[m], os_[m] = u["T"][m], u["facing"]
    SEC = S_all & ~P
    # luminaires: any part of the body in a zone; the primary zone first; the facade of the cells it touches
    tag = s["type"]
    rot = lum_rot(tag, loops)
    lums = []
    bodies = []
    for i, (x, y) in enumerate(s["points"]):
        bx, by = body_samples(tag, x, y, rot, lum)
        bodies.append((bx, by))
        iy, ix, ok = g.cells(bx, by)
        iy, ix = iy[ok], ix[ok]
        zone, fac = None, None
        for kind, mask, ori in (("primary", P, op), ("secondary", SEC, os_)):
            hit = mask[iy, ix]
            if hit.any():
                vals, cnt = np.unique(ori[iy[hit], ix[hit]].astype(str), return_counts=True)
                zone, fac = kind, str(vals[cnt.argmax()])
                break
        lums.append(dict(i=i, zone=zone, facade=fac))
    w = watts[tag]
    pw = sum(w for L_ in lums if L_["zone"] == "primary")
    sw = sum(w for L_ in lums if L_["zone"] == "secondary")
    occ = OCCUPANCY.get(num, "")
    exempt = room["level"] in FIRST_FLOOR and occ in EXEMPT_GROUPS
    over = pw > PRIMARY_W or pw + sw > SIDELIT_W
    required = over and not exempt
    if not S_all.any():
        status = "no zone"
    elif exempt:
        status = "exempt"
    elif required:
        status = "required"
    else:
        status = "not required"
    # channels: primary apart from secondary; each facade apart, up to 100 W of a zone may join another facade
    channels = []
    if required:
        for kind in ("primary", "secondary"):
            by_fac = defaultdict(list)
            for L_ in lums:
                if L_["zone"] == kind:
                    by_fac[L_["facade"]].append(L_["i"])
            if not by_fac:
                continue
            order = sorted(by_fac, key=lambda f: (-len(by_fac[f]), f))
            groups = [[order[0]]]
            spare = MIXED_W
            for f in reversed(order[1:]):
                if len(by_fac[f]) * w <= spare:
                    groups[0].append(f)
                    spare -= len(by_fac[f]) * w
                else:
                    groups.append([f])
            for fs in groups:
                ids = sorted(i for f in fs for i in by_fac[f])
                channels.append(dict(kind=kind, facades=sorted(fs), lums=ids, watts=len(ids) * w,
                                     by_facade={f: len(by_fac[f]) * w for f in sorted(fs)}))
        many = defaultdict(int)
        for c in channels:
            many[c["kind"]] += 1
        for c in channels:
            c["id"] = f"{num}-{c['kind'][0].upper()}" + (
                "-" + "".join(c["facades"]) if many[c["kind"]] > 1 else "")
    # photosensor of each channel: in its cells, clear of the luminaires, sensors and walls, nearest the middle of
    # its luminaires
    sensors, warn = [], []
    if channels:
        Xf, Yf = g.X.ravel(), g.Y.ravel()
        wd = np.full(Xf.shape, np.inf)
        rm = g.room.ravel()
        wd[rm] = wall_dist(Xf[rm], Yf[rm], loops)
        body = np.zeros(g.room.shape, dtype=bool)
        for bx, by in bodies:
            iy, ix, ok = g.cells(bx, by)
            body[iy[ok], ix[ok]] = True
        for c in channels:
            kind_m = P if c["kind"] == "primary" else SEC
            ori = op if c["kind"] == "primary" else os_
            cm = kind_m & np.isin(ori.astype(str), c["facades"])
            mx = float(np.mean([bodies[i][0].mean() for i in c["lums"]]))
            my = float(np.mean([bodies[i][1].mean() for i in c["lums"]]))
            pick = None
            for ero, clear, wall, sep in ((3, 1.0, 1.5, 2.5), (2, 0.8, 1.0, 2.0), (1, 0.6, 0.75, 1.5)):
                ok = (erode(cm, ero) & ~near(body, clear)).ravel() & (wd >= wall)
                cc = np.flatnonzero(ok)
                if not len(cc):
                    continue
                cx, cy = Xf[cc], Yf[cc]
                keep = np.ones(len(cc), dtype=bool)
                for ox, oy in list(os_pts) + [(p["x"], p["y"]) for p in sensors]:
                    keep &= np.hypot(cx - ox, cy - oy) >= sep
                if keep.any():
                    k = np.argmin(np.where(keep, np.hypot(cx - mx, cy - my), np.inf))
                    pick = (float(cx[k]), float(cy[k]))
                    break
            if pick is None:
                # fail soft: the zone cell nearest the middle of the channel's luminaires, clearances waived, and a
                # warning (lighting.py prints it) so the spot is looked at
                cc = np.flatnonzero(cm.ravel())
                if len(cc):
                    k = np.argmin(np.hypot(Xf[cc] - mx, Yf[cc] - my))
                    pick = (float(Xf[cc][k]), float(Yf[cc][k]))
                else:
                    pick = (mx, my)
                warn.append(f"photosensor of daylight channel {c['id']}: no clear spot, put nearest its luminaires")
            def in_zone(px, py, cm=cm):
                iy, ix, okc = g.cells(np.array([px]), np.array([py]))
                return bool(okc[0] and cm[iy[0], ix[0]])
            mount, under, px, py = ps_mount(num, room, rooms, level_elev, pick[0], pick[1], in_zone)
            sensors.append(dict(channel=c["id"], kind=c["kind"], facades=c["facades"], x=round(px, 2),
                                y=round(py, 2), mount_ft=mount, under=under))
            c["sensor"] = len(sensors) - 1
    # drawing: zone lines (not along the walls) and the label regions. A label is short, to fit between the
    # luminaires on a 1/8" plan: the zone (PRIMARY or SECONDARY, with its facades where a kind has more than one
    # channel) and its control: DIMMED (by the photosensor of its channel), EXEMPT or NOT REQUIRED (lighting note 2),
    # NO LUMINAIRES; the E-001 legend explains them
    lab = np.zeros(g.room.shape, dtype=int)
    texts = {}
    if channels:
        chan_of = {}
        for k, c in enumerate(channels):
            for f in c["facades"]:
                chan_of[(c["kind"], f)] = k
        for kind, mask, ori in (("primary", P, op), ("secondary", SEC, os_)):
            ks = [k for k, c in enumerate(channels) if c["kind"] == kind]
            for j, i in zip(*np.nonzero(mask)):
                k = chan_of.get((kind, ori[j, i]))
                if k is None:
                    k = max(ks, key=lambda k_: channels[k_]["watts"]) if ks else None
                lab[j, i] = (k + 1) if k is not None else (90 if kind == "primary" else 91)
        for k, c in enumerate(channels):
            name = c["kind"].upper()
            if sum(1 for c2 in channels if c2["kind"] == c["kind"]) > 1:
                name += " " + "/".join(c["facades"])
            texts[k + 1] = [name, "DIMMED"]
        texts[90] = ["PRIMARY", "NO LUMINAIRES"]
        texts[91] = ["SECONDARY", "NO LUMINAIRES"]
    else:
        lab[P] = 1
        lab[SEC] = 2
        why = "EXEMPT" if exempt else "NOT REQUIRED"
        texts[1] = ["PRIMARY", why]
        texts[2] = ["SECONDARY", why]
    lines = polylines(edges_of(lab, g, loops), g, LINE_TOL, loops)
    regions = []
    for v in sorted(set(np.unique(lab)) - {0}):
        for js, is_ in components(lab == v):
            if len(js) * CELL * CELL < 4.0:
                continue
            m = np.zeros(lab.shape, dtype=bool)
            m[js, is_] = True
            outline = []
            for ch in chains(edges_of(m.astype(int), g)):
                pts = [g.vertex(*q) for q in ch]
                sp = simplify(pts[:len(pts) // 2 + 1], 0.05)[:-1] + simplify(pts[len(pts) // 2:], 0.05)
                outline.append([[round(x, 2), round(y, 2)] for x, y in sp[:-1]])
            core, last = m, m
            while core.any():
                last, core = core, erode(core)
            cy_, cx_ = np.nonzero(last)
            mx_, my_ = g.X[js, is_].mean(), g.Y[js, is_].mean()
            k = np.argmin(np.hypot(g.X[cy_, cx_] - mx_, g.Y[cy_, cx_] - my_))
            regions.append(dict(label=texts[v], area=round(len(js) * CELL * CELL, 1), loops=outline,
                                anchor=[round(float(g.X[cy_[k], cx_[k]]), 2), round(float(g.Y[cy_[k], cx_[k]]), 2)]))
    # the fenestration table: one row per facade and kind of unit
    fen = defaultdict(list)
    for u in rus:
        fen[(u["facing"], u["kind"])].append(u)
    rows = []
    for (fac, kind), us in sorted(fen.items()):
        qs = [u for u in us if u["counts"]]
        rows.append(dict(facade=fac, kind=kind, units=len(us), counted=len(qs),
                         width_ft=round(sum(u["w"] for u in us), 1), area_ft2=round(sum(u["area"] for u in us), 1),
                         head_ft=[round(min(u["H"] for u in us), 1), round(max(u["H"] for u in us), 1)],
                         pf_max=round(max(u["pf"] for u in us), 2), pf_limit=us[0]["pf_max"],
                         small=sum(1 for u in us if u["pf"] <= u["pf_max"] and u["prim"].any() and not u["counts"]),
                         shaded=sum(1 for u in us if u["pf"] > u["pf_max"]),
                         hidden=sum(1 for u in us if not u["prim"].any())))
    # every unit, for the LTG-01 figures: its ends, H, facade and whether it counts
    glazing = [dict(a=[round(u["a"][0], 2), round(u["a"][1], 2)], b=[round(u["b"][0], 2), round(u["b"][1], 2)],
                    H=round(u["H"], 2), facade=u["facing"], kind=u["kind"], counts=u["counts"]) for u in rus]
    return dict(number=num, name=s["name"], level=room["level"], occupancy=occ, floor_elev=round(floor, 3),
                status=status, exempt=exempt, glazing=glazing,
                above_first=occ in EXEMPT_GROUPS and room["level"] not in FIRST_FLOOR,   # exception 2 not applied
                primary=dict(area=round(float(P.sum()) * CELL * CELL, 1),
                             lums=[L_["i"] for L_ in lums if L_["zone"] == "primary"], watts=pw),
                secondary=dict(area=round(float(SEC.sum()) * CELL * CELL, 1),
                               lums=[L_["i"] for L_ in lums if L_["zone"] == "secondary"], watts=sw),
                type=tag, unit_w=w, fenestration=rows, facades=sorted({u["facing"] for u in qual}),
                channels=channels, sensors=sensors, lines=lines, regions=regions, warnings=warn)


def why_none(d):
    """Why a space next to fenestration has no sidelit daylight zone (C405.2.4.2 items 4 and 7)."""
    rows = d["fenestration"]
    out = []
    if any(r["small"] for r in rows):
        out.append("exterior glazing under 24 ft2 (C405.2.4.2 item 4)")
    if any(r["shaded"] for r in rows):
        out.append("projection factor over the limit (C405.2.4.2 item 7)")
    if any(r["hidden"] for r in rows):
        out.append("glazing with no zone inside the space")
    return ", ".join(out) or "no qualifying fenestration"


def clause(d):
    """The daylight part of a space's control string (lighting.json spaces[].controls)."""
    if d["status"] == "required":
        kinds = sorted({c["kind"] for c in d["channels"]})
        if len(kinds) > 1:
            return ("daylight dimming: primary and secondary sidelit zones on separate channels, ceiling photosensors "
                    "(C405.2.4)")
        if len(d["channels"]) > 1:
            return (f"daylight dimming: {kinds[0]} sidelit zones on a channel for each facade, ceiling photosensors "
                    "(C405.2.4)")
        return f"daylight dimming: {kinds[0]} sidelit zone on its own channel, ceiling photosensor (C405.2.4)"
    if d["status"] == "exempt":
        return (f"no daylight control: sidelit zones on the first floor above grade in Group {d['occupancy']} "
                "(C405.2.4 exception 2)")
    if d["status"] == "no zone":
        return f"no sidelit daylight zone: {why_none(d)}"
    return (f"no daylight control: sidelit zones {d['primary']['watts']:.0f} W primary, "
            f"{d['primary']['watts'] + d['secondary']['watts']:.0f} W in all, not over 75 W / 150 W (C405.2.4)")


def analyse(spaces, rooms, level_elev, arch, lum, watts, outdoor, sensors_of):
    """Daylight zones of every lighting space next to vertical fenestration (lighting.json "daylight").
    sensors_of(space) gives the occupancy sensor points of a space (photosensors keep clear of them)."""
    units = fenestration(arch, level_elev)
    sofs = soffits(arch)
    out = []
    for s in spaces:
        room = rooms.get(s["number"])
        if room is None or not s.get("points"):
            continue
        d = analyse_room(s, room, rooms, units, level_elev, outdoor, lum, watts, sofs, sensors_of(s))
        if d is not None:
            out.append(d)
    return out
