"""What an element stands on and what is over it: the floor under a point and the lowest thing overhead, from the
floors, roofs, ceilings and structural framing of the linked models.

Sources (model feet, the electrical model's coordinates, as every other export):
  data/export_floors.json        (revit/py/extract_floors.py) the floors and roofs of the linked architectural and
                                 structural models: kind, type, level, level elevation, offset (top above the level),
                                 thickness, bounding box and the sketch outline loops (outer and openings; tested
                                 even-odd). Roofs have no loops: their bounding box is their outline, and its bottom
                                 their underside (the lowest point of a sloped roof); a roof that a structural deck
                                 carries (CARRIED of its box) gives way to the deck, whose outline has the openings.
                                 A sloped floor slab (its box deeper than its thickness; the export has no slope) has
                                 its top at its sketch height (level + offset) and its underside at its box bottom.
  data/export_Architectural.json "ceilings": bounding boxes only; a ceiling is over a point when its box is.
  data/export_Structural.json    "framing": beam and joist location lines at the top of steel, and type names. The
                                 depth comes from the type name: W and C shapes from the AISC tables of the sizes the
                                 model uses (AISC Steel Construction Manual, Table 1-1 and 1-5, depth d and flange width
                                 bf), open-web steel joists from their designation (16K6: 16 in deep, SJI), concrete
                                 beams CBbxh from their larger dimension. A W or C beam that carries joists bears 2.5 in
                                 below the joists' top chord (the standard K-series bearing seat depth, SJI), so its top
                                 is taken 2.5 in below its location line: the model check of COORD-01 measured the
                                 W18x55 under L2 at 9.33 ft above L1 - Block 37 (7.583 - 0.208 - 1.508 = 5.867 ft) and
                                 the 16K6 joists at 9.71 ft (7.583 - 1.333 = 6.250 ft), as these rules give. Members
                                 of unknown size ("_Size", the edge angles of the shaft roofs) are left out.
                                 The export's location line leaves out a member's z offset. Where a floor or roof is
                                 dropped (the R2 TOS deck over units 405 and 406, 5 ft under R2; the loft floor of unit
                                 405, 2'-4" under L5), the members under it keep the line of the level they belong to
                                 and carry nothing there, but they are built under the dropped deck: the model check of
                                 COORD-01 found the 20K6 joists over the loft of 405 with their bottom chords 6.21 ft
                                 above L5 (53.375 - 1.667 = 51.71 ft, under the R2 TOS deck), not 11.2 ft as their
                                 line gives. So a member that carries no slab at a point, where a structural deck of
                                 its own level (its name the level's, or the level's and more: R2 TOS) spans the point
                                 less than LOW_DECK under its line, is taken under that deck there (low members).
  data/export_mep.json           (revit/py/extract_mep.py) the ducts, pipes, fittings, air terminals, equipment and
                                 fixtures of the linked HVAC and plumbing models: bounding boxes, and the centerline of
                                 each duct and pipe run. A straight run is taken as a body along its centerline, half
                                 its width across the run in plan and half its height above and below the line, both
                                 what its box has beyond the line's own extent (the box of a sloped or diagonal run is
                                 much larger than the run); a vertical run and every other element as its box.

  floor_at(x, y, z_ref)          top of the floor under (x, y): from z_ref (the room's floor: its level plus its Base
                                 Offset) up through the floor slabs over the point that start less than STACK above
                                 the floor below them, so a raised part of a room (the storefront floor of retail 108,
                                 the terrazzo floor of lobby 106, the planting beds of a green roof, the seating steps
                                 of the bandstand) counts; z_ref where no floor is modeled there. floors_at() does the
                                 same for the points of a calculation grid.
  head_at(x, y, z_floor, foot=None, zone=False)
                                 the lowest underside overhead: floors, roofs and structural decks whose outline
                                 takes in the point (or any point of the plan footprint `foot`), ceilings of the
                                 floor's own story (level within STORY of the floor) whose box does, and beams and
                                 joists whose plan band (line +- half the flange width) meets the footprint and that
                                 carry a floor or deck there; only what starts more than MIN_GAP above z_floor, and
                                 not a floor slab that starts less than STACK above it (a raised floor whose edge a
                                 body reaches over). zone=True takes a joist as over the point anywhere within
                                 JOIST_ZONE of it (the bottom chords of a joist bay set the height of a luminaire row
                                 under it, wherever a luminaire falls between two joists). joists=False and
                                 beams=False leave the open-web joists or the beams out (the deck over them is the
                                 ceiling of an exposed-structure room), ceilings=False the ceilings (what is over the
                                 body of a luminaire recessed in a ceiling), and outdoor=True takes the ceiling of a
                                 higher story as the ceiling of an outdoor space under it (the L2 Exterior Soffit
                                 over covered dining 103). Returns (elevation or None, description).
  members_at(x, y, z_floor, foot, below)
                                 the beams and joists whose plan band, MEMBER_CLEAR wider on each side, meets the
                                 footprint, that carry a slab there and whose underside is below `below`: what a
                                 device on the deck must keep clear of.
  fit(...), mount(...)           an element's insertion: h above the floor under it where its body fits under what is
                                 overhead, otherwise with the top of its body at that underside. at_head=True (surface
                                 luminaires) puts it at the underside wherever something is overhead: a ceiling of the
                                 model, else the deck, slab or member over its body; at_head="ceiling" (recessed
                                 luminaires) where that is a ceiling of the model (lighting.py lets a recessed type go
                                 nowhere else: no room has a ceiling the model does not show). A recessed type
                                 (recessed=True) in a ceiling of the model has its face at the ceiling and its body
                                 above it, in the space between the ceiling and the structure.
  ceiling_at(...), on_ceiling(...)
                                 the ceiling a ceiling device is on (a ceiling of the model, or the structure: the deck
                                 or slab between the beams and joists) and the device's insertion on it, moved off a
                                 beam or joist line, the edge of a ceiling or a linked duct or pipe where needed.
  mep_hits(pts, z0, z1), mep_free(pts, z, depth, lo), mep_text(hits)
                                 the linked MEP bodies that come within MEP_CLEAR of an element's body (its plan
                                 footprint from z0 to z1); the highest insertion at or under a height where a body
                                 clears them all; the first body hit, for a message. Every luminaire, ceiling device
                                 and element placed 6 ft or more above its floor keeps MEP_CLEAR from them
                                 (lighting.py, daylight.py, devices.py, place.py, which checks it).
"""
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STACK = 4.0             # ft: a floor slab that starts less than this above the floor under it is part of that floor
FLOOR_DOWN = 1.0        # ft: the room's floor may be this far below its level plus Base Offset (a slab top under
#                         the finish floor)
MIN_GAP = 0.5           # ft: only what starts this far above the floor is overhead
JOIST_ZONE = 2.0        # ft: half the widest joist spacing of the model (3.6 to 4.0 ft), zone=True
STORY = 4.0             # ft: a ceiling belongs to the story of a floor when its level is within this of the floor
SEAT = 2.5 / 12         # ft: K-series joist bearing seat depth (SJI): W and C beams carrying joists sit this far down
# AISC Steel Construction Manual Table 1-1 (W shapes) and 1-5 (C shapes): depth d and flange width bf, in
AISC = {"W8X10": (7.89, 3.94), "W12X26": (12.2, 6.49), "W14X30": (13.8, 6.73), "W16X26": (15.7, 5.50),
        "W18X55": (18.1, 7.53), "W18X86": (18.4, 11.1), "W30X235": (31.3, 15.1), "W36X232": (37.1, 12.1),
        "C8X11.5": (8.0, 2.26)}
JOIST_CHORD = 5.0       # in: top chord width of the K and LH joists (two angles), taken for the plan band
MEMBER_CLEAR = 2.0 / 12  # ft: a device on the deck keeps this clear of a beam flange or a joist top chord (members_at)
CARRIED = 0.6           # share of a roof's box a structural deck must span to stand for the roof (its openings kept)
LOW_DECK = 6.0          # ft: the farthest under a member's line a dropped deck of its level may be (low members)
MEP_CLEAR = 2.0 / 12    # ft: every luminaire, ceiling device and element MEP_HIGH or more above its floor keeps this
#                         clear of the body of each linked duct, pipe, fitting, terminal and piece of equipment
#                         (mep_hits): a hanger, a flange or a joint of insulation, and the room to fix the element
MEP_HIGH = 6.0          # ft: an element whose body is this high or more above its floor keeps MEP_CLEAR (place.py)
MEP_CELL = 10.0         # ft: plan grid of the index of the MEP bodies
MEP_ROUND = 0.001       # ft: a height set under an MEP body is rounded down to this (mep_free)
MEP_TOUCH = 1e-4        # ft: the least clearance mep_hits tests a body without a centerline at, so a clearance of 0
#                         (place.py: no element's body may be in an MEP body) still finds one it overlaps
# bodies of the electrical families, ft above their insertion point (revit/py/b2_families.py): SNW Luminaire Depth
# (data/luminaires.json D), SNW Fire Alarm Device by shape (annotate.FA_SHAPE), SNW Lighting Control (4 in)
FA_DEPTH = {"round": 0.15, "box_s": 0.4, "box_m": 0.8, "box_l": 3.0}
CONTROL_DEPTH = 0.33


def _load(name):
    p = os.path.join(ROOT, "data", name)
    return json.load(open(p)) if os.path.exists(p) else {}


_F = _load("export_floors.json")
_A = _load("export_Architectural.json")
_S = _load("export_Structural.json")


def _poly_in(x, y, lp):
    c = False
    n = len(lp)
    for i in range(n):
        (x0, y0), (x1, y1) = lp[i], lp[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def _box(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _in_box(x, y, b, grow=0.0):
    return b[0] - grow <= x <= b[2] + grow and b[1] - grow <= y <= b[3] + grow


# ------------------------------------------------------------------------------------------------ slabs
SLABS = []
for _link, _items in (_F.get("links") or {}).items():
    for f in _items:
        bb = f.get("bbox")
        if not bb:
            continue
        loops = [[(p[0], p[1]) for p in lp] for lp in (f.get("loops") or []) if len(lp) >= 3]
        top_bb, bot_bb = bb[1][2], bb[0][2]
        th = f.get("thickness")
        if f["kind"] == "floor" and f.get("offset") is not None and th:
            # a sloped slab (drainage slopes, a ramp): the export has no slope, so its top is taken at its sketch
            # height (level + offset, where the garage floor and the brick walk of the pocket park are drawn) and its
            # underside at the bottom of its box
            top = f["level_elev"] + f["offset"]
            sloped = (top_bb - bot_bb) > th + 0.05
            bottom = bot_bb if sloped else top - th
        else:                                           # roofs, and floors without a thickness: the box
            top, bottom = top_bb, bot_bb
        SLABS.append(dict(link=_link, id=f.get("id"), kind=f["kind"], type=f["type"], level=f["level"], top=top,
                          bottom=bottom, loops=loops or None,
                          box=_box([p for lp in loops for p in lp]) if loops else _box([bb[0], bb[1]])))


def slab_over(s, x, y):
    """True when the outline of slab s takes in (x, y) (its loops even-odd; a roof: its box)."""
    if not _in_box(x, y, s["box"]):
        return False
    if not s["loops"]:
        return True
    c = False
    for lp in s["loops"]:
        if _poly_in(x, y, lp):
            c = not c
    return c


def _carried(r):
    """A roof without an outline that a structural deck of the linked model carries: the deck spans at least
    CARRIED of the roof's box (5 x 5 sample points) with its top or bottom within 1 ft of the roof's underside. The
    deck's outline, which has the openings (stair shafts, the bandstand), then stands for the roof's box."""
    x0, y0, x1, y1 = r["box"]
    pts = [(x0 + (i + 0.5) * (x1 - x0) / 5, y0 + (j + 0.5) * (y1 - y0) / 5) for i in range(5) for j in range(5)]
    for d in SLABS:
        if d["link"] != "Structural" or not d["loops"] or \
                min(abs(d["top"] - r["bottom"]), abs(d["bottom"] - r["bottom"])) > 1.0:
            continue
        if sum(slab_over(d, px, py) for px, py in pts) >= CARRIED * len(pts):
            return d
    return None


for _r in [s for s in SLABS if not s["loops"]]:
    _d = _carried(_r)
    if _d is not None:
        _r["carried_by"] = _d["id"]
SLABS = [s for s in SLABS if not s.get("carried_by")]


# ------------------------------------------------------------------------------------------------ ceilings
LEVEL_Z = {lv["name"]: lv["elev"] for lv in _A.get("levels", [])}
COVER = 0.9             # share of a room's own box a ceiling's box must take in for the ceiling to be that room's


def _covered(level, box):
    """The rooms of `level` a ceiling box takes in (COVER of the room's box or more): [outline loops of each room]."""
    out = []
    for r in _A.get("rooms", []):
        lps = [[(p[0], p[1]) for p in lp] for lp in (r.get("loops") or []) if len(lp) >= 3]
        if r.get("level") != level or not lps:
            continue
        rb = _box([p for lp in lps for p in lp])
        ix = max(0.0, min(rb[2], box[2]) - max(rb[0], box[0]))
        iy = max(0.0, min(rb[3], box[3]) - max(rb[1], box[1]))
        if (rb[2] - rb[0]) * (rb[3] - rb[1]) > 1e-6 and ix * iy >= COVER * (rb[2] - rb[0]) * (rb[3] - rb[1]):
            out.append(lps)
    return out


# The export gives a ceiling as its bounding box only. A ceiling whose box takes in whole rooms of its level is the
# ceiling of those rooms: it is over a point inside its box and inside one of their outlines ("rooms"). The box of a
# T-shaped corridor ceiling (L2 to L5) also reaches over the units beside the corridor, whose rooms are open to the
# structure. A ceiling that takes in no whole room (the furred ceilings over part of a unit, a soffit) is its box.
CEILINGS = []
for c in _A.get("ceilings", []):
    bb = c.get("bbox")
    if bb:
        _cb = (bb[0][0], bb[0][1], bb[1][0], bb[1][1])
        CEILINGS.append(dict(id=c.get("id"), type=c["type"], level=c["level"], level_z=LEVEL_Z.get(c["level"]),
                             bottom=bb[0][2], top=bb[1][2], box=_cb, rooms=_covered(c["level"], _cb) or None))


def ceiling_over(c, x, y):
    """True when ceiling c is over (x, y): inside its box and, for the ceiling of whole rooms, inside one of them."""
    if not _in_box(x, y, c["box"]):
        return False
    if not c["rooms"]:
        return True
    for lps in c["rooms"]:
        inside = False
        for lp in lps:
            if _poly_in(x, y, lp):
                inside = not inside
        if inside:
            return True
    return False


# ------------------------------------------------------------------------------------------------ framing
def member_size(name):
    """(depth ft, half width ft, seat ft, joist) of a framing type name; None for a name that gives no size."""
    t = (name or "").upper().replace(" ", "")
    if t in AISC:
        d, bf = AISC[t]
        return d / 12, bf / 24, SEAT, False
    m = re.match(r"^W(\d+)X[\d.]+$", t)
    if m:                                              # a W size not in the table: nominal + 2 in, 12 in flange
        return (int(m.group(1)) + 2.0) / 12, 0.5, SEAT, False
    m = re.match(r"^C(\d+)X[\d.]+$", t)
    if m:
        return int(m.group(1)) / 12, 0.25, SEAT, False
    m = re.match(r"^(\d+)(K|KCS|LH|DLH)\d+$", t)
    if m:                                              # open-web steel joists: depth in the designation (SJI)
        return int(m.group(1)) / 12, JOIST_CHORD / 24, 0.0, True
    m = re.match(r"^CB(\d+)X(\d+)$", t)
    if m:                                              # concrete beam b x h: the larger dimension as the depth
        a, b = int(m.group(1)), int(m.group(2))
        return max(a, b) / 12, min(a, b) / 24, 0.0, False
    return None


FRAMING = []
SKIPPED = {}
for f in _S.get("framing", []):
    loc = f.get("loc") or {}
    if not loc.get("p0") or not loc.get("p1"):
        continue
    sz = member_size(f.get("type"))
    if sz is None:
        SKIPPED[f.get("type")] = SKIPPED.get(f.get("type"), 0) + 1
        continue
    d, hw, seat, joist = sz
    p0, p1 = loc["p0"], loc["p1"]
    z = min(p0[2], p1[2])
    bx_ = _box([p0, p1])
    # the slabs it can carry: a floor or deck at its top (steel: the deck bottom at the top of steel; a concrete
    # beam: its line at the slab top) whose box comes within 1 ft of the member
    decks = [s for s in SLABS if s["loops"] and s["bottom"] - 0.6 <= z <= s["top"] + 0.1 and
             not (s["box"][0] > bx_[2] + 1 or s["box"][2] < bx_[0] - 1 or s["box"][1] > bx_[3] + 1 or
                  s["box"][3] < bx_[1] - 1)]
    FRAMING.append(dict(type=f["type"], a=(p0[0], p0[1]), b=(p1[0], p1[1]), z=z, under=z - seat - d, half=hw,
                        joist=joist, box=bx_, decks=decks))
# low members: a member under a dropped deck of its own level (the docstring: the export's line leaves out the z
# offset). The levels of a member are those of both models from its line up to 1.5 ft over it, " TOS" (top of steel)
# taken off their names; a structural deck of one of them whose top is 0.1 to LOW_DECK ft under the line and whose box
# comes within 1 ft of the member's carries a copy of the member, its top of steel at the deck's underside. The copy
# counts only where the member itself carries nothing (carries).
_LEVELS = {lv["name"]: lv["elev"] for src in (_A, _S) for lv in src.get("levels", [])}


def _level_name(name):
    return re.sub(r"\s+TOS$", "", name or "")


LOW_MEMBERS = []
for m in list(FRAMING):
    own = {_level_name(n) for n, e in _LEVELS.items() if -0.05 <= e - m["z"] <= 1.5}
    for s in SLABS:
        if s["link"] != "Structural" or not s["loops"] or _level_name(s["level"]) not in own or \
                not (m["z"] - LOW_DECK <= s["top"] < m["z"] - 0.1) or \
                s["box"][0] > m["box"][2] + 1 or s["box"][2] < m["box"][0] - 1 or \
                s["box"][1] > m["box"][3] + 1 or s["box"][3] < m["box"][1] - 1:
            continue
        low = dict(m, z=s["bottom"], under=s["bottom"] - (m["z"] - m["under"]), decks=[s], parent=m)
        FRAMING.append(low)
        LOW_MEMBERS.append(low)


def carries(m, x, y):
    """True when member m carries a slab beside its nearest point to (x, y): a slab of m["decks"] spans the point
    half the flange width plus 0.3 ft out on either side of its line. Members the structural model shows where no
    floor or deck is (the R2 joists over the sunken bandstand R101, under its canopy) do not count. A low member
    (under a dropped deck) counts only where the member it copies carries nothing."""
    if m.get("parent") is not None and carries(m["parent"], x, y):
        return False
    ax, ay = m["a"]
    ex, ey = m["b"][0] - ax, m["b"][1] - ay
    ln = math.hypot(ex, ey)
    if ln < 1e-9:
        return False
    t = max(0.0, min(ln, ((x - ax) * ex + (y - ay) * ey) / ln))
    qx, qy = ax + ex / ln * t, ay + ey / ln * t
    nx, ny = -ey / ln, ex / ln
    off = m["half"] + 0.3
    return any(slab_over(s, qx + k * off * nx, qy + k * off * ny) for s in m["decks"] for k in (1, -1))


def _seg_pt(px, py, a, b):
    ex, ey = b[0] - a[0], b[1] - a[1]
    l2 = ex * ex + ey * ey
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - a[0]) * ex + (py - a[1]) * ey) / l2))
    return math.hypot(px - a[0] - t * ex, py - a[1] - t * ey)


def _seg_seg(a, b, c, d):
    """Distance between segments ab and cd (0 where they cross)."""
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return 0.0
    return min(_seg_pt(c[0], c[1], a, b), _seg_pt(d[0], d[1], a, b), _seg_pt(a[0], a[1], c, d),
               _seg_pt(b[0], b[1], c, d))


def _foot_dist(m, pts):
    """Plan distance from member m's line to the footprint polygon pts (0 inside)."""
    if len(pts) >= 3:
        mid = ((m["a"][0] + m["b"][0]) / 2, (m["a"][1] + m["b"][1]) / 2)
        for q in (m["a"], m["b"], mid):
            if _poly_in(q[0], q[1], pts):
                return 0.0
        return min(_seg_seg(m["a"], m["b"], pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
    return min(_seg_pt(p[0], p[1], m["a"], m["b"]) for p in pts)


# ------------------------------------------------------------------------------------------------ linked MEP
MEP_WHAT = {"duct": "duct", "duct_fitting": "duct fitting", "flex_duct": "flex duct", "air_terminal": "air terminal",
            "mech_equipment": "HVAC equipment", "pipe": "pipe", "pipe_fitting": "pipe fitting",
            "pipe_accessory": "pipe accessory", "plumbing_fixture": "plumbing fixture",
            "plumbing_equipment": "plumbing equipment"}


def _mep_label(e):
    """'return air duct (Round Duct Tees)': the system, what it is, its family and type ('supply air terminal', not
    'supply air air terminal')."""
    system = (e.get("system") or "").split(",")[0].strip().lower()
    what = MEP_WHAT.get(e["kind"], e["kind"].replace("_", " "))
    if system.endswith(" air") and what.startswith("air "):
        what = what[4:]
    name = f"({e.get('family') or ''} {e.get('type') or ''})".replace("( ", "(").replace(" )", ")")
    return " ".join(w for w in (system, what, name) if w and w != "()")


_M = _load("export_mep.json")
MEP = []
for _link, _items in (_M.get("links") or {}).items():
    for e in _items:
        bb = e.get("bbox")
        if not bb:
            continue
        (x0, y0, z0), (x1, y1, z1) = bb
        b = dict(id=e.get("id"), link=_link, kind=e["kind"], label=_mep_label(e), box=(x0, y0, x1, y1), z0=z0, z1=z1,
                 line=None)
        ln = e.get("line")
        if ln and e["kind"] in ("duct", "pipe", "flex_duct"):
            (ax, ay, az), (bx_, by_, bz) = ln
            dx, dy, dz = bx_ - ax, by_ - ay, bz - az
            lp = math.hypot(dx, dy)
            if lp > 0.05:               # a run with a plan length: a body along its line; a vertical run: its box
                ux, uy = abs(dx) / lp, abs(dy) / lp
                hw = ((x1 - x0) - abs(dx) + (y1 - y0) - abs(dy)) / (2 * (ux + uy))
                b.update(line=((ax, ay, az), (bx_, by_, bz)), hw=max(hw, 0.02),
                         hh=max(((z1 - z0) - abs(dz)) / 2, 0.02))
        MEP.append(b)
_MEP_GRID = {}
for _i, _b in enumerate(MEP):
    for _gx in range(int(math.floor(_b["box"][0] / MEP_CELL)), int(math.floor(_b["box"][2] / MEP_CELL)) + 1):
        for _gy in range(int(math.floor(_b["box"][1] / MEP_CELL)), int(math.floor(_b["box"][3] / MEP_CELL)) + 1):
            _MEP_GRID.setdefault((_gx, _gy), []).append(_i)


def _pt_poly(px, py, pts):
    """Plan distance from a point to the polygon pts (0 inside; to the point where pts is one point)."""
    if len(pts) < 3:
        return min(math.hypot(px - p[0], py - p[1]) for p in pts)
    if _poly_in(px, py, pts):
        return 0.0
    return min(_seg_pt(px, py, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


def _poly_gap(P, Q):
    """Plan distance between two polygons, or a polygon and a point (0 where they overlap)."""
    if len(P) >= 3 and any(_poly_in(q[0], q[1], P) for q in Q):
        return 0.0
    if len(Q) >= 3 and any(_poly_in(p[0], p[1], Q) for p in P):
        return 0.0
    eP = [(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
    eQ = [(Q[i], Q[(i + 1) % len(Q)]) for i in range(len(Q))]
    return min(_seg_seg(a, b, c, d) for a, b in eP for c, d in eQ)


def _run_hit(b, pts, bx, z0, z1, clear):
    """(lowest, highest) of the run b where it comes within `clear` of a body over the footprint pts (box bx) from z0
    to z1, or None: its centerline sampled every 0.1 ft over the part of it that passes the footprint's box."""
    (ax, ay, az), (cx, cy, cz) = b["line"]
    reach = b["hw"] + clear
    ta, tb = 0.0, 1.0
    for p, q in ((ax - cx, ax - (bx[0] - reach)), (cx - ax, bx[2] + reach - ax), (ay - cy, ay - (bx[1] - reach)),
                 (cy - ay, bx[3] + reach - ay)):
        if abs(p) < 1e-12:
            if q < 0:
                return None
        elif p < 0:
            ta = max(ta, q / p)
        else:
            tb = min(tb, q / p)
    if ta > tb:
        return None
    n = max(1, int(math.ceil((tb - ta) * math.hypot(cx - ax, cy - ay) / 0.1)))
    lo = hi = None
    for k in range(n + 1):
        t = ta + (tb - ta) * k / n
        if _pt_poly(ax + t * (cx - ax), ay + t * (cy - ay), pts) >= reach - 1e-6:
            continue
        zc = az + t * (cz - az)
        if zc - b["hh"] < z1 + clear - 1e-6 and zc + b["hh"] > z0 - clear + 1e-6:
            lo = zc - b["hh"] if lo is None else min(lo, zc - b["hh"])
            hi = zc + b["hh"] if hi is None else max(hi, zc + b["hh"])
    return None if lo is None else (lo, hi)


def mep_hits(pts, z0, z1, clear=MEP_CLEAR):
    """The linked MEP bodies that come within `clear` of an element's body: its plan footprint pts (its corners, as
    foot() gives them with shrink=0; one point for a point) from elevation z0 up to z1. [(body, bottom, top)], the
    body's bottom and top where it is within reach (a sloped run: its lowest and highest there), lowest first."""
    bx = _box(pts)
    seen, out = set(), []
    for gx in range(int(math.floor((bx[0] - clear) / MEP_CELL)), int(math.floor((bx[2] + clear) / MEP_CELL)) + 1):
        for gy in range(int(math.floor((bx[1] - clear) / MEP_CELL)), int(math.floor((bx[3] + clear) / MEP_CELL)) + 1):
            for i in _MEP_GRID.get((gx, gy), ()):
                if i in seen:
                    continue
                seen.add(i)
                b = MEP[i]
                bb = b["box"]
                if b["z0"] >= z1 + clear - 1e-6 or b["z1"] <= z0 - clear + 1e-6 or bb[0] > bx[2] + clear or \
                        bb[2] < bx[0] - clear or bb[1] > bx[3] + clear or bb[3] < bx[1] - clear:
                    continue
                if b["line"] is None:
                    if _poly_gap(pts, [(bb[0], bb[1]), (bb[2], bb[1]), (bb[2], bb[3]), (bb[0], bb[3])]) < \
                            max(clear, MEP_TOUCH) - 1e-6:
                        out.append((b, b["z0"], b["z1"]))
                    continue
                hit = _run_hit(b, pts, bx, z0, z1, clear)
                if hit:
                    out.append((b,) + hit)
    return sorted(out, key=lambda h: h[1])


def mep_free(pts, z, depth, lo, clear=MEP_CLEAR):
    """The highest insertion at or under z, and not under lo, where a body `depth` ft deep over the footprint pts
    clears every linked MEP body by `clear` (each time under the lowest body it meets, rounded down to MEP_ROUND, so
    the 3-decimal offset of place.json keeps the clearance); None where there is none."""
    while z >= lo - 1e-9:
        hits = mep_hits(pts, z, z + depth, clear)
        if not hits:
            return z
        z = math.floor((min(h[1] for h in hits) - clear - depth) / MEP_ROUND) * MEP_ROUND - MEP_ROUND
    return None


def mep_text(hits, z_floor=None):
    """'return air duct (Round Duct Tees), bottom 7.67 ft above the floor': the first of mep_hits() for a message."""
    if not hits:
        return ""
    b, lo, _ = hits[0]
    return b["label"] + (f", bottom {lo - z_floor:.2f} ft above the floor" if z_floor is not None else
                         f", bottom at {lo:.2f} ft")


# ------------------------------------------------------------------------------------------------ queries
def foot(x, y, rot=0.0, rect=None, shrink=0.05):
    """Plan footprint of an element at (x, y) turned by rot: the corners of rect (x0, y0, x1, y1 in its own axes;
    None for a point), drawn in by `shrink` ft on each side, so a body on the face of a wall does not reach over the
    room on the other side."""
    if rect is None:
        return [(x, y)]
    r = (rect[0] + shrink, rect[1] + shrink, rect[2] - shrink, rect[3] - shrink) \
        if rect[2] - rect[0] > 2 * shrink and rect[3] - rect[1] > 2 * shrink else rect
    c, s = math.cos(rot), math.sin(rot)
    return [(x + px * c - py * s, y + px * s + py * c) for px, py in ((r[0], r[1]), (r[2], r[1]),
                                                                      (r[2], r[3]), (r[0], r[3]))]


def _samples(x, y, pts):
    """The point, the footprint corners and the middles of its sides."""
    out = [(x, y)] + list(pts)
    if len(pts) >= 3:
        out += [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(pts, pts[1:] + pts[:1])]
    return out


def floor_at(x, y, z_ref):
    """(top of the floor under (x, y), slab): starting from z_ref (the room's floor, its level plus its Base Offset),
    the highest floor top over the point from FLOOR_DOWN below it, then on up through every floor slab over the
    point that starts less than STACK above the floor found so far (a raised floor, a step, a planting bed: nobody
    stands under it); (z_ref, None) where no floor is modeled there."""
    z, best = z_ref, None
    while True:
        lo = z - FLOOR_DOWN if best is None else z + 1e-6
        cands = [s for s in SLABS if s["kind"] == "floor" and s["top"] >= lo and s["bottom"] <= z + STACK and
                 slab_over(s, x, y)]
        if not cands:
            return (best["top"], best) if best else (z_ref, None)
        best = max(cands, key=lambda s: s["top"])
        z = best["top"]


def _story_ceiling(c, z_floor, lo, outdoor):
    """True when ceiling c can be over a body on the floor at z_floor: it starts above lo (z_floor + the gap), and it is
    a ceiling of the floor's own story, its level within STORY of the floor (the street-level blocks step 2.5 to 3.5
    ft, and the lobby 106 ceiling is on L1 - Block 43; the box of an L-shaped corridor ceiling reaches over the
    bandstand R101 a story higher). Over an outdoor space a ceiling of a higher story counts too, where nothing lower is
    over the point (the soffit of the floors above: the L2 Exterior Soffit over covered dining 103, 20 ft over its
    deck)."""
    return c["bottom"] > lo and c["level_z"] is not None and c["level_z"] >= z_floor - STORY and \
        (outdoor or c["level_z"] <= z_floor + STORY)


def head_at(x, y, z_floor, pts=None, zone=False, min_gap=MIN_GAP, joists=True, beams=True, ceilings=True,
            outdoor=False):
    """(lowest underside over the footprint, what it is) above z_floor + min_gap; (None, "") where nothing is.
    pts: the plan footprint (foot()); None for the point alone. joists, beams, ceilings: False leaves those out;
    outdoor: the ceiling of a higher story counts as well as one of the floor's own story (the exterior soffit over
    an outdoor space); never one of a lower story, whose box may reach over a raised outdoor floor."""
    pts = pts or [(x, y)]
    sm = _samples(x, y, pts if len(pts) > 1 else [])
    lo = z_floor + min_gap
    best = (None, "")

    def take(z, what):
        nonlocal best
        if z > lo and (best[0] is None or z < best[0]):
            best = (z, what)
    bx = _box(sm)
    for s in SLABS:
        if s["bottom"] <= lo or (best[0] is not None and s["bottom"] >= best[0]):
            continue
        # a floor slab that starts less than STACK above the floor is part of a floor (a raised floor, a step, a
        # planting bed, as floor_at climbs it), not something overhead, where a body reaches over its edge
        if s["kind"] == "floor" and s["bottom"] <= z_floor + STACK:
            continue
        if s["box"][0] > bx[2] or s["box"][2] < bx[0] or s["box"][1] > bx[3] or s["box"][3] < bx[1]:
            continue
        if any(slab_over(s, px, py) for px, py in sm):
            take(s["bottom"], f"{s['kind']} {s['type']} ({s['link'][:4]}. {s['level']})")
    for c in CEILINGS if ceilings else []:
        if (best[0] is not None and c["bottom"] >= best[0]) or not _story_ceiling(c, z_floor, lo, outdoor):
            continue
        # any point of the body under the ceiling (ceiling_over) caps it there
        if any(ceiling_over(c, px, py) for px, py in sm):
            take(c["bottom"], f"ceiling {c['type']} ({c['level']})")
    for m in FRAMING:
        if (m["joist"] and not joists) or (not m["joist"] and not beams):
            continue
        if m["under"] <= lo or (best[0] is not None and m["under"] >= best[0]):
            continue
        reach = m["half"] + (JOIST_ZONE if zone and m["joist"] else 0.0)
        if m["box"][0] - reach > bx[2] or m["box"][2] + reach < bx[0] or m["box"][1] - reach > bx[3] or \
                m["box"][3] + reach < bx[1]:
            continue
        if _foot_dist(m, pts if len(pts) > 1 else [(x, y)]) <= reach and carries(m, x, y):
            take(m["under"], f"{m['type']} (top of steel {m['z']:.2f})")
    return best


def members_at(x, y, z_floor, pts=None, below=None):
    """The beams and joists over the footprint pts (or the point) that a device on the deck or slab over it would
    touch: their plan band MEMBER_CLEAR wider on each side meets the footprint, they carry a slab there, and their
    underside is more than MIN_GAP above z_floor and below `below` (the underside of that slab)."""
    pts = pts or [(x, y)]
    out = []
    for m in FRAMING:
        if m["under"] <= z_floor + MIN_GAP or (below is not None and m["under"] >= below):
            continue
        reach = m["half"] + MEMBER_CLEAR
        if _foot_dist(m, pts) <= reach and carries(m, x, y):
            out.append(m)
    return out


def fit(x, y, z_floor, h, depth, pts=None, zone=True, at_head=False, outdoor=False, recessed=False):
    """Mounting of an element whose body rises `depth` ft above its insertion point, at (x, y) over the floor at
    z_floor. The insertion goes h ft above the floor where the body fits under what is overhead (head_at over its
    footprint pts); otherwise the top of the body goes at the head. at_head=True (a surface luminaire) puts it at the
    head wherever something is overhead, on a ceiling of the model or on the structure; at_head="ceiling" (a recessed
    luminaire) where that is a ceiling of the model, so it is in the ceiling the model has, and at h elsewhere
    (lighting.py stops the build on a recessed luminaire that is not in a ceiling of the model). A recessed type
    (recessed=True) in a ceiling of the model has its face at the ceiling and its body above it, up to what is over
    the ceiling where it is over the body (the members themselves, no joist zone: the body goes up between the joists
    of a bay, as place.py's height check takes it), its face lower where the space above is shallower than the body
    (lighting.py design_space moves it off the member). Returns dict(z insertion elevation, h above the floor, head,
    what is overhead where it sets the height ("" where not), capped)."""
    head, what = head_at(x, y, z_floor, pts, zone=zone, outdoor=outdoor)
    z, capped = z_floor + h, False
    ceiling = what.startswith("ceiling ")
    on = at_head is True or (at_head == "ceiling" and ceiling)
    if head is not None and (on or z + depth > head + 1e-6):
        z, capped = head - depth, True
        if recessed and ceiling:
            over, _ = head_at(x, y, z_floor, pts, zone=False, ceilings=False, outdoor=outdoor)
            z = head if over is None else min(head, over - depth)
    return dict(z=z, h=z - z_floor, head=head, what=what if capped else "", capped=capped)


def mount(x, y, rot, rect, z_ref, h, depth, zone=True, at_head=False, floor_min=None, outdoor=False,
          recessed=False):
    """An element inserted at (x, y), turned by rot, its plan body `rect` in its own axes (None for a point) rising
    `depth` ft above the insertion: the floor under the middle of its body (floor_at from z_ref, at least floor_min)
    and its insertion h ft above that floor, or with its top at what is overhead (fit; at_head, outdoor and recessed
    as there). Returns dict(floor, z, h, head, what, capped)."""
    pts = foot(x, y, rot, rect)
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    fz, _ = floor_at(cx, cy, z_ref)
    if floor_min is not None:
        fz = max(fz, floor_min)
    return dict(floor=fz, **fit(cx, cy, fz, h, depth, pts, zone=zone, at_head=at_head, outdoor=outdoor,
                                recessed=recessed))


SHIFT = 3.0             # ft: the farthest a ceiling device moves in plan to come clear of a beam or joist (on_ceiling)
SHIFT_STEP = 0.25       # ft
FLUSH = 0.02            # ft: two ceilings whose undersides are within this of each other are one plane (ceiling_at)


def ceiling_at(x, y, fz, pts=None, outdoor=False):
    """The ceiling a ceiling device at (x, y) (plan footprint pts, over the floor at fz) is on, by the rule of the
    design (LTG-01 Mounting heights; NFPA 72 17.7.3.2): (elevation, what it is, kind), kind
      "ceiling"  the lowest thing over it is a ceiling of the model (or ceilings flush with each other) over all of
                 it, its center and every point of its footprint (_samples): the underside of that ceiling;
      "edge"     the lowest thing over it is a ceiling of the model over part of it only (a body that straddles the
                 edge of a furred ceiling or soffit): a device there would hang partly in the air beside the soffit;
      (where something else is lower than every ceiling over it, or no ceiling of the model is over it, the rest of
      the rule applies: the electrical design adds no ceiling the architect's model does not have)
      "deck"     a room open to the structure: the underside of the floor, roof or structural deck over it with no beam
                 or joist over the footprint (members_at), the smooth ceiling between them (NFPA 72 3.3.33.3 and
                 A.3.3.33.3: an open-web joist does not impede the flow of smoke, the deck is the ceiling);
      "beam"     a beam over the footprint and no joist: the bottom of the beam (17.7.3.2.4.2 items (1), (2)(b), (4)
                 and (5) let a spot smoke detector go there);
      "joist"    a joist over the footprint: a device on the deck there would be against its chord;
      None       nothing over it: the device would be in the air."""
    pts = pts or [(x, y)]
    head, what = head_at(x, y, fz, pts, outdoor=outdoor)
    sm = _samples(x, y, pts if len(pts) > 1 else [])
    over = [c for c in CEILINGS if _story_ceiling(c, fz, fz + MIN_GAP, outdoor) and
            any(ceiling_over(c, px, py) for px, py in sm)]
    low = min((c["bottom"] for c in over), default=None)
    if low is not None and (head is None or head >= low - 1e-6):
        # the lowest ceiling over any point of the body is the lowest thing over it: the body is on it where that
        # ceiling, or one flush with it (FLUSH: two ceilings that meet), is over every point of it
        flush = [c for c in over if c["bottom"] <= low + FLUSH]
        c = min(flush, key=lambda c_: c_["bottom"])
        cw = f"ceiling {c['type']} ({c['level']})"
        if all(any(ceiling_over(c_, px, py) for c_ in flush) for px, py in sm):
            return low, cw, "ceiling"
        return low, f"the edge of {cw}", "edge"
    deck, dwhat = head_at(x, y, fz, pts, joists=False, beams=False, ceilings=False, outdoor=outdoor)
    if deck is None:
        return None, "", None
    ms = members_at(x, y, fz, pts, deck)
    if not ms:
        return deck, dwhat, "deck"
    if any(m["joist"] for m in ms):
        j = min((m for m in ms if m["joist"]), key=lambda m: m["under"])
        return deck, f"{dwhat}, at {j['type']} (top of steel {j['z']:.2f})", "joist"
    low, lwhat = head_at(x, y, fz, pts, joists=False, ceilings=False, outdoor=outdoor)
    return low, lwhat, "beam"


def mep_on(pts, top, depth, kind, clear=MEP_CLEAR):
    """mep_hits() of a body on a ceiling or the structure, its top at `top` and `depth` deep, over the footprint pts.
    On a ceiling of the model (kind "ceiling") what is above the ceiling is behind it: only what hangs below the
    ceiling or is in it (its bottom within FLUSH of the ceiling: a diffuser or grille hosted in it) counts."""
    hits = mep_hits(pts, top - depth, top, clear)
    if kind == "ceiling":
        hits = [h for h in hits if h[1] < top + FLUSH]
    return hits


def on_ceiling(x, y, rect, z_ref, depth, ok=None, outdoor=False, h=9.0):
    """A ceiling device (a spot detector, a smoke alarm, a ceiling sensor, a surface luminaire with a round body: plan
    body rect, body depth ft) at (x, y) on the ceiling of its room (ceiling_at), the top of its body at it: a ceiling
    of the model over it; else the deck or slab over it between the beams and joists. Where a beam or joist is over it
    at the deck, it straddles the edge of a ceiling of the model (kind "edge"), or its body comes within MEP_CLEAR of a
    linked duct, pipe, fitting, terminal or piece of equipment (mep_on), it moves, by up to SHIFT ft in plan, to the
    nearest spot where it is wholly under that ceiling, or on the deck clear of the beams and joists by MEMBER_CLEAR
    (members_at), and clear of the linked MEP; ok(x, y), where given, must hold there (in its room, clear of the walls,
    the device's own spacing rules). Where no such spot is found it stays, on the bottom of the beam (kind "beam"),
    under the joist (kind "joist"), at the edge of the ceiling (kind "edge") or by the MEP it meets ("mep": what that
    is, empty where nothing); place.py's check refuses the joist, the edge and the MEP. Where nothing is over it (kind
    None), it is h ft above the floor, in the air, which place.py's check refuses too.
    Returns dict(x, y, floor, z insertion, h above the floor, head, what is overhead, kind, moved, mep, off: the MEP
    it moved off; where only a beam, joist or ceiling edge was over its own spot, the MEP over the nearest spot clear
    of that, which it moved past; empty where the MEP played no part)."""
    def at(px, py):
        pts = foot(px, py, 0.0, rect)
        fz, _ = floor_at(px, py, z_ref)
        return pts, fz

    def mep_at(px, py, top, kind):
        return mep_on(foot(px, py, 0.0, rect, shrink=0.0), top, depth, kind)
    pts, fz = at(x, y)
    top, what, kind = ceiling_at(x, y, fz, pts, outdoor)
    out = dict(x=x, y=y, floor=fz, moved=False, kind=kind, mep="", off="")
    if kind is None:
        return dict(out, z=fz + h, h=h, head=None, what="")
    hits = mep_at(x, y, top, kind)
    if kind in ("beam", "joist", "edge") or hits:
        n = int(round(SHIFT / SHIFT_STEP))
        cands = sorted((i * i + j * j, i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)
                       if 0 < (i * i + j * j) * SHIFT_STEP ** 2 <= SHIFT ** 2)
        passed = ""         # the MEP over the nearest spot clear of the beam, joist or ceiling edge over its own spot
        for _, i, j in cands:
            px, py = round(x + i * SHIFT_STEP, 3), round(y + j * SHIFT_STEP, 3)
            if ok is not None and not ok(px, py):
                continue
            ppts, pfz = at(px, py)
            ptop, pwhat, pkind = ceiling_at(px, py, pfz, ppts, outdoor)
            if pkind not in ("ceiling", "deck"):
                continue
            phits = mep_at(px, py, ptop, pkind)
            if not phits:
                return dict(x=px, y=py, floor=pfz, moved=True, kind=pkind, z=ptop - depth, h=ptop - depth - pfz,
                            head=ptop, what=pwhat, mep="", off=mep_text(hits, fz) if hits else passed)
            if not hits and not passed:
                passed = (f"{mep_text(phits, pfz)} (its own spot under a "
                          f"{'ceiling edge' if kind == 'edge' else kind})")
    return dict(out, z=top - depth, h=top - depth - fz, head=top, what=what, mep=mep_text(hits, fz))


def _pip_np(X, Y, lp):
    """Even-odd point-in-polygon test for numpy arrays of points."""
    import numpy as np
    c = np.zeros(X.shape, dtype=bool)
    n = len(lp)
    for i in range(n):
        (x0, y0), (x1, y1) = lp[i], lp[(i + 1) % n]
        if y0 == y1:
            continue
        c ^= ((y0 > Y) != (y1 > Y)) & (X < x0 + (Y - y0) * (x1 - x0) / (y1 - y0))
    return c


def floors_at(X, Y, z_ref):
    """floor_at() for numpy arrays of points (a calculation grid): the floor tops only."""
    import numpy as np
    X, Y = np.asarray(X, dtype=float), np.asarray(Y, dtype=float)
    Z, found = np.full(X.shape, float(z_ref)), np.zeros(X.shape, dtype=bool)
    over = {}
    floors = [s for s in SLABS if s["kind"] == "floor" and s["top"] >= z_ref - FLOOR_DOWN]
    while True:
        best = np.full(X.shape, -np.inf)
        for k, s in enumerate(floors):
            ok = np.where(found, s["top"] > Z + 1e-6, s["top"] >= Z - FLOOR_DOWN) & (s["bottom"] <= Z + STACK)
            if not ok.any():
                continue
            if k not in over:
                b = s["box"]
                m = (X >= b[0]) & (X <= b[2]) & (Y >= b[1]) & (Y <= b[3])
                if s["loops"] and m.any():
                    inside = np.zeros(X.shape, dtype=bool)
                    for lp in s["loops"]:
                        inside ^= _pip_np(X, Y, lp)
                    m &= inside
                over[k] = m
            ok &= over[k]
            best = np.where(ok & (s["top"] > best), s["top"], best)
        step = best > -np.inf
        if not step.any():
            return Z
        Z, found = np.where(step, best, Z), found | step


if __name__ == "__main__":
    print(f"{len(SLABS)} slabs, {len(CEILINGS)} ceilings, {len(FRAMING) - len(LOW_MEMBERS)} framing members and "
          f"{len(LOW_MEMBERS)} of them under dropped decks of their level (low members); left out: {SKIPPED}")
    print(f"{len(MEP)} linked MEP bodies ({sum(1 for b in MEP if b['line'] is not None)} runs along their "
          f"centerlines); clearance {MEP_CLEAR * 12:.0f} in")
