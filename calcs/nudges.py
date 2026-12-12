"""Coordination moves: merge the clear positions found in the Revit model check (revit/py/b6_coord.py ->
data/coord.json) into data/nudges.json, which calcs/lighting.py and calcs/place.py apply to the layout.

    python3 calcs/nudges.py        (after pulling data/coord.json from the VM)

Each entry is  key -> {"orig": [x, y, z] before any move, "d": [dx, dy, dz] total move in ft}.  A ceiling luminaire
takes the first offset that keeps it inside its room, at least 1 ft from the walls and 3 ft from the other
luminaires; wall-mounted elements and panels take the first offset found (the search in b6_coord already keeps them
on their wall and clear of walls, doors and casework), except that a panel may not leave the room place.py keeps it
in (place.json panels 'room'), the same check place.py makes.  Entries accumulate, so a later clean check keeps
them.
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = json.load(open(os.path.join(ROOT, "data", "coord.json")))
P = json.load(open(os.path.join(ROOT, "data", "place.json")))
ARCH = json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))
ROOMS = {r["number"]: r for r in ARCH["rooms"]}
NPATH = os.path.join(ROOT, "data", "nudges.json")
N = json.load(open(NPATH)) if os.path.exists(NPATH) else {}
EL = {e["key"]: e for e in P["elements"]}
PROOM = {p["name"]: p.get("room") for p in P.get("panels", [])}


def loops(num):
    return [[(p[0], p[1]) for p in lp] for lp in ROOMS[num]["loops"]]


def in_poly(x, y, lp):
    c = False
    for (x0, y0), (x1, y1) in zip(lp, lp[1:] + lp[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def d_seg(x, y, a, b):
    (x0, y0), (x1, y1) = a, b
    L2 = (x1 - x0) ** 2 + (y1 - y0) ** 2
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / L2))
    return math.hypot(x - (x0 + t * (x1 - x0)), y - (y0 + t * (y1 - y0)))


def room_ok(num, x, y, others):
    lps = loops(num)
    inside = False
    for lp in lps:
        inside ^= in_poly(x, y, lp)
    if not inside:
        return False
    if min(d_seg(x, y, a, b) for lp in lps for a, b in zip(lp, lp[1:] + lp[:1])) < 1.0:
        return False
    return all(math.hypot(x - ox, y - oy) >= 3.0 for ox, oy in others)


def add(key, e, off):
    old = N.get(key)
    if old:
        d = [old["d"][i] + off[i] for i in range(3)]
        orig = old["orig"]
    else:
        d = list(off)
        orig = [e["x"], e["y"], e["off"]]
    N[key] = dict(orig=[round(v, 3) for v in orig], d=[round(v, 3) for v in d])


moved, stuck, refused = [], [], []
for key, cands in sorted(C.get("fixes", {}).items()):
    e = EL.get(key)
    if e is None:
        continue
    head, num = key.split(":")[0], key.split(":")[1]
    pick = None
    for off in cands:
        if head in ("ltg", "unit_ltg") and num in ROOMS:
            others = [(o["x"], o["y"]) for k, o in EL.items() if k.startswith(f"{head}:{num}:") and k != key]
            if not room_ok(num, e["x"] + off[0], e["y"] + off[1], others):
                continue
        pick = off
        break
    if pick is None:
        stuck.append(key)
        continue
    add(key, e, pick)
    EL[key] = dict(e, x=e["x"] + pick[0], y=e["y"] + pick[1], off=e["off"] + pick[2])
    moved.append((key, pick))
for name, off in sorted(C.get("panel_fixes", {}).items()):
    key = f"panel:{name}"
    if key not in EL:
        continue
    e = EL[key]
    # A panel stays in the room place.py keeps it in: the service equipment in P05, EVP in P01, ELI-1 and LP-EM in
    # 107, a tenant panel in its tenant room, a unit panel in its unit (NEC 240.24(B)). b6_coord slides panels along
    # their wall and can cross into the next room, so a move that puts the point 0.5 ft in front of the panel outside
    # that room is refused. place.py skips such a move too, so storing it would only grow an entry that is never used.
    room = PROOM.get(name)
    if room in ROOMS:
        fx = e["x"] + off[0] - 0.5 * math.sin(e["rot"])
        fy = e["y"] + off[1] + 0.5 * math.cos(e["rot"])
        inside = False
        for lp in loops(room):
            inside ^= in_poly(fx, fy, lp)
        if not inside:
            refused.append(key)
            continue
        # It must also stay on a wall of that room: the panel's insertion point (its back, on the wall face) and
        # points 0.6 ft to each side along the wall lie within 0.2 ft of the room outline. A slide past the end of
        # the wall into an open part of the same room (a unit entry, say) passes the test above but hangs the panel
        # on nothing.
        ux, uy = math.cos(e["rot"]), math.sin(e["rot"])
        bx, by = e["x"] + off[0], e["y"] + off[1]
        segs = [(a, b) for lp in loops(room) for a, b in zip(lp, lp[1:] + lp[:1])]
        if any(min(d_seg(bx + s * ux, by + s * uy, a, b) for a, b in segs) > 0.2 for s in (-0.6, 0.0, 0.6)):
            refused.append(key)
            continue
    add(key, e, [off[0], off[1], 0.0])
    moved.append((key, off))
json.dump(N, open(NPATH, "w"), indent=1, sort_keys=True)
print(f"moved {len(moved)}, no clear position {len(stuck)}: {stuck}; refused, would leave the panel's room or wall "
      f"{len(refused)}: {refused}; nudges.json holds {len(N)}")
for k, o in moved:
    print("  ", k, [round(v, 2) for v in o])
