"""Tag, room tag and label placement for the plan views -> data/sheetset.json (each view's "annot").

revit/py/b5_views.py used to put every tag at a fixed offset from its element and every room tag at the room's
location point, with no check for collisions. Tags printed over symbols, room names and each other. The points
are now worked out here, where they can be checked without Revit, and b5_views.py reads them:

  annot["tags"]   {key: [x, y, leader]}  head of the luminaire, panel and device tags (leader 1 = draw a leader)
  annot["labels"] {key: [x, y]}          fire alarm type label (text note, top centre)
  annot["ckt"]    {key: [x, y, text]}    luminaire PANEL/CIRCUIT label under the type tag (text note, top centre;
                                         b5_views.py writes the circuit the model gives the luminaire, else text)
  annot["marks"]  {key: [x, y, text]}    second line under an EV tag: EV or EVC and the parking space
  annot["rooms"]  {number: [x, y]}       linked room tag point; [x, y, ex, ey] for a room too small for its tag:
                                         the tag sits outside, in a large room, with a leader to (ex, ey)
  zone["label_at"], zone["label_text"]   working-space label of each zone on the electrical room view

Every symbol, at the size revit/py/b2_families.py draws it, and every piece of text, Arial at its sheet size
scaled to the view, is a box in model feet. Room tags go first, inside their room and clear of the symbols. Then
come the zone labels, panel tags, device tags, fire alarm labels and luminaire tags. Each goes to the clear spot
nearest its element; a tag that cannot sit next to its element gets a leader. Text never crosses a zone edge. A
text box that crosses a wall, or leaves its element's room, costs extra, so tags stay in the room where they can.
Anything still overlapping is counted in annot["conflicts"] (0 on every view when this was written).

Luminaire circuits (lighting plans): one PANEL/CIRCUIT label serves all luminaires of the same type and shading
in a room. Where they are on more than one circuit, and outside rooms, every luminaire carries its own label
(lighting note 4 in sheetset.py says the same).
Run from sheetset.py (python3 calcs/sheetset.py).
"""
import json
import math
import os
import re
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

# ------------------------------------------------------------------------------------------------ text sizes (points)
# Revit sizes text by its cap height and Arial's cap height is 0.716 em, so 3/32" text is set at 9.5 pt and 1/8" at
# 12.5 pt. The sizes below were measured on the exported set (drawings/SNW-E Electrical Drawing Set.pdf).
TAG_PT = 9.5          # tags and 3/32" text notes
TAG_H = 10.8          # height of a tag's text and its white mask, centred on the tag head
NOTE_H = 12.0         # a 3/32" text note line, hanging below its insertion point
ZONE_PT, ZONE_PITCH = 6.5, 7.5   # 1/16" zone labels
ROOM_PT = 12.5        # room tag: name in bold, number in a box
ROOM_WRAP = 108.0     # the room tag's name label is 1 1/2 in wide; longer names wrap
ROOM_PITCH = 14.7
ROOM_NAME_Y = (-0.5, 11.2)                 # last name line: bottom (descenders) and cap top, above the tag point
ROOM_NUM_BOX = (-27.0, -23.5, 27.0, -5.5)  # number box under the tag point
PAD = 1.5             # clear space kept around text
NEAR = 6.0            # gap between a tag and its symbol up to which no leader is drawn
RINGS = (PAD, 3.5, NEAR, 9.0, 13.0, 18.0, 24.0, 31.0, 40.0, 52.0, 66.0)
NOTE_RINGS = (PAD, 3.5, NEAR, 9.0, 13.0)   # text notes have no leader, so they stay close
WALL_COST = 25.0      # crossing a wall line, in points of extra distance
ROOM_COST = 30.0      # leaving the room the element is in
LEADER_COST = 12.0
ROOM_GAP = 2.5        # room names and numbers keep this much more clear space (4 pt in all), so they stand apart
LARGE_ROOM = 300.0    # sq ft: a room tag with a leader sits in a room at least this large (a corridor, the garage)

# Arial and Arial Bold advance widths (1/1000 em), standard AFM metrics
_W = dict(zip(" !\"&'(),-./:", (278, 278, 355, 667, 191, 333, 333, 278, 333, 278, 278, 278)))
_W.update({c: 556 for c in "0123456789"})
_W.update(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
                                              667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611)))
_W.update(zip("abcdefghijklmnopqrstuvwxyz", (556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
                                              556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500)))
_WB = dict(zip(" !\"&'(),-./:", (278, 333, 474, 722, 238, 333, 333, 278, 333, 278, 278, 333)))
_WB.update({c: 556 for c in "0123456789"})
_WB.update(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
                                               667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611)))
_WB.update(zip("abcdefghijklmnopqrstuvwxyz", (556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
                                               611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500)))


def text_w(s, size=TAG_PT, bold=False):
    """Width of one line of Arial text in points."""
    t = _WB if bold else _W
    return sum(t.get(ch, 611 if bold else 556) for ch in s) * size / 1000.0


def wrap(s, width, size=ROOM_PT, bold=True):
    lines, cur = [], ""
    for word in s.split():
        trial = (cur + " " + word).strip()
        if cur and text_w(trial, size, bold) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + ([cur] if cur else [])


# ------------------------------------------------------------------------------------------------ symbols (model ft)
# Local rectangles (x0, y0, x1, y1) before rotation, as b2_families.py draws them; family +Y faces the room.
LUMS = {"Type " + L["tag"]: L for L in json.load(open(os.path.join(DATA, "luminaires.json")))}
ROUND = {"B": 0.33, "E": 0.17, "H": 0.75, "J": 0.3, "L": 0.58}   # b2_families.py ROUND: round bodies, radius
WIRING = {"Duplex": (-0.4, 0.0, 0.4, 1.1), "GFCI": (-0.4, 0.0, 0.4, 1.4), "Controlled": (-0.5, 0.0, 0.5, 1.1),
          "Floor box": (-0.6, -0.6, 0.6, 0.6)}
CONTROL = {"Switch": (-0.2, 0.0, 0.2, 1.0), "Dimmer": (-0.3, 0.0, 0.3, 1.2), "LV station": (-0.4, 0.0, 0.4, 1.15),
           "Occupancy sensor": (-0.5, -0.5, 0.5, 0.5)}
FA_BOX = {"round": (-0.25, -0.25, 0.25, 0.25), "box_s": (-0.25, -0.15, 0.25, 0.15), "box_m": (-0.6, -0.15, 0.6, 0.15),
          "box_l": (-1.25, -0.25, 1.25, 0.25)}
FA_SHAPE = {"DD": "box_s", "WF": "box_s", "TS": "box_s", "STA": "box_s", "FACP": "box_l", "ANN": "box_m"}
EQUIP = {"SNW Panelboard 3PH": (1.67, 0.5), "SNW Panelboard 1PH": (1.25, 0.33), "SNW Switchboard MSB": (12.0, 3.0),
         "SNW Meter Center MC-R": (8.0, 1.0), "SNW Meter Center MC-C": (4.0, 1.0),
         "SNW Distribution Switchboard HDP": (6.0, 2.0), "SNW Central Lighting Inverter": (3.0, 2.0)}
# categories drawn in each kind of plan (b5_views.py HIDE) and the elements b5_views.py tags there
SHOWN = {"ltg": ("luminaire", "control", "panel"), "pwr": ("device", "load", "panel"), "fa": ("fa", "panel"),
         "room": ("luminaire", "control", "device", "load", "panel")}


def local_rect(e):
    f, t = e["family"], e["type"]
    if e["cat"] == "luminaire":
        mark = t.replace("Type ", "")
        if mark in ROUND:
            r = ROUND[mark]
            return (-r, -r, r, r)
        # the body hangs off the SNW Left and SNW Front reference planes (x -2, y -1), not the insertion point
        return (-2.0, -1.0, -2.0 + LUMS[t]["L"], -1.0 + LUMS[t]["W"])
    if f == "SNW Wiring Device":
        return WIRING.get(t, WIRING["Duplex"])
    if f == "SNW Lighting Control":
        return CONTROL.get(t, CONTROL["Switch"])
    if f == "SNW Fire Alarm Device":
        return FA_BOX[FA_SHAPE.get(t, "round")]
    if e["cat"] == "panel":
        w, dep = EQUIP.get(f, (1.67, 0.5))
        return (-w / 2, 0.0, w / 2, dep)
    return (-0.25, -0.25, 0.25, 0.25)          # SNW Load Connection


def corners(e, r):
    c, s = math.cos(e["rot"]), math.sin(e["rot"])
    return [(e["x"] + x * c - y * s, e["y"] + x * s + y * c) for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]),
                                                                          (r[0], r[3]))]


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


FACING = ("Duplex", "GFCI", "Controlled", "EVSE", "EV-capable box", "Disconnect")   # wall-snapped by place.py


def facing(e):
    """Unit normal into the room for panels and the devices place.py snaps to a wall face, else None (the
    equipment connections, junction boxes and motor connections keep rotation 0)."""
    if e["cat"] == "panel" or (e["cat"] == "device" and e["type"] in FACING):
        return (-math.sin(e["rot"]), math.cos(e["rot"]))
    return None


# ------------------------------------------------------------------------------------------------ geometry helpers
def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def grow(b, d):
    return (b[0] - d, b[1] - d, b[2] + d, b[3] + d)


def seg_hits_box(p, q, b):
    """Liang-Barsky: does segment pq touch box b?"""
    t0, t1 = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for pv, qv in ((-dx, p[0] - b[0]), (dx, b[2] - p[0]), (-dy, p[1] - b[1]), (dy, b[3] - p[1])):
        if abs(pv) < 1e-12:
            if qv < 0:
                return False
        else:
            t = qv / pv
            if pv < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def in_loops(x, y, loops):
    """Even-odd test over all loops, so holes count."""
    ins = False
    for lp in loops:
        n = len(lp)
        for i in range(n):
            x1, y1 = lp[i]
            x2, y2 = lp[(i + 1) % n]
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                ins = not ins
    return ins


def loop_segs(loops):
    out = []
    for lp in loops:
        for i in range(len(lp)):
            p, q = lp[i], lp[(i + 1) % len(lp)]
            if abs(p[0] - q[0]) + abs(p[1] - q[1]) > 1e-6:
                out.append((tuple(p), tuple(q)))
    return out


class Index:
    """Boxes and segments in a uniform grid, for quick overlap queries."""

    def __init__(self, cell):
        self.cell = cell
        self.cells = defaultdict(list)
        self.items = []

    def _span(self, b):
        c = self.cell
        return (range(int(math.floor(b[0] / c)), int(math.floor(b[2] / c)) + 1),
                range(int(math.floor(b[1] / c)), int(math.floor(b[3] / c)) + 1))

    def add(self, b, kind, owner, seg=None):
        i = len(self.items)
        self.items.append((b, kind, owner, seg))
        xs, ys = self._span(b)
        for gx in xs:
            for gy in ys:
                self.cells[(gx, gy)].append(i)

    def hits(self, b):
        seen = set()
        xs, ys = self._span(b)
        for gx in xs:
            for gy in ys:
                for i in self.cells.get((gx, gy), ()):
                    if i in seen:
                        continue
                    seen.add(i)
                    it = self.items[i]
                    if not overlap(it[0], b):
                        continue
                    if it[3] is not None and not seg_hits_box(it[3][0], it[3][1], b):
                        continue
                    yield it


# ------------------------------------------------------------------------------------------------ data
def _load(name):
    p = os.path.join(DATA, name)
    return json.load(open(p)) if os.path.exists(p) else None


def circuit_text(place):
    """PANEL/CIRCUIT text of each element key, as the device tags print it. The circuit numbers are the model's
    (data/qa_panels.json, written by b6_qa.py); where that file has no entry the length is estimated from the
    poles, which is all the placement needs."""
    qa = _load("qa_panels.json") or {"circuits": []}
    num = {(c["panel"], c["name"]): c["ckt"] for c in qa["circuits"]}
    out = {}
    for c in place["circuits"]:
        ck = num.get((c["panel"], c["desc"])) or ",".join(["88"] * max(1, int(c.get("poles", 1))))
        for k in c["keys"]:
            out[k] = (c["panel"], c["n"], "%s/%s" % (c["panel"], ck))
    return out


class View:
    """One plan view: obstacles, walls and the placement of its text."""

    def __init__(self, spec, place, rooms, ckt, zones):
        self.spec = spec
        self.kind = spec["kind"]
        self.level = spec["level"]
        self.k = spec["scale"] / 96.0
        self.s = spec["scale"] / 864.0               # model ft per sheet point
        x0, y0, x1, y1 = spec["crop"]
        self.crop = (x0, y0, x1, y1)
        m = 3.0 * self.s
        self.inner = (x0 + m, y0 + m, x1 - m, y1 - m)
        self.idx = Index(max(2.0, 24.0 * self.s))
        self.walls = Index(max(2.0, 24.0 * self.s))
        self.ckt = ckt
        self.out = dict(tags={}, labels={}, ckt={}, marks={}, rooms={})
        self.conflicts = []
        self.leaders = 0
        self.sym = {}
        self.tagged = []
        shown = SHOWN[self.kind]
        for e in place["elements"]:
            if e["level"] != self.level or e["cat"] not in shown or e["params"].get("Comments") == "SCHEDULE LOAD":
                continue
            b = bbox(corners(e, local_rect(e)))
            if not overlap(b, self.crop):
                continue
            self.sym[e["key"]] = b
            self.idx.add(grow(b, 0.5 * self.s), "sym", e["key"])
            if self.tags(e):
                self.tagged.append(e)
        self.rooms = [r for r in rooms if r["level"] == self.level]
        for r in self.rooms:
            for p, q in loop_segs(r["loops"]):
                self.walls.add(bbox([p, q]), "wall", r["number"], (p, q))
        self.zones = zones if self.kind == "room" else []
        for z in self.zones:
            pts = [tuple(p) for p in z["pts"]]
            for i in range(len(pts)):
                p, q = pts[i], pts[(i + 1) % len(pts)]
                self.idx.add(bbox([p, q]), "line", "zone:" + z["name"], (p, q))

    # b5_views.py tag rules
    def tags(self, e):
        x0, y0, x1, y1 = self.crop
        if not (x0 + 1 < e["x"] < x1 - 1 and y0 + 1 < e["y"] < y1 - 1):
            return None
        if e["cat"] == "panel":
            return "pnl"
        if e["cat"] == "luminaire" and self.kind in ("ltg", "room"):
            return "ltg"
        if e["cat"] in ("device", "load") and self.kind in ("pwr", "room") and \
                e["params"].get("Comments") != "SCHEDULE LOAD":
            return "dev"
        if e["cat"] == "fa" and self.kind == "fa":
            return "fa"
        return None

    # -------------------------------------------------------------------------------------------- checks
    def blocked(self, b, own=None):
        """Things a text box may not touch: text, symbols, zone edges. own: a symbol the box may sit inside."""
        for it in self.idx.hits(grow(b, PAD * self.s)):
            if it[1] == "sym" and it[2] == own:
                continue
            return True
        return False

    def overlap_score(self, b, own=None):
        sc = 0.0
        for bb, kind, owner, seg in self.idx.hits(grow(b, PAD * self.s)):
            if kind == "sym" and owner == own:
                continue
            if seg is not None:
                sc += 20.0
                continue
            w = max(0.0, min(b[2], bb[2]) - max(b[0], bb[0])) / self.s
            h = max(0.0, min(b[3], bb[3]) - max(b[1], bb[1])) / self.s
            sc += (3.0 if kind == "text" else 1.0) * (w * h + 5.0)
        return sc

    def leader_cost(self, p, q, own):
        """A leader from p to q that crosses other text or symbols costs extra."""
        c = 0.0
        for bb, kind, owner, seg in self.idx.hits(bbox([p, q])):
            if owner == own or seg is not None:
                continue
            if seg_hits_box(p, q, bb):
                c += 15.0 if kind == "text" else 4.0
        return c

    def wall_cost(self, b, home=None):
        """Extra cost of a text box that crosses a wall line, or that sits outside the element's room."""
        c = WALL_COST if any(True for _ in self.walls.hits(b)) else 0.0
        if home is not None and not in_loops((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, home["loops"]):
            c += ROOM_COST
        return c

    def in_view(self, b):
        i = self.inner
        return b[0] >= i[0] and b[1] >= i[1] and b[2] <= i[2] and b[3] <= i[3]

    # -------------------------------------------------------------------------------------------- element blocks
    def candidates(self, sym, hw, hh, normal, rings):
        """Block centres around a symbol box, cheapest first: (cost, gap, cx, cy)."""
        s = self.s
        cx0, cy0 = (sym[0] + sym[2]) / 2, (sym[1] + sym[3]) / 2
        out = []
        for g in rings:
            gg = g * s
            X0, X1 = sym[0] - gg - hw, sym[2] + gg + hw
            Y0, Y1 = sym[1] - gg - hh, sym[3] + gg + hh
            step = 3.0 * s
            nx = max(1, int(round((X1 - X0) / step)))
            ny = max(1, int(round((Y1 - Y0) / step)))
            pts = set()
            for i in range(nx + 1):
                x = X0 + (X1 - X0) * i / nx
                pts.add((round(x, 4), round(Y1, 4)))
                pts.add((round(x, 4), round(Y0, 4)))
            for j in range(ny + 1):
                y = Y0 + (Y1 - Y0) * j / ny
                pts.add((round(X0, 4), round(y, 4)))
                pts.add((round(X1, 4), round(y, 4)))
            for x, y in pts:
                vx, vy = x - cx0, y - cy0
                d = math.hypot(vx, vy) or 1.0
                ux, uy = vx / d, vy / d
                if normal is not None:
                    cosang = ux * normal[0] + uy * normal[1]
                    pen = (1.0 - cosang) * 6.0 + (20.0 if cosang < -0.3 else 0.0)
                else:
                    pen = (1.0 - uy) * 3.0                       # above first, as the old tags were
                cost = g + pen + (LEADER_COST if g > NEAR else 0.0)
                out.append((cost, g, x, y))
        out.sort()
        return out

    def home(self, sym):
        """The room the symbol is in (its centre), or None outside rooms."""
        cx, cy = (sym[0] + sym[2]) / 2, (sym[1] + sym[3]) / 2
        for r in self.rooms:
            if in_loops(cx, cy, r["loops"]):
                return r
        return None

    def place_block(self, sym, hw, hh, normal, rings=RINGS, own_inside=None, own=None):
        """Centre of a free hw x hh (half sizes, ft) box near a symbol: (cx, cy, leader, ok)."""
        best = None
        if own_inside is not None:                     # a label that fits inside its own symbol goes there
            b = (own_inside[0] - hw, own_inside[1] - hh, own_inside[0] + hw, own_inside[1] + hh)
            if self.in_view(b) and not self.blocked(b, own=own_inside[2]):
                return own_inside[0], own_inside[1], False, True
        home = self.home(sym)
        mid = ((sym[0] + sym[2]) / 2, (sym[1] + sym[3]) / 2)
        cands = self.candidates(sym, hw, hh, normal, rings)
        for cost, g, x, y in cands:
            if best is not None and cost >= best[0]:
                break
            b = (x - hw, y - hh, x + hw, y + hh)
            if not self.in_view(b) or self.blocked(b):
                continue
            c = cost + self.wall_cost(b, home)
            if g > NEAR:
                c += self.leader_cost(mid, (x, y), own)
            if best is None or c < best[0]:
                best = (c, x, y, g)
        if best is not None:
            return best[1], best[2], best[3] > NEAR, True
        # nothing clear: the spot with the least overlap among the near rings
        worst = None
        for cost, g, x, y in cands:
            if g > rings[min(len(rings) - 1, 3)]:
                continue
            b = (x - hw, y - hh, x + hw, y + hh)
            if not self.in_view(b):
                continue
            c = self.overlap_score(b) + cost
            if worst is None or c < worst[0]:
                worst = (c, x, y, g)
        if worst is None:
            cx, cy = (sym[0] + sym[2]) / 2, sym[3] + hh + PAD * self.s
            return cx, cy, False, False
        return worst[1], worst[2], worst[3] > NEAR, False

    def take(self, b, owner):
        self.idx.add(b, "text", owner)

    def tag_block(self, e, lines, normal=None, rings=RINGS):
        """Place a block of text lines for element e. lines: [(text, kind)] with kind 'tag' (centred on its head) or
        'note' (text note hanging from its insertion point). Returns the head/insertion point of each line."""
        s = self.s
        w = max(text_w(t) for t, _ in lines) + 1.0
        h = sum(TAG_H if kd == "tag" else NOTE_H for _, kd in lines)
        hw, hh = w * s / 2, h * s / 2
        own = None
        if e["cat"] == "panel" and len(lines) == 1:
            own = self.inside_own(e, hw, hh)
        cx, cy, leader, ok = self.place_block(self.sym[e["key"]], hw, hh, normal, rings, own, e["key"])
        self.take((cx - hw, cy - hh, cx + hw, cy + hh), e["key"])
        if not ok:
            self.conflicts.append(e["key"])
        if leader:
            self.leaders += 1
        pts, top = [], cy + hh
        for t, kd in lines:
            lh = (TAG_H if kd == "tag" else NOTE_H) * s
            pts.append((round(cx, 3), round(top - lh / 2 if kd == "tag" else top, 3)))
            top -= lh
        return pts, leader

    def inside_own(self, e, hw, hh):
        """Centre of a panel's body if the tag fits inside it with a margin, else None."""
        r = local_rect(e)
        m = 2.0 * self.s
        c, s_ = math.cos(e["rot"]), math.sin(e["rot"])
        lx, ly = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        cx, cy = e["x"] + lx * c - ly * s_, e["y"] + lx * s_ + ly * c
        for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)):
            u = dx * c + dy * s_ + lx                   # corner back in the body's own axes
            v = -dx * s_ + dy * c + ly
            if not (r[0] + m <= u <= r[2] - m and r[1] + m <= v <= r[3] - m):
                return None
        return (cx, cy, e["key"])

    # -------------------------------------------------------------------------------------------- rooms
    def room_boxes(self, r, x, y):
        s = self.s
        lines = wrap(r["name"], ROOM_WRAP)
        w = max(text_w(t, ROOM_PT, True) for t in lines)
        top = ROOM_NAME_Y[1] + ROOM_PITCH * (len(lines) - 1)
        name = (x - w / 2 * s, y + ROOM_NAME_Y[0] * s, x + w / 2 * s, y + top * s)
        b = ROOM_NUM_BOX
        num = (x + b[0] * s, y + b[1] * s, x + b[2] * s, y + b[3] * s)
        return name, num

    def room_ok(self, r, boxes):
        for b in boxes:
            if not self.in_view(b):
                return False
            for x, y in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])):
                if not in_loops(x, y, r["loops"]):
                    return False
            for it in self.walls.hits(b):
                if it[2] == r["number"]:
                    return False
        return True

    def grid_points(self, box, step, cx, cy):
        """Points of a step grid through (cx, cy) inside box, nearest (cx, cy) first."""
        i0, i1 = int(math.floor((box[0] - cx) / step)), int(math.ceil((box[2] - cx) / step))
        j0, j1 = int(math.floor((box[1] - cy) / step)), int(math.ceil((box[3] - cy) / step))
        pts = [(i * i + j * j, cx + i * step, cy + j * step) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]
        pts.sort()
        return [(x, y) for _, x, y in pts]

    def room_area(self, r):
        """The part of the room's extents that is in the view."""
        rb = bbox([p for lp in r["loops"] for p in lp])
        return (max(rb[0], self.inner[0]), max(rb[1], self.inner[1]), min(rb[2], self.inner[2]),
                min(rb[3], self.inner[3]))

    def room_inside(self, r):
        """Room tag point inside the room, clear of symbols and text: (x, y, ok). When no point is clear, the
        point with the least overlap (ok False)."""
        s = self.s
        px, py = r["pt"][0], r["pt"][1]
        fallback = None
        tried = 0
        for x, y in self.grid_points(self.room_area(r), 3.0 * s, px, py):
            boxes = self.room_boxes(r, x, y)
            if not self.room_ok(r, boxes):
                continue
            if not any(self.blocked(grow(b, ROOM_GAP * s)) for b in boxes):
                return x, y, True
            tried += 1
            if tried <= 600:
                sc = sum(self.overlap_score(b) for b in boxes) + math.hypot(x - px, y - py) / s * 0.2
                if fallback is None or sc < fallback[0]:
                    fallback = (sc, x, y)
        if fallback is not None:
            return fallback[1], fallback[2], False
        return px, py, False

    def room_leader(self, r):
        """For a room too small for its tag: a tag point in a large room next to it (a shaft, closet or stair
        would read as the tagged room), clear of walls, symbols and text, with the leader end at a clear point in
        the room: ((x, y), (end x, end y)) or None."""
        s = self.s
        px, py = r["pt"][0], r["pt"][1]
        d = 3.0 * s
        ends = [(x, y) for x, y in self.grid_points(self.room_area(r), 1.5 * s, px, py)[:2000]
                if in_loops(x, y, r["loops"]) and not self.blocked((x - d, y - d, x + d, y + d))]
        if not ends:
            return None
        large = [o for o in self.rooms if o is not r and o.get("area", 0) >= LARGE_ROOM]
        reach = 120.0 * s
        for x, y in self.grid_points((px - reach, py - reach, px + reach, py + reach), 3.0 * s, px, py):
            boxes = self.room_boxes(r, x, y)
            if not all(self.in_view(b) for b in boxes):
                continue
            pts = [(b[i], b[j]) for b in boxes for i in (0, 2) for j in (1, 3)]
            if not any(all(in_loops(qx, qy, o["loops"]) for qx, qy in pts) for o in large):
                continue
            if any(self.blocked(grow(b, ROOM_GAP * s)) or any(True for _ in self.walls.hits(b)) for b in boxes):
                continue
            # leader end: a clear point in the room whose leader crosses no symbol or text, near the room point
            best = None
            for ex, ey in ends[:400]:
                hit = sum(1 for bb, kind, owner, seg in self.idx.hits(bbox([(x, y), (ex, ey)]))
                          if seg is None and seg_hits_box((x, y), (ex, ey), bb))
                c = hit * 1000.0 + (math.hypot(ex - px, ey - py) + math.hypot(ex - x, ey - y)) / s * 0.5
                if best is None or c < best[0]:
                    best = (c, ex, ey)
            return (x, y), (best[1], best[2])
        return None

    # -------------------------------------------------------------------------------------------- zones
    def place_zone_label(self, z):
        s = self.s
        name, rest = z["label"].split(" WORKING SPACE ", 1)
        lines = [name, "WORKING SPACE"] + rest.split(" x ")
        w = max(text_w(t, ZONE_PT) for t in lines) + 1.0
        h = ZONE_PITCH * len(lines) + 1.0
        hw, hh = w * s / 2, h * s / 2
        poly = [tuple(p) for p in z["pts"]]
        cx0 = sum(p[0] for p in poly) / len(poly)
        cy0 = sum(p[1] for p in poly) / len(poly)
        best = None
        for x, y in self.grid_points(bbox(poly), 1.5 * s, cx0, cy0):
            b = (x - hw, y - hh, x + hw, y + hh)
            if not self.in_view(b):
                continue
            inside = all(in_loops(a, c, [poly]) for a, c in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])))
            if not inside or self.blocked(b):
                continue
            best = (x, y)
            break
        ok = best is not None
        if not ok:
            best = (cx0, cy0)
            self.conflicts.append("zone:" + z["name"])
        x, y = best
        self.take((x - hw, y - hh, x + hw, y + hh), "zone:" + z["name"])
        z["label_at"] = [round(x, 3), round(y + hh - 0.5 * s, 3)]
        z["label_text"] = "\n".join(lines)

    # -------------------------------------------------------------------------------------------- the view
    def crowd(self, e, pool):
        r = 10.0 * self.k
        return sum(1 for o in pool if abs(o["x"] - e["x"]) < r and abs(o["y"] - e["y"]) < r)

    def place_rooms(self):
        """Room tags: first every tag that fits in its own room, then the rest outside with a leader."""
        x0, y0, x1, y1 = self.crop
        later = []
        for r in sorted(self.rooms, key=lambda r_: r_["area"]):
            if not (x0 < r["pt"][0] < x1 and y0 < r["pt"][1] < y1):
                continue
            x, y, ok = self.room_inside(r)
            if not ok:
                later.append((r, x, y))
                continue
            for b in self.room_boxes(r, x, y):
                self.take(grow(b, ROOM_GAP * self.s), "room:" + r["number"])
            self.out["rooms"][r["number"]] = [round(x, 3), round(y, 3)]
        for r, x, y in later:
            lead = self.room_leader(r)
            if lead is None:
                self.conflicts.append("room:" + r["number"])
                self.out["rooms"][r["number"]] = [round(x, 3), round(y, 3)]
            else:
                (x, y), end = lead              # [head x, head y, leader end x, leader end y]
                self.out["rooms"][r["number"]] = [round(x, 3), round(y, 3), round(end[0], 3), round(end[1], 3)]
                self.leaders += 1
            for b in self.room_boxes(r, x, y):
                self.take(grow(b, ROOM_GAP * self.s), "room:" + r["number"])

    def run(self):
        self.place_rooms()                   # first: a room tag can go anywhere in its room, a tag only near its element
        for z in self.zones:
            self.place_zone_label(z)
        els = sorted(self.tagged, key=lambda e: (-self.crowd(e, self.tagged), e["key"]))
        for e in [e for e in els if e["cat"] == "panel"]:
            (pt,), lead = self.tag_block(e, [(e["params"]["panel_name"], "tag")], facing(e))
            self.out["tags"][e["key"]] = [pt[0], pt[1], int(lead)]
        for e in [e for e in els if e["cat"] in ("device", "load")]:
            lab = self.ckt.get(e["key"], ("", 0, "/"))[2]
            lines = [(lab, "tag")]
            mark = ev_mark(e)
            if mark:
                lines.append((mark, "note"))
            pts, lead = self.tag_block(e, lines, facing(e))
            self.out["tags"][e["key"]] = [pts[0][0], pts[0][1], int(lead)]
            if mark:
                self.out["marks"][e["key"]] = [pts[1][0], pts[1][1], mark]
        for e in [e for e in els if e["cat"] == "fa"]:
            (pt,), _ = self.tag_block(e, [(e["type"], "note")], None, NOTE_RINGS)
            self.out["labels"][e["key"]] = [pt[0], pt[1]]
        lums = [e for e in els if e["cat"] == "luminaire"]
        labelled = self.circuit_labels(lums) if self.kind == "ltg" else {}
        rest = []
        for e in lums:
            if e["key"] in labelled:
                pts, lead = self.tag_block(e, [(e["type"].replace("Type ", ""), "tag"), (labelled[e["key"]], "note")])
                self.out["tags"][e["key"]] = [pts[0][0], pts[0][1], int(lead)]
                self.out["ckt"][e["key"]] = [pts[1][0], pts[1][1], labelled[e["key"]]]
            else:
                rest.append(e)
        for e in rest:
            (pt,), lead = self.tag_block(e, [(e["type"].replace("Type ", ""), "tag")])
            self.out["tags"][e["key"]] = [pt[0], pt[1], int(lead)]
        self.out["conflicts"] = len(self.conflicts)
        self.out["conflict_keys"] = sorted(self.conflicts)[:40]
        self.out["leaders"] = self.leaders
        return self.out

    def room_of(self, x, y):
        for r in self.rooms:
            if in_loops(x, y, r["loops"]):
                return r["number"]
        return None

    def circuit_labels(self, lums):
        """Luminaire key -> PANEL/CIRCUIT text for the luminaires that carry a circuit label (module docstring)."""
        groups = defaultdict(list)
        for e in lums:
            if e["key"] not in self.ckt:
                continue
            em = int(e["params"].get("SNW_Emergency", 0))
            groups[(self.room_of(e["x"], e["y"]), e["type"], em)].append(e)
        out = {}
        for (room, _, _), members in groups.items():
            cks = {self.ckt[e["key"]][:2] for e in members}
            if room is None or len(cks) > 1:
                for e in members:
                    out[e["key"]] = self.ckt[e["key"]][2]
                continue
            # one label for the group: the luminaire nearest the group's middle that has room for it
            mx = sum(e["x"] for e in members) / len(members)
            my = sum(e["y"] for e in members) / len(members)
            order = sorted(members, key=lambda e: (math.hypot(e["x"] - mx, e["y"] - my), e["key"]))
            text = self.ckt[order[0]["key"]][2]
            s = self.s
            hw = (max(text_w(text), text_w("X")) + 1.0) * s / 2
            hh = (TAG_H + NOTE_H) * s / 2
            pick = order[0]
            for e in order[:12]:
                cands = self.candidates(self.sym[e["key"]], hw, hh, None, RINGS[:3])
                if any(self.in_view(b) and not self.blocked(b) for b in
                       ((x - hw, y - hh, x + hw, y + hh) for _, _, x, y in cands[:60])):
                    pick = e
                    break
            out[pick["key"]] = text
        return out


def ev_mark(e):
    """Second line under an EV tag, as the E-001 legend marks them: EV (EVSE) or EVC (EV-capable) and the space."""
    if e["type"] not in ("EVSE", "EV-capable box"):
        return None
    m = re.search(r"space (P\d+)", e["params"].get("SNW_DeviceNote", ""))
    return ("EV " if e["type"] == "EVSE" else "EVC ") + (m.group(1) if m else "")


def place(out):
    """Add "annot" to every plan view of the sheet set (sheetset.py OUT) and label points to its zones."""
    place_ = json.load(open(os.path.join(DATA, "place.json")))
    arch = json.load(open(os.path.join(DATA, "export_Architectural.json")))
    rooms = [r for r in arch["rooms"] if r.get("loops") and r.get("area", 0) > 0]
    ckt = circuit_text(place_)
    summary = []
    for spec in out["views"]:
        v = View(spec, place_, rooms, ckt, out.get("zones", []))
        spec["annot"] = v.run()
        summary.append("%s %d tags %d rooms %d leaders %d conflicts" % (
            spec["name"].split()[0], len(spec["annot"]["tags"]) + len(spec["annot"]["labels"]),
            len(spec["annot"]["rooms"]), spec["annot"]["leaders"], spec["annot"]["conflicts"]))
    return summary
