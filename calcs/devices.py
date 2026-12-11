"""Fire alarm devices (E-301) and power devices / equipment connections (E-2xx) for the detailed areas.

Fire alarm basis (2022 NYC Building Code, read December 2026):
  * 907.2.9 Group R-2 (21 units, units three or more stories above exit discharge): a fire alarm system
    WITHOUT alarm notification appliances, reporting to a central station; smoke detectors in each
    mechanical, electrical, transformer, telephone or similar room, in elevator machine rooms and elevator
    lobbies, and in air distribution systems per Mechanical Code 606. 907.2 exception 2: no manual fire
    alarm box in R-2 unless the Fire Department asks for one (not in a public area if provided).
  * 907.2.2 Group B (offices): occupant load well under 500 and under 100 above/below exit discharge,
    so no B-triggered system. 907.2.7 Group M (retail): fire areas under 12,000 ft2, not above the third
    story: none. 907.2.1 Group A-2 (restaurant): occupant load under 300: none.
  * 907.2.11 smoke alarms in every dwelling unit (sleeping areas, each story), hardwired with battery
    backup, interconnected; 908.7 carbon monoxide alarms (combination smoke/CO units used).
  * Sprinkler waterflow and valve supervisory switches report to the FACP (903.4); one exterior
    waterflow alarm device at the Fire Department connection (903.4.2).
  * Elevator recall (ASME A17.1 2.27.3.2) from the lobby and machine-room detectors; heat detectors in
    the hydraulic elevator machine rooms only where sprinklered (shunt trip not used for hydraulic).
Run: python3 calcs/devices.py -> data/devices.json
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402

ROOT = D.ROOT
ARCH = D.ARCH
ROOMS = D.ROOMS
HVAC = json.load(open(os.path.join(ROOT, "data", "export_HVAC.json")))

LEVEL_OF_Z = sorted(((l["elev"], l["name"]) for l in ARCH["levels"]
                     if l["name"] in ("Parking", "L1 - Block 37", "L2", "L3", "L4", "L5")))


def level_for_z(z):
    best = LEVEL_OF_Z[0][1]
    for e, n in LEVEL_OF_Z:
        if z >= e - 0.5:
            best = n
    return best


def centroid(num):
    return round(ROOMS[num]["pt"][0], 2), round(ROOMS[num]["pt"][1], 2)


FA = []


def fa(kind, level, x, y, note, z=None):
    FA.append(dict(kind=kind, level=level, x=round(x, 2), y=round(y, 2), note=note, z=z))


# FACP and annunciator at the residential lobby (FDNY response point), riser to every floor
lx, ly = centroid("106")
fa("FACP", "L1 - Block 37", lx + 6, ly - 12, "fire alarm control panel, central-station reporting (907.2.9)")
fa("ANN", "L1 - Block 37", lx + 6, ly - 16, "remote annunciator at the lobby entrance")
# smoke detectors: equipment rooms, machine rooms, elevator lobbies, riser closets
for num, note in (("P05", "electrical/meter room"), ("P02", "elevator 1 machine room"), ("P03", "elevator 2 machine room"),
                  ("107", "L1 utility room: central inverter"), ("P04", "storage")):
    x, y = centroid(num)
    if num == "P04":
        continue
    fa("SD", ROOMS[num]["level"] if num != "107" else "L1 - Block 37", x, y, f"smoke detector, {note} (907.2.9 item 1/3)")
    if num in ("P02", "P03"):
        fa("HD", "Parking", x + 2.5, y, "heat detector, machine room (sprinklered), ASME A17.1 2.8.3")
for lvl in ("L2", "L3", "L4", "L5"):
    fa("SD", lvl, D.RISER_XY[0], D.RISER_XY[1] + 2, "smoke detector, electrical riser closet (907.2.9 item 1)")
# elevator lobbies: in front of every elevator door, 5 ft out
for s in ARCH["specialty"]:
    if s["family"].startswith("Elevator Door"):
        x, y, z = s["loc"]["pt"]
        rot = s["loc"].get("rot", 0.0)
        dx, dy = -math.sin(rot), math.cos(rot)
        lvl = level_for_z(z)
        fa("SD", lvl, x + 5 * dx, y + 5 * dy, "smoke detector, elevator lobby, recall (907.2.9 item 3)", z=z)
# sprinkler floor control valves in stair S3 at each level: waterflow + tamper
for lvl in ("Parking", "L1 - Block 37", "L2", "L3", "L4", "L5"):
    x, y = ROOMS["S3"]["pt"][0], ROOMS["S3"]["pt"][1]
    fa("WF", lvl, x - 2, y, "waterflow switch, floor control valve (903.4)")
    fa("TS", lvl, x - 2, y + 2, "valve tamper switch (903.4)")
fa("BELL", "L1 - Block 43", 66.0, -30.0, "exterior waterflow alarm at the FDC (903.4.2)")
# duct detectors: HRUs are under 2,000 cfm (500 cfm each); corridor make-up ERV 2,400 cfm on the roof
fa("DD", "R2", 50.0, 14.0, "duct smoke detector, corridor make-up air unit > 2,000 cfm (MC 606.2.1)")
# dwelling units: combination smoke/CO alarms, 120 V with battery, interconnected (not on the FACP)
for u in D.UNITS:
    x, y = ROOMS[u["number"]]["pt"][0], ROOMS[u["number"]]["pt"][1]
    fa("SCO", u["level"], x, y, f"smoke/CO alarm, unit {u['number']} (907.2.11, 908.7)")
    if u["number"] in D.LOFTS:
        fa("SCO", u["level"], x + 4, y + 4, f"smoke/CO alarm at the loft, unit {u['number']} (907.2.11.1 item 3)")

# -----------------------------------------------------------------------------------------------
# Power devices in the detailed areas
# -----------------------------------------------------------------------------------------------
POWER = []


def pw(kind, level, x, y, circuit, note, room=""):
    POWER.append(dict(kind=kind, level=level, x=round(x, 2), y=round(y, 2), circuit=circuit, note=note, room=room))


def perim(num, spacing, offset=1.0):
    import lighting as L
    pts = []
    for loop in L.loops_xy(num)[:1]:
        n = len(loop)
        carry = spacing / 2
        for i in range(n):
            (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % n]
            seg = math.hypot(x1 - x0, y1 - y0)
            if seg < 2.0:
                continue
            ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
            s = carry
            while s <= seg:
                px, py = x0 + ux * s, y0 + uy * s
                for sg in (1, -1):
                    qx, qy = px - uy * offset * sg, py + ux * offset * sg
                    import numpy as np
                    if L.inside(np.array([qx]), np.array([qy]), L.loops_xy(num))[0]:
                        pts.append((qx, qy, math.atan2(uy, ux)))
                        break
                s += spacing
            carry = s - seg
    return pts


# garage: EVSE at the four spaces nearest the EV panel, EV-capable stubs at twelve more
spaces = sorted(ARCH["parking"], key=lambda p: math.hypot(p["loc"]["pt"][0] - D.EVP_XY[0],
                                                          p["loc"]["pt"][1] - D.EVP_XY[1]))
EV = []
for i, sp in enumerate(spaces):
    (x0, y0, _), (x1, y1, _) = sp["bbox"]
    # charger at the head of the space (the short side farthest from the drive aisle is not known: use the
    # end of the stall nearer the building edge, y extreme)
    hx = (x0 + x1) / 2
    hy = y0 + 0.75 if abs(y0) > abs(y1) else y1 - 0.75
    if i < D.N_EVSE:
        kind, note = "EVSE", f"Level 2 EVSE 32 A (40 A 2-pole circuit), space {sp['params']['Mark'][1]}"
    elif i < D.N_EVSE + D.N_EV_CAPABLE:
        kind, note = "EVCAP", f"EV-capable: 40 A circuit capacity, raceway and junction box, space {sp['params']['Mark'][1]}"
    else:
        continue
    EV.append(sp["params"]["Mark"][1])
    pw(kind, "Parking", hx, hy, "EVP", note, "P01")
for i, (x, y, a) in enumerate(perim("P01", 50.0, 1.0)):
    pw("GFCI", "Parking", x, y, "LP-H", "GFCI duplex, garage (210.8(B))", "P01")
pw("MOTOR", "Parking", -108.0, 0.0, "MP-H", "garage exhaust fan EF-1, 5 hp, with disconnect", "P01")
pw("MOTOR", "Parking", 64.0, 38.0, "MP-H", "garage exhaust fan EF-2, 5 hp, with disconnect", "P01")
pw("MOTOR", "Parking", 48.0, -26.0, "MP-H", "domestic water booster pump set, 2 x 7.5 hp, with disconnects", "P01")
pw("MOTOR", "Parking", -60.0, -26.0, "MP-H", "duplex sump/ejector pumps, 2 x 2 hp, with control panel", "P01")
pw("DISC", "Parking", -95.0, 38.5, "HDP", "elevator 1 fused disconnect, shunt-trip not used (hydraulic)", "P02")
pw("DISC", "Parking", -1.0, 31.5, "HDP", "elevator 2 fused disconnect", "P03")

# street level: retail perimeter receptacles every 15 ft, cafe and kitchen
for num in ("105", "108", "109"):
    for x, y, a in perim(num, 15.0, 1.0):
        pw("DUP", ROOMS[num]["level"], x, y, f"RP-{num}", "duplex receptacle", num)
for x, y, a in perim("101", 12.0, 1.0):
    pw("DUP", ROOMS["101"]["level"], x, y, "KP-101", "duplex receptacle, dining", "101")
kx = perim("102", 5.0, 2.0)
for (tag, desc, va, poles, brk), (x, y, a) in zip(D.KITCHEN, kx):
    pw("JBOX", ROOMS["102"]["level"], x, y, "KP-101", f"{tag} {desc}: {va / 1000:.1f} kW, {brk} A {poles}-pole", "102")
for (tag, desc, va, poles, brk, note), (x, y, a) in zip(D.KITCHEN_OTHER, kx[len(D.KITCHEN):]):
    pw("JBOX", ROOMS["102"]["level"], x, y, "KP-101", f"{tag} {desc}: {va / 1000:.1f} kVA, {brk} A {poles}-pole", "102")
for x, y, a in perim("102", 8.0, 1.0)[::2]:
    pw("GFCI", ROOMS["102"]["level"], x, y, "KP-101", "GFCI duplex, kitchen (210.8(B)(2))", "102")

# office 401: perimeter every 12 ft, floor boxes on a 20 ft grid, half controlled (C405.13)
import lighting as L  # noqa: E402
import numpy as np  # noqa: E402
for i, (x, y, a) in enumerate(perim("401", 12.0, 1.0)):
    pw("DUP" if i % 2 else "CDUP", "L4", x, y, "OP-401",
       "duplex receptacle" if i % 2 else "controlled duplex receptacle (C405.13, marked)", "401")
lp = L.loops_xy("401")
for x, y in L.layout(lp, "B", 20.0, 20.0, 8.0):
    pw("FBOX", "L4", x, y, "OP-401", "floor box: 1 standard + 1 controlled duplex, data", "401")

# typical residential floor L4: per-unit receptacles at 12 ft on the walls (210.52(A)), panel, HRU/ERV
for num in ("403", "404", "405", "406", "407", "408", "409", "410"):
    for x, y, a in perim(num, 12.0, 1.0):
        pw("DUP", "L4", x, y, f"U-{num}", "duplex receptacle, AFCI/TR (210.12, 406.12)", num)
    u = next(u for u in D.UNITS if u["number"] == num)
    pw("PANEL", "L4", u["panel_xy"][0], u["panel_xy"][1], f"U-{num}", f"unit panel U-{num}, {u['panel_bus']} A", num)
for e in HVAC["mech_equipment"]:
    if e["level"] == "L4":
        x, y, z = e["loc"]["pt"]
        mark = e["params"]["Mark"][1]
        num = mark.replace("HRU", "")[:3]
        circ = f"U-{num}" if num.startswith("4") and num != "401" else "OP-401"
        pw("JBOX", "L4", x, y, circ, f"{mark} heat-recovery ventilator connection, 120 V 15 A", num)

OUT = dict(fire_alarm=FA, power=POWER, ev_spaces=EV)
if __name__ == "__main__":
    json.dump(OUT, open(os.path.join(ROOT, "data", "devices.json"), "w"), indent=1)
    from collections import Counter
    print("FA", Counter(d["kind"] for d in FA))
    print("power", Counter((d["kind"], d["level"]) for d in POWER))
