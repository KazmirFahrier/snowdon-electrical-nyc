"""Fire alarm devices (E-301 to E-304) and power devices / equipment connections (E-2xx) for the detailed areas.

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
    backup, interconnected; 915 carbon monoxide alarms (combination smoke/CO units used, 915.5.3).
    Photoelectric, listed to UL 217 (8th edition or later, required within 20 ft of a cooking appliance,
    907.2.11.6) and UL 2034 (915.5.3); not less than 6 ft from a cooking appliance (907.2.11.3 item 3), and here
    10 ft, out of the area of exclusion of NFPA 72 29.8.3.4(4), on every story that has a spot for it (alarm_spot).
  * 915.1.2 and 1 RCNY 915-01: the building has a fire alarm system and contains A-2, B and M occupancies, so
    CO detectors with sounder bases, monitored at the FACP, go in the A-2 and M spaces over the enclosed garage
    (915-01(c)(3)), one in every HVAC zone of each (NFPA 720 5.8.5.3.1(2) as 1 RCNY 3616-08 modifies it; 915-01(e)),
    each with an amber visual appliance within 10 ft (915-01(g)); place.py adds the further ones that NFPA 720 6.5
    coverage of each space calls for (1 RCNY 3616-08 6.4.1.1) and rates them all (strobes.py).
  * Sprinkler waterflow and valve supervisory switches report to the FACP (903.4); one exterior
    waterflow alarm device at the Fire Department connection (903.4.2).
  * 904.3.5 and 907.4.4: the fire-extinguishing system of the cafe kitchen hood is monitored by the fire alarm system
    (NYC FC 904.3.5 too): a monitor module on its release switch, a discharge an alarm signal (907.5 item 4).
  * Elevator recall (ASME A17.1 2.27.3.2 as BC Appendix K modifies it) from the elevator lobby detectors, the
    smoke detector of each hydraulic elevator machine room, P02 and P03, and a heat detector in each hoistway pit
    (2.27.3.2.1 (a), (b), (c)), and from the sprinkler waterflow (2.27.3.2.2), through addressable relays within 3 ft of
    each controller (2.27.3.2.7; NFPA 72 21.2.4; NFPA 72 21.3.13 as BC Appendix Q modifies it): primary recall,
    alternate recall and the machine room/hoistway visual signal (RM). The machine rooms are not sprinklered (BC
    3005.5: sprinklers are not permitted there), so no heat detector there. Each hoistway holds the combustible fluid
    of a hydraulic elevator, so it has a sidewall sprinkler in its pit, not more than 2 ft above the pit floor (NFPA 13
    2016 8.15.5.1 and 8.15.5.2, which BC Appendix Q leaves as written), hence its pit recall detector (PIT_HD below).
    No shunt trip: BC 3005.5 calls for one "where required", and ASME A17.1 2.8.3.3.2 as Appendix K modifies it
    requires it only where water from the sprinklers could cause unsafe elevator operation; with the pit sprinkler not
    more than 24 in above the pit floor, the elevator equipment and wiring less than 48 in above the pit floor are
    weatherproof and rated for wet locations (2.8.3.3.4), and the top of the hoistway has no sprinkler (NFPA 13 omits it
    for a passenger elevator in a noncombustible hoistway, the concrete cores here, whose car enclosure meets ASME
    A17.1; the sprinkler design confirms it). A landing open to the outdoors (the roof landings on the green roof) gets
    a weatherproof heat detector instead of a lobby smoke detector (A17.1 2.27.3.2.1 as modified by BC Appendix K;
    NFPA 72 21.3.9).
  * The FACP, its NAC power supply (NPS) and the annunciator (ANN) on the east wall of residential lobby 106, the main
    building entrance: the annunciator by the entrance for responding Fire Department personnel (BC 907.6.3.1), a
    smoke detector on the wall above the FACP and NPS, the lobby not being continuously occupied (BC 907.4.1). The
    FACP is semi-flush, so it projects less than 4 in into the lobby (BC 1003.3.3).
Run: python3 calcs/devices.py -> data/devices.json
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402

ROOT = D.ROOT
ARCH = D.ARCH
ROOMS = D.ROOMS
HVAC = json.load(open(os.path.join(ROOT, "data", "export_HVAC.json")))

LEVEL_ABOVE = {"L2": "L3", "L4": "L5"}          # loft story of the two-story units
COOKTOPS = [s for s in ARCH["specialty"] if s["family"].startswith("Cook Top")]


def centroid(num):
    return round(ROOMS[num]["pt"][0], 2), round(ROOMS[num]["pt"][1], 2)


FA = []


def fa(kind, level, x, y, note, z=None, **kw):
    """A fire alarm device. kw: wall=1, cl_in (height of its center above the floor, in) and room (its room number) for
    a wall device that place.py puts on a wall of its room (the CO detectors and their visual appliances: the middle
    of an HVAC zone, x, y, may fall outside a notched zone's room); keep (dict within, avoid) for a
    dwelling unit alarm, the outline it stays inside and the areas it keeps out of when place.py moves it off a joist
    line (alarm_spot); rot for a device on a wall, its front toward (-sin rot, cos rot) (a ceiling kind with a rot goes
    on the wall: place.py); recess (ft) for a semi-flush device, the depth of its body in the wall (the FACP); floor
    and off (ft) for a device whose floor is not the level's (the hoistway pits): that floor's elevation and its height
    over it; elev (1 or 2) for an elevator recall device or relay, designated=1 for the lobby detector at its elevator's
    designated level, pit (E1 or E2) for a hoistway pit detector (sheetset.py writes the E-304 matrix from them)."""
    FA.append(dict(kind=kind, level=level, x=round(x, 2), y=round(y, 2), note=note, z=z, **kw))


import walls as WL  # noqa: E402  wall bands of the linked plans
from annotate import FA_BOX, FA_SHAPE  # noqa: E402  plan symbols of the fire alarm devices (b2_families.py)
WALL_GAP = 0.02         # ft: the back of a wall-mounted fire alarm device off the face of its wall (on_wall)


def on_wall(level, x, y, rot, kind, reach=8.0, step=0.005):
    """(x, y) of a fire alarm device of `kind` hung on the wall behind the point (x, y) of its room, turned by rot
    (family +Y, its front, into the room; rot pi/2 faces -x, -pi/2 +x, pi -y): moved straight back from (x, y) until its
    plan symbol (annotate.FA_BOX) meets a wall band of the level's plan (walls.in_wall), then WALL_GAP off it. place.py
    mounts it there (its rot branch: wall=1) and checks it is backed by the wall, out of the wall and of the door leaves
    and swings."""
    rect = FA_BOX[FA_SHAPE.get(kind, "round")]
    nx, ny = -math.sin(rot), math.cos(rot)
    assert not WL.in_wall(level, x, y, rot, rect, tol=0.0), f"{kind} at ({x}, {y}) on {level}: starts in a wall"
    for i in range(1, int(reach / step) + 1):
        px, py = x - i * step * nx, y - i * step * ny
        if WL.in_wall(level, px, py, rot, rect, tol=0.0):
            px, py = px + (step + WALL_GAP) * nx, py + (step + WALL_GAP) * ny
            assert WL.backed(level, px, py, rot, rect), f"{kind} at ({px:.2f}, {py:.2f}) on {level}: no wall behind it"
            return px, py
    raise AssertionError(f"{kind} from ({x}, {y}) on {level}: no wall within {reach} ft behind it")


# The FACP, its NAC power supply (NPS) and the annunciator (ANN) on the inside face of the east party wall of residential
# lobby 106 (the stretch from y -26.5 to -13.7 has no door and no other device), facing the lobby (rot pi/2: family +Y
# to -x). The lobby is the main building entrance: the annunciator, the zoning indicator panel, is the nearest of them
# to its entrance doors (106B, 106C) for responding Fire Department personnel (BC 907.6.3.1), its centerline 60 in above
# the floor (place.py FA_OFF, E-701.2); the FACP and the NPS north of it. The lobby is not continuously occupied, so a
# smoke detector at the FACP and the NPS (BC 907.4.1: at each fire alarm control unit, notification appliance circuit
# power extender and supervising station transmitting equipment, the FACP's communicator). The lobby is an atrium, its
# ceiling far more than 15 ft over its floor (the detector put on the ceiling went to the L4 deck, about 35 ft up), so
# the detector hangs on the wall above the FACP and the NPS, between them along the wall, in the middle of the gap
# between their bodies (3.6 ft; the detector 0.5 ft across, room for its plan label to read as its own, not as
# theirs: annotate.py FA_MARGIN), FA_OFF["SD"] (9 ft) above
# the floor to its bottom (place.py), within 60 in of their tops (5 ft): where the ceiling is over 15 ft, the NFPA 72
# annex puts it on the wall above the unit, within 6 ft of its top (A.10.15 of the 2010 edition; 60 in in the 2025
# edition), close to what it protects. The NPS carries NACs 5 and 6 (sheetset.py nac_table: the FACP has four NACs).
# The FACP (a typical listed panel: Fire-Lite ES-200X, DF-60957:D, backbox 5.25 in deep, door 0.72 in) on the wall
# would stand 6 in out from it, into the walking surface of the lobby along the wall between 27 and 80 in above the floor,
# where nothing may project more than 4 in (NYC BC 1003.3.3). It is semi-flush in its trim ring (TR-CE), its backbox
# FACP_RECESS into the wall, a 2-hr party wall: its body stands less than 4 in out from the wall face, as place.py
# checks (FA_PROJ_IN), and the recess in the rated wall is protected as E-001 code note 3 has it for the recessed unit panels
# (listed putty pads or other listed materials and methods, NYC BC 714.3.2 exception 6). The model FACP is moved into
# the wall by the recess ("recess", ft; b3_place.py places it where place.json has it).
LOBBY, LOBBY_LVL, PANEL_ROT = "106", "L1 - Block 37", math.pi / 2
FACP_RECESS = 2.5 / 12.0
lx, ly = centroid(LOBBY)
for _k, _y, _note in (("FACP", -19.85, "fire alarm control panel, dual-path communicator to the central station "
                                      "(907.2.9, 907.6.5), lobby 106 east wall"),
                      ("ANN", -24.6, "annunciator (zoning indicator panel) at the main building entrance, lobby 106 "
                                     "east wall (907.6.3.1)"),
                      ("NPS", -14.4, "NAC power supply of NACs 5 and 6 (retail 108, 109), lobby 106 east wall beside "
                                     "the FACP")):
    _x, _y2 = on_wall(LOBBY_LVL, lx, _y, PANEL_ROT, _k, reach=15.0)
    _r = FACP_RECESS if _k == "FACP" else 0.0
    # into the wall, against its facing (-sin rot, cos rot), by the recess
    fa(_k, LOBBY_LVL, _x + _r * math.sin(PANEL_ROT), _y2 - _r * math.cos(PANEL_ROT), _note, rot=PANEL_ROT, room=LOBBY,
       **({"recess": round(_r, 4)} if _r else {}))
_fp = {f["kind"]: f for f in FA if f.get("room") == LOBBY}
# the middle of the gap between the FACP's and the NPS's bodies along the wall (their half lengths, annotate.FA_BOX)
_lo, _hi = sorted((_fp[k]["y"], FA_BOX[FA_SHAPE[k]][2]) for k in ("FACP", "NPS"))
assert _hi[0] - _hi[1] - (_lo[0] + _lo[1]) >= 3.5, "no room for the 907.4.1 detector between the FACP and the NPS"
fa("SD", LOBBY_LVL, *on_wall(LOBBY_LVL, lx, (_lo[0] + _lo[1] + _hi[0] - _hi[1]) / 2, PANEL_ROT, "SD", reach=15.0),
   "smoke detector, wall above the FACP and NPS, lobby 106 not continuously occupied (907.4.1)", rot=PANEL_ROT,
   room=LOBBY)
# smoke detectors: equipment rooms, machine rooms, elevator lobbies. The two hydraulic elevator machine rooms P02 and
# P03 are not sprinklered (BC 3005.5: sprinklers are not permitted in elevator machine rooms), so no heat detector there
# and no shunt trip of the elevator power (the module docstring); the smoke detector of each is its machine-room recall
# detector (ASME A17.1 2.27.3.2.1(b) as BC Appendix K modifies it), which records its elevator ("elev"). The recall
# relays at each controller (RM) are with the disconnects below.
MACHINE_ROOM = {"P02": 1, "P03": 2}
for num, note in (("P05", "electrical/meter room"), ("P02", "elevator 1 machine room"), ("P03", "elevator 2 machine room"),
                  ("107", "L1 utility room: central inverter"), ("P04", "storage")):
    x, y = centroid(num)
    if num == "P04":
        continue
    fa("SD", ROOMS[num]["level"] if num != "107" else "L1 - Block 37", x, y, f"smoke detector, {note} (907.2.9 item 1/3)"
       + (", its recall detector (ASME A17.1 2.27.3.2.1(b))" if num in MACHINE_ROOM else ""),
       **({"elev": MACHINE_ROOM[num]} if num in MACHINE_ROOM else {}))
# wall lines and widths of the linked architectural model: the hoistway wall at a landing (door_face)
GLAZ = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))


def landing_room(x, y, z):
    """The room at a landing point: its outline takes in (x, y) and its space takes in the landing floor at z (its
    level within 1.5 ft of z, or z + 1 ft inside its height); the room whose level is nearest z. None where no room
    is drawn there."""
    import numpy as np
    import lighting as L
    best = None
    for n, r in ROOMS.items():
        z0 = D.LEVEL_ELEV.get(r["level"], -1e9)
        if not (abs(z0 - z) <= 1.5 or z0 < z + 1.0 < z0 + (r.get("height") or 0.0)):
            continue
        if L.inside(np.array([x]), np.array([y]), L.loops_xy(n))[0] and \
                (best is None or abs(z0 - z) < abs(D.LEVEL_ELEV[ROOMS[best]["level"]] - z)):
            best = n
    return best


def outdoors(num):
    """A room open to the weather: its occupancy in the architectural model is Outdoor Public or Outdoor Private."""
    return bool(num) and str((ROOMS[num]["params"].get("Occupancy") or [None, ""])[1]).startswith("Outdoor")


def door_face(s, dx, dy):
    """How far the landing-side face of an elevator door's wall is from the door point along (dx, dy): the farthest of
    the door's own box and the walls of its level (data/export_glazing.json) that run along the door within 2 ft of
    its point, span it and stand above its head."""
    x, y, z = s["loc"]["pt"]
    (bx0, by0, _), (bx1, by1, _) = s["bbox"]
    face = max((cx - x) * dx + (cy - y) * dy for cx in (bx0, bx1) for cy in (by0, by1))
    for w in GLAZ["walls"]:
        (ax, ay, _), (ex, ey, _) = w["pts"][0], w["pts"][-1]
        ln = math.hypot(ex - ax, ey - ay)
        if w["level"] != s["level"] or w.get("curve") != "Line" or ln < 1.0 or w["bbox"][1][2] < z + 8.0:
            continue
        ux, uy = (ex - ax) / ln, (ey - ay) / ln
        off, t = (ax - x) * dx + (ay - y) * dy, (x - ax) * ux + (y - ay) * uy
        if abs(ux * dx + uy * dy) < 0.05 and abs(off) < 2.0 and 0.0 <= t <= ln:
            face = max(face, off + w["width"] / 2)
    return face


# elevator lobbies: a recall detector at every elevator landing (14 landings), on the landing's own level. In a lobby,
# a smoke detector 5 ft out from the door. A landing that opens onto an outdoor room (the two roof landings, on green
# roof R100: no enclosure, ceiling or roof over them) is open to the weather, below 32 F in winter, where smoke
# detectors are not suitable (NFPA 72 17.7.1.8). There the recall detector is a weatherproof heat detector, the
# "other automatic fire detector in environments not suitable for smoke detectors" of ASME A17.1 2.27.3.2.1 as
# modified by BC Appendix K, and the "other automatic fire detection" of NFPA 72 21.3.9 (2016 edition, as modified
# by BC Appendix Q: 21.3.3). It is on the hoistway wall above the door (FA_OFF in place.py: 9 ft above the level,
# over the 7 ft door), its center 0.3 ft off the wall face, facing the landing (rot: place.py checks the wall behind
# it), and rated 194 F: sun heats the housing well above the outdoor air, and the rating must be at least 20 F above
# the highest expected ambient (NFPA 72 17.6.2.1). The device records its outdoor room ("outdoors"); sheetset.py writes
# the notes from it.
# The designated level of each elevator (ASME A17.1 1.3: the main floor or other floor that best serves the needs of
# emergency personnel for firefighting or rescue, as the authority having jurisdiction approves) is taken as its
# street-level landing, a level of exit discharge: L1 - Block 35 for elevator 1, L1 - Block 37 (lobby 106, the main
# entrance) for elevator 2. The lobby detector of that landing recalls its elevator to the alternate level (2.27.3.2.4);
# every other landing's to the designated level (2.27.3.2.3(a)). Each landing detector records its elevator ("elev")
# and, at the designated level, "designated"; sheetset.py writes the sequence of operation matrix (E-304) from them.
DESIGNATED = {"E1": "L1 - Block 35", "E2": "L1 - Block 37"}
for s in ARCH["specialty"]:
    if s["family"].startswith("Elevator Door"):
        x, y, z = s["loc"]["pt"]
        rot = s["loc"].get("rot", 0.0)
        dx, dy = -math.sin(rot), math.cos(rot)
        # landing side: the side away from the hoistway (rooms E1/E2), not into the car
        hw = min(("E1", "E2"), key=lambda e: math.hypot(ROOMS[e]["pt"][0] - x, ROOMS[e]["pt"][1] - y))
        hx, hy = ROOMS[hw]["pt"][:2]
        if (hx - x) * dx + (hy - y) * dy > 0:
            dx, dy = -dx, -dy
        room = landing_room(x + 5 * dx, y + 5 * dy, z)
        des = DESIGNATED[hw] == s["level"]
        if outdoors(room):
            assert not des, "the designated level opens to the outdoors"
            off = door_face(s, dx, dy) + 0.3
            fa("HD", s["level"], x + off * dx, y + off * dy,
               # within the 120 characters of SNW_DeviceNote (place.py), the code first and the room last
               f"heat detector, weatherproof, 194 F, over the door: recall (ASME A17.1 2.27.3.2.1) at the landing open "
               f"to {ROOMS[room]['name'].lower()} {room}", z=z, rot=math.atan2(-dx, dy), elev=int(hw[1]))
            FA[-1]["outdoors"] = room
        elif des:
            fa("SD", s["level"], x + 5 * dx, y + 5 * dy,
               "smoke detector, elevator lobby at the designated level: alternate-level recall (907.2.9 item 3; ASME "
               "A17.1 2.27.3.2.4)", z=z, elev=int(hw[1]), designated=1)
        else:
            fa("SD", s["level"], x + 5 * dx, y + 5 * dy,
               "smoke detector, elevator lobby, recall (907.2.9 item 3; ASME A17.1 2.27.3.2)", z=z, elev=int(hw[1]))
assert sorted(f["elev"] for f in FA if f.get("designated")) == [1, 2], "a designated level without its lobby detector"
# sprinkler floor control valves in stair S3, one on the floor landing of each level: waterflow + tamper. The floor
# landing is the end of the stair at that level's S3 door, as lighting.py stair_points() finds it: the north end on
# every level but the street level, where the S3 doors (S31A, S31B) are at the south end and on L1 - Block 43
# (el. 0.0 ft), the level of the stair's street floor. The two switches (their monitor modules) hang by the landing's
# east corner, facing into the stair, clear of the door leaf and swing (place.py checks it; the S3 doors are in the end
# wall west of them, or in the west wall on Parking): the waterflow switch on the end wall 3.6 ft from the east side
# wall, east of the door swing, and the tamper switch on the east side wall 3.5 ft from the end wall. So each plan
# label stays in the stair, by its own switch: with both on the end wall 2 ft apart, the waterflow label had no room on
# L2 to L5 (the door swing on one side, the tamper label's text line on the other, annotate.py SAME_GAP) and went out
# of the stair; with the tamper switch nearer the end wall, the stair's room tag on L2 (its point is on the landing,
# and it keeps 2 ft from the switches, annotate.py ROOM_SYM) left its label no room. Their bottoms are 84 in above the
# landing (place.py FA_OFF), the headroom over the walking surface of a means of egress (NYC BC 1003.3.1), and they
# stand 3.6 in off the wall, under the 4 in of 1003.3.3, so the egress width of the landing is kept.
import lighting as L  # noqa: E402
S3_LO = min(p[1] for p in L.loops_xy("S3")[0])
S3_HI = max(p[1] for p in L.loops_xy("S3")[0])
S3_DOOR = {}
for d_ in ARCH["doors"]:
    if re.match(r"^S3\d", L.door_mark(d_)) and L.door_xy(d_) and d_["level"] not in S3_DOOR:
        S3_DOOR[d_["level"]] = L.door_xy(d_)[1]
S3_XHI = max(p[0] for p in L.loops_xy("S3")[0])
for lvl in ("Parking", "L1 - Block 43", "L2", "L3", "L4", "L5"):
    south = abs(S3_DOOR[lvl] - S3_LO) < abs(S3_DOOR[lvl] - S3_HI)
    # the landing's end wall, the way into the stair, and the turn of a switch on that wall (rot 0: +y, pi: -y)
    _end, _in, _rot = (S3_LO, 1.0, 0.0) if south else (S3_HI, -1.0, math.pi)
    fa("WF", lvl, *on_wall(lvl, S3_XHI - 3.6, _end + _in * 1.0, _rot, "WF"),
       "waterflow switch, floor control valve (903.4)", rot=_rot)
    fa("TS", lvl, *on_wall(lvl, S3_XHI - 1.0, _end + _in * 3.5, math.pi / 2, "TS"), "valve tamper switch (903.4)",
       rot=math.pi / 2)
fa("BELL", "L1 - Block 43", 66.0, -30.0, "exterior waterflow alarm at the FDC (903.4.2)")
# Duct smoke detectors (NYC MC 606.2): the HRUs are under 2,000 cfm (500 cfm each); the corridor make-up air ERV moves
# 2,400 cfm, over it on both sides: a detector in its return air (606.2.1: upstream of its filters and outdoor air
# connection) and one in its supply air (606.2.4: downstream of its filters, upstream of any branch), each listed for
# air distribution systems, with a remote test station. The ERV is not in the linked HVAC model (COORD-01, an RFI to
# HVAC): the set puts it on the roof, R2, at ERV_AT, east of the detectors in its ducts, and its model load (panels.py
# MP-H, the "(roof)" in its name) there (place.py load_spot). Either detector shuts the unit down through the control
# relay (RM) at the unit's control panel (606.4) and is a visible and audible alarm signal at the FACP, sent on to the
# central station, the constantly attended location (606.4.1; BC 907.3.1); the fan restarts by hand only (606.4.3).
# They are outdoors on the roof: each detector is in a watertight NEMA 4 duct housing (a typical listed one with its
# detector, Fire-Lite DNRW with SD365R: -4 to 158 F, DF-61010:B), and the relay is in the ERV's own control enclosure,
# or in a listed weatherproof enclosure, kept within its listed operating temperature range, as the ERV's controls
# are; HVAC confirms both (the COORD-01 ERV RFI).
ERV_AT = dict(load="Corridor make-up air ERV (roof)", level="R2", x=54.0, y=15.0, cfm=2400)
fa("DD", "R2", 50.0, 14.0, "duct smoke detector, NEMA 4 housing, corridor make-up air ERV return air > 2,000 cfm (MC "
                           "606.2.1)")
fa("DD", "R2", 50.0, 16.0, "duct smoke detector, NEMA 4 housing, corridor make-up air ERV supply air > 2,000 cfm (MC "
                           "606.2.4)")
fa("RM", "R2", 52.5, 15.0, "control relay in the ERV control enclosure, fan shutdown on its duct detectors (MC 606.4)",
   unit=ERV_AT)
# CO detection (BC 915.1.2; 1 RCNY 915-01(c)(3)): in the A-2 and M spaces on the floor above the enclosed garage P01,
# installed per NFPA 720 (2015) as 1 RCNY 3616-08 modifies it (915-01(e)), which puts a detector "in every HVAC zone
# of the space requiring detection" (5.8.5.3.1(2)): one CO detector with a sounder base, monitored at the FACP
# (915-01(f)), in each HVAC zone of the room (CO_ZONES, hvac_zones), each with an amber visual appliance marked CARBON
# MONOXIDE within 10 ft of it (915-01(g)). Both are on a wall of the room: the five rooms are open to the structure,
# 9 to 24 ft over their floors (LTG-01), and one rule serves them all. place.py puts the pair on a solid wall of the
# room as near the middle of its zone (x, y here) as it finds a spot clear of the doors, the glazing and the other
# devices, the STA 3 ft along the wall from the detector. The detector is CO_CL_IN above the floor to its center, at
# least as high as a light switch (46 in, E-701.2) and more than 6 in below the ceiling, as the installation
# instructions of a typical listed system CO detector allow (System Sensor CO1224T: wall mounting); the STA's whole
# lens is 80 to 96 in above the floor (NFPA 720 6.5.5.1), STA_CL_IN to its center. E-701.2 shows both heights.
# Visible notification itself covers the whole floor of each room (1 RCNY 3616-08 6.4.1.1: NFPA 720 6.5, public
# mode): place.py adds the further STAs a room needs where the ones by its detectors do not see or reach all of it,
# at the same height, and gives every STA its rating (strobes.py; place.py writes it into the device note).
CO_CL_IN, STA_CL_IN = 60, 84
CO_ROOMS = ("101", "102", "105", "108", "109")


def hvac_zones(num):
    """The HVAC zones of room num: [(unit, (x, y))], one for each heat recovery unit of the HVAC model named for the
    room (HRU105A, HRU105B, ...: each has its own supply and return air systems), (x, y) the middle of the part of the
    room nearer that unit than any other; the room centroid where one unit or none is named for it (one zone)."""
    import numpy as np
    import lighting as L
    units = sorted((m, e["loc"]["pt"][:2]) for e in HVAC["mech_equipment"]
                   for m in [(e["params"].get("Mark") or [""])[0]] if re.fullmatch(rf"HRU{num}[A-Z]?", m or ""))
    if len(units) < 2:
        return [(units[0][0] if units else None, centroid(num))]
    loops = L.loops_xy(num)
    xs, ys = [p[0] for lp in loops for p in lp], [p[1] for lp in loops for p in lp]
    X, Y = np.meshgrid(np.arange(min(xs), max(xs), 0.5), np.arange(min(ys), max(ys), 0.5))
    X, Y = X.ravel(), Y.ravel()
    m = L.inside(X, Y, loops)
    X, Y = X[m], Y[m]
    near = np.argmin(np.array([np.hypot(X - ux, Y - uy) for _, (ux, uy) in units]), axis=0)
    return [(mk, (round(float(X[near == i].mean()), 2), round(float(Y[near == i].mean()), 2)))
            for i, (mk, _) in enumerate(units)]


CO_ZONES = {num: hvac_zones(num) for num in CO_ROOMS}
for num in CO_ROOMS:
    lvl = ROOMS[num]["level"]
    for unit, (x, y) in CO_ZONES[num]:
        note = (f"CO detector, sounder base, on FACP; wall, {CO_CL_IN} in AFF to center; room {num} "
                + (f"({unit} zone) over garage" if len(CO_ZONES[num]) > 1 else "over garage P01")
                + " (915-01(c)(3), (f))")
        assert len(note) <= 120, note
        fa("CO", lvl, x, y, note, wall=1, cl_in=CO_CL_IN, zone=unit, room=num)
        # place.py puts the rating in front of the note ("75 cd amber CO strobe, ..."): 120 characters at most
        fa("STA", lvl, x, y, "amber CO strobe, wall, lens 80-96 in AFF, within 10 ft of the CO detector, marked CARBON "
                             "MONOXIDE (915-01(g))", wall=1, cl_in=STA_CL_IN, zone=unit, room=num)


# Dwelling unit smoke/CO alarms (alarm_spot): the spot nearest the middle of the story that keeps
#   - out of the 10 ft area of exclusion around the unit's cooktop (NFPA 72 29.8.3.4(4)), or, on a story where that
#     leaves no spot, more than 6 ft from it, as photoelectric alarms may be (the exception to 29.8.3.4(4); BC
#     907.2.11.3 item 3), 7 ft used; within 20 ft of a cooking appliance an alarm must be listed to UL 217 8th edition
#     or later (907.2.11.6), and every unit alarm is;
#   - in the unit's main space: the part of the story that the partitions inside the unit do not close off (main_space:
#     the bathroom, the laundry and the closets are rooms of their own behind a door; the room outline of the model
#     takes in the whole unit, its core included, because the core partitions are not room-bounding);
#   - 3 ft (36 in) from the door of the bathroom, and from every other door and opening inside the unit (BC 907.2.11.4;
#     NFPA 72 29.8.3.4(5)), a cased opening under a header among them (openings);
#   - 1.5 ft from the walls and from the partitions, and 1 ft from the body of a unit luminaire on the same ceiling
#     (lighting.json);
#   - 36 in from the supply registers of the unit's air system and out of their direct airflow (NFPA 72 29.8.3.4(6)):
#     the supply grilles and diffusers of the linked HVAC model in the unit on that story (supply_zones). The model
#     gives each register as its box only, so the face of a sidewall grille is the side away from the duct it is on,
#     and the direct airflow is taken as REG_THROW ft out (all round a square ceiling diffuser), spreading 1 in 5
#     (E-301 note 6). place.py checks every alarm against these areas.
COOK_FAR = 10.0         # ft from the cooktop, NFPA 72 29.8.3.4(4)
COOK_NEAR = 7.0         # ft: more than 6 ft, the exception to 29.8.3.4(4) and BC 907.2.11.3 item 3
BATH_CLEAR = 3.0        # ft from a bathroom door (BC 907.2.11.4, 29.8.3.4(5)): every door and opening inside the unit
WALL_CLEAR = 1.5        # ft from the walls (and from the edge of a loft floor the alarm is under or over)
LUM_CLEAR = 1.0         # ft from the body of a unit luminaire
REG_CLEAR = 3.0         # ft (36 in) from the edge of a supply register, NFPA 72 29.8.3.4(6)
REG_THROW = 10.0        # ft: the direct airflow of a supply register, out from its face (all round a ceiling diffuser)
REG_SPREAD = 0.2        # ft wider on each side per ft out: the spread of a register's jet
REG_STORY = 14.0        # ft: a register of a story has its top less than this over the story's floor
REG_THIN = 0.5          # ft: a register box this thin or thinner is a sidewall grille or a linear slot (it has a face)
REG_DUCT = 0.35         # ft: a duct box within this of a sidewall grille's side is the duct the grille is on
REG_BODY = 0.25         # ft: an alarm's center this far out of a direct airflow box (the alarm's body)
REG_SEG = 1.0           # ft: the direct airflow of a grille or slot as boxes this long, each as wide as its far end
_LT_UNITS = {u["number"]: u for u in json.load(open(os.path.join(ROOT, "data", "lighting.json")))["units"]} \
    if os.path.exists(os.path.join(ROOT, "data", "lighting.json")) else {}


def inner_doors(num, level):
    """Plan boxes (leaf and swing) of the doors and openings inside unit num on `level`: both sides of the door in
    the unit, so the bathroom door and the openings between its parts, not its entry doors."""
    import numpy as np
    import lighting as L
    loops = L.loops_xy(num)
    out = []
    for d in ARCH["doors"]:
        p = (d.get("loc") or {}).get("pt")
        if d["level"] != level or not p or not d.get("bbox"):
            continue
        rot = d["loc"].get("rot") or 0.0
        sides = [(p[0] + s * math.cos(a), p[1] + s * math.sin(a))
                 for a in (rot, rot + math.pi / 2) for s in (2.0, -2.0)]
        if all(L.inside(np.array([q[0]]), np.array([q[1]]), loops)[0] for q in sides):
            (x0, y0, _), (x1, y1, _) = d["bbox"]
            out.append([round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)])
    return out


GRID = 0.25             # ft: the grid of alarm_spot and main_space
BARRIER = 0.1           # ft: a grid point this close to a partition is in it (main_space: no step across one)


def partitions(num, story="unit"):
    """The walls inside dwelling unit num that enclose rooms on one story (story "unit": the unit's own floor; "loft":
    the loft floor of a two-story unit): the walls of lofts._walls (straight, standing 4 ft or more of the 8 ft over
    the story's floor, so not a header over a cased opening) whose location line has its middle inside the unit's
    room outline (the exterior, corridor and party walls are outside it, the outline at their faces). A wall runs
    on through the doors in it (the export gives a wall's whole location line), so the partitions close the doorways
    of the rooms they enclose."""
    import numpy as np
    import lighting as L
    import lofts as LF
    loops = L.loops_xy(num)
    xs, ys = [p[0] for lp in loops for p in lp], [p[1] for lp in loops for p in lp]
    z = LF.FLOORS[num]["z"] if story == "loft" else LF.room_floor(num)
    return [w for w in LF._walls(z, (min(xs), min(ys), max(xs), max(ys)))
            if L.inside(np.array([w["a"][0] + w["u"][0] * w["ln"] / 2]),
                        np.array([w["a"][1] + w["u"][1] * w["ln"] / 2]), loops)[0]]


def openings(num, story="unit"):
    """Plan boxes [x0, y0, x1, y1] of the cased openings inside dwelling unit num on one story that the model gives as
    a header, not as a door: a wall whose location line has its middle inside the unit's room outline and whose
    bottom is 5 to 7.5 ft over the story's floor (the 7 ft headers over the alcove openings of the unit cores)."""
    import numpy as np
    import lighting as L
    import lofts as LF
    loops = L.loops_xy(num)
    z = LF.FLOORS[num]["z"] if story == "loft" else LF.room_floor(num)
    out = []
    for w in LF._G.get("walls", []):
        bb, pts = w.get("bbox"), w.get("pts")
        if not bb or not pts or not z + 5.0 <= bb[0][2] <= z + 7.5:
            continue
        if L.inside(np.array([(pts[0][0] + pts[-1][0]) / 2]), np.array([(pts[0][1] + pts[-1][1]) / 2]), loops)[0]:
            out.append([round(bb[0][0], 3), round(bb[0][1], 3), round(bb[1][0], 3), round(bb[1][1], 3)])
    return out


def wall_gap(X, Y, walls):
    """Distance (ft) from the points X, Y to the nearest of walls (lofts._walls), 0 inside one."""
    import numpy as np
    g = np.full(X.shape, 99.0)
    for w in walls:
        (ax, ay), (ux, uy) = w["a"], w["u"]
        t = (X - ax) * ux + (Y - ay) * uy
        s = np.abs(-(X - ax) * uy + (Y - ay) * ux)
        g = np.minimum(g, np.hypot(np.maximum.reduce([w["lo"] - t, np.zeros_like(t), t - w["hi"]]),
                                   np.maximum(s - w["hw"], 0.0)))
    return g


def wall_box(w):
    """Plan box [x0, y0, x1, y1] of a wall of lofts._walls (its band: the location line from lo to hi, +- hw)."""
    (ax, ay), (ux, uy) = w["a"], w["u"]
    c = [(ax + ux * a - uy * s, ay + uy * a + ux * s) for a in (w["lo"], w["hi"]) for s in (-w["hw"], w["hw"])]
    return [round(min(p[0] for p in c), 3), round(min(p[1] for p in c), 3),
            round(max(p[0] for p in c), 3), round(max(p[1] for p in c), 3)]


def main_space(num, X, Y, story="unit", region=None):
    """True at the grid points X, Y (2-D, GRID apart) in the main space of dwelling unit num on one story: of the
    parts of the story (inside the unit's room outline, and over the loft floor `region` on the loft story) that
    its partitions divide it into, stepping from grid point to grid point without crossing one, the largest. The
    others are the rooms the partitions close off: the bathroom, the laundry, the closets (in unit 405 the bathroom
    behind door 405A in the core, which the room outline takes in)."""
    import numpy as np
    from collections import deque
    import lighting as L
    free = L.inside(X.ravel(), Y.ravel(), L.loops_xy(num)).reshape(X.shape) & \
        (wall_gap(X, Y, partitions(num, story)) > BARRIER)
    if region and story == "loft":
        free &= L.inside(X.ravel(), Y.ravel(), region).reshape(X.shape)
    lab = np.full(X.shape, -1, dtype=int)
    sizes = []
    for i0, j0 in zip(*np.nonzero(free)):
        if lab[i0, j0] >= 0:
            continue
        k, n, q = len(sizes), 0, deque([(i0, j0)])
        lab[i0, j0] = k
        while q:
            i, j = q.popleft()
            n += 1
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if 0 <= a < X.shape[0] and 0 <= b < X.shape[1] and free[a, b] and lab[a, b] < 0:
                    lab[a, b] = k
                    q.append((a, b))
        sizes.append(n)
    assert sizes, f"unit {num}: no {story} floor"
    return lab == int(np.argmax(sizes))


def supply_zones(num, story):
    """The supply registers of dwelling unit num on one story ("unit": its own floor; "loft": the loft floor) and the
    areas a smoke/CO alarm keeps out of for each (NFPA 72 29.8.3.4(6), the rules above): the supply air terminals of
    the linked HVAC model (overhead.MEP; the outdoor-air caps on the facade are not registers) whose middle is in the
    unit's outline and whose top is above the story's floor and less than REG_STORY over it. For each: [x0, y0, x1, y1,
    REG_CLEAR] (36 in from its edge) and its direct airflow: in front of the face of a sidewall grille (a box REG_THIN
    or thinner across; its face the side away from the duct it is on, both sides where no duct, or a duct on each side,
    is beside it) and on both sides of a linear slot diffuser, REG_THROW out from the face and as wide as the register
    plus REG_SPREAD per ft out on each side: boxes REG_SEG long, each as wide as the jet at its far end, [x0, y0, x1,
    y1, REG_BODY]; all round a square ceiling diffuser, [x0, y0, x1, y1, REG_THROW]. Returns [(box, register
    label)]."""
    import numpy as np
    import lighting as L
    import lofts as LF
    import overhead as OH
    fz = LF.FLOORS[num]["z"] if story == "loft" else LF.room_floor(num)
    loops = L.loops_xy(num)
    ducts = [b for b in OH.MEP if b["kind"] in ("duct", "duct_fitting", "flex_duct")]
    out = []
    for b in OH.MEP:
        if b["kind"] != "air_terminal" or not b["label"].startswith("supply air") or "Cap" in b["label"]:
            continue
        x0, y0, x1, y1 = b["box"]
        if not (fz < b["z1"] < fz + REG_STORY) or \
                not L.inside(np.array([(x0 + x1) / 2]), np.array([(y0 + y1) / 2]), loops)[0]:
            continue
        out.append(([round(v, 3) for v in b["box"]] + [REG_CLEAR], b["label"]))
        dx, dy = x1 - x0, y1 - y0
        if min(dx, dy) > REG_THIN:
            out.append(([round(v, 3) for v in b["box"]] + [REG_THROW], b["label"]))
            continue
        across_x = dx < dy                  # thin in x: the face looks along x
        sides = set()
        if "Grille" in b["label"]:
            for d in ducts:
                bx = d["box"]
                if d["z1"] < b["z0"] - 0.1 or d["z0"] > b["z1"] + 0.1:
                    continue
                lo, hi, a0, a1, c0, c1 = (x0, x1, y0, y1, bx[1], bx[3]) if across_x else (y0, y1, x0, x1, bx[0], bx[2])
                if c1 < a0 or c0 > a1:
                    continue        # not beside the grille along its length
                e0, e1 = (bx[0], bx[2]) if across_x else (bx[1], bx[3])
                if abs(e1 - lo) < REG_DUCT or (e0 < lo - 0.05 and lo - REG_DUCT <= e1 <= hi):
                    sides.add(-1)
                if abs(e0 - hi) < REG_DUCT or (e1 > hi + 0.05 and lo <= e0 <= hi + REG_DUCT):
                    sides.add(1)
        faces = [-s_ for s_ in sides] if len(sides) == 1 else [-1, 1]
        n = int(math.ceil(REG_THROW / REG_SEG - 1e-9))
        for f in faces:
            for k in range(n):
                d0, d1 = k * REG_SEG, min((k + 1) * REG_SEG, REG_THROW)
                if across_x:
                    w = dy / 2 + REG_SPREAD * d1
                    cy, fx = (y0 + y1) / 2, x1 if f > 0 else x0
                    box = [min(fx + f * d0, fx + f * d1), cy - w, max(fx + f * d0, fx + f * d1), cy + w]
                else:
                    w = dx / 2 + REG_SPREAD * d1
                    cx, fy = (x0 + x1) / 2, y1 if f > 0 else y0
                    box = [cx - w, min(fy + f * d0, fy + f * d1), cx + w, max(fy + f * d0, fy + f * d1)]
                out.append(([round(v, 3) for v in box] + [REG_BODY], b["label"]))
    return out


def alarm_spot(num, x, y, region=None, story="unit"):
    """The smoke/CO alarm spot of dwelling unit num on one story: the point nearest (x, y) in the unit's main space
    on that story (main_space), and inside region (loops: the outline of its loft floor, the alarm under or over it)
    where given, that keeps COOK_FAR from the unit's cooktop (else COOK_NEAR, where no point of the story does),
    BATH_CLEAR from the doors and the cased openings inside the unit (inner_doors, openings), WALL_CLEAR from the
    walls, from the partitions of the story and from the edge of the region, LUM_CLEAR from the unit luminaires
    of that story (lighting.json: story "unit" or "loft"), and out of the areas of the supply registers of the story
    (supply_zones). Returns (x, y, cooktop distance kept, keep: the region and the keep-out boxes [x0, y0, x1, y1, ft]
    for place.py, the partitions and the registers among them, so a move off a joist line stays in the main space,
    crossing a partition into a room it closes off takes more than OH.SHIFT ft, and stays clear of the registers)."""
    import numpy as np
    import lighting as L
    lvl = ROOMS[num]["level"]
    loops = L.loops_xy(num)
    tops = [[c["bbox"][0][0], c["bbox"][0][1], c["bbox"][1][0], c["bbox"][1][1]] for c in COOKTOPS
            if c["level"] == lvl and c.get("bbox")
            and L.inside(np.array([c["loc"]["pt"][0]]), np.array([c["loc"]["pt"][1]]), loops)[0]]
    doors = inner_doors(num, lvl) + openings(num, story)
    parts = partitions(num, story)
    u = _LT_UNITS.get(num, {})
    lums = [[px - 0.58, py - 0.58, px + 0.58, py + 0.58] for (px, py), st in zip(u.get("points", []),
                                                                                  u.get("story", [])) if st == story]
    xs, ys = [p[0] for lp in loops for p in lp], [p[1] for lp in loops for p in lp]
    X, Y = np.meshgrid(np.arange(min(xs), max(xs), GRID), np.arange(min(ys), max(ys), GRID))
    main = main_space(num, X, Y, story, region).ravel()
    X, Y = X.ravel(), Y.ravel()

    def gap(boxes):
        g = np.full_like(X, 99.0)
        for x0, y0, x1, y1 in boxes:
            g = np.minimum(g, np.hypot(np.maximum.reduce([x0 - X, np.zeros_like(X), X - x1]),
                                       np.maximum.reduce([y0 - Y, np.zeros_like(Y), Y - y1])))
        return g
    # the partitions by their plan boxes, as place.py keeps a moved alarm clear of them (keep)
    ok = main & L.inside(X, Y, loops) & (L.dist_all(X, Y, loops) >= WALL_CLEAR) & \
        (gap([wall_box(w) for w in parts]) >= WALL_CLEAR) & (gap(doors) >= BATH_CLEAR) & (gap(lums) >= LUM_CLEAR)
    zones = supply_zones(num, story)
    regs = [b for b, _ in zones]
    for b in regs:
        ok &= gap([b[:4]]) >= b[4] + 0.01          # a hair more: the spot is rounded to 0.01 ft (place.py checks it)
    if region:
        ok &= L.inside(X, Y, region) & (L.dist_all(X, Y, region) >= WALL_CLEAR)
    cook = gap(tops)
    for need in (COOK_FAR, COOK_NEAR):
        m = ok & (cook >= need)
        if m.any():
            i = int(np.argmin(np.where(m, np.hypot(X - x, Y - y), np.inf)))
            assert main[i], f"unit {num}: its {story} smoke/CO alarm is not in the main space"
            keep = dict(avoid=[b + [need] for b in tops] + [b + [BATH_CLEAR] for b in doors] +
                        [[round(v, 3) for v in b] + [LUM_CLEAR] for b in lums] +
                        [wall_box(w) + [WALL_CLEAR] for w in parts] + regs)
            # the registers themselves, for place.py's 36 in check (29.8.3.4(6), E-301 note 6)
            if any(b[4] == REG_CLEAR for b in regs):
                keep["registers"] = dict(clear=REG_CLEAR, throw=REG_THROW,
                                         boxes=[b[:4] for b in regs if b[4] == REG_CLEAR],
                                         what=sorted({w for b, w in zones if b[4] == REG_CLEAR}))
            if region:
                keep["within"] = [[[round(p[0], 3), round(p[1], 3)] for p in lp] for lp in region]
            return round(float(X[i]), 2), round(float(Y[i]), 2), need, keep
    raise AssertionError(f"unit {num}: no spot for its {story} smoke/CO alarm")


# dwelling units: photoelectric combination smoke/CO alarms listed to UL 217 (8th edition or later) and UL 2034,
# 120 V with battery, interconnected (not on the FACP), one on each story (907.2.11.1 item 3), each on
# the ceiling over it (place.py: the furred ceiling where there is one, else the deck or slab between the joists). An
# alarm is in the unit's main space, outside the bathroom, as near the middle of its story as alarm_spot allows. In a
# two-story unit (D.LOFTS) the lower story's alarm is under the loft floor, on the ceiling under it or its underside,
# not on the roof deck of the two-story space 21 to 26 ft up, and the loft story's alarm is over the loft floor, on the
# loft's ceiling or deck (lofts.FLOORS: the outline of each loft floor).
import lofts as _LF  # noqa: E402
for u in D.UNITS:
    num, lvl = u["number"], u["level"]
    loft = [[(p[0], p[1]) for p in lp] for lp in _LF.FLOORS[num]["loops"]] if num in D.LOFTS else None
    if loft:
        # the middle of the loft floor, the alarm under it
        tx = sum(p[0] for p in loft[0]) / len(loft[0])
        ty = sum(p[1] for p in loft[0]) / len(loft[0])
    else:
        tx, ty = ROOMS[num]["pt"][0], ROOMS[num]["pt"][1]
    x, y, cook, keep = alarm_spot(num, tx, ty, loft)
    fa("SCO", lvl, x, y, f"photoelectric smoke/CO alarm, UL 217 8th ed. and UL 2034, unit {num} (907.2.11.6, 915.5.3)"
       + (", under the loft" if loft else ""), keep=keep, cook_ft=cook)
    if loft:
        # the loft is the unit's upper story: one alarm on that story (907.2.11.1 item 3), over the loft floor
        lx, ly, cook, keep = alarm_spot(num, tx, ty, loft, "loft")
        fa("SCO", LEVEL_ABOVE[lvl], lx, ly, f"photoelectric smoke/CO alarm, UL 217 8th ed. and UL 2034, loft story, "
                                            f"unit {num} (907.2.11.1 item 3)", keep=keep, cook_ft=cook)

# The fire-extinguishing system of the kitchen hood of Cafe Kitchen 102 (design.HOOD) on the fire alarm system: NYC FC
# 904.3.5 (commercial cooking systems are left out of central-station monitoring of their own, but where a building
# fire alarm system is installed every indoor fire-extinguishing system but domestic cooking ones is monitored by it),
# BC 904.3.5 and 907.4.4. An addressable monitor module on the wall over the system's release cabinet RC, facing into
# the kitchen, on a contact of its release switch: a discharge is an alarm signal (BC 907.5 item 4; E-301 note). Added
# after the other devices so their place.json keys (fa:<n>) stay; the further amber CO strobes place.py adds come
# after it.
_rc = D.HOOD["rc"]
fa("MM", ROOMS[D.HOOD["room"]]["level"], D.HOOD["wall_x"] + 0.17, (_rc[0] + _rc[1]) / 2,
   "monitor module, kitchen hood fire-extinguishing system release switch, over the release cabinet "
   "(FC 904.3.5, BC 907.4.4)", rot=-math.pi / 2)
# The duct smoke detector of the kitchen's make-up air unit on the roof (design.KITCHEN_ROOF): NYC MC 606.2.4 puts a
# listed duct smoke detector downstream of the air filters and upstream of any branch in a supply air system over
# 2,000 cfm. The unit, 7.5 tons of make-up air for the Type I hood, is taken as over it until HVAC gives its airflow
# (hood RFI of COORD-01); at 2,000 cfm or less the detector is dropped. With a remote test station, on the fire alarm
# system (606.4.1), shutting the unit down (606.4; E-202 hood note). Beside the unit, toward the chase, on the roof
# deck as the corridor unit's detector above. Added after the MM so the other place.json keys (fa:<n>) stay.
_mua = next(k[0] for k in D.KITCHEN_OTHER if k[1].startswith("Make-up air"))
fa("DD", D.KITCHEN_ROOF_LEVEL, D.KITCHEN_ROOF[_mua][0], D.KITCHEN_ROOF[_mua][1] - 1.5,
   f"duct smoke detector, NEMA 4 housing, test station, kitchen make-up air unit {_mua} > 2,000 cfm (MC 606.2.4)")
assert len(FA[-1]["note"]) <= 120, "the duct detector's note is cut at 120 characters on the model (place.py)"
# Its control relay (RM): at the unit's control panel, within 3 ft of it (NFPA 72 21.2.4), east of the detector, in
# the unit's own control enclosure as the ERV's relay is; it shuts the unit down on the detector (MC 606.4; the E-202
# hood note, (D)). No unit= : the ERV's relay is the one the E-304 duct detector note (sheetset.fa_dd_text) is about.
if FA[-1]["kind"] == "DD":
    fa("RM", D.KITCHEN_ROOF_LEVEL, D.KITCHEN_ROOF[_mua][0] + 1.5, D.KITCHEN_ROOF[_mua][1] - 1.5,
       f"control relay in the {_mua} control enclosure, unit shutdown on its duct detector (MC 606.4)")
    assert len(FA[-1]["note"]) <= 120, "the relay's note is cut at 120 characters on the model (place.py)"

# -----------------------------------------------------------------------------------------------
# Power devices in the detailed areas
# -----------------------------------------------------------------------------------------------
POWER = []


def pw(kind, level, x, y, circuit, note, room="", **kw):
    """kw: rot (wall facing, place.py uses it as given), off (height above the level, ft) and ckt (the scheduled
    branch circuit of the panel that the device joins, panels.py)."""
    POWER.append(dict(kind=kind, level=level, x=round(x, 2), y=round(y, 2), circuit=circuit, note=note, room=room,
                      **kw))


# Perimeter walks (perim): wall outlets every `spacing` ft along the outline of a room, `offset` ft into it, each on the
# wall nearest to it (wall_point, where place.py puts it). A point of the plain walk (_walk) can fall where no wall
# outlet belongs (outlet_ok): in a door opening or the swing of its leaf (walls.doors) or on the walls of a stair or
# under it (design.stair_boxes), each grown by PERIM_MARGIN; behind the room's casework read off the plans
# (design.CASEWORK, grown by PERIM_MARGIN; not where the outlets go above the counters, over_casework); in a passage,
# where a wall or counter faces the outlet nearer than PASSAGE in front of it or the floor is narrower than that along
# the wall, or within 1 ft of such a spot (the restroom corridor of cafe 101, the aisle behind its counter; not in a
# dwelling unit, whose hallways have receptacles, 210.52(H)); or within AVOID_GAP ft of the wall spot of an avoid point
# (a panel). The room keeps its outlet count, the yokes its panel's receptacle load counts (220.14(I)). The points that
# fit stay; each one that falls badly moves to the nearest spot of the parts of the outline that may hold an outlet
# (perim_parts; only in wall space 2 ft long or more, MIN_PART, as 210.52(A)(2) counts it) that is at least half the
# spacing (6 ft at most) from the others, or failing one within the spacing, AVOID_GAP from them: out of the door
# swing to the wall beside it, say. Where half of the walk or more
# falls badly, its spacing means little and all the outlets are spaced evenly along those parts instead (cafe 101,
# whose walk ran up the stair and round the restroom corridor and the counter). A moved point keeps its place in the
# list, so the receptacle circuits (6 to a circuit in list order, panels.py), the kitchen K numbers and the device
# keys of the others stay; spaced evenly, the list runs round the room in walk order. drop: boxes where the walk puts
# no outlet (a unit's bathroom, which has its own GFCI receptacle): its points there are left out and none moves in.
PERIM_MARGIN = 0.5
PASSAGE = 4.0
MIN_PART = 2.0
AVOID_GAP = 2.0
PERIM_STEP = 0.1


def _walk(num, spacing, offset):
    """The plain walk: (side index, ft along it, x, y, angle of the side) every spacing ft, the spacing carried round
    the corners, sides under 2 ft skipped, each point offset ft into the room."""
    import numpy as np
    import lighting as L
    pts = []
    loop = L.loops_xy(num)[0]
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
                if L.inside(np.array([qx]), np.array([qy]), L.loops_xy(num))[0]:
                    pts.append((i, s, qx, qy, math.atan2(uy, ux)))
                    break
            s += spacing
        carry = s - seg
    return pts


def _wall_spots(num, QX, QY):
    """wall_point for arrays of points: (x, y of the nearest point on a boundary segment of 0.5 ft or more of room num,
    that segment's start x, y, direction ux, uy and length, and the spot's distance along it)."""
    import numpy as np
    import lighting as L
    best = np.full(len(QX), np.inf)
    out = [np.zeros(len(QX)) for _ in range(8)]
    for loop in L.loops_xy(num):
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy)
            if ln < 0.5:
                continue
            t = np.clip(((QX - x0) * dx + (QY - y0) * dy) / ln ** 2, 0.0, 1.0)
            px, py = x0 + t * dx, y0 + t * dy
            d = np.hypot(QX - px, QY - py)
            m = d < best
            best = np.where(m, d, best)
            for k, v in enumerate((px, py, x0, y0, dx / ln, dy / ln, ln, t * ln)):
                out[k] = np.where(m, v, out[k])
    return out


def _narrow(loop, case, PX, PY, UX, UY, NX, NY, offset):
    """True where a wall spot (PX, PY) on a wall running (UX, UY), room side (NX, NY), is in a passage: a wall of the
    outline loop running the other way within 30 degrees, or casework, nearer than PASSAGE in front of it, or less than
    PASSAGE of floor along the wall offset ft in front of it (outline and casework)."""
    import numpy as np
    import lighting as L
    near = np.full(len(PX), np.inf)
    for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]):
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            continue
        den = NX * dy - NY * dx
        with np.errstate(divide="ignore", invalid="ignore"):
            t = ((ax - PX) * dy - (ay - PY) * dx) / den
            u = ((ax - PX) * NY - (ay - PY) * NX) / den
        hit = ((dx * UX + dy * UY) / ln < -math.cos(math.radians(30))) & (t > 0.05) & (u >= 0.0) & (u <= 1.0)
        near = np.where(hit, np.minimum(near, t), near)
    for x0, y0, x1, y1 in case:                     # slab test of the ray from the spot along the room side
        lo, hi = np.full(len(PX), -np.inf), np.full(len(PX), np.inf)
        for P, N, c0, c1 in ((PX, NX, x0, x1), (PY, NY, y0, y1)):
            flat = np.abs(N) < 1e-9
            with np.errstate(divide="ignore", invalid="ignore"):
                ta, tb = (c0 - P) / N, (c1 - P) / N
            t0, t1 = np.minimum(ta, tb), np.maximum(ta, tb)
            inside = (P > c0) & (P < c1)
            t0 = np.where(flat, np.where(inside, -np.inf, np.inf), t0)
            t1 = np.where(flat, np.where(inside, np.inf, -np.inf), t1)
            lo, hi = np.maximum(lo, t0), np.minimum(hi, t1)
        near = np.where((lo <= hi) & (hi > 0.05), np.minimum(near, np.maximum(lo, 0.0)), near)
    QX, QY = PX + NX * offset, PY + NY * offset
    run = np.zeros(len(PX))
    for sg in (1.0, -1.0):
        go, far = np.ones(len(PX), bool), np.zeros(len(PX))
        for d in np.arange(0.25, PASSAGE + 1e-9, 0.25):
            x, y = QX + sg * UX * d, QY + sg * UY * d
            go &= L.inside(x, y, [loop])
            for x0, y0, x1, y1 in case:
                go &= ~((x > x0) & (x < x1) & (y > y0) & (y < y1))
            far = np.where(go, d, far)
        run += far
    return (near < PASSAGE) | (run < PASSAGE)


def outlet_ok(num, QX, QY, offset=1.0, over_casework=False, avoid=(), drop=(), margin=PERIM_MARGIN):
    """True where a wall outlet of room num at the points (QX, QY), offset ft into the room from its wall, may go (see
    above), as an array. margin: how far the door, stair and casework boxes are grown."""
    import numpy as np
    import lighting as L
    import walls as WL
    QX, QY = np.asarray(QX, float), np.asarray(QY, float)
    level = ROOMS[num]["level"]
    loops = L.loops_xy(num)
    WX, WY, AX, AY, UX, UY, LN, T = _wall_spots(num, QX, QY)
    side = np.sign((QX - WX) * -UY + (QY - WY) * UX)
    side = np.where(side == 0, 1.0, side)
    NX, NY = -UY * side, UX * side
    ok = L.inside(QX, QY, loops)
    case = [] if over_casework else list(D.CASEWORK.get(num, []))
    g = margin
    for b in list(WL.doors(level)) + D.stair_boxes(level) + case:
        x0, y0, x1, y1 = b[0] - g, b[1] - g, b[2] + g, b[3] + g
        ok &= ~(((WX > x0) & (WX < x1) & (WY > y0) & (WY < y1)) | ((QX > x0) & (QX < x1) & (QY > y0) & (QY < y1)))
    for b in drop:
        ok &= ~((QX >= b[0]) & (QX <= b[2]) & (QY >= b[1]) & (QY <= b[3]))
    for x, y in avoid:
        sx, sy = wall_point(num, x, y)
        ok &= np.hypot(WX - sx, WY - sy) >= AVOID_GAP
    if num not in D.DU_NUMBERS:
        for d in (-1.0, -0.5, 0.0, 0.5, 1.0):
            t = np.clip(T + d, 0.0, LN)
            ok &= ~_narrow(loops[0], case, AX + UX * t, AY + UY * t, UX, UY, NX, NY, offset)
    return ok


def _runs(S, mask):
    """[(S[j], S[k])]: the runs of True in mask, by the positions S."""
    out, j = [], 0
    while j < len(S):
        if not mask[j]:
            j += 1
            continue
        k = j
        while k + 1 < len(S) and mask[k + 1]:
            k += 1
        out.append((float(S[j]), float(S[k])))
        j = k + 1
    return out


def perim_parts(num, offset=1.0, over_casework=False, avoid=(), drop=()):
    """[(side index, s0, s1)]: the parts of the sides of 2 ft or more of room num's outline where an outlet may go
    (outlet_ok) and is put on that side (its offset point is nearest that side), in wall space: a stretch of the side
    clear of the doors, stairs, casework and passages themselves (outlet_ok without margins or avoid points) MIN_PART
    ft long or more, or that runs on round a corner (to within 0.5 ft of an end of the side)."""
    import numpy as np
    import lighting as L
    loops = L.loops_xy(num)
    loop = loops[0]
    out = []
    for i in range(len(loop)):
        (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % len(loop)]
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 2.0:
            continue
        ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
        S = np.arange(0.0, seg + 1e-9, PERIM_STEP)
        PX, PY = x0 + ux * S, y0 + uy * S
        left = L.inside(PX - uy * offset, PY + ux * offset, loops)
        QX, QY = PX + np.where(left, -uy, uy) * offset, PY + np.where(left, ux, -ux) * offset
        WX, WY = _wall_spots(num, QX, QY)[:2]
        ok = outlet_ok(num, QX, QY, offset, over_casework, avoid, drop) & (np.hypot(WX - PX, WY - PY) < 0.05)
        wall = outlet_ok(num, QX, QY, offset, over_casework, (), drop, margin=0.0)
        for a, b in _runs(S, wall):
            if b - a >= MIN_PART or a <= 0.5 or b >= S[-1] - 0.5:
                out += [(i, c, d) for c, d in _runs(S, ok & (S >= a - 1e-9) & (S <= b + 1e-9))]
    return out


def perim(num, spacing, offset=1.0, over_casework=False, avoid=(), drop=()):
    """Wall outlet points (x, y, angle of the wall) of room num every `spacing` ft, `offset` ft into the room, in walk
    order: the plain walk, its points that fall where no outlet belongs moved (see above)."""
    import numpy as np
    import lighting as L
    pts = [p for p in _walk(num, spacing, offset)
           if not any(b[0] <= p[2] <= b[2] and b[1] <= p[3] <= b[3] for b in drop)]
    if not pts:
        return []
    fit = outlet_ok(num, [p[2] for p in pts], [p[3] for p in pts], offset, over_casework, avoid, drop)
    if fit.all():
        return [(x, y, a) for _, _, x, y, a in pts]
    loops = L.loops_xy(num)
    loop = loops[0]
    # the spots that may hold an outlet, every PERIM_STEP ft along the parts, in walk order: side, s, x, y, angle, and
    # the position on the parts laid end to end
    spots = []
    run = 0.0
    for i, a, b in perim_parts(num, offset, over_casework, avoid, drop):
        (x0, y0), (x1, y1) = loop[i], loop[(i + 1) % len(loop)]
        seg = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
        S = np.arange(a, b + 1e-9, PERIM_STEP)
        PX, PY = x0 + ux * S, y0 + uy * S
        left = L.inside(PX - uy * offset, PY + ux * offset, loops)
        QX, QY = PX + np.where(left, -uy, uy) * offset, PY + np.where(left, ux, -ux) * offset
        spots += [(i, float(s_), float(qx), float(qy), math.atan2(uy, ux), run + float(s_) - a)
                  for s_, qx, qy in zip(S, QX, QY)]
        run += b - a
    assert spots and run >= len(pts) * MIN_PART, f"room {num}: {run:.1f} ft of wall for {len(pts)} outlets"
    bad = [p for p, f in zip(pts, fit) if not f]
    even = 2 * len(bad) >= len(pts)
    if even:
        # most of the walk is unusable: all the outlets evenly along the parts, as many as the walk had
        T = np.array([sp[5] for sp in spots])
        out = [spots[int(np.argmin(np.abs(T - (k + 0.5) * run / len(pts))))][:5] for k in range(len(pts))]
    else:
        # each point that falls badly: the nearest spot that may hold one and is at least spacing/2 (6 ft at most) from
        # every other outlet, by their wall spots, if there is one within the spacing; else the nearest one at least
        # AVOID_GAP from them (it stays in its wall space beside the door, say); else the spot farthest from them
        gap = min(spacing / 2, 6.0)
        SX, SY = _wall_spots(num, np.array([sp[2] for sp in spots]), np.array([sp[3] for sp in spots]))[:2]
        here = [wall_point(num, p[2], p[3]) for p, f in zip(pts, fit) if f]
        new = []
        for p in bad:
            bx, by = wall_point(num, p[2], p[3])
            clear = np.min([np.hypot(SX - hx, SY - hy) for hx, hy in here], axis=0) if here else np.full(len(SX), 1e9)
            dist = np.hypot(SX - bx, SY - by)
            far, near = np.where(clear >= gap, dist, np.inf), np.where(clear >= AVOID_GAP, dist, np.inf)
            k = int(np.argmin(far))
            if far[k] > spacing:
                k = int(np.argmin(near)) if np.isfinite(near).any() else k if np.isfinite(far[k]) else \
                    int(np.argmax(clear))
            new.append(spots[k][:5])
            here.append((SX[k], SY[k]))
        it = iter(new)
        out = [p if f else next(it) for p, f in zip(pts, fit)]
    how = "all spaced evenly" if even else "moved to the nearest wall clear of them and of the others"
    print(f"devices.py: room {num}: {len(bad)} of {len(pts)} perimeter outlets fell in a door, at a stair, in a "
          f"passage, behind casework or at a panel; {how} ({run:.1f} ft of wall may hold one)")
    return [(x, y, a) for _, _, x, y, a in out]


def wall_point(num, x, y):
    """Nearest point of room num's boundary, where place.py (wall_snap) puts a wall device, box or panel."""
    import lighting as L
    best = None
    for loop in L.loops_xy(num):
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            dx, dy = x1 - x0, y1 - y0
            if math.hypot(dx, dy) < 0.5:
                continue
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
            px, py = x0 + t * dx, y0 + t * dy
            if best is None or math.hypot(x - px, y - py) < best[0]:
                best = (math.hypot(x - px, y - py), px, py)
    return best[1], best[2]


def clear_of(num, x, y, a, avoid, gap=2.0, step=3.0):
    """Slide a perimeter device at (x, y), on a wall that runs at angle a, along that wall step ft at a time until
    its wall point is at least gap ft from the wall point of every avoid point (a panel or an EV box). place.py puts
    all of them on the wall, so two at one spot would be drawn on top of each other. It moves away from the nearest
    one, or the other way where that leaves the room."""
    import lighting as L
    import numpy as np
    ux, uy = math.cos(a), math.sin(a)
    spots = [wall_point(num, px, py) for px, py in avoid]
    for k in range(4):
        wx, wy = wall_point(num, x, y)
        near = sorted((math.hypot(wx - px, wy - py), px, py) for px, py in spots)
        if not near or near[0][0] >= gap:
            return x, y
        if k == 3:
            break
        _, px, py = near[0]
        s0 = 1.0 if (wx - px) * ux + (wy - py) * uy > 0 else -1.0
        for s in (s0, -s0):
            nx, ny = x + s * step * ux, y + s * step * uy
            if L.inside(np.array([nx]), np.array([ny]), L.loops_xy(num))[0]:
                x, y = nx, ny
                break
        else:
            break
    print(f"devices.py: no clear spot on the wall of room {num} near ({x:.2f}, {y:.2f})")
    return x, y


def off_walls(num, x, y, need, quiet=False):
    """Move a point of room num until it is at least need ft from every segment of the room's boundary. perim()
    offsets each point from the wall it walks along only, so a point near a corner can sit on the next wall: the K2
    range box was 0.22 ft from the north wall of kitchen 102 and printed on the wall line of E-202 (K7 0.23 ft, K11
    0.65 ft from the walls beside them). Each step moves the point straight away from the nearest segment. Where no
    such point is found the point stays where it was: printed, or with quiet returned as None (the kitchen layout
    tries points that it may not use)."""
    import lighting as L
    import numpy as np
    loops = L.loops_xy(num)
    segs = [(a, b) for lp in loops for a, b in zip(lp, lp[1:] + lp[:1]) if math.hypot(b[0] - a[0], b[1] - a[1]) > 0.01]

    def nearest(px, py):
        best = None
        for (x0, y0), (x1, y1) in segs:
            dx, dy = x1 - x0, y1 - y0
            t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)))
            qx, qy = x0 + t * dx, y0 + t * dy
            d = math.hypot(px - qx, py - qy)
            if best is None or d < best[0]:
                best = (d, qx, qy)
        return best
    x0_, y0_ = x, y
    for _ in range(8):
        d, qx, qy = nearest(x, y)
        if d >= need - 0.01:
            break
        if d < 1e-6:
            break
        x, y = qx + (x - qx) * need / d, qy + (y - qy) * need / d
    if nearest(x, y)[0] < need - 0.01 or not L.inside(np.array([x]), np.array([y]), loops)[0]:
        if quiet:
            return None
        print(f"devices.py: no point {need} ft clear of the walls of room {num} near ({x0_:.2f}, {y0_:.2f})")
        return x0_, y0_
    return x, y


# garage: EVSE at the four spaces nearest the EV panel, EV-capable stubs at twelve more, in the order of their distance
# from the former panel spot at door P01 (design.EV_RANK_XY), which keeps the device keys and circuits of the set


def ev_rank(xy):
    return sorted(ARCH["parking"], key=lambda p: math.hypot(p["loc"]["pt"][0] - xy[0], p["loc"]["pt"][1] - xy[1]))


spaces = ev_rank(D.EV_RANK_XY)
_near = ev_rank(D.EVP_XY)
for _k in (D.N_EVSE, D.N_EVSE + D.N_EV_CAPABLE):
    assert {id(p) for p in spaces[:_k]} == {id(p) for p in _near[:_k]}, \
        f"the {_k} garage spaces nearest EVP differ from those ranked from design.EV_RANK_XY"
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
# garage GFCIs keep 2 ft along the wall from the EV boxes (they were drawn on top of the P11 and P15 boxes)
ev_boxes = [(d["x"], d["y"]) for d in POWER if d["kind"] in ("EVSE", "EVCAP")]
for i, (x, y, a) in enumerate(perim("P01", 50.0, 1.0)):
    x, y = clear_of("P01", x, y, a, ev_boxes)
    pw("GFCI", "Parking", x, y, "LP-H", "GFCI duplex, garage (210.8(B))", "P01")
# the equipment rows of the E-601 equipment connection schedule (the device notes), in sentence case: the sump pumps
# with their breaker and its Class A GFCI (panels.py, NEC 2020 422.5(A)(6)); the elevator disconnects with their fuses
# (design.ELEV_FUSE) and no shunt trip, as the machine rooms P02 and P03 are not sprinklered (NYC BC 3005.5)
pw("MOTOR", "Parking", -108.0, 0.0, "MP-H", "Garage exhaust fan EF-1, 5 hp, with disconnect", "P01")
pw("MOTOR", "Parking", 64.0, 38.0, "MP-H", "Garage exhaust fan EF-2, 5 hp, with disconnect", "P01")
pw("MOTOR", "Parking", 48.0, -26.0, "MP-H", "Domestic water booster pump set, 2 x 7.5 hp, with disconnects", "P01")
pw("MOTOR", "Parking", -60.0, -26.0, "MP-H", "Duplex sump/ejector pumps, 2 x 2 hp, with control panel: 20 A 3-pole, "
                                               "Class A GFCI (422.5(A)(6))", "P01")
for _e, _rm, _xy in (("1", "P02", (-95.0, 38.5)), ("2", "P03", (-1.0, 31.5))):
    pw("DISC", "Parking", *_xy, "HDP", f"Elevator {_e} fused disconnect, {D.ELEV_FUSE} A Class J, no shunt trip: "
                                      "machine room not sprinklered (NYC BC 3005.5)", _rm)

# Elevator recall relays (RM): the fire alarm interface of each hydraulic elevator is three addressable control relays
# on the SLC, one for each separate output to the elevator controller (NFPA 72 21.3.13 as BC Appendix Q modifies it;
# ASME A17.1 2.27.3.2.7 as Appendix K modifies it): primary recall to the designated level, alternate-level recall
# (the recall level set by the first initiating device to operate, 2.27.3.2.5) and the machine room/hoistway visual
# signal (the visual signal in the car, 2.27.3.1.6(h), from the machine-room detector or the pit detector, PIT_HD
# below), each within 3 ft of the controller (NFPA 72 21.2.4). The controller
# stands on the north wall beside the elevator's fused disconnect (DISC, above), on the side of it away from the door
# (RECALL_WALL: the side wall with no door; the door of P02 is in its east wall, that of P03 in its west wall), in the
# 2.7 ft of wall between two relays: one 0.6 ft from the disconnect and one 3.2 ft past it. The third relay is on that
# side wall, 2.9 ft from the north wall, under 3 ft from the controller's nearest corner for any controller over 2 in
# deep. All face into the room (start points 1 ft in from their wall, which on_wall moves back onto it; rot pi faces
# -y, pi/2 -x, -pi/2 +x). So the plan label of each relay sits beside it, in its room, clear of the door swing, of the
# smoke detector and its label in the middle of the room and of the other relay labels (3/32" text lines, 1.33 ft
# high and "RM" about 1.8 ft long at 1/8" = 1'-0", 6 points apart in a column and 12 on a line: annotate.py COL_GAP,
# SAME_GAP). Each room is too small for its tag, which sits outside with a leader in (annotate.py annot["rooms"]): in
# P03 through the east wall, past the third relay, with the relay over the leader and its label under it, as Revit
# draws the leader (from the side of the tag, about 0.5 ft under the tag point; level with the tag point, 3 ft from
# the north wall, the relay had the drawn leader through it). In a row of three on the north wall the labels had no
# room (the rooms are 9.2 and 9.4 ft wide; three labels on one line take about 9 ft) and were pushed off their relays,
# onto the door swing of P03 and out of P02; in a column on the side wall the end relays were over 3 ft from any
# controller beside the column, and two labels in P03 were pushed out into P01. The machine rooms need Group 2
# security only (Appendix K 2.7.3.4.2), so the relays may be there (2.27.3.2.7(c)). No shunt-trip relay: the machine
# rooms are not sprinklered (BC 3005.5), and the pit sprinklers need none (the module docstring: A17.1 2.8.3.3.2,
# 2.8.3.3.4). Waterflow also initiates recall (2.27.3.2.2), programmed at the FACP.
RECALL = ("primary recall (designated level)", "alternate level recall", "machine room/hoistway visual signal")
RECALL_WALL = {"P02": "west", "P03": "east"}
for _num, _n in (("P02", 1), ("P03", 2)):
    _lp = L.loops_xy(_num)[0]
    _s = 1.0 if RECALL_WALL[_num] == "east" else -1.0          # toward the side wall with no door
    _xs = max(p[0] for p in _lp) if _s > 0 else min(p[0] for p in _lp)
    _y1 = max(p[1] for p in _lp)
    _dx = next(d["x"] for d in POWER if d["kind"] == "DISC" and d["room"] == _num)
    _at = [(_dx + 0.6 * _s, _y1 - 1.0, math.pi), (_dx + 3.8 * _s, _y1 - 1.0, math.pi),
           (_xs - 1.0 * _s, _y1 - 2.9, _s * math.pi / 2)]
    for (_x, _y, _rot), _what in zip(_at, RECALL):
        fa("RM", "Parking", *on_wall("Parking", _x, _y, _rot, "RM"),
           f"control relay, elevator {_n} {_what}, within 3 ft of its controller (NFPA 72 21.2.4, 21.3.13)",
           rot=_rot, room=_num, elev=_n)
        assert len(FA[-1]["note"]) <= 120, FA[-1]["note"]

# The hoistway pits (ASME A17.1 2.27.3.2.1(c) as Appendix K modifies it: a recall detector in a hoistway that has
# sprinklers). Each hoistway of a hydraulic elevator holds combustible hydraulic fluid, so it has a sidewall sprinkler
# not more than 2 ft above its pit floor (NFPA 13 8.15.5.1, 8.15.5.2; the module docstring). Its recall detector is a
# heat detector in the pit: other automatic fire detection where smoke detection does not suit (NFPA 72 21.3.9), the
# pit being dusty and damp, by the oil of the jack, and open to the garage air through the hoistway doors. Weatherproof,
# being under the sprinkler's spray less than 48 in over the pit floor (as A17.1 2.8.3.3.4 has the elevator equipment
# there); fixed temperature 135 F, at least 20 F over the 100 F the pit may reach (NFPA 72 17.6.2.1: the ordinary
# class). It hangs on the east side wall of the pit (PIT_WALL), facing into it, PIT_HD_FT above the pit floor, at the
# sprinkler's height, 1.5 ft from the back wall (north), clear of the pit ladder by the door (the south wall), with
# room in the hoistway on the Parking plan for its label beside the hoistway's room tag. It is below the
# designated landing, so it recalls its elevator to the alternate level (2.27.3.2.3(c) as Appendix K modifies it) and
# lights the visual signal in the car (2.27.3.1.6(h)) through the relays above (sheetset.py writes the E-304 sequence
# of operation matrix from them). The pit floor is the bottom of the hoistway walls of the linked model (no pit slab
# is modeled; 6 ft below Parking): the device records it ("floor", ft) and its height over it ("off", ft), from which
# place.py mounts it and checks it, and the Parking fire alarm plan (E-302) looks down to it (sheetset.py: the view
# "bottom"). Added after the others, so their place.json keys (fa:<n>) stay; the amber strobes place.py adds after
# them move up by two (no key of theirs is fixed anywhere).
PIT_HD_FT = 2.0
PIT_WALL = {"E1": "east", "E2": "east"}


def pit_floor(num):
    """The pit floor of hoistway num: the lowest bottom of the walls of the linked model along its outline (their boxes
    within 1 ft of it), 3 ft or more below its lowest landing."""
    lp = L.loops_xy(num)[0]
    x0, x1 = min(p[0] for p in lp), max(p[0] for p in lp)
    y0, y1 = min(p[1] for p in lp), max(p[1] for p in lp)
    zs = [w["bbox"][0][2] for w in GLAZ["walls"]
          if w["bbox"][1][0] > x0 - 1.0 and w["bbox"][0][0] < x1 + 1.0 and w["bbox"][1][1] > y0 - 1.0 and
          w["bbox"][0][1] < y1 + 1.0]
    low = min(D.LEVEL_ELEV[s["level"]] for s in ARCH["specialty"] if s["family"].startswith("Elevator Door") and
              min(("E1", "E2"), key=lambda e: math.hypot(ROOMS[e]["pt"][0] - s["loc"]["pt"][0],
                                                         ROOMS[e]["pt"][1] - s["loc"]["pt"][1])) == num)
    assert zs and min(zs) < low - 3.0, f"hoistway {num}: no pit below its lowest landing"
    return round(min(zs), 4), low


for _num in ("E1", "E2"):
    _lp = L.loops_xy(_num)[0]
    _pf, _low = pit_floor(_num)
    # on the plan of the lowest landing's level (Parking), whose walls are the pit's
    _lvl = next(lv for lv, z in D.LEVEL_ELEV.items() if abs(z - _low) < 1e-3)
    _s = 1.0 if PIT_WALL[_num] == "east" else -1.0
    _xw = max(p[0] for p in _lp) if _s > 0 else min(p[0] for p in _lp)
    _yb = max(p[1] for p in _lp)                    # the back wall: the hoistway doors are in its south wall
    _rot = _s * math.pi / 2                         # its front away from the side wall, into the pit
    fa("HD", _lvl, *on_wall(_lvl, _xw - 1.0 * _s, _yb - 1.5, _rot, "HD"),
       f"heat detector, weatherproof, 135 F, elevator {_num[1]} hoistway pit, {PIT_HD_FT * 12:.0f} in above its floor: "
       "recall (ASME A17.1 2.27.3.2.1(c))", rot=_rot, elev=int(_num[1]), pit=_num, floor=_pf, off=PIT_HD_FT)
    assert len(FA[-1]["note"]) <= 120, FA[-1]["note"]
PIT_HD = [f for f in FA if f.get("pit")]

# street level: retail perimeter receptacles every 15 ft, kept 2 ft along the wall from the store's panel (one was
# drawn on top of RP-109); cafe and kitchen
for num in ("105", "108", "109"):
    panel = next(t["panel_xy"] for t in D.TENANT if t["panel"] == f"RP-{num}")
    for x, y, a in perim(num, 15.0, 1.0):
        x, y = clear_of(num, x, y, a, [panel])
        pw("DUP", ROOMS[num]["level"], x, y, f"RP-{num}", "duplex receptacle", num)
# cafe 101: on the dining-room walls (perim: not on the stair, in the restroom corridor, at the doors or behind the
# counter, display case and back bar), 2 ft clear of the panel
kp101 = next(t["panel_xy"] for t in D.TENANT if t["panel"] == "KP-101")
for x, y, a in perim("101", 12.0, 1.0, avoid=[kp101]):
    pw("DUP", ROOMS["101"]["level"], x, y, "KP-101", "duplex receptacle, dining", "101")
# Cafe Kitchen 102 and its Type I hood (design.HOOD: the whole west alcove; E-202 note). Kitchen equipment connection
# boxes stand on the points of a 5 ft walk round the room, 2 ft out from the walls (all of them: off_walls), in list
# order; the kitchen receptacles on every other point of an 8 ft walk, 1 ft out. The hood decides three things:
#  * the cook line under it (design.HOOD_LINE, K1 to K4) takes the walk points under the hood, in walk order, and only
#    the cook line is under it: no other connection and no receptacle (the hood's fire-extinguishing system shuts off
#    the power under it, E-202 note);
#  * the dishwasher K5 is at the ware-washing counter (design.WARE_WASH), not under the hood;
#  * nothing stands on the floor in front of the hood controls on the west wall beside the alcove (design.HOOD_CTRL:
#    the release cabinet, the hood control panel and the appliance contactors, their 3 ft of working space).
# The hood exhaust fan K10, the make-up air unit K11 and the walk-in condensing unit K8 are not in the kitchen: they
# stand on the roof over it (design.KITCHEN_ROOF; E-202 kitchen roof equipment note). Each still holds the walk point
# of its place in the list (kx), unused, so the connections after it keep theirs. The walk-in evaporator K9 is a
# junction box on the kitchen wall nearest its walk point, design.K9_OFF above the floor.
# Every other connection keeps the walk point of its place in the list where that point is fit for it (kx_fit: 2 ft
# clear of the walls, out of the hood and the controls' space, KX_GAP or more from the kitchen receptacles that stay),
# else it takes the first fit walk point that no connection has, in walk order (K6, whose point is in front of the
# controls, goes to the east end of the north counter run). Then each receptacle point under the hood or in front of
# the controls moves to a point of a 4 ft walk (1 ft out, as the 8 ft one) that is out of them, KX_GAP or more from
# every connection, RECEPT_GAP or more from the other receptacles, with no wall nearer than its own (off_corner) and
# not on a wall the kitchen shares with another room (shared_wall: the cafe's CO detector and strobe are on the far
# face of the south partition, and a receptacle back to back with them crowds their symbols); over a counter where
# there is one; the one farthest from the receptacles already placed (the two under the hood went to the north counter
# run). The receptacles keep their order, so their device numbers stay.
def in_box(x, y, b):
    return b[0] <= x <= b[2] and b[1] <= y <= b[3]


HOOD_BOX = D.HOOD["box"]
KX_GAP = 1.5           # ft between a kitchen connection box and a kitchen receptacle (the points here, before the snap)
RECEPT_GAP = 3.0       # ft between two kitchen receptacles, a moved one and the others
KITCHEN_COUNTERS = D.CASEWORK["102"]
_kx_walk = []          # 5 ft walk: (x, y) 2 ft clear of the walls, or None where off_walls finds no such point
for _x, _y, _a in perim("102", 5.0, 2.0, over_casework=True):
    _kx_walk.append(off_walls("102", _x, _y, 2.0, quiet=True))
_kr_walk = [(_x, _y) for _x, _y, _a in perim("102", 8.0, 1.0, over_casework=True)]


def at_counter(x, y):
    """True where a kitchen receptacle at (x, y) is at a counter: its wall point within 0.25 ft of KITCHEN_COUNTERS."""
    wx, wy = wall_point("102", x, y)
    return any(x0 - 0.25 <= wx <= x1 + 0.25 and y0 - 0.25 <= wy <= y1 + 0.25 for x0, y0, x1, y1 in KITCHEN_COUNTERS)


def kitchen_clear(x, y):
    """True where a kitchen device point is out of the hood and of the floor in front of the hood controls."""
    return not in_box(x, y, HOOD_BOX) and not in_box(x, y, D.HOOD_CTRL)


def shared_wall(x, y):
    """True where the kitchen wall behind a receptacle at (x, y) is shared with another room: the floor 1.5 ft past
    the face of that wall (wall_point) is a room of the level other than 102."""
    import lighting as L
    wx, wy = wall_point("102", x, y)
    d = math.hypot(wx - x, wy - y)
    if d < 1e-6:
        return False
    r = L.room_at(ROOMS["102"]["level"], wx + (wx - x) / d * 1.5, wy + (wy - y) / d * 1.5)
    return r is not None and r != "102"


def off_corner(x, y):
    """True where a walk point 1 ft out from its wall has no other wall nearer (the point beside the pier at the east
    end of the north counter run is on the pier's face, where place.py would snap the receptacle round the corner)."""
    wx, wy = wall_point("102", x, y)
    return math.hypot(wx - x, wy - y) >= 0.95


_kr0 = _kr_walk[::2]
kr = [p for p in _kr0 if kitchen_clear(*p)]          # the receptacles that stay; the moved ones join after the Ks


def kx_fit(i):
    p = _kx_walk[i]
    return p is not None and kitchen_clear(*p) and all(math.hypot(p[0] - r[0], p[1] - r[1]) >= KX_GAP for r in kr)


_tags = [k[0] for k in D.KITCHEN + D.KITCHEN_OTHER]
_under = [i for i, p in enumerate(_kx_walk) if p is not None and in_box(*p, HOOD_BOX)]
assert len(_under) >= len(D.HOOD_LINE), f"{len(_under)} walk points under the hood of 102 for {D.HOOD_LINE}"
kx = dict(zip(D.HOOD_LINE, (_kx_walk[i] for i in _under)))
kx.update(D.WARE_WASH)


def _kx_taken(i):
    return any(math.hypot(_kx_walk[i][0] - q[0], _kx_walk[i][1] - q[1]) < 0.5 for q in kx.values())


for _j, _t in enumerate(_tags):            # its own point, where that is fit
    if _t not in kx and _j < len(_kx_walk) and kx_fit(_j) and not _kx_taken(_j):
        kx[_t] = _kx_walk[_j]
for _t in _tags:                            # else the first fit walk point no connection has
    if _t not in kx:
        _i = next((i for i in range(len(_kx_walk)) if kx_fit(i) and not _kx_taken(i)), None)
        assert _i is not None, f"no fit point of the 5 ft walk of kitchen 102 for {_t}"
        kx[_t] = _kx_walk[_i]
assert all(in_box(*kx[t], HOOD_BOX) == (t in D.HOOD_LINE) for t in _tags), \
    "the cook line, and only the cook line, is under the hood of kitchen 102"
# the receptacles that move, in their order on the 8 ft walk
_kr4 = [(_x, _y) for _x, _y, _a in perim("102", 4.0, 1.0, over_casework=True)]
_kr_out = []
for _p in _kr0:
    if kitchen_clear(*_p):
        _kr_out.append(_p)
        continue
    _placed = [q for q in _kr0 if kitchen_clear(*q)] + [q for q in _kr_out if q not in _kr0]
    _pool = [q for q in _kr4 if kitchen_clear(*q) and not shared_wall(*q) and off_corner(*q)
             and all(math.hypot(q[0] - k[0], q[1] - k[1]) >= KX_GAP for k in kx.values())
             and all(math.hypot(q[0] - r[0], q[1] - r[1]) >= RECEPT_GAP for r in _placed)]
    _pool = [q for q in _pool if at_counter(*q)] or _pool
    assert _pool, "no point of the 4 ft walk of kitchen 102 for a receptacle out of the hood and its controls' space"
    _kr_out.append(max(_pool, key=lambda q: min((math.hypot(q[0] - r[0], q[1] - r[1]) for r in _placed),
                                                 default=0.0)))
kr = _kr_out
for tag, desc, va, poles, brk in D.KITCHEN:
    # the cook line under the hood: each on a shunt-trip breaker of KP-101 (panels.py, E-202 note); the dishwasher
    # on Class A GFCI protection (panels.py, NEC 422.5(A)(7))
    st = (", shunt trip" if tag in D.HOOD_LINE else
          ", Class A GFCI (422.5(A)(7))" if "dishwasher" in desc.lower() else "")
    pw("JBOX", ROOMS["102"]["level"], *kx[tag], "KP-101", f"{tag} {desc}: {va / 1000:.1f} kW, {brk} A {poles}-pole{st}",
       "102")
for tag, desc, va, poles, brk, note in D.KITCHEN_OTHER:
    if tag in D.KITCHEN_ROOF:
        # on the roof over the kitchen (R2), an equipment connection as the roof heat pumps are, with its lockable
        # disconnect within sight (E-202 note); room 102, the room it serves
        pw("JBOX", D.KITCHEN_ROOF_LEVEL, *D.KITCHEN_ROOF[tag], "KP-101",
           f"{tag} {desc} (roof), with disconnect: {va / 1000:.1f} kVA, {brk} A {poles}-pole", "102")
        continue
    x, y = kx[tag]
    kw, where = {}, ""
    if tag == "K9":
        # the walk-in evaporator: a junction box on the kitchen wall nearest its walk point, facing the room (place.py
        # keeps a box with a facing on its wall), K9_OFF above the floor, clear of the counters; the architectural
        # model has no walk-in (hood RFI of COORD-01). Its walk point stays in kx, so the receptacles keep their spacing
        wx, wy = wall_point("102", x, y)
        kw = dict(off=D.K9_OFF, rot=round(math.atan2(-(x - wx), y - wy), 5) + 0.0)
        x, y, where = wx, wy, f", box +{D.K9_OFF * 12:.0f} in"
    pw("JBOX", ROOMS["102"]["level"], x, y, "KP-101",
       f"{tag} {desc}: {va / 1000:.1f} kVA, {brk} A {poles}-pole{where}", "102", **kw)
# kitchen receptacles (GFCI, 210.8(B)(2)). Those on a wall with a counter or work table of the linked model in front
# of them go above it at +44 in (E-701 detail 2: receptacle above counter); at the +18 in default they sat under the
# counters and sinks, which hid part of their symbols on E-202 (the receptacles behind the sinks on the north wall).
# The others (the north face of the core, the east wall) have no counter and stay at +18 in. KITCHEN_COUNTERS: plan
# boxes (x0, y0, x1, y1) of the north counter and sink run and the two south work tables, read from the linked model
# on E-202 (the export has no casework: design.CASEWORK); a receptacle is at a counter when its wall point is within
# 0.25 ft of one.
for x, y in kr:
    if at_counter(x, y):
        pw("GFCI", ROOMS["102"]["level"], x, y, "KP-101",
           "GFCI duplex, kitchen, +44 in above the counter (210.8(B)(2))", "102", off=round(44 / 12, 3))
    else:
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

# typical residential floor L4: per-unit receptacles at 12 ft on the walls (210.52(A)), panel, HRU/ERV.
# The unit rooms take in the bathrooms. In 404, 406, 409 and 410 the bathroom is on the unit's outside walls, so the
# wall receptacles skip it (BATH, x0, y0, x1, y1 from the walls on E-204): a bathroom outlet is GFCI (210.8(A)(1)),
# on the 20 A bathroom circuit (210.11(C)(3)) and clear of the shower (406.9(C)). Each bathroom gets one GFCI
# receptacle on that circuit (BATH_REC: x, y, facing, inches above the floor to the center), on the mirror wall,
# within 3 ft of each basin (210.52(D)) and more than 3 ft from the shower: beside the mirror at +44 in. In the
# two-basin bathrooms of 403, 405, 407 and 408 (BASIN2) a receptacle beside the 54 in mirror reaches only one basin,
# and on the shower side it is within 3 ft of the shower, so the receptacle goes between the basins. The mirror comes
# down to +42 in, so it is mounted horizontally above the backsplash, below the mirror, at +40 in (a 34 in vanity
# with a 4 in backsplash; power note 5 on the plans).
BATH = {"404": (-39.12, 9.26, -30.20, 18.21), "406": (-15.50, 9.26, -5.25, 18.61),
        "409": (57.98, -7.38, 69.20, 2.24), "410": (41.74, 9.26, 50.66, 18.21)}
BATH_REC = {"403": (-35.48, -10.66, 0.0, 40), "405": (-9.13, -10.66, 0.0, 40), "407": (17.85, -10.66, 0.0, 40),
            "408": (27.69, 21.66, math.pi, 40), "404": (-30.20, 10.2, math.pi / 2, 44),
            "406": (-12.40, 9.26, 0.0, 44), "409": (57.98, 0.8, -math.pi / 2, 44),
            "410": (50.66, 10.2, math.pi / 2, 44)}
BASIN2 = ("403", "405", "407", "408")
for num in ("403", "404", "405", "406", "407", "408", "409", "410"):
    b = BATH.get(num)
    u = next(u for u in D.UNITS if u["number"] == num)
    for x, y, a in perim(num, 12.0, 1.0, drop=[b] if b else (), avoid=[u["panel_xy"]]):
        pw("DUP", "L4", x, y, f"U-{num}", "duplex receptacle, AFCI/TR (210.12, 406.12)", num)
    x, y, rot, h = BATH_REC[num]
    how = ", between the basins, horizontal" if num in BASIN2 else ""
    pw("GFCI", "L4", x, y, f"U-{num}", f"GFCI duplex receptacle, TR, bathroom{how}, +{h} in (210.8(A)(1), "
       "210.11(C)(3), 210.52(D))", num, rot=round(rot, 5), off=round(h / 12, 3), ckt="Bathroom receptacles")
    pw("PANEL", "L4", u["panel_xy"][0], u["panel_xy"][1], f"U-{num}", f"unit panel U-{num}, {u['panel_bus']} A", num)
for e in HVAC["mech_equipment"]:
    if e["level"] == "L4":
        x, y, z = e["loc"]["pt"]
        mark = e["params"]["Mark"][1]
        num = mark.replace("HRU", "")[:3]
        circ = f"U-{num}" if num.startswith("4") and num != "401" else "OP-401"
        pw("JBOX", "L4", x, y, circ, f"{mark} heat-recovery ventilator connection, 120 V 15 A", num)

# Unit 405 (enlarged unit plan E-204.2): an outlet or connection for every appliance and equipment circuit of its panel,
# at the equipment, each on its scheduled circuit (ckt, panels.py). The other L4 units are as unit 405 at their own
# appliances, on their own panels (E-204 note); their circuits stay schedule loads. Positions are from the linked
# models as E-204 shows them:
#  - kitchenette, along the east face of the core partition (x -2.073, family +Y faces +x), counter 36 in high, front
#    at about x 0 (architectural specialty equipment): refrigerator y -3.23 to -5.19, dishwasher -5.19 to -7.19, sink
#    of the kitchenette x -1.80 to -0.30, y -7.6 to -9.1, cooktop x -2.01 to -0.09, y -9.52 to -11.60;
#  - combination washer/dryer (24 in) in the north-west corner of the bathroom, against the west core wall (face
#    x -13.906), y -2.57 to -4.57;
#  - water heater of the plumbing model (mark 17) on the south wall (face y -4.26) of the closet off the entry,
#    x -5.13 to -3.63, 3.9 to 6.5 ft above the floor; its connection box is on that wall above it, facing into the
#    closet, at +84 in, in the middle of the closet (x -5.68 to -2.48), where its tag fits inside the closet. The
#    plumbing model's heater there is a 0.6 gal tankless family; the circuit is the design basis, a 50 gal heat-pump
#    water heater with a 4.5 kW element (design.py DU_APPL), and E-204 note 8 says so;
#  - not in the HVAC model: the heat-pump air handler, placed in the closet south of the shower (x -5.68 to -2.68,
#    y -10.85 to -9.27, open to the south), its connection in the south half so that its tag fits in the closet below
#    the shower partition (y -9.27 to -8.67); and the ERV, placed above the bathroom ceiling where HRU403 and HRU407
#    are in units 403 and 407 (same core: x -12.75 to -9.37, y -8.09 to -3.40 here), its junction box far enough
#    south that its tag clears the end of the washer-alcove partition (y -5.24 to -4.84).
# Countertop (210.52(C)): the counter behind the sink and the cooktop is not wall space, both standing within 12 in of
# the wall (210.52(C)(1) exception), nor is the 5 in between them (under 12 in). The one wall space, the 29 in from
# the refrigerator to the sink, above the dishwasher, gets a GFCI receptacle on each small-appliance circuit
# (210.52(B)(3)): every point within 24 in of one (210.52(C)(1)), at +44 in, 8 in above the counter (210.52(C)(3)).
# The dishwasher is cord-and-plug connected, its receptacle in the sink base beside it (422.16(B)(2): the space
# adjacent to the dishwasher's), with the disposer's; the cooktop is hardwired from a junction box in its base
# cabinet. The refrigerator, dishwasher, disposer and microwave receptacles are within 6 ft of the sink but not
# readily accessible, so their GFCI protection is at the panel (210.8(A)(7), 210.8(D); design.py
# unit_branch_circuits). The wall outlets are spaced so that each tag of E-204.2 sits beside its own symbol. A device
# given a facing is on a wall (place.py marks it, annotate.py facing): the cooktop box, between the disposer and
# microwave receptacles, is on the wall in their row, turned to face the kitchen as they do, and the water heater box
# faces into its closet, so their tags go on the room side.
K_WALL, L_WALL, FACE_E = -2.073, -13.906, -math.pi / 2
UNIT_APPL = {"405": [
    # kind, x, y, facing (rotation, on a wall; None: a free-standing box, rotation 0), inches above the floor,
    # scheduled circuit, note (place.py keeps 120 characters)
    ("DUP", K_WALL, -4.20, FACE_E, 44, "Refrigerator", "refrigerator receptacle behind the refrigerator, +44 in; "
                                                       "GFCI at the panel (210.8(A)(7))"),
    ("GFCI", K_WALL, -5.40, FACE_E, 44, "Kitchen countertop SA 1", "GFCI receptacle, TR, countertop, +44 in "
                                                                     "(210.52(B)(3), 210.52(C))"),
    ("GFCI", K_WALL, -6.70, FACE_E, 44, "Kitchen countertop SA 2", "GFCI receptacle, TR, countertop, +44 in "
                                                                     "(210.52(B)(3), 210.52(C))"),
    ("DUP", K_WALL, -7.70, FACE_E, 12, "Dishwasher", "dishwasher receptacle in the sink base beside it, +12 in "
                                                     "(422.16(B)(2)); GFCI at the panel (210.8(D))"),
    ("DUP", K_WALL, -8.90, FACE_E, 12, "Food waste disposer", "disposer receptacle in the sink base, +12 in, wall "
                                                              "switch at the counter; GFCI at the panel (210.8(A)(7))"),
    ("DUP", K_WALL, -11.00, FACE_E, 72, "Microwave and hood combination", "microwave/hood receptacle in the cabinet "
                                                                          "above, +72 in (422.16(B)(4)); GFCI at the "
                                                                          "panel"),
    ("EQ", K_WALL + 0.27, -9.75, FACE_E, 18, "Electric range (induction)", "induction cooktop 9.6 kW 208 V, hardwired, "
                                                                         "junction box in the base cabinet, +18 in; "
                                                                         "breaker lock-off (422.31(B))"),
    ("GFCI", L_WALL, -3.00, FACE_E, 44, "Laundry (washer)", "washer receptacle behind the washer/dryer, +44 in "
                                                            "(210.8(A)(10), 210.52(F))"),
    ("SP", L_WALL, -4.05, FACE_E, 44, "Clothes dryer", "dryer receptacle 30 A 125/250 V 3-pole 4-wire grounding, "
                                                       "NEMA 14-30R, +44 in; 2-pole GFCI breaker (210.8(A)(10))"),
    ("EQ", -4.00, -3.99, 0.0, 84, "Heat-pump water heater", "water heater connection, design basis 50 gal heat pump, "
                                                            "4.5 kW element, +84 in; breaker lock-off (422.31)"),
    ("EQ", -4.18, -10.55, None, 60, "Heat pump air handler", "heat-pump air handler in the closet (not in the HVAC "
                                                             "model), disconnect switch at the unit"),
    ("JBOX", -10.50, -6.40, None, 108, "Smoke/CO alarms, ERV", "ERV junction box above the bathroom ceiling (ERV not "
                                                               "in the HVAC model)"),
]}
# the appliances each outlet or connection serves, as the architectural model places them in the unit (a changed
# export shows up here): (family, x, y of the device, slack ft, True: inside the family's box, False: outside it).
# The dishwasher receptacle is beside the dishwasher, not behind it (422.16(B)(2)).
APPL_CHECK = {"405": [("Refrigerator", K_WALL, -4.20, 0.3, True), ("Dishwasher", K_WALL, -5.40, 0.3, True),
                      ("Dishwasher", K_WALL, -6.70, 0.3, True), ("Dishwasher", K_WALL, -7.70, 0.3, False),
                      ("Kitchenette - Medium", K_WALL, -7.70, 0.3, True),
                      ("Kitchenette - Medium", K_WALL, -8.90, 0.3, True),
                      ("Cook Top-4 Unit2", K_WALL, -11.00, 0.3, True),
                      ("Cook Top-4 Unit2", K_WALL + 0.27, -9.75, 0.0, True),
                      ("Washer_Dryer_Combo", L_WALL, -3.00, 0.3, True),
                      ("Washer_Dryer_Combo", L_WALL, -4.05, 0.3, True)]}
for num, rows in UNIT_APPL.items():
    u = next(u for u in D.UNITS if u["number"] == num)
    lvl = u["level"]
    loops = L.loops_xy(num)
    mine = [s for s in ARCH["specialty"] if s["level"] == lvl and
            L.inside(np.array([s["loc"]["pt"][0]]), np.array([s["loc"]["pt"][1]]), loops)[0]]
    for fam, x, y, slack, want in APPL_CHECK.get(num, []):
        boxes = [s["bbox"] for s in mine if s["family"] == fam]
        assert boxes, f"unit {num}: no {fam} in the architectural model"
        hit = any(b[0][0] - slack <= x <= b[1][0] + slack and b[0][1] - slack <= y <= b[1][1] + slack for b in boxes)
        assert hit == want, f"unit {num}: ({x}, {y}) is no longer {'at' if want else 'beside'} the {fam} of the " \
                            f"architectural model"
    for kind, x, y, rot, h, ckt, note in rows:
        assert len(note) <= 120, f"unit {num} {ckt}: note over the 120 characters place.py keeps"
        kw = dict(off=round(h / 12.0, 3), ckt=ckt)
        if rot is not None:
            kw["rot"] = round(rot, 5)
        pw(kind, lvl, x, y, u["panel"], note, num, **kw)

# Sinks (210.8(A)(7)): a receptacle installed within 6 ft of the top inside edge of a sink bowl is GFCI protected, the
# distance measured along the shortest path an appliance cord would follow without piercing a wall (210.8). The unit
# sink is part of the "Kitchenette - Medium" family: SINK_BOWL is its bowl's top inside edge in the family's own
# coordinates (E-204.2, unit 405: x -1.57 to -0.40, y -9.02 to -7.69). The cord path is taken as the straight line from
# the receptacle to the nearest point of that edge on the counter (36 in) where no wall stands between them (wall
# faces of export_glazing.json); behind a wall the cord path is longer. In a unit drawn with its appliances
# (UNIT_APPL), a general receptacle in that zone is a kitchen wall receptacle: it joins the small-appliance circuit
# with fewer outlets (210.52(B)(1)), whose breaker is GFCI (design.py). The check after it covers every unit.
GLZ = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))
LEVEL_FT = {lv["name"]: lv["elevation"] for lv in GLZ["levels"]}
SINK_BOWL = (0.48, -1.67, 1.81, -0.50)
COUNTER_FT = 3.0
RECEPTACLES = ("DUP", "GFCI", "CDUP", "SP")
SINK_NOTE = ("duplex receptacle, TR, small-appliance circuit (210.52(B)(1)); GFCI at the panel, sink within 6 ft "
             "(210.8(A)(7))")
assert len(SINK_NOTE) <= 120, "SINK_NOTE over the 120 characters place.py keeps"


def wall_faces(level, z=COUNTER_FT):
    """Both faces of every wall standing at z ft above the level, as segments (export_glazing.json)."""
    out = []
    for w in GLZ["walls"]:
        zb = LEVEL_FT.get(w["level"], 0.0) + (w.get("base_offset") or 0.0)
        if not zb <= LEVEL_FT[level] + z <= zb + (w.get("height") or 0.0):
            continue
        (xa, ya, _), (xb, yb, _) = w["pts"][0], w["pts"][-1]
        ln = math.hypot(xb - xa, yb - ya)
        if ln < 1e-6:
            continue
        nx, ny, h = -(yb - ya) / ln, (xb - xa) / ln, w["width"] / 2
        out += [((xa + nx * h, ya + ny * h), (xb + nx * h, yb + ny * h)),
                ((xa - nx * h, ya - ny * h), (xb - nx * h, yb - ny * h))]
    return out


def crosses(p, q, a, b):
    def side(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    return (side(a, b, p) > 0) != (side(a, b, q) > 0) and (side(p, q, a) > 0) != (side(p, q, b) > 0)


def sink_bowls(num, level):
    """Top inside edges of the kitchenette sink bowls in unit num: [(x0, y0, x1, y1)]."""
    loops = L.loops_xy(num)
    out = []
    for s in ARCH["specialty"]:
        px, py = s["loc"]["pt"][0], s["loc"]["pt"][1]
        if s["family"] != "Kitchenette - Medium" or s["level"] != level or \
                not L.inside(np.array([px]), np.array([py]), loops)[0]:
            continue
        c, n = math.cos(s["loc"].get("rot", 0.0)), math.sin(s["loc"].get("rot", 0.0))
        pts = [(px + c * x - n * y, py + n * x + c * y) for x in SINK_BOWL[0::2] for y in SINK_BOWL[1::2]]
        out.append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)))
    return out


def near_sink(d, bowls, faces):
    """True where receptacle d (devices.json; a perimeter receptacle goes on the wall at its nearest boundary point,
    as place.py snaps it) is within 6 ft of a sink bowl by the cord path above."""
    x, y = (d["x"], d["y"]) if "rot" in d else wall_point(d["room"], d["x"], d["y"])
    for x0, y0, x1, y1 in bowls:
        qx, qy = min(max(x, x0), x1), min(max(y, y0), y1)
        ln = math.hypot(qx - x, qy - y)
        if math.hypot(ln, COUNTER_FT - d.get("off", 1.5)) >= 6.0:
            continue
        # the receptacle is on a wall face: the path starts just off it and ends just short of the bowl edge
        ux, uy = ((qx - x) / ln, (qy - y) / ln) if ln > 1e-6 else (0.0, 0.0)
        p, q = (x + ux * 0.05, y + uy * 0.05), (qx - ux * 0.05, qy - uy * 0.05)
        if not any(crosses(p, q, a, b) for a, b in faces):
            return True
    return False


for u in D.UNITS:
    num, p = u["number"], u["panel"]
    bowls = sink_bowls(num, u["level"])
    mine = [d for d in POWER if d["circuit"] == p and d["kind"] in RECEPTACLES and d["room"] == num and
            d["level"] == u["level"]]          # the sinks of the unit story (not a loft story above them)
    if not bowls or not mine:
        continue
    faces = wall_faces(u["level"])
    ckts = {c["desc"]: c for c in D.unit_branch_circuits(u)}
    sa = sorted(c for c in ckts if c.startswith("Kitchen countertop SA"))
    for d in mine:
        if num in UNIT_APPL and d["kind"] == "DUP" and not d.get("ckt") and near_sink(d, bowls, faces):
            n_on = {c: sum(1 for e in POWER if e["circuit"] == p and e.get("ckt") == c) for c in sa}
            d["ckt"] = min(reversed(sa), key=n_on.get)
            d["note"] = SINK_NOTE
    bare = [d for d in mine if near_sink(d, bowls, faces) and d["kind"] != "GFCI" and
            "GFCI" not in ckts.get(d.get("ckt"), {}).get("prot", "")]
    assert not bare, f"unit {num}: receptacles within 6 ft of the sink without GFCI protection (210.8(A)(7)): " + \
        ", ".join(f"({d['x']}, {d['y']})" for d in bare)

# The loft story of unit 405 (lofts.DRAWN; E-204.3), on L5 above the loft floor (L5 -2'-4"), last in the list so the
# other devices keep their keys: receptacles spaced evenly along its floor line (lofts.FLOOR_LINE, from the top of the
# stair round to it again), as few as keep every point of the line within 6 ft of one (210.52(A)(1)). On a wall, a
# duplex on the wall face, 18 in to its center; along the
# guard at the open edge of the loft floor, which is wall space (210.52(A)(2)(3)), a floor box 1 ft in from the guard,
# within the 18 in that lets a floor receptacle count (210.52(A)(3)), moved along the guard as little as keeps it
# lofts.BEAM_CLEAR off the line of every beam under the floor (lofts.beams). Tamper resistant (406.12), AFCI
# (210.12(A)); they make the unit's "Receptacles 405 loft" circuits (panels.py).
import lofts as LF  # noqa: E402
LOFT_REC_FT = 1.5       # ft above the loft floor to the center of a wall receptacle (DEV_MAP "DUP" in place.py)


def loft_box(num, s):
    """Plan point of a floor box 1 ft in from the guard at s ft along the floor line of the loft of unit num."""
    x, y, _, (ux, uy) = LF.at_line(num, s)
    return x + uy * 1.0, y - ux * 1.0


for num in LF.DRAWN:
    f = LF.FLOORS[num]
    lz = D.LEVEL_ELEV[f["level"]]
    line = LF.floor_line(num)
    total = sum(sg[-1] for sg in line)
    n = math.ceil(total / 12.0)
    at = [total / n * (k + 0.5) for k in range(n)]
    beams = LF.beams(num)
    for k, s in enumerate(at):
        if LF.at_line(num, s)[2] == "wall":
            continue
        s2 = next((s + d for d in sorted({j * 0.01 * g for j in range(301) for g in (1, -1)}, key=lambda d: (abs(d), d))
                   if 0.0 <= s + d <= total and LF.at_line(num, s + d)[2] == "guard" and
                   min(LF.seg_dist(*loft_box(num, s + d), a, b) for a, b in beams) >= LF.BEAM_CLEAR), None)
        assert s2 is not None, f"loft {num}: no floor box spot clear of the beams near {s:.2f} ft along the floor line"
        at[k] = round(s2, 2)
    probe = [k * 0.25 for k in range(int(total / 0.25) + 1)] + [total]
    assert max(min(abs(p - a) for a in at) for p in probe) <= 6.0, \
        f"loft {num}: floor line point over 6 ft from a receptacle"
    for s in at:
        x, y, edge, (ux, uy) = LF.at_line(num, s)
        nx, ny = uy, -ux                    # toward the loft: right of the line's direction
        if edge == "wall":
            pw("DUP", f["level"], x, y, f"U-{num}",
               "duplex receptacle, AFCI/TR, loft story (210.12, 406.12, 210.52(A))", num,
               rot=round(math.atan2(-nx, ny), 5), off=round(f["z"] + LOFT_REC_FT - lz, 4))
        else:
            pw("FBOX", f["level"], x + nx * 1.0, y + ny * 1.0, f"U-{num}",
               "floor box, duplex receptacle, AFCI/TR, loft story, within 18 in of the guard (210.52(A)(2)(3), (A)(3))",
               num, off=round(f["z"] - lz, 4))

# -----------------------------------------------------------------------------------------------
# Sign outlets at the tenant entrances (NEC 600.5(A)) and the show-window receptacles of the stores (210.62)
# -----------------------------------------------------------------------------------------------
# 600.5(A) (2020 NEC; the 2025 NYC EC amends only 600.1 and 600.3 of Article 600): each commercial occupancy accessible
# to pedestrians has at least one outlet for sign or outline lighting, in an accessible location, at each entrance to
# each tenant space, on a branch circuit of 20 A or more that supplies no other load. Service hallways and corridors
# are not accessible to pedestrians, and no outlet is required at an entrance for deliveries or at a service corridor
# or hallway intended for service personnel or employees only. Every tenant panel has that circuit (panels.py, "Sign
# outlet (600.5(A))", continuous by 600.5(C)); these are its outlets, which panels.joined() puts on it. The doors of a
# tenant space (tenant_doors) are the doors with a room of the space on the door's own story SIDE_OUT ft from the door
# point on one side and none of its rooms on the other (door_sides), less the doors into its pockets (the rooms behind
# its own doors that have no room element, design.TENANT: the toilet rooms, closet 101A, the room behind kitchen door
# 102A). door_use() sorts them by one rule:
#   exit      a door into a stair: the exit into the exit stair (S13 to S15 of the offices), not an entrance;
#   entrance  an exterior door at street level that is glazed (a storefront door in the curtain wall, a door with lites)
#             or opens onto an outdoor public space of the site (Occupancy "Outdoor Public": cafe door 101D onto pocket
#             park 104);
#   service   a flush exterior door at street level that does not: a delivery and staff door (the rear doors 105C, 108E
#             and 109D on the north side), exempt by the last sentence of 600.5(A);
#   balcony   an exterior door above the street that does not open onto an outdoor public space: onto the balcony slab
#             of the space (301A, 401C), not a way in;
#   entrance  any other door: onto the floor corridor that visitors use, not a service corridor (the office suite doors
#             301B, 401A and 501A; design.py).
# An elevator landing (elevator_entrances) is an entrance of the tenant space it opens straight into, with no door or
# lobby between, when the elevator also stops outside that space: it brings people in from its other stops, as a door
# from a corridor does. Elevator E1 stops at the garage, its Block 35 street-level lobby (door S11B from pocket park
# 104), the green roof and, inside tenant spaces, at mezzanine dining 200 of the cafe (M1; for the mezzanine the only
# way in from outside the cafe) and offices 301, 401 and 501. E2 opens onto the garage, residential lobby 106, the
# floor corridors and the green roof, none of them in a tenant space. An elevator that stops only inside one tenant
# space is that space's own lift, not an entrance. The landing's room is the room on its side of the hoistway wall
# whose floor is the floor of the landing (floor_rooms: 200 is a room of L2 set down to M1).
# Each entrance gets one outlet: a junction box (SNW Load Connection "Junction box", BODY_H high) on the inside face of
# the wall over the door, clear of the wall band of the linked plan (walls.clear_of_walls, as place.py off_wall), at the
# height mount() finds: on what is solid behind it (backing: a wall of the linked model, or a curtain wall less its
# glazed, empty and door panels, that is its frames and solid panels), its bottom SIGN_ABOVE over the door head or as
# near that as the backing lets it be, never below the door head; else hung from what is over it, its top at the
# ceiling of the model there ("ceiling") or at the underside of the deck or beam of a room open to the structure
# ("structure"). It stays under what is over it (lid_over), its body clear of the linked ducts and pipes by
# overhead.MEP_CLEAR (mount), and its bottom EXIT_CLEAR over the top of the door's exit sign where that is under it in
# plan (lighting.json exit_signs, EXIT_GAP around the box); where no height on the backing does all that, it moves
# along the wall in SLIDE_STEP steps, still over the door, and it hangs from what is over it only where no step has
# backing for it. The walls over the office and cafe doors take it SIGN_ABOVE over the door head.
# The storefront doors are set back in their entry recesses, in a curtain wall whose frame tops out a few inches over
# them, under the recess roof: the box is on that head frame over the door, its bottom at the door head, beside the
# exit sign over the door (108C, 108D, 109A), or, where the frame is too short for it, hung from the structure of the
# store over the door beside its exit sign (105D: the store is open to the structure, LTG-01). An accessible location
# at the entrance, where a sign over it is fed. At an elevator landing the box is over the hoistway entrance
# (its frame is the door) on the landing face of the hoistway wall, surface-mounted, its raceway on the landing side:
# only wiring used directly in connection with the elevator may be inside the hoistway (620.37(A); the NYC EC amends
# 620.13, 620.21, 620.24, 620.42 and 620.62, not 620.37).
#
# 210.62 (2020 NEC, not amended by the NYC EC): at least one 125 V, 15 or 20 A receptacle outlet within 18 in of the top
# of a show window for each 12 linear ft or major fraction of the show window, measured horizontally at its maximum
# width (design.show_window_outlets), on the store's show-window circuit (panels.py, "Show-window receptacles
# (210.62)"). The glazed runs of the show windows (lofts.show_windows: the storefront curtain walls, glazed panels
# merged across their mullions and up their transoms) are taken in the order of the storefront, end to end, as one
# glazed length. Outlet k of n goes at its target, (k + 1/2) / n of that length, so the outlets are spaced along the
# window as 210.62 counts them, whether the window is one long run or many short ones (several outlets may share a
# run). From its target it moves along the glazed length in SLIDE_STEP steps, out to either side and from run to run
# (its middle RUN_END inside the ends of the run it is on), until it is on the room boundary, facing in, its wall
# point AVOID_GAP from those of the other devices of the room (two symbols at one spot print on top of each other) and
# clear of the wall band as place.py off_wall would move it. Its height (mount): on the storefront over the glazing
# (backing: the solid band of the curtain wall over the glazing and its frames), its bottom SW_ABOVE over the top of
# the glazing or as near that as the backing lets it be (108, 109); else hung from what is over it (105, open to the
# structure: the bottom of the steel beam along the storefront is under the head of its transoms, and the box hangs
# from it). Either way its centre is within SW_REACH of the top of the glazing, and its body clears the linked ducts
# and pipes by overhead.MEP_CLEAR. devices.json gives each sign outlet and show-window receptacle its centre
# above the floor under it (aff) and each receptacle its centre over the top of the glazing (sw_dz, below it where
# negative), as the E-202 and E-203 notes state them (sheetset.py sign_note, show_window_note).
# The top of the show window is the head of the street-level storefront glazing. Stores 108 and 109 are two stories
# high, and high over their storefronts a second tier of glazing (curtain walls of L2, its sill 9'-7" and more above
# the floor) lights the upper part of the room: clerestory glazing for daylight (the sidelit zones of LTG-01 count
# it), not used or designed for the display of goods or advertising material (Article 100), so not part of the show
# window. upper_glazing() finds every other glazing of each store's rooms and asserts that it is only such an upper
# tier, all of it CLERESTORY_BAND or more above the top of the show window; devices.json gives its heights above the
# floor for the E-202 note (show_windows).
import overhead as OH  # noqa: E402
import walls as WL  # noqa: E402
from annotate import local_rect  # noqa: E402  the plan symbols, as annotate.py and place.py take them

SIGN_CKT = "Sign outlet (600.5(A))"                 # panels.py: the sign circuit of each tenant panel
SW_CKT = "Show-window receptacles (210.62)"         # panels.py: the show-window circuit of a store
SIDE_OUT = 2.5          # ft from a door point to where the rooms on its two sides are read
SIGN_ABOVE = 0.5        # ft: bottom of a sign outlet box over the door head, where the backing allows
EXIT_CLEAR = 0.25       # ft: bottom of a sign outlet box over the top of an exit sign under it
EXIT_GAP = 0.25         # ft: in plan, between a sign outlet box and an exit sign it is not over
SLIDE_STEP = 0.25       # ft: steps of a box along the wall over its door and of a receptacle along its glazed run
SW_ABOVE = 0.5          # ft: bottom of a show-window receptacle on the storefront over the top of the glazing
SW_REACH = 1.5          # ft: 210.62, within 18 in of the top of the show window (the receptacle's centre)
MULLION = 0.5           # ft: glazed panels of one curtain wall this close are one run (a mullion between them)
RUN_END = 0.25          # ft: a receptacle's middle stays this far inside the ends of its glazed run
BACK_REACH = 0.3        # ft behind the back of a wall body that what it hangs on may be: the plan draws a curtain wall
                        # walls.CURTAIN_W deep about its line (the export gives no depth) and a room boundary can run on
                        # the face of a low wall under the storefront, in front of the curtain wall
SOLID_PANELS = ("Solid", "Wall")        # curtain wall panels a box can hang on (not glazed, empty, door or other)
TOL = 0.005             # ft
MEP_STEP = 0.05         # ft: steps of the height of a box over its backing to clear the linked MEP (mep_free_z)
BODY_H = OH.CONTROL_DEPTH       # ft: height of a wiring device or load connection body (b2_families.py, place.body)
BOX = dict(cat="device", family="SNW Load Connection", type="Junction box")
REC = dict(cat="device", family="SNW Wiring Device", type="Duplex")
_LTJ = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
HOISTWAY = re.compile(r"\bElevator\b")      # the hoistway rooms of the model (E1, E2), by name
FLOOR_TOL = 1.0         # ft: a room whose floor is this close to a landing is on the landing's floor
CLERESTORY_BAND = 1.0   # ft: glazing of a store this far or more above the top of its show window is an upper tier


def _bb(pts, g=0.0):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs) - g, min(ys) - g, max(xs) + g, max(ys) + g


def _hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def on_story(num, level):
    """True when room num is a room of the story of level: its own level (every street-level block for an L1 level)."""
    lv = ROOMS[num]["level"]
    return lv == level or (lv.startswith("L1") and level.startswith("L1"))


def door_sides(d):
    """(lighting.door_frame of door d, {side of n: the room SIDE_OUT ft from the door point there, or None}), among
    the rooms whose space takes in the door's level (lighting.rooms_at): a room of the door's own story first, else a
    room that runs up through it (a stair or elevator shaft; a tall space of a lower story, as store 108 21'-10" high
    under the doors of the L2 and L3 units over its north end, or mezzanine 200 under the L3 office 301)."""
    f = L.door_frame(d)
    (wx, wy), (nx, ny) = f["W"], f["n"]
    nums = L.rooms_at(d["level"])
    side = {}
    for s in (1, -1):
        here = [n for n in nums if L.in_rooms(wx + s * SIDE_OUT * nx, wy + s * SIDE_OUT * ny, [n])]
        side[s] = ([n for n in here if on_story(n, d["level"])] + here + [None])[0]
    return f, side


DOOR_SIDES = [(d,) + door_sides(d) for d in L.ARCH["doors"]
              if d.get("bbox") and d["level"] in L.LEVEL_ELEV and L.door_xy(d) is not None]


def tenant_doors(t):
    """The doors of tenant space t (a design.TENANT record): a room of the space on its own story on one side, none of
    its rooms on the other, less the doors into its pockets. dict(door, mark, frame, side (of the frame's n, toward its
    room), room, beyond (the room on the other side, None where none is))."""
    own, pockets = set(t["rooms"]), {m for p in t["pockets"] for m in p["doors"]}
    out = []
    for d, f, side in DOOR_SIDES:
        ins = [s for s in (1, -1) if side[s] in own and on_story(side[s], d["level"])]
        if len(ins) == 1 and side[-ins[0]] not in own and L.door_mark(d) not in pockets:
            out.append(dict(door=d, mark=L.door_mark(d), frame=f, side=ins[0], room=side[ins[0]],
                            beyond=side[-ins[0]]))
    return out


def host_walls(d, x, y):
    """The walls of the linked model at plan point (x, y) over the height of door d (walls.py plan rectangles)."""
    z0, z1 = d["bbox"][0][2], d["bbox"][1][2]
    return [w for w in WL._G.get("walls", []) if w.get("bbox") and w["bbox"][0][2] < z1 and w["bbox"][1][2] > z0 and
            any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and WL.in_poly(x, y, c) for c, b in WL._wall_rects(w))]


def door_use(e):
    """What a door of a tenant space is to 600.5(A) (module comment): entrance, exit, service or balcony."""
    d, f, beyond = e["door"], e["frame"], e["beyond"]
    if beyond is not None and re.search(r"\bStair", ROOMS[beyond].get("name") or ""):
        return "exit"
    exterior = L.is_exterior_door(d) or any(w.get("kind") == "Curtain" or (w.get("type") or "").startswith("Exterior")
                                            for w in host_walls(d, *f["W"]))
    if not exterior:
        return "entrance"
    public = beyond is not None and str((ROOMS[beyond]["params"].get("Occupancy") or [None, ""])[1]) == "Outdoor Public"
    if not d["level"].startswith("L1"):
        return "entrance" if public else "balcony"
    glazed = f["curtain"] or f["revolving"] or re.search(r"Lite|Glass|Storefront", d["family"] + " " + d["type"])
    return "entrance" if glazed or public else "service"


def floor_rooms(level, z):
    """The rooms whose floor is the floor at z of the story of level: its own rooms (on_story) and a room of another
    level whose floor is within FLOOR_TOL of z (mezzanine dining 200, a room of L2 set down to M1 by its base
    offset)."""
    return [n for n in ROOMS if on_story(n, level) or abs(LF.room_floor(n) - z) <= FLOOR_TOL]


def landing_face(f, num, s):
    """How far the outline of room num is from the door point of frame f on side s of its n, ft: the nearest edge of
    the outline parallel to the door within 2.5 ft, as lighting.door_frame takes its faces; None where none is."""
    (wx, wy), (ux, uy), (nx, ny) = f["W"], f["u"], f["n"]
    best = None
    for lp in L.loops_xy(num):
        for (ax, ay), (bx, by) in zip(lp, lp[1:] + lp[:1]):
            ln = math.hypot(bx - ax, by - ay)
            if ln < 0.2:
                continue
            sx, sy = (bx - ax) / ln, (by - ay) / ln
            t = (wx - ax) * sx + (wy - ay) * sy
            if abs(sx * ux + sy * uy) < math.cos(math.radians(15)) or not -0.5 <= t <= ln + 0.5:
                continue
            o = s * ((ax + t * sx - wx) * nx + (ay + t * sy - wy) * ny)
            if 0.0 < o <= 2.5 and (best is None or o < best):
                best = o
    return best


def _landings():
    """Every elevator landing of the model (the Elevator Door specialty elements, one at each stop): dict(door, frame
    (lighting.door_frame), shaft (the hoistway room on one side of the door), side (of the frame's n, away from the
    hoistway), room (the room on that side whose floor is the landing's, floor_rooms; None where none is drawn: the
    street-level lobby of E1))."""
    out = []
    for s in ARCH["specialty"]:
        if not s["family"].startswith("Elevator Door") or not s.get("bbox") or s["level"] not in D.LEVEL_ELEV or \
                L.door_xy(s) is None:
            continue
        f = L.door_frame(s)
        (wx, wy), (nx, ny) = f["W"], f["n"]
        here = {g: [n for n in ROOMS if L.in_rooms(wx + g * SIDE_OUT * nx, wy + g * SIDE_OUT * ny, [n])]
                for g in (1, -1)}
        shaft = {g: [n for n in here[g] if HOISTWAY.search(ROOMS[n].get("name") or "")] for g in (1, -1)}
        assert len([g for g in (1, -1) if shaft[g]]) == 1, f"elevator door {s['id']}: no hoistway or one on each side"
        g = -1 if shaft[1] else 1
        z = s["loc"]["pt"][2] if (s.get("loc") or {}).get("pt") else s["bbox"][0][2]
        out.append(dict(door=s, frame=f, side=g, shaft=shaft[-g][0],
                        room=next((n for n in here[g] if n in floor_rooms(s["level"], z)), None)))
    return out


LANDINGS = _landings()


def elevator_entrances(t):
    """The elevator landings that are entrances of tenant space t (module comment), in the form tenant_doors gives the
    doors, with lift True: the door is the elevator's door element, the mark its hoistway, the frame's face on the
    landing side taken from the outline of the room it opens into."""
    own = set(t["rooms"])
    out = []
    for e in LANDINGS:
        if e["room"] not in own or all(o["room"] in own for o in LANDINGS if o["shaft"] == e["shaft"]):
            continue
        faces = dict(e["frame"]["faces"])
        face = landing_face(e["frame"], e["room"], e["side"])
        if face is not None:
            faces[e["side"]] = (face, e["room"])
        out.append(dict(door=e["door"], mark=e["shaft"], frame=dict(e["frame"], faces=faces), side=e["side"],
                        room=e["room"], beyond=e["shaft"], lift=True))
    return out


def lid_over(num, x, y, rot, rect, fz):
    """(z, what) of the lowest thing over a body at (x, y) (plan rect in its own axes, turned by rot) in room num, its
    floor at fz: the structure (overhead.head_at without ceilings: floors, roofs, beams, joists), a ceiling of the model
    over it of its own story that is the ceiling of whole rooms or a soffit whose box has its middle in room num (the
    export gives a soffit as its box only: the box of the skewed soffit over the 109 entry recess reaches past the
    storefront into the store); what is "structure" or "ceiling"; (None, None) where nothing is over it."""
    pts = OH.foot(x, y, rot, rect)
    zs = [(OH.head_at(x, y, fz, pts, ceilings=False)[0], "structure")]
    loops = L.loops_xy(num)
    for c in OH.CEILINGS:
        if c["level_z"] is None or c["bottom"] <= fz + OH.MIN_GAP or abs(c["level_z"] - fz) > OH.STORY:
            continue
        if not c["rooms"] and not L.inside(np.array([(c["box"][0] + c["box"][2]) / 2]),
                                           np.array([(c["box"][1] + c["box"][3]) / 2]), loops)[0]:
            continue
        if any(OH.ceiling_over(c, px, py) for px, py in [(x, y)] + pts):
            zs.append((c["bottom"], "ceiling"))
    zs = [z for z in zs if z[0] is not None]
    return min(zs) if zs else (None, None)


def _cw_lines():
    out = []
    for cw in GLAZ["curtain_walls"]:
        if not cw.get("bbox") or cw.get("curve", "Line") != "Line":
            continue
        (bx, by), (cx, cy) = cw["pts"][0][:2], cw["pts"][-1][:2]
        ln = math.hypot(cx - bx, cy - by)
        if ln >= 0.1:
            out.append((cw, bx, by, (cx - bx) / ln, (cy - by) / ln, ln))
    return out


CW_LINES = _cw_lines()      # (curtain wall, start x, y, unit vector along it, length)


def _cut(ivs, holes):
    """The parts of the height intervals ivs outside the intervals holes."""
    out = []
    for z0, z1 in ivs:
        z = z0
        for h0, h1 in sorted(holes):
            if h1 <= z or h0 >= z1:
                continue
            if h0 > z:
                out.append((z, h0))
            z = max(z, h1)
        if z < z1:
            out.append((z, z1))
    return out


def backing(x, y, rot, rect):
    """Heights [(z0, z1)], merged, at which something solid stands behind a wall body at (x, y), family -Y toward the
    wall (rect in its own axes), up to BACK_REACH ft behind the middle of its back edge: a curtain wall over its height
    less its panels that are not solid (SOLID_PANELS), that is its frames and solid panels; a wall of the linked model
    over its height less that of a curtain wall that runs along it inside it (a curtain wall embedded in a wall cuts its
    opening there: the chase wall 1439352 along the whole 105 storefront stands only above it)."""
    fx, fy = -math.sin(rot), math.cos(rot)
    ivs = []
    for k in (0.05, BACK_REACH / 2, BACK_REACH):
        px, py = x + fx * (rect[1] - k), y + fy * (rect[1] - k)
        for cw, bx, by, vx, vy, ln in CW_LINES:
            t = (px - bx) * vx + (py - by) * vy
            if abs((px - bx) * vy - (py - by) * vx) > WL.CURTAIN_W / 2 or not 0.0 <= t <= ln:
                continue
            holes = []
            for p in cw["panels"]:
                if p.get("bbox") and (p["type"] not in SOLID_PANELS or p.get("category") == "Doors"):
                    (x0, y0, pz0), (x1, y1, pz1) = p["bbox"]
                    ts = [(qx - bx) * vx + (qy - by) * vy for qx in (x0, x1) for qy in (y0, y1)]
                    if min(ts) - TOL <= t <= max(ts) + TOL:
                        holes.append((pz0, pz1))
            ivs += _cut([(cw["bbox"][0][2], cw["bbox"][1][2])], holes)
        for w in GLAZ["walls"]:
            if w.get("kind") == "Curtain" or not w.get("bbox") or len(w.get("pts") or []) < 2:
                continue
            rects = WL._wall_rects(w)
            if not any(b[0] <= px <= b[2] and b[1] <= py <= b[3] and WL.in_poly(px, py, c) for c, b in rects):
                continue
            (ax, ay), (cx, cy) = w["pts"][0][:2], w["pts"][-1][:2]
            wl = math.hypot(cx - ax, cy - ay) or 1.0
            cuts = []
            for cw, bx, by, vx, vy, ln in CW_LINES:
                t = (px - bx) * vx + (py - by) * vy
                qx, qy = bx + vx * t, by + vy * t
                if 0.0 <= t <= ln and abs(((cx - ax) * vy - (cy - ay) * vx) / wl) < 0.1 and \
                        any(b[0] <= qx <= b[2] and b[1] <= qy <= b[3] and WL.in_poly(qx, qy, c) for c, b in rects):
                    cuts.append((cw["bbox"][0][2], cw["bbox"][1][2]))
            ivs += _cut([(w["bbox"][0][2], w["bbox"][1][2])], cuts)
    out = []
    for z0, z1 in sorted(ivs):
        if out and z0 <= out[-1][1] + TOL:
            out[-1] = (out[-1][0], max(out[-1][1], z1))
        else:
            out.append((z0, z1))
    return out


def mep_free_z(pts, z0, z1, want):
    """The bottom from z0 to z1, nearest want, at which a BODY_H body over the plan footprint pts clears every linked
    duct, pipe, fitting, terminal and piece of equipment by overhead.MEP_CLEAR (OH.mep_hits); None where none does."""
    zs = sorted({round(z, 4) for z in list(np.arange(z0, z1 + TOL, MEP_STEP)) + [z1, min(max(want, z0), z1)]
                 if z0 - TOL <= z <= z1 + TOL}, key=lambda z: (abs(z - want), z))
    return next((z for z in zs if not OH.mep_hits(pts, z, z + BODY_H)), None)


def mount(x, y, rot, rect, num, fz, lo, want, hi=math.inf):
    """(bottom z, lid z, on) of a wall box or receptacle body at (x, y, rot) (plan rect) in room num, on the floor at
    fz: its bottom from lo to hi and as near want as it can be, on the backing behind it (on "wall"), or hung from what
    is over it, its top at a ceiling of the model (on "ceiling") or at the underside of the structure (on "structure":
    the deck or beam of a room open to it), under what is over it (lid_over); its body clear of the linked MEP by
    overhead.MEP_CLEAR (mep_free_z); None where nothing fits."""
    lid, what = lid_over(num, x, y, rot, rect, fz)
    hi = min(hi, lid - BODY_H) if lid is not None else hi
    pts = OH.foot(x, y, rot, rect, shrink=0.0)
    cands = []
    for z0, z1 in backing(x, y, rot, rect):
        if max(lo, z0) <= min(hi, z1 - BODY_H) + TOL:
            z = mep_free_z(pts, max(lo, z0), min(hi, z1 - BODY_H), want)
            if z is not None:
                cands.append((z, "wall"))
    if what in ("ceiling", "structure") and lo - TOL <= lid - BODY_H <= hi + TOL and \
            not OH.mep_hits(pts, lid - BODY_H, lid):
        cands.append((lid - BODY_H, what))
    if not cands:
        return None
    z, on = min(cands, key=lambda c: (abs(c[0] - want), c[1] != "wall"))
    return z, lid, on


def settle(level, x, y, rot, rect, ix, iy):
    """(x, y) as pw() keeps them (2 decimals), stepped 0.01 ft further into the room (ix, iy) where the rounding would
    put the symbol back in a wall band (place.py off_wall does the same at the 3 decimals of place.json)."""
    for k in range(4):
        rx, ry = round(x + ix * 0.01 * k, 2), round(y + iy * 0.01 * k, 2)
        if not WL.in_wall(level, rx, ry, round(rot, 4), rect):
            return rx, ry
    return round(x, 2), round(y, 2)


def floor_under(level, x, y):
    return OH.floor_at(x, y, L.floor_ref(level, x, y))[0]


def exit_bodies(mark):
    """Plan corners, bottom and top of the exit signs over door `mark` (lighting.json exit_signs)."""
    out = []
    for s in _LTJ["exit_signs"]:
        if s.get("mark") == mark:
            z0 = L.LEVEL_Z[s["level"]] + s.get("off", 7.5)
            out.append((L.sign_body("X", s["x"], s["y"], s["rot"]), z0, z0 + L.LUM["X"]["D"]))
    return out


def sign_spot(e):
    """The junction box of the sign outlet at entrance e (module comment): (x, y, rot, bottom z, lid z, on)."""
    d, f, s, num = e["door"], e["frame"], e["side"], e["room"]
    (wx, wy), (ux, uy) = f["W"], f["u"]
    ix, iy = s * f["n"][0], s * f["n"][1]                       # into the tenant space
    rot = math.atan2(-ix, iy)
    rect = local_rect(BOX)
    face = f["faces"][s][0] if s in f["faces"] else f["ext"][s]
    head = d["bbox"][1][2]
    signs = exit_bodies(e["mark"])

    def inside(px, py):
        return L.in_rooms(px + ix * 0.5, py + iy * 0.5, [num])
    steps = [0.0] + [k * SLIDE_STEP * g for k in range(1, int(f["half_w"] / SLIDE_STEP) + 1) for g in (1, -1)]
    hung = None                 # the first spot where it hangs from what is over it, where no step has backing for it
    for t in steps:
        x, y, moved = WL.clear_of_walls(d["level"], wx + ix * (face - rect[1]) + ux * t,
                                        wy + iy * (face - rect[1]) + uy * t, rot, rect, inside)
        if moved is None or abs((x - wx) * ux + (y - wy) * uy) > f["half_w"]:
            continue                                            # in a wall, or no longer over the door
        x, y = settle(d["level"], x, y, rot, rect, ix, iy)
        bb = _bb(WL.sym_corners(x, y, rot, rect), EXIT_GAP - TOL)
        lo = max([head] + [z1 + EXIT_CLEAR for c, _, z1 in signs if _hit(bb, _bb(c))])
        m = mount(x, y, rot, rect, num, floor_under(d["level"], x, y), lo, max(lo, head + SIGN_ABOVE))
        if m is not None and m[2] == "wall":
            return (x, y, rot) + m
        if m is not None and hung is None:
            hung = (x, y, rot) + m
    if hung is not None:
        return hung
    raise AssertionError(f"sign outlet at door {e['mark']}: no spot over the door where it hangs on the wall or the "
                         "ceiling, under what is over it")


def glazed_runs(nums):
    """The glazed runs of the show windows of the store made of rooms nums (lofts.show_windows), in the order of the
    storefront (along its longest curtain wall): dict(id, a (start of its wall), u (along it), s0, s1 (ft along it),
    top (of its glazing))."""
    sws = LF.show_windows(nums)
    runs = []
    for sw in sws:
        cw = next(c for c in GLAZ["curtain_walls"] if c["id"] == sw["id"])
        (ax, ay), (bx, by) = cw["pts"][0][:2], cw["pts"][-1][:2]
        ln = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        spans = []
        for p in cw["panels"]:
            if p["type"] == "Glazed" and p.get("bbox"):
                (x0, y0, _), (x1, y1, z1) = p["bbox"]
                ts = [(px - ax) * ux + (py - ay) * uy for px in (x0, x1) for py in (y0, y1)]
                spans.append((max(0.0, min(ts)), min(ln, max(ts)), z1))
        k0 = len(runs)
        for s0, s1, z1 in sorted(spans):
            if len(runs) > k0 and s0 <= runs[-1]["s1"] + MULLION:
                runs[-1]["s1"], runs[-1]["top"] = max(runs[-1]["s1"], s1), max(runs[-1]["top"], z1)
            else:
                runs.append(dict(id=cw["id"], a=(ax, ay), u=(ux, uy), s0=s0, s1=s1, top=z1))
    u0 = next(r["u"] for r in runs if r["id"] == max(sws, key=lambda s_: s_["length"])["id"])
    return sorted(runs, key=lambda r: (r["a"][0] + r["u"][0] * (r["s0"] + r["s1"]) / 2) * u0[0] +
                  (r["a"][1] + r["u"][1] * (r["s0"] + r["s1"]) / 2) * u0[1])


def front_floors(n, pts, normals):
    """The floors of room n in front of the points pts: along each of the normals, the floor under the first point
    0.5 to 8 ft out that is inside the room."""
    out = []
    for px, py in pts:
        for nx, ny in normals:
            q = next(((px + nx * d, py + ny * d) for d in np.arange(0.5, 8.01, 0.5)
                      if L.in_rooms(px + nx * d, py + ny * d, [n])), None)
            if q is not None:
                out.append(floor_under(ROOMS[n]["level"], *q))
    return out


def upper_glazing(t):
    """The glazing of store t besides its show window (module comment): each straight curtain wall with glazed panels
    whose ends are within lofts.SHOW_TOL of the outline of a room of the store and whose glazing is in the room's
    height, not one of the show window (lofts.show_windows), and each window of the export within 1.5 ft of that
    outline and in that height. Asserted to be an upper tier: its glazing all CLERESTORY_BAND or more above the top of
    the show window. [dict(id, length, z0, z1 (bottom and top of its glazing), aff0, aff1 (the same above the floor of
    the room in front of it, front_floors: at each foot of a curtain wall, at the middle of a window))], ft."""
    nums = t["rooms"]
    sw = {s["id"] for s in LF.show_windows(nums)}
    top = max(r["top"] for r in glazed_runs(nums))
    out = []
    for n in nums:
        z_lo, z_hi = LF.room_floor(n), LF.room_floor(n) + (ROOMS[n].get("height") or 0.0)
        lp = LF.unit_floor(n)["loops"][0]
        found = []
        for cw in GLAZ["curtain_walls"]:
            gl = [p["bbox"] for p in cw["panels"] if p["type"] == "Glazed" and p.get("bbox")]
            if cw["id"] in sw or not gl or not cw.get("pts") or cw.get("curve", "Line") != "Line":
                continue
            (ax, ay), (bx, by) = cw["pts"][0][:2], cw["pts"][-1][:2]
            z0, z1 = min(b[0][2] for b in gl), max(b[1][2] for b in gl)
            ln = math.hypot(bx - ax, by - ay)
            if ln < 0.1 or max(LF._to_loop(ax, ay, lp), LF._to_loop(bx, by, lp)) > LF.SHOW_TOL or z1 <= z_lo or \
                    z0 >= z_hi:
                continue
            ux, uy = (bx - ax) / ln, (by - ay) / ln
            pts = [(ax + ux * k, ay + uy * k) for k in range(1, int(ln))] or [((ax + bx) / 2, (ay + by) / 2)]
            found.append((cw["id"], ln, z0, z1, pts, ((-uy, ux), (uy, -ux))))
        for w in GLAZ["windows"]:
            bb = w.get("bbox")
            if not bb:
                continue
            c = ((bb[0][0] + bb[1][0]) / 2, (bb[0][1] + bb[1][1]) / 2)
            if LF._to_loop(c[0], c[1], lp) <= 1.5 and bb[1][2] > z_lo and bb[0][2] < z_hi:
                fx, fy = (w.get("facing") or [0.0, 1.0])[:2]
                found.append((w["id"], w.get("width") or 0.0, bb[0][2], bb[1][2], [c], ((fx, fy), (-fx, -fy))))
        for gid, ln, z0, z1, pts, normals in found:
            floors = front_floors(n, pts, normals)
            assert floors, f"{t['panel']}: glazing {gid} has no floor of room {n} in front of it"
            out.append(dict(id=gid, length=round(ln, 2), z0=round(z0, 4), z1=round(z1, 4),
                            aff0=round(z0 - max(floors), 4), aff1=round(z1 - min(floors), 4)))
    bad = [g["id"] for g in out if g["z0"] < top + CLERESTORY_BAND]
    assert not bad, (f"{t['panel']}: glazing {bad} besides the show window is not an upper tier over it (the top of "
                     "the show window would not be the head of the storefront glazing, as the E-202 note says)")
    return out


def sw_spots(t):
    """The show-window receptacles of store t (module comment): [(room, x, y, rot, bottom z, top of the glazing, lid z,
    on)], on "wall", "ceiling" or "structure" (mount), each from its target along the glazed length of the show
    window."""
    nums, n = t["rooms"], t["show_window_outlets"]
    runs = glazed_runs(nums)
    starts, total = [], 0.0
    for r in runs:
        starts.append(total)
        total += r["s1"] - r["s0"]
    taken = [(d["room"], wall_point(d["room"], d["x"], d["y"])) for d in POWER if d["room"] in nums]
    taken += [(n_, wall_point(n_, *t["panel_xy"])) for n_ in nums
              if L.in_rooms(t["panel_xy"][0], t["panel_xy"][1], [n_])]
    out = []
    rect = local_rect(REC)

    def along(g):
        """(run, ft along its curtain wall) of the point g ft along the glazed length, its middle RUN_END inside the
        ends of the run; (None, None) where no run has it so."""
        for r, g0 in zip(runs, starts):
            s = r["s0"] + g - g0
            if r["s0"] + RUN_END - TOL <= s <= r["s1"] - RUN_END + TOL:
                return r, s
        return None, None

    for k in range(n):
        target = (k + 0.5) * total / n
        spot = None
        for j in range(int(total / SLIDE_STEP) + 1):
            for g in sorted({target + j * SLIDE_STEP, target - j * SLIDE_STEP}, key=lambda g_: -g_):
                run, s = along(g) if 0.0 <= g <= total else (None, None)
                if run is None:
                    continue
                (ax, ay), (ux, uy), top = run["a"], run["u"], run["top"]
                px, py = ax + ux * s, ay + uy * s
                num = next((n_ for n_ in nums for nx, ny in ((-uy, ux), (uy, -ux))
                            if L.in_rooms(px + nx * 1.0, py + ny * 1.0, [n_])), None)
                if num is None:
                    continue
                wx, wy = wall_point(num, px, py)
                if any(math.hypot(wx - qx, wy - qy) < AVOID_GAP for n_, (qx, qy) in taken if n_ == num):
                    continue
                nx, ny = (-uy, ux) if L.in_rooms(wx - uy * 0.5, wy + ux * 0.5, [num]) else (uy, -ux)
                rot = math.atan2(-nx, ny)
                level = ROOMS[num]["level"]
                x, y, moved = WL.clear_of_walls(level, wx, wy, rot, rect,
                                                lambda qx, qy: L.in_rooms(qx + nx * 0.5, qy + ny * 0.5, [num]))
                if moved is None:
                    continue
                x, y = settle(level, x, y, rot, rect, nx, ny)
                m = mount(x, y, rot, rect, num, floor_under(level, x + nx * 0.5, y + ny * 0.5),
                          top - SW_REACH - BODY_H / 2, top + SW_ABOVE, top + SW_REACH - BODY_H / 2)
                if m is not None:
                    spot = (num, x, y, rot) + m[:1] + (top,) + m[1:]
                    taken.append((num, (wx, wy)))
                    break
            if spot is not None:
                break
        assert spot is not None, f"{t['panel']}: no spot for show-window receptacle {k + 1} of {n} on its window"
        out.append(spot)
    return out


SIGN_DOORS = {}         # tenant panel: [(door mark, what it is to 600.5(A))], printed below and read by sheetset.py;
                        # an elevator landing as ("elevator " + its hoistway, "entrance")
for _t in D.TENANT:
    SIGN_DOORS[_t["panel"]] = []
    for _e in sorted(tenant_doors(_t), key=lambda e_: e_["mark"]):
        _use = door_use(_e)
        SIGN_DOORS[_t["panel"]].append((_e["mark"], _use))
        if _use != "entrance":
            continue
        _x, _y, _rot, _z, _lid, _on = sign_spot(_e)
        _lv = _e["door"]["level"]
        pw("SIGN", _lv, _x, _y, _t["panel"], f"Sign outlet (600.5(A)) at entrance {_e['mark']}", _e["room"],
           rot=round(_rot, 5), off=round(_z - D.LEVEL_ELEV[_lv], 4), ckt=SIGN_CKT, door=_e["mark"],
           door_head=round(_e["door"]["bbox"][1][2], 4), lid=None if _lid is None else round(_lid, 4), on=_on,
           aff=round(_z + BODY_H / 2 - floor_under(_lv, _x, _y), 4))
    assert any(u == "entrance" for _, u in SIGN_DOORS[_t["panel"]]), f"{_t['panel']}: no entrance found (600.5(A))"
for _t in D.TENANT:
    for _num, _x, _y, _rot, _z, _top, _lid, _on in (sw_spots(_t) if _t["show_window_outlets"] else []):
        _lv = ROOMS[_num]["level"]
        pw("SWR", _lv, _x, _y, _t["panel"], "Show-window receptacle (210.62), within 18 in of the top of the show "
           "window", _num, rot=round(_rot, 5), off=round(_z - D.LEVEL_ELEV[_lv], 4), ckt=SW_CKT,
           sw_top=round(_top, 4), lid=None if _lid is None else round(_lid, 4), on=_on,
           aff=round(_z + BODY_H / 2 - floor_under(_lv, _x, _y), 4), sw_dz=round(_z + BODY_H / 2 - _top, 4))
    assert sum(1 for d in POWER if d["kind"] == "SWR" and d["circuit"] == _t["panel"]) == _t["show_window_outlets"], \
        f"{_t['panel']}: show-window receptacles drawn and counted (210.62) differ"
# the elevator landings that are entrances (elevator_entrances), after the door outlets and the receptacles so the
# device numbers of those stay as they were: the box over the hoistway entrance, as sign_spot puts one over a door
for _t in D.TENANT:
    for _e in elevator_entrances(_t):
        SIGN_DOORS[_t["panel"]].append(("elevator " + _e["mark"], "entrance"))
        _x, _y, _rot, _z, _lid, _on = sign_spot(_e)
        _lv = _e["door"]["level"]
        assert _on == "wall", f"the sign outlet at elevator {_e['mark']} ({_lv}) is not on the hoistway wall"
        pw("SIGN", _lv, _x, _y, _t["panel"], f"Sign outlet (600.5(A)) at elevator {_e['mark']} landing", _e["room"],
           rot=round(_rot, 5), off=round(_z - D.LEVEL_ELEV[_lv], 4), ckt=SIGN_CKT, door=_e["mark"], entry="elevator",
           door_head=round(_e["door"]["bbox"][1][2], 4), lid=None if _lid is None else round(_lid, 4), on=_on,
           aff=round(_z + BODY_H / 2 - floor_under(_lv, _x, _y), 4))
# the hood control panel of Cafe Kitchen 102 (design.HOOD_CP: the hood lights and the controls that start exhaust fan
# K10 and make-up air unit K11, through which the hood's fire-extinguishing system trips the cook line; E-202 note),
# after every other device so their device numbers stay: on the west wall of the kitchen beside the hood, between the
# release cabinet and the appliance contactors, facing into the room, the body pulled off the wall as place.py pulls
# a surface box it snaps (0.27 ft), on a KP-101 circuit of its own (panels.py), not shunt-tripped
_h, _cp = D.HOOD, D.HOOD_CP
pw("JBOX", ROOMS[_h["room"]]["level"], _h["wall_x"] + 0.27, _h["hcp_y"], "KP-101",
   f"{_cp[0]} {_cp[1]}: {_cp[2] / 1000:.1f} kVA, {_cp[4]} A {_cp[3]}-pole, not shunt-tripped; wall, "
   f"+{_h['hcp_off'] * 12:.0f} in AFF", _h["room"], rot=-math.pi / 2, off=_h["hcp_off"], ckt=f"{_cp[0]} {_cp[1]}")
assert len(POWER[-1]["note"]) <= 120, "the HCP note is cut at 120 characters on the model (place.py)"
# The service receptacle of the kitchen equipment on the roof (design.KITCHEN_ROOF_REC; NEC 210.63(A): a 125 V 15 or
# 20 A receptacle outlet at an accessible location within 25 ft of the heating, air-conditioning and refrigeration
# equipment, on its level, not on the load side of the equipment's disconnect): a weather-resistant GFCI receptacle
# (210.8(B)(3), 406.9(B)(1)) with an extra-duty in-use cover, on the north face of the elevator 1 bulkhead (the face of
# the wall bands of the roof level there), ROOF_REC_X west of the top of the chase (design.KITCHEN_CHASE), facing the
# roof, ROOF_REC_AFF over the green roof deck, on a KP-101 circuit of its own (panels.py), after every other device so
# their device numbers stay. Within 25 ft of each kitchen unit on the roof (asserted).
ROOF_REC_X, ROOF_REC_AFF = 2.4, 2.0
_rl, _rr = D.KITCHEN_ROOF_LEVEL, D.KITCHEN_ROOF_REC
_rx = D.KITCHEN_CHASE[0] - ROOF_REC_X
_ry = max(b[3] for _c, b in WL.bands(_rl) if b[0] <= _rx <= b[2] and b[3] <= D.KITCHEN_CHASE[1])
assert all(math.dist((_rx, _ry), xy) <= 25.0 for xy in D.KITCHEN_ROOF.values()), \
    "the kitchen roof service receptacle is more than 25 ft from a kitchen unit on the roof (210.63(A))"
pw("GFCI", _rl, _rx, _ry, "KP-101",
   f"{_rr[0]}: WR, extra-duty in-use cover, +{ROOF_REC_AFF * 12:.0f} in above the roof deck", "102", rot=0.0,
   off=round(floor_under(_rl, _rx, _ry + 0.5) - D.LEVEL_ELEV[_rl] + ROOF_REC_AFF, 3), ckt=_rr[0])
assert len(POWER[-1]["note"]) <= 120, "the roof receptacle note is cut at 120 characters on the model (place.py)"
# the show windows of the stores for the E-202 note: the top of each (the head of its storefront glazing) and the
# upper tier of glazing over it, which is not part of it (upper_glazing)
SHOW_WINDOWS = {_t["panel"]: dict(top=round(max(r["top"] for r in glazed_runs(_t["rooms"])), 4),
                                  upper=upper_glazing(_t)) for _t in D.TENANT if _t["show_window_outlets"]}

OUT = dict(fire_alarm=FA, power=POWER, ev_spaces=EV, sign_doors=SIGN_DOORS, show_windows=SHOW_WINDOWS)
if __name__ == "__main__":
    json.dump(OUT, open(os.path.join(ROOT, "data", "devices.json"), "w"), indent=1)
    # design.py runs before this file and takes the receptacle yokes of each tenant panel (220.14(I)) from the
    # devices.json of the run before (design.laid_out_yokes). Where this layout changed a count (a receptacle added or
    # removed, as the kitchen roof service receptacle on KP-101), design.py runs again on the new devices.json, so one
    # run of the calcs gives data/design.json, the panel schedules' header notes and CALC-01 the same counts. The
    # layout here takes no count from design.py, so the second run of it changes nothing here.
    _yokes = D.laid_out_yokes()
    if _yokes != D.LAID_OUT:
        import subprocess
        print("devices.py: laid-out receptacle yokes changed (" + ", ".join(
            f"{_k} {D.LAID_OUT.get(_k, 0)} to {_yokes.get(_k, 0)}" for _k in sorted(set(_yokes) | set(D.LAID_OUT))
            if _yokes.get(_k) != D.LAID_OUT.get(_k)) + "); design.py run again on the new layout", flush=True)
        subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "design.py")],
                       check=True)
    from collections import Counter
    print("FA", Counter(d["kind"] for d in FA))
    print("power", Counter((d["kind"], d["level"]) for d in POWER))
    for _p, _ds in SIGN_DOORS.items():
        print(f"devices.py: {_p} doors (600.5(A)): " + ", ".join(f"{m} {u}" for m, u in _ds))
    for _p, _w in SHOW_WINDOWS.items():
        print(f"devices.py: {_p} show window top {_w['top']:.3f}; other glazing: " + (", ".join(
            f"{g['id']} {g['length']:.2f} ft, {g['z0']:.2f} to {g['z1']:.2f} (above the floor {g['aff0']:.2f} to "
            f"{g['aff1']:.2f})" for g in _w["upper"]) or "none"))
    for _i, _d in enumerate(POWER):
        if _d["kind"] in ("SIGN", "SWR"):
            _fz = floor_under(_d["level"], _d["x"], _d["y"])
            print(f"devices.py: dev:{_i} {_d['kind']} {_d.get('door', '')} {_d['circuit']} room {_d['room']} at "
                  f"({_d['x']:.2f}, {_d['y']:.2f}) bottom {D.LEVEL_ELEV[_d['level']] + _d['off'] - _fz:.2f} ft above "
                  f"the floor (abs {D.LEVEL_ELEV[_d['level']] + _d['off']:.3f}), lid {_d.get('lid')}"
                  + (f", glazing top {_d['sw_top']:.3f}, on the {_d['on']}" if _d["kind"] == "SWR" else ""))
