"""Walls and door swings of the linked architectural plans, as the electrical plans show them.

revit/py/b5_underlay.py makes one background view per level in the linked model, cut 4 ft above the level with the
bottom of the view at the level, and b5_views.py shows the link through the view of the plan's own level. A wall
shows on that plan where the cut plane passes through it, or where it stands lower than the cut and above the level;
a door shows with its leaf and swing where it stands in that range. data/export_glazing.json (revit/py/
extract_glazing.py) gives every wall's location line (its centreline in this model), width, base and top; doors and
their boxes (leaf and swing) are in data/export_Architectural.json. Coordinates are model feet.

  bands(level)   wall bands shown on the plan of that level: [(corners, box)], corners a rotated rectangle
  doors(level)   door boxes (leaf and swing) shown on that plan: [(x0, y0, x1, y1)]
  clear_of_walls(level, x, y, rot, rect, inside=None)
                 the nearest position of a wall-mounted symbol (rect in its own axes, family +Y into the room) where
                 the symbol is clear of the wall bands and still backed by a wall

calcs/annotate.py keeps tags and labels off the bands and door swings; calcs/place.py keeps wall devices, boxes and
controls out of the bands (a room boundary is not always at the wall face: the garage P01 boundary runs on the
centreline of the south foundation wall, and the retail 108 boundary on the outer face of the storefront base).
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUT = 4.0               # b5_underlay.py: cut plane 4 ft above the level, view depth at the level
CURTAIN_W = 0.5         # plan depth of a curtain wall (storefront mullions); the export gives curtain walls no width
JOIN_MAX = 1.5          # ft: how far past its location line a wall's box may take its end (the join at a corner)


def _load(name):
    p = os.path.join(ROOT, "data", name)
    return json.load(open(p)) if os.path.exists(p) else None


_G = _load("export_glazing.json") or {}
_A = _load("export_Architectural.json") or {}
LEVEL_Z = {lv["name"]: lv["elevation"] for lv in _G.get("levels", [])} or \
    {lv["name"]: lv["elev"] for lv in _A.get("levels", [])}


def shown(level, z0, z1):
    """True when an element from z0 to z1 (absolute ft) shows on the background view of `level`."""
    e = LEVEL_Z.get(level)
    if e is None:
        return False
    return z0 <= e + CUT + 1e-6 and z1 > e + 0.05


def _wall_rects(w):
    """Plan rectangles of one wall: the centreline +- half the width, each end taken to the wall's own box (which
    reaches to the face of the wall it joins), within JOIN_MAX; an angled wall is taken half its width past each end.
    Arc walls: one rectangle per tessellated segment."""
    pts = w.get("pts")
    if not pts:
        return []
    if w.get("curve") == "Arc" and w.get("tess"):
        line = [tuple(p[:2]) for p in w["tess"]]
    else:
        line = [tuple(pts[0][:2]), tuple(pts[1][:2])]
    hw = (w.get("width") or 0.0) / 2 if w.get("kind") != "Curtain" else CURTAIN_W / 2
    if hw <= 0:
        return []
    bb = w.get("bbox")
    out = []
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 1e-6:
            continue
        ux, uy = (x1 - x0) / ln, (y1 - y0) / ln
        nx, ny = -uy, ux
        a0, a1 = -hw, ln + hw                    # along the wall from (x0, y0)
        if bb and len(line) == 2 and (abs(ux) < 1e-6 or abs(uy) < 1e-6):
            # axis-aligned: the box gives the true ends
            if abs(uy) < 1e-6:
                lo, hi = sorted(((bb[0][0] - x0) * ux, (bb[1][0] - x0) * ux))
            else:
                lo, hi = sorted(((bb[0][1] - y0) * uy, (bb[1][1] - y0) * uy))
            a0, a1 = max(min(lo, 0.0), -JOIN_MAX), min(max(hi, ln), ln + JOIN_MAX)
        c = [(x0 + ux * a + nx * s * hw, y0 + uy * a + ny * s * hw) for a, s in ((a0, -1), (a1, -1), (a1, 1), (a0, 1))]
        xs, ys = [p[0] for p in c], [p[1] for p in c]
        out.append((c, (min(xs), min(ys), max(xs), max(ys))))
    return out


_BANDS = {}


def bands(level):
    """Wall bands on the plan of `level`: [(corners, box)]."""
    if level not in _BANDS:
        out = []
        for w in _G.get("walls", []):
            bb = w.get("bbox")
            if bb and shown(level, bb[0][2], bb[1][2]):
                out.extend(_wall_rects(w))
        _BANDS[level] = out
    return _BANDS[level]


_DOORS = {}


def doors(level):
    """Door leaf and swing boxes on the plan of `level`."""
    if level not in _DOORS:
        _DOORS[level] = [(bb[0][0], bb[0][1], bb[1][0], bb[1][1]) for bb in (d.get("bbox") for d in _A.get("doors", []))
                         if bb and shown(level, bb[0][2], bb[1][2])]
    return _DOORS[level]


# ------------------------------------------------------------------------------------------------ geometry
def poly_hits_box(c, b, tol=0.0):
    """Separating axis test: does the convex polygon c (a rotated rectangle) overlap box b by more than tol on every
    axis (tol > 0: touching edges and slivers do not count)?"""
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    if min(xs) >= b[2] - tol or max(xs) <= b[0] + tol or min(ys) >= b[3] - tol or max(ys) <= b[1] + tol:
        return False
    bc = [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]
    for i in range(len(c)):
        ex, ey = c[(i + 1) % len(c)][0] - c[i][0], c[(i + 1) % len(c)][1] - c[i][1]
        ln = math.hypot(ex, ey)
        if ln < 1e-12:
            continue
        ax, ay = -ey / ln, ex / ln
        pa = [p[0] * ax + p[1] * ay for p in c]
        pb = [p[0] * ax + p[1] * ay for p in bc]
        if min(pa) >= max(pb) - tol or min(pb) >= max(pa) - tol:
            return False
    return True


def polys_hit(c, d, tol=0.0):
    """Separating axis test for two convex polygons."""
    for poly in (c, d):
        for i in range(len(poly)):
            ex, ey = poly[(i + 1) % len(poly)][0] - poly[i][0], poly[(i + 1) % len(poly)][1] - poly[i][1]
            ln = math.hypot(ex, ey)
            if ln < 1e-12:
                continue
            ax, ay = -ey / ln, ex / ln
            pa = [p[0] * ax + p[1] * ay for p in c]
            pb = [p[0] * ax + p[1] * ay for p in d]
            if min(pa) >= max(pb) - tol or min(pb) >= max(pa) - tol:
                return False
    return True


def sym_corners(x, y, rot, rect):
    c, s = math.cos(rot), math.sin(rot)
    return [(x + px * c - py * s, y + px * s + py * c) for px, py in ((rect[0], rect[1]), (rect[2], rect[1]),
                                                                    (rect[2], rect[3]), (rect[0], rect[3]))]


def in_wall(level, x, y, rot, rect, tol=0.01):
    """True when the symbol (rect in its own axes at x, y, rot) overlaps a wall band of the plan of `level`."""
    c = sym_corners(x, y, rot, rect)
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    b = (min(xs), min(ys), max(xs), max(ys))
    for wc, wb in bands(level):
        if wb[0] < b[2] and b[0] < wb[2] and wb[1] < b[3] and b[1] < wb[3] and polys_hit(c, wc, tol):
            return True
    return False


def in_door(level, x, y, rot, rect, tol=0.1):
    """True when the symbol overlaps the leaf and swing box of a door on the plan of `level` by more than tol (the
    box takes in the frame, which stands a little proud of the wall)."""
    c = sym_corners(x, y, rot, rect)
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    return any(d[0] < max(xs) - tol and min(xs) < d[2] - tol and d[1] < max(ys) - tol and min(ys) < d[3] - tol
               for d in doors(level))


def in_poly(x, y, c):
    inside = False
    for (x0, y0), (x1, y1) in zip(c, c[1:] + c[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def backed(level, x, y, rot, rect, depth=0.1):
    """True when a wall is right behind the symbol: the point depth ft behind the middle of its back edge (family -Y)
    is in a wall band of the plan of `level`. A wall device has to hang on a wall."""
    s, c = math.sin(rot), math.cos(rot)
    by = rect[1] - depth
    px, py = x - by * s, y + by * c
    return any(wb[0] <= px <= wb[2] and wb[1] <= py <= wb[3] and in_poly(px, py, wc) for wc, wb in bands(level))


def clear_of_walls(level, x, y, rot, rect, inside=None, reach=1.6, slide=4.0):
    """(x, y, moved) for a wall-mounted symbol (rect in its own axes, family +Y into the room): unchanged (moved
    False) when it is clear of the wall bands of the plan of `level`, else the nearest position where it is clear
    of them and still backed by a wall, out along its facing by up to `reach` ft, along the wall by up to `slide` ft
    (a step along the wall costs twice a step out from it). A symbol that was clear of the door swings stays clear of
    them. inside(x, y): optional test the new insertion point must pass (the point in front of it still in its room).
    moved None: no such position (the symbol stays where it was)."""
    if not in_wall(level, x, y, rot, rect):
        return x, y, False
    nx, ny = -math.sin(rot), math.cos(rot)
    ux, uy = math.cos(rot), math.sin(rot)
    keep_doors = not in_door(level, x, y, rot, rect)
    best = None
    steps = int(round(reach / 0.02))
    for t10 in range(0, int(round(slide / 0.1)) + 1):
        if best is not None and 2.0 * t10 * 0.1 >= best[0]:
            break
        for sg in ((1, -1) if t10 else (1,)):
            t = sg * t10 * 0.1
            for k in range(steps + 1):
                d = k * 0.02
                cost = d + 2.0 * abs(t)
                if best is not None and cost >= best[0]:
                    break
                px, py = x + nx * d + ux * t, y + ny * d + uy * t
                if in_wall(level, px, py, rot, rect):
                    continue
                # the first spot out from the wall is the one that counts: further out it would hang on nothing
                if not backed(level, px, py, rot, rect) or (keep_doors and in_door(level, px, py, rot, rect)) or \
                        (inside is not None and not inside(px, py)):
                    break
                best = (cost, px, py)
                break
    if best is None:
        return x, y, None
    return best[1], best[2], True
