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
SPACES = {
    "P01": ("Parking area, interior", "D", 9.0, 0.0, 5.0, 1.0, "LP-H",
            "integral occupancy sensors reduce >= 30 % in zones <= 3,600 ft2 (C405.2.9); time switch", "garage"),
    "P05": ("Electrical/mechanical room", "F", 9.0, 2.5, 30.0, 0, "LP-H",
            "manual switch (C405.2 exception 1: automatic shutoff could endanger safety)", ""),
    "P02": ("Electrical/mechanical room", "F", 9.0, 2.5, 30.0, 0, "LP-H", "manual switch", ""),
    "P03": ("Electrical/mechanical room", "F", 9.0, 2.5, 30.0, 0, "LP-H", "manual switch", ""),
    "P04": ("Storage room", "F", 9.0, 2.5, 15.0, 0, "LP-H", "occupancy sensor", ""),
    "107": ("Electrical/mechanical room", "F", 8.5, 2.5, 30.0, 0, "LP-H", "manual switch", "street"),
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
# layout is on LP-EM through a UL 924 relay (1 = all). P05 holds the service disconnect (BC 1008.3.3 item 1);
# retail 108 has an occupant load of 77 (> 74 for one exit, so two exits and aisle lighting, BC 1008.3.1)
EM_EVERY = {"201": 1, "302": 1, "402": 1, "502": 1, "106": 1, "P01": 1, "P05": 1, "108": 3}
# stairs: lighting per landing, 3 stairs x 7 levels, area counted once per level served
STAIRS = {"S1": 7, "S2": 7, "S3": 6}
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


def stairs():
    out = []
    for num, levels in STAIRS.items():
        r = ROOMS[num]
        area = r["area"] * levels
        n = 2 * levels            # one G luminaire at each landing and one at each intermediate landing
        w = n * TYPES["G"]["w"]
        allow = nycecc.SBS_LPD["Stairwell"] * area
        out.append(dict(number=num, name="Stair", space="Stairwell", type="G", count=n, area=round(area, 1),
                        watts=w, lpd=round(w / area, 3), allowance_w=round(allow, 1),
                        lpd_allow=nycecc.SBS_LPD["Stairwell"], panel="LP-EM",
                        controls="bi-level sensor, 50 % reduction; all on the inverter (egress)"))
    return out


# --------------------------------------------------------------------------------------------
# Retail display (accent) lighting: C405.3.2.2.1 additional allowance, Equation 4-10
# --------------------------------------------------------------------------------------------
def retail_extra(sales_area):
    """Additional interior lighting power = 750 W + (Retail Area 1 x 0.40) (all floor area as area 1 here)."""
    return nycecc.RETAIL_EXTRA_BASE_W + nycecc.RETAIL_EXTRA_W_FT2[1] * sales_area


def accent(num):
    r = ROOMS[num]
    n = math.ceil(r["area"] / 60.0)           # one track head per ~60 ft2 of sales floor
    return dict(number=num, type="E", count=n, watts=n * TYPES["E"]["w"])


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


OUTSIDE_DOORS = {"S11B"}


def exterior_exit_doors():
    """Exterior exit doors at street level, including the stair discharge doors in the curtain wall (S22A, S31B):
    each gets an emergency wall sconce at the landing (BC 1008.3.2 item 5). Width from the type name; single store
    doors taken as 3 ft and double store doors as 6 ft."""
    import re
    out = []
    for d in ARCH["doors"]:
        mark = ((d["params"].get("Mark") or [None, ""])[1]) or ""
        if not d["level"].startswith("L1"):
            continue
        # S11B: stair S1 vestibule door to the pocket park, a passage-door type that opens to the exterior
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


DESIGN = {}

if __name__ == "__main__":
    for num in SPACES:
        DESIGN[num] = design_space(num)
    st = stairs()
    acc = [accent(n) for n in ("105", "108", "109")]
    sales = sum(ROOMS[n]["area"] for n in ("105", "108", "109"))
    extra = retail_extra(sales)
    acc_w = sum(a["watts"] for a in acc)
    tclp = sum(d["watts"] for d in DESIGN.values()) + sum(s["watts"] for s in st)
    allow = sum(d["allowance_w"] for d in DESIGN.values()) + sum(s["allowance_w"] for s in st)
    egr = [egress(n, k) for n, k in EM_EVERY.items()]
    units = [unit_layout(n) for n in TYPICAL_UNITS]
    ext = exterior()
    out = dict(llf=LLF, spaces=list(DESIGN.values()), stairs=st, accent=acc, retail_extra_allowance=round(extra, 1),
               accent_w=acc_w, tclp_w=tclp, allowance_w=round(allow, 1), pct_of_allowance=round(100 * tclp / allow, 1),
               egress=egr, units=units, exterior=ext)
    json.dump(out, open(os.path.join(ROOT, "data", "lighting.json"), "w"), indent=1)
    print(f"{'room':5} {'space':28} {'typ'} {'n':>3} {'W':>5} {'W/ft2':>6} {'allow':>6} {'avg':>5} {'min':>5} {'tgt':>4}")
    for d in DESIGN.values():
        print(f"{d['number']:5} {d['space'][:28]:28} {d['type']:3} {d['count']:3} {d['watts']:5} {d['lpd']:6.2f} "
              f"{d['lpd_allow']:6.2f} {d['avg_fc']:5.1f} {d['min_fc']:5.1f} {d['target_fc']:4.0f}")
    for s in st:
        print(f"{s['number']:5} {'Stairwell':28} G   {s['count']:3} {s['watts']:5} {s['lpd']:6.2f} {s['lpd_allow']:6.2f}")
    print(f"TCLP {tclp} W vs allowance {allow:.0f} W ({100 * tclp / allow:.0f} %); accent {acc_w} W vs extra "
          f"{extra:.0f} W")
    for e in egr:
        print(f"egress {e['number']}: {e['em_count']} EM, avg {e['avg_fc']} min {e['min_fc']} max/min {e['max_min']} "
              f"-> {e['complies']}")
    print("units", [(u["number"], u["count"]) for u in units])
    print(f"exterior {ext['total_w']} W vs {ext['total_allowance']} W -> {ext['complies']}")
    for i in ext["items"]:
        print("  ", i["area"], i["count"], i["watts"], i["allowance"])
