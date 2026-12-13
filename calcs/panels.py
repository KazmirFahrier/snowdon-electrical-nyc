"""Panels, equipment locations and branch circuits for every panel in the building -> data/panels.json.

The Revit build (revit/py/b3_place.py, b4_circuits.py) reads this file: it places the panels and equipment,
circuits the modeled luminaires and devices, and adds a load-connector element for each circuit that has no
modeled device (appliances, equipment, and the floors drawn by typical-floor reference). The panel schedules on
E-601 therefore come from Revit circuits, and their connected loads match this file.

Run after design.py, lighting.py and devices.py:  python3 calcs/panels.py
"""
import json
import math
import os
import sys
from collections import OrderedDict, defaultdict

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import nec  # noqa: E402
from photometry import TYPES  # noqa: E402

ROOT = D.ROOT
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
DEV = json.load(open(os.path.join(ROOT, "data", "devices.json")))
FEED = {f["name"]: f for f in D.FEEDERS}
PF_LED = 0.9
MAX_LTG_VA = 1500.0          # 20 A, 120 V circuit: continuous limit 1,920 VA; design to 1,500 VA
EM_LTG_VA = 1200.0           # LP-EM 15 A fused circuits: continuous limit 1,440 VA; design to 1,200 VA
EM_A = 15
MAX_REC = 6                  # receptacle outlets per 20 A circuit (6 x 180 VA)
# egress luminaires on the inverter (LTG-01): space -> every n-th luminaire of its layout on LP-EM (1 = all)
EM_EVERY = {s["number"]: s["em_every"] for s in LT["spaces"] if s.get("em_every")}
EM_SPACES = tuple(EM_EVERY)
# the circuit note of an appliance NEC 2020 422.5(A) lists (item: its number there), the Revit circuit Comments: Class A
# GFCI protection in one of the places 422.5(B) allows for a hard-wired appliance (reports.py lists them in 26 24 16,
# sheetset.py in power note 2). Its breaker type is "CL A GFCI" (design.BKR), printed after its load name.
GFCI_422 = ("Class A GFCI, 422.5(A){item}: {poles}-pole Class A GFCI breaker, or a listed Class A device in the supply "
            "circuit or factory-installed in the {where} (422.5(B))")

PANELS = OrderedDict()


def add_panel(name, family, phases, mains, bus, fed_from, level, xy, rot=0.0, aic=None, note="", mcb=True):
    PANELS[name] = dict(name=name, family=family, phases=phases, mains_a=mains, bus_a=bus, fed_from=fed_from,
                        level=level, x=round(xy[0], 2), y=round(xy[1], 2), rot=rot,
                        aic_ka=aic, note=note, mcb=mcb, circuits=[])


def ckt(panel, desc, va, poles, amps, kind, elems=None, prot="", note="", volts=None, bkr=None):
    """A branch circuit of the panel. bkr: the breaker type (design.BKR) where the breaker itself gives the
    protection; by default the one prot names (a 422.5(A) appliance's Class A GFCI from its note), "" where a GFCI
    receptacle gives it. name: the load name the Revit panel schedule prints (b4_circuits.py), the description and the
    breaker type after it in brackets ("Refrigerator [GFCI]")."""
    volts = volts or (120 if poles == 1 else 208)
    if bkr is None:
        bkr = ("CL A GFCI" if note.startswith("Class A GFCI, 422.5(A)") else
               {"AFCI": "AFCI", "GFCI": "GFCI", "GFCI/AFCI": "DF", "shunt trip": "ST"}.get(prot, ""))
    assert not bkr or bkr in D.BKR, f"{panel} {desc}: breaker type {bkr!r} not in design.BKR"
    PANELS[panel]["circuits"].append(dict(desc=desc, name=desc + (f" [{bkr}]" if bkr else ""), va=round(va),
                                          poles=poles, a=amps, kind=kind, elems=elems or [], prot=prot, note=note,
                                          volts=volts, bkr=bkr))


def aic(name):
    return round(D.EQUIP_AIC.get(name, 10000) / 1000)


# ------------------------------------------------------------------------------------------------
# Equipment in the service room P05 (layout drawn on E-401) and the rest of the distribution
# ------------------------------------------------------------------------------------------------
# P05 runs x 51.1 to about 66-69.8 ft and y -28.2 to 2.2 ft (Parking level); door on the north wall at x 53.5.
add_panel("MSB", "switchboard", 3, D.SVC_OCPD, D.MSB_BUS, "Con Edison", "Parking", (52.6, -18.0), rot=math.pi / 2,
          aic=200, note="main switchboard: Con Ed CT section, 2500 A main fused switch, distribution", mcb=True)
add_panel("MC-R", "meter_center", 3, FEED["MC-R"]["ocpd"], 1200, "MSB", "Parking", (64.2, -16.0),
          rot=-math.pi / 2, aic=aic("MC-R"), note="residential meter center, 21 meter positions with unit mains")
add_panel("MC-C", "meter_center", 3, FEED["MC-C"]["ocpd"], 800, "MSB", "Parking", (64.6, -6.0), rot=-math.pi / 2,
          aic=aic("MC-C"), note="commercial meter center, 7 tenant meter positions")
# HDP: main lugs, no main of its own (E-501, CALC-01): its overcurrent device is the Class L fused switch in the MSB
# that feeds it (mains_a keeps that rating for the demand check of the schedule header, b3_place.py)
add_panel("HDP", "distribution", 3, FEED["HDP"]["ocpd"], D.HDP_BUS, "MSB", "Parking", (52.6, -5.0), rot=math.pi / 2,
          aic=aic("HDP"), note=f"house distribution switchboard (fusible), CT-metered house service, fed by the "
                               f"{FEED['HDP']['ocpd']} A Class L fused switch in the MSB", mcb=False)
for name, xy, rot in (("LP-H", (65.6, -0.4), -math.pi / 2), ("MP-H", (62.0, 1.7), math.pi)):
    f = FEED[name]
    add_panel(name, "panelboard", 3, f["ocpd"], max(100, f["ocpd"]), "HDP", "Parking", xy, rot=rot, aic=aic(name),
              note=f["note"])
f = FEED["EVP"]
add_panel("EVP", "panelboard", 3, f["ocpd"], next(b for b in (400, 600, 800) if b >= f["ocpd"]), "HDP", "Parking",
          D.EVP_XY, rot=0.0, aic=aic("EVP"), note="EV charging panel, garage")
f = FEED["RP-H"]
add_panel("RP-H", "panelboard", 3, f["ocpd"], 100, "HDP", "R2", (50.0, 10.0), aic=aic("RP-H"),
          note="roof panel, common-area heat pumps")
em_xy = D.ROOMS[D.EM_ROOM]["pt"][:2]
# east wall of utility 107 (design.py: the LP-EM feeder is routed between these points)
ELI_XY, LPEM_XY = D.ELI_XY, D.LPEM_XY
# input: a non-automatic switch at the inverter; the input overcurrent device is the 30 A Class J fuse in HDP
add_panel("ELI-1", "inverter", 3, FEED["ELI-1"]["ocpd"], 30, "HDP", "L1 - Block 37", ELI_XY,
          aic=aic("ELI-1"), note="central lighting inverter, UL 924, 6 kVA, 90 min (BC 2702, NEC 700.12(C)); "
                                 "non-automatic input switch, input OCPD is the HDP 30 A Class J fuse", mcb=False)
add_panel("LP-EM", "panelboard", 3, 30, 100, "ELI-1", "L1 - Block 37", LPEM_XY,
          aic=10, note="emergency lighting panel on inverter output (700.10); 15 A Class J fuses, selectively "
                       "coordinated with the 30 A Class J inverter fuses (700.32)", mcb=False)
for name in ("EL-1", "EL-2"):
    pass
for u in D.UNITS:
    add_panel(u["panel"], "unit_panel", 1, u["feeder_ocpd"], u["panel_bus"], "MC-R", u["panel_level"],
              u["panel_xy"], aic=aic(u["panel"]), note=f"unit {u['number']}")
for t in D.TENANT:
    add_panel(t["panel"], "panelboard", 3, t["feeder_ocpd"], t["panel_bus"], "MC-C", t["level"], t["panel_xy"],
              aic=aic(t["panel"]),
              note=f"{t['use']} tenant, room{'s' if len(t['rooms']) > 1 else ''} {', '.join(t['rooms'])}")

# ------------------------------------------------------------------------------------------------
# Feeders as circuits of the upstream equipment (so Revit builds the distribution tree)
# ------------------------------------------------------------------------------------------------
for name in ("MC-R", "MC-C", "HDP"):
    f = FEED[name]
    ckt("MSB", f"Feeder {name}", f["load_va"], 3, f["ocpd"], "feeder", [dict(src="panel", name=name)],
        note=f"{f['sets']} x 4 x {f['size']} Cu, {f['egc']} EGC")

for u in D.UNITS:
    f = FEED[u["panel"]]
    ckt("MC-R", f"Unit {u['number']} panel {u['panel']}", f["load_va"], 2, f["ocpd"], "feeder",
        [dict(src="panel", name=u["panel"])], note=f"{f['size']} Cu, {f['length']} ft")
for t in D.TENANT:
    f = FEED[t["panel"]]
    ckt("MC-C", f"{t['use'].title()} tenant panel {t['panel']}", f["load_va"], 3, f["ocpd"], "feeder",
        [dict(src="panel", name=t["panel"])], note=f"{f['size']} Cu")
for name in ("EVP", "LP-H", "MP-H", "RP-H", "ELI-1"):
    f = FEED[name]
    ckt("HDP", f"Panel {name}", f["load_va"], 3, f["ocpd"], "feeder", [dict(src="panel", name=name)],
        note=f"{f['size']} Cu")
ckt("HDP", f"PV inverter INV-1, {D.PV_INV_KW:.0f} kW (source, 705.12(B)(3)(2))", 0, 3, D.PV_OCPD, "pv", [],
    note=f"{D.PV_WIRE} Cu, {D.PV_EGC} EGC, 705.28(B), 240.4(D); backfed breaker at the far end of the HDP bus, load "
         "side of the house meter; 120 % rule")
dev = DEV["power"]
for name, idx_kind in (("EL-1", "P02"), ("EL-2", "P03")):
    f = FEED[name]
    i = next(i for i, d in enumerate(dev) if d["kind"] == "DISC" and d["room"] == idx_kind)
    ckt("HDP", f"Elevator {name[-1]} hydraulic pump, 30 hp, via fused disconnect", 88 * 208 * math.sqrt(3), 3,
        f["ocpd"], "motor", [dict(src="dev", i=i)],
        note=f"{f['size']} Cu, 430.22; {f['ocpd']} A Class J time-delay (430.52); 620.51; 620.62 selective")
# inverter output feeder in room 107, the LP-EM feeder of design.py (E-502, CALC-01 Feeders): #10 Cu on the 30 A
# Class J output fuse (240.4(D)); its route length feeds the LP-EM voltage-drop check in CALC-01 (Branch VD)
f = FEED["LP-EM"]
ckt("ELI-1", "Emergency lighting panel LP-EM (inverter output)", f["load_va"], 3, f["ocpd"], "feeder",
    [dict(src="panel", name="LP-EM")],
    note=f"#{f['size']} Cu; {f['ocpd']} A Class J output fuse; 2:1 over the LP-EM 15 A Class J (700.32)")
PANELS["ELI-1"]["circuits"][-1].update(wire=f["size"], run_ft=f["length"])

# ------------------------------------------------------------------------------------------------
# Lighting circuits from the modeled luminaires
# ------------------------------------------------------------------------------------------------
LEVEL_Z = {lv["name"]: lv["elev"] for lv in D.ARCH["levels"]}
EM_VD_PCT = getattr(D, "BRANCH_VD", 2.0)      # LP-EM branch voltage-drop budget, % (C405.11: 5 % in all)
EXIT_OFF, ENT_OFF = 7.5, 8.0                  # exit sign and entrance sconce mounting heights, as placed by place.py


def chunk_by_va(items, va_each, limit):
    out, cur, tot = [], [], 0.0
    for it in items:
        if cur and tot + va_each > limit:
            out.append(cur)
            cur, tot = [], 0.0
        cur.append(it)
        tot += va_each
    if cur:
        out.append(cur)
    return out


def luminaire_va(t):
    return TYPES[t]["w"] / PF_LED


def em_route(pts, wire):
    """Route estimate and voltage drop of one LP-EM branch circuit. pts: (level, x, y, z_off, va) for each load.
    Home run from LP-EM to the nearest load: rectilinear in plan plus the rise between the two levels. Then a
    rectilinear minimum spanning tree over the loads (plan plus the difference in height). Each segment carries the
    current of the loads beyond it; 120 V, Chapter 9 Table 9 steel conduit, pf 0.9. Returns the route length (ft of
    cable), the worst VD % and, for the load where it occurs, the ampere-feet (sum of I x L of the segments on its
    path, so VD % = 2 x Ze x amp-ft / 1000 / 120 x 100) and the one-way length of that path."""
    p = PANELS["LP-EM"]
    xyz = [(x, y, LEVEL_Z[lvl] + z) for lvl, x, y, z, _ in pts]
    home = [abs(x - p["x"]) + abs(y - p["y"]) + abs(LEVEL_Z[lvl] - LEVEL_Z[p["level"]]) for lvl, x, y, _, _ in pts]
    root = min(range(len(pts)), key=home.__getitem__)

    def dist(i, j):
        return sum(abs(a - b) for a, b in zip(xyz[i], xyz[j]))

    parent, seg, order = {root: None}, {root: home[root]}, [root]
    near = {i: (dist(root, i), root) for i in range(len(pts)) if i != root}
    while near:                                   # Prim's algorithm
        i = min(near, key=lambda k: near[k][0])
        seg[i], parent[i] = near.pop(i)
        order.append(i)
        for j in near:
            if dist(i, j) < near[j][0]:
                near[j] = (dist(i, j), i)
    amps = {i: pts[i][4] / nec.V_LN for i in range(len(pts))}
    for i in reversed(order[1:]):
        amps[parent[i]] += amps[i]                # current in the segment that feeds i and the loads beyond it
    vd, aft, plen = {}, {}, {}
    for i in order:
        pi = parent[i]
        vd[i] = (vd[pi] if pi is not None else 0.0) + nec.vdrop_pct(amps[i], seg[i], wire, nec.V_LN, False)
        aft[i] = (aft[pi] if pi is not None else 0.0) + amps[i] * seg[i]
        plen[i] = (plen[pi] if pi is not None else 0.0) + seg[i]
    w = max(vd, key=vd.get)
    return sum(seg.values()), vd[w], aft[w], plen[w]


def em_groups(pts):
    """Split LP-EM loads (layout order, row by row) into the fewest equal runs that stay within EM_LTG_VA and within
    the voltage-drop budget on #12; em_ckt goes to #10 only for a single load that cannot meet it."""
    n = math.ceil(sum(p[4] for p in pts) / EM_LTG_VA)
    while True:
        grps = [list(range(round(k * len(pts) / n), round((k + 1) * len(pts) / n))) for k in range(n)]
        if n >= len(pts) or all(em_route([pts[i] for i in g], "12")[1] <= EM_VD_PCT for g in grps):
            return grps
        n += 1


def em_ckt(desc, pts, elems, note):
    """One LP-EM lighting circuit (15 A Class J fuse) with its route length, wire size and branch voltage drop."""
    wire = "12"
    cable, vd, aft, path = em_route(pts, wire)
    if vd > EM_VD_PCT:
        wire = "10"
        cable, vd, aft, path = em_route(pts, wire)
    ckt("LP-EM", desc, sum(p[4] for p in pts), 1, EM_A, "ltg", elems, note=note)
    PANELS["LP-EM"]["circuits"][-1].update(run_ft=round(path), cable_ft=round(cable), amp_ft=round(aft, 1),
                                           wire=wire, vd_pct=round(vd, 2))


# NEC 620.23(A),(B): machine-room lighting on its own circuit, no other loads, no GFCI ahead, switch at the entry
MR_NOTE = ("620.23(A): lighting only, no other loads, not on the load side of a GFCI; switch at the point of entry "
           "(620.23(B))")
# A room with no room element (lighting.py pocket_rooms) whose luminaires are on the panel of the room its door opens
# from joins a lighting circuit of that room where it has room (MAX_LTG_VA): the toilet rooms of the tenant spaces are
# on the tenant's lighting circuit, ahead of the tenant's room controller, each switched by its own sensor, and the
# circuit's description names them. The others have circuits of their own: service passage 102A on LP-EM, booster
# pump room P01A on LP-H.
ROOM_CKTS = defaultdict(list)       # room -> (panel, circuit, VA unrounded) of its normal lighting circuits
JOINED = {}                         # id(circuit) -> (description without the rooms joined, [(number, name)])


def joined_desc(base, rooms):
    """A circuit's description with the rooms joined to it, by name: 'Lighting 105 Commercial/Retail, toilet rooms
    105A, 105B'."""
    by = defaultdict(list)
    for n, name in rooms:
        by[name.lower()].append(n)
    return base + "".join(f", {name}{'s' if len(ns) > 1 else ''} {', '.join(sorted(ns))}" for name, ns in by.items())


for s in LT["spaces"]:
    num, t = s["number"], s["type"]
    va = luminaire_va(t)
    every = EM_EVERY.get(num, 0)
    allpts = list(range(len(s["points"])))
    split = [("LP-EM", [i for i in allpts if every and i % every == 0]),
             (s["panel"], [i for i in allpts if not (every and i % every == 0)])]
    for panel, pts in split:
        if not pts:
            continue
        part = " (egress)" if panel == "LP-EM" and every > 1 else ""
        if panel == "LP-EM":
            loads = [(s["level"], s["points"][i][0], s["points"][i][1], s["mount_ft"], va) for i in pts]
            grps = em_groups(loads)
            for k, g in enumerate(grps):
                em_ckt(f"Lighting {num} {s['name']}{part}" + (f" ({k + 1})" if len(grps) > 1 else ""),
                       [loads[j] for j in g], [dict(src="ltg", space=num, i=pts[j]) for j in g],
                       # the stair luminaire G of service passage 102A: its own bi-level sensor, with a UL 924 bypass
                       "egress lighting, bi-level sensor" if "bi-level" in s["controls"] else
                       "egress lighting, UL 924 relay")
            continue
        of = (s.get("pocket") or {}).get("of")
        host = min((h for h in ROOM_CKTS.get(of, []) if h[0] == panel and h[2] + va * len(pts) <= MAX_LTG_VA),
                   key=lambda h: h[2], default=None)
        if host is not None:
            _, c, raw = host
            ROOM_CKTS[of][ROOM_CKTS[of].index(host)] = (panel, c, raw + va * len(pts))
            c["va"] = round(raw + va * len(pts))
            c["elems"] += [dict(src="ltg", space=num, i=i) for i in pts]
            base, rooms = JOINED.setdefault(id(c), (c["desc"], []))
            rooms.append((num, s["name"]))
            c["desc"] = joined_desc(base, rooms)
            continue
        for k, grp in enumerate(chunk_by_va(pts, va, MAX_LTG_VA)):
            ckt(panel, f"Lighting {num} {s['name']}" + (f" ({k + 1})" if len(pts) * va > MAX_LTG_VA else ""),
                va * len(grp), 1, 20, "ltg", [dict(src="ltg", space=num, i=i) for i in grp],
                # the room's whole control string, daylight clause included (lighting.py); no schedule prints it,
                # b4_circuits.py writes it into the circuit Comments (250 characters), so it is not cut mid-word
                note=MR_NOTE if s["name"] == "Machine RM" else s["controls"])
            ROOM_CKTS[num].append((panel, PANELS[panel]["circuits"][-1], va * len(grp)))
for s in LT["stairs"]:
    loads = [(p["level"], p["x"], p["y"], p["z_off"], luminaire_va("G")) for p in s["points"]]
    grps = em_groups(loads)
    for k, g in enumerate(grps):
        em_ckt(f"Stair {s['number']} lighting, all landings" + (f" ({k + 1})" if len(grps) > 1 else ""),
               [loads[j] for j in g],
               [dict(src="stair", stair=s["number"], level=s["points"][j]["level"], i=s["points"][j]["i"]) for j in g],
               "egress lighting, bi-level sensors")
# Retail display track (lighting.json accent): each run is fed through its own permanent current limiter, so a track
# circuit carries the ratings of the limiters on it (NEC 220.43(B) exception), not the heads behind them. The runs go on
# circuits of MAX_LTG_VA or less by limiter rating (one circuit for each store here), each with the heads of its runs
# (a run's heads follow each other in the store's points). design.py adds the same ratings to the store's feeder and
# lighting.py takes them as TRK of NYCECC Equation 4-9 (LTG-01).
for a in LT["accent"]:
    room, runs = a["number"], a.get("runs", [])
    first = [sum(r["heads"] for r in runs[:k]) for k in range(len(runs))]
    assert sum(r["heads"] for r in runs) == len(a.get("points", [])), f"track {room}: heads and runs differ"
    grps = []
    for k, r in enumerate(runs):
        assert r["limiter_w"] >= r["heads"] * luminaire_va(a["type"]) - 1e-6, f"track {room}: limiter below its heads"
        if grps and sum(runs[j]["limiter_w"] for j in grps[-1]) + r["limiter_w"] <= MAX_LTG_VA:
            grps[-1].append(k)
        else:
            grps.append([k])
    for g, ks in enumerate(grps):
        lim = [runs[k]["limiter_w"] for k in ks]
        heads = [i for k in ks for i in range(first[k], first[k] + runs[k]["heads"])]
        assert sum(lim) <= MAX_LTG_VA, f"track {room}: a run's limiter above {MAX_LTG_VA:.0f} VA"
        rating = (f"ratings {' + '.join(f'{w:.0f}' for w in lim)} = {sum(lim):.0f} VA" if len(lim) > 1 else
                  f"rating {lim[0]:.0f} VA")
        ckt(f"RP-{room}", f"Display track lighting {room}" + (f" ({g + 1})" if len(grps) > 1 else "")
            + " (separate control, C405.2.5)", sum(lim), 1, 20, "ltg",
            [dict(src="trk", room=room, i=i) for i in heads],
            note=f"at the current-limiter {rating} (220.43(B) exception; TRK, C405.3.1): {len(heads)} heads x "
                 f"{TYPES[a['type']]['w']} W ({len(heads) * luminaire_va(a['type']):.0f} VA) on {len(ks)} track "
                 f"run{'s' if len(ks) > 1 else ''}, {sum(runs[k]['length_ft'] for k in ks):.0f} ft")
for u in LT["units"]:
    num = u["number"]
    pts = list(range(len(u["points"])))
    stair = set(u.get("stair", []))
    if stair:
        # a unit drawn with its loft story (unit 405): the luminaires that light the loft stair (the loft ones and
        # those of the story below at its foot, lighting.py unit_layout) on a circuit of their own under the dimmers
        # at the top and the foot of the stair (place.py, 210.70(A)(2)(3)), the rest of the unit on its own
        grps = [g for on in (False, True)
                for g in chunk_by_va([i for i in pts if (i in stair) == on], luminaire_va(u["type"]), 700.0)]
    else:
        grps = chunk_by_va(pts, luminaire_va(u["type"]), 700.0)        # 15 A dwelling circuits, two per unit
    if len(grps) < 2 and len(pts) > 1:
        grps = [pts[: len(pts) // 2], pts[len(pts) // 2:]]
    for k, grp in enumerate(grps):
        ckt(f"U-{num}", f"Lighting {k + 1}" + (" (loft and stair)" if grp[0] in stair else ""),
            luminaire_va(u["type"]) * len(grp), 1, 15, "ltg", [dict(src="unit_ltg", unit=num, i=i) for i in grp],
            prot="AFCI", volts=120)
ext_panel = "LP-H"
EXIT_SIGNS = LT.get("exit_signs", [])
for it in LT["exterior"]["items"]:
    va = it["count"] * luminaire_va(it["type"])
    if not it["area"].startswith("Building entrances"):
        ckt(ext_panel, f"Exterior: {it['area']}", va, 1, 20, "ltg", [], note="astronomical time switch + photocell")
        continue
    # entrance sconces on LP-EM, one at each exterior exit door, in the order place.py keys them (ext:ent:<i>)
    doors = set(it["doors"])
    assert all(s["mark"] in doors for s in it["sconces"]), "type K sconce at a door that is not an exterior exit"
    loads = [(s["level"], s["x"], s["y"], ENT_OFF, luminaire_va(it["type"])) for s in it["sconces"]]
    grps = em_groups(loads)
    ent_name = f"Exterior: entrances and exit landings ({len(doors)} doors)"    # fits the schedule column (LTG-01
    for k, g in enumerate(grps):                                                # keeps the full area text)
        em_ckt(ent_name + (f" ({k + 1})" if len(grps) > 1 else ""), [loads[j] for j in g],
               [dict(src="ent", i=j) for j in g],
               "astronomical time switch + photocell; exit landings, BC 1008.3.2 item 5")
# exit signs on LP-EM: one circuit per level, from the signs place.py models (lighting.json exit_signs)
by_lvl = defaultdict(list)
for k, e in enumerate(EXIT_SIGNS):
    by_lvl[e["level"]].append(k)
for lvl, ks in sorted(by_lvl.items()):
    loads = [(lvl, EXIT_SIGNS[k]["x"], EXIT_SIGNS[k]["y"], EXIT_OFF, luminaire_va("X")) for k in ks]
    em_ckt(f"Exit signs {lvl}", loads, [dict(src="exit", i=k) for k in ks], f"{len(ks)} edge-lit LED signs")


def balance_em(cs):
    """Order the LP-EM circuits for even phase loads. Revit (b4_circuits.py) gives the circuits slots 1, 2, 3, ... in
    this order, so circuit k lands on phase "ABC"[(k // 2) % 3]. The largest circuit goes first to the lightest phase
    that still has a slot. Spec 26 24 16 3.3: phases within 10 % of their average; no phase above its third of the
    ELI-1 rating."""
    pat = ["ABC"[(k // 2) % 3] for k in range(len(cs))]
    load, by = {p: 0.0 for p in "ABC"}, {p: [] for p in "ABC"}
    for c in sorted(cs, key=lambda c: -c["va"]):
        p = min((q for q in "ABC" if len(by[q]) < pat.count(q)), key=lambda q: load[q])
        by[p].append(c)
        load[p] += c["va"]
    avg = sum(load.values()) / 3
    assert max(load.values()) <= D.ELI_KVA * 1000 / 3, f"LP-EM phase above its third of ELI-1: {load}"
    assert max(abs(v - avg) for v in load.values()) <= 0.10 * avg, f"LP-EM phases not within 10 %: {load}"
    return [by[p].pop(0) for p in pat], load


PANELS["LP-EM"]["circuits"], _em_load = balance_em(PANELS["LP-EM"]["circuits"])
PANELS["LP-EM"]["phase_va"] = {p: round(v) for p, v in _em_load.items()}

# ------------------------------------------------------------------------------------------------
# Receptacles and equipment from the modeled devices
# ------------------------------------------------------------------------------------------------
by = defaultdict(list)
for i, d in enumerate(dev):
    if d.get("ckt"):
        continue          # joins a scheduled branch circuit of its panel (unit bathroom GFCI: unit panels below)
    # in a dwelling unit a floor box is a general-purpose receptacle (the loft of unit 405, at its guard: 210.52(A)(3))
    # and joins the room's receptacle circuits; a room's devices on another story (that loft, L5) get circuits of their
    # own. Elsewhere a room's equipment on another level stays in the room's group (the kitchen equipment on the roof,
    # design.KITCHEN_ROOF), so its circuits keep their order on the panel (K8 to K13 on KP-101).
    kind = "DUP" if d["kind"] == "FBOX" and d["circuit"].startswith("U-") else d["kind"]
    lvl = d["level"] if d["room"] in D.LOFTS or d["room"] not in D.ROOMS else D.ROOMS[d["room"]]["level"]
    by[(d["circuit"], d["room"], kind, lvl)].append(i)
for (panel, room, kind, lvl), idx in sorted(by.items()):
    if panel in ("HDP",) or kind in ("PANEL", "DISC"):
        continue
    where = f"{room} loft" if room in D.LOFTS and lvl != D.ROOMS[room]["level"] else room
    if kind in ("DUP", "CDUP", "GFCI"):
        label = {"DUP": "Receptacles", "CDUP": "Controlled receptacles (C405.13)", "GFCI": "GFCI receptacles"}[kind]
        prot = "AFCI" if panel.startswith("U-") else ("GFCI" if kind == "GFCI" else "")
        for k, grp in enumerate([idx[j:j + MAX_REC] for j in range(0, len(idx), MAX_REC)]):
            # the GFCI receptacles give their own GFCI: the breaker is an AFCI in a unit, plain elsewhere
            ckt(panel, f"{label} {where}" + (f" ({k + 1})" if len(idx) > MAX_REC else ""), 180 * len(grp), 1, 20,
                "rec", [dict(src="dev", i=i) for i in grp], prot=prot, bkr="AFCI" if prot == "AFCI" else "")
    elif kind == "FBOX":
        for k, grp in enumerate([idx[j:j + 2] for j in range(0, len(idx), 2)]):
            ckt(panel, f"Floor boxes {room} ({k + 1})", 360 * len(grp), 1, 20, "rec", [dict(src="dev", i=i) for i in grp])
    elif kind in ("EVSE", "EVCAP"):
        for i in idx:
            d = dev[i]
            sp = d["note"].split("space ")[-1]
            ckt(panel, ("EVSE " if kind == "EVSE" else "EV-capable space ") + sp, D.EVSE_VA, 2, 40, "ev",
                [dict(src="dev", i=i)], note="Level 2, 625.40 individual branch circuit" if kind == "EVSE"
                else "capacity, raceway and box only (LL55/2024)")
    elif kind == "MOTOR":
        for i in idx:
            d = dev[i]
            if "exhaust fan" in d["note"]:
                ckt(panel, d["note"].split(",")[0], 16.7 * 208 * math.sqrt(3), 3, 30, "motor", [dict(src="dev", i=i)],
                    note="5 hp, 16.7 A (T430.250)")
            elif "booster" in d["note"]:
                ckt(panel, "Domestic water booster pump set (duplex, 7.5 hp each)", 24.2 * 208 * math.sqrt(3), 3, 60,
                    "motor", [dict(src="dev", i=i)], note="one pump running; control panel")
            elif "sump" in d["note"]:
                # Class A GFCI for the sump pumps, NEC 2020 422.5(A)(6) (as the dishwasher K5 below), at the breaker
                # that feeds their control panel (breaker type CL A GFCI from the note); the name short enough to
                # print in full in the panel schedule's description column (sheetset.py layout check)
                ckt(panel, "Sump / ejector pumps (duplex, 2 hp each)",
                    7.5 * 208 * math.sqrt(3), 3, 20, "motor", [dict(src="dev", i=i)], prot="GFCI",
                    note=GFCI_422.format(item="(6)", poles=3, where="control panel"))
    elif kind == "JBOX" and panel == "KP-101":
        for i in idx:
            d = dev[i]
            tag = d["note"].split()[0]
            k = next((k for k in D.KITCHEN if k[0] == tag), None)
            if k:
                # the poles come from design.py as they are, so the panel schedule, the E-601 note and CALC-01 agree
                assert k[3] in (2, 3), f"{k[0]} is a 208 V load: 2 or 3 poles"
                if k[0] in D.HOOD_LINE:
                    # the cook line under the hood (E-202 note): a shunt-trip breaker, which the hood control panel
                    # trips when the hood's fire-extinguishing system discharges, reset by hand (NYC FC 904.3.8.3, BC
                    # 904.12.2); breaker type ST, printed after the load name
                    ckt(panel, f"{k[0]} {k[1]}", k[2], k[3], k[4], "kitchen", [dict(src="dev", i=i)],
                        prot="shunt trip", volts=208,
                        note="shunt-trip breaker, 120 V coil from the HCP, tripped on hood fire-extinguishing system "
                             "discharge (FC 904.3.8.3), manual reset; fed through its appliance contactor (MC 506.5.6)")
                    continue
                if "dishwasher" in k[1].lower():
                    # Class A GFCI: NEC 2020 422.5(A)(7), not amended by NYC, takes in every dishwasher rated 150 V or
                    # less to ground and 60 A or less, single- or 3-phase (208Y/120 V: 120 V to ground), at the
                    # branch-circuit breaker or a device in the supply circuit (422.5(B)(1), (2)) or factory installed
                    # in the machine (422.5(B)(5)); the breaker no larger than the unit's marking (design.py); breaker
                    # type CL A GFCI from the note
                    ckt(panel, f"{k[0]} {k[1]}", k[2], k[3], k[4], "kitchen", [dict(src="dev", i=i)],
                        prot="GFCI", volts=208, note=GFCI_422.format(item="(7)", poles=k[3], where="unit"))
                    continue
                ckt(panel, f"{k[0]} {k[1]}", k[2], k[3], k[4], "kitchen", [dict(src="dev", i=i)], volts=208)
                continue
            k = next(k for k in D.KITCHEN_OTHER if k[0] == tag)
            poles = k[3]
            # cord-and-plug in the kitchen: 210.8(B)(2), a GFCI breaker, as their receptacles behind the ice machine
            # and the reach-ins are not readily accessible (210.8)
            cord = k[0] in ("K12", "K13")
            # on the roof (design.KITCHEN_ROOF), each with its lockable disconnect within sight (E-202 note)
            roof = " (roof), with disconnect" if k[0] in D.KITCHEN_ROOF else ""
            assert bool(roof) == (d["level"] == D.KITCHEN_ROOF_LEVEL), f"{k[0]}: not where devices.py puts it"
            ckt(panel, f"{k[0]} {k[1]}{roof}", k[2], poles, k[4],
                "motor" if "hp" in k[1] or "unit" in k[1] else "other",
                [dict(src="dev", i=i)], prot="GFCI" if cord else "",
                note=(k[5] + "; " if k[5] else "") + ("GFCI, 210.8(B)(2)" if cord else ""),
                volts=120 if poles == 1 else 208)
    elif kind == "JBOX":
        for i in idx:
            d = dev[i]
            if panel.startswith("U-"):
                continue      # unit ERV joins the unit's "Smoke/CO alarms, ERV" circuit below
            ckt(panel, d["note"].split(" heat")[0] + " ERV", 240, 1, 15, "hvac", [dict(src="dev", i=i)])

# ------------------------------------------------------------------------------------------------
# Unit panels: the remaining branch circuits from the 220.82 circuit list (design.py)
# ------------------------------------------------------------------------------------------------
detailed_units = {u["number"] for u in LT["units"]}
# the HRU connections of the HVAC model by unit; a device that names its circuit (ckt) joins that circuit instead
erv_dev = {d["note"].split()[0].replace("HRU", "")[:3]: i for i, d in enumerate(dev)
           if d["kind"] == "JBOX" and d["circuit"].startswith("U-") and not d.get("ckt")}
# units drawn with their appliance and equipment outlets (devices.py UNIT_APPL; unit 405 on E-204.2)
D_UNIT_APPL = {d["room"] for d in dev if d["circuit"].startswith("U-") and d.get("ckt")
               and d["ckt"] != "Bathroom receptacles"}
# the loft drawn (lofts.DRAWN: 405): its luminaire count and its receptacles, the pattern for the loft stories of the
# detailed floor that are not drawn
import lofts as LOFTS  # noqa: E402
REF_LOFT = LOFTS.DRAWN[0] if LOFTS.DRAWN else None
REF_LOFT_LTG = sum(len(u.get("stair", [])) for u in LT["units"] if u["number"] == REF_LOFT)     # loft and stair
REF_LOFT_REC = [i for i, d in enumerate(dev) if d["room"] == REF_LOFT and d["kind"] in ("DUP", "FBOX")
                and d["level"] != D.ROOMS[REF_LOFT]["level"]] if REF_LOFT else []
for u in D.UNITS:
    p = u["panel"]
    for c in D.unit_branch_circuits(u):
        if u["number"] in detailed_units and (c["desc"].startswith("Lighting") or c["desc"].startswith("Receptacles")):
            continue          # modeled luminaires and receptacles carry these circuits on the detailed floor
        # modeled devices on this scheduled circuit: the bathroom GFCI of the detailed units (devices.py BATH_REC) and
        # the appliance and equipment outlets of unit 405 (devices.py UNIT_APPL)
        elems = [dict(src="dev", i=i) for i, d in enumerate(dev) if d["circuit"] == p and d.get("ckt") == c["desc"]]
        if c["desc"].startswith("Smoke/CO") and u["number"] in erv_dev:
            elems = [dict(src="dev", i=erv_dev[u["number"]])]
        kind = ("ltg" if c["desc"].startswith("Lighting") else "rec" if "ecept" in c["desc"] or "SA" in c["desc"]
                or "Laundry" in c["desc"] else "hvac" if "Heat pump" in c["desc"] or "ERV" in c["desc"] else "appl")
        ckt(p, c["desc"], c["va"], c["poles"], c["a"], kind, elems, prot=c.get("prot", ""), note=c.get("note", ""),
            bkr=c.get("bkr"))
    # a unit of the detailed floor whose loft story is not drawn (406): the loft is laid out as the drawn one (405,
    # E-104 and E-204 notes), so its panel gets the same loft circuits, without modeled outlets: the loft and stair
    # luminaires on a lighting circuit of their own (the loft ones and one at the foot of the stair, as 405's) and the
    # loft receptacles on AFCI circuits of their own
    if u["number"] in detailed_units and u["number"] in D.LOFTS and u["number"] not in LOFTS.DRAWN:
        n_l = sum(1 for c in PANELS[p]["circuits"] if c["desc"].startswith("Lighting"))
        ckt(p, f"Lighting {n_l + 1} (loft and stair)", REF_LOFT_LTG * luminaire_va("L"), 1, 15, "ltg", [],
            prot="AFCI", volts=120, note=f"loft story and stair, as unit {REF_LOFT}")
        grps = [REF_LOFT_REC[j:j + MAX_REC] for j in range(0, len(REF_LOFT_REC), MAX_REC)]
        for k, grp in enumerate(grps):
            ckt(p, f"Receptacles {u['number']} loft" + (f" ({k + 1})" if len(grps) > 1 else ""), 180 * len(grp), 1, 20,
                "rec", [], prot="AFCI", note=f"loft story, as unit {REF_LOFT}")
    # a unit with modeled receptacles has its bathroom GFCI on the bathroom circuit (210.11(C)(3))
    if any(d["circuit"] == p and d["kind"] == "DUP" for d in dev):
        bath = [c for c in PANELS[p]["circuits"] if c["desc"] == "Bathroom receptacles"]
        assert len(bath) == 1 and bath[0]["elems"], f"{p}: no modeled bathroom receptacle"
    # a unit drawn with its appliances (E-204.2): every circuit has its outlet or connection, but for the roof heat pump
    # (a note on E-204 gives its place), and every device names a circuit of the panel
    if u["number"] in D_UNIT_APPL:
        bare = [c["desc"] for c in PANELS[p]["circuits"] if not c["elems"] and not c["desc"].endswith("(roof)")]
        assert not bare, f"{p}: no outlet or connection for {bare}"
        names = {c["desc"] for c in PANELS[p]["circuits"]}
        assert all(d["ckt"] in names for d in dev if d["circuit"] == p and d.get("ckt")), f"{p}: device on no circuit"

# ------------------------------------------------------------------------------------------------
# Tenant panels: HVAC, sign, controls, show windows, and receptacles of the tenants drawn by reference
# ------------------------------------------------------------------------------------------------
def joined(panel, desc):
    """The modeled devices that name this circuit of the panel (devices.json ckt)."""
    return [dict(src="dev", i=i) for i, d in enumerate(dev) if d["circuit"] == panel and d.get("ckt") == desc]


for t in D.TENANT:
    p = t["panel"]
    va = t["hvac_va"]
    fla = va / (208 * math.sqrt(3))
    mocp = nec.std_ocpd_at_least(fla * 1.25 * 1.4)
    ckt(p, f"VRF heat pump {t['tons']:.1f} ton (roof)", va, 3, mocp, "hvac", note=f"MCA {fla * 1.25:.1f} A (assumed)")
    # every tenant space, the offices too (design.py SIGN_VA): the outlets at its entrances on a 20 A circuit that
    # supplies no other load (600.5(A))
    ckt(p, "Sign outlet (600.5(A))", D.SIGN_VA, 1, 20, "other", joined(p, "Sign outlet (600.5(A))"),
        note="outlet at each entrance; continuous (600.5(C))")
    ckt(p, "Lighting controls, EMS, fire/smoke dampers", D.CONTROLS_VA, 1, 20, "other")
    have = sum(1 for c in PANELS[p]["circuits"] if c["kind"] == "rec")
    if have == 0:
        # receptacles of the floors drawn by reference (offices 301 and 501 are laid out as office 401, E-203).
        # Each circuit names its room (408.4(A)). In offices the first half of the circuits, which are the full ones,
        # are automatically controlled and marked, as on OP-401: at least 50 % of the receptacles (NYCECC C405.13).
        n = t["receptacles"]
        room = "/".join(t["rooms"])
        nk = math.ceil(n / MAX_REC)
        nc = math.ceil(nk / 2) if t["use"] == "office" else 0
        for k in range(nk):
            m = min(MAX_REC, n - k * MAX_REC)
            desc = (f"Controlled receptacles (C405.13) {room} ({k + 1})" if k < nc
                    else f"Receptacles {room}" + (f" ({k - nc + 1})" if nk - nc > 1 else ""))
            ckt(p, desc, 180 * m, 1, 20, "rec")
        assert 2 * sum(min(MAX_REC, n - k * MAX_REC) for k in range(nc)) >= n or t["use"] != "office", p
        if t["use"] == "office":
            ckt(p, "Copier / break room appliances", 1500, 1, 20, "rec")
    if t["show_window_outlets"]:
        # 210.62: the show-window receptacle outlets of a store (design.py), at 180 VA each on this circuit
        # (220.14(G)(1)); the feeder takes the show window at 200 VA per foot (220.43(A))
        n, desc = t["show_window_outlets"], "Show-window receptacles (210.62)"
        ckt(p, desc, 180 * n, 1, 20, "rec", joined(p, desc),
            note=f"{n} within 18 in of the top of the show window ({t['show_window_ft']:.2f} ft of storefront)")
# the kitchen hood control panel (design.HOOD_CP; devices.py places it beside the hood): its own KP-101 circuit, after
# the tenant circuits so the slots of the others stay (b4_circuits.py numbers the slots in this order), not
# shunt-tripped, as it runs exhaust fan K10 through a discharge; continuous (the hood lights), counted with the sign
# and controls circuits in CALC-01 (design.tenant_record misc)
_hcp = f"{D.HOOD_CP[0]} {D.HOOD_CP[1]}"
assert len(joined("KP-101", _hcp)) == 1, "one placed hood control panel in kitchen 102 (devices.py)"
ckt("KP-101", _hcp, D.HOOD_CP[2], D.HOOD_CP[3], D.HOOD_CP[4], "other", joined("KP-101", _hcp),
    note="hood lights and K10/K11 starters' controls, shunt output to the K1-K4 breakers; not shunt-tripped; "
         "continuous")
# the service receptacle of the kitchen equipment on the roof (design.KITCHEN_ROOF_REC; devices.py places it within
# 25 ft of K8, K10 and K11, NEC 210.63(A)): its own KP-101 circuit, after the hood control panel's so the slots of the
# others stay, so it is on no equipment's load side; the receptacle is the GFCI (210.8(B)(3)), no breaker type; 180 VA
# (220.14(I)), one of the laid-out yokes CALC-01 counts (design.laid_out_yokes)
_rr = D.KITCHEN_ROOF_REC
assert len(joined("KP-101", _rr[0])) == 1, "one placed kitchen roof service receptacle (devices.py)"
ckt("KP-101", _rr[0], _rr[1], _rr[2], _rr[3], "rec", joined("KP-101", _rr[0]), prot="GFCI", bkr="",
    note="WR GFCI receptacle, extra-duty in-use cover (406.9(B)(1)), within 25 ft of K8, K10, K11; not on a "
         "disconnect's load side (210.63(A))")

# ------------------------------------------------------------------------------------------------
# House panels: remaining house loads
# ------------------------------------------------------------------------------------------------
H = {h["tag"]: h for h in D.HOUSE_ROWS}
# 3,000 VA continuous on two circuits: 1,500 VA x 1.25 = 15.6 A each on 20 A (210.19(A)(1), 210.20(A))
ckt("LP-H", "Telecom room: equipment racks, BDA head end", 1500, 1, 20, "other", note="continuous")
ckt("LP-H", "Access control and intercom power supplies", 1500, 1, 20, "other", note="continuous")
for e, room in (("1", "P02"), ("2", "P03")):
    ckt("LP-H", f"Elevator {e} car lights, fan and car-top receptacle", D.ELEV_CAR_VA, 1, 20, "other",
        note=f"620.22(A); lockable disconnect in machine room {room} (620.53); GFCI receptacle device, "
             "lighting not on its load side (620.6)")
    # the machine-room luminaires are on their own LP-H lighting circuit (Lighting Pxx Machine RM)
    ckt("LP-H", f"Elevator {e} machine room {room} GFCI receptacle", D.ELEV_MR_REC_VA, 1, 20, "other",
        note="620.23(A): separate from the machine-room lighting, no other loads; 620.23(C); GFCI 620.6")
    ckt("LP-H", f"Elevator {e} pit lighting and receptacle", D.ELEV_PIT_VA, 1, 20, "other",
        note="620.24(A); GFCI receptacle, light switch at the pit ladder (620.24(B))")
ckt("LP-H", "Elevator machine room ductless cooling MR-1", D.MR_VA_EACH, 2, 20, "hvac")
ckt("LP-H", "Elevator machine room ductless cooling MR-2", D.MR_VA_EACH, 2, 20, "hvac")
garage_rec = sum(c["va"] for c in PANELS["LP-H"]["circuits"] if c["kind"] == "rec")
rest = H["HR"]["va"] - garage_rec
for k in range(math.ceil(rest / 1080)):
    ckt("LP-H", f"House receptacles: corridors and roof service ({k + 1})", min(1080, rest - k * 1080), 1, 20, "rec")
# the roof bandstand: GFCI receptacles at the stage, reset where they trip (no breaker type); the 2-pole 30 A 208 V
# event power on a 2-pole GFCI breaker (breaker type GFCI)
for k in range(2):
    ckt("LP-H", f"Roof bandstand receptacles ({k + 1})", 540, 1, 20, "rec", prot="GFCI", bkr="",
        note="210.8(B)(3): GFCI receptacles, weather-resistant, in-use covers (406.9(B))")
ckt("LP-H", "Roof bandstand event power", 3600, 2, 30, "rec", prot="GFCI",
    note="2-pole GFCI breaker, 210.8(B)(3); in-use cover (406.9(B))")
ckt("MP-H", "Corridor make-up air ERV (roof)", 3000, 3, 15, "hvac")
for k in range(6):
    ckt("MP-H", f"Unit heater UH-{k + 1}, 3 kW (stairs, vestibules)", 3000, 2, 20, "hvac", note="220.51")
ch = H["CH"]["va"]
for k in range(2):
    va = ch / 2
    fla = va / (208 * math.sqrt(3))
    ckt("RP-H", f"Common-area VRF heat pump HP-C{k + 1}, 6 ton", va, 3, nec.std_ocpd_at_least(fla * 1.25 * 1.4), "hvac",
        note=f"MCA {fla * 1.25:.1f} A (assumed)")
ckt("RP-H", "Roof service receptacles (GFCI, 210.63)", 360, 1, 20, "rec", prot="GFCI", bkr="")   # GFCI receptacles
ckt("MP-H", "Spare", 0, 3, 20, "spare")

# ------------------------------------------------------------------------------------------------
# summary and write
# ------------------------------------------------------------------------------------------------
for p in PANELS.values():
    p["connected_va"] = round(sum(c["va"] for c in p["circuits"]))
    p["n_circuits"] = len(p["circuits"])
OUT = dict(panels=list(PANELS.values()), pf_led=PF_LED)
if __name__ == "__main__":
    json.dump(OUT, open(os.path.join(ROOT, "data", "panels.json"), "w"), indent=1)
    for p in PANELS.values():
        print(f"{p['name']:7s} {p['family']:12s} {p['n_circuits']:3d} ckts {p['connected_va'] / 1000:7.1f} kVA "
              f"mains {p['mains_a']} A from {p['fed_from']}")
