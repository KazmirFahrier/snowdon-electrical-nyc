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
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import illum  # noqa: E402
import nycecc  # noqa: E402
from photometry import TYPES, ies_path  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCH = json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))
ROOMS = {r["number"]: r for r in ARCH["rooms"]}
LLF = 0.85          # LLD 0.90 (L80 at 60,000 h, 50,000 h service) x LDD 0.95 (clean, 2-year cleaning), rounded

# number: (LPD space type, luminaire, mounting height ft, work plane ft, target avg fc, target min fc,
#          panel, control intent, detailed area)
# elevator machine rooms P02, P03: enclosed, under 300 ft2 (C405.2.1 item 17); switch at the point of entry
MR_CONTROLS = "vacancy sensor: manual on, off within 15 min (C405.2.1.1); switch at the point of entry (NEC 620.23(B))"
SPACES = {
    "P01": ("Parking area, interior", "D", 9.0, 0.0, 5.0, 1.0, "LP-H",
            "integral occupancy sensors reduce >= 30 % in zones <= 3,600 ft2 (C405.2.9); time switch", "garage"),
    "P05": ("Electrical/mechanical room", "F", 9.0, 2.5, 30.0, 0, "LP-H",
            "manual switch (C405.2 exception 1: automatic shutoff could endanger safety)", ""),
    "P02": ("Electrical/mechanical room", "F", 9.0, 2.5, 30.0, 0, "LP-H", MR_CONTROLS, ""),
    "P03": ("Electrical/mechanical room", "F", 9.0, 2.5, 30.0, 0, "LP-H", MR_CONTROLS, ""),
    "P04": ("Storage room", "F", 9.0, 2.5, 15.0, 0, "LP-H", "occupancy sensor", ""),
    # with a C405.2.1.1 sensor the room needs no time switch (C405.2.2) and no dimming (C405.2.3 item 11)
    "107": ("Electrical/mechanical room", "F", 8.5, 2.5, 30.0, 0, "LP-H",
            "occupancy sensor: manual on, off within 15 min (C405.2.1.1)", "street"),
    "106": ("Lobby", "H", 14.0, 0.0, 10.0, 0, "LP-H", "time switch, dimming (C405.2.2, C405.2.3)", "street"),
    "105": ("Sales area", "A", 9.5, 2.5, 30.0, 0, "RP-105",
            "occupancy sensor + time switch, daylight zone at storefront, accent on own control", "street"),
    "108": ("Sales area", "C", 14.0, 2.5, 30.0, 0, "RP-108",
            "occupancy sensor + time switch, daylight zone at storefront, accent on own control", "street"),
    "109": ("Sales area", "C", 13.0, 2.5, 30.0, 0, "RP-109",
            "occupancy sensor + time switch, daylight zone at storefront, accent on own control", "street"),
    "101": ("Dining area, family", "H", 11.0, 2.5, 15.0, 0, "KP-101", "time switch, dimming, daylight zone", "street"),
    "102": ("Food preparation area", "F", 9.5, 3.0, 50.0, 0, "KP-101", "manual-on occupancy sensor", "street"),
    # mezzanine pendants hang below the W16/W18 beams (bottom 8.75 ft above the mezzanine floor, COORD-01)
    "200": ("Dining area, family", "H", 7.5, 2.5, 15.0, 0, "KP-101", "time switch, dimming", "street"),
    # L2 corridor ceiling held at 8.5 ft: the 16K6 joists above it reach down to 8.92 ft (COORD-01)
    "201": ("Corridor", "G", 8.5, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction (C405.2.1.4, C405.2.1.5)", ""),
    "302": ("Corridor", "G", 9.0, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction", ""),
    "402": ("Corridor", "G", 9.0, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction", "typical"),
    "502": ("Corridor", "G", 9.0, 0.0, 10.0, 0, "LP-H", "occupancy sensor, 50 % reduction", ""),
    "301": ("Office, open plan", "C", 9.0, 2.5, 35.0, 0, "OP-301", "occupancy zones <= 600 ft2, daylight zones, dimming", ""),
    "401": ("Office, open plan", "C", 9.0, 2.5, 35.0, 0, "OP-401", "occupancy zones <= 600 ft2, daylight zones, dimming",
            "office"),
    "501": ("Office, open plan", "C", 9.0, 2.5, 35.0, 0, "OP-501", "occupancy zones <= 600 ft2, daylight zones, dimming", ""),
}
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
# there). One type G at each floor landing, at the end of the stair nearest that floor's door, and one at each
# intermediate landing, half way up at the other end (BC 1008.3.2 item 2); area counted once per level served
STAIRS = {"S1": ["Parking", "L1 - Block 35", "L2", "L3", "L4", "L5", "R2"],
          "S2": ["Parking", "L1 - Block 43", "L2", "L3", "L4", "L5", "R2"],
          "S3": ["Parking", "L1 - Block 43", "L2", "L3", "L4", "L5", "R2"]}
STAIR_MOUNT = 8.0   # ft above the landing or tread below
# open stair from cafe 101 up to mezzanine 200 on M1 (E-102): the flight runs north along the east wall of the cafe,
# x -54.2 to -50.6, from the first riser at y 20.6 to the M1 landing (x -57.67 to -50.6, y 35.7 to 41.7), which
# opens west into the mezzanine. It is the mezzanine's only way out, an interior exit access stairway (BC 1008.3.1
# item 3, 1008.3.2 item 1). The cafe and mezzanine layouts leave it dark, so it gets its own type G luminaires on
# LP-EM: at the foot, over the middle of the flight (both on the east wall) and over the landing.
CAFE_STAIR = dict(number="101-ST", name="Cafe stair to mezzanine 200", base="L1 - Block 35", top="M1",
                  x=(-54.2, -50.6), y=(20.6, 35.7), landing=((-57.67, -50.6), (35.7, 41.7)))
# retail display track (C405.3.1 TRK, C405.3.2.2.1): runs along each store at these x, midway between the columns of
# general luminaires, 3 ft clear of the walls (the longest clear piece of each line); heads evenly spaced on the runs
# (the west run in 105 sits 6 in east of that line, clear of the 16K6 joist above it: COORD-01)
TRACK_X = {"105": [-39.1, -30.2], "108": [18.6, 33.4], "109": [56.2]}
TRACK_INSET = 3.0
# each run is protected by a permanent current limiter rated at the heads' current (12 W at 0.9 power factor),
# rounded up to 50 W; TRK is the limiters' wattage limit (Equation 4-9 TRK item 2)
PF_LED = 0.9
LIMITER_STEP = 50
# glazed facade edges for the primary sidelit daylight zones (from the model elevations): room -> sides
GLAZED = {"105": ["S"], "108": ["S"], "109": ["S", "E"], "101": ["S"], "301": ["W", "N"], "401": ["W", "N"],
          "501": ["W", "N"], "106": ["S"]}
WINDOW_HEAD = 9.0   # ft: primary sidelit zone depth = window head height (C405.2.4.2)
# fixed layouts: P05 luminaires over the working spaces, in two rows clear of the switchboards and meter centers
# (110.26(D)): one over the 6 ft MSB/HDP working space, one over the aisle in front of the meter centers
FIXED = {"P05": [(57.2, -24.4), (57.2, -16.8), (63.6, -16.8), (57.2, -9.2), (63.6, -9.2), (57.2, -1.6),
                 (63.6, -1.6)]}
# coordination moves found in the Revit model check (calcs/nudges.py -> data/nudges.json)
_NP = os.path.join(ROOT, "data", "nudges.json")
NUDGE = json.load(open(_NP)) if os.path.exists(_NP) else {}


def nudged(prefix, pts):
    """Apply the coordination moves to a layout: key f"{prefix}:{i}" moves point i if it is still where it was."""
    out = []
    for i, (x, y) in enumerate(pts):
        n = NUDGE.get(f"{prefix}:{i}")
        if n and abs(n["orig"][0] - x) < 0.3 and abs(n["orig"][1] - y) < 0.3:
            x, y = round(x + n["d"][0], 2), round(y + n["d"][1], 2)
        out.append((x, y))
    return out


def loops_xy(num):
    return [[(p[0], p[1]) for p in loop[:-1]] if loop[0] == loop[-1] else [(p[0], p[1]) for p in loop]
            for loop in ROOMS[num]["loops"]]


def inside(X, Y, loops):
    m = np.zeros_like(X, dtype=bool)
    for lp in loops:
        m ^= illum.point_in_poly(X, Y, lp)
    return m


def dist_all(X, Y, loops):
    return np.min([illum.dist_to_poly(X, Y, lp) for lp in loops], axis=0)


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


def evaluate(loops, pts, tag, mh, wp, area, perim, room_h):
    lums = [dict(x=x, y=y, z=mh, ies=ies_path(tag), rot=0.0, llf=LLF) for x, y in pts]
    X, Y = grid_pts(loops, 2.0, 2.0)
    if len(X) < 4:
        X, Y = grid_pts(loops, 1.0, 1.0)
    E = illum.direct(X, Y, lums, wp) if lums else np.zeros_like(X)
    eir = illum.interreflected(lums, area, perim, min(room_h, mh + 1.0)) if lums else 0.0
    return E + eir, X, Y


def design_space(num):
    space, tag, mh, wp, target, tmin, panel, controls, area_tag = SPACES[num]
    r = ROOMS[num]
    loops = loops_xy(num)
    area, perim, h = r["area"], r["perimeter"], r["height"]
    t = TYPES[tag]
    # start from the lumen-method spacing and tighten until the average meets the target
    n_est = max(1, math.ceil(target * area / (t["lm"] * LLF * 0.6)))
    s = math.sqrt(area / n_est) * 2.5          # start sparse, tighten by 7 % steps: fewest luminaires that work
    inset = min(3.0, s / 2)
    best = None
    for _ in range(0 if num in FIXED else 80):
        # corridors: one row along the corridor (6 ft row pitch keeps a single line in the 6-8 ft corridors)
        pts = layout(loops, tag, s, 6.0, 1.5) if space == "Corridor" else layout(loops, tag, s, s, inset)
        if not pts:
            s *= 0.9
            continue
        E, X, Y = evaluate(loops, pts, tag, mh, wp, area, perim, h)
        st = illum.stats(E)
        best = (pts, E, X, Y, st, s)
        # egress spaces must also pass 1 fc avg / 0.1 fc min / 40:1 on the emergency luminaires alone (BC 1008.3.5)
        if st["avg"] >= target and (tmin == 0 or st["min"] >= tmin) and (
                num not in EM_EVERY or egress_stats(loops, pts[::EM_EVERY[num]], tag, mh)["ok"]):
            break
        s *= 0.93
        inset = min(3.0, s / 2)
    if num in FIXED:
        pts = FIXED[num]
        E, X, Y = evaluate(loops, pts, tag, mh, wp, area, perim, h)
        best = (pts, E, X, Y, illum.stats(E), s)
    pts, E, X, Y, st, s = best
    moved = nudged(f"ltg:{num}", pts)
    if moved != list(pts):
        pts = moved
        E, X, Y = evaluate(loops, pts, tag, mh, wp, area, perim, h)
        st = illum.stats(E)
    watts = len(pts) * t["w"]
    allow = nycecc.SBS_LPD[space] * area
    return dict(number=num, name=r["name"], level=r["level"], space=space, type=tag, count=len(pts),
                mount_ft=mh, workplane_ft=wp, spacing_ft=round(s, 1), area=round(area, 1), watts=watts,
                lpd=round(watts / area, 3), allowance_w=round(allow, 1), lpd_allow=nycecc.SBS_LPD[space],
                target_fc=target, avg_fc=round(st["avg"], 1), min_fc=round(st["min"], 1), max_fc=round(st["max"], 1),
                avg_min=round(st["avg_min"], 1), max_min=round(st["max_min"], 1), n_pts=st["n"], panel=panel,
                controls=controls, area_tag=area_tag, em_every=EM_EVERY.get(num, 0),
                points=[[float(x), float(y)] for x, y in pts],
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


def stair_points(num, levels):
    """Landing luminaires of one stair: (level, x, y, z_off, rot, i), i counting the luminaires on each level."""
    import re
    xs = [p[0] for p in loops_xy(num)[0]]
    ys = [p[1] for p in loops_xy(num)[0]]
    along_y = max(ys) - min(ys) >= max(xs) - min(xs)
    lo, hi = (min(ys), max(ys)) if along_y else (min(xs), max(xs))
    mid = (min(xs) + max(xs)) / 2 if along_y else (min(ys) + max(ys)) / 2
    ends = (lo + 1.5, hi - 1.5)          # luminaire on the end wall, 1.5 ft in
    doors = {}
    for d in ARCH["doors"]:
        if re.match(rf"^{num}\d", door_mark(d)) and door_xy(d) and d["level"] not in doors:
            doors[d["level"]] = door_xy(d)
    out, end = [], 0
    for k, lvl in enumerate(levels):
        if lvl in doors:
            c = doors[lvl][1] if along_y else doors[lvl][0]
            end = 0 if abs(c - lo) <= abs(c - hi) else 1
        pts = [(end, STAIR_MOUNT)]
        if k + 1 < len(levels):
            pts.append((1 - end, (LEVEL_Z[levels[k + 1]] - LEVEL_Z[lvl]) / 2 + STAIR_MOUNT))
        for i, (e, z) in enumerate(pts):
            x, y = (mid, ends[e]) if along_y else (ends[e], mid)
            out.append(dict(level=lvl, x=round(x, 2), y=round(y, 2), z_off=round(z, 2),
                            rot=0.0 if along_y else round(math.pi / 2, 4), i=i))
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
        out.append(dict(number=num, name="Stair", space="Stairwell", type="G", count=n, area=round(area, 1),
                        watts=w, lpd=round(w / area, 3), allowance_w=round(allow, 1),
                        lpd_allow=nycecc.SBS_LPD["Stairwell"], panel="LP-EM", levels=levels,
                        basis=f"{r['area']:.0f} ft2 x {len(levels)} levels",
                        controls="bi-level sensor, 50 % reduction; all on the inverter (egress)", points=pts))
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
    pts = [dict(level=c["base"], x=xw, y=yf, z_off=round(float(tread(yf)) + STAIR_MOUNT, 2),
                rot=round(math.pi / 2, 4), i=0),
           dict(level=c["base"], x=xw, y=ym, z_off=round(float(tread(ym)) + STAIR_MOUNT, 2),
                rot=round(math.pi / 2, 4), i=1),
           dict(level=c["top"], x=round((lx0 + lx1) / 2, 2), y=round((ly0 + ly1) / 2, 2), z_off=STAIR_MOUNT,
                rot=0.0, i=0)]
    lums = [dict(x=p["x"], y=p["y"], z=LEVEL_Z[p["level"]] - LEVEL_Z[c["base"]] + p["z_off"], ies=ies_path("G"),
                 rot=math.degrees(p["rot"]), llf=LLF) for p in pts]
    X, Y = grid_pts([outline], 1.0, 1.0)
    E = surface_on(X, Y, tread(Y), lums)
    st = illum.stats(E)
    ok = st["avg"] >= 1.0 and st["min"] >= 0.1 and st["max_min"] <= 40.0
    area = (lx1 - lx0) * (ly1 - ly0)    # the M1 landing; the flight is inside cafe 101 and counted there
    w = len(pts) * TYPES["G"]["w"]
    row = dict(number=c["number"], name=c["name"], space="Stairwell", type="G", count=len(pts), area=round(area, 1),
               watts=w, lpd=round(w / area, 3), allowance_w=round(nycecc.SBS_LPD["Stairwell"] * area, 1),
               lpd_allow=nycecc.SBS_LPD["Stairwell"], panel="LP-EM", levels=[c["base"], c["top"]],
               basis="M1 landing; the flight is in 101",
               controls="bi-level sensor, 50 % reduction; all on the inverter (egress)", points=pts,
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


def accent(num):
    """Display track of one store: runs, heads, current limiters and the Equation 4-9 TRK wattage."""
    r = ROOMS[num]
    n = math.ceil(r["area"] / 60.0)           # one track head per ~60 ft2 of sales floor
    runs = [(x,) + track_run(loops_xy(num), x) for x in TRACK_X[num]]
    total = sum(b - a for _, a, b in runs)
    share = [n * (b - a) / total for _, a, b in runs]       # heads shared by run length, largest remainder
    heads = [int(s) for s in share]
    for k in sorted(range(len(runs)), key=lambda k: heads[k] - share[k])[:n - sum(heads)]:
        heads[k] += 1
    out, pts = [], []
    for (x, a, b), h in zip(runs, heads):
        lim = math.ceil(h * TYPES["E"]["w"] / PF_LED / LIMITER_STEP) * LIMITER_STEP
        out.append(dict(x0=x, y0=round(a, 2), x1=x, y1=round(b, 2), length_ft=round(b - a, 1), heads=h,
                        limiter_w=lim))
        pts += [[x, round(a + (j + 0.5) * (b - a) / h, 2)] for j in range(h)]
    lim_w = sum(o["limiter_w"] for o in out)
    d = DESIGN[num]
    return dict(number=num, name=r["name"], level=r["level"], type="E", count=n, watts=n * TYPES["E"]["w"],
                track_ft=round(total, 1), limiter_w=lim_w, trk_w=lim_w, mount_ft=d["mount_ft"], panel=d["panel"],
                runs=out, points=pts)


# --------------------------------------------------------------------------------------------
# Egress lighting (Building Code 1008.3: 1 fc average, 0.1 fc minimum at the floor, 40:1 max:min)
# --------------------------------------------------------------------------------------------
def egress_stats(loops, pts, tag, mh):
    """Emergency luminaires only, direct light (no interreflection credit), on a floor grid 1 ft in from the
    walls: the whole floor is treated as the path of egress, which is stricter than BC 1008.3.5 asks."""
    lums = [dict(x=x, y=y, z=mh, ies=ies_path(tag), rot=0.0, llf=LLF) for x, y in pts]
    X, Y = grid_pts(loops, 1.0, 1.0)
    E = illum.direct(X, Y, lums, 0.0)
    st = illum.stats(E)
    st["ok"] = st["avg"] >= 1.0 and st["min"] >= 0.1 and st["max_min"] <= 40.0
    return dict(st, X=X, Y=Y, E=E)


def egress(num, every=1):
    """Every `every`-th luminaire of the space on the inverter; check the floor-level grid."""
    d = DESIGN[num]
    pts = d["points"][::every]
    st = egress_stats(loops_xy(num), pts, d["type"], d["mount_ft"])
    return dict(number=num, name=ROOMS[num]["name"], em_count=len(pts), em_every=every, count=d["count"],
                em_points=pts, avg_fc=round(st["avg"], 2), min_fc=round(st["min"], 2), max_min=round(st["max_min"], 1),
                complies=st["ok"], grid=dict(x=st["X"].round(1).tolist(), y=st["Y"].round(1).tolist(),
                                             e=st["E"].round(2).tolist()))


# --------------------------------------------------------------------------------------------
# Dwelling units on the typical floor (L4) and the enlarged loft unit 405
# --------------------------------------------------------------------------------------------
TYPICAL_UNITS = ["403", "404", "405", "406", "407", "408", "409", "410"]


def unit_layout(num):
    loops = loops_xy(num)
    pts = nudged(f"unit_ltg:{num}", layout(loops, "L", 10.0, 10.0, 3.0))
    return dict(number=num, type="L", count=len(pts), watts=len(pts) * TYPES["L"]["w"],
                efficacy=round(TYPES["L"]["lm"] / TYPES["L"]["w"], 1), points=[[float(x), float(y)] for x, y in pts])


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


def exit_signs():
    """Exit signs (BC 1013.1): over every stair door on every level and every exterior exit door at street level, then
    a directional sign at the head of the cafe stair on M1, facing the mezzanine, from which the exit is not seen."""
    import re
    out, extra = [], []
    for d in ARCH["doors"]:
        mark = door_mark(d)
        stair = re.match(r"^S\d", mark) is not None
        exterior = d["level"].startswith("L1") and ("Exterior" in d["type"] or "Storefront" in d["type"]
                                                    or "Store" in d["family"] or "Revolving" in d["family"]
                                                    or mark in OUTSIDE_DOORS)
        if not (stair or exterior) or door_xy(d) is None:
            continue
        x, y, rot = door_xy(d)
        # doors taken in by OUTSIDE_DOORS go last, so the earlier sign keys (and their coordination moves) stay put
        (extra if mark in OUTSIDE_DOORS and not stair else out).append(dict(level=d["level"], x=x, y=y, rot=rot,
                                                                           mark=mark, kind="exit"))
    (lx0, _), (ly0, ly1) = CAFE_STAIR["landing"]
    return out + extra + [dict(level=CAFE_STAIR["top"], x=lx0 + 0.5, y=(ly0 + ly1) / 2, rot=round(math.pi / 2, 4),
                               mark="", kind="directional")]


def exterior_exit_doors():
    """Exterior exit doors at street level, including the stair discharge doors in the curtain wall (S22A, S31B):
    each gets an emergency wall sconce at the landing (BC 1008.3.2 item 5). Width from the type name; single store
    doors taken as 3 ft and double store doors as 6 ft."""
    import re
    out = []
    for d in ARCH["doors"]:
        mark = door_mark(d)
        if not d["level"].startswith("L1"):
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


def exterior():
    z = nycecc.EXT[2]
    park = perimeter_points("104", 18.0, 3.0)
    roof = perimeter_points("R100", 24.0, 3.0)
    canopy = layout(loops_xy("103"), "B", 9.0, 9.0, 2.0)
    band = layout(loops_xy("R101"), "B", 8.0, 8.0, 2.0)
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
        dict(area="Bandstand R101 (canopy)", type="B", count=len(band), watts=len(band) * TYPES["B"]["w"],
             allowance=round(z["canopy_ft2"] * ROOMS["R101"]["area"], 1), basis="canopy 0.126 W/ft2"),
        dict(area=f"Building entrances and exit landings ({sconces} doors, {door_ft:.0f} ft of door width)", type="K",
             count=sconces, watts=sconces * TYPES["K"]["w"], allowance=round(z["entrance_lf"] * door_ft, 1),
             basis="entrance 9.8 W/lf of door width", doors=[d["mark"] for d in doors]),
    ]
    total_w = sum(i["watts"] for i in items)
    allow = z["base"] + sum(i["allowance"] for i in items)
    return dict(zone=2, items=items, total_w=total_w, base_allowance=z["base"], total_allowance=round(allow, 1),
                complies=total_w <= allow, points=dict(park=park, roof=roof, canopy=canopy, band=band))


def entrance_sconces(signs, marks):
    """Type K landing sconces, one per exterior exit door, in the order of the exit signs at those doors (place.py
    keys them ext:ent:<i>). The exit sign stays over the door; the sconce goes on the wall line 1 ft past the jamb, so
    the plan shows both. Of the two sides it takes the one with building wall behind it (a street-level room within
    the fewest feet across the wall line), and on a tie the side away from the nearest other door."""
    width = {d["mark"]: d["width_ft"] for d in exterior_exit_doors()}
    others = [(door_mark(d), door_xy(d)) for d in ARCH["doors"] if d["level"].startswith("L1") and door_xy(d)]
    l1 = [n for n, r in ROOMS.items() if r["level"].startswith("L1")]

    def wall_gap(x, y, nx, ny):
        for s in (0.6, 1.5, 2.5):
            for sg in (1, -1):
                px, py = np.array([x + sg * s * nx]), np.array([y + sg * s * ny])
                if any(inside(px, py, loops_xy(n))[0] for n in l1):
                    return s
        return 99.0

    out = []
    for e in signs:
        if e["mark"] not in marks:
            continue
        ux, uy = math.cos(e["rot"]), math.sin(e["rot"])
        a = width.get(e["mark"], 3.0) / 2 + 1.0
        _, (ox, oy, _) = min(((math.hypot(p[0] - e["x"], p[1] - e["y"]), p) for m, p in others if m != e["mark"]),
                             key=lambda t: t[0])
        away = -1.0 if (ox - e["x"]) * ux + (oy - e["y"]) * uy > 0 else 1.0
        sg = min((away, -away), key=lambda s: wall_gap(e["x"] + s * a * ux, e["y"] + s * a * uy, -uy, ux))
        out.append(dict(mark=e["mark"], level=e["level"], x=round(e["x"] + sg * a * ux, 3),
                        y=round(e["y"] + sg * a * uy, 3), rot=e["rot"]))
    # no sconce on an exit sign (E-102 must show both symbols and both tags)
    assert all(math.hypot(k["x"] - s["x"], k["y"] - s["y"]) >= 2.0 for k in out for s in signs
               if s["level"] == k["level"]), "type K sconce on an exit sign"
    return out


DESIGN = {}

if __name__ == "__main__":
    for num in SPACES:
        DESIGN[num] = design_space(num)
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
    allow = sum(d["allowance_w"] for d in DESIGN.values()) + sum(s["allowance_w"] for s in st)
    used = min(trk, extra)
    allow_total = allow + used
    egr = [egress(n, k) for n, k in EM_EVERY.items()] + [cafe_egr]
    units = [unit_layout(n) for n in TYPICAL_UNITS]
    ext = exterior()
    signs = exit_signs()
    ent = ext["items"][-1]
    ent["sconces"] = entrance_sconces(signs, ent["doors"])
    assert len(ent["sconces"]) == ent["count"], "one type K sconce per exterior exit door"
    out = dict(llf=LLF, spaces=list(DESIGN.values()), stairs=st, accent=acc, retail_extra_allowance=round(extra, 1),
               accent_w=acc_w, general_w=general, trk_w=trk, tclp_w=tclp, allowance_w=round(allow, 1),
               retail_extra_used_w=round(used, 1), allowance_total_w=round(allow_total, 1),
               pct_of_allowance=round(100 * tclp / allow_total, 1), pct_general=round(100 * general / allow, 1),
               egress=egr, exit_signs=signs, units=units, exterior=ext)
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
    for i in ext["items"]:
        print("  ", i["area"], i["count"], i["watts"], i["allowance"])
