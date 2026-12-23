"""Tag, room tag and label placement for the plan views -> data/sheetset.json (each view's "annot").

revit/py/b5_views.py used to put every tag at a fixed offset from its element and every room tag at the room's
location point, with no check for collisions. Tags printed over symbols, room names and each other. The points
are now worked out here, where they can be checked without Revit, and b5_views.py reads them:

  annot["tags"]   {key: [x, y, leader]}  head of the luminaire, panel and device tags (leader 1 = draw a leader)
  annot["labels"] {key: [x, y(, text)]}  fire alarm type label (text note, top centre); text where it is more than
                                         the type: an amber CO strobe with its rating, "STA 15cd" (or two lines)
  annot["ckt"]    {key: [x, y, text]}    luminaire PANEL/CIRCUIT label (text note, top centre) under the type tag,
                                         or over it where the tag has a leader down to its luminaire. text is the
                                         circuit in data/qa_panels.json, "" where that file does not have it yet.
                                         b5_views.py prints the circuit the model gives the luminaire, never text.
  annot["marks"]  {key: [x, y, text]}    line under (or over) a device tag (dev_mark): EV or EVC and the parking
                                         space, SIGN (sign outlet) or SW (show-window receptacle)
  annot["rooms"]  {number: [x, y]}       linked room tag point; [x, y, ex, ey] for a room too small for its tag:
                                         the tag sits outside, in a large room, with a leader to (ex, ey)
  zone["label_at"], zone["label_text"]   working-space label of each zone on the electrical room view

Every symbol, at the size revit/py/b2_families.py draws it, and every piece of text, Arial at its sheet size
scaled to the view, is a box in model feet. A view shows the elements and rooms of its level and of its "also"
levels (b5_views.py tags them all). Room tags go first, inside their room and clear of the symbols, where they can
ROOM_SYM from them (the space next to a symbol is for its own tag), and never over a wall of the linked plan, a door
leaf and its swing or a stair (a room of the export is a whole unit, with no partitions and no stairs, so a spot
clear of the room's own boundary could still be on the bathroom wall or the loft stair inside it). Then come the
zone labels, panel tags, device tags, fire alarm labels and luminaire tags. Each goes to the cheapest clear spot near
its element; a tag that cannot sit next to its element gets a leader. Text never crosses a zone edge. Extra costs keep
text where it reads:
  - a text box that crosses a room boundary or leaves its element's room (WALL_COST, ROOM_COST);
  - a line of text over a wall of the linked plan, as calcs/walls.py draws its band from the exported wall lines
    and widths (BAND_COST), over a door leaf and its swing (DOOR_COST), or across a column grid line (GRID_COST);
  - a block with no leader nearer another symbol than its own (AMBIG_COST for a luminaire's type letter, tested
    against the other luminaires and panels; AMBIG_DEV for a device, panel or fire alarm block, against every other
    symbol, box to box). A symbol whose tag reads the same does not count, unless a luminaire's type letter is
    nearer it than its own body (the kitchen D2 of ltg:102:4 under ltg:102:3 on E-102.1). A device block that
    another symbol is as near to (within AMBIG_MARGIN) reads as the one nearer its middle (the K1 and K2 circuits on
    E-202.4), and one that sits between its own symbol and another must be BETWEEN_MARGIN nearer its own (the K4 and
    K10 circuits on E-202.4). A fire alarm label never has a leader, so it must be FA_MARGIN nearer its own device
    than any other symbol (the WF label between the flow and tamper switches on E-301), and an amber CO strobe label
    STA_MARGIN nearer its own strobe than one of another rating (fa:86 by toilet room 108A on E-302.4);
  - a luminaire block with a leader whose text sits by a luminaire of its type on another circuit or shading as a
    tag with no leader sits by its own (AMBIG_COST: the cafe 101 H / KP-101/1 label over the shaded LP-EM pendant
    on E-102.1);
  - a leader that lands on a side of its element's box at less than FLAT_LEADER degrees to it (LEADER_FLAT: K2's
    leader along the east edge of its box on E-202.4), where that side is FLAT_SIDE or longer on the sheet.
A spot where a line of text would sit on one text line with another text (SAME_GAP), or straight above or below
another text, closer than COL_GAP and sharing COL_SHARE of the narrower width, is not used: the two would read as
one string or one block (the exit labels beside the track wattages in Retail 108 and 109, the Utility 107 exit label
in line with a troffer tag, the exit:31 label stacked on the ext:ent:13 tag on E-102). Room tags and zone labels are
only kept off the text lines of the others. What is still left over a wall, a door swing or ambiguous is listed in
annot["on_walls"], annot["on_doors"] and annot["ambiguous"]; a device, load or panel block outside its element's room,
or whose leader runs across a wall of the linked plan, and a fire alarm label outside the room its device is in or
mounted on, or across a wall from its device, in annot["astray"] (View.astray: the cafe receptacle tags of E-202.1 sat
beyond the storefront and across the restroom corridor walls, the tamper switch labels of stair S3 across its walls,
the kitchen 102 CO and STA labels across the island partition from their devices on E-302.2; when this was written
only dev:231 on E-204.2 was left, the heat pump air handler in a loft closet too small for its tag). A block is placed
astray only where its room has no clear spot.

A leader is modelled as Revit draws a straight attached leader: from the end of the tag line nearest the element,
at the tag head, to the element (its insertion point or its symbol centre; both are tested). Revit ends it at the
middle of the side of the element's box nearest the tag head (View.leader_end), and the angle at which it lands there
is tested (flat_leader). A spot whose leader
would cross text is not used. A leader through another symbol or across another leader costs extra; one through
another luminaire is used only when the block is LUM_CLEAR or more from that luminaire (else the block sits on it
and reads as its label) and costs LEADER_LUM. Where the element is below a two-line block, the note line can go on
top, so the leader leaves the tag line clear of it. Once placed, a leader is an obstacle for the text placed after
it. Anything still overlapping, or a leader still crossing text, is counted in annot["conflicts"] (0 on every view
when this was written). Each view is placed twice, most crowded elements first and least crowded first. A run that
leaves blocks over a wall, a door swing, ambiguous or astray is run again with those placed first (RETRIES). While
the best run still leaves any, or has a leader across another leader or through another symbol, the view is run in
up to SHUFFLES shuffled orders, each both ways, with what the best run placed first still first (fixed seeds, so
every build gives the same result; on E-202 this takes the crossings out of the leaders of the kitchen and cafe tags
that the reruns keep off the walls and door swings), and in ASTRAY_SHUFFLES more while a block is still astray. A
block still astray may have lost its spots to the tag of its own room, placed first: all of that is run again with
that room tag kept 1 ft farther from the element than the best run put it, then 2 ft, up to ROOM_AWAY ft, until a run
is clean (the cafe 101 tag beside the sign outlet of door 101D on E-202.1, whose tag went out to pocket park 104). The
best run is kept (View.score: what is left over first, a block astray at ASTRAY_COST, then crossing leaders, leaders
through symbols, flat leaders, the leaders' count and length, and the cost of the blocks).

Luminaire circuits (lighting plans): one PANEL/CIRCUIT label serves all luminaires of the same type and shading
in a room. Where they are on more than one circuit, and outside rooms, every luminaire carries its own label
(lighting note 4 in sheetset.py says the same). The label goes with the luminaire nearest the group's middle whose
block, when its turn comes, sits next to it with no leader and nothing left over (View.carrier). Device tags and
circuit labels are sized for two-digit circuit numbers, so they still fit when a rebuilt model numbers its circuits
differently from data/qa_panels.json.
Run from sheetset.py (python3 calcs/sheetset.py).
"""
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import walls as WL  # noqa: E402  wall bands and door swings of the linked plans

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
WALL_COST = 25.0      # crossing a room boundary line, in points of extra distance
ROOM_COST = 30.0      # leaving the room the element is in
LEADER_COST = 12.0
LEADER_SYM = 30.0     # a leader through another symbol (the leader of exit:12 on E-102 through the LV station of 105)
LEADER_CROSS = 8.0    # a leader across another leader
LEADER_LUM = 30.0     # a leader through another luminaire, its block LUM_CLEAR or more from it
LUM_CLEAR = 24.0      # points
PEN_SIDE = 1.0        # a luminaire block off square above or below its symbol (the shorter leader)
AMBIG_COST = 45.0     # a luminaire block with no leader nearer another luminaire or panel than its own (reads as its)
AMBIG_MARGIN = 1.0    # points: how much nearer the other symbol must be
AMBIG_DEV = 60.0      # a device, panel or fire alarm block with no leader nearer another symbol than its own
BETWEEN_MARGIN = 2.5  # points: a device block that sits between its own symbol and another one (the two on opposite
#                       sides of its middle) is this much nearer its own, or it reads as either's (K4, K10 on E-202.4)
FA_MARGIN = 6.0       # points: a fire alarm label (it never has a leader) is this much nearer its own device than any
#                       other symbol, so a WF label between the flow and tamper switches is not read as the TS's
STA_MARGIN = 9.0      # points: an amber CO strobe label is this much nearer its own strobe than a strobe of another
#                       rating ('STA 95cd' of fa:86 level with the 15 cd strobe of toilet room 108A on E-302.4)
FLAT_LEADER = 10.0    # degrees: a leader that lands on a face of its element's box closer than this to parallel with it
LEADER_FLAT = 45.0    # costs this much: leader and face read as one line (K2's leader on E-202.4, 1.5 degrees off the
#                       east edge of the box). Revit ends an attached leader at the middle of the side of the element's
#                       box nearest the tag head (leader_end; every leader of the trial-5 set lands so)
FLAT_SIDE = 3.0       # points: a side shorter than this on the sheet cannot read as one line with a leader (the end of
#                       an exit sign at 1/8 in scale, 1.5 pt: exit:1's leader comes in at 11 degrees to it on E-102.1)
PEN_BELOW = 3.0       # PEN_SIDE for a luminaire block below its symbol with no leader: square under it before the
#                       corners (the two-line block of ltg:102:4 on E-102.1 took the corner under ltg:102:3, cheaper
#                       than the spot under its own body); not where the block's middle half spans the symbol's centre
#                       line (it reads as under it). Device tags and fire alarm labels keep PEN_SIDE: square under its
#                       box, K3's 70-point circuit on E-202.4 slid west onto the plumbing fixture at the wall
GRID_COST = 8.0       # a line of text across a column grid line (the X of exit:5 on E-101)
BAND_COST = 150.0     # a line of text over a wall of the linked plan (calcs/walls.py: the wall's band, not only the
DOOR_COST = 150.0     # room boundary) or over a door leaf and its swing, which its mask would blank or the wall cross:
#                       more than any clear spot in the rings costs, so such a spot is only used when none is clear
SAME_GAP = 12.0       # points: two texts on one text line closer than this read as one string ("F LP-EM/23")
SAME_V = 0.35         # share of the lower line's height that two lines must have in common to be on one text line
COL_GAP = 6.0         # points: a line straight above or below another text closer than this reads as one block with it
COL_SHARE = 0.5       # share of the narrower width two lines must have in common to stand in one column
RETRIES = 3           # placement runs per view with the elements left over placed first (place())
ASTRAY_COST = 300.0   # View.score: a device, load or panel block outside its element's room or with a leader across a
#                       wall band (left["astray"]); under the 1000 of a block over a wall, a door swing, ambiguous or in
#                       a conflict, so a run never keeps a tag in the room at the price of one of those
ASTRAY_END = 0.3      # ft of a leader at its element's end not tested against the wall bands (a wall device's symbol
#                       stands against its wall)
SHUFFLES = 12         # shuffled element orders per view, each run both ways, while the best run is not clean (place())
ASTRAY_SHUFFLES = 12  # more of them while the best run still leaves a block astray (the cafe receptacles of E-202.1,
#                       nine 4.4 ft apart along the storefront, whose tags take two rows: clean at the 13th seed)
SHUFFLE = 6.0         # how far a shuffle moves an element in the crowd order (crowd counts plus 0 to SHUFFLE)
# the finer search (place(): refine) of a view whose best run still leaves trouble: rings between those of RINGS and
# spots every FINE_STEP points along each ring, not every 3 (the exit:25 block on E-102, between the storefront wall
# of Retail 105, its vestibule door swing and the edge of the view, where no spot of the coarser grid fits), and a
# leader across another leader costs FINE_CROSS, what View.score charges for it, not LEADER_CROSS
FINE_RINGS = (PAD, 2.5, 3.5, 4.75, NEAR, 7.5, 9.0, 11.0, 13.0, 15.5, 18.0, 21.0, 24.0, 27.5, 31.0, 35.5, 40.0, 46.0,
              52.0, 59.0, 66.0)
FINE_STEP = 1.0
FINE_CROSS = 30.0
OFF_VIEW = 3.0        # ft in front of a wall device or panel: a point outside the crop means it faces a room off the view
LEADER_GAP = 0.5      # clear space a leader keeps from text
ROOM_SYM = 18.0       # points: room tags keep this far from symbols where the room has a spot that does
ROOM_AWAY = 8         # ft: a room tag is moved up to this much farther from a block of its room left astray (place())
ROOM_GAP = 2.5        # room names and numbers keep this much more clear space (4 pt in all), so they stand apart
LARGE_ROOM = 300.0    # sq ft: a room tag with a leader sits in a room at least this large (a corridor, the garage)
SPIRAL_R = 3.1        # ft: the spiral stairs of the two-story units (204, 406) are not in the export, only their centre
                      # pole, a small round hole in the room's boundary; room tags keep this far from such a hole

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
LC_RCPT = {"Special purpose receptacle": (-0.4, 0.0, 0.4, 1.0)}   # SNW Load Connection types drawn as a receptacle
CONTROL = {"Switch": (-0.2, 0.0, 0.2, 1.0), "Dimmer": (-0.3, 0.0, 0.3, 1.2), "LV station": (-0.4, 0.0, 0.4, 1.15),
           "Occupancy sensor": (-0.5, -0.5, 0.5, 0.5), "Photosensor": (-0.45, -0.45, 0.45, 0.45)}
FA_BOX = {"round": (-0.25, -0.25, 0.25, 0.25), "box_s": (-0.25, -0.15, 0.25, 0.15), "box_m": (-0.6, -0.15, 0.6, 0.15),
          "box_l": (-1.25, -0.25, 1.25, 0.25)}
FA_SHAPE = {"DD": "box_s", "WF": "box_s", "TS": "box_s", "STA": "box_s", "MM": "box_s", "RM": "box_s", "FACP": "box_l",
            "ANN": "box_m", "NPS": "box_m"}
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
    if t in LC_RCPT:
        return LC_RCPT[t]
    return (-0.25, -0.25, 0.25, 0.25)          # SNW Load Connection


def corners(e, r):
    c, s = math.cos(e["rot"]), math.sin(e["rot"])
    return [(e["x"] + x * c - y * s, e["y"] + x * s + y * c) for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]),
                                                                          (r[0], r[3]))]


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


FACING = ("Duplex", "GFCI", "Controlled", "EVSE", "EV-capable box", "Disconnect",
          "Special purpose receptacle")                                                # wall-snapped by place.py


def facing(e):
    """Unit normal into the room for panels and the devices place.py snaps to a wall face, else None (the
    equipment connections, junction boxes and motor connections stand free). A device that place.py marks as on a
    wall (params wall: devices.py gave it a facing, as the unit 405 cooktop and water heater boxes) faces its room
    too, whatever its rotation, so its tag sits on the room side."""
    if e["cat"] == "panel" or (e["cat"] == "device" and (e["type"] in FACING or e["params"].get("wall"))):
        return (-math.sin(e["rot"]), math.cos(e["rot"]))
    return None


# ------------------------------------------------------------------------------------------------ geometry helpers
def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def grow(b, d):
    return (b[0] - d, b[1] - d, b[2] + d, b[3] + d)


def box_gap(a, b):
    """Distance between two boxes (0 when they touch or overlap)."""
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0.0), max(a[1] - b[3], b[1] - a[3], 0.0))


def pt_box(x, y, b):
    """Distance from a point to a box (0 inside it)."""
    return math.hypot(max(b[0] - x, 0.0, x - b[2]), max(b[1] - y, 0.0, y - b[3]))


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


def segs_cross(p, q, a, b):
    """Do segments pq and ab cross (touching at an end counts)?"""
    def side(o, u, w):
        v = (u[0] - o[0]) * (w[1] - o[1]) - (u[1] - o[1]) * (w[0] - o[0])
        return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)

    def on(o, u, w):
        return min(o[0], u[0]) - 1e-9 <= w[0] <= max(o[0], u[0]) + 1e-9 and \
            min(o[1], u[1]) - 1e-9 <= w[1] <= max(o[1], u[1]) + 1e-9

    d1, d2, d3, d4 = side(a, b, p), side(a, b, q), side(p, q, a), side(p, q, b)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return True
    return (d1 == 0 and on(a, b, p)) or (d2 == 0 and on(a, b, q)) or (d3 == 0 and on(p, q, a)) or \
        (d4 == 0 and on(p, q, b))


def clip_seg(p, q, c):
    """The stretch of segment pq inside the convex polygon c, as (t0, t1) along it (0 at p, 1 at q), or None when it
    stays outside or only touches it."""
    n = len(c)
    sg = 1.0 if sum(c[i][0] * c[(i + 1) % n][1] - c[(i + 1) % n][0] * c[i][1] for i in range(n)) > 0 else -1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for i in range(n):
        a, b = c[i], c[(i + 1) % n]
        nx, ny = -(b[1] - a[1]) * sg, (b[0] - a[0]) * sg          # inward normal of the edge
        num = (p[0] - a[0]) * nx + (p[1] - a[1]) * ny
        den = dx * nx + dy * ny
        if abs(den) < 1e-12:
            if num < 0:
                return None
            continue
        t = -num / den
        if den > 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return None
    return t0, t1


def leader_segs(tag_box, ends):
    """A tag leader as Revit draws a straight attached leader: from the end of the tag line nearest the element, at
    the tag head height, to the element. Both ends of the tag line where the element is under or over it. ends: the
    points the leader may run to (the insertion point and the symbol centre)."""
    hy = (tag_box[1] + tag_box[3]) / 2
    segs = []
    for q in ends:
        if q[0] < tag_box[0]:
            starts = [(tag_box[0], hy)]
        elif q[0] > tag_box[2]:
            starts = [(tag_box[2], hy)]
        else:
            starts = [(tag_box[0], hy), (tag_box[2], hy)]
        segs.extend((p, tuple(q)) for p in starts)
    return segs


def tag_line(boxes, order):
    """The box of the tag line of a block (boxes of its lines in order, top first), else of its first line."""
    kinds = [kd for _, kd in order]
    return boxes[kinds.index("tag")] if "tag" in kinds else boxes[0]


def centre(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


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
    """{element key: (panel, n, text, exact, size)}. text is PANEL/CIRCUIT as the device tags print it, with the
    circuit numbers of the last model read (data/qa_panels.json, written by b6_qa.py; exact True), found by the load
    name of the panel schedules, breaker type included ("Lighting 1 [AFCI]"). Where that file
    has no entry, text is an estimate from the poles ("88" each, exact False). size is the text that sizes the boxes:
    text with every circuit number set to two digits, so a box fits the numbers of a rebuilt model too (circuit
    numbers stay under 100 and Arial digits are all one width). Only b5_views.py prints circuits, as the model
    gives them."""
    qa = _load("qa_panels.json") or {"circuits": []}
    num = {(c["panel"], c["name"]): c["ckt"] for c in qa["circuits"]}
    out = {}
    for c in place["circuits"]:
        ck = num.get((c["panel"], c.get("name", c["desc"])))
        exact = bool(ck)
        if not exact:
            ck = ",".join(["88"] * max(1, int(c.get("poles", 1))))
        text = "%s/%s" % (c["panel"], ck)
        size = "%s/%s" % (c["panel"], re.sub(r"\d+", "88", ck))
        for k in c["keys"]:
            out[k] = (c["panel"], c["n"], text, exact, size)
    return out


class View:
    """One plan view: obstacles, walls and the placement of its text."""

    def __init__(self, spec, place, rooms, ckt, zones, tracks=(), doors=(), grids=(), daylight=(), hoods=()):
        self.spec = spec
        self.kind = spec["kind"]
        self.level = spec["level"]
        # the levels whose elements and rooms the view shows: its own and the "also" levels (E-102.4: M1 and L2)
        self.levels = {spec["level"]} | set(spec.get("also", ()))
        self.k = spec["scale"] / 96.0
        self.s = spec["scale"] / 864.0               # model ft per sheet point
        x0, y0, x1, y1 = spec["crop"]
        self.crop = (x0, y0, x1, y1)
        m = 3.0 * self.s
        self.inner = (x0 + m, y0 + m, x1 - m, y1 - m)
        self.idx = Index(max(2.0, 24.0 * self.s))     # what text may not touch: text blocks, symbols, lines
        self.tidx = Index(max(2.0, 24.0 * self.s))    # each placed line of text, for the leader checks
        self.walls = Index(max(2.0, 24.0 * self.s))
        self.ckt = ckt
        self.out = dict(tags={}, labels={}, ckt={}, marks={}, rooms={})
        self.conflicts = []
        self.left = dict(on_walls=[], on_doors=[], ambiguous=[], astray=[])
        self.last_cost = self.cost = 0.0        # cost of the last block placed, and of all of them (score)
        self.leaders = 0
        self.leader_list = []                   # (owner, segments, own line boxes the leader must not cross)
        self.flat = []                          # the blocks whose leader lands along a side of their element (score)
        self.sym = {}
        self.room_away = {}                     # room number: (x, y, d), its tag point d or more from (x, y) (place())
        self.fine = set()                       # elements whose blocks get the finer search (run; place(): refine)
        self.ident = {}                         # what each element's tag reads (ambiguity test in place_block)
        self.shade = {}                         # luminaires: 1 shaded (emergency), 0 not (nearer_other, leadered)
        self.lum_box = set()                    # luminaire symbol boxes: PEN_BELOW at a corner below one (candidates)
        self.front = {}                         # wall-mounted fire alarm devices: a point 0.5 ft in front (astray)
        self.groups = {}                        # circuit label carrier: the members of its group in order (carrier)
        self.tagged = []
        self.off_view = []                      # wall devices and panels left untagged: they face a room off the view
        shown = SHOWN[self.kind]
        for e in place["elements"]:
            if e["level"] not in self.levels or e["cat"] not in shown or \
                    e["params"].get("Comments") == "SCHEDULE LOAD":
                continue
            b = bbox(corners(e, local_rect(e)))
            if not overlap(b, self.crop):
                continue
            self.sym[e["key"]] = b
            # an amber CO strobe reads with its rating ("STA 15cd"): strobes of different ratings do not read the same
            self.ident[e["key"]] = (e["cat"], e["type"] if e["cat"] in ("luminaire", "fa") else None,
                                    e["params"].get("panel_name") if e["cat"] == "panel" else None,
                                    tuple(ckt[e["key"]][:2]) if e["key"] in ckt else None,
                                    e["params"].get("cd") if e["cat"] == "fa" else None)
            if e["cat"] == "luminaire":
                self.shade[e["key"]] = int(e["params"].get("SNW_Emergency", 0) or 0)
                self.lum_box.add(b)
            if e["cat"] == "fa" and e["params"].get("wall"):
                self.front[e["key"]] = (e["x"] - 0.5 * math.sin(e["rot"]), e["y"] + 0.5 * math.cos(e["rot"]))
            self.idx.add(grow(b, 0.5 * self.s), "sym", e["key"])
            if self.tags(e):
                self.tagged.append(e)
            elif self.tags(e, off_view_rule=False):
                self.off_view.append(e["key"])
        self.rooms = [r for r in rooms if r["level"] in self.levels]
        # an amber CO strobe in a toilet room off its room (place.py: params encl, the toilet room's door; place.json
        # sta_rooms boxes, the plan box of its floor), which is no room of the export: that toilet room is the room
        # its label keeps to (place_block), not the room on the far side of the wall. So too the luminaires and
        # controls of the rooms with no room element that the lighting design lights (place.json pockets: their
        # outlines; lighting.py pocket_rooms)
        boxes = {k: [[(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]]
                 for r in place.get("sta_rooms", {}).values() for k, b in r.get("boxes", {}).items()}
        for k, pk in place.get("pockets", {}).items():
            boxes.setdefault(k, [[(p[0], p[1]) for p in lp] for lp in pk["loops"]])
        self.encl_of = {e["key"]: dict(number=e["params"]["encl"], level=e["level"], loops=boxes[e["params"]["encl"]])
                        for e in place["elements"] if e["key"] in self.sym and e["params"].get("encl") in boxes}
        # those rooms on this view (number, outline loops, plan box, toilet room): a block in one that is not its
        # element's room costs ROOM_COST more (wall_cost), as one outside its element's room does, and a toilet room
        # takes no block but its own (place_block: foreign_toilet), so it never reads as the place of another
        # element. On E-102.1, with the cafe's secondary daylight zone label on the cafe floor and its leaders up
        # past the foot of the cafe stair, the tag of the stair light had taken toilet room 101B and put the toilet
        # room's own tag out in the cafe; the stair light and closet 101A's light, too small a room for its tag, now
        # have their tags in service passage 102A, whose own light G may be tagged north of the exterior wall
        # (sheetset.py AREAS: the Block 35 crop runs 3.45 ft past its face)
        self.pocket_rooms = []
        for k, pk in place.get("pockets", {}).items():
            if pk["level"] in self.levels:
                lp_ = [[(p[0], p[1]) for p in lp] for lp in pk["loops"]]
                self.pocket_rooms.append((k, lp_, bbox([p for lp in lp_ for p in lp]), pk.get("name") == "Toilet room"))
        import lofts as LF                      # the straight loft stairs, which the export does not have either
        self.keep_out = []                      # (x, y, radius): spiral stairs, from their centre poles
        self.stair_boxes = []                   # plan boxes of the straight loft stairs in the rooms (lofts.STAIRS)
        for r in self.rooms:
            for p, q in loop_segs(r["loops"]):
                self.walls.add(bbox([p, q]), "wall", r["number"], (p, q))
            for lp in r["loops"]:
                b = bbox(lp)
                if len(lp) >= 12 and b[2] - b[0] <= 1.0 and b[3] - b[1] <= 1.0:      # round and under 1 ft
                    self.keep_out.append(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, SPIRAL_R))
            st = LF.STAIRS.get(r["number"])
            if st:
                self.stair_boxes.append((st["x0"], st["y0"], st["x1"], st["y1"]))
        self.zones = zones if self.kind == "room" else []
        for z in self.zones:
            pts = [tuple(p) for p in z["pts"]]
            for i in range(len(pts)):
                p, q = pts[i], pts[(i + 1) % len(pts)]
                self.idx.add(bbox([p, q]), "line", "zone:" + z["name"], (p, q))
        # retail display track runs (sheetset.py TRACKS), drawn by b5_views.py on the lighting plans of their level:
        # the current limiter square is a symbol and its rating label ("CL 300 W", a text note hanging from its
        # point) is text, so no tag, label or leader is placed on them. The run line itself is broken at the tags.
        x0, y0, x1, y1 = self.crop
        for tr in (tracks if self.kind == "ltg" else ()):
            if tr["level"] not in self.levels or not (x0 < tr["run"][0] < x1 and y0 < tr["run"][1] < y1):
                continue
            self.idx.add(grow(bbox(tr["box"]), 0.5 * self.s), "sym", "trk:" + tr["room"])
            lx, ly, lab = tr["label"]
            hw = (text_w(lab) + 1.0) * self.s / 2
            self.take((lx - hw, ly - NOTE_H * self.s, lx + hw, ly), "trk:" + tr["room"])
        # sidelit daylight zones (sheetset.py DAYLIGHT), drawn by b5_views.py on this view: the zone labels are text,
        # their leaders and the dashed zone lines are lines, so no tag, room tag or leader is placed on them
        for dz in (daylight if self.kind == "ltg" else ()):
            if dz["view"] == spec["name"].split()[0]:
                own = "daylight:" + dz["room"]
                for lb in dz["labels"]:
                    self.take(tuple(lb["box"]), own)
                    for ld in lb.get("leaders", ()):
                        self.idx.add(bbox([ld[:2], ld[2:]]), "line", own, (tuple(ld[:2]), tuple(ld[2:])))
                for ln in dz["lines"]:
                    self.idx.add(bbox([ln[:2], ln[2:]]), "line", own, (tuple(ln[:2]), tuple(ln[2:])))
        # the kitchen hoods (sheetset.py HOODS), drawn by b5_views.py on the enlarged power plan of their room: the
        # labels are text, the dashed outline is lines and the release cabinet and contactor enclosure on the wall
        # beside the hood are symbols, so no tag, room tag or leader is placed on them
        for hd in (hoods if self.kind == "pwr" else ()):
            if hd["view"] == spec["name"].split()[0]:
                own = "hood:" + hd["room"]
                for lb in hd["labels"]:
                    self.take(tuple(lb["box"]), own)
                for ln in hd["lines"]:
                    self.idx.add(bbox([ln[:2], ln[2:]]), "line", own, (tuple(ln[:2]), tuple(ln[2:])))
                for hb in hd.get("boxes", ()):
                    self.idx.add(grow(tuple(hb), 0.5 * self.s), "sym", own)
        # doors of the linked architecture (the box takes in the leaf and its swing): room tags keep off them, and
        # tags and labels pay DOOR_COST. A door shows where the background view of the plan's level shows it
        # (walls.py), so the stair doors hosted on the next landing count too.
        self.doors = Index(max(2.0, 24.0 * self.s))
        for dr in doors:
            bb = dr.get("bbox")
            if bb and WL.shown(self.level, bb[0][2], bb[1][2]):
                b = (bb[0][0], bb[0][1], bb[1][0], bb[1][1])
                if overlap(b, self.crop):
                    self.doors.add(b, "door", dr.get("id"))
        # wall bands of the same background view (walls.py): tags and labels pay BAND_COST for a line over one
        self.bands = Index(max(2.0, 24.0 * self.s))
        self.band_poly = []
        for c, b in WL.bands(self.level):
            if overlap(b, self.crop):
                self.bands.add(b, "band", len(self.band_poly))
                self.band_poly.append(c)
        # column grid lines shown on the plans (b5_underlay.py keeps 1-9, A-E and B.1): zone labels keep off them
        self.grids = Index(max(2.0, 24.0 * self.s))
        for g in grids:
            p, q = tuple(g["p0"][:2]), tuple(g["p1"][:2])
            if overlap(grow(bbox([p, q]), 0.1), self.crop):
                self.grids.add(bbox([p, q]), "grid", g["name"], (p, q))

    def faces_off_view(self, e):
        """A wall device or panel whose room side is outside the crop (the office 401 receptacles on the west edge
        of E-204.1): its tag could only go on the far side of the wall, where it reads as the next room's. It is
        tagged on the plan of the room it serves (place() checks that) and left untagged here."""
        f = facing(e)
        if f is None:
            return False
        x0, y0, x1, y1 = self.crop
        px, py = e["x"] + OFF_VIEW * f[0], e["y"] + OFF_VIEW * f[1]
        return not (x0 < px < x1 and y0 < py < y1)

    # b5_views.py tag rules (b5_views.py tags only the elements in annot["tags"] and annot["labels"])
    def tags(self, e, off_view_rule=True):
        x0, y0, x1, y1 = self.crop
        if not (x0 + 1 < e["x"] < x1 - 1 and y0 + 1 < e["y"] < y1 - 1):
            return None
        if off_view_rule and self.faces_off_view(e):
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

    def leader_clear(self, segs, own_boxes=(), own=None):
        """True when no leader segment crosses placed text (other than its own owner's) or the block's own other
        lines, with LEADER_GAP to spare."""
        m = LEADER_GAP * self.s
        for p, q in segs:
            for b in own_boxes:
                if seg_hits_box(p, q, grow(b, m)):
                    return False
            for bb, kind, owner, seg in self.tidx.hits(grow(bbox([p, q]), m)):
                if owner != own and seg_hits_box(p, q, grow(bb, m)):
                    return False
        return True

    def leader_cost(self, segs, own, cross=LEADER_CROSS):
        """A leader that crosses other symbols or leaders costs extra (it never crosses text: leader_clear); cross:
        the cost of each leader it crosses."""
        c = 0.0
        seen = set()
        for p, q in segs:
            for bb, kind, owner, seg in self.idx.hits(bbox([p, q])):
                if owner == own or (kind, owner) in seen:
                    continue
                if kind == "sym" and seg_hits_box(p, q, bb):
                    c += LEADER_SYM
                    seen.add((kind, owner))
                elif kind == "leader" and segs_cross(p, q, seg[0], seg[1]):
                    c += cross
                    seen.add((kind, owner))
        return c

    def leader_luminaires(self, segs, own):
        """Symbol boxes of the other luminaires a leader runs through. A block next to one of them sits on that
        luminaire and reads as its label: the X and LP-EM/26 of exit sign exit:21 on E-101.1 sat on the S2 stair light
        G, with the leader down through the G. place_block uses such a spot only when no other spot is clear; a block
        LUM_CLEAR or more from them only costs LEADER_LUM a luminaire (the X of exit:22 on E-102: the stair light under
        the sign leaves no other spot off the stair walls)."""
        out = []
        for p, q in segs:
            for bb, kind, owner, seg in self.idx.hits(bbox([p, q])):
                if kind == "sym" and owner != own and self.ident.get(owner, ("",))[0] == "luminaire" and \
                        seg_hits_box(p, q, bb) and bb not in out:
                    out.append(bb)
        return out

    def line_boxes(self, cx, cy, hh, lines):
        """Box of each line of a block centred on (cx, cy) with half height hh; lines top first."""
        s = self.s
        top, out = cy + hh, []
        for t, kd in lines:
            lh = (TAG_H if kd == "tag" else NOTE_H) * s
            w = (text_w(t) + 1.0) * s
            out.append((cx - w / 2, top - lh, cx + w / 2, top))
            top -= lh
        return out

    def leader_layout(self, cx, cy, hh, lines, ends, own):
        """(line order, leader segments) for a block at (cx, cy) with a leader that crosses no text, or None. The
        leader leaves the tag line; a two-line block also tries its note line on top (for an element below)."""
        for order in ([lines, lines[::-1]] if len(lines) == 2 else [lines]):
            boxes = self.line_boxes(cx, cy, hh, order)
            i = [kd for _, kd in order].index("tag")
            segs = leader_segs(boxes[i], ends)
            if self.leader_clear(segs, boxes[:i] + boxes[i + 1:], own):
                return order, segs
        return None

    def wall_cost(self, b, home=None):
        """Extra cost of a text box that crosses a room boundary line, or that sits outside the element's room; and
        again for one in a room with no room element (pocket_rooms) that is not the element's own."""
        c = WALL_COST if any(True for _ in self.walls.hits(b)) else 0.0
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if home is not None and not in_loops(cx, cy, home["loops"]):
            c += ROOM_COST
        mine = home.get("number") if home is not None else None
        if any(k != mine and pb[0] <= cx <= pb[2] and pb[1] <= cy <= pb[3] and in_loops(cx, cy, lp)
               for k, lp, pb, _ in self.pocket_rooms):
            c += ROOM_COST
        return c

    def foreign_toilet(self, b, home=None):
        """True when a text box sits (its centre) in a toilet room with no room element (pocket_rooms) that is not
        the element's own: a toilet room takes its own tags only, so it never reads as the place of another's."""
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        mine = home.get("number") if home is not None else None
        return any(wc and k != mine and pb[0] <= cx <= pb[2] and pb[1] <= cy <= pb[3] and in_loops(cx, cy, lp)
                   for k, lp, pb, wc in self.pocket_rooms)

    def on_wall(self, boxes):
        """True when a line of text (boxes) lies over a wall band of the linked plan by more than half a point. The
        room boundaries alone missed the outer faces of exterior walls and the stair walls (N10: the X of exit:22 on
        the stair wall of E-102)."""
        tol = 0.5 * self.s
        for lb in boxes:
            for bb, kind, i, seg in self.bands.hits(lb):
                if WL.poly_hits_box(self.band_poly[i], lb, tol):
                    return True
        return False

    def on_door(self, boxes):
        """True when a line of text lies over a door leaf and its swing by more than half a point."""
        g = -0.5 * self.s
        return any(True for lb in boxes for _ in self.doors.hits(grow(lb, g)))

    def text_cost(self, boxes):
        """Extra cost of a block whose lines lie over a wall or a door swing: the masked labels would blank the wall
        or door lines under them, and the tags' type letters would print across them."""
        g = -0.5 * self.s
        return (BAND_COST if self.on_wall(boxes) else 0.0) + (DOOR_COST if self.on_door(boxes) else 0.0) + \
            (GRID_COST if any(self.on_grid(grow(lb, g)) for lb in boxes) else 0.0)

    def same_line(self, boxes, own=None):
        """True when a line of the block would read as one string or one block with another owner's text:
          - on its text line, less than SAME_GAP to the side of it: the exit sign label 'LP-EM/23' beside the troffer
            tag 'F' in Utility 107 (F4), 'LP-EM/14' beside the track limiter rating 'CL 300 W' in Retail 108 (F5);
          - straight above or below it, less than COL_GAP away, the two sharing more than COL_SHARE of the narrower
            width: 'LP-EM/14 / X' of exit:31 stacked on 'K / LP-EM/4' of sconce ext:ent:13 in Retail 108 read as
            one block of four lines. Room tags and zone labels (their own sizes, and padded) do not count here."""
        g = SAME_GAP * self.s
        cg = COL_GAP * self.s
        for lb in boxes:
            for bb, kind, owner, seg in self.tidx.hits((lb[0] - g, lb[1] - cg, lb[2] + g, lb[3] + cg)):
                if owner == own:
                    continue
                if bb[0] < lb[2] + g and lb[0] - g < bb[2] and \
                        min(lb[3], bb[3]) - max(lb[1], bb[1]) > SAME_V * min(lb[3] - lb[1], bb[3] - bb[1]):
                    return True
                if str(owner).startswith(("room:", "zone:")):
                    continue
                if min(lb[2], bb[2]) - max(lb[0], bb[0]) > COL_SHARE * min(lb[2] - lb[0], bb[2] - bb[0]) and \
                        max(lb[1] - bb[3], bb[1] - lb[3]) < cg:
                    return True
        return False

    def in_view(self, b):
        i = self.inner
        return b[0] >= i[0] and b[1] >= i[1] and b[2] <= i[2] and b[3] <= i[3]

    def nearer_other(self, x, y, sym, own, box=None, tag=None, leader=False):
        """True when an element's block centred on (x, y) is nearer another symbol than its own (by AMBIG_MARGIN): with
        no leader its text would read as that one's, as the K tags under the exit signs at the Lobby 106 storefront did
        (luminaires), the K11 circuit 'KP-101/32,34,36' beside duplex KP-101/6 in Cafe Kitchen 102 (F1) and the WF label
        level with the tamper switch on E-301 (F3). A symbol whose tag reads the same (same category, type and circuit;
        an amber CO strobe's rating as well) does not count, but a luminaire whose type letter (tag: the middle of the
        tag line) is nearer another luminaire whose tag reads the same than its own body looks untagged, and the other
        one tagged twice (the D2 and KP-101/2 of ltg:102:4 under ltg:102:3 on E-102.1). A luminaire's block is tested
        against the other luminaires and the panels only: the plans tag no other symbol with a type letter. leader: the
        block has a leader to its luminaire, and its text must still not sit nearer a luminaire of its type on another
        circuit or shading than its own and as near to it as a tag with no leader sits to its own (NEAR, box to box),
        where it reads as that one's label: the KP-101/1 label of ltg:101:3 in cafe 101 on E-102.1, out on a leader, 5
        points over the shaded LP-EM pendant ltg:101:4, all of them type H. A luminaire of another type does not count
        here: the block's type letter, with the leader, says it is not that one's. Distances run from the centre of a
        luminaire's block with no leader; from the box of any other block (box: a circuit like 'KP-101/25,27,29' is 70
        points long, and it reads as the symbol it ends nearest, not the one nearest its middle). A device's block that
        another symbol is as near to, within AMBIG_MARGIN, reads as the one nearer its middle: on E-202.4 (1/4 in) the
        K1 circuit slid along under the K2 connection beside it, level with both, and read as K2's. A device's block
        that sits between its own symbol and another one (the two centres on opposite sides of its middle) must be
        BETWEEN_MARGIN nearer its own: the K4 griddle circuit, 3 points from K4 and 4.7 from the K5 dishwasher beside
        it, spanned the gap between the two and read as either's (E-202.4, and K10 beside K9). A fire alarm label has no
        leader, so it must be FA_MARGIN nearer its own device than any other symbol: at 1 point a WF label between the
        flow and tamper switches of a stair read as either one's; an amber CO strobe label STA_MARGIN nearer its own
        strobe than a strobe of another rating."""
        mine = self.ident.get(own)
        if mine is None or (leader and (mine[0] != "luminaire" or box is None)):
            return False
        centred = (mine[0] == "luminaire" and not leader) or box is None
        if centred:
            def dist(b):
                return pt_box(x, y, b)
        else:
            def dist(b):
                return math.hypot(max(b[0] - box[2], box[0] - b[2], 0.0), max(b[1] - box[3], box[1] - b[3], 0.0))
        own_b = grow(sym, 0.5 * self.s)            # the index keeps symbols grown by half a point
        d_own = dist(own_b)
        tie = between = sta = None
        m = AMBIG_MARGIN * self.s
        if mine[0] == "fa" and box is not None:
            lim = d_own + FA_MARGIN * self.s       # flagged when another symbol is nearer than this
            if mine[1] == "STA":
                sta = d_own + STA_MARGIN * self.s  # the same for a strobe of another rating
        else:
            if d_own <= m:
                return False
            lim = d_own - m
            if leader:                             # its text as near the other luminaire as a tag with no leader
                lim = min(lim, NEAR * self.s)      # sits to its own: it reads as that one's (box to box)
            if mine[0] == "device" and box is not None:
                tie = d_own + m                    # as near as its own symbol: the block's middle decides
                between = d_own + BETWEEN_MARGIN * self.s   # on the far side of the block from its own symbol
        far = max(lim, tie or 0.0, between or 0.0, sta or 0.0)
        reach = (x - far, y - far, x + far, y + far) if centred else grow(box, far)
        ox, oy = (own_b[0] + own_b[2]) / 2 - x, (own_b[1] + own_b[3]) / 2 - y
        for bb, kind, owner, seg in self.idx.hits(reach):
            other = self.ident.get(owner)
            if kind != "sym" or owner == own or other is None or other == mine:
                continue
            if mine[0] == "luminaire" and other[0] not in ("luminaire", "panel"):
                continue
            if leader and (other[:2] != mine[:2] or (other[3] == mine[3] and
                                                     self.shade.get(owner) == self.shade.get(own))):
                continue                           # with a leader: a luminaire of its type, another circuit or shading
            d = dist(bb)
            if d < (sta if sta is not None and other[1] == "STA" else lim) or \
                    (tie is not None and d < tie and pt_box(x, y, bb) < pt_box(x, y, own_b)):
                return True
            # the block between its own symbol and this one (their centres on opposite sides of its middle)
            if between is not None and d < between and \
                    ox * ((bb[0] + bb[2]) / 2 - x) + oy * ((bb[1] + bb[3]) / 2 - y) < 0.0:
                return True
        if mine[0] == "luminaire" and not leader:  # its type letter by a luminaire whose tag reads the same
            tx, ty = tag or (x, y)
            dt = pt_box(tx, ty, own_b) - m
            if dt > 0:
                for bb, kind, owner, seg in self.idx.hits((tx - dt, ty - dt, tx + dt, ty + dt)):
                    if kind == "sym" and owner != own and self.ident.get(owner) == mine and pt_box(tx, ty, bb) < dt:
                        return True
        return False

    def leader_end(self, sym, head):
        """(point, direction of the side) where Revit ends an attached tag leader on an element whose symbol box is
        sym: the middle of the side of the box nearest the tag head. Every leader of the trial-5 set lands so (K2
        and K11 on E-202.4 on the east and west sides, the cafe pendant ltg:101:3 on E-102.1 on its east side, the
        exit signs, sconces, panels and receptacles of E-101, E-102, E-202 and E-204)."""
        x0, y0, x1, y1 = sym
        sides = (((x0, (y0 + y1) / 2), (0.0, 1.0)), ((x1, (y0 + y1) / 2), (0.0, 1.0)),
                 (((x0 + x1) / 2, y0), (1.0, 0.0)), (((x0 + x1) / 2, y1), (1.0, 0.0)))
        return min(sides, key=lambda sd: math.hypot(sd[0][0] - head[0], sd[0][1] - head[1]))

    def flat_leader(self, tag_box, sym):
        """True when the leader from the tag line (tag_box) lands on the side of the element's box (leader_end) at
        less than FLAT_LEADER degrees to it, so that leader and side read as one line: K2's leader on E-202.4 came up
        1.5 degrees off the east edge of the box, its arrowhead halfway along that edge, and the box read as '[ |'."""
        q, (dx, dy) = self.leader_end(sym, ((tag_box[0] + tag_box[2]) / 2, (tag_box[1] + tag_box[3]) / 2))
        if (sym[2] - sym[0] if dx else sym[3] - sym[1]) < FLAT_SIDE * self.s:
            return False                               # a side too short to read as a line (FLAT_SIDE)
        lim = math.sin(math.radians(FLAT_LEADER))
        for p, _ in leader_segs(tag_box, [q]):
            vx, vy = q[0] - p[0], q[1] - p[1]
            ln = math.hypot(vx, vy)
            if ln > 1e-9 and abs(vx * dy - vy * dx) / ln < lim:
                return True
        return False

    # -------------------------------------------------------------------------------------------- element blocks
    def candidates(self, sym, hw, hh, normal, rings, step=3.0):
        """Block centres around a symbol box, cheapest first: (cost, gap, cx, cy). step: points between the spots
        along each ring."""
        s = self.s
        cx0, cy0 = (sym[0] + sym[2]) / 2, (sym[1] + sym[3]) / 2
        out = []
        step *= s
        for g in rings:
            gg = g * s
            X0, X1 = sym[0] - gg - hw, sym[2] + gg + hw
            Y0, Y1 = sym[1] - gg - hh, sym[3] + gg + hh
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
                else:                                   # above first, as the old tags were; square on first
                    # a luminaire's block (lum_box) at a corner below it pays PEN_BELOW, where it has no leader (a
                    # spot farther than NEAR gets one in place_block, and the leader says whose block it is)
                    corner = uy < 0.0 and g <= NEAR and abs(x - cx0) > hw / 2 and sym in self.lum_box
                    pen = (1.0 - uy) * 3.0 + abs(ux) * (PEN_BELOW if corner else PEN_SIDE)
                cost = g + pen + (LEADER_COST if g > NEAR else 0.0)
                out.append((cost, g, x, y))
        out.sort()
        return out

    def home(self, sym, level=None):
        """The room the symbol is in (its centre), or None outside rooms. level: only the rooms of that level."""
        cx, cy = (sym[0] + sym[2]) / 2, (sym[1] + sym[3]) / 2
        for r in self.rooms:
            if (level is None or r["level"] == level) and in_loops(cx, cy, r["loops"]):
                return r
        return None

    def place_block(self, sym, hw, hh, normal, rings=RINGS, own_inside=None, own=None, lines=(), ends=None,
                    level=None, fine=False):
        """Free spot for a block of text lines (hw x hh half sizes, ft) near a symbol: (cx, cy, order, segs, ok).
        order: the lines top first; segs: the leader segments, empty without a leader. ends: the points a leader
        runs to (None: the block never has a leader, as a text note). fine: the finer search (FINE_RINGS up to the
        last of rings, FINE_STEP; a leader across another leader costs FINE_CROSS)."""
        lines = list(lines)
        if own_inside is not None:                     # a label that fits inside its own symbol goes there
            b = (own_inside[0] - hw, own_inside[1] - hh, own_inside[0] + hw, own_inside[1] + hh)
            if self.in_view(b) and not self.blocked(b, own=own_inside[2]) and not self.text_cost([b]) and \
                    not self.same_line([b], own):
                self.last_cost = 0.0
                return own_inside[0], own_inside[1], lines, [], True
        # its room: the toilet room it is in (encl_of), else one of its own level, else one of the view's other levels
        # (E-304.2: the roof deck rooms of Green Roof Hardscape, 1.08 ft above R2, round the heat detectors at the roof
        # elevator landings)
        home = self.encl_of.get(own) or self.home(sym, level) or (self.home(sym) if level is not None else None)
        ambig = AMBIG_COST if self.ident.get(own, ("",))[0] == "luminaire" else AMBIG_DEV
        # a power or fire alarm block stays in its element's room where a spot there is clear (astray)
        power = self.ident.get(own, ("",))[0] in ("panel", "device", "load", "fa")
        best = spare = stray = None
        cands = self.candidates(sym, hw, hh, normal, tuple(g for g in FINE_RINGS if g <= rings[-1]), FINE_STEP) \
            if fine else self.candidates(sym, hw, hh, normal, rings)
        for cost, g, x, y in cands:
            if best is not None and cost >= best[0]:
                break
            b = (x - hw, y - hh, x + hw, y + hh)
            if not self.in_view(b) or self.blocked(b) or self.foreign_toilet(b, home):
                continue
            c = cost + self.wall_cost(b, home)
            order, segs = lines, []
            if ends is not None and g > NEAR:
                lay = self.leader_layout(x, y, hh, lines, ends, own)
                if lay is None:                        # its leader would cross text
                    continue
                order, segs = lay
            boxes = self.line_boxes(x, y, hh, order) if order else [b]
            if self.same_line(boxes, own):             # it would read as one string with another text (F4, F5)
                continue
            tb = tag_line(boxes, order)                # the tag line: the type letter, the leader's start
            tc = self.text_cost(boxes)                 # over a wall or a door swing (N10)
            c += tc
            amb = False
            if segs:
                c += self.leader_cost(segs, own, FINE_CROSS if fine else LEADER_CROSS)
                lums = self.leader_luminaires(segs, own)
                if any(box_gap(b, lb) < LUM_CLEAR * self.s for lb in lums):
                    if spare is None or c < spare[0]:  # it sits on that luminaire: kept only for when no other
                        spare = (c, x, y, order, segs)     # spot is clear
                    continue
                c += LEADER_LUM * len(lums)
                if self.flat_leader(tb, sym):          # the leader lands along a side of its element's box
                    c += LEADER_FLAT
                if own is not None and self.nearer_other(x, y, sym, own, b, leader=True):
                    c += ambig                         # its text nearer a luminaire of another circuit or shading
            elif own is not None and self.nearer_other(x, y, sym, own, b, centre(tb)):
                c += ambig                             # no leader, and nearer another symbol than its own
                amb = True
            # left over there: over a wall or a door swing, or ambiguous where it can have no leader (a fire alarm
            # label: the TS of a stair S3 landing, in the door swing 2 ft from the WF, has no clear spot in the stair)
            hard = power and (bool(tc) and (self.on_wall(boxes) or self.on_door(boxes)) or amb and ends is None)
            if power and not hard and self.astray(sym, level, x, y, segs, own):
                if stray is None or c < stray[0]:      # outside its room or its leader across a wall: kept only for
                    stray = (c, x, y, order, segs)     # when no spot in the room is clear of walls and doors
                continue
            if best is None or c < best[0]:
                best = (c, x, y, order, segs, hard)
        if best is not None and best[5] and stray is not None:
            best = stray                               # astray rather than over a wall or a door swing
        best = best or spare or stray
        if best is not None:
            self.last_cost = best[0]
            return best[1], best[2], best[3], best[4], True
        self.last_cost = 2 * (BAND_COST + DOOR_COST)
        # nothing clear: the spot with the least overlap among the near rings
        worst = None
        for cost, g, x, y in cands:
            if g > rings[min(len(rings) - 1, 3)]:
                continue
            b = (x - hw, y - hh, x + hw, y + hh)
            if not self.in_view(b):
                continue
            c = self.overlap_score(b) + cost + self.text_cost(self.line_boxes(x, y, hh, lines) if lines else [b])
            if worst is None or c < worst[0]:
                worst = (c, x, y, g)
        if worst is None:
            return (sym[0] + sym[2]) / 2, sym[3] + hh + PAD * self.s, lines, [], False
        _, x, y, g = worst
        if ends is None or g <= NEAR:
            return x, y, lines, [], False
        lay = self.leader_layout(x, y, hh, lines, ends, own)
        if lay is None:
            boxes = self.line_boxes(x, y, hh, lines)
            lay = lines, leader_segs(boxes[[kd for _, kd in lines].index("tag")], ends)
        return x, y, lay[0], lay[1], False

    def take(self, b, owner, lines=None):
        """Placed text: its box blocks other text; each of its lines (or the box) is checked against leaders."""
        self.idx.add(b, "text", owner)
        for lb in lines or [b]:
            self.tidx.add(lb, "text", owner)

    def add_leader(self, owner, segs, own_boxes=()):
        """A placed leader: an obstacle for the text placed after it, and checked again at the end (run)."""
        for p, q in segs:
            self.idx.add(bbox([p, q]), "leader", owner, (p, q))
        self.leader_list.append((owner, segs, list(own_boxes)))
        self.leaders += 1

    def note_cost(self, e, lines, rings=NOTE_RINGS):
        """What a text note of lines (no leader) for element e costs at its best spot, as tag_block would place it
        now, nothing taken, in the order score() ranks a run: (no clear spot, left over a wall, a door swing or
        ambiguous, astray, cost). By the cost alone, a spot of one form outside the label's room (place_block keeps
        a fire alarm label there only where no spot in the room is clear) would win over a clear spot of the other
        form in the room."""
        s = self.s
        hw = (max(text_w(t) for t, _ in lines) + 1.0) * s / 2
        hh = sum(TAG_H if kd == "tag" else NOTE_H for _, kd in lines) * s / 2
        sb = self.sym[e["key"]]
        cx, cy, order, segs, ok = self.place_block(sb, hw, hh, None, rings, None, e["key"], lines, None, e["level"],
                                                   e["key"] in self.fine)
        boxes = self.line_boxes(cx, cy, hh, order)
        tb = tag_line(boxes, order)
        left = self.on_wall(boxes) or self.on_door(boxes) or \
            self.nearer_other(cx, cy, sb, e["key"], (cx - hw, cy - hh, cx + hw, cy + hh), centre(tb))
        stray = e["cat"] in ("panel", "device", "load", "fa") and self.astray(sb, e["level"], cx, cy, segs, e["key"])
        return not ok, left, stray, self.last_cost

    def tag_block(self, e, lines, normal=None, rings=RINGS, leader=True):
        """Place a block of text lines for element e. lines: [(text, kind)] with kind 'tag' (centred on its head) or
        'note' (text note hanging from its insertion point), one line of each kind at most (a leaderless note may
        have more lines of other kinds under its 'note' line, as one text note). leader False: the block never has a
        leader (a text note). Returns ({kind: head or insertion point}, leader drawn)."""
        s = self.s
        w = max(text_w(t) for t, _ in lines) + 1.0
        h = sum(TAG_H if kd == "tag" else NOTE_H for _, kd in lines)
        hw, hh = w * s / 2, h * s / 2
        own = None
        if e["cat"] == "panel" and len(lines) == 1:
            own = self.inside_own(e, hw, hh)
        sb = self.sym[e["key"]]
        ends = [(e["x"], e["y"]), ((sb[0] + sb[2]) / 2, (sb[1] + sb[3]) / 2)] if leader else None
        cx, cy, order, segs, ok = self.place_block(sb, hw, hh, normal, rings, own, e["key"], lines, ends,
                                                   e["level"], e["key"] in self.fine)
        self.cost += self.last_cost
        boxes = self.line_boxes(cx, cy, hh, order)
        # what is left where no better spot was found: annot "on_walls", "on_doors", "ambiguous" and "astray",
        # printed by sheetset.py for each view. place() runs a view again while a run leaves any (none left on any
        # view when this was written; dev:80, dev:97 and dev:99 on E-202 and ext:ent:12 on E-102 were left before,
        # and the cafe receptacles dev:76, dev:81 and dev:82 astray on E-202.1)
        if self.on_wall(boxes):
            self.left["on_walls"].append(e["key"])
        if self.on_door(boxes):
            self.left["on_doors"].append(e["key"])
        tb = tag_line(boxes, order)
        if self.nearer_other(cx, cy, sb, e["key"], (cx - hw, cy - hh, cx + hw, cy + hh), centre(tb), bool(segs)):
            self.left["ambiguous"].append(e["key"])
        if segs and self.flat_leader(tb, sb):
            self.flat.append(e["key"])
        if e["cat"] in ("panel", "device", "load", "fa") and self.astray(sb, e["level"], cx, cy, segs, e["key"]):
            self.left["astray"].append(e["key"])
        self.take((cx - hw, cy - hh, cx + hw, cy + hh), e["key"], boxes)
        if not ok:
            self.conflicts.append(e["key"])
        if segs:
            self.add_leader(e["key"], segs, [b for b, (_, kd) in zip(boxes, order) if kd != "tag"])
        pts = {}
        for b, (_, kd) in zip(boxes, order):
            pts[kd] = (round(cx, 3), round((b[1] + b[3]) / 2 if kd == "tag" else b[3], 3))
        return pts, bool(segs)

    def astray(self, sym, level, cx, cy, segs, own=None):
        """True when a block centred on (cx, cy) is outside the room of its symbol (home, as place_block takes it),
        or a leader segment of it, short of its last ASTRAY_END ft at the element, runs over a wall band for half a
        point or more. Door openings count as walls here: a dwelling unit is one room with its bathroom and closets,
        and a leader through the bathroom door put the tag of an entry hall receptacle in the bathroom (dev:162 on
        E-204.1). What has no other spot stays astray: the heat pump air handler dev:231 in the loft closet of
        E-204.2, too small for its tag, has its leader in through the closet door. A fire alarm label (own) goes by
        fa_astray."""
        if self.ident.get(own, ("",))[0] == "fa":
            return self.fa_astray(own, sym, level, cx, cy)
        home = self.home(sym, level) or (self.home(sym) if level is not None else None)
        if home is not None and not in_loops(cx, cy, home["loops"]):
            return True
        for p, q in segs:
            ln = math.hypot(q[0] - p[0], q[1] - p[1])
            if ln <= ASTRAY_END:
                continue
            q = (q[0] - (q[0] - p[0]) * ASTRAY_END / ln, q[1] - (q[1] - p[1]) * ASTRAY_END / ln)
            for bb, kind, i, seg in self.bands.hits(bbox([p, q])):
                part = clip_seg(p, q, self.band_poly[i])
                if part is not None and (part[1] - part[0]) * (ln - ASTRAY_END) >= 0.5 * self.s:
                    return True
        return False

    def fa_astray(self, own, sym, level, cx, cy):
        """True when the point (cx, cy) of the label of fire alarm device own is across a wall from the device
        (across_wall, from the point in front of a wall-mounted device, else from its symbol centre), or in no room
        the device is in or mounted on: the toilet room of an amber CO strobe there (encl_of), the room of its
        symbol, the room a wall-mounted device faces (front). A device in no room of the export (stair S3 but on L2)
        keeps its label out of the rooms of its level as well: the tamper switch labels of the S3 landings sat across
        the stair's north wall, in the corridors of L2 to L5 and in the garage (E-301.1, E-302.1, E-303, E-304). The
        rooms alone miss two cases the wall test catches: on L1 the S3 tamper switch label sat across the stair's
        south wall, and neither the stair nor the vestibule beyond is a room of the export (fa:25 on E-302.4); in
        kitchen 102 the CO and STA labels of the two devices on the south face of the island partition, which is a
        hole in the room, sat in the north aisle (fa:38 and fa:39 on E-302.2). A front point in a wall band gives way
        to the symbol centre: the outdoor heat detectors of the roof landings keep rot 0 (place.py), which points into
        the hoistway wall they hang on (E-304.2)."""
        p = self.front.get(own)
        if p is None or any(WL.in_poly(p[0], p[1], self.band_poly[i])
                            for bb, kind, i, seg in self.bands.hits((p[0], p[1], p[0], p[1]))):
            p = centre(sym)
        if self.across_wall(p, (cx, cy)):
            return True
        enc = self.encl_of.get(own)
        if enc is not None:
            return not in_loops(cx, cy, enc["loops"])
        rooms = [self.home(sym, level) or (self.home(sym) if level is not None else None)]
        f = self.front.get(own)
        if f is not None:
            fb = (f[0], f[1], f[0], f[1])
            rooms.append(self.home(fb, level) or (self.home(fb) if level is not None else None))
        rooms = [r for r in rooms if r is not None]
        if rooms:
            return not any(in_loops(cx, cy, r["loops"]) for r in rooms)
        return self.room_of(cx, cy, level) is not None

    def across_wall(self, p, q):
        """True when the segment pq runs through a wall band of the plan, in at one side and out at the other, for
        half a point or more, as a leader is tested in astray(). Door openings count as walls. A band the segment
        starts or ends in does not count: the device is in that wall, or the label is over it, which on_wall lists."""
        ln = math.hypot(q[0] - p[0], q[1] - p[1])
        if ln < 1e-9:
            return False
        for bb, kind, i, seg in self.bands.hits(bbox([p, q])):
            part = clip_seg(p, q, self.band_poly[i])
            if part is not None and part[0] > 0.0 and part[1] < 1.0 and (part[1] - part[0]) * ln >= 0.5 * self.s:
                return True
        return False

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
            if self.door_or_stair(b) or self.on_wall([b]):
                return False
        return True

    def door_or_stair(self, b):
        """True when box b overlaps a door's leaf and swing (the room tag of unit 406 printed across door 406A), a
        spiral stair (keep_out) or a straight loft stair (stair_boxes: the room tag of unit 405 went onto its stair on
        E-104.1 once no luminaire was over the stair). Room tags only: tags and labels mask what is under them."""
        return (any(True for _ in self.doors.hits(b)) or any(pt_box(x, y, b) < rr for x, y, rr in self.keep_out) or
                any(overlap(b, sb) for sb in self.stair_boxes))

    def on_grid(self, b):
        """True when a column grid line crosses box b."""
        return any(True for _ in self.grids.hits(b))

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
        """Room tag point inside the room, clear of symbols and text: (x, y, ok). The nearest point that also keeps
        ROOM_SYM from every symbol comes first, so the room tag leaves the space next to the symbols to their own tags
        (the Cafe Kitchen 102 tag sat right over the row of equipment boxes, whose circuits then went 66 points away
        with crossing leaders). When no point is clear, the point with the least overlap (ok False). A room in
        room_away keeps its tag point that far from the point given (place(): from a block of the room left astray)."""
        s = self.s
        px, py = r["pt"][0], r["pt"][1]
        fallback = clear = None
        tried = 0
        away = self.room_away.get(r["number"])
        for x, y in self.grid_points(self.room_area(r), 3.0 * s, px, py):
            if away is not None and math.hypot(x - away[0], y - away[1]) < away[2]:
                continue
            boxes = self.room_boxes(r, x, y)
            if not self.room_ok(r, boxes):
                continue
            if not any(self.blocked(grow(b, ROOM_GAP * s)) for b in boxes):
                if not any(self.near_symbol(b, ROOM_SYM * s) for b in boxes):
                    return x, y, True
                clear = clear or (x, y)
                continue
            tried += 1
            if tried <= 600:
                sc = sum(self.overlap_score(b) for b in boxes) + math.hypot(x - px, y - py) / s * 0.2
                if fallback is None or sc < fallback[0]:
                    fallback = (sc, x, y)
        if clear is not None:
            return clear[0], clear[1], True
        if fallback is not None:
            return fallback[1], fallback[2], False
        return px, py, False

    def near_symbol(self, b, d):
        """True when a symbol lies within d of box b."""
        return any(it[1] == "sym" for it in self.idx.hits(grow(b, d)))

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
            if any(self.blocked(grow(b, ROOM_GAP * s)) or any(True for _ in self.walls.hits(b)) or
                   self.door_or_stair(b) for b in boxes):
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
        if z.get("outline"):                # an equipment outline (FA-SW): its name in the middle of the outline
            poly = [tuple(p) for p in z["pts"]]
            x = sum(p[0] for p in poly) / len(poly)
            y = sum(p[1] for p in poly) / len(poly)
            hw, hh = (text_w(z["label"], ZONE_PT) + 1.0) * s / 2, (ZONE_PITCH + 1.0) * s / 2
            self.take((x - hw, y - hh, x + hw, y + hh), "zone:" + z["name"])
            z["label_at"] = [round(x, 3), round(y + hh - 0.5 * s, 3)]
            z["label_text"] = z["label"]
            return
        name, rest = z["label"].split(" WORKING SPACE ", 1)
        lines = [name, "WORKING SPACE"] + rest.split(" x ")
        w = max(text_w(t, ZONE_PT) for t in lines) + 1.0
        h = ZONE_PITCH * len(lines) + 1.0
        hw, hh = w * s / 2, h * s / 2
        poly = [tuple(p) for p in z["pts"]]
        cx0 = sum(p[0] for p in poly) / len(poly)
        cy0 = sum(p[1] for p in poly) / len(poly)
        best = first = None
        for x, y in self.grid_points(bbox(poly), 1.5 * s, cx0, cy0):
            b = (x - hw, y - hh, x + hw, y + hh)
            if not self.in_view(b):
                continue
            inside = all(in_loops(a, c, [poly]) for a, c in ((b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])))
            if not inside or self.blocked(b):
                continue
            if not self.on_grid(grow(b, 2 * PAD * s)):  # clear of the column grid lines as well (B.1 through HDP's)
                best = (x, y)
                break
            if first is None:
                first = (x, y)
        if best is None:
            best = first                                # no spot off the grid lines: the nearest clear one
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
            for b in self.room_boxes(r, x, y):
                self.take(grow(b, ROOM_GAP * self.s), "room:" + r["number"])
            if lead is not None:                # the leader is an obstacle for the tags placed later
                self.add_leader("room:" + r["number"], [((x, y), tuple(lead[1]))])

    def run(self, order=0, first=(), shuffle=0, fine=()):
        """Place everything: room tags, zone labels, then the element blocks: panel tags, device tags, fire alarm
        labels and luminaire tags (those with a circuit label first), each group the most crowded elements first
        (order 0) or the least crowded first (order 1). first: elements placed before all the others, in the same
        order (place() uses it for what an earlier run left on a wall, a door swing or ambiguous). shuffle: a seed
        that adds 0 to SHUFFLE to each element's crowd count, so elements of about the same crowd swap places. fine:
        elements whose blocks get the finer search (place_block; place(): refine)."""
        self.order, self.first, self.shuffle, self.fine = order, set(first), shuffle, set(fine)
        self.place_rooms()                   # first: a room tag can go anywhere in its room, a tag only near its element
        for z in self.zones:
            self.place_zone_label(z)
        sign = -1 if order == 0 else 1
        rnd = random.Random(shuffle)
        noise = {e["key"]: rnd.random() * SHUFFLE if shuffle else 0.0 for e in sorted(self.tagged,
                                                                                       key=lambda e_: e_["key"])}
        els = sorted(self.tagged, key=lambda e: (sign * (self.crowd(e, self.tagged) + noise[e["key"]]), e["key"]))
        lums = [e for e in els if e["cat"] == "luminaire"]
        labelled = None
        seq = [e for e in els if e["key"] in self.first]
        if any(e["cat"] == "luminaire" for e in seq):
            labelled = self.circuit_labels(lums) if self.kind == "ltg" else set()
        for cats in (("panel",), ("device", "load"), ("fa",)):
            seq += [e for e in els if e["cat"] in cats and e["key"] not in self.first]
        for e in seq:
            self.place_element(e, labelled)
        if labelled is None:
            labelled = self.circuit_labels(lums) if self.kind == "ltg" else set()
        rest = [e for e in lums if e["key"] not in self.first]
        for e in [e for e in rest if e["key"] in labelled]:
            self.place_element(self.carrier(e, labelled), labelled)
        for e in [e for e in rest if e["key"] not in labelled]:     # after carrier() has settled labelled
            self.place_element(e, labelled)
        # every leader once more, against all the text placed before and after it
        for owner, segs, own_boxes in self.leader_list:
            if not self.leader_clear(segs, own_boxes, owner):
                self.conflicts.append("leader:" + owner)
        self.out["conflicts"] = len(self.conflicts)
        self.out["conflict_keys"] = sorted(self.conflicts)[:40]
        self.out["leaders"] = self.leaders
        for k_, v_ in self.left.items():
            self.out[k_] = sorted(v_)
        return self.out

    def place_element(self, e, labelled):
        """The block of one element: panel tag, device tag (with the EV line), fire alarm label (a text note, no
        leader) or luminaire tag, with its circuit label where the element is in labelled (circuit_labels)."""
        if e["cat"] == "panel":
            pts, lead = self.tag_block(e, [(e["params"]["panel_name"], "tag")], facing(e))
            self.out["tags"][e["key"]] = [pts["tag"][0], pts["tag"][1], int(lead)]
        elif e["cat"] in ("device", "load"):
            lab = self.ckt.get(e["key"], ("", 0, "/", False, "/"))[4]       # sizes the tag; Revit prints it
            lines = [(lab, "tag")]
            mark = dev_mark(e)
            if mark:
                lines.append((mark, "note"))
            pts, lead = self.tag_block(e, lines, facing(e))
            self.out["tags"][e["key"]] = [pts["tag"][0], pts["tag"][1], int(lead)]
            if mark:
                self.out["marks"][e["key"]] = [pts["note"][0], pts["note"][1], mark]
        elif e["cat"] == "fa":
            # an amber CO strobe (STA) shows its rating (place.py cover_rooms) with its type: "STA 15cd" on one line,
            # or "STA" over "15cd" as one text note of two lines where that finds the cheaper spot (a corridor too
            # narrow for the one line on E-302.2; beside panel RP-108 on E-302.4 the one line reads clear of it)
            cd = e["params"].get("cd")
            lines = [(e["type"], "note")]
            if cd:
                lines = min(([(f"{e['type']} {cd}cd", "note")], [(e["type"], "note"), (f"{cd}cd", "cd")]),
                            key=lambda ls: self.note_cost(e, ls))
            pts, _ = self.tag_block(e, lines, None, NOTE_RINGS, leader=False)
            self.out["labels"][e["key"]] = [pts["note"][0], pts["note"][1]] + \
                (["\n".join(t for t, _ in lines)] if cd else [])
        elif e["key"] in labelled:
            _, _, text, exact, size = self.ckt[e["key"]]
            pts, lead = self.tag_block(e, [(e["type"].replace("Type ", ""), "tag"), (size, "note")])
            self.out["tags"][e["key"]] = [pts["tag"][0], pts["tag"][1], int(lead)]
            self.out["ckt"][e["key"]] = [pts["note"][0], pts["note"][1], text if exact else ""]
        else:
            pts, lead = self.tag_block(e, [(e["type"].replace("Type ", ""), "tag")])
            self.out["tags"][e["key"]] = [pts["tag"][0], pts["tag"][1], int(lead)]

    def left_over(self, astray=True):
        """The elements this run left over a wall or a door swing, ambiguous, in a conflict or (astray) astray."""
        keys = {k for kind, v in self.left.items() if astray or kind != "astray" for k in v}
        keys.update(c.split(":", 1)[1] if c.startswith("leader:") else c for c in self.conflicts)
        return {k for k in keys if k in self.sym}

    def leaders_through(self):
        """(leader owner, symbol) pairs where a leader runs through another element's symbol."""
        out = set()
        for owner, segs, _ in self.leader_list:
            for p, q in segs:
                for bb, kind, o, seg in self.idx.hits(bbox([p, q])):
                    if kind == "sym" and o != owner and seg_hits_box(p, q, bb):
                        out.add((owner, o))
        return out

    def crossings(self):
        """Pairs of leaders that cross (the owners of the two)."""
        segs = [(o, p, q) for o, ss, _ in self.leader_list for p, q in ss]
        return {tuple(sorted((segs[i][0], segs[j][0]))) for i in range(len(segs)) for j in range(i + 1, len(segs))
                if segs[i][0] != segs[j][0] and segs_cross(segs[i][1], segs[i][2], segs[j][1], segs[j][2])}

    def score(self):
        """How well a run came out, lower is better: what was left over a wall, a door swing or ambiguous, or in a
        conflict, before anything else; then blocks astray; then leaders that cross other leaders, run through other
        symbols or land along a side of their element (flat); then the leaders' count and length, and the cost of all
        the blocks (how far they sit from their elements, outside their rooms, and so on)."""
        length = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for _, ss, _ in self.leader_list for p, q in ss) / self.s
        return 1000.0 * (len(self.left_over(astray=False)) + len(self.conflicts)) + \
            ASTRAY_COST * len(self.left["astray"]) + \
            30.0 * len(self.crossings()) + 20.0 * (len(self.leaders_through()) + len(self.flat)) + \
            2.0 * len(self.leader_list) + 0.05 * length + 0.1 * self.cost

    def clean(self):
        """True when the run left nothing over and no leader crosses another leader, runs through a symbol or lands
        along a side of its element."""
        return not (self.left_over() or self.conflicts or self.leaders_through() or self.crossings() or self.flat)

    def room_of(self, x, y, level=None):
        for r in self.rooms:
            if (level is None or r["level"] == level) and in_loops(x, y, r["loops"]):
                return r["number"]
        return None

    def circuit_labels(self, lums):
        """The keys of the luminaires that carry a circuit label (module docstring). Rooms are looked up on the
        luminaire's own level."""
        groups = defaultdict(list)
        for e in lums:
            if e["key"] not in self.ckt:
                continue
            em = int(e["params"].get("SNW_Emergency", 0))
            groups[(e["level"], self.room_of(e["x"], e["y"], e["level"]), e["type"], em)].append(e)
        out = set()
        for (_, room, _, _), members in groups.items():
            cks = {self.ckt[e["key"]][:2] for e in members}
            if room is None or len(cks) > 1:
                out.update(e["key"] for e in members)
                continue
            # one label for the group: the luminaire nearest the group's middle that has room for it
            mx = sum(e["x"] for e in members) / len(members)
            my = sum(e["y"] for e in members) / len(members)
            order = sorted(members, key=lambda e: (math.hypot(e["x"] - mx, e["y"] - my), e["key"]))
            text = self.ckt[order[0]["key"]][4]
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
            out.add(pick["key"])
            self.groups[pick["key"]] = order[:12]      # carrier(): the others it may hand the label to
        return out

    def label_spot(self, e):
        """True when the block of luminaire e with the group's circuit label (place_element) would sit next to it
        with no leader and nothing left over (a wall band, a door swing, ambiguous), placed now."""
        _, _, _, _, size = self.ckt[e["key"]]
        lines = [(e["type"].replace("Type ", ""), "tag"), (size, "note")]
        s = self.s
        hw = (max(text_w(t) for t, _ in lines) + 1.0) * s / 2
        hh = (TAG_H + NOTE_H) * s / 2
        sb = self.sym[e["key"]]
        ends = [(e["x"], e["y"]), centre(sb)]
        cx, cy, order, segs, ok = self.place_block(sb, hw, hh, None, RINGS, None, e["key"], lines, ends, e["level"],
                                                   e["key"] in self.fine)
        if not ok or segs:
            return False
        boxes = self.line_boxes(cx, cy, hh, order)
        return not (self.on_wall(boxes) or self.on_door(boxes) or
                    self.nearer_other(cx, cy, sb, e["key"], (cx - hw, cy - hh, cx + hw, cy + hh),
                                      centre(tag_line(boxes, order))))

    def carrier(self, e, labelled):
        """The luminaire that carries the circuit label of e's group (circuit_labels picked e, before any labelled
        block was placed): e where its block still sits next to it with no leader (label_spot), else the first
        luminaire of the group, in circuit_labels' order, not placed yet, whose block does. The KP-101/1 label of the
        cafe 101 pendants on E-102.1 went 4 ft out from ltg:101:3 on a leader, over the shaded LP-EM pendant ltg:101:4,
        once the H / LP-EM/18 block of ltg:101:2 had taken the space beside ltg:101:3. labelled is updated; e, if it
        hands the label on, gets its type tag later with the others."""
        group = self.groups.get(e["key"], ())
        if len(group) < 2 or self.label_spot(e):
            return e
        for m in group:
            if m["key"] != e["key"] and m["key"] not in self.first and m["key"] not in self.out["tags"] and \
                    self.label_spot(m):
                labelled.discard(e["key"])
                labelled.add(m["key"])
                return m
        return e


# devices whose tag gets a second line, by the start of their note (devices.py), as the E-001 legend marks them
DEV_MARKS = (("Sign outlet (600.5(A))", "SIGN"), ("Show-window receptacle (210.62)", "SW"))


def dev_mark(e):
    """Second line under (or over) a device tag, as the E-001 legend marks them: EV (EVSE) or EVC (EV-capable) and the
    space; SIGN for the sign outlet over a tenant entrance (600.5(A)), SW for a show-window receptacle (210.62); HCP for
    the kitchen hood control panel, an equipment connection numbered with the kitchen's (devices.py: K<n> Hood control
    panel (HCP))."""
    note = e["params"].get("SNW_DeviceNote", "")
    if e["type"] in ("EVSE", "EV-capable box"):
        m = re.search(r"space (P\d+)", note)
        return ("EV " if e["type"] == "EVSE" else "EVC ") + (m.group(1) if m else "")
    if re.match(r"K\d+ Hood control panel \(HCP\)", note):
        return "HCP"
    return next((mark for head, mark in DEV_MARKS if note.startswith(head)), None)


GRID_NAME = re.compile(r"^([0-9]+|[A-Z](\.[0-9])?)$")   # the column grids b5_underlay.py leaves on the plans


def place(out):
    """Add "annot" to every plan view of the sheet set (sheetset.py OUT) and label points to its zones. The display
    track runs (out["tracks"]), the daylight zone labels (out["daylight"]), the kitchen hoods (out["hoods"]) and the
    linked doors and column grids are obstacles as View describes."""
    place_ = json.load(open(os.path.join(DATA, "place.json")))
    arch = json.load(open(os.path.join(DATA, "export_Architectural.json")))
    rooms = [r for r in arch["rooms"] if r.get("loops") and r.get("area", 0) > 0]
    grids = [g for g in arch.get("grids", []) if GRID_NAME.match(g.get("name") or "")]
    ckt = circuit_text(place_)

    enlarged = []

    def make_views():
        """A fresh View of every plan view, for one placement run (a View keeps the state of its run). The devices of
        a room drawn whole on an enlarged power plan are left to it (leave_to_enlarged), the same in every run."""
        views = [View(spec, place_, rooms, ckt, out.get("zones", []), out.get("tracks", []), arch.get("doors", []),
                      grids, out.get("daylight", []), out.get("hoods", [])) for spec in out["views"]]
        left = leave_to_enlarged(views)
        if not enlarged:
            enlarged.extend(left)
        return views

    def fresh(i, away=None):
        """A new View of view i for one run, its room tags kept away as View.room_away says (place: room_away)."""
        v = make_views()[i]
        v.room_away = away or {}
        return v

    def both(i, away=None):
        """The better of the two placement orders of view i."""
        pair = []
        for order in (0, 1):
            v = fresh(i, away)
            v.run(order)
            pair.append(v)
        return min(pair, key=lambda v_: v_.score())

    def improve(i, b, away=None):
        """From run b of view i, the reruns the comment below describes, each with View.room_away away: the best."""
        best_ = cur = b
        first = set()
        for _ in range(RETRIES):
            left = cur.left_over()
            if not left or left <= first:
                break
            first |= left
            cur = fresh(i, away)
            cur.run(b.order, first)
            if cur.score() < best_.score():
                best_ = cur
        for seed in range(1, SHUFFLES + ASTRAY_SHUFFLES + 1):
            for order in (0, 1):
                if best_.clean() or seed > SHUFFLES and not best_.left["astray"]:
                    break
                cur = fresh(i, away)
                cur.run(order, best_.first, seed)
                if cur.score() < best_.score():
                    best_ = cur
        return best_

    # both placement orders, the better run of each view kept (View.score): a greedy run can leave a block on a wall
    # or with crossing leaders that the other order places cleanly
    runs = [make_views(), make_views()]
    for order, views in enumerate(runs):
        for v in views:
            v.run(order)
    best = [min(pair, key=lambda v_: v_.score()) for pair in zip(*runs)]
    # a greedy run fills the space next to each element in turn, so in a crowded room the order decides what is left
    # without a clear spot. What a run still leaves over a wall, a door swing, ambiguous or astray (its earlier
    # neighbours took the clear spots) is placed first in another run, up to RETRIES times, adding what each run
    # leaves. While the best run is not clean (View.clean), further runs keep what it placed first and shuffle the
    # rest, in both orders (fixed seeds, so every build gives the same result), SHUFFLES of them, and ASTRAY_SHUFFLES
    # more while a block is still astray. The best run is kept. Where the best run still leaves a device, load or
    # panel block astray, the tag of its room may hold the spots next to it (room tags go first): the whole search is
    # run again with that room tag kept 1 ft farther from the element than the best run put it (room_away), then 2 ft,
    # up to ROOM_AWAY ft, until a run is clean (the cafe 101 tag on E-202.1, which left the tag of the sign outlet over
    # door 101D no spot in the cafe: clean with the room tag 4 ft farther). The best run is kept.
    def trouble(v):
        """The blocks run v leaves over a wall, a door swing, ambiguous or in a conflict, and those whose leader
        crosses another leader, runs through another element's symbol or lands along a side of its element."""
        keys = v.left_over(astray=False) | {o for pair in v.crossings() for o in pair} | \
            {o for o, _ in v.leaders_through()} | set(v.flat)
        return {k for k in keys if k in v.sym}

    def refine(i, b):
        """For run b of view i, which still leaves trouble (above): runs with those blocks (and the ones b placed
        first) placed first again and every block of the view searched on the finer grid (FINE_RINGS, FINE_STEP,
        FINE_CROSS), in both orders and SHUFFLES shuffled orders; then, up to RETRIES rounds in all, the same with the
        trouble the best run still leaves placed first too: the best run. (Computed to the deck, lobby 106 takes 13
        luminaires; the exit sign and entrance light tags along the storefronts of 105 and 106 on E-102 then found no
        clear spot on the coarser grid, and the first clear spots found had their leaders crossing.)"""
        best_ = b
        first = set(b.first)
        fine = set(b.sym)
        for _ in range(RETRIES):
            more = trouble(best_) - first
            if not more:
                break
            first |= more
            for seed in range(SHUFFLES + 1):
                for order in (0, 1):
                    if not trouble(best_):
                        return best_
                    cur = fresh(i, b.room_away)
                    cur.run(order, first, seed, fine)
                    if cur.score() < best_.score():
                        best_ = cur
        return best_

    for i, b in enumerate(best):
        best[i] = b0 = improve(i, b)
        for step in range(1, ROOM_AWAY + 1):
            away = room_away(b0, step)
            if not away or best[i].clean():
                break
            cur = improve(i, both(i, away), away)
            if cur.score() < best[i].score():
                best[i] = cur
        if trouble(best[i]):
            best[i] = refine(i, best[i])
    summary = []
    tagged, off_view, flat = set(), [], []
    for v in best:
        spec = v.spec
        spec["annot"] = v.out
        tagged.update(spec["annot"]["tags"])
        off_view.extend((spec["name"].split()[0], k) for k in v.off_view)
        flat.extend("%s %s" % (spec["name"].split()[0], k) for k in v.flat)
        a = spec["annot"]
        summary.append("%s %d tags %d rooms %d leaders %d conflicts; left on walls %d, on door swings %d, "
                       "ambiguous %d%s; astray %d%s" % (
                           spec["name"].split()[0], len(a["tags"]) + len(a["labels"]), len(a["rooms"]), a["leaders"],
                           a["conflicts"], len(a["on_walls"]), len(a["on_doors"]), len(a["ambiguous"]),
                           (" (" + ", ".join(a["on_walls"] + a["on_doors"] + a["ambiguous"]) + ")")
                           if a["on_walls"] or a["on_doors"] or a["ambiguous"] else "", len(a["astray"]),
                           (" (" + ", ".join(a["astray"]) + ")") if a["astray"] else ""))
    summary.append("%d tag leaders land within %.0f degrees of a side of their element's box %.0f pt or longer%s" % (
        len(flat), FLAT_LEADER, FLAT_SIDE, (": " + ", ".join(flat)) if flat else ""))
    # a device or panel left untagged on a view because it faces a room off that view must be tagged on another
    lost = ["%s %s" % vk for vk in off_view if vk[1] not in tagged]
    summary.append("%d tags left off views whose room side is off the view; %d of them tagged on no view%s" % (
        len(off_view), len(lost), (": " + ", ".join(lost)) if lost else ""))
    lost = ["%s %s" % vk for vk in enlarged if vk[1] not in tagged]
    assert not lost, "left to an enlarged plan but tagged on no view: " + ", ".join(lost)
    summary.append("%d device tags left to the enlarged plans: %s" % (
        len(enlarged), ", ".join(sorted("%s %d" % c for c in Counter(vk[0] for vk in enlarged).items()))))
    return summary


def room_away(v, step):
    """For the blocks run v left astray: {number of the room of the element: (x, y, d)}, the element's symbol centre
    and step ft more than its distance from the room's tag in v (a room tagged inside it, not with a leader)."""
    out = {}
    els = {e["key"]: e for e in v.tagged}
    for k in sorted(v.left["astray"]):
        sb = v.sym[k]
        home = v.home(sb, els[k]["level"]) or v.home(sb)
        tag = v.out["rooms"].get(home["number"]) if home is not None else None
        if tag is None or len(tag) != 2 or home["number"] in out:
            continue
        cx, cy = (sb[0] + sb[2]) / 2, (sb[1] + sb[3]) / 2
        out[home["number"]] = (cx, cy, math.hypot(tag[0] - cx, tag[1] - cy) + step)
    return out


def drawn_whole(r, crop):
    """True when a room is drawn whole on a plan view: its tag point and every point of its outline inside the crop
    (unit 405 on E-204.2, Cafe Kitchen 102 on E-202.4; not the cafe, of which E-202.4 shows a strip)."""
    x0, y0, x1, y1 = crop
    return all(x0 < p[0] < x1 and y0 < p[1] < y1 for p in [r["pt"]] + [q for lp in r["loops"] for q in lp])


def leave_to_enlarged(views):
    """On a power plan, the devices and loads of a room that an enlarged power plan of its level is drawn for (the
    room is drawn whole on that plan: unit 405 on E-204.2, Cafe Kitchen 102 on E-202.4) are tagged on the enlarged
    plan only, not again at the smaller scale. At 1/8 in = 1 ft the unit's kitchenette, laundry and equipment outlets
    leave no room for their circuit tags (E-204.1), nor do the kitchen's equipment connections and receptacles
    (E-202.1); their symbols stay, and the sheet notes send the reader to the enlarged plan. A room the enlarged plan
    shows only in part keeps its tags on the smaller plan. Panels keep their tags, and only what the enlarged plan
    tags is left to it. Returns [(view, element key)]."""
    left = []
    for v in views:
        for big in views:
            if v.kind != "pwr" or big is v or big.kind != v.kind or big.levels != v.levels or \
                    big.spec["scale"] >= v.spec["scale"]:
                continue
            drawn = {r["number"] for r in big.rooms if drawn_whole(r, big.crop)}
            keys = {e["key"] for e in big.tagged if e["cat"] in ("device", "load") and
                    (big.home(big.sym[e["key"]], e["level"]) or {}).get("number") in drawn}
            left.extend((v.spec["name"].split()[0], e["key"]) for e in v.tagged if e["key"] in keys)
            v.tagged = [e for e in v.tagged if e["key"] not in keys]
    return left
