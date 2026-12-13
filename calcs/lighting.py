"""Lighting layouts, illuminance and lighting power (LTG-01), Snowdon Towers.

For every non-dwelling interior space the script lays out the chosen luminaire type on a regular grid
inside the room outline taken from the architectural model, tightens the grid until the point-by-point
average reaches the IES target, then reports illuminance statistics, connected watts and the
space-by-space allowance (2025 NYCECC Table C405.3.2(2)). Dwelling units on the typical floor (L4) get
a layout for the plans and the C405.3.3 efficacy check. Exterior lighting is checked against
Table C405.5.2(2), Lighting Zone 2.

Run: python3 calcs/lighting.py     (writes data/lighting.json)
"""
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import daylight  # noqa: E402
import illum  # noqa: E402
import nycecc  # noqa: E402
import overhead as OH  # noqa: E402  the floor under a point and the lowest thing over it (mounting heights)
import walls as WL  # noqa: E402  wall bands and door swings of the linked plans
from annotate import local_rect  # noqa: E402  plan bodies of the families (b2_families.py)
from photometry import LINEAR, TYPES, ies_path  # noqa: E402  LINEAR: linear bodies run along the room's longer side

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCH = json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))
ROOMS = {r["number"]: r for r in ARCH["rooms"]}
POCKET = {}         # the rooms that have no room element in the model, by number (pocket_rooms; load_pockets)
UNLIT = []          # the closets of them left unlit (pocket_rooms), set by the main block
LLF = 0.85          # LLD 0.90 (L80 at 60,000 h, 50,000 h service) x LDD 0.95 (clean, 2-year cleaning), rounded

# number: (LPD space type, luminaire, mounting height ft, work plane ft, target avg fc, target min fc,
#          panel, control intent, detailed area)
# elevator machine rooms P02, P03: enclosed, under 300 ft2 (C405.2.1 item 17); switch at the point of entry
MR_CONTROLS = "vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 620.23(B))"
# the electrical rooms P05 (the service equipment, switchboards and panelboards) and 107 (panelboard LP-EM and the
# central inverter ELI-1): automatic means shall not control all the illumination of the working space of a
# switchboard or panelboard (NEC 110.26(D)), so their lighting is on a manual switch with no automatic shutoff, which
# C405.2 exception 1 allows (an automatic shutoff could endanger occupant safety): no occupant sensor, time switch
# (C405.2.2) or dimming (C405.2.3). place.py checks that every house electrical room holding a panel is controlled so.
# Their luminaires are on LP-EM through UL 924 relays (EM_EVERY), which bring them on at loss of normal power.
EQ_ROOM_CONTROLS = "manual switch (C405.2 exception 1: automatic shutoff could endanger safety; NEC 110.26(D))"
# The back-of-house rooms P02 to P05 and 107 are open to the structure (the architect's Ceiling Finish "Open"), the
# deck or slab 10 to 16 ft over their floors, where a lay-in ceiling would close off what is over the equipment (P05:
# the dedicated electrical space up to the structural ceiling, NEC 110.26(E)): they have type D1, the garage's
# vapor-tight type D without its integral sensor, chain-hung at the design height (LTG-01 Mounting heights). Their
# lighting is switched by their own controls below: the manual switch of the electrical rooms, or a manual-on ceiling
# sensor of the room (sensor_points: the elevator machine rooms and storage P04, a storage room of C405.2.1 item 12,
# whose sensor must come on by hand, C405.2.1.1 item 2); only the garage's type D switches itself (check_integral).
SPACES = {
    "P01": ("Parking area, interior", "D", 9.0, 0.0, 5.0, 1.0, "LP-H",
            "integral occupancy sensors reduce >= 30 % in zones <= 3,600 ft2 (C405.2.9); time switch", "garage"),
    "P05": ("Electrical/mechanical room", "D1", 9.0, 2.5, 30.0, 0, "LP-H", EQ_ROOM_CONTROLS, ""),
    "P02": ("Electrical/mechanical room", "D1", 9.0, 2.5, 30.0, 0, "LP-H", MR_CONTROLS, ""),
    "P03": ("Electrical/mechanical room", "D1", 9.0, 2.5, 30.0, 0, "LP-H", MR_CONTROLS, ""),
    "P04": ("Storage room", "D1", 9.0, 2.5, 15.0, 0, "LP-H",
            "occupancy sensor: manual on, off within 15 min (C405.2.1.1)", ""),
    "107": ("Electrical/mechanical room", "D1", 8.5, 2.5, 30.0, 0, "LP-H", EQ_ROOM_CONTROLS, "street"),
    "106": ("Lobby", "H", 14.0, 0.0, 10.0, 0, "LP-H", "time switch, dimming (C405.2.2, C405.2.3)", "street"),
    # retail 105 is open to the structure (the architect's Ceiling Finish "Open", as stores 108 and 109): type C
    # pendants as in 108 and 109, their bottoms 8.0 ft above the floor, under most of the ducts and pipes that cross
    # the sales floor (the deck is 11 ft up, the beams 9.3 ft); one that would come within MEP_CLEAR of a lower duct or
    # pipe hangs lower or moves (Mounting heights, below; LTG-01 lists each)
    "105": ("Sales area", "C", 8.0, 2.5, 30.0, 0, "RP-105", "occupancy sensor + time switch, accent on own control",
            "street"),
    "108": ("Sales area", "C", 14.0, 2.5, 30.0, 0, "RP-108", "occupancy sensor + time switch, accent on own control",
            "street"),
    "109": ("Sales area", "C", 13.0, 2.5, 30.0, 0, "RP-109", "occupancy sensor + time switch, accent on own control",
            "street"),
    "101": ("Dining area, family", "H", 11.0, 2.5, 15.0, 0, "KP-101", "time switch, dimming", "street"),
    # cafe kitchen 102, open to the structure too: type D2 on aircraft cable 7.75 ft above the floor, under the
    # supply duct loop (8.42 ft), laid out by its work zones (KITCHEN, FIXED)
    "102": ("Food preparation area", "D2", 7.75, 3.0, 50.0, 0, "KP-101", "manual-on occupancy sensor", "street"),
    # mezzanine pendants hang below the W16/W18 beams (bottom 8.75 ft above the mezzanine floor, COORD-01)
    "200": ("Dining area, family", "H", 7.5, 2.5, 15.0, 0, "KP-101", "time switch, dimming", "street"),
    # corridors: type G1, without an integral sensor; the room controller and its ceiling occupancy sensor
    # (sensor_points) reduce them 50 % when unoccupied, and dim those in a daylight zone (502).
    # L2 corridor: the G1 luminaires are on the model's ceiling (8.33 ft, under the 16K6 joists at 8.92 ft, COORD-01);
    # 8.5 ft is the ceiling height they need where the model has no ceiling (Mounting heights, below)
    "201": ("Corridor", "G1", 8.5, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction (C405.2.1.4, C405.2.1.5)",
            ""),
    "302": ("Corridor", "G1", 9.0, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction", ""),
    "402": ("Corridor", "G1", 9.0, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction", "typical"),
    "502": ("Corridor", "G1", 9.0, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction", ""),
    "301": ("Office, open plan", "C", 9.0, 2.5, 35.0, 0, "OP-301", "occupancy zones <= 600 ft2, dimming", ""),
    "401": ("Office, open plan", "C", 9.0, 2.5, 35.0, 0, "OP-401", "occupancy zones <= 600 ft2, dimming", "office"),
    "501": ("Office, open plan", "C", 9.0, 2.5, 35.0, 0, "OP-501", "occupancy zones <= 600 ft2, dimming", ""),
}
# An integral occupancy sensor (photometry TYPES integral_sensor: types D and G) turns its luminaire up to full output
# by itself when it sees someone. That is allowed only where full automatic-on control is: interior parking
# (C405.2.9), corridors (C405.2.1.4), stairways and the other spaces of C405.2.1.1 exception 1 (restrooms, locker
# rooms, lobbies). Every other space needs a sensor that comes on by hand or to 50 % at most and turns off within 15
# minutes (C405.2.1.1 items 1 and 2), and the electrical rooms a manual switch (NEC 110.26(D)). A space whose controls
# rely on integral sensors says so ("integral") and has such a type, and a space with such a type relies on them: so
# sensor_points adds no ceiling sensor to it, and no second control system (a room controller with its ceiling
# sensor, a manual switch, a manual-on or vacancy sensor) works the same luminaires. The stairs are checked too.
AUTO_ON_SPACES = ("Parking area, interior", "Corridor", "Stairwell", "Restroom", "Locker room", "Lobby",
                  "Lobby, for an elevator")


def check_integral(num, space, tag, controls):
    """Stop the build where a space's luminaire type and its controls disagree on integral occupancy sensors."""
    has = bool(TYPES[tag].get("integral_sensor"))
    assert has == ("integral" in controls), (
        f"{num}: type {tag} {'has an' if has else 'has no'} integral sensor, but its controls "
        f"{'do not rely' if has else 'rely'} on integral sensors ({controls})")
    assert not has or space in AUTO_ON_SPACES, (
        f"{num}: type {tag} has an integral sensor, which turns it on by itself: not in a {space} (C405.2.1.1 item 2 "
        "and exception 1)")


for _n, _s in SPACES.items():
    check_integral(_n, _s[0], _s[1], _s[7])
# daylight-responsive control (C405.2.4) is not part of the strings above: daylight.py works out the sidelit zones
# of every space next to fenestration from the model glazing, and the main block adds what it found to the space's
# controls (required and shown on the plans, exempt, under the thresholds, or no zone)
# means-of-egress illumination on the central inverter (BC 1008.3, 1008.3.5): space -> every n-th luminaire of the
# layout is on LP-EM through a UL 924 relay (1 = all). P05 holds the service disconnect and utility 107 the central
# inverter ELI-1 and panel LP-EM: both are electrical equipment rooms (BC 1008.3.3 item 1). Retail 108 has an
# occupant load of 77 (> 74 for one exit, so two exits and aisle lighting, BC 1008.3.1). Cafe 101
# carries its own 43 occupants and the 57 of mezzanine 200, which egresses through it (BC 1004.1.1.1.2; 15 ft2 net
# per person, Table 1004.1.3): 100 > 74 for one exit (Table 1006.2.1), so the cafe aisles, the mezzanine path and
# the stair between them are on the inverter (BC 1008.3.1 items 1 and 3)
EM_EVERY = {"201": 1, "302": 1, "402": 1, "502": 1, "106": 1, "P01": 1, "P05": 1, "107": 1, "108": 3, "101": 2,
            "200": 2}
OCC_FT2 = {"101": 15.0, "200": 15.0, "108": 30.0}     # Table 1004.1.3: tables and chairs 15 net, mercantile 30 gross
LEVEL_Z = {lv["name"]: lv["elev"] for lv in ARCH["levels"]}
# stairs S1-S3: floor levels served, from the stair doors (S10-S16, S20-S26, S30-S36; S1 has no door at L2 but lands
# there). One type G at each floor landing, at the end of the stair where that floor's landing is, and one at each
# landing between floors (stair_points; BC 1008.3.2 item 2); area counted once per level served
STAIRS = {"S1": ["Parking", "L1 - Block 35", "L2", "L3", "L4", "L5", "R2"],
          "S2": ["Parking", "L1 - Block 43", "L2", "L3", "L4", "L5", "R2"],
          "S3": ["Parking", "L1 - Block 43", "L2", "L3", "L4", "L5", "R2"]}
STAIR_MOUNT = 8.0   # ft above the landing or tread below
# the stair luminaires (type G) have integral bi-level sensors, the stairs' only lighting control (C405.2 exception 2:
# none is required in interior exit stairways; C405.2.1.5 for the exit access stair of the cafe)
STAIR_CONTROLS = "integral bi-level sensors, 50 % reduction; all on the inverter (egress)"
FLIGHT_RISE = 12.0  # ft: the most a flight of stairs may rise between floor levels or landings (BC 1011.8)
# open stair from cafe 101 up to mezzanine 200 on M1 (E-102): the flight runs north along the east wall of the cafe,
# x -54.2 to -50.6, from the first riser at y 20.6 to the M1 landing (x -57.67 to -50.6, y 35.7 to 41.7), which
# opens west into the mezzanine. It is the mezzanine's only way out, an interior exit access stairway (BC 1008.3.1
# item 3, 1008.3.2 item 1). The cafe and mezzanine layouts leave it dark, so it gets its own type G luminaires on
# LP-EM: at the foot, over the middle of the flight (both on the east wall) and over the landing.
CAFE_STAIR = dict(number="101-ST", name="Cafe stair to mezzanine 200", base="L1 - Block 35", top="M1",
                  x=(-54.2, -50.6), y=(20.6, 35.7), landing=((-57.67, -50.6), (35.7, 41.7)))
# retail display track (C405.3.1 TRK, C405.3.2.2.1): runs along each store at these x, midway between the columns of
# general luminaires, 3 ft clear of the walls (the longest clear piece of each line); heads evenly spaced on the runs
# (the west run in 105 sits 6 in east of that line, clear of the 16K6 joist above it: COORD-01). A line the general
# layout puts a column on moves to the middle of a gap next to it (track_lines, TRACK_CLEAR).
TRACK_X = {"105": [-39.1, -30.2], "108": [18.6, 33.4], "109": [56.2]}
TRACK_INSET = 3.0
# a track line is split into runs where what is over it steps by more than TRACK_STEP ft (a floor edge, not a beam
# under the joists), the runs TRACK_GAP ft apart at the step and none shorter than TRACK_MIN ft (track_pieces)
TRACK_STEP, TRACK_GAP, TRACK_MIN = 2.0, 3.0, 4.0
ROUND_E = 0.17      # ft: radius of the type E head body (b2_families.py ROUND), the track's plan width for the check
# each run is protected by a permanent current limiter rated at the heads' current (12 W at 0.9 power factor),
# rounded up to 50 W; TRK is the limiters' wattage limit (Equation 4-9 TRK item 2)
PF_LED = 0.9
LIMITER_STEP = 50
# fixed layouts: P05 luminaires in two rows over the working spaces and the aisle between them, clear of the
# switchboards and meter centers (110.26(D)), each a chain-hung type D1 running north-south, its body 0.5 to 1 ft east
# of its point (local_rect): the west row over the 6 ft working space of the MSB (two) and, by the HDP, just east of
# its 3 ft working space (one); the east row in the aisle at the west edge of the working spaces in front of the meter
# centers and panelboards (MC-R; MC-C, MP-H and LP-H), clear of their plan labels. Five type D1 (5,200 lm each) give the
# room more lumens than the seven 2x2 troffers of the earlier layout did, at 190 W (LTG-01: average and minimum).
# Cafe kitchen 102 (KITCHEN), lit as a kitchen (NYC Health Code Article 81). 81.19(a)(1): at least 50 fc at the
# surfaces where food workers prepare and process food; 81.19(a)(2): 20 fc 30 in above the floor where hands and wares
# are washed and equipment and utensils are stored. Every counter and work table of the linked model (KITCHEN_ZONES,
# read off the plan as design.CASEWORK is; the export has no casework) but the pot sink is taken as a food preparation
# surface, 3.0 ft above the floor; the pot sink (ware washing) and the rest of the kitchen as the washing and storage
# areas at 30 in, so wherever the equipment layout puts the dishwasher, the sinks and the reach-ins they have their
# light. The cook line (K1 to K4) is under the Type I hood over the whole west alcove (HOOD, the footprint group HOOD
# draws on E-202.4): its lights are part of the hood, by the hood's manufacturer, listed with it for use in it,
# shielded and encased (81.19(b)), and give at least 50 fc at the cooking surfaces of K1 to K4, with their photometry
# in the hood submittal (E-102 kitchen note, 26 51 00 3.1); NYCECC C405.3.1 item 8 leaves them out of the connected
# lighting power. No general luminaire's body comes within HOOD_CLEAR of the hood (asserted), and the alcove is left
# out of the calculation of the general lighting. The general lighting is type D2 (gasketed,
# enclosed, 81.19(b); on aircraft cable, easily cleanable, 81.17(e)(3)) in three rows, each luminaire running along a
# counter over its front edge, where a cook stands: three over the north counter (the west one 0.6 ft off the hood,
# over the west end of the prep tables; the east one over the pot sink and on past the counter's end, over the aisle
# to door 102A in the northeast corner), three over the counter along the south face of the core partition, four over
# the south counters, clear of the K9 evaporator's junction box hung 8 ft up 2 ft off the south wall (devices.py).
# The partition stands full height (an inner loop of the room outline), so a row lights only its own side of it
# (evaluate: walls). Ten D2 (380 W) are within the space's allowance (Food preparation area 0.92 W/ft2, 398.7 W): the
# points are the insertions, each body 0.75 ft south of its point (local_rect), and the photometry of a designed
# layout takes each luminaire at the middle of its body, turned as it is placed (photo_xy). The room is open to the
# structure, as the architect shows it (no ceiling): the reflected light is taken over the whole height to the deck,
# with the exposed deck, joists, ducts and pipes as they come, unpainted (deck, OPEN_RHO). A light-colored finish over them,
# which 81.17(e)(2) asks of a kitchen's ceiling and the RFI to the architect is about (KITCHEN_RFI, COORD-01, E-102
# kitchen note), only adds light: the 81.19(a) results do not depend on the answer, and the luminaires hang under
# the ductwork either way.
FIXED = {"P05": [(57.2, -21.0), (57.2, -13.0), (62.0, -16.0), (57.2, -4.0), (62.0, -4.0)],
         "102": [(-87.5, 40.35), (-80.6, 40.35), (-71.4, 40.35), (-84.6, 33.35), (-78.8, 33.35), (-73.0, 33.35),
                 (-87.6, 28.35), (-83.2, 28.35), (-76.4, 28.35), (-72.5, 28.35)]}
KITCHEN = "102"
HOOD = (-99.07, 34.65, -90.10, 41.70)      # the Type I hood: the whole west alcove of 102, 9.0 ft by 7.05 ft
HOOD_CLEAR = 0.5                           # ft: no general luminaire's body this close to the hood in plan
KITCHEN_RFI = "RFI-04"                     # COORD-01 (coord_report.py issues): the ceiling finish of 102 (OPEN3)
# the work zones of 102: (name, box x0, y0, x1, y1, work plane ft, least fc (81.19(a)), what it is)
KITCHEN_ZONES = [
    ("north counter, prep tables", (-89.79, 39.3, -78.3, 41.7), 3.0, 50.0, "prep"),
    ("north counter, pot sink (ware washing)", (-78.3, 39.3, -71.0, 41.7), 2.5, 20.0, "wash"),
    ("partition counter", (-86.78, 30.67, -70.78, 35.42), 3.0, 50.0, "prep"),
    ("south counter, west", (-90.1, 25.45, -83.0, 28.0), 3.0, 50.0, "prep"),
    ("south counter, east", (-82.2, 25.45, -70.52, 28.45), 3.0, 50.0, "prep"),
    ("the rest of the kitchen (washing, storage, aisles)", None, 2.5, 20.0, "rest"),
]
# One method for every room (evaluate; LTG-01 Method). Under a ceiling of the model the uniform interreflected
# component (illum.interreflected) takes that ceiling at 80 % (walls 50 %, floor 20 %), its cavity to 1 ft over the
# luminaires or the room's height where that is lower. A room open to the structure, where no ceiling of the model is
# over more than OPEN_SHARE of its floor (deck: every room of the architect's Ceiling Finish "Open", and lobby 106,
# whose ceilings cover a quarter of it under its three-story volume), is computed to the deck: the cavity is the mean
# height of the floor, roof or structural deck over its floor, and the exposed deck, joists, ducts and pipes over it
# are taken as they come, unpainted: steel deck and joists, galvanized ducts, the cavities between them trapping
# light, OPEN_RHO (overhead, walls, floor). In kitchen 102 any finish the Health Code allows over them is light
# colored (81.17(e)(2)), so whatever the architect answers (KITCHEN_RFI) it only adds light: the 81.19(a) results do
# not depend on it.
OPEN_RHO = (0.30, 0.50, 0.20)
OPEN_SHARE = 0.5
DECK_GRID = 2.0         # ft: the grid (1 ft in from the walls) on which deck() looks up what is over the floor
_DECK = {}


def landings(floor):
    """The stair landings of the design over a floor at elevation `floor` that no floor of the export takes in: the
    cafe stair landing on M1 (CAFE_STAIR; the export has no stairs), over the east half of service passage 102A.
    [(x0, y0, x1, y1, z)]: its plan box and its walking surface, the elevation of its level (its framing is not in
    the model, so it is taken at its top), where that is more than overhead.MIN_GAP over the floor."""
    (x0, x1), (y0, y1) = CAFE_STAIR["landing"]
    z = LEVEL_Z[CAFE_STAIR["top"]]
    return [(x0, y0, x1, y1, z)] if z > floor + OH.MIN_GAP else []


def deck(num, loops, floor):
    """(share of the floor of room num with no ceiling of the model over it, mean height of the floor, roof or
    structural deck over its floor, ft above it): its outline loops, its floor at elevation `floor`, looked up on a
    DECK_GRID grid 1 ft in from its walls (overhead.ceiling_at; head_at without the beams, joists and ceilings), and
    under a stair landing that no floor of the export has (landings) the landing where it is lower."""
    if num not in _DECK:
        X, Y = grid_pts(loops, DECK_GRID, 1.0)
        if len(X) < 4:
            X, Y = grid_pts(loops, 1.0, 0.5)
        kinds = [OH.ceiling_at(float(x), float(y), floor)[2] for x, y in zip(X, Y)]
        lands = landings(floor)
        tops = []
        for x, y in zip(X, Y):
            t_ = OH.head_at(float(x), float(y), floor, joists=False, beams=False, ceilings=False)[0]
            for lx0, ly0, lx1, ly1, lz in lands:
                if lx0 <= x <= lx1 and ly0 <= y <= ly1 and (t_ is None or lz < t_):
                    t_ = lz
            if t_ is not None:
                tops.append(t_ - floor)
        assert kinds and tops, f"{num}: nothing over its floor"
        _DECK[num] = (sum(k_ != "ceiling" for k_ in kinds) / len(kinds), float(np.mean(tops)))
    return _DECK[num]
# coordination moves found in the Revit model check (calcs/nudges.py -> data/nudges.json)
_NP = os.path.join(ROOT, "data", "nudges.json")
NUDGE = json.load(open(_NP)) if os.path.exists(_NP) else {}


NUDGED = set()          # the coordination moves the final layouts take (nudged with final=True; checked in main)


def nudged(prefix, pts, final=False):
    """Apply the coordination moves to a layout: key f"{prefix}:{i}" moves point i if it is still where it was. final:
    the layout as placed (not a trial of the layout loop), whose moves are kept in NUDGED: a move of nudges.json that
    no final layout takes is stale (its layout changed), and the main block stops the build on it, since LTG-01 and
    COORD-01 count the moves in nudges.json."""
    out = []
    for i, (x, y) in enumerate(pts):
        n = NUDGE.get(f"{prefix}:{i}")
        if n and abs(n["orig"][0] - x) < 0.3 and abs(n["orig"][1] - y) < 0.3:
            x, y = round(x + n["d"][0], 2), round(y + n["d"][1], 2)
            if final:
                NUDGED.add(f"{prefix}:{i}")
        out.append((x, y))
    return out


def pockets():
    """POCKET: found by this run of lighting.py (pocket_rooms), else, for place.py and the reports that import it,
    read from lighting.json (load_pockets)."""
    if not POCKET and __name__ != "__main__":
        p = os.path.join(ROOT, "data", "lighting.json")
        if os.path.exists(p):
            load_pockets(json.load(open(p)))
    return POCKET


def loops_xy(num):
    if num not in ROOMS and num in pockets():
        return [[(p[0], p[1]) for p in loop] for loop in POCKET[num]["loops"]]
    return [[(p[0], p[1]) for p in loop[:-1]] if loop[0] == loop[-1] else [(p[0], p[1]) for p in loop]
            for loop in ROOMS[num]["loops"]]


def room(num):
    """The room record of num: a room of the model, or a room it has no room element for (POCKET)."""
    return POCKET[num] if num not in ROOMS and num in pockets() else ROOMS[num]


# --------------------------------------------------------------------------------------------
# Mounting heights: each luminaire by the floor under it and what is over it (LTG-01)
# --------------------------------------------------------------------------------------------
# SPACES mh, STAIR_MOUNT, EXT_MOUNT, SIGN_MOUNT and SCONCE_MOUNT are design heights of the luminaire (its insertion
# point, the bottom of its body) above the floor under it: the room's floor (its level plus its Base Offset), or the
# slab under the point where the floor is raised above that (the terrazzo of lobby 106, the storefront floor of retail
# 108, the beds of the green roof, the seating steps of the bandstand: overhead.floor_at). Where the body would reach
# above the lowest thing overhead (the next floor, roof or structural deck, a ceiling, the bottom chords of a joist
# bay or a beam: overhead.head_at), the luminaire goes no higher than that underside: a pendant on a shorter cable, a
# recessed or surface type in or on the lower ceiling or soffit, its top at the underside (overhead.fit). A surface
# type is on a surface: type G1 of the corridors of L2 to L5 wholly under the ceiling the model has over it
# (design_space stops the build if one is not); the dwelling unit type L on the furred ceiling wholly over it or the
# deck between the joists, moved off a joist line or the edge of a ceiling (unit_mount), and a pendant in the
# two-story spaces of the loft units (unit_layout). A recessed type goes only in a ceiling the model has over it
# (design_space stops the build otherwise): the electrical design adds no ceiling the architect does not show, and the
# rooms open to the structure (Ceiling Finish "Open": the cafe 101, kitchen 102, retail 105, 108 and 109, the
# back-of-house rooms) have hung luminaires. The back-of-house rooms (P02 to P05, 107: type D1) and the garage (type D)
# have their chain-hung type at its design height, the kitchen its type D2 on aircraft cable, and pendants (C, H) and
# track (E) hang at theirs, capped under what is over them.
# The linked HVAC and plumbing models (overhead.MEP: ducts, pipes, fittings, terminals, equipment): no luminaire's
# body comes within MEP_CLEAR (2 in) of one. A hung luminaire (pendant, chain-hung, track) hangs lower, by up to
# HANG_DROP, never with its bottom under HEADROOM over its floor; a wall luminaire (exit sign, sconce, the stair type
# G on its wall) goes lower the same way, its bottom never under HEADROOM either, and an exit sign never under the
# head of its door's frame (mep_hang, exit_signs: a sign lower than the head would hang in front of the opening, not
# on the wall; where no such height clears it, it goes higher over the door or off the wall). A luminaire of a space
# that no height clears moves in plan to the nearest spot within MEP_REACH that does (design_space off_mep, as nudges.py
# moves them); a surface or recessed one, which has no other height, only so; the unit type L moves as the ceiling
# devices do (overhead.on_ceiling); a track's heads slide along it, and the run hangs lower, down to HEADROOM
# (accent). LTG-01 lists what moved and what set each lower height; place.py checks every element again.
# The stair luminaires and the sconces keep their design heights on their walls unless the MEP sets them lower; an
# exit sign is SIGN_MOUNT above the floor, or SIGN_GAP over the head of a taller door's frame (sign_over_door). The
# photometry takes each luminaire at its own height and each grid point at the floor under it.
ON_CEILING = ("surface", "recessed")  # mountings on or in a ceiling (mode): at the model's ceiling where it has one
HUNG_MODES = ("pendant", "chain-hung", "track")   # mountings that hang from what is over them (mode)


def mode(tag):
    """The mounting of type tag (luminaires.json mount) before any alternative: "surface" of "surface/pendant"."""
    return TYPES[tag]["mount"].split("/")[0].split(";")[0].strip()


WALL_REACH = 2.0                    # ft: the farthest a linear luminaire moves to come clear of a wall (design_space)
MEP_REACH = 4.0                     # ft: the farthest a luminaire of a space moves to come clear of the MEP (off_mep)
HANG_DROP = 1.25        # ft: the most a hung or wall luminaire goes under its height to clear the linked MEP (15 in
#                         on a longer cable, chain or stem keeps it on its layout; a deeper one moves in plan instead)
HEADROOM = 7.0          # ft: no hung or wall luminaire's bottom under this over its floor when it goes lower for the
#                         MEP (NYC BC 1003.3.1: 84 in headroom under protruding objects over any walking surface, door
#                         closers and stops alone down to 78 in; 1003.3.3, the 4 in limit on objects 27 to 80 in up,
#                         limits how far an object projects, not the headroom)
_MOUNT = {}


def space_rot(num, tag):
    """Plan rotation of the luminaires of a space as place.py inserts them: linear types along the room's longer
    side."""
    if tag not in LINEAR:
        return 0.0
    xs = [p[0] for p in loops_xy(num)[0]]
    ys = [p[1] for p in loops_xy(num)[0]]
    return math.pi / 2 if max(ys) - min(ys) > max(xs) - min(xs) else 0.0


def lum_rect(tag):
    return local_rect(dict(cat="luminaire", family="SNW Luminaire", type=f"Type {tag}"))


def mep_hang(tag, x, y, rot, m, on_ceiling, depth=None, low=None):
    """The linked MEP over a luminaire of type tag mounted as m (mount: floor, z, h, what) at (x, y), turned by rot:
    m unchanged where its body clears every MEP body by MEP_CLEAR; else, for a type that may hang lower (a hung or wall
    type: HEADROOM above its floor at the least, or `low` where that is higher (an exit sign: the head of its door's
    frame), and by HANG_DROP at the most), the highest insertion under m["z"] where it clears them, what sets it the
    MEP it hangs under; else m with "mep", what it meets. A surface or recessed type (on_ceiling) has no other height:
    on a ceiling of the model only what hangs below the ceiling counts, in it what is above it too."""
    depth = LUM[tag]["D"] if depth is None else depth
    pts = OH.foot(x, y, rot, lum_rect(tag), shrink=0.0)
    recessed = mode(tag) == "recessed"
    kind = "ceiling" if on_ceiling and not recessed and m["what"].startswith("ceiling ") else None
    hits = OH.mep_on(pts, m["z"] + depth, depth, kind)
    out = dict(m, z0=m["z"], mep="")
    if not hits:
        return out
    lo = m["z"]
    if not on_ceiling and mode(tag) != "ground":
        lo = max(m["floor"] + max(HEADROOM, low or 0.0), m["z"] - HANG_DROP)
    z = OH.mep_free(pts, m["z"], depth, lo) if lo < m["z"] - 1e-9 else None
    if z is None:
        # what it meets at its height and, where it may hang lower, the lowest body that stops it within its reach
        below = OH.mep_hits(pts, lo, m["z"] + depth) if lo < m["z"] - 1e-9 else []
        under = f", and under it {OH.mep_text(below, m['floor'])}" if below and below[0][0] is not hits[0][0] else ""
        return dict(out, mep=OH.mep_text(hits, m["floor"]) + under)
    return dict(out, z=z, h=z - m["floor"], what=mep_under(pts, z, depth, m["floor"]), capped=True)


def mount(tag, x, y, z_ref, h, rot=0.0, floor_min=None, on_ceiling=None, outdoor=False, low=None):
    """A luminaire of type tag inserted at (x, y), h ft above the floor under it (found from z_ref, the room's
    floor; at least floor_min, for a walking surface the export does not have, such as a stair tread), or lower where
    its body would reach above what is over it or into the linked MEP (mep_hang): dict(floor, z insertion elevation,
    h above the floor, what sets it ("" where the design height holds), z0 the insertion before the MEP, mep (what it
    still meets, "" where nothing)). A surface or recessed type (on_ceiling, by default from its mounting) is on or in
    a ceiling of the model over it at whatever height that is, a recessed one with its face at the ceiling and its
    body above it; where the model has none, a surface one is on the structure (its top at the underside of what is
    over it) and a recessed one at h (design_space stops the build on it: no room has a ceiling the model does not
    show). outdoor: the luminaire is in an outdoor space, where a ceiling of any level over it counts
    (overhead.head_at: the soffit over 103). low: the lowest its bottom may go over the floor for the MEP where that is
    over HEADROOM (mep_hang)."""
    if on_ceiling is None:
        on_ceiling = mode(tag) in ON_CEILING
    k = (tag, round(x, 3), round(y, 3), round(z_ref, 3), round(h, 3), round(rot, 4), floor_min, on_ceiling, outdoor,
         None if low is None else round(low, 3))
    if k not in _MOUNT:
        recessed = mode(tag) == "recessed"
        m = OH.mount(x, y, rot, lum_rect(tag), z_ref, h, LUM[tag]["D"], floor_min=floor_min,
                     at_head=("ceiling" if recessed else True) if on_ceiling else False,
                     outdoor=outdoor, recessed=on_ceiling and recessed)
        _MOUNT[k] = mep_hang(tag, x, y, rot, m, on_ceiling, low=low)
    return _MOUNT[k]


def mep_clear(m, what):
    """Stop the build on a luminaire that no height or move takes clear of the linked MEP (mount: mep)."""
    assert not m.get("mep"), f"{what} is within {OH.MEP_CLEAR * 12:.0f} in of {m['mep']}"
    return m


ROOMS_ON = {}
for _n, _r in ROOMS.items():
    if _r.get("loops"):
        ROOMS_ON.setdefault(_r["level"], []).append(_n)
FLOOR_SUNK = 8.0      # ft: a room whose floor is more than this below its level is a shaft through several stories


def room_at(level, x, y):
    """The room of `level` whose outline takes in (x, y), or None."""
    for num in ROOMS_ON.get(level, []):
        if inside(np.array([x]), np.array([y]), loops_xy(num))[0]:
            return num
    return None


def floor_ref(level, x, y):
    """The floor an element on `level` at (x, y) is measured from, before a raised floor under it (overhead.floor_at
    takes it from there): the floor of a room of that level whose outline takes in the point (its level plus its Base
    Offset: retail 108 at -3'-6", mezzanine 200 at M1), unless that room is a shaft through several stories (stair S3
    is a room of L2 that starts at the garage); else the floor of that level over the point nearest the level (a floor
    set below its level: the loft of unit 405, on L5 at -2'-4"; a stair landing); else the level itself. In an outdoor
    room it is the highest floor slab over the point up to the room's height over its floor: nothing is built over an
    outdoor floor, and the seating steps of the bandstand R101 rise 6 ft over its stage, more than overhead.floor_at
    climbs from one slab to the next. place.py, the exterior luminaires and the LTG-01 mounting table
    (ltg_report.py) measure from it."""
    lz = LEVEL_Z[level]
    for num in ROOMS_ON.get(level, []):
        base = daylight.room_base(ROOMS[num], LEVEL_ELEV)
        if base is not None and lz - base <= FLOOR_SUNK and inside(np.array([x]), np.array([y]), loops_xy(num))[0]:
            if num in DAYLIGHT_OUTDOOR:
                return max([s["top"] for s in OH.SLABS if s["kind"] == "floor" and OH.slab_over(s, x, y) and
                            base - OH.FLOOR_DOWN <= s["top"] <= base + ROOMS[num]["height"]] + [base])
            return base
    tops = [s["top"] for s in OH.SLABS if s["kind"] == "floor" and s["level"] == level and OH.slab_over(s, x, y)]
    return min(tops, key=lambda t: abs(t - lz)) if tops else lz


def mount_row(m, level):
    """One luminaire's mounting as lighting.json gives it: the floor under it, its height above that floor, its
    offset above the Revit level it is placed on (place.py), what sets it ("" where the design height holds), and
    mep_dz, how far it hangs lower to clear the linked MEP, where it does (mep_hang)."""
    dz = round(m.get("z0", m["z"]) - m["z"], 2)
    return dict(floor=round(m["floor"], 3), h=round(m["h"], 2), off=round(m["z"] - LEVEL_Z[level], 3), lim=m["what"],
                **({"mep_dz": dz} if dz > 1e-3 else {}))


def inside(X, Y, loops):
    m = np.zeros_like(X, dtype=bool)
    for lp in loops:
        m ^= illum.point_in_poly(X, Y, lp)
    return m


def dist_all(X, Y, loops):
    return np.min([illum.dist_to_poly(X, Y, lp) for lp in loops], axis=0)


# the calculation grid of a room (evaluate): 2 ft points 2 ft in from its walls; where that leaves fewer than GRID_MIN
# points (a 3 x 3), as in the toilet rooms and closets, the grid and its inset halve until it does not, so the results
# cover the room and not a cluster at its middle (LTG-01 Method)
GRID_STEPS = ((2.0, 2.0), (1.0, 1.0), (0.5, 0.5), (0.25, 0.25))
GRID_MIN = 9


def calc_grid(loops):
    """(X, Y, spacing ft) of the calculation grid of a room with outline loops (GRID_STEPS, GRID_MIN)."""
    for sp, ins in GRID_STEPS:
        X, Y = grid_pts(loops, sp, ins)
        if len(X) >= GRID_MIN:
            break
    return X, Y, sp


def grid_pts(loops, spacing, inset):
    xs = [p[0] for lp in loops for p in lp]
    ys = [p[1] for lp in loops for p in lp]
    gx = np.arange(min(xs) + spacing / 2, max(xs), spacing)
    gy = np.arange(min(ys) + spacing / 2, max(ys), spacing)
    X, Y = np.meshgrid(gx, gy)
    X, Y = X.ravel(), Y.ravel()
    m = inside(X, Y, loops)
    if inset:
        m &= dist_all(X, Y, loops) >= inset - 1e-9
    return X[m], Y[m]


def layout(loops, tag, sx, sy, inset):
    xs = [p[0] for lp in loops for p in lp]
    ys = [p[1] for lp in loops for p in lp]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    nx = max(1, int(round((x1 - x0) / sx)))
    ny = max(1, int(round((y1 - y0) / sy)))
    gx = x0 + (np.arange(nx) + 0.5) * (x1 - x0) / nx
    gy = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny
    X, Y = np.meshgrid(gx, gy)
    X, Y = X.ravel(), Y.ravel()
    m = inside(X, Y, loops) & (dist_all(X, Y, loops) >= inset)
    return list(zip(X[m].round(2), Y[m].round(2)))


def photo_xy(tag, x, y, rot):
    """The middle of the body (local_rect) of a luminaire of type tag inserted at (x, y), turned by rot: where its
    light comes from."""
    r = lum_rect(tag)
    mx, my = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
    c, s_ = math.cos(rot), math.sin(rot)
    return x + mx * c - my * s_, y + mx * s_ + my * c


def lums_at(tag, pts, zs, rots=None):
    """The luminaires for illum.direct: at their insertion points, all turned 0 (rots None: the grid layouts), or at
    the middle of their bodies, turned as placed (rots, radians: the designed layouts, FIXED)."""
    out = []
    for k, ((x, y), z) in enumerate(zip(pts, zs)):
        if rots is None:
            out.append(dict(x=x, y=y, z=z, ies=ies_path(tag), rot=0.0, llf=LLF))
        else:
            px, py = photo_xy(tag, x, y, rots[k])
            out.append(dict(x=px, y=py, z=z, ies=ies_path(tag), rot=math.degrees(rots[k]), llf=LLF))
    return out


def crosses(lx, ly, X, Y, poly):
    """True where the plan segment from (lx, ly) to each point (X, Y) crosses an edge of polygon poly."""
    out = np.zeros(np.shape(X), dtype=bool)
    n = len(poly)
    for i in range(n):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % n]
        d1 = (bx - ax) * (ly - ay) - (by - ay) * (lx - ax)
        d2 = (bx - ax) * (Y - ay) - (by - ay) * (X - ax)
        d3 = (X - lx) * (ay - ly) - (Y - ly) * (ax - lx)
        d4 = (X - lx) * (by - ly) - (Y - ly) * (bx - lx)
        out |= (np.sign(d1) * np.sign(d2) < 0) & (np.sign(d3) * np.sign(d4) < 0)
    return out


def direct_lit(X, Y, lums, wpz, walls=None):
    """illum.direct at the points (X, Y) on the work plane wpz (ft, a number or one per point), the light of each
    luminaire stopped at the points a wall of `walls` stands between it and in plan (walls: plan polygons standing
    the full height of the room, the inner loops of its outline: the core partition of kitchen 102)."""
    if not walls:
        return illum.direct(X, Y, lums, wpz)
    W = np.broadcast_to(np.asarray(wpz, dtype=float), np.shape(X))
    E = np.zeros(np.shape(X), dtype=float)
    for lum in lums:
        m = ~np.any([crosses(lum["x"], lum["y"], X, Y, w) for w in walls], axis=0)
        if m.any():
            E[m] += illum.direct(X[m], Y[m], [lum], W[m])
    return E


def evaluate(loops, pts, tag, mh, wp, area, perim, room_h, zs=None, gfloor=None, rots=None, keep=None, walls=None,
             grid=None, rho=None):
    """Point-by-point illuminance on the work plane. Heights in ft above the room's floor: zs gives each luminaire's
    height (mh for all where None) and gfloor(X, Y) the floor under each grid point (the room's floor where None), so
    the work plane is wp above the floor it stands over. A designed layout (FIXED) gives rots, each luminaire's turn,
    and walls, the inner walls that block its light (lums_at, direct_lit). grid: the points (X, Y), else the room's
    calculation grid (calc_grid: 2 ft points 2 ft in from the walls, finer in the smallest rooms); keep(X, Y): the
    part of them that counts (kitchen 102: all but the hood). The uniform
    interreflected component takes a ceiling (80 %, walls 50 %, floor 20 %) 1 ft over the luminaires, or the room's
    whole height where it is lower; rho (a room computed to the deck, deck): room_h is then the mean height of the
    structure over its floor, the cavity, with these reflectances."""
    zs = [mh] * len(pts) if zs is None else zs
    lums = lums_at(tag, pts, zs, rots)
    if grid is not None:
        X, Y = grid
    else:
        X, Y, _ = calc_grid(loops)
    if keep is not None:
        m = keep(X, Y)
        X, Y = X[m], Y[m]
    wpz = wp + gfloor(X, Y) if gfloor is not None else wp
    E = direct_lit(X, Y, lums, wpz, walls) if lums else np.zeros_like(X)
    hm = float(np.mean(zs)) if lums else mh
    eir = (illum.interreflected(lums, area, perim, room_h, rho) if rho else
           illum.interreflected(lums, area, perim, min(room_h, hm + 1.0))) if lums else 0.0
    return E + eir, X, Y


def hood_gap(tag, x, y, rot):
    """Plan distance from the body of a luminaire to the kitchen hood (HOOD), 0 where it is under it."""
    c = OH.foot(x, y, rot, lum_rect(tag), shrink=0.0)
    hood = [(HOOD[0], HOOD[1]), (HOOD[2], HOOD[1]), (HOOD[2], HOOD[3]), (HOOD[0], HOOD[3])]
    return OH._poly_gap(c, hood)


def off_hood(X, Y):
    """The grid points of kitchen 102 the general lighting answers for: all but those under the hood."""
    return ~((X >= HOOD[0]) & (X <= HOOD[2]) & (Y >= HOOD[1]) & (Y <= HOOD[3]))


def kitchen_zones(pts, rots, zs, gfloor):
    """Illuminance in each work zone of kitchen 102 (KITCHEN_ZONES), each luminaire at its height zs over the floor,
    its body's middle and turn (lums_at), the core partition blocking (direct_lit): a 0.5 ft grid over each counter
    (0.25 ft in from its edges, inside the room) at its work plane, and over the rest of the kitchen (off the counters
    and the hood) at 30 in; the reflected light to the deck (deck). [dict(name, kind, wp, need, n, avg, min, max,
    max_min, ok)]."""
    r = ROOMS[KITCHEN]
    loops = loops_xy(KITCHEN)
    lums = lums_at(SPACES[KITCHEN][1], pts, zs, rots)
    share, cavity = deck(KITCHEN, loops, daylight.room_base(r, LEVEL_Z))
    assert share > OPEN_SHARE, "kitchen 102 is open to the structure"
    eir = illum.interreflected(lums, r["area"], r["perimeter"], cavity, OPEN_RHO)
    boxes = [z[1] for z in KITCHEN_ZONES if z[1] is not None]
    out = []
    for name, box, wp, need, kind in KITCHEN_ZONES:
        if box is not None:
            xs = np.arange(box[0] + 0.25, box[2] - 0.25 + 1e-9, 0.5)
            ys = np.arange(box[1] + 0.25, box[3] - 0.25 + 1e-9, 0.5)
            X, Y = (v.ravel() for v in np.meshgrid(xs, ys))
            m = inside(X, Y, loops)
        else:
            X, Y = grid_pts(loops, 0.5, 0.25)
            m = off_hood(X, Y)
            for b in boxes:
                m &= ~((X >= b[0]) & (X <= b[2]) & (Y >= b[1]) & (Y <= b[3]))
        X, Y = X[m], Y[m]
        E = direct_lit(X, Y, lums, wp + gfloor(X, Y), loops[1:]) + eir
        st = illum.stats(E)
        out.append(dict(name=name, kind=kind, box=list(box) if box else None, wp=wp, need=need, n=st["n"],
                        avg=round(st["avg"], 1), min=round(st["min"], 1), max=round(st["max"], 1),
                        max_min=round(st["max_min"], 1), ok=st["min"] >= need))
    return out


def mep_rows(prefix, pts, mt, moved, level):
    """What the linked MEP did to a layout, for LTG-01: [dict(key, frm (plan point before a move), to, dz (ft the
    insertion went down, 0 where it did not), h (ft above the floor under it, as placed), off (the MEP it moved off,
    "" where it did not move), under (the MEP it hangs under, "" where it did not go down))]."""
    out = []
    mv = {k: (frm, what) for k, frm, _, what in moved}
    for k, ((x, y), m) in enumerate(zip(pts, mt)):
        dz = round(m.get("z0", m["z"]) - m["z"], 2)
        if k in mv or dz > 1e-3:
            frm, off = mv.get(k, ((x, y), ""))
            out.append(dict(key=f"{prefix}:{k}", frm=[round(frm[0], 2), round(frm[1], 2)],
                            to=[round(x, 2), round(y, 2)], dz=dz, h=round(m["h"], 2), off=off,
                            under=m["what"] if dz > 1e-3 else ""))
    return out


def design_space(num):
    pk = POCKET.get(num)                            # a room with no room element in the model (pocket_rooms)
    space, tag, mh, wp, target, tmin, panel, controls, area_tag = pk["spec"] if pk else SPACES[num]
    r = room(num)
    loops = loops_xy(num)
    area, perim, h = r["area"], r["perimeter"], r["height"]
    t = TYPES[tag]
    # the room's floor: its level plus its Base Offset (a pocket: the floor of the room its door opens from)
    base = r["floor"] if pk else daylight.room_base(r, LEVEL_Z)
    rot = space_rot(num, tag)
    # a room lit from its wall (POCKET_ROOMS wall): its one luminaire on its wall at its height, as the stair
    # luminaires are (wall_spot; mount on_ceiling False), not on a ceiling or the structure
    wall = bool(pk and pk.get("wall"))
    # computed to the deck where no ceiling of the model is over more than OPEN_SHARE of the floor (deck)
    share, cavity = deck(num, loops, base)
    rho = OPEN_RHO if share > OPEN_SHARE else None

    def gfloor(X, Y):                               # floor under each grid point, ft above the room's floor
        return OH.floors_at(X, Y, base) - base

    def mnt(x, y, a):
        return mount(tag, x, y, base, mh, a, on_ceiling=False if wall else None)

    def mounts(pts, rots=None):
        return [mnt(x, y, a) for (x, y), a in zip(pts, rots or [rot] * len(pts))]

    # a designed layout (FIXED), or the one luminaire of a room lit from its wall: photometry at the middle of each
    # body, turned as placed (lums_at)
    designed = num in FIXED or wall
    walls = loops[1:] if designed else None         # the inner walls block the light of a designed layout
    keep = off_hood if num == KITCHEN else None      # the hood's own lights light under it
    rect = lum_rect(tag)

    def off_mep(pts, rots):
        """A luminaire that no height of its type takes clear of the linked MEP where it is (mount: mep) moves to the
        nearest spot within MEP_REACH ft where its body clears it, out of the walls and inside the room, 1 ft or more
        from the walls and 3 ft or more from the other luminaires (as calcs/nudges.py moves them), and in kitchen 102
        HOOD_CLEAR from the hood: [(i, from, to, what it was in)] in MOVED."""
        out = list(pts)
        mt = mounts(out, rots)
        n = int(round(MEP_REACH / 0.25))
        steps = sorted((i * i + j * j, i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)
                       if 0 < i * i + j * j <= n * n)
        moved = []
        for k, (x, y) in enumerate(pts):
            if not mt[k]["mep"]:
                continue

            def fits(px, py):
                c = OH.foot(px, py, rots[k], rect, shrink=0.0)
                return not WL.in_wall(r["level"], px, py, rots[k], rect) and \
                    bool(inside(np.array([p[0] for p in c]), np.array([p[1] for p in c]), loops).all()) and \
                    dist_all(np.array([px]), np.array([py]), loops)[0] >= 1.0 and \
                    all(math.hypot(px - ox, py - oy) >= 3.0 for j, (ox, oy) in enumerate(out) if j != k) and \
                    (num != KITCHEN or hood_gap(tag, px, py, rots[k]) >= HOOD_CLEAR) and \
                    not mnt(px, py, rots[k])["mep"]
            spot = next(((round(x + i * 0.25, 2), round(y + j * 0.25, 2)) for _, i, j in steps
                         if fits(x + i * 0.25, y + j * 0.25)), None)
            assert spot is not None, f"type {tag} luminaire {k} of {num} at ({x}, {y}) is within " \
                f"{OH.MEP_CLEAR * 12:.0f} in of {mt[k]['mep']}: no spot clear of it within {MEP_REACH} ft"
            out[k] = spot
            moved.append((k, (x, y), spot, mt[k]["mep"]))
        MOVED[:] = moved
        return out

    MOVED = []

    def off_framing(pts, rots):
        """A recessed luminaire whose body does not fit over the ceiling where it is (a joist or beam over the ceiling
        closer than the body is deep: mount puts its face under the ceiling) moves to the nearest spot within
        WALL_REACH ft where its face is in the ceiling, its body over it, out of the walls and inside the room, 1 ft
        or more from the walls and 3 ft or more from the other luminaires."""
        if mode(tag) != "recessed":
            return pts

        def sunk(m):
            return m["head"] is not None and m["z"] < m["head"] - 0.01
        out = list(pts)
        n = int(round(WALL_REACH / 0.25))
        steps = sorted((i * i + j * j, i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)
                       if 0 < i * i + j * j <= n * n)
        for k, (x, y) in enumerate(pts):
            if not sunk(mnt(x, y, rots[k])):
                continue

            def fits(px, py):
                c = OH.foot(px, py, rots[k], rect, shrink=0.0)
                return not WL.in_wall(r["level"], px, py, rots[k], rect) and \
                    bool(inside(np.array([p[0] for p in c]), np.array([p[1] for p in c]), loops).all()) and \
                    dist_all(np.array([px]), np.array([py]), loops)[0] >= 1.0 and \
                    all(math.hypot(px - ox, py - oy) >= 3.0 for j, (ox, oy) in enumerate(out) if j != k) and \
                    not sunk(mnt(px, py, rots[k]))
            spot = next(((round(x + i * 0.25, 2), round(y + j * 0.25, 2)) for _, i, j in steps
                         if fits(x + i * 0.25, y + j * 0.25)), None)
            assert spot is not None, f"type {tag} luminaire {k} of {num} at ({x}, {y}): its body does not fit over " \
                f"the ceiling within {WALL_REACH} ft"
            out[k] = spot
        return out

    def check(pts, mt=None, rots=None):
        """Illuminance and the target, minimum and egress tests of a layout: at the design height mh over the room's
        floor (mt None), or with each luminaire at its own height mt over the floor under each point; a designed
        layout with its luminaires turned as placed (rots) and its inner walls, and the kitchen without the hood and
        with its work zones (kitchen_zones)."""
        zs = None if mt is None else [m["z"] - base for m in mt]
        gf = None if mt is None else gfloor
        rr = (rots or [rot] * len(pts)) if designed else None
        E, X, Y = evaluate(loops, pts, tag, mh, wp, area, perim, cavity if rho else h, zs, gf, rots=rr, keep=keep,
                           walls=walls, rho=rho)
        st = illum.stats(E)
        # egress spaces must also pass 1 fc avg / 0.1 fc min / 40:1 on the emergency luminaires alone (BC 1008.3.5);
        # an egress space whose sensors take its lighting down to 50 % keeps 1 fc on the floor at its darkest point
        # so, by the same calculation on the floor (BC 1008.2.3, 1008.2.1)

        def floor_min():
            return st["min"] if wp == 0 else illum.stats(evaluate(
                loops, pts, tag, mh, 0.0, area, perim, cavity if rho else h, zs, gf, rots=rr, keep=keep, walls=walls,
                rho=rho)[0])["min"]
        k = EM_EVERY.get(num)
        ok = st["avg"] >= target and (tmin == 0 or st["min"] >= tmin) and (
            k is None or egress_stats(loops, pts[::k], tag, mh, None if zs is None else zs[::k], gf)["ok"]) and (
            k is None or "50 % reduction" not in controls or 0.5 * floor_min() >= 1.0)
        if num == KITCHEN:
            zones = kitchen_zones(pts, rr, zs if zs is not None else [mh] * len(pts), gf or (lambda X_, Y_: 0.0))
            ok = ok and all(z_["ok"] for z_ in zones)
        return ok, E, X, Y, st

    def clear(pts):
        """(points, rotations) of a layout with its linear luminaires (LINEAR) clear of the walls of the linked plan
        and wholly inside the room: one whose body is in a wall turns to run the other way where that clears it
        (along the north-south leg of an L-shaped corridor), or else moves to the nearest spot within WALL_REACH ft
        where its body is clear of the walls and inside the room, run either way (at a slanted wall); one whose body
        reaches out of the room past its outline (over the wall end the outline of corridor 502 steps round) moves to
        the nearest such spot where it still runs its own way, else the other way."""
        rots = [rot] * len(pts)
        if tag not in LINEAR:
            return pts, rots
        rect = local_rect(dict(cat="luminaire", family="SNW Luminaire", type=f"Type {tag}"))
        turned = (rot + math.pi / 2) % math.pi

        def fits(x, y, a):
            c = OH.foot(x, y, a, rect, shrink=0.0)
            return not WL.in_wall(r["level"], x, y, a, rect) and \
                bool(inside(np.array([p[0] for p in c]), np.array([p[1] for p in c]), loops).all())
        out = []
        n = int(round(WALL_REACH / 0.25))
        steps = sorted((i * i + j * j, i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)
                       if 0 < i * i + j * j <= n * n)
        for k, (x, y) in enumerate(pts):
            if fits(x, y, rot):
                out.append((x, y))
                continue
            in_wall = WL.in_wall(r["level"], x, y, rot, rect)
            if in_wall and fits(x, y, turned):
                rots[k] = turned
                out.append((x, y))
                continue
            order = [(i, j, a) for _, i, j in steps for a in (rot, turned)] if in_wall else \
                [(i, j, rot) for _, i, j in steps] + [(i, j, turned) for _, i, j in steps]
            spot = next(((round(x + i * 0.25, 2), round(y + j * 0.25, 2), a) for i, j, a in order
                         if fits(x + i * 0.25, y + j * 0.25, a)), None)
            assert spot is not None, f"type {tag} luminaire {k} of {num} at ({x}, {y}): no spot clear of the walls"
            out.append(spot[:2])
            rots[k] = spot[2]
        return out, rots

    def lay(s, inset):
        # corridors: one row along the corridor (6 ft row pitch keeps a single line in the 6-8 ft corridors)
        return layout(loops, tag, s, 6.0, 1.5) if space == "Corridor" else layout(loops, tag, s, s, inset)

    # start from the lumen-method spacing and tighten until the average meets the target at the design height
    n_est = max(1, math.ceil(target * area / (t["lm"] * LLF * 0.6)))
    s = math.sqrt(area / n_est) * 2.5          # start sparse, tighten by 7 % steps: fewest luminaires that work
    inset = min(3.0, s / 2)
    best = None
    for _ in range(0 if num in FIXED or wall else 80):
        pts = lay(s, inset)
        if not pts:
            s *= 0.9
            if s < 1.0:                     # no spacing leaves a point that far from the walls
                break
            continue
        ok, E, X, Y, st = check(pts)
        best = (pts, s)
        if ok:
            break
        s *= 0.93
        inset = min(3.0, s / 2)
    # a room with no room element too small for the inset at any spacing (utility closet 101A, 2.95 by 2.1 ft, its
    # middle 1.05 ft from its walls) has one luminaire, at the middle of its outline: the layout of a room that size
    one = best is None and not (num in FIXED or wall)
    if one:
        assert pk, f"{num}: no layout leaves a luminaire {inset:.1f} ft from its walls"
        best = (layout(loops, tag, 1e3, 1e3, 0.0), math.sqrt(area))
        assert best[0], f"{num}: the middle of its outline is outside it"
    spot = wall_spot(num, loops, tag, r["level"], base, mh) if wall else None
    pts, s = (FIXED[num], s) if num in FIXED else ([spot[:2]], 0.0) if wall else best
    # then each luminaire at its own height over the floor under it (coordination moves applied); where the layout
    # no longer meets the target that way, the spacing tightens on until it does
    for _ in range(0 if num in FIXED or wall or one else 40):
        moved, rots = clear(nudged(f"ltg:{num}", pts))
        moved = off_mep(off_framing(moved, rots), rots)
        if check(moved, mounts(moved, rots), rots)[0]:
            break
        s *= 0.93
        inset = min(3.0, s / 2)
        pts = lay(s, inset) or pts
    pts, rots = ([spot[:2]], [spot[2]]) if wall else clear(nudged(f"ltg:{num}", pts, final=True))
    pts = off_mep(off_framing(pts, rots), rots)
    mt = [mep_clear(m, f"type {tag} luminaire {k} of {num}") for k, m in enumerate(mounts(pts, rots))]
    if mode(tag) == "recessed":
        # a recessed type only in a ceiling of the model over it: no room has a ceiling the model does not show
        bad = [k for k, m in enumerate(mt) if not m["what"].startswith("ceiling ")]
        assert not bad, f"type {tag} luminaires {bad} of {num} are recessed where the model has no ceiling"
    if num == KITCHEN:
        near = [k for k, ((x, y), a) in enumerate(zip(pts, rots)) if hood_gap(tag, x, y, a) < HOOD_CLEAR - 1e-6]
        assert not near, f"kitchen luminaires {near} within {HOOD_CLEAR} ft of the hood"
    if mode(tag) == "surface" and not wall:
        # a surface type of a space (G1: the corridors) goes only where a ceiling of the model is wholly over it:
        # nothing moves it off a joist line or the edge of a ceiling, as unit_mount moves the dwelling unit type L
        rect = local_rect(dict(cat="luminaire", family="SNW Luminaire", type=f"Type {tag}"))
        for k, ((x, y), a, m) in enumerate(zip(pts, rots, mt)):
            fp = OH.foot(x, y, a, rect)
            kind = OH.ceiling_at(sum(p[0] for p in fp) / len(fp), sum(p[1] for p in fp) / len(fp), m["floor"], fp)[2]
            assert kind == "ceiling", f"type {tag} luminaire {k} of {num} at ({x}, {y}) is surface-mounted but not " \
                f"wholly under a ceiling of the model ({kind})"
    ok, E, X, Y, st = check(pts, mt, rots)
    # a room with no room element has the one layout its rules give (a room lit from its wall, one luminaire): it
    # meets its target, minimum and egress tests with it
    assert ok or not pk, f"{num}: its layout does not meet its target, minimum or egress tests"
    zones = kitchen_zones(pts, rots, [m["z"] - base for m in mt], gfloor) if num == KITCHEN else None
    watts = len(pts) * t["w"]
    allow = nycecc.SBS_LPD[space] * area
    return dict(number=num, name=r["name"], level=r["level"], space=space, type=tag, count=len(pts),
                mount_ft=mh, workplane_ft=wp, spacing_ft=round(s, 1), area=round(area, 1), watts=watts,
                lpd=round(watts / area, 3), allowance_w=round(allow, 1), lpd_allow=nycecc.SBS_LPD[space],
                target_fc=target, avg_fc=round(st["avg"], 1), min_fc=round(st["min"], 1), max_fc=round(st["max"], 1),
                avg_min=round(st["avg_min"], 1), max_min=round(st["max_min"], 1), n_pts=st["n"], panel=panel,
                controls=controls, area_tag=area_tag, em_every=EM_EVERY.get(num, 0), meets=ok, floor_ft=round(base, 3),
                points=[[float(x), float(y)] for x, y in pts], rot=round(rot, 4),
                mounts=[dict(mount_row(m, r["level"]), **({"rot": round(a, 4)} if abs(a - rot) > 1e-6 else {}))
                        for m, a in zip(mt, rots)],
                mep=mep_rows(f"ltg:{num}", pts, mt, MOVED, r["level"]),
                **({"photometry": "designed: each luminaire at the middle of its body, turned as placed, the inner "
                                  "walls blocking"} if designed else {}),
                **({"to_deck": dict(cavity_ft=round(cavity, 2), rho=list(rho), open_share=round(share, 2))}
                   if rho else {}),
                **({"pocket": dict(doors=pk["doors"], of=pk["of"], loops=pk["loops"], ceiling=pk["ceiling"],
                                   wall=wall, perimeter=pk["perimeter"], height=pk["height"],
                                   contents=pk.get("contents", []))} if pk else {}),
                **({"kitchen": dict(zones=zones, hood=list(HOOD), hood_clear=HOOD_CLEAR,
                                    hood_gap=round(min(hood_gap(tag, x, y, a) for (x, y), a in zip(pts, rots)), 2))}
                   if zones else {}),
                grid=dict(x=X.round(1).tolist(), y=Y.round(1).tolist(), e=E.round(1).tolist()) if area_tag else None)


def door_xy(d):
    loc = d.get("loc") or {}
    if loc.get("pt"):
        return loc["pt"][0], loc["pt"][1], loc.get("rot") or 0.0
    if not d.get("bbox"):
        return None
    (x0, y0, _), (x1, y1, _) = d["bbox"]
    return (x0 + x1) / 2, (y0 + y1) / 2, 0.0


def door_mark(d):
    return ((d["params"].get("Mark") or [None, ""])[1]) or ""


def stair_landings(num, levels):
    """Floor landings of a stair: for each level it serves, (elevation, end), end 0 or 1 for the low or high end of
    the stair's long axis. The landing is the floor slab of that level inside the stair outline (within 1 ft of the
    floor's stair door sill, or of the level where the floor has no door; smaller than the shaft, so not a floor that
    runs over the whole shaft); where none is modeled, the door's end at the door sill, else the end below."""
    import re
    lp = loops_xy(num)[0]
    xs, ys = [p[0] for p in lp], [p[1] for p in lp]
    along_y = max(ys) - min(ys) >= max(xs) - min(xs)
    lo, hi = (min(ys), max(ys)) if along_y else (min(xs), max(xs))
    shaft = (max(xs) - min(xs)) * (max(ys) - min(ys))
    doors = {}
    for d in ARCH["doors"]:
        if re.match(rf"^{num}\d", door_mark(d)) and door_xy(d) and d["level"] not in doors:
            doors[d["level"]] = (door_xy(d), d["bbox"][0][2] if d.get("bbox") else LEVEL_Z[d["level"]])

    def end_of(c):
        return 0 if abs(c - lo) <= abs(c - hi) else 1

    out, end = [], 0
    for lvl in levels:
        z_ref = doors[lvl][1] if lvl in doors else LEVEL_Z[lvl]
        plates = [s for s in OH.SLABS if s["kind"] == "floor" and s["loops"] and abs(s["top"] - z_ref) <= 1.0 and
                  (s["box"][2] - s["box"][0]) * (s["box"][3] - s["box"][1]) < 0.8 * shaft and
                  inside(np.array([(s["box"][0] + s["box"][2]) / 2]), np.array([(s["box"][1] + s["box"][3]) / 2]),
                         [lp])[0]]
        if plates:
            p = max(plates, key=lambda s: s["top"])
            end = end_of((p["box"][1] + p["box"][3]) / 2 if along_y else (p["box"][0] + p["box"][2]) / 2)
            out.append((p["top"], end))
            continue
        if lvl in doors:
            (dx, dy, _), _ = doors[lvl]
            end = end_of(dy if along_y else dx)
        out.append((z_ref, end))
    return out


def stair_points(num, levels):
    """Landing luminaires of one stair: one over each floor landing (stair_landings) and one over each landing between
    two floors, each at the end of the stair and STAIR_MOUNT above its landing, or lower where what is over it is
    lower (mount). The flights between two floor landings are the fewest that keep each within FLIGHT_RISE and bring
    the stair to the end of the upper landing: an even number where both landings are at the same end (the switchback
    of the typical floors, its landing half way up at the other end), an odd number where they are at opposite ends
    (one flight under 12 ft of rise, no landing between). A landing between floors is taken at its share of the rise,
    or on the slab modeled there (the L1 - Block 37 landing of S2 between the garage and its street door), and its
    luminaire is listed with the floor it is nearer. Returns dicts (level, x, y, z_off above that level, rot, i, and
    the mount: floor, h, off, lim), i counting the luminaires of each level, the floor landing's first."""
    lp = loops_xy(num)[0]
    xs, ys = [p[0] for p in lp], [p[1] for p in lp]
    along_y = max(ys) - min(ys) >= max(xs) - min(xs)
    lo, hi = (min(ys), max(ys)) if along_y else (min(xs), max(xs))
    mid = (min(xs) + max(xs)) / 2 if along_y else (min(ys) + max(ys)) / 2
    ends = (lo + 1.5, hi - 1.5)          # luminaire on the end wall, 1.5 ft in
    rot = 0.0 if along_y else round(math.pi / 2, 4)
    land = stair_landings(num, levels)
    per = {lvl: [(z, e)] for lvl, (z, e) in zip(levels, land)}
    for k in range(len(levels) - 1):
        (z0, e0), (z1, e1) = land[k], land[k + 1]
        n = max(1, math.ceil((z1 - z0) / FLIGHT_RISE - 1e-9))
        if (n % 2 == 0) != (e0 == e1):
            n += 1
        for j in range(1, n):
            lv = levels[k] if j / n <= 0.5 else levels[k + 1]
            per[lv].append((z0 + (z1 - z0) * j / n, e0 if j % 2 == 0 else 1 - e0))
    out = []
    for lvl in levels:
        for i, (z, e) in enumerate(per[lvl]):
            x, y = (mid, ends[e]) if along_y else (ends[e], mid)
            m = mep_clear(mount("G", x, y, z, STAIR_MOUNT, rot, on_ceiling=False), f"stair {num} luminaire on {lvl}")
            out.append(dict(level=lvl, x=round(x, 2), y=round(y, 2), z_off=round(m["z"] - LEVEL_Z[lvl], 2), rot=rot,
                            i=i, **mount_row(m, lvl)))
    return out


def stairs():
    out = []
    for num, levels in STAIRS.items():
        r = ROOMS[num]
        area = r["area"] * len(levels)
        pts = stair_points(num, levels)
        n = len(pts)               # one G luminaire at each landing and one at each intermediate landing
        w = n * TYPES["G"]["w"]
        allow = nycecc.SBS_LPD["Stairwell"] * area
        check_integral(num, "Stairwell", "G", STAIR_CONTROLS)
        out.append(dict(number=num, name="Stair", space="Stairwell", type="G", count=n, area=round(area, 1),
                        watts=w, lpd=round(w / area, 3), allowance_w=round(allow, 1),
                        lpd_allow=nycecc.SBS_LPD["Stairwell"], panel="LP-EM", levels=levels,
                        basis=f"{r['area']:.0f} ft2 x {len(levels)} levels",
                        controls=STAIR_CONTROLS, points=pts))
    return out


def surface_on(X, Y, Z, lums):
    """Direct illuminance on horizontal surfaces at heights Z (treads and landings); a luminaire lights only the
    surfaces at least 0.5 ft below it."""
    E = np.zeros_like(X, dtype=float)
    for lum in lums:
        m = lum["z"] - Z > 0.5
        if m.any():
            E[m] += illum.direct(X[m], Y[m], [lum], Z[m])
    return E


def cafe_stair():
    """The cafe stair: its luminaires (a row of the stairs table) and its egress check on the treads and the M1
    landing, with these luminaires alone (BC 1008.3.5)."""
    c = CAFE_STAIR
    rise = LEVEL_Z[c["top"]] - LEVEL_Z[c["base"]]
    (x0, x1), (y0, y1) = c["x"], c["y"]
    (lx0, lx1), (ly0, ly1) = c["landing"]
    outline = [(x0, y0), (x1, y0), (x1, ly1), (lx0, ly1), (lx0, ly0), (x0, ly0)]

    def tread(y):                       # walking surface along the flight, ft above the cafe floor
        return rise * np.clip((np.asarray(y, dtype=float) - y0) / (y1 - y0), 0.0, 1.0)

    xw, yf, ym = round(x1 - 0.5, 2), round(y0 + 1.0, 2), round((y0 + y1) / 2, 2)
    pts = []
    # STAIR_MOUNT above the tread or landing under each, or lower where what is over it is lower (mount)
    for lvl, x, y, rot, i, walk in ((c["base"], xw, yf, round(math.pi / 2, 4), 0, float(tread(yf))),
                                    (c["base"], xw, ym, round(math.pi / 2, 4), 1, float(tread(ym))),
                                    (c["top"], round((lx0 + lx1) / 2, 2), round((ly0 + ly1) / 2, 2), 0.0, 0, 0.0)):
        zw = LEVEL_Z[lvl] + walk
        m = mep_clear(mount("G", x, y, zw, STAIR_MOUNT, rot, floor_min=zw, on_ceiling=False),
                      f"cafe stair luminaire {i} on {lvl}")
        pts.append(dict(level=lvl, x=x, y=y, z_off=round(m["z"] - LEVEL_Z[lvl], 2), rot=rot, i=i, **mount_row(m, lvl)))
    lums = [dict(x=p["x"], y=p["y"], z=LEVEL_Z[p["level"]] - LEVEL_Z[c["base"]] + p["z_off"], ies=ies_path("G"),
                 rot=math.degrees(p["rot"]), llf=LLF) for p in pts]
    X, Y = grid_pts([outline], 1.0, 1.0)
    E = surface_on(X, Y, tread(Y), lums)
    st = illum.stats(E)
    ok = st["avg"] >= 1.0 and st["min"] >= 0.1 and st["max_min"] <= 40.0
    area = (lx1 - lx0) * (ly1 - ly0)    # the M1 landing; the flight is inside cafe 101 and counted there
    w = len(pts) * TYPES["G"]["w"]
    check_integral(c["number"], "Stairwell", "G", STAIR_CONTROLS)
    row = dict(number=c["number"], name=c["name"], space="Stairwell", type="G", count=len(pts), area=round(area, 1),
               watts=w, lpd=round(w / area, 3), allowance_w=round(nycecc.SBS_LPD["Stairwell"] * area, 1),
               lpd_allow=nycecc.SBS_LPD["Stairwell"], panel="LP-EM", levels=[c["base"], c["top"]],
               basis="M1 landing; the flight is in 101",
               controls=STAIR_CONTROLS, points=pts,
               outline=[[x, y] for x, y in outline])
    egr = dict(number=c["number"], name=c["name"], em_count=len(pts), em_every=1, count=len(pts),
               em_points=[[p["x"], p["y"]] for p in pts], avg_fc=round(st["avg"], 2), min_fc=round(st["min"], 2),
               max_min=round(st["max_min"], 1), complies=ok,
               grid=dict(x=X.round(1).tolist(), y=Y.round(1).tolist(), e=E.round(2).tolist()))
    return row, egr


# --------------------------------------------------------------------------------------------
# Retail display (accent) lighting: C405.3.2.2.1 additional allowance, Equation 4-10
# --------------------------------------------------------------------------------------------
def retail_extra(sales_area):
    """Additional interior lighting power = 750 W + (Retail Area 1 x 0.40) (all floor area as area 1 here)."""
    return nycecc.RETAIL_EXTRA_BASE_W + nycecc.RETAIL_EXTRA_W_FT2[1] * sales_area


def track_run(loops, x):
    """(y0, y1) of the longest piece of the line at x that stays TRACK_INSET clear of the walls."""
    ys = np.arange(min(p[1] for lp in loops for p in lp), max(p[1] for lp in loops for p in lp), 0.25)
    xs = np.full_like(ys, x)
    ok = inside(xs, ys, loops) & (dist_all(xs, ys, loops) >= TRACK_INSET)
    best, run = (0.0, 0.0), []
    for y, o in zip(list(ys) + [None], list(ok) + [False]):
        if o:
            run.append(y)
        elif run:
            if run[-1] - run[0] > best[1] - best[0]:
                best = (float(run[0]), float(run[-1]))
            run = []
    return best


def track_pieces(x, a, b, base):
    """A track is one straight run at one height, so the clear piece (a, b) of the track line at x is split where
    what is over the line steps by more than TRACK_STEP (a floor edge: the front of retail 108 is open to the L3
    floor, its back is under the L2 floor), each run then TRACK_GAP / 2 clear of the step; runs shorter than
    TRACK_MIN are dropped. Returns [(y0, y1, [(y, lowest underside over the line there, what it is)])], the line
    sampled every 0.25 ft (closer than the narrowest beam flange, so no beam the line passes under is missed)."""
    foot = (-ROUND_E, -ROUND_E, ROUND_E, ROUND_E)
    samples = []
    for y in np.arange(a, b + 1e-9, 0.25):
        fz, _ = OH.floor_at(x, float(y), base)
        hd, what = OH.head_at(x, float(y), fz, OH.foot(x, float(y), 0.0, foot), zone=True)
        samples.append((float(y), hd, what))
    pieces, start = [], 0
    for i in range(1, len(samples) + 1):
        if i < len(samples):
            h0, h1 = samples[i - 1][1], samples[i][1]
            step = (h0 is None) != (h1 is None) or (h0 is not None and abs(h1 - h0) > TRACK_STEP)
            if not step:
                continue
        y0 = samples[start][0] + (TRACK_GAP / 2 if start else 0.0)
        y1 = samples[i - 1][0] - (TRACK_GAP / 2 if i < len(samples) else 0.0)
        if y1 - y0 >= TRACK_MIN:
            pieces.append((y0, y1, [s for s in samples if y0 - 1e-9 <= s[0] <= y1 + 1e-9]))
        start = i
    return pieces


TRACK_W = 1.5 / 12      # ft: width and depth of the track itself, along the tops of its heads (TRACK_D)
TRACK_D = 1.5 / 12
TRACK_SHIFT = 2.0       # ft: the farthest a track run moves across its line to keep its height clear of the MEP
TRACK_CLEAR = 2.0       # ft: the least plan distance from a track line to the body of a general luminaire of its store
                        # (track_lines): the heads aim clear of the pendants, and the run reads apart from a column


def track_line_ok(loops, x, a, b):
    """The track line at x from a to b is in the room and TRACK_INSET clear of its walls all along (track_run)."""
    ys = np.arange(a, b + 1e-9, 0.25)
    xs = np.full_like(ys, x)
    return bool((inside(xs, ys, loops) & (dist_all(xs, ys, loops) >= TRACK_INSET)).all())


def column_bands(num):
    """The x bands the bodies of a store's general luminaires take in plan (their footprints, as placed and turned),
    overlapping bands merged: the columns of its layout, sorted west to east."""
    d = DESIGN[num]
    rect = lum_rect(d["type"])
    spans = []
    for (x, y), m in zip(d["points"], d["mounts"]):
        fp = OH.foot(x, y, m.get("rot", d["rot"]), rect, shrink=0.0)
        spans.append((min(p[0] for p in fp), max(p[0] for p in fp)))
    bands = []
    for a, b in sorted(spans):
        if bands and a <= bands[-1][1] + 1e-6:
            bands[-1][1] = max(bands[-1][1], b)
        else:
            bands.append([a, b])
    return [tuple(b) for b in bands]


def band_gap(bands, x):
    """Plan distance from the line at x to the nearest band (0 inside one)."""
    return min(max(a - x, 0.0, x - b) for a, b in bands)


def track_lines(num):
    """The display track lines of a store: each TRACK_X line, kept midway between two columns of the store's general
    luminaires (column_bands). The general layout is a grid laid over the room's extents (layout), so the count it
    ends with sets where its columns fall: a line within TRACK_CLEAR of a luminaire body moves to the middle of a gap
    next to that column, the one whose line holds the longer clear run (track_run), and the gap must leave
    TRACK_CLEAR on both sides. (Computed to the deck, retail 109 takes 16 luminaires in columns 5.77 ft apart, one of
    them on its TRACK_X line at x 56.2, the middle of the store.) Returns [(x, how far it moved)]."""
    bands, loops = column_bands(num), loops_xy(num)
    out = []
    for x in TRACK_X[num]:
        if band_gap(bands, x) >= TRACK_CLEAR:
            out.append((x, 0.0))
            continue
        i = min(range(len(bands)), key=lambda k: (band_gap([bands[k]], x), k))
        mids = [round((bands[k][1] + bands[k + 1][0]) / 2, 2) for k in (i - 1, i) if 0 <= k < len(bands) - 1]
        mids = [m for m in mids if band_gap(bands, m) >= TRACK_CLEAR]
        assert mids, f"display track of {num} at x {x}: within {TRACK_CLEAR} ft of a column of its general " \
            f"luminaires, and no gap next to that column leaves {TRACK_CLEAR} ft on both sides"
        best = max(mids, key=lambda m: (round(-np.subtract(*track_run(loops, m)), 2), -abs(m - x)))
        out.append((best, round(best - x, 2)))
    return out


def mep_under(pts, z, depth, z_floor):
    """What sets a height mep_free found for a body `depth` deep over the footprint pts, inserted at z: the linked MEP
    body MEP_CLEAR over it (within a hair more), for LTG-01."""
    return OH.mep_text(OH.mep_hits(pts, z, z + depth, OH.MEP_CLEAR + 0.01), z_floor)


def accent(num):
    """Display track of one store: runs, heads, current limiters and the Equation 4-9 TRK wattage. Each run is at
    one height: the store's mounting height over the floor under each of its heads, or, where what is over the run's
    line is lower, with the heads' tops at the lowest underside over any part of it (the track passes under every beam
    it crosses; the stores are open to the structure, and the track hangs on stems at that height). The track and its
    heads clear the linked MEP by MEP_CLEAR: a head slides along its run, up to half the spacing of the heads less
    0.25 ft, to clear a duct or pipe at the run's height; where the track itself, or a head that no slide clears,
    would still be in one, the whole run hangs lower on its stems, never with the heads' bottoms under HEADROOM (the
    heads are aimed, so where the run hangs does not set where their light lands). Before a run hangs lower, it moves
    across its line, 0.25 ft at a time up to TRACK_SHIFT, to the nearest line that keeps its height, still TRACK_INSET
    clear of the walls and under no step of what is over it (a pipe stack or fitting near the run line: retail 108),
    and TRACK_CLEAR clear of the general luminaires (track_lines sets the lines; clear_ft, and moved where a line left
    its TRACK_X line). mep: what moved, for LTG-01 (off: the MEP it moved off; under: the MEP that sets a lower
    height)."""
    r = ROOMS[num]
    d = DESIGN[num]
    loops = loops_xy(num)
    n = math.ceil(r["area"] / 60.0)           # one track head per ~60 ft2 of sales floor
    lines, bands = track_lines(num), column_bands(num)
    runs = [(x, y0, y1, smp) for x, _ in lines
            for y0, y1, smp in track_pieces(x, *track_run(loops, x), d["floor_ft"])]
    total = sum(b - a for _, a, b, _ in runs)
    share = [n * (b - a) / total for _, a, b, _ in runs]       # heads shared by run length, largest remainder
    heads = [int(s) for s in share]
    for k in sorted(range(len(runs)), key=lambda k: heads[k] - share[k])[:n - sum(heads)]:
        heads[k] += 1
    # a run that gets no head (more runs than heads in a small store) is not built
    runs, heads = [r_ for r_, h in zip(runs, heads) if h > 0], [h for h in heads if h > 0]
    total = sum(b - a for _, a, b, _ in runs)
    out, pts, mts, mep = [], [], [], []
    D = LUM["E"]["D"]
    head = (-ROUND_E, -ROUND_E, ROUND_E, ROUND_E)

    def head_hits(x, py, zz):
        return OH.mep_hits(OH.foot(x, py, 0.0, head, shrink=0.0), zz, zz + D)

    def chan(x, a, b):
        return [(x - TRACK_W / 2, a), (x + TRACK_W / 2, a), (x + TRACK_W / 2, b), (x - TRACK_W / 2, b)]

    def solve(x, a, b, smp, h):
        """The run on the line x from a to b (smp: what is over it, track_pieces) with h heads: its height and its
        heads, the heads slid and the run lowered for the MEP (see above)."""
        hp = [[x, round(a + (j + 0.5) * (b - a) / h, 2)] for j in range(h)]
        floors = [OH.floor_at(px, py, d["floor_ft"])[0] for px, py in hp]
        z, what = min(floors) + d["mount_ft"], ""
        caps = [(hd, w_) for _, hd, w_ in smp if hd is not None]
        if caps:
            hd, w_ = min(caps)
            if z + D > hd + 1e-6:
                z, what = hd - D, w_
        # the linked MEP: the track itself along the run at the heads' tops, then each head (accent docstring)
        z0, lo, under = z, min(floors) + HEADROOM, ""
        reach = max(0.0, min((b - a) / h / 2 - 0.25, MEP_REACH))
        start = list(hp)
        c = chan(x, a, b)
        while True:
            hits = OH.mep_hits(c, z + D - TRACK_D, z + D)
            if hits:
                zc = OH.mep_free(c, z + D - TRACK_D, TRACK_D, lo + D - TRACK_D)
                assert zc is not None, f"display track of {num} at x {x}: within {OH.MEP_CLEAR * 12:.0f} in of " \
                    f"{OH.mep_text(hits, min(floors))}, and no height down to {HEADROOM} ft above the floor clears it"
                z, under = zc - (D - TRACK_D), mep_under(c, zc, TRACK_D, min(floors))
                continue
            new, stuck = [], None
            for px, py in start:
                if not head_hits(x, py, z):
                    new.append([px, py])
                    continue
                opts = sorted((abs(dy), dy) for dy in np.arange(-reach, reach + 1e-9, 0.25) if a <= py + dy <= b)
                spot = next((py + dy for _, dy in opts if not head_hits(x, py + dy, z)), None)
                if spot is None:
                    stuck = py
                    break
                new.append([px, round(float(spot), 2)])
            if stuck is None:
                hp = new
                break
            hits = head_hits(x, stuck, z)
            hfoot = OH.foot(x, stuck, 0.0, head, shrink=0.0)
            zh = OH.mep_free(hfoot, z, D, lo)
            assert zh is not None, f"display track head of {num} at ({x}, {stuck}): within " \
                f"{OH.MEP_CLEAR * 12:.0f} in of {OH.mep_text(hits, min(floors))}, and neither a slide of {reach} ft " \
                f"along its run nor a height down to {HEADROOM} ft above the floor clears it"
            z, under = zh, mep_under(hfoot, zh, D, min(floors))
        floors = [OH.floor_at(px, py, d["floor_ft"])[0] for px, py in hp]
        return dict(x=x, z=z, z0=z0, what=what if z0 - z <= 1e-3 else under, start=start, hp=hp, floors=floors,
                    dx=0.0, off="")

    for (x, a, b, smp), h in zip(runs, heads):
        lim = math.ceil(h * TYPES["E"]["w"] / PF_LED / LIMITER_STEP) * LIMITER_STEP
        s_ = solve(x, a, b, smp, h)
        if s_["z0"] - s_["z"] > 1e-3:
            # the run would hang lower for the MEP: the nearest line across it that keeps its height (see above)
            k = int(round(TRACK_SHIFT / 0.25))
            for dx in sorted((i * 0.25 for i in range(-k, k + 1) if i), key=lambda v: (abs(v), v)):
                x2 = round(x + dx, 2)
                if not track_line_ok(loops, x2, a, b) or band_gap(bands, x2) < TRACK_CLEAR:
                    continue
                pcs = track_pieces(x2, a, b, d["floor_ft"])
                if len(pcs) != 1 or abs(pcs[0][0] - a) > 0.01 or abs(pcs[0][1] - b) > 0.01:
                    continue
                s2 = solve(x2, a, b, pcs[0][2], h)
                if s2["z0"] - s2["z"] <= 1e-3 and s2["z"] >= s_["z0"] - 1e-3:
                    s_ = dict(s2, dx=dx, off=OH.mep_text(OH.mep_hits(chan(x, a, b), s_["z0"] + D - TRACK_D,
                                                                     s_["z0"] + D), min(s_["floors"])) or
                              next((OH.mep_text(head_hits(x, py, s_["z0"]), f) for (_, py), f in
                                    zip(s_["start"], s_["floors"]) if head_hits(x, py, s_["z0"])), ""))
                    break
        x, z, z0, what, hp, floors = s_["x"], s_["z"], s_["z0"], s_["what"], s_["hp"], s_["floors"]
        orig = [[x - s_["dx"], py] for _, py in s_["start"]]
        for j, (q0, q1) in enumerate(zip(orig, hp)):
            slid = abs(q0[1] - q1[1]) > 1e-6 or abs(q0[0] - q1[0]) > 1e-6
            if slid or z0 - z > 1e-3:
                # a head that slid along its run moved off what its first spot meets at the run's final height, and a
                # run that moved across its line off what it met on its first line; a run that went lower hangs under
                # what set its height (what)
                along = abs(q0[1] - q1[1]) > 1e-6
                offs = [s_["off"] if s_["dx"] else "", OH.mep_text(head_hits(x, q0[1], z), floors[j]) if along else ""]
                mep.append(dict(key=f"trk:{num}:{len(pts) + j}", frm=q0, to=q1, dz=round(z0 - z, 2),
                                h=round(z - floors[j], 2),
                                off="; ".join(o for k_, o in enumerate(offs) if o and o not in offs[:k_]),
                                under=what if z0 - z > 1e-3 else ""))
        off = round(z - LEVEL_Z[r["level"]], 3)
        assert band_gap(bands, x) >= TRACK_CLEAR - 1e-6, f"display track of {num} at x {x}: within {TRACK_CLEAR} ft " \
            "of a column of its general luminaires"
        mv = next(m_ for x_, m_ in lines if abs(x_ - (x - s_["dx"])) < 1e-6)
        out.append(dict(x0=x, y0=round(a, 2), x1=x, y1=round(b, 2), length_ft=round(b - a, 1), heads=h,
                        limiter_w=lim, off=off, lim=what, dz=round(z0 - z, 2), clear_ft=round(band_gap(bands, x), 2),
                        **({"shift": s_["dx"]} if s_["dx"] else {}),
                        **({"moved": dict(frm=round(x - s_["dx"] - mv, 2), to=round(x - s_["dx"], 2))} if mv else {})))
        pts += hp
        mts += [dict(floor=round(f, 3), h=round(z - f, 2), off=off, lim=what,
                     **({"mep_dz": round(z0 - z, 2)} if z0 - z > 1e-3 else {})) for f in floors]
    lim_w = sum(o["limiter_w"] for o in out)
    return dict(number=num, name=r["name"], level=r["level"], type="E", count=n, watts=n * TYPES["E"]["w"],
                track_ft=round(total, 1), limiter_w=lim_w, trk_w=lim_w, mount_ft=d["mount_ft"], panel=d["panel"],
                runs=out, points=pts, mounts=mts, mep=mep)


# --------------------------------------------------------------------------------------------
# Egress lighting (Building Code 1008.3: 1 fc average, 0.1 fc minimum at the floor, 40:1 max:min)
# --------------------------------------------------------------------------------------------
def egress_stats(loops, pts, tag, mh, zs=None, gfloor=None):
    """Emergency luminaires only, direct light (no interreflection credit), on a floor grid 1 ft in from the
    walls: the whole floor is treated as the path of egress, which is stricter than BC 1008.3.5 asks. Heights in ft
    above the room's floor: each luminaire's zs (mh for all where None), and the floor under each grid point
    gfloor(X, Y) (the room's floor where None)."""
    zs = [mh] * len(pts) if zs is None else zs
    lums = [dict(x=x, y=y, z=z, ies=ies_path(tag), rot=0.0, llf=LLF) for (x, y), z in zip(pts, zs)]
    X, Y = grid_pts(loops, 1.0, 1.0)
    E = illum.direct(X, Y, lums, gfloor(X, Y) if gfloor is not None else 0.0)
    st = illum.stats(E)
    st["ok"] = st["avg"] >= 1.0 and st["min"] >= 0.1 and st["max_min"] <= 40.0
    return dict(st, X=X, Y=Y, E=E)


def egress(num, every=1):
    """Every `every`-th luminaire of the space on the inverter; check the floor-level grid, each luminaire at its own
    height and each grid point at the floor under it."""
    d = DESIGN[num]
    pts = d["points"][::every]
    base = d["floor_ft"]
    zs = [LEVEL_Z[d["level"]] + m["off"] - base for m in d["mounts"][::every]]
    st = egress_stats(loops_xy(num), pts, d["type"], d["mount_ft"], zs,
                      lambda X, Y: OH.floors_at(X, Y, base) - base)
    return dict(number=num, name=room(num)["name"], em_count=len(pts), em_every=every, count=d["count"],
                em_points=pts, avg_fc=round(st["avg"], 2), min_fc=round(st["min"], 2), max_min=round(st["max_min"], 1),
                complies=st["ok"], grid=dict(x=st["X"].round(1).tolist(), y=st["Y"].round(1).tolist(),
                                             e=st["E"].round(2).tolist()))


# --------------------------------------------------------------------------------------------
# Dwelling units on the typical floor (L4) and the enlarged loft unit 405
# --------------------------------------------------------------------------------------------
TYPICAL_UNITS = ["403", "404", "405", "406", "407", "408", "409", "410"]
# Unit luminaires that the 10 ft grid puts on a partition or a stair (E-104). The export has whole units and no
# partitions or stairs, so the new points are read off the plan: 405/4 over the bathroom's laundry niche, 405/5 over
# the kitchen counter under the loft floor, 409/3 in the hall below the wall stub, 403/7 into the bathroom (the grid
# put it in the bathroom door, in the bathroom's north wall, and the bathroom had no luminaire), 405/2 and 405/3 off
# the loft stair (the grid put them over its foot and into its upper run) to the living room, 2 ft clear of it and
# evenly either side of the room's tag point (405/3 0.46 ft east of its column), so the room tag of E-104.1 stays there.
# (unit, grid point i): (grid point, new point). These are layout moves, not clash-check moves, so they are kept here
# and not in data/nudges.json (LTG-01 and COORD-01 count that file as the moves found by the clash check).
UNIT_MOVES = {("405", 4): ((-14.05, -3.06), (-12.60, -3.60)), ("405", 5): ((-2.62, -3.06), (-1.00, -6.00)),
              ("409", 3): ((56.16, -3.03), (56.16, -4.10)), ("403", 7): ((-34.89, -2.74), (-36.60, -5.90)),
              ("405", 2): ((-14.05, -13.66), (-14.05, -18.45)), ("405", 3): ((-2.62, -13.66), (-2.16, -18.45))}
UNIT_MH = 8.5           # ft above the floor under the luminaire: the bottom of a type L pendant (UNIT_PENDANT)
UNIT_PENDANT = 15.0     # ft: a type L luminaire under structure higher than this over its floor (the two-story
#                         spaces of the loft units, 21 to 26 ft) is a pendant; elsewhere the structure of a unit is at
#                         most 12'-10" over its floor and the luminaire is on it (unit_mount)
STAIR_CLEAR = 1.0       # ft: no unit luminaire of the story below within this of a loft stair in plan
STAIR_FC = 1.0          # fc on the tread runs of a stair within a dwelling unit, at least (NYC BC 1205.3.3)
UNIT_R = 0.58           # ft: radius of the round type L plan symbol (b2_families.py, annotate.py ROUND)


def unit_mount(lvl, x, y, ok):
    """Where a type L luminaire at (x, y) on level lvl goes (LTG-01 Mounting heights; type L "surface/pendant"): on
    the ceiling of the model over it (the 8'-0" furred ceilings of the units), else on the structure, the underside of
    the deck or slab between the joists and beams (overhead.on_ceiling, moved off a joist or beam line as the ceiling
    devices are; ok(x, y): where it may go), and where that structure is more than UNIT_PENDANT over its floor (the
    two-story spaces), a pendant from it with its bottom UNIT_MH above the floor. The linked MEP: on the ceiling or
    the structure it moves as the ceiling devices do (on_ceiling), a pendant hangs lower (mep_hang). Returns (x, y,
    offset above lvl, what it is on, the MEP it moved off or past (on_ceiling "off"; "" where the MEP played no
    part))."""
    rect = local_rect(dict(cat="luminaire", family="SNW Luminaire", type="Type L"))
    z_ref = floor_ref(lvl, x, y)
    fz, _ = OH.floor_at(x, y, z_ref)
    top, what, kind = OH.ceiling_at(x, y, fz, OH.foot(x, y, 0.0, rect))
    assert kind is not None, f"nothing over the type L luminaire at ({x}, {y}) on {lvl}"
    if kind != "ceiling" and top - fz > UNIT_PENDANT:
        # a pendant hangs lower to clear the linked MEP (mep_hang: a hung type), and stops the build where none does
        m = mep_hang("L", x, y, 0.0, dict(floor=fz, z=fz + UNIT_MH, h=UNIT_MH, what=""), False)
        mep_clear(m, f"type L pendant at ({x}, {y}) on {lvl}")
        return x, y, round(m["z"] - LEVEL_Z[lvl], 4), f"pendant from {what}" + (f", under {m['what']}" if m["what"]
                                                                                 else ""), ""
    m = OH.on_ceiling(x, y, rect, z_ref, LUM["L"]["D"], ok=ok, h=UNIT_MH)
    assert m["kind"] not in ("joist", "edge", None) and not m["mep"], \
        f"type L luminaire at ({x}, {y}) on {lvl}: no spot wholly under a ceiling or on the deck clear of the joists " \
        f"and the linked MEP within {OH.SHIFT} ft ({m['kind']}{', ' + m['mep'] if m['mep'] else ''})"
    return m["x"], m["y"], round(m["z"] - LEVEL_Z[lvl], 4), m["what"], m["off"] if m["moved"] else ""


def unit_mep(key, lvl, frm, to, off, was):
    """The LTG-01 row (mep_rows) of a type L luminaire that the linked MEP moved in plan (unit_mount: off it, or past
    it from a beam, joist or ceiling edge over its own spot): it keeps its height, measured from the floor under its
    new spot as place.py and LTG-01 measure it (floor_ref, a raised floor)."""
    fz, _ = OH.floor_at(to[0], to[1], floor_ref(lvl, to[0], to[1]))
    return dict(key=key, frm=[frm[0], frm[1]], to=[to[0], to[1]], dz=0.0, h=round(LEVEL_Z[lvl] + off - fz, 2),
                off=was, under="")


def tread_fc(num, lums):
    """[least direct illuminance on each tread run (fc, LLF)] of the loft stair of unit num, from the foot up
    (lofts.treads), from the luminaires lums (x, y, z above the unit's floor): 3 points along each tread by 5 across
    it, 6 in in from its sides. A luminaire lights a tread at least 0.5 ft below it (as surface_on), and one over the
    loft floor does not light a tread through that floor (a ray that crosses its plane inside its outline)."""
    import lofts as LF
    f = LF.FLOORS[num]
    zl = f["z"] - LF.room_floor(num)
    along_x = LF.STAIRS[num]["foot"] in ("W", "E")
    X, Y, Z, K = [], [], [], []
    for k, (x0, y0, x1, y1, z) in enumerate(LF.treads(num)):
        for a in (0.25, 0.5, 0.75):
            for b in np.linspace(0.5, (y1 - y0 if along_x else x1 - x0) - 0.5, 5):
                X.append(x0 + a * (x1 - x0) if along_x else x0 + b)
                Y.append(y0 + b if along_x else y0 + a * (y1 - y0))
                Z.append(z)
                K.append(k)
    X, Y, Z, K = (np.array(v, dtype=float) for v in (X, Y, Z, K))
    E = np.zeros_like(X)
    for lum in lums:
        m = lum["z"] - Z > 0.5
        if lum["z"] > zl:
            t = (lum["z"] - zl) / np.maximum(lum["z"] - Z, 1e-6)
            under = np.zeros_like(m)
            for lp in f["loops"]:
                under ^= illum.point_in_poly(lum["x"] + t * (X - lum["x"]), lum["y"] + t * (Y - lum["y"]), lp)
            m &= ~((Z < zl) & under)
        if m.any():
            E[m] += illum.direct(X[m], Y[m], [lum], Z[m])
    return [float(E[K == k].min()) for k in range(int(K.max()) + 1)]


def unit_layout(num):
    """The Type L luminaires of dwelling unit num: the 10 ft grid over the unit (3 ft in from its walls), with the
    UNIT_MOVES, and for a loft drawn (lofts.DRAWN: 405) the same grid over the loft floor without its stair landing,
    plus one over the landing, at the top of the stair. points: plan points; mount: [level, offset ft] of each, on a
    surface or a pendant (unit_mount); on: what each is on; story: "unit" or "loft". stair: the luminaires that light
    the loft stair, on a circuit of their own (Lighting 2 of the unit panel, panels.py) that the dimmers at the top
    and the foot of the stair control (place.py; 210.70(A)(2)(3)): the loft ones, then those of the story below
    nearest the foot of the stair, one by one, until every tread run has STAIR_FC (tread_fc; stair_fc: the least on
    each tread); the rest of the story below is Lighting 1."""
    import lofts as LF
    import walls as WL
    loops = loops_xy(num)
    pts = layout(loops, "L", 10.0, 10.0, 3.0)
    for (n, i), ((x0, y0), (x1, y1)) in UNIT_MOVES.items():
        if n == num:
            # the grid point must still be the one the move was read for, and the new point inside the unit
            assert abs(pts[i][0] - x0) < 0.3 and abs(pts[i][1] - y0) < 0.3, f"unit {num} grid point {i} has moved"
            assert inside(np.array([x1]), np.array([y1]), loops)[0], f"unit {num} luminaire {i} moved out of the unit"
            pts[i] = (x1, y1)
    pts = nudged(f"unit_ltg:{num}", pts, final=True)
    lvl = ROOMS[num]["level"]
    r = UNIT_R                  # as place.py checks the plan symbol

    def clear(lv, x, y, loops, stair):
        # no luminaire of the story below over or next to the loft stair, none in a wall of the plan (E-104.1)
        return (bool(inside(np.array([x]), np.array([y]), loops)[0]) and not WL.in_wall(lv, x, y, 0.0, (-r, -r, r, r))
                and not (stair and LF.on_stair(num, x, y, STAIR_CLEAR + r)))
    for i, (x, y) in enumerate(pts):
        assert clear(lvl, x, y, loops, True), f"unit {num} luminaire {i} at ({x}, {y}) is over its stair or in a wall"
    mount, on, story, mep = [], [], [], []
    for i, (x, y) in enumerate(pts):
        x0, y0 = x, y
        x, y, off, what, was = unit_mount(lvl, x, y, lambda px, py: clear(lvl, px, py, loops, True))
        if was:
            mep.append(unit_mep(f"unit_ltg:{num}:{i}", lvl, (x0, y0), (x, y), off, was))
        pts[i] = (x, y)
        mount.append([lvl, off])
        on.append(what)
        story.append("unit")
    if num in LF.DRAWN:
        f = LF.FLOORS[num]
        loft = layout(LF.main_floor(num), "L", 10.0, 10.0, 3.0)
        lx0, ly0, lx1, ly1 = LF.LANDINGS[num]["box"]
        loft.append((round((lx0 + lx1) / 2, 2), round((ly0 + ly1) / 2, 2)))
        loft = nudged(f"unit_ltg:{num}", [(0.0, 0.0)] * len(pts) + loft, final=True)[len(pts):]
        for x, y in loft:
            assert not WL.in_wall(f["level"], x, y, 0.0, (-r, -r, r, r)), \
                f"unit {num} loft luminaire ({x}, {y}) in a wall"
            lloops = [[(p[0], p[1]) for p in lp] for lp in f["loops"]]
            x0, y0 = x, y
            x, y, off, what, was = unit_mount(f["level"], x, y,
                                              lambda px, py: clear(f["level"], px, py, lloops, False))
            if was:
                mep.append(unit_mep(f"unit_ltg:{num}:{len(pts)}", f["level"], (x0, y0), (x, y), off, was))
            pts.append((x, y))
            mount.append([f["level"], off])
            on.append(what)
            story.append("loft")
    out = dict(number=num, type="L", count=len(pts), watts=len(pts) * TYPES["L"]["w"],
               efficacy=round(TYPES["L"]["lm"] / TYPES["L"]["w"], 1), points=[[float(x), float(y)] for x, y in pts],
               mount=mount, on=on, story=story, mep=mep)
    if num in LF.DRAWN and num in LF.STAIRS:
        z0 = LF.room_floor(num)
        lums = [dict(x=x, y=y, z=LEVEL_Z[m[0]] + m[1] - z0, ies=ies_path("L"), rot=0.0, llf=LLF)
                for (x, y), m in zip(pts, mount)]
        fx, fy = LF.foot_of(num)
        below = sorted((i for i, st in enumerate(story) if st == "unit"),
                       key=lambda i: math.hypot(pts[i][0] - fx, pts[i][1] - fy))
        stair = [i for i, st in enumerate(story) if st == "loft"]
        per = tread_fc(num, [lums[i] for i in stair])
        while min(per) < STAIR_FC and len(below) > 1:
            stair.append(below.pop(0))
            per = tread_fc(num, [lums[i] for i in stair])
        assert min(per) >= STAIR_FC, \
            f"unit {num}: {min(per):.2f} fc on a tread of the loft stair, under {STAIR_FC} fc (BC 1205.3.3)"
        out.update(stair=sorted(stair), stair_fc=[round(v, 2) for v in per])
    return out


# --------------------------------------------------------------------------------------------
# Exterior lighting, Lighting Zone 2 (R district with C overlay), Table C405.5.2(2)
# --------------------------------------------------------------------------------------------
def perimeter_points(num, spacing, offset):
    loop = loops_xy(num)[0]
    pts = []
    carry = 0.0
    n = len(loop)
    for i in range(n):
        (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        s = spacing - carry
        while s <= L:
            px, py = x0 + ux * s, y0 + uy * s
            # move inward by `offset`
            for sgn in (1, -1):
                qx, qy = px - uy * offset * sgn, py + ux * offset * sgn
                if illum.point_in_poly(np.array([qx]), np.array([qy]), loop)[0]:
                    pts.append((round(qx, 2), round(qy, 2)))
                    break
            s += spacing
        carry = L - (s - spacing)
    return pts


# S11B: stair S1 vestibule door to the pocket park; 101D: cafe 101 door to the pocket park. Both are passage-door
# types that open to the exterior.
OUTSIDE_DOORS = {"S11B", "101D"}
EXTERIOR_ROOMS = {"103", "104"}      # covered dining and the pocket park: rooms in the model, but outside the walls
# outdoor rooms for the daylight zones (daylight.py): glazing that faces one of them is exterior glazing. The street
# level ones above, and every room the model names as outdoor space (the L5 green roofs 503 and 505 and patio 507A,
# the roof's green roof R100 and bandstand R101); "Park" as a whole word, so the parking garage is not one
OUTDOOR_NAME = re.compile(r"\b(Green Roof|Patio|Park|Outdoor|Bandstand|Terrace|Balcony)\b", re.I)
DAYLIGHT_OUTDOOR = EXTERIOR_ROOMS | {n for n, r in ROOMS.items() if OUTDOOR_NAME.search(r.get("name") or "")}
LUM = {t["tag"]: t for t in json.load(open(os.path.join(ROOT, "data", "luminaires.json")))}
# luminaires.json (annotate, sheetset and the Revit scripts read it) is photometry TYPES with the body sizes: the same
# types, descriptions, lumens, watts, CCT, mounting, base type and LM-63 file (SNW-<type>.ies for each type with a
# distribution); a type made from a base type has the base type's body
assert list(LUM) == list(TYPES), f"luminaires.json types {list(LUM)} are not photometry TYPES {list(TYPES)}"
for _k, _l in LUM.items():
    _t = TYPES[_k]
    for _f in ("desc", "lm", "w", "cct", "mount", "base"):
        assert (_l.get(_f) or None) == (_t.get(_f) or None), f"luminaires.json type {_k}: {_f} is not photometry's"
    assert (_l.get("ies") or None) == (f"SNW-{_k}.ies" if _t["dist"] else None), f"luminaires.json type {_k}: ies"
    if _t.get("base"):
        assert all(_l[f] == LUM[_t["base"]][f] for f in ("L", "W", "D")), f"type {_k}: body of base {_t['base']}"
LEVEL_ELEV = {lv["name"]: lv["elev"] for lv in ARCH["levels"]}


def is_exterior_door(d):
    """Street-level exterior exit door: an exit sign inside and a type K sconce outside."""
    return d["level"].startswith("L1") and ("Exterior" in d["type"] or "Storefront" in d["type"]
                                            or "Store" in d["family"] or "Revolving" in d["family"]
                                            or door_mark(d) in OUTSIDE_DOORS)


def place_body(tag, bx, by, nx, ny):
    """Insertion point and rotation that put the body of a wall-mounted SNW Luminaire (types K and X) with its centre
    at (bx, by), long side along the wall and hanging toward the unit normal (nx, ny). The body hangs off the SNW Left
    and SNW Front reference planes (family x -2, y -1), not off the insertion point (annotate.local_rect,
    b2_families.py), so the insertion is set back from the body; the family's -Y side faces (nx, ny)."""
    rot = math.atan2(nx, -ny) % (2 * math.pi)
    cx, cy = -2.0 + LUM[tag]["L"] / 2, -1.0 + LUM[tag]["W"] / 2
    c, s = math.cos(rot), math.sin(rot)
    return round(bx - (cx * c - cy * s), 3), round(by - (cx * s + cy * c), 3), round(rot, 5)


def body_box(tag, bx, by, ux, uy):
    """Plan corners of a type K or X body centred at (bx, by) with its long side along (ux, uy)."""
    hl, hw = LUM[tag]["L"] / 2, LUM[tag]["W"] / 2
    return [(bx + a * hl * ux - b * hw * uy, by + a * hl * uy + b * hw * ux) for a, b in ((-1, -1), (1, -1), (1, 1),
                                                                                         (-1, 1))]


def rooms_at(level):
    """Rooms whose space takes in a level: its own (every street-level block for an L1 level) and the stair and
    elevator shafts that run through it."""
    z = LEVEL_ELEV[level] + 1.0
    out = []
    for n, r in ROOMS.items():
        z0 = LEVEL_ELEV.get(r["level"], -1e9)
        if r["level"] == level or (level.startswith("L1") and r["level"].startswith("L1")) or \
                z0 < z < z0 + (r.get("height") or 0.0):
            out.append(n)
    return out


def in_rooms(x, y, nums):
    return any(inside(np.array([x]), np.array([y]), loops_xy(n))[0] for n in nums)


def door_frame(d):
    """The wall at a door, found from the room boundaries (the export has no walls; room boundaries run on the wall
    faces). W is the door point (on the wall centre line for passage doors; for the curtain-wall store doors the
    middle of the frame and the open leaves). u runs along the wall: the door's own axis, or the boundary beside it
    where the wall is skewed (109A). faces[s] is the nearest boundary parallel to the wall on side s of
    n = (-u_y, u_x), within 2.5 ft and with its room beyond it: (offset ft, room). ext[s] is how far the door's
    bounding box reaches on side s of n (the leaves open toward the larger); half_w and depth are the door's width
    and depth taken out of its bounding box. For an exterior door, out is the side that faces the street."""
    W = door_xy(d)[:2]
    rot = door_xy(d)[2]
    ux, uy = math.cos(rot), math.sin(rot)
    nums = rooms_at(d["level"])
    segs = []
    for num in nums:
        for lp in loops_xy(num):
            for (ax, ay), (bx, by) in zip(lp, lp[1:] + lp[:1]):
                ln = math.hypot(bx - ax, by - ay)
                if ln < 0.2:
                    continue
                sx, sy = (bx - ax) / ln, (by - ay) / ln
                t = (W[0] - ax) * sx + (W[1] - ay) * sy
                dist = abs((W[0] - ax) * sy - (W[1] - ay) * sx)
                if -0.5 <= t <= ln + 0.5 and dist <= 2.5 and abs(sx * ux + sy * uy) > math.cos(math.radians(15)):
                    segs.append((dist, num, sx, sy, ax + t * sx, ay + t * sy))
    if segs:                                     # a skewed wall: take its direction from the nearest boundary
        _, _, sx, sy = min(segs)[:4]
        ux, uy = (sx, sy) if sx * ux + sy * uy > 0 else (-sx, -sy)
    nx, ny = -uy, ux
    faces = {}
    for dist, num, sx, sy, fx, fy in segs:      # (fx, fy): the foot of the door point on the boundary
        o = (fx - W[0]) * nx + (fy - W[1]) * ny
        s = 1 if o > 0 else -1
        if in_rooms(W[0] + (o + 0.15 * s) * nx, W[1] + (o + 0.15 * s) * ny, [num]) and \
                (s not in faces or abs(o) < faces[s][0]):
            faces[s] = (abs(o), num)
    (x0, y0, _), (x1, y1, _) = d["bbox"]
    cs = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    ext = {s: max(s * ((cx - W[0]) * nx + (cy - W[1]) * ny) for cx, cy in cs) for s in (1, -1)}
    ext_u = {s: max(s * ((cx - W[0]) * ux + (cy - W[1]) * uy) for cx, cy in cs) for s in (1, -1)}
    # width and depth of the door out of its axis-aligned bounding box, for a wall at angle t
    c, s_ = abs(ux), abs(uy)
    det = c * c - s_ * s_
    width, depth = (((x1 - x0) * c - (y1 - y0) * s_) / det, ((y1 - y0) * c - (x1 - x0) * s_) / det) \
        if abs(det) > 0.3 else (x1 - x0, y1 - y0)
    out = None
    if is_exterior_door(d):
        bld = {s for s, (_, num) in faces.items() if num not in EXTERIOR_ROOMS}
        park = {s for s, (_, num) in faces.items() if num in EXTERIOR_ROOMS}
        if len(bld) == 1:
            out = -bld.pop()
        elif park:
            out = park.pop()
        else:
            # no room at either face (S31B, the stair S3 discharge): the street side is the one with the fewer
            # rooms of any level 2 to 14 ft out (roofs left out)
            hits = {s: sum(in_rooms(W[0] + s * k * nx, W[1] + s * k * ny,
                                    [n for n in ROOMS if n not in EXTERIOR_ROOMS and not n.startswith("R")])
                           for k in range(2, 15, 2)) for s in (1, -1)}
            out = 1 if hits[1] < hits[-1] else -1
    return dict(W=W, u=(ux, uy), n=(nx, ny), faces=faces, ext=ext, ext_u=ext_u, half_w=abs(width) / 2,
                depth=abs(depth), curtain="Curtain-Wall" in d["family"], revolving="Revolving" in d["family"], out=out)


def exit_sign_spot(d, f):
    """Exit sign body over the door, centred on it, on the face of the wall it is seen from: the inside of an
    exterior door; at a stair door the side it is approached from, the side its leaf does not swing to (exit doors
    swing the way people leave). Returns the body centre and the normal it hangs toward."""
    (wx, wy), (nx, ny) = f["W"], f["n"]
    hw = LUM["X"]["W"] / 2
    if f["out"] is not None:
        s = -f["out"]
    else:
        s = 1 if f["ext"][-1] > f["ext"][1] else -1
    if f["curtain"]:                             # store doors in the curtain wall: just inside the frame line
        off = f["depth"] / 2 + 0.05 + hw
    elif f["revolving"]:                         # revolving door: inside, at the drum
        off = f["half_w"] + 0.05 + hw
    else:
        face = f["faces"].get(s) or f["faces"].get(-s)
        off = (face[0] if face else 0.5) + hw
    return wx + s * off * nx, wy + s * off * ny, s * nx, s * ny


def sign_higher(x, y, rot, m):
    """An exit sign that no height from its design height down to the head of its door clears the linked MEP at (mount
    m): the lowest height over its design height where its body clears them by MEP_CLEAR, its top no higher than what
    is over it (m head; SIGN_UP over the design height where nothing is), in steps of 1 in; None where none does."""
    D = LUM["X"]["D"]
    pts = OH.foot(x, y, rot, lum_rect("X"), shrink=0.0)
    top = m["head"] if m.get("head") is not None else m["z0"] + SIGN_UP + D
    for k in range(1, int((top - D - m["z0"]) * 12 + 1e-6) + 1):
        z = m["z0"] + k / 12.0
        hits = OH.mep_hits(pts, z, z + D)
        if not hits:
            return dict(m, z=z, h=z - m["floor"], z0=z, mep="", what="", up=OH.mep_text(
                OH.mep_hits(pts, m["z0"], m["z0"] + D), m["floor"]))
    return None


def sign_over_door(d, mark, bx, by, nx, ny, zref):
    """The exit sign over door d (mark): its body centred on the door at (bx, by), on the wall face it is seen from
    and facing (nx, ny) (exit_sign_spot), zref the floor at the door (its sill). Its bottom is SIGN_MOUNT above the
    floor, or SIGN_GAP over the head of the door's frame (the top of the door's box) where that is higher (the 96 and
    108 in doors, the storefront doors), lower only where what is over it is lower (mount), and never under that head:
    lower, the sign would hang in front of the door opening, not on the wall over it. It goes lower to clear the linked
    MEP (mount, mep_hang) down to that head and never under HEADROOM; where no height down to the head clears them, it
    goes higher over the door, up to what is over it (sign_higher); where none does either, or what is over it leaves
    no room over the head, it moves off the wall face into the room, SIGN_STEP at a time up to SIGN_OUT, still centred
    on the door, and hangs from the structure (E-601: type X, ceiling or wall). Returns x, y, rot (place_body) and
    the mount, with out (how far it moved off the wall face, ft), up (the MEP it went higher over, "" where none) and
    door_head (the head of the door's frame above the floor)."""
    x, y, rot = place_body("X", bx, by, nx, ny)
    fz = mount("X", x, y, zref, SIGN_MOUNT, rot)["floor"]
    head = d["bbox"][1][2] - fz if d.get("bbox") else 0.0
    low = max(HEADROOM, head)
    h = max(SIGN_MOUNT, head + SIGN_GAP)
    for k in range(int(round(SIGN_OUT / SIGN_STEP)) + 1):
        x, y, rot = place_body("X", bx + nx * k * SIGN_STEP, by + ny * k * SIGN_STEP, nx, ny)
        m = mount("X", x, y, zref, h, rot, low=low)
        if m["h"] < low - 1e-6:
            continue            # what is over it here is too low for the sign over the head of the door
        m = dict(m, up="")
        if m.get("mep"):
            m = sign_higher(x, y, rot, m)
            if m is None:
                continue
        return x, y, rot, dict(m, out=round(k * SIGN_STEP, 2), door_head=round(head, 2))
    raise AssertionError(f"exit sign at door {mark}: no height over the head of the door ({head:.2f} ft above the "
                         f"floor) and under what is over it clears the linked MEP by {OH.MEP_CLEAR * 12:.0f} in, on "
                         f"the wall or up to {SIGN_OUT} ft off it")


DOOR_MEP = 1.0              # ft: how far from a door's frame, either side of the wall, door_mep looks for the MEP


def door_mep(d):
    """The linked ducts, pipes, fittings, terminals and equipment that cross a door's opening, or pass within DOOR_MEP
    of it on either side of its wall, below the head of its frame: [dict(what, bottom, top: ft above the floor)] for
    COORD-01 (an exit door the MEP hangs in front of below its head: the return duct and grille in front of the east
    wall of kitchen 102 over door 102A)."""
    if not d.get("bbox"):
        return []
    f = door_frame(d)
    (wx, wy), (ux, uy), (nx, ny) = f["W"], f["u"], f["n"]
    reach = max(f["ext"].values()) + DOOR_MEP
    pts = [(wx + a * f["half_w"] * ux + b * nx, wy + a * f["half_w"] * uy + b * ny)
           for a, b in ((-1, -reach), (1, -reach), (1, reach), (-1, reach))]
    fz = OH.floor_at(wx, wy, d["bbox"][0][2])[0]
    hits = OH.mep_hits(pts, fz, d["bbox"][1][2], 0.0)
    return [dict(what=b["label"], bottom=round(lo - fz, 2), top=round(hi - fz, 2)) for b, lo, hi in hits]


def exit_signs():
    """Exit signs (BC 1013.1): over every stair door on every level and every exterior exit door at street level, then
    a directional sign at the head of the cafe stair on M1, facing the mezzanine, from which the exit is not seen.
    Each sign body is centred on its door, on the wall face it is seen from (exit_sign_spot), over the head of the
    door (sign_over_door); x, y and rot are the family insertion that puts it there (place_body). door_head: the head
    of the door's frame above the floor; out: how far the sign is off the wall face, hung from the structure (left out
    on the wall); up: the linked MEP it went higher over; door_mep: the linked MEP in front of the door below its head
    (door_mep, for COORD-01); lim: what sets a sign over SIGN_MOUNT (LTG-01)."""
    import re
    out, extra = [], []
    for d in ARCH["doors"]:
        mark = door_mark(d)
        stair = re.match(r"^S\d", mark) is not None
        if not (stair or is_exterior_door(d)) or door_xy(d) is None:
            continue
        bx, by, nx, ny = exit_sign_spot(d, door_frame(d))
        x, y, rot, m = sign_over_door(d, mark, bx, by, nx, ny,
                                      d["bbox"][0][2] if d.get("bbox") else LEVEL_Z[d["level"]])
        m = mep_clear(m, f"exit sign at door {mark}")
        row = mount_row(m, d["level"])
        if not row["lim"] and (m["door_head"] + SIGN_GAP > SIGN_MOUNT + 1e-6 or m["out"] or m["up"]):
            # what sets a sign over its design height, for LTG-01 (Mounting heights)
            row["lim"] = (f"over the head of its door frame ({m['door_head']:.2f} ft)" +
                          (f", over {m['up']}" if m["up"] else "") +
                          (f", hung from the structure {m['out']:.2f} ft off the wall" if m["out"] else ""))
        # doors taken in by OUTSIDE_DOORS go last, so the earlier sign keys (and their coordination moves) stay put
        (extra if mark in OUTSIDE_DOORS and not stair else out).append(dict(
            level=d["level"], x=x, y=y, rot=rot, mark=mark, kind="exit", door_head=m["door_head"],
            **({"out": m["out"]} if m["out"] else {}), **({"up": m["up"]} if m["up"] else {}),
            door_mep=door_mep(d), **row))
    (lx0, _), (ly0, ly1) = CAFE_STAIR["landing"]
    x, y, rot, lvl = lx0 + 0.5, (ly0 + ly1) / 2, round(math.pi / 2, 4), CAFE_STAIR["top"]
    m = mep_clear(mount("X", x, y, LEVEL_Z[lvl], SIGN_MOUNT, rot), "directional exit sign on M1")
    return out + extra + [dict(level=lvl, x=x, y=y, rot=rot, mark="", kind="directional", **mount_row(m, lvl))]


def exterior_exit_doors():
    """Exterior exit doors at street level, including the stair discharge doors in the curtain wall (S22A, S31B):
    each gets an emergency wall sconce at the landing (BC 1008.3.2 item 5). Width from the type name; single store
    doors taken as 3 ft and double store doors as 6 ft. A door of an exterior type that opens into a room of the
    building with no room element (pocket_rooms: kitchen door 102A into the service passage behind it) has no
    exterior landing: the room's own luminaire on LP-EM is its egress lighting, so it takes no sconce and no entrance
    allowance (C405.5.2), and the exit sign over it stays (exit_signs)."""
    import re
    inner = {m for p in list(POCKET.values()) + UNLIT for m in p["doors"]}
    out = []
    for d in ARCH["doors"]:
        mark = door_mark(d)
        if not d["level"].startswith("L1") or mark in inner:
            continue
        if not ("Exterior" in d["type"] or "Storefront" in d["type"] or "Store" in d["family"]
                or "Revolving" in d["family"] or mark in OUTSIDE_DOORS):
            continue
        if not ((d.get("loc") or {}).get("pt") or d.get("bbox")):
            continue
        m = re.search(r'(\d+)" x', d["type"])
        out.append(dict(mark=mark, width_ft=round(int(m.group(1)) / 12.0, 2) if m else
                        (3.0 if "Single" in d["family"] else 6.0)))
    return out


def clear_of_walls(num, tag, pts, step=0.25, reach=6.0):
    """A free-standing luminaire (a bollard) whose body is in a wall of the linked plan of its room's level (walls.py)
    moves to the nearest spot, in steps of `step` ft out to `reach`, where its body is clear of the walls and the door
    swings and still inside the room at least its own radius from the room boundary. Green roof R100's perimeter row
    put ext:roof:14 into the skewed wall at its east planting bed."""
    lvl = ROOMS[num]["level"]
    rect = local_rect(dict(cat="luminaire", family="SNW Luminaire", type=f"Type {tag}"))
    loops = loops_xy(num)

    def ok(x, y):
        return not WL.in_wall(lvl, x, y, 0.0, rect) and not WL.in_door(lvl, x, y, 0.0, rect) and \
            bool(inside(np.array([x]), np.array([y]), loops)[0]) and \
            float(dist_all(np.array([x]), np.array([y]), loops)[0]) >= max(rect[2], rect[3])
    out = []
    for x, y in pts:
        if not WL.in_wall(lvl, x, y, 0.0, rect):
            out.append((x, y))
            continue
        rng = range(-int(reach / step), int(reach / step) + 1)
        cands = sorted(((i * step) ** 2 + (j * step) ** 2, i, j) for i in rng for j in rng
                       if 0 < (i * i + j * j) * step * step <= reach * reach)
        spot = next(((round(x + i * step, 2), round(y + j * step, 2)) for _, i, j in cands
                     if ok(x + i * step, y + j * step)), None)
        assert spot is not None, f"no spot clear of the walls near the type {tag} luminaire at {x}, {y} in {num}"
        out.append(spot)
    return out


# exterior luminaires: room, type and design height above the floor under each (overhead.floor_at): the bollards on the
# walk, lawn or bed of the pocket park and the green roof, and around the seating steps and the stage of the bandstand,
# and the downlights of the covered dining, recessed in the Exterior Soffit of the floors over it (the ceiling of the
# model over an outdoor space, whatever its level: overhead.head_at outdoor), 19.8 to 20.8 ft over its deck. Nothing is
# hung from the bandstand canopy: the export gives the canopy and its ribs as bounding boxes only (the ribs come down
# to 6.8 ft over the stage at its edge), so the bandstand is lit from the ground, like the rest of the green roof.
# Bollards: perimeter rows 3 ft in from the room's edge, the spacing of each space below.
EXT_MOUNT = {"park": ("104", "J", 0.0), "roof": ("R100", "J", 0.0), "canopy": ("103", "B", 9.0),
             "band": ("R101", "J", 0.0)}
BOLLARD_SPACING = {"park": 18.0, "roof": 24.0, "band": 12.0}     # ft; the bandstand's seating steps closer


def exterior():
    z = nycecc.EXT[2]
    park = clear_of_walls("104", "J", perimeter_points("104", BOLLARD_SPACING["park"], 3.0))
    roof = clear_of_walls("R100", "J", perimeter_points("R100", BOLLARD_SPACING["roof"], 3.0))
    canopy = layout(loops_xy("103"), "B", 9.0, 9.0, 2.0)
    band = clear_of_walls("R101", "J", perimeter_points("R101", BOLLARD_SPACING["band"], 3.0))
    mounts = {}
    for grp, pts in (("park", park), ("roof", roof), ("canopy", canopy), ("band", band)):
        num, tag, h = EXT_MOUNT[grp]
        lvl = ROOMS[num]["level"]
        mounts[grp] = [mount_row(mep_clear(mount(tag, x, y, floor_ref(lvl, x, y), h, outdoor=num in DAYLIGHT_OUTDOOR),
                                           f"exterior type {tag} luminaire at ({x}, {y})"), lvl) for x, y in pts]
    doors = exterior_exit_doors()
    sconces = len(doors)
    door_ft = sum(d["width_ft"] for d in doors)
    items = [
        dict(area="Pocket park 104 (plaza)", type="J", count=len(park), watts=len(park) * TYPES["J"]["w"],
             allowance=round(z["plaza_ft2"] * ROOMS["104"]["area"], 1), basis="plaza 0.049 W/ft2"),
        dict(area="Green roof hardscape R100 (plaza)", type="J", count=len(roof), watts=len(roof) * TYPES["J"]["w"],
             allowance=round(z["plaza_ft2"] * ROOMS["R100"]["area"], 1), basis="plaza 0.049 W/ft2"),
        dict(area="Outdoor covered dining 103", type="B", count=len(canopy), watts=len(canopy) * TYPES["B"]["w"],
             allowance=round(z["dining_ft2"] * ROOMS["103"]["area"], 1), basis="outdoor dining 0.273 W/ft2"),
        dict(area="Bandstand R101 (plaza)", type="J", count=len(band), watts=len(band) * TYPES["J"]["w"],
             allowance=round(z["plaza_ft2"] * ROOMS["R101"]["area"], 1), basis="plaza 0.049 W/ft2"),
        dict(area=f"Building entrances and exit landings ({sconces} doors, {door_ft:.0f} ft of door width)", type="K",
             count=sconces, watts=sconces * TYPES["K"]["w"], allowance=round(z["entrance_lf"] * door_ft, 1),
             basis="entrance 9.8 W/lf of door width", doors=[d["mark"] for d in doors]),
    ]
    total_w = sum(i["watts"] for i in items)
    allow = z["base"] + sum(i["allowance"] for i in items)
    return dict(zone=2, items=items, total_w=total_w, base_allowance=z["base"], total_allowance=round(allow, 1),
                complies=total_w <= allow, points=dict(park=park, roof=roof, canopy=canopy, band=band), mounts=mounts,
                levels={grp: ROOMS[num]["level"] for grp, (num, _, _) in EXT_MOUNT.items()},
                types={grp: tag for grp, (_, tag, _) in EXT_MOUNT.items()})


def _aabb(pts, grow=0.0):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs) - grow, min(ys) - grow, max(xs) + grow, max(ys) + grow


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def sign_body(tag, x, y, rot):
    """Plan corners of the body of a type K or X luminaire inserted at (x, y) with rotation rot."""
    c, s = math.cos(rot), math.sin(rot)
    cx, cy = -2.0 + LUM[tag]["L"] / 2, -1.0 + LUM[tag]["W"] / 2
    return body_box(tag, x + cx * c - cy * s, y + cx * s + cy * c, c, s)


def _cast(px, py, dx, dy, segs, maxd):
    """Distance from (px, py) along the unit vector (dx, dy) to the first of the segments, or None within maxd."""
    best = None
    for (ax, ay), (bx, by) in segs:
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue
        t = ((ax - px) * ey - (ay - py) * ex) / den
        s = ((ax - px) * dy - (ay - py) * dx) / den
        if 0.0 <= s <= 1.0 and 0.0 < t <= maxd and (best is None or t < best):
            best = t
    return best


def _seg_dist(px, py, segs):
    best = 1e9
    for (ax, ay), (bx, by) in segs:
        ex, ey = bx - ax, by - ay
        ln2 = ex * ex + ey * ey
        t = 0.0 if ln2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * ex + (py - ay) * ey) / ln2))
        best = min(best, math.hypot(px - ax - t * ex, py - ay - t * ey))
    return best


# Exterior doors whose own wall has no room for a sconce beside the door (the export has no walls, so the spot is
# read off the architectural plan): 109D opens east onto a recessed porch no wider than the door, so its sconce goes
# on the porch's south wall (face y 36.64), east of the open leaf, facing north. At 106D the storefront ends west of
# the door at a pier (x -19.74 to -19.24) and the facade west of it steps back to face y -28.175 (x -23.24 to
# -19.75); east of the door there is no spot 1 ft clear of the 106C sconce. Its sconce goes on that stepped-back face,
# west of the pier and clear of the storefront frame at x -19.85 and grid line x -20.24, facing south. Body centre
# x, y and its normal.
SCONCE_SPOT = {"109D": (59.4, 36.887, 0.0, 1.0), "106D": (-20.9, -28.425, 0.0, -1.0)}
STOREFRONT_DEPTH = 0.35      # ft, frame and mullions of the curtain-wall store doors, outside the room boundary
SIGN_MOUNT = 7.5             # ft: exit signs, the bottom of the sign above the floor at the door, at the least
SIGN_GAP = 2.0 / 12          # ft: an exit sign over a door whose frame is taller: its bottom this over the frame's head
SIGN_UP = 2.0                # ft: the most an exit sign goes over its design height to clear the MEP, nothing over it
SIGN_STEP = 0.25             # ft: steps of an exit sign off its wall face into the room (sign_over_door)
SIGN_OUT = 3.0               # ft: the farthest it goes off the wall face, hung from the structure
SCONCE_MOUNT = 8.0           # ft: type K landing sconces, above the ground or landing outside the door


def entrance_sconces(signs, marks):
    """Type K landing sconces, one per exterior exit door, in the order of the exit signs at those doors (place.py
    keys them ext:ent:<i>). The exit sign stays inside over the door; the sconce body goes on the outside face of the
    wall beside the door, 0.5 ft past the door frame, or further along the wall where that does not fit (past the
    recessed bay of a curtain-wall store door), so the plan shows both.

    The export has no walls, so the wall face is found from the room boundaries: a ray from the street toward the
    building finds the inside face behind the body, and the outside face is the wall thickness beyond it (the door's
    own wall: twice the door point's distance to the inside face; a storefront: STOREFRONT_DEPTH), and never inside
    the door's own outside face. A spot is used only if the body is outside every room and every interior ceiling, at
    least 0.3 ft from every room boundary (so not in a wall or a bay return), clear of every door and its swing and at
    least 1 ft from the other sconce and exit sign bodies, and where its body at its height (mount) clears the linked
    MEP by MEP_CLEAR (the exhaust caps on the facade). Of those it takes a spot with the wall behind the whole body,
    then the side away from the nearest other door, then the smaller step along the wall; mep: the MEP the spot it
    would have had without that rule is in, where it moved off it."""
    doors = {(door_mark(d), d["level"]): d for d in ARCH["doors"] if d["level"].startswith("L1") and door_xy(d)}
    others = [(m, door_xy(d)) for (m, _), d in doors.items()]
    door_boxes = [_aabb([b[:2] for b in d["bbox"]]) for d in doors.values() if d.get("bbox")]
    # interior ceilings mark rooms the export leaves out (the cafe toilet beside 102A); exterior soffits do not
    ceilings = [_aabb([b[:2] for b in c["bbox"]], -0.05) for c in ARCH["ceilings"]
                if c["level"].startswith("L1") and c.get("bbox") and "Exterior" not in c["type"]]
    placed = [_aabb(sign_body("X", s["x"], s["y"], s["rot"])) for s in signs if s["level"].startswith("L1")]
    kl, kw = LUM["K"]["L"], LUM["K"]["W"]
    out = []
    for e in signs:
        if e["mark"] not in marks:
            continue
        f = door_frame(doors[(e["mark"], e["level"])])
        (wx, wy), (ux, uy), (nx, ny), so = f["W"], f["u"], f["n"], f["out"]
        ox, oy = so * nx, so * ny                # unit normal toward the street
        bld = [n for n in rooms_at(e["level"]) if n not in EXTERIOR_ROOMS]
        segs = [(a, b) for n in bld for lp in loops_xy(n) for a, b in zip(lp, lp[1:] + lp[:1])]
        park, room = f["faces"].get(so), f["faces"].get(-so)
        if f["curtain"]:                         # door face: the frame line plus the storefront
            face0, thick, steps = -f["depth"] / 2 + STOREFRONT_DEPTH, STOREFRONT_DEPTH, (0.5, 1.0, 1.5, 2.0, 2.5)
        else:                                    # the wall is centred on the door point
            face0 = park[0] if park else (room[0] if room else 0.5)
            thick, steps = 2 * (room[0] if room else face0), (0.5, 1.0, 1.5, 2.0)
        _, (px, py, _) = min(((math.hypot(p[0] - wx, p[1] - wy), p) for m, p in others if m != e["mark"]),
                             key=lambda t: t[0])
        away = -1 if (px - wx) * ux + (py - wy) * uy > 0 else 1

        d_ = doors[(e["mark"], e["level"])]
        sill = d_["bbox"][0][2] if d_.get("bbox") else LEVEL_Z[e["level"]]

        def check(bx, by, bux, buy):
            body = body_box("K", bx, by, bux, buy)
            pts = [(bx + 0.96 * (cx - bx), by + 0.96 * (cy - by)) for cx, cy in body]
            pts += [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(pts, pts[1:] + pts[:1])] + [(bx, by)]
            ok = not any(in_rooms(qx, qy, bld) for qx, qy in pts) and \
                min(_seg_dist(qx, qy, segs) for qx, qy in pts) >= 0.3 and \
                not any(_overlap(_aabb(body, -0.02), b) for b in door_boxes + ceilings) and \
                not any(_overlap(_aabb(body, 1.0), b) for b in placed)
            return ok, body

        def mep_at(bx, by):
            qx, qy, qrot = place_body("K", bx, by, ox, oy)
            return mount("K", qx, qy, sill, SCONCE_MOUNT, qrot)["mep"]

        if e["mark"] in SCONCE_SPOT:
            bx, by, ox, oy = SCONCE_SPOT[e["mark"]]
            ok, body = check(bx, by, oy, -ox)
            assert ok and not mep_at(bx, by), f"type K sconce spot at door {e['mark']} is not clear"
            best, was = (False, False, False, 0, bx, by, body), ""
        else:
            cands = []
            for side in (away, -away):
                reach = f["half_w"] if f["curtain"] else f["ext_u"][side]
                for rank, step in enumerate(steps):
                    a = reach + step + kl / 2
                    cx0, cy0 = wx + side * a * ux, wy + side * a * uy        # on the door's wall line
                    hits = [_cast(cx0 + t * ux + 4.0 * ox, cy0 + t * uy + 4.0 * oy, -ox, -oy, segs, 6.5)
                            for t in (-kl / 2, 0.0, kl / 2)]
                    face = max(face0, 4.0 - hits[1] + thick) if hits[1] is not None else face0
                    behind = None not in hits and max(hits) - min(hits) < 0.1
                    bx, by = cx0 + (face + kw / 2) * ox, cy0 + (face + kw / 2) * oy
                    ok, body = check(bx, by, ux, uy)
                    cands.append((not ok, not behind, side != away, rank, bx, by, body))
            first = min(cands, key=lambda c: c[:4])
            cands = [(c[0] or bool(mep_at(c[4], c[5])),) + c[1:] for c in cands]
            best = min(cands, key=lambda c: c[:4])
            assert not best[0], f"no clear spot outside door {e['mark']} for its type K sconce"
            was = mep_at(first[4], first[5]) if first[4:6] != best[4:6] else ""
        # where the linked MEP moved it: the insertion point it had (LTG-01 lists the move) and what it moved off
        frm = place_body("K", first[4], first[5], ox, oy)[:2] if was else None
        placed.append(_aabb(best[6]))
        x, y, rot = place_body("K", best[4], best[5], ox, oy)
        # SCONCE_MOUNT above the ground or landing outside the door (from its sill), or lower under a soffit (mount)
        d = doors[(e["mark"], e["level"])]
        m = mep_clear(mount("K", x, y, d["bbox"][0][2] if d.get("bbox") else LEVEL_Z[e["level"]], SCONCE_MOUNT, rot),
                      f"sconce at door {e['mark']}")
        out.append(dict(mark=e["mark"], level=e["level"], x=x, y=y, rot=rot, **mount_row(m, e["level"]),
                        **({"mep": was, "frm": [round(frm[0], 3), round(frm[1], 3)]} if was else {})))
    # no sconce on an exit sign (E-102 must show both symbols and both tags): body centres at least 2 ft apart
    mid = []
    for tag, items in (("K", out), ("X", signs)):
        for k in items:
            b = _aabb(sign_body(tag, k["x"], k["y"], k["rot"]))
            mid.append((tag, k["level"][:2], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2))
    assert all(math.hypot(k[2] - s[2], k[3] - s[3]) >= 2.0 for k in mid if k[0] == "K" for s in mid
               if s[0] == "X" and s[1] == k[1]), "type K sconce on an exit sign"
    return out


# --------------------------------------------------------------------------------------------
# The rooms that have no room element in the model (lofts.py pockets)
# --------------------------------------------------------------------------------------------
# lofts.py finds the rooms behind the doors of each tenant space and of the garage that the architectural model has
# no room element for (lofts.pockets; design.py counts their floor in the tenant's and the garage's areas): the
# single-user toilet rooms of the stores, the cafe and the offices, the room behind kitchen door 102A and the booster
# pump room behind garage door P01. They are lit as the rooms of the model are (design_space: the layout loop, the
# point-by-point calculation, the mounting rules, the walls and the linked MEP), from their outlines on the raster of
# lofts.py (pocket_rooms), each named by the door into it (the toilet room behind door 101B of cafe 101 is 101B), and
# listed in LTG-01 with the others; place.py places them and their sensors, panels.py puts them on circuits.
#  - A toilet room (a water closet of the plumbing model in it) is a restroom (Table C405.3.2(2)), 15 fc at 30 in
#    (TOILET_FC: the IES recommendation for a restroom's wash area, its general area 5 fc; BC 1205.3.2 asks 10 fc at
#    30 in in every room). Where a ceiling of the model is over all of it (the gypsum board ceilings 9 ft over the
#    street-floor toilet rooms) it has the recessed downlight B in that ceiling, moved off a joist over the ceiling
#    where its body would not fit above it (design_space: off_framing). Where it is open to the structure (the office
#    toilet rooms 301C, 401B and 501B, under a W18 beam 11.1 ft up and the ducts and pipes round it) no type has a
#    ceiling to go in or on (a surface type of a space goes only under a ceiling of the model), so it has the pendant
#    of the room its door opens from at that room's height: type C, 9 ft over the floor, as the open office. Its
#    controls: a ceiling occupancy sensor (C405.2.1 item 11) that turns the lights off within 15 minutes (C405.2.1.1
#    item 1), on automatically with no manual control (C405.2.1.1 exception 1 allows both in restrooms); no time
#    switch (C405.2.2: the sensor complies with C405.2.1.1) and no dimming control (C405.2.3 item 11: only where it
#    does not). It is on the tenant's lighting circuit (panels.py).
#  - The other rooms are named in POCKET_ROOMS, with what they are and how they are lit.
#  - A room that is no toilet room and not in POCKET_ROOMS but holds equipment of the linked HVAC or plumbing models
#    (pocket_mep: mechanical or plumbing equipment whose plan box is mostly inside its outline) is a utility closet
#    (utility_spec). The equipment requires servicing, so the closet has a lighting outlet at or near it with a point
#    of control at the usual point of entry (NEC 210.70(C)); and it is not a space that NYC BC 1205.1 exception 2
#    leaves without artificial light (under 40 ft2 and used only for storage, or for mechanical facilities with no
#    rotating or moving parts, no combustion and no other hazardous equipment), since the export does not say the
#    equipment is none of those. Closet 101A (6.2 ft2, 2.95 by 2.1 ft, off cafe 101) holds the tankless water heater
#    of the linked plumbing model (domestic cold and hot water, exhaust air and power connections: a vented heater),
#    3.9 to 6.5 ft over its floor, with its 1 in ball valve and the exhaust duct from its top. It has the recessed
#    downlight B in the gypsum board ceiling the model has 8 ft over it (where such a closet is open to the
#    structure, the chain-hung D1 of the back-of-house rooms), clear of the heater, its vent and the valve, lit to
#    30 fc at 2.5 ft as the other mechanical rooms, with a vacancy sensor (C405.2.1 item 17, C405.2.1.1) and its
#    switch at the door, on the lighting circuit of the room the door opens from (panels.py).
#  - A closet under POCKET_UNLIT ft2 that is no toilet room and holds no such equipment (storage, or pipes and ducts
#    passing through) has no luminaire (BC 1205.1 exception 2); lighting.json pockets_unlit lists it with its outline
#    and what of the linked models is in it, and LTG-01 says why.
# None of them has a window or glazed wall within 1 ft of its outline (export_glazing.json): no daylight zone
# (C405.2.4), so daylight.py does not take them.
TOILET_FC = 15.0
TOILET_CONTROLS = ("occupancy sensor, automatic on, off within 15 min, no manual control (C405.2.1 item 11, "
                   "C405.2.1.1 exception 1)")
# a room with equipment requiring servicing (the booster pump room, a utility closet): a vacancy sensor and the switch
# at its door
SERVICE_CONTROLS = ("vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry "
                    "(NEC 210.70(C))")
POCKET_ROOMS = {
    # door mark -> the room behind it: number, name, the SPACES fields, wall (its luminaire on a wall of the room at
    # its height, as the stair luminaires are: wall_spot), em (every n-th luminaire on LP-EM, EM_EVERY).
    # The room behind kitchen door 102A is on the kitchen's way out as the set draws it (the exit sign over 102A; the
    # door opens into the room, so no exterior landing and no type K sconce: exterior_exit_doors): a service passage
    # of the exit access (the RFI of COORD-01 asks the architect what it
    # is), a corridor of Table C405.3.2(2), with one luminaire on LP-EM as its egress lighting (BC 1008.3; 1008.3.5
    # checked on it alone on the floor). It is lit to BC 1205.3.2, 10 fc average at 30 in, as a room the size of a
    # toilet room is (the public corridors of the floors above take 10 fc on the floor: SPACES), its floor well over
    # the 1 fc of BC 1008.2.1 on normal power. Open to the structure, it has the stair luminaire G on its longer wall,
    # STAIR_MOUNT over its floor, as on the stairs: the integral bi-level sensor (C405.2.1 item 15, corridors and
    # transition areas; C405.2.1.1 exception 1) takes it down to 50 % within 15 minutes of vacancy (C405.2.1.4), never
    # under 1 fc on the floor (BC 1008.2.3), and its listed UL 924 bypass takes it to full output on the inverter
    # (26 51 00 2.5).
    "102A": dict(number="102A", name="Service passage", wall=True, em=1,
                 spec=("Corridor", "G", STAIR_MOUNT, 2.5, 10.0, 0, "LP-EM",
                       "integral bi-level sensor, 50 % reduction (C405.2.1.4); on the inverter (egress)", "")),
    # The room behind garage door P01 holds the domestic water booster pump: equipment requiring servicing, so a
    # lighting outlet at or near it with a switch at the entry (NEC 210.70(C)); a room of 300 ft2 or less enclosed by
    # full-height walls, so an occupancy sensor (C405.2.1 item 17), on by hand (C405.2.1.1 items 1 to 3: a vacancy
    # sensor, the switch its manual control). Open to the structure, it has type D1 chain-hung, 30 fc at 2.5 ft, as
    # the elevator machine rooms and storage P04 of the garage, on house lighting panel LP-H. Number P01A: the door
    # into it has the garage's number.
    "P01": dict(number="P01A", name="Booster pump room", wall=False, em=0,
                spec=("Electrical/mechanical room", "D1", 9.0, 2.5, 30.0, 0, "LP-H", SERVICE_CONTROLS, "")),
}
EM_EVERY.update({p["number"]: p["em"] for p in POCKET_ROOMS.values() if p["em"]})
POCKET_UNLIT = 40.0     # ft2: a closet under this with no equipment in it has no luminaire (BC 1205.1 exception 2)
POCKET_CELL = 1.0       # ft2: smaller parts of the raster between the walls are left over from the walls, not rooms
WC = re.compile(r"Water ?Closet", re.I)
EQUIP_KINDS = ("plumbing_equipment", "mech_equipment")     # equipment of the linked models (pocket_mep)
CLOSET_NAME = "Closet"  # a room with equipment of the linked models (utility_spec), as its circuit names it (panels.py)
UTILITY_MAX = 300.0     # ft2: a utility closet is an enclosed space of 300 ft2 or less (C405.2.1 item 17)


def toilet_spec(of, ceiling):
    """The SPACES fields of a toilet room whose door opens from room `of`, on that room's panel: the recessed type B
    in a ceiling of the model over it, else the pendant of room `of` at its height."""
    panel = SPACES[of][6]
    if ceiling:
        return ("Restroom", "B", 9.0, 2.5, TOILET_FC, 0, panel, TOILET_CONTROLS, "")
    tag, mh = SPACES[of][1], SPACES[of][2]
    assert mode(tag) in HUNG_MODES, f"a toilet room of {of}, open to the structure: {of} has no pendant type ({tag})"
    return ("Restroom", tag, mh, 2.5, TOILET_FC, 0, panel, TOILET_CONTROLS, "")


def utility_spec(of, height):
    """The SPACES fields of a utility closet whose door opens from room `of` (pocket_rooms: equipment of the linked
    models in it), on that room's panel: the recessed type B in a ceiling of the model over all of it, `height` ft
    over its floor, its face at that ceiling (mount); else (height None) the chain-hung D1 of the back-of-house rooms
    at 9 ft or what is over it; 30 fc at 2.5 ft as the other mechanical rooms; a vacancy sensor and its switch at the
    door (SERVICE_CONTROLS)."""
    panel = SPACES[of][6]
    if height is not None:
        return ("Electrical/mechanical room", "B", round(height, 2), 2.5, 30.0, 0, panel, SERVICE_CONTROLS, "")
    return ("Electrical/mechanical room", "D1", 9.0, 2.5, 30.0, 0, panel, SERVICE_CONTROLS, "")


def pocket_mep(loops, floor, ceiling=None):
    """What of the linked HVAC and plumbing models is in a room with no room element: the elements of export_mep.json
    whose plan box lies a quarter or more inside its outline loops (sampled on a 9 x 9 grid) and whose height
    overlaps the room, from its floor (elevation) to its ceiling (elevation; None, a room open to the structure: to
    the floor, roof or deck over the element). [dict(link, id, kind, family, type, system (the systems of its
    connectors), share (of its plan box inside the outline), z0, z1 (ft above the floor))], the equipment
    (EQUIP_KINDS) first."""
    xs = [p[0] for lp in loops for p in lp]
    ys = [p[1] for lp in loops for p in lp]
    bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    out = []
    for link, items in (OH._M.get("links") or {}).items():
        for e in items:
            bb = e.get("bbox")
            if not bb:
                continue
            (x0, y0, z0), (x1, y1, z1) = bb
            if x1 < bx0 or x0 > bx1 or y1 < by0 or y0 > by1 or z1 <= floor:
                continue
            top = ceiling
            if top is None:
                top = OH.head_at((x0 + x1) / 2, (y0 + y1) / 2, floor, joists=False, beams=False, ceilings=False)[0]
            if top is not None and z0 >= top:
                continue
            U, V = np.meshgrid(np.linspace(x0, x1, 9), np.linspace(y0, y1, 9))
            share = float(inside(U.ravel(), V.ravel(), loops).mean())
            if share < 0.25:
                continue
            out.append(dict(link=link, id=e.get("id"), kind=e["kind"], family=e.get("family") or "",
                            type=e.get("type") or "", system=e.get("system") or "", share=round(share, 2),
                            z0=round(z0 - floor, 2), z1=round(z1 - floor, 2)))
    out.sort(key=lambda m: (m["kind"] not in EQUIP_KINDS, m["link"], m["kind"], m["id"] or 0))
    return out


def _outline(mask, gx, gy, cell):
    """The outline loops of the cells of mask (a raster of `cell` ft squares centred on gx, gy): the cell edges
    between a cell of it and one that is not, joined end to end, its inside on their left, and only the corners
    kept."""
    m = np.pad(mask, 1)
    x0, y0 = gx[0] - cell * 1.5, gy[0] - cell * 1.5      # corner (0, 0) of the padded raster
    nxt = {}
    ii, jj = np.nonzero(m[1:-1, 1:-1])
    for i, j in zip((ii + 1).tolist(), (jj + 1).tolist()):
        if not m[i - 1, j]:
            nxt[(j, i)] = (j + 1, i)                   # bottom edge, going +x
        if not m[i + 1, j]:
            nxt[(j + 1, i + 1)] = (j, i + 1)           # top edge, going -x
        if not m[i, j - 1]:
            nxt[(j, i + 1)] = (j, i)                   # left edge, going -y
        if not m[i, j + 1]:
            nxt[(j + 1, i)] = (j + 1, i + 1)           # right edge, going +y
    loops = []
    while nxt:
        start = min(nxt)
        lp, q = [start], nxt.pop(start)
        while q != start:
            lp.append(q)
            q = nxt.pop(q)
        keep = [c for k, c in enumerate(lp)
                if (c[0] - lp[k - 1][0]) * (lp[(k + 1) % len(lp)][1] - c[1]) !=
                (c[1] - lp[k - 1][1]) * (lp[(k + 1) % len(lp)][0] - c[0])]
        loops.append([(round(float(x0 + a * cell), 3), round(float(y0 + b * cell), 3)) for a, b in keep])
    return loops


def wall_spot(num, loops, tag, level, base, mh):
    """(x, y, rot) of the one luminaire of a room lit from its wall (POCKET_ROOMS wall): on the middle of its longest
    wall that runs the way the luminaire does (space_rot), turned so its body is in the room with its back against
    the wall face (lum_rect: the body of the SNW Luminaire family lies to the -y side of its insertion point), out of
    the wall bands of the linked plan, mh over the floor (mount, as the stair luminaires) and clear of the linked MEP;
    the next wall where it is not."""
    rot = space_rot(num, tag)
    rect = lum_rect(tag)
    ux, uy = math.cos(rot), math.sin(rot)
    edges = sorted(((math.hypot(b[0] - a[0], b[1] - a[1]), a, b) for lp in loops for a, b in zip(lp, lp[1:] + lp[:1])
                    if abs((b[0] - a[0]) * uy - (b[1] - a[1]) * ux) < 1e-6), key=lambda e: -e[0])
    for ln, a, b in edges:
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        nx, ny = -(b[1] - a[1]) / ln, (b[0] - a[0]) / ln          # into the room: it is on the left of its outline
        ang = round(math.atan2(nx, -ny), 4)                         # the family's -y into the room
        for k in range(41):
            d = 0.02 + rect[3] + 0.05 * k                         # the back of the body 0.02 ft off the wall face
            x, y = round(mx + nx * d, 3), round(my + ny * d, 3)
            c = OH.foot(x, y, ang, rect, shrink=0.0)
            if not WL.in_wall(level, x, y, ang, rect) and \
                    bool(inside(np.array([p[0] for p in c]), np.array([p[1] for p in c]), loops).all()):
                break
        else:
            continue
        if not mount(tag, x, y, base, mh, ang, on_ceiling=False)["mep"]:
            return x, y, ang
    raise AssertionError(f"{num}: no wall for its type {tag} luminaire, clear of the walls and the linked MEP")


def pocket_rooms():
    """The rooms behind the doors of each tenant space (the rooms of one tenant panel in SPACES, as design.py TENANTS
    has them) and of the garage that the model has no room element for (lofts.pockets): ({number: room record}, the
    closets left unlit [dict(doors, ft2, of, level, floor, loops, contents, reason)]). A record has what a room of
    the model has (name, level, loops, area and perimeter inside the walls, height: to its ceiling, or the mean height
    of the structure over it) and floor (elevation), doors (marks), of (the room its door opens from, whose level it
    is on), ceiling (a ceiling of the model over all of it), spec (the SPACES fields), wall and contents (what of the
    linked models is in it: pocket_mep). A toilet room has a water closet of the linked plumbing model in it; a room
    named in POCKET_ROOMS is lit as it says; any other room with equipment of the linked models in it is a utility
    closet (utility_spec), and one with none a closet left unlit (POCKET_UNLIT)."""
    import lofts as LF
    groups = {}
    for n, sp in SPACES.items():
        if sp[6] != "LP-H":
            groups.setdefault(sp[6], []).append(n)
    groups["garage"] = ["P01"]
    out, unlit = {}, []
    fixtures = [e for e in OH.MEP if e["kind"] == "plumbing_fixture" and WC.search(e["label"])]
    for nums in groups.values():
        for f in LF.space_floors(nums):
            added = []
            gx, gy, _, base = LF.outside_region(None, f, clip=False, added=added)
            if not added:
                continue
            own = np.zeros_like(base)
            for g in f["groups"]:
                own |= LF._pip_grid(gx, gy, g)
            lab, _ = LF._label(base & ~own)
            parts = []
            for k in range(1, int(lab.max()) + 1):
                ii, jj = np.nonzero(lab == k)
                if len(ii) * LF.CELL ** 2 >= POCKET_CELL:
                    parts.append((lab == k, round(len(ii) * LF.CELL ** 2, 1),
                                  (gx[jj.min()], gy[ii.min()], gx[jj.max()], gy[ii.max()])))
            for p in added:
                doors = [d for d in LF.DOORS if d["mark"] in p["doors"] and abs(d["z"] - f["z"]) <= LF.FLOOR_JOIN]
                hit = [q for q in parts if abs(q[1] - p["ft2"]) <= 0.2 and any(
                    q[2][0] - 1.5 <= d["x"] <= q[2][2] + 1.5 and q[2][1] - 1.5 <= d["y"] <= q[2][3] + 1.5
                    for d in doors)]
                assert len(hit) == 1, f"pocket behind {p['doors']}: {len(hit)} parts of the raster match it"
                mask, ft2, box = hit[0]
                loops = _outline(mask, gx, gy, LF.CELL)
                d = next(d for d in doors
                         if box[0] - 1.5 <= d["x"] <= box[2] + 1.5 and box[1] - 1.5 <= d["y"] <= box[3] + 1.5)
                of = next((n for n in nums for sgn in (1.0, -1.0)
                           if inside(np.array([d["x"] + sgn * d["n"][0]]), np.array([d["y"] + sgn * d["n"][1]]),
                                     loops_xy(n))[0]), nums[0])
                wc = any(box[0] <= (e["box"][0] + e["box"][2]) / 2 <= box[2] and
                         box[1] <= (e["box"][1] + e["box"][3]) / 2 <= box[3] and abs(e["z0"] - f["z"]) <= 2.0
                         for e in fixtures)
                mark = p["doors"][0]
                X, Y = grid_pts(loops, 1.0, 0.5)
                kinds = [OH.ceiling_at(float(x), float(y), f["z"]) for x, y in zip(X, Y)]
                ceil = all(k_[2] == "ceiling" for k_ in kinds)
                cz = float(np.mean([k_[0] for k_ in kinds])) if ceil else None
                contents = pocket_mep(loops, f["z"], cz)
                # equipment of the linked models standing in it (half or more of its plan box inside the walls)
                equip = [m for m in contents if m["kind"] in EQUIP_KINDS and m["share"] >= 0.5]
                lp_out = [[list(q) for q in lp] for lp in loops]
                if not wc and mark not in POCKET_ROOMS and not equip:
                    assert ft2 < POCKET_UNLIT, f"the room behind {mark} ({ft2} ft2) is no toilet room, holds no " \
                        "equipment and is not in POCKET_ROOMS: say what it is and how it is lit"
                    unlit.append(dict(doors=p["doors"], ft2=ft2, of=of, level=ROOMS[of]["level"],
                                      floor=round(f["z"], 4), loops=lp_out, contents=contents,
                                      reason=f"closet of {ft2} ft2, under {POCKET_UNLIT:.0f} ft2, with no equipment "
                                             "of the linked models in it: storage, or mechanical facilities with no "
                                             "rotating or moving parts, no combustion and no other hazardous "
                                             "equipment (BC 1205.1 exception 2)"))
                    continue
                if wc or mark in POCKET_ROOMS:
                    info = POCKET_ROOMS.get(mark) or dict(number=mark, name="Toilet room", wall=False, em=0,
                                                          spec=toilet_spec(of, ceil))
                else:
                    # equipment requiring servicing: a lighting outlet at or near it, controlled at the door (NEC
                    # 210.70(C)); not a space BC 1205.1 exception 2 leaves unlit (the comment above POCKET_ROOMS)
                    assert ft2 <= UTILITY_MAX, f"the room behind {mark} ({ft2} ft2) holds equipment of the linked " \
                        f"models and is over {UTILITY_MAX:.0f} ft2: add it to POCKET_ROOMS with its controls"
                    info = dict(number=mark, name=CLOSET_NAME, wall=False, em=0,
                                spec=utility_spec(of, (cz - f["z"]) if ceil else None))
                perim = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for lp in loops for a, b in zip(lp, lp[1:] + lp[:1]))
                height = (cz - f["z"]) if ceil else deck(info["number"], loops, f["z"])[1]
                out[info["number"]] = dict(number=info["number"], name=info["name"], level=ROOMS[of]["level"],
                                           floor=round(f["z"], 4), loops=lp_out, area=ft2, perimeter=round(perim, 2),
                                           height=round(height, 3), doors=p["doors"], of=of, ceiling=ceil,
                                           spec=info["spec"], wall=info["wall"], contents=contents, params={})
    return out, unlit


def load_pockets(lt):
    """POCKET from lighting.json (lt): place.py and the reports take the rooms with no room element from there."""
    for s in lt.get("spaces", []):
        pk = s.get("pocket")
        if pk:
            POCKET[s["number"]] = dict(number=s["number"], name=s["name"], level=s["level"], floor=s["floor_ft"],
                                       loops=pk["loops"], area=s["area"], perimeter=pk["perimeter"],
                                       height=pk["height"], doors=pk["doors"], of=pk["of"],
                                       ceiling=pk["ceiling"], wall=pk["wall"], params={})
    return POCKET


SENSOR_STEPS = ((2.0, 0.0), (-2.0, 0.0), (0.0, 2.0), (0.0, -2.0), (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0))
SENSOR_CLEAR = 0.4      # ft: a ceiling sensor's point this far or more inside the walls of its room


def sensor_points(s):
    """Ceiling occupancy sensors of a space (place.py keys os:<room>:<j>), 2 ft east of a luminaire of its layout (in
    a room too small for that, utility closet 101A, the first of SENSOR_STEPS from it that is SENSOR_CLEAR inside its
    walls): in the open offices ("occupancy zones") one for each 600 ft2 share of the layout, elsewhere one; none
    where the sensors are integral to the luminaires or the space has no occupancy or vacancy sensor."""
    ctl = s.get("controls", "")
    pts = s.get("points") or []
    if not ("occupancy" in ctl or "vacancy" in ctl) or "integral" in ctl or not pts:
        return []
    n = max(1, math.ceil(room(s["number"])["area"] / 600.0)) if "occupancy zones" in ctl else 1
    loops = loops_xy(s["number"])

    def at(x, y):
        for dx, dy in SENSOR_STEPS:
            if inside(np.array([x + dx]), np.array([y + dy]), loops)[0] and \
                    dist_all(np.array([x + dx]), np.array([y + dy]), loops)[0] >= SENSOR_CLEAR:
                return x + dx, y + dy
        return x + 2.0, y
    return [at(*pts[int((j + 0.5) * len(pts) / n)]) for j in range(n)]


DESIGN = {}

if __name__ == "__main__":
    for num in SPACES:
        DESIGN[num] = design_space(num)
    # the rooms that have no room element in the model (pocket_rooms), after the rooms of the model
    found, UNLIT = pocket_rooms()
    POCKET.update(found)
    for num, pk in POCKET.items():
        check_integral(num, pk["spec"][0], pk["spec"][1], pk["spec"][7])
        DESIGN[num] = design_space(num)
    # sidelit daylight zones (C405.2.4, daylight.py) of the spaces next to fenestration; what they mean for each space
    # (control required, exempt, under the thresholds, or no zone) is added to its controls. The rooms with no room
    # element have no window or glazed wall (pocket_rooms)
    DL = daylight.analyse([d for d in DESIGN.values() if not d.get("pocket")], ROOMS, LEVEL_ELEV, ARCH, LUM,
                          {k: t["w"] for k, t in TYPES.items()}, DAYLIGHT_OUTDOOR, sensor_points)
    for d in DL:
        d["clause"] = daylight.clause(d)
        DESIGN[d["number"]]["controls"] += "; " + d["clause"]
    cafe_row, cafe_egr = cafe_stair()
    st = stairs() + [cafe_row]
    acc = [accent(n) for n in ("105", "108", "109")]
    sales = sum(ROOMS[n]["area"] for n in ("105", "108", "109"))
    extra = retail_extra(sales)
    acc_w = sum(a["watts"] for a in acc)
    # Equation 4-9: general lighting plus the track (TRK at the current-limiter ratings); the space-by-space
    # allowance plus the merchandise allowance, which is the lesser of TRK and Equation 4-10 (C405.3.2.2.1 item 1)
    general = sum(d["watts"] for d in DESIGN.values()) + sum(s["watts"] for s in st)
    trk = sum(a["trk_w"] for a in acc)
    tclp = general + trk
    # the space-by-space allowance as CALC-01 adds it up (workbook.py: area x allowance, row by row), from each
    # space's area as listed (0.1 ft2), kept unrounded so the percentages print as CALC-01 shows them
    allow = sum(d["lpd_allow"] * d["area"] for d in DESIGN.values()) + sum(s["lpd_allow"] * s["area"] for s in st)
    used = min(trk, extra)
    allow_total = allow + used
    egr = [egress(n, k) for n, k in EM_EVERY.items()] + [cafe_egr]
    units = [unit_layout(n) for n in TYPICAL_UNITS]
    # every coordination move of a luminaire in nudges.json is one a layout takes (NUDGED): LTG-01 and COORD-01 count
    # them, and one whose layout has changed since the clash check found it would only be counted
    stale = sorted(k for k in NUDGE if k.startswith(("ltg:", "unit_ltg:")) and k not in NUDGED)
    assert not stale, f"coordination moves in data/nudges.json that no luminaire of the layouts takes (their " \
        f"layouts changed; delete them, the next clash check finds what is still needed): {', '.join(stale)}"
    ext = exterior()
    signs = exit_signs()
    ent = ext["items"][-1]
    ent["sconces"] = entrance_sconces(signs, ent["doors"])
    assert len(ent["sconces"]) == ent["count"], "one type K sconce per exterior exit door"
    out = dict(llf=LLF, spaces=list(DESIGN.values()), stairs=st, accent=acc, retail_extra_allowance=round(extra, 1),
               accent_w=acc_w, general_w=general, trk_w=trk, tclp_w=tclp, allowance_w=round(allow, 3),
               retail_extra_used_w=round(used, 1), allowance_total_w=round(allow_total, 3),
               pct_of_allowance=round(100 * tclp / allow_total, 1), pct_general=round(100 * general / allow, 1),
               egress=egr, exit_signs=signs, units=units, exterior=ext, daylight=DL, pockets_unlit=UNLIT)
    json.dump(out, open(os.path.join(ROOT, "data", "lighting.json"), "w"), indent=1)
    print(f"{'room':6} {'space':28} {'typ'} {'n':>3} {'W':>5} {'W/ft2':>6} {'allow':>6} {'avg':>5} {'min':>5} "
          f"{'tgt':>4}")
    for d in DESIGN.values():
        print(f"{d['number']:6} {d['space'][:28]:28} {d['type']:3} {d['count']:3} {d['watts']:5} {d['lpd']:6.2f} "
              f"{d['lpd_allow']:6.2f} {d['avg_fc']:5.1f} {d['min_fc']:5.1f} {d['target_fc']:4.0f}")
    for s in st:
        print(f"{s['number']:6} {'Stairwell':28} G   {s['count']:3} {s['watts']:5} {s['lpd']:6.2f} "
              f"{s['lpd_allow']:6.2f}")
    for a in acc:
        print(f"track {a['number']}: {a['count']} heads {a['watts']} W, {a['track_ft']} ft on {len(a['runs'])} runs, "
              f"limiters {[r['limiter_w'] for r in a['runs']]} W -> TRK {a['trk_w']} W")
    print(f"general {general} W vs space-by-space {allow:.1f} W ({100 * general / allow:.1f} %); TCLP {tclp} W vs "
          f"{allow_total:.1f} W with the merchandise allowance min({trk}, {extra:.1f}) "
          f"({100 * tclp / allow_total:.1f} %)")
    for e in egr:
        print(f"egress {e['number']}: {e['em_count']} EM, avg {e['avg_fc']} min {e['min_fc']} max/min {e['max_min']} "
              f"-> {e['complies']}")
    print("units", [(u["number"], u["count"]) for u in units])
    print(f"exterior {ext['total_w']} W vs {ext['total_allowance']} W -> {ext['complies']}")
    for d in DL:
        print(f"daylight {d['number']}: {d['status']}, primary {d['primary']['area']:.0f} ft2 {d['primary']['watts']} W, "
              f"secondary {d['secondary']['area']:.0f} ft2 {d['secondary']['watts']} W, "
              f"{len(d['sensors'])} photosensors" + "".join(
                  f"; {ps['channel']} at {ps['x']}, {ps['y']}, +{ps['mount_ft']} ft"
                  + (f" (under {ps['under']})" if ps.get("under") else "") for ps in d["sensors"]))
        for w_ in d.get("warnings", []):
            print(f"DAYLIGHT WARNING {d['number']}: {w_}", file=sys.stderr)
    for i in ext["items"]:
        print("  ", i["area"], i["count"], i["watts"], i["allowance"])
    # mounting heights (LTG-01): each luminaire's height above the floor under it, and what sets it where the design
    # height does not fit under what is over it
    for tag, mts in ([(f"{d['number']} {d['type']}", d["mounts"]) for d in DESIGN.values()] +
                     [(f"{s['number']} G", s["points"]) for s in st] +
                     [(f"track {a['number']}", a["mounts"]) for a in acc] +
                     [(f"exterior {g}", m) for g, m in ext["mounts"].items()] +
                     [("exit signs", signs), ("sconces", ent["sconces"])]):
        hs = [m["h"] for m in mts]
        lim = sorted({m["lim"] for m in mts if m["lim"]})
        print(f"mounting {tag}: {min(hs):.2f} to {max(hs):.2f} ft above the floor"
              + (f", {sum(1 for m in mts if m['lim'])} set by: {'; '.join(lim)}" if lim else ""))
    # the linked MEP: what moved in plan or hangs lower to keep every luminaire MEP_CLEAR from it
    moved = [m_ for d in DESIGN.values() for m_ in d["mep"]] + [m_ for a in acc for m_ in a["mep"]] + \
        [m_ for u in units for m_ in u["mep"]]
    for m_ in moved:
        print(f"mep {m_['key']}: " + (f"moved from ({m_['frm'][0]}, {m_['frm'][1]}) to ({m_['to'][0]}, {m_['to'][1]})"
                                      if m_["frm"] != m_["to"] else "in place") +
              (f" off {m_['off']}" if m_["off"] else "") +
              (f", {m_['dz']:.2f} ft lower, under {m_['under']}" if m_["dz"] > 1e-3 else ""))
    for tag, rows in ([(f"{s['number']} G", s["points"]) for s in st] + [("exit signs", signs),
                                                                          ("sconces", ent["sconces"])] +
                      [(f"exterior {g}", m) for g, m in ext["mounts"].items()]):
        for m_ in rows:
            if m_.get("mep_dz"):
                print(f"mep {tag} at ({m_.get('x')}, {m_.get('y')}): {m_['mep_dz']:.2f} ft lower, under {m_['lim']}")
    print(f"mep: {len(moved)} luminaires of the spaces, tracks and units moved or hang lower; every luminaire clears "
          f"the linked MEP by {OH.MEP_CLEAR * 12:.0f} in")
    for d in DESIGN.values():
        if d.get("kitchen"):
            k_ = d["kitchen"]
            print(f"kitchen {d['number']}: {d['count']} type {d['type']} {d['watts']} W ({d['lpd']:.3f} W/ft2 of "
                  f"{d['lpd_allow']}), hood {k_['hood']} left out, nearest body {k_['hood_gap']} ft from it; general "
                  f"avg {d['avg_fc']} min {d['min_fc']} max {d['max_fc']}")
            for z_ in k_["zones"]:
                print(f"  zone {z_['name']}: {z_['n']} points at {z_['wp']} ft, avg {z_['avg']} min {z_['min']} max "
                      f"{z_['max']} max/min {z_['max_min']} (at least {z_['need']:.0f} fc) -> {z_['ok']}")
    # a layout that does not meet its target with the luminaires at their real heights stops the build
    assert all(d["meets"] for d in DESIGN.values()), \
        f"spaces short of their target or egress: {[d['number'] for d in DESIGN.values() if not d['meets']]}"
