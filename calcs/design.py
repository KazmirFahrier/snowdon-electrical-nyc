"""Snowdon Towers (assumed in Brooklyn, NY): electrical distribution design and NEC Article 220 loads.

Everything here is computed from the room and level data exported from Autodesk's sample model
(data/export_Architectural.json) plus the assumptions in ASSUMPTIONS below. Run:

    python3 calcs/design.py          # writes data/design.json and prints the summary

Units: ft, A, V, VA, kVA. Code references are to the 2025 NYC Electrical Code (NFPA 70-2020 with NYC
amendments) unless another code is named.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import nec  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCH = json.load(open(os.path.join(ROOT, "data", "export_Architectural.json")))
LEVEL_ELEV = {l["name"]: l["elev"] for l in ARCH["levels"]}
ROOMS = {r["number"]: r for r in ARCH["rooms"]}
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))      # written by lighting.py, which runs first

ASSUMPTIONS = [
    "Site relocated from Brownsville, PA to Brooklyn, NY (Zone 2 exterior lighting zone, R district with C overlay).",
    "Con Edison 120/208 V, 3-phase, 4-wire network service; available fault current 200 kA symmetrical at the "
    "service termination (Con Edison EO-2080 network design value; Con Edison gives the actual value on written request).",
    "All-electric building (NYC Local Law 154 of 2021): heat pumps for space heating and cooling, heat-pump water "
    "heaters, electric ranges and dryers in the dwelling units, all-electric restaurant kitchen.",
    "Equipment ratings not in the linked models are assumed typical catalogue values and are listed in "
    "the equipment schedule; replace them with submittal nameplates.",
    "Copper THHN/THWN-2 in EMT, 75 C terminations, 30 C ambient, no more than three current-carrying conductors per "
    "raceway unless noted (feeders to 3-phase 4-wire panels: neutral not counted, 310.15(E)).",
    "Feeder lengths are routed estimates: vertical rise in the riser plus orthogonal ceiling runs plus 15 ft for drops "
    "and terminations.",
    "Emergency (Article 700) loads: means-of-egress lighting and exit signs on a central lighting inverter (UL 924) in "
    "its own room (BC 2702.1.7.1). The building is not high-rise, so the elevators need no standby power "
    "(BC 3002.4.1 items 1, 2, 5 with BC 1009.2.1; BC 2702.2.20 does not apply: Group B floors under 15,000 ft2 "
    "and under 100,000 ft2 total). Hydraulic elevators have battery lowering (ASME A17.1).",
]

V = nec.V_LL
SQ3 = nec.SQ3


def ft(x):
    return round(x, 1)


def bbox(loop):
    xs = [p[0] for p in loop]
    ys = [p[1] for p in loop]
    return min(xs), min(ys), max(xs), max(ys)


# ----------------------------------------------------------------------------------------------
# Dwelling units
# ----------------------------------------------------------------------------------------------
# Floor areas of the dwelling units, ft2 (lofts.py). The general lighting load of 220.14(J) (3 VA/ft2, in 220.82(B)(1)
# and 220.84(C)(1)) goes by the floor area of each floor from the outside dimensions of the dwelling unit (220.11 of the
# 2020 NEC; 220.12 in the 2017 edition): the unit's own story (lofts.unit_area) plus the loft story of a two-story unit
# (204, 405, 406: LOFTS, the loft floor of the model over the unit). The heat pump and the allowance of lighting and
# receptacle circuits of a unit go by its conditioned floor area inside the walls instead: the room area of the model
# plus the loft floor over the unit inside its walls (LOFTS_IN).
import lofts  # noqa: E402
LOFTS = dict(lofts.AREAS)
LOFTS_IN = dict(lofts.INSIDE)

DU_NUMBERS = [n for n, r in ROOMS.items() if "Unit" in r["name"] and "Office" not in r["name"]]
DU_NUMBERS.sort(key=lambda n: (int("".join(c for c in n if c.isdigit()))))

# appliance nameplates (208 V unless noted), assumed: see equipment schedule
DU_APPL = [
    # key, description, VA, volts, poles, breaker A, note
    # the hardwired cooktop and water heater are disconnected at the unit panel: a breaker with a lock-off that stays
    # in place without the lock (422.31(B), and (C) for the water heater's compressor motor; 110.25), as the panel is
    # not in sight of them in every unit (E-204)
    ("RANGE", "Electric range (induction), 9.6 kW at 208 V", 9600, 208, 2, 50,
     "disconnect: breaker lock-off, 422.31(B), 110.25"),
    ("DRYER", "Clothes dryer, 5.0 kW at 208 V", 5000, 208, 2, 30, "220.54: not less than 5,000 VA"),
    ("WH", "Heat-pump water heater, 50 gal, 4.5 kW backup element", 4500, 208, 2, 30,
     "422.13: 125 %; disconnect: breaker lock-off, 422.31(B), (C), 110.25"),
    ("DW", "Dishwasher", 1200, 120, 1, 20, "GFCI 210.8(D)"),
    ("DISP", "Food waste disposer, 1/2 hp", 1176, 120, 1, 20, "Table 430.248: 9.8 A"),
    ("MW", "Microwave and hood combination", 1500, 120, 1, 20, ""),
    ("REF", "Refrigerator, individual circuit", 800, 120, 1, 20, "220.82(B)(3)(a): on a specific circuit"),
    ("ERV", "Energy-recovery ventilator (HRU in the HVAC model)", 240, 120, 1, 15, "fed from a lighting circuit"),
]
HP_KVA_PER_TON = 2.0     # cold-climate inverter heat pump, outdoor unit input at rating (assumed)
AHU_VA = 600             # ducted air handler, ECM blower (assumed)


def du_tons(area):
    t = max(1.0, math.ceil(area / 450.0 * 2) / 2.0)
    return t


def unit_record(num):
    r = ROOMS[num]
    area = lofts.unit_area(num) + LOFTS.get(num, 0.0)        # 220.11: outside dimensions, each floor
    cond = r["area"] + LOFTS_IN.get(num, 0.0)                 # conditioned floor area, inside the walls
    tons = du_tons(cond)
    hp_va = tons * HP_KVA_PER_TON * 1000
    gen_ltg = nec.DWELLING_VA_FT2 * area
    sa = 2 * nec.SMALL_APPL_VA + nec.LAUNDRY_VA
    appl = sum(a[2] for a in DU_APPL)
    general = gen_ltg + sa + appl
    # 220.82(B): first 10 kVA of all other load at 100 %, remainder at 40 %
    demand_other = min(general, 10000) + 0.40 * max(0.0, general - 10000)
    # 220.82(C)(2): heat pump without supplementary heat, 100 % of nameplate (compressor + air handler);
    # the same unit cools, so (C)(1) and (C)(2) are the same equipment and counted once
    hvac = hp_va + AHU_VA
    demand = demand_other + hvac
    amps = demand / V                       # 120/208 V single-phase 3-wire: VA / 208
    ocpd = nec.std_ocpd_at_least(amps)
    ocpd = max(ocpd, 100)
    panel = 125 if ocpd <= 125 else 225
    return dict(number=num, name=r["name"], level=r["level"], area=round(area, 1), area_cond=round(cond, 1), tons=tons,
                gen_ltg_va=round(gen_ltg), sa_laundry_va=sa, appliance_va=appl, general_va=round(general),
                demand_other_va=round(demand_other), hvac_va=round(hvac), demand_va=round(demand),
                amps=round(amps, 1), feeder_ocpd=ocpd, panel_bus=panel, panel=f"U-{num}")


UNITS = [unit_record(n) for n in DU_NUMBERS]


def hp_branch_len(u):
    """Unit panel to the roof heat pump: to the riser, up to the roof (R2), 20 ft on the roof, drops at both ends."""
    px, py = u["panel_xy"]
    return (abs(px - RISER_XY[0]) + abs(py - RISER_XY[1]) + (LEVEL_ELEV["R2"] - level_z(u["level"]))
            + 20.0 + 2 * 9.0)


# Breaker types: the protection a circuit's own breaker gives, as a short code printed after the circuit's load name
# on the panel schedules ("Refrigerator [GFCI]": panels.py name, revit/py/b4_circuits.py), with this legend in the
# schedule's header notes (revit/py/b3_place.py, from design.json) and in Section 26 24 16 (reports.py). A circuit whose
# protection a GFCI receptacle gives (the unit bathroom and washer receptacles, the GFCI receptacles of the garage, the
# kitchen and the elevators, the roof service receptacles) has no code: the receptacle is the GFCI. The legend texts
# are short: Revit prints the header notes on one line, cut at 250 characters, and the line must fit across the
# schedule (sheetset.py layout check, as b3_place.py writes it: "BREAKER TYPES: [ST] SHUNT TRIP; ...").
BKR = {"AFCI": "combination AFCI", "DF": "dual-function AFCI/GFCI", "GFCI": "GFCI",
       "CL A GFCI": "Class A GFCI, 422.5(A)", "ST": "shunt trip"}
# NEC 2020 210.12(A) as the NYC EC 2025 adopts it (Local Law 128 of 2024): its Exception No. 2 leaves AFCI protection
# off, in multifamily dwellings greater than 3 stories (this building), (a) every receptacle outlet in a kitchen and
# (b) the receptacle outlets in laundry areas that supply laundry equipment. So the kitchenette receptacle circuits of
# the units (countertop, refrigerator, dishwasher, disposer, microwave/hood) and the washer circuit are not AFCI; the
# lighting, general-purpose receptacle and smoke/CO alarm circuits are (210.12(A): the rooms and areas it lists).


def unit_branch_circuits(u):
    """Branch-circuit list for a unit panel (used for the panel schedule and for checking the panel); bkr is the
    breaker type (BKR) where the breaker gives the protection."""
    area = u["area_cond"]           # the allowance by the conditioned floor area (unit_record)
    ckts = []
    n_ltg = max(2, math.ceil(area * 3.0 / 1440 * 0.5 + 0.5))     # 3 VA/ft2 split lighting/receptacles
    n_rec = max(2, math.ceil(area / 400.0))
    # 210.11(B): the lighting and general-purpose receptacle circuits serve at least the 220.14(J) load of the unit's
    # floor area from the outside dimensions
    assert 120 * (15 * n_ltg + 20 * n_rec) >= nec.DWELLING_VA_FT2 * u["area"], f"{u['panel']}: too few circuits"
    for i in range(n_ltg):
        ckts.append(dict(desc=f"Lighting {i + 1}", va=round(area * 0.9 / n_ltg), poles=1, a=15,
                         wire="14", prot="AFCI", bkr="AFCI", note="dimmers, 65 lm/W lamps (C405.3.3)"))
    for i in range(n_rec):
        ckts.append(dict(desc=f"Receptacles {i + 1}", va=180 * 6, poles=1, a=20, wire="12", prot="AFCI", bkr="AFCI"))
    # the small-appliance circuits: a GFCI breaker, as a kitchen wall receptacle within 6 ft of the sink may join one
    # (devices.py sink rule); the countertop receptacles are GFCI receptacles as well
    for i in range(2):
        ckts.append(dict(desc=f"Kitchen countertop SA {i + 1}", va=1500, poles=1, a=20, wire="12",
                         prot="GFCI", bkr="GFCI", note="210.11(C)(1), 210.8(A)(6); no AFCI, 210.12(A) Exc. 2"))
    # the washer and bathroom circuits: GFCI receptacles (devices.py UNIT_APPL, BATH_REC), a plain breaker
    ckts.append(dict(desc="Laundry (washer)", va=1500, poles=1, a=20, wire="12", prot="GFCI", bkr="",
                     note="210.11(C)(2), 210.8(A)(10): GFCI receptacle; no AFCI, 210.12(A) Exc. 2"))
    ckts.append(dict(desc="Bathroom receptacles", va=1500, poles=1, a=20, wire="12", prot="GFCI", bkr="",
                     note="210.11(C)(3); GFCI receptacles"))
    for key, desc, va, volts, poles, a, note in DU_APPL:
        if key == "ERV":
            continue
        # 210.8(D) dishwasher; 210.8(A)(10) laundry area, which in the 2020 NEC covers the 208 V dryer receptacle too;
        # 210.8(A)(7): the refrigerator, disposer and microwave/hood receptacles are within 6 ft of the kitchenette sink
        # (unit 405 on E-204) and not readily accessible (behind the refrigerator, in the sink base and in the cabinet
        # above), so their GFCI protection is a GFCI breaker; kitchen receptacle outlets, so no AFCI (210.12(A)
        # Exception No. 2, above)
        prot = {"DW": "GFCI", "DISP": "GFCI", "DRYER": "GFCI", "REF": "GFCI", "MW": "GFCI"}.get(key, "")
        if key == "DRYER":
            note = (note + "; " if note else "") + "2-pole GFCI breaker, 210.8(A)(10)"
        if key in ("REF", "DISP", "MW"):
            note = (note + "; " if note else "") + "GFCI at the breaker, 210.8(A)(7)"
        wire = nec.wire_for_ocpd(a, "12")
        ckts.append(dict(desc=desc.split(",")[0], va=va, poles=poles, a=a, wire=wire, prot=prot, bkr=prot,
                         note=note))
    hp_amps = u["tons"] * HP_KVA_PER_TON * 1000 / V
    mca = 1.25 * hp_amps
    mocp = nec.std_ocpd_at_least(mca * 1.4)
    # roof run from the unit panel: to the riser, up to the roof, 20 ft across the roof, ceiling drops at both ends
    run = round(hp_branch_len(u))
    wire = nec.wire_for_ampacity(mca, "12")
    while nec.vdrop_pct(hp_amps, run, wire, V, False) > BRANCH_VD:
        wire = nec.next_size(wire)
    vd = nec.vdrop_pct(hp_amps, run, wire, V, False)
    # 210.8(F): an outdoor outlet of a dwelling on a single-phase circuit of 150 V or less to ground and 50 A or less is
    # GFCI protected. The NYC amendments leave 210.8 as it is, and the exception for listed HVAC equipment (TIA 20-19)
    # expired on September 1, 2026, so the roof heat-pump circuits of 50 A or less get a 2-pole GFCI breaker.
    gfci = mocp <= 50
    ckts.append(dict(desc=f"Heat pump outdoor unit, {u['tons']:.1f} ton (roof)", va=round(u["tons"] * HP_KVA_PER_TON * 1000),
                     poles=2, a=mocp, wire=wire, prot="GFCI" if gfci else "", bkr="GFCI" if gfci else "",
                     run_ft=round(run), vd_pct=round(vd, 2),
                     note=f"440.33: MCA {mca:.1f} A, MOCP {mocp} A (assumed nameplate); {round(run)} ft, VD {vd:.1f} %"
                          + ("; upsized for voltage drop, EGC increased (250.122(B))"
                             if wire != nec.wire_for_ampacity(mca, "12") else "")
                          + ("; 2-pole GFCI breaker, 210.8(F)" if gfci else "")))
    ckts.append(dict(desc="Heat pump air handler", va=AHU_VA, poles=2, a=15, wire="14", prot="", bkr=""))
    ckts.append(dict(desc="Smoke/CO alarms, ERV", va=300, poles=1, a=15, wire="14", prot="AFCI", bkr="AFCI",
                     note="on a lighting circuit's area, not a GFCI circuit"))
    assert all(c["bkr"] in BKR or not c["bkr"] for c in ckts), "a unit circuit with a breaker type not in BKR"
    return ckts


# ----------------------------------------------------------------------------------------------
# Riser, panel locations and feeder routes
# ----------------------------------------------------------------------------------------------
MAIN_ROOM = "P05"                     # Utility room at the parking level: service, meters, house panels
EM_ROOM = "107"                       # L1 utility room: central lighting inverter and emergency panel
# ELI-1 and LP-EM on the east wall of utility 107 (the north wall carries the domestic water piping and ducts,
# COORD-01). panels.py places them here; the LP-EM feeder below is routed between them.
ELI_XY, LPEM_XY = (8.0, 32.0), (8.0, 26.8)
RISER_XY = (53.0, 4.0)                # unit feeder riser at the east end of the corridors: sets the feeder lengths; no
                                      # electrical room is drawn there (SPEC-01)
MSB_XY = (60.0, -26.5)                # main switchboard along the south wall of P05
CEIL_DROP = 15.0                      # ft added for drops and terminations
GARAGE_Z = LEVEL_ELEV["Parking"]


def level_z(level):
    return LEVEL_ELEV[level]


def room_anchor(num, toward):
    """Point on the room boundary closest to `toward`, pulled 1 ft into the room."""
    r = ROOMS[num]
    loop = r["loops"][0]
    best = None
    for i in range(len(loop) - 1):
        (x0, y0), (x1, y1) = loop[i], loop[i + 1]
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        if L2 < 1e-9:
            continue
        t = max(0.05, min(0.95, ((toward[0] - x0) * dx + (toward[1] - y0) * dy) / L2))
        px, py = x0 + t * dx, y0 + t * dy
        d = math.hypot(px - toward[0], py - toward[1])
        if best is None or d < best[0]:
            L = math.sqrt(L2)
            nx, ny = -dy / L, dx / L                      # left normal; check inside with centroid
            cx, cy = r["pt"][0], r["pt"][1]
            if (cx - px) * nx + (cy - py) * ny < 0:
                nx, ny = -nx, -ny
            best = (d, px + nx * 1.0, py + ny * 1.0)
    return round(best[1], 2), round(best[2], 2)


# Tenant panel spots: NEC 110.26 working and dedicated space, 240.24. A tenant panel goes on the outline of the tenant's
# first room at the point nearest `toward` (room_anchor): the unit feeder riser, or for the restaurant its kitchen (back
# of house: the staff side of the service counter, out of the dining room and the restroom corridor). panel_spot checks
# the panel as place.py sets it there (wall_spot: on the nearest side of the outline, which runs on the wall face,
# centred on that point, its back on the face) and, where it fails, takes the nearest spot along the outline that
# passes (panel_fails):
#   110.26(A): the working space in front of the enclosure, 3 ft deep ((A)(1), Condition 1: 120/208 V is 150 V or less
#     to ground), the width of the panel or 30 in, whichever is greater ((A)(2)), 6.5 ft high ((A)(3)); inside the
#     room and on the panel's floor, clear of walls, door leaves and swings, stairs, fixed casework (CASEWORK: the
#     export has none) and the equipment of the linked models ((B));
#   110.26(E)(1)(a): no equipment of the linked models in the footprint of the panel from the floor to 6 ft above the
#     panel or to the structural ceiling, whichever is lower, and no structure lower than the top of the panel. Ducts
#     and pipes are not in the exports: b6_coord.py checks the same space against them in Revit (coord.json zones) and
#     slides a panel clear (panel_fixes, nudges.py);
#   a solid wall behind the panel, standing from the floor to the top of the panel or higher (not a knee wall or a
#     counter front): no storefront or other curtain wall, window or door;
#   the wall it hangs on free: no lighting control where place.py puts the room's control (control_spots: by a door
#     of the room), which would sit in the face of the panel;
#   240.24(A): the top of the panel, above its highest breaker handle, no higher than 6 ft 7 in; (E) not in a
#     bathroom; (F) not over the steps of a stair (no stair under the panel or in its working space).
# The same check holds for every panel on a wall of a room: the unit panels below (UNIT_PANEL_XY) and the house panels
# (EVP_XY), and place.py checks every placed panelboard again at its final spot (coordination moves included).
PANEL_BODY = {"panelboard": (1.67, 0.5, 1.5), "unit_panel": (1.25, 0.33, 3.0)}   # W, D, bottom ft (b2_families EQUIP)
PANEL_TOP = 6.5                       # ft over the floor: top of SNW Panelboard 3PH and 1PH (b2_families.py: z0 + H)
TOP_HANDLE = 6.0 + 7.0 / 12           # 240.24(A)
WORK_DEPTH, WORK_WIDTH, WORK_HEIGHT = 3.0, 2.5, 6.5   # 110.26(A)(1) Condition 1, (A)(2), (A)(3)
DEDICATED_OVER = 6.0                  # 110.26(E)(1)(a): over the equipment, or to the structural ceiling if lower
SPOT_STEP = 0.25                      # ft between the spots panel_spot tries along the outline
SPOT_PULL = 0.25                      # ft: a spot it finds goes to place.py this far into the room (wall_snap takes it
                                      # back to the outline)
NOTCH = 0.6                           # ft: a working space point outside the outline but this close to it is in a jog
                                      # of the outline (a pilaster or column wrap), which the wall check sees
CASEWORK_CLEAR = 0.25                 # ft kept between the panel or its working space and casework read off the plans
CONTROL_ALONG = 2.5                   # place.py: a room's lighting control goes 2.5 ft along the wall from its door
CONTROL_CLEAR = 0.65                  # ft kept between a control spot and a panel body: half the widest wall control as
                                      # drawn (an LV station, 0.8 ft, annotate.CONTROL) and 0.25 ft
CONTROL_RECT = (-0.4, 0.0, 0.4, 1.2)  # the plan symbols of all the wall controls together (annotate.CONTROL)
assert PANEL_TOP <= TOP_HANDLE, "240.24(A): panel top over 6 ft 7 in"
# Fixed casework of the linked architectural model, which the export leaves out (read off the plans; x0, y0, x1, y1).
# 102: the kitchen counters (devices.py: receptacles 44 in up over them). 101: the L-shaped service counter, the
# pass-through shelf to the kitchen, the display case and the back bar.
CASEWORK = {"102": [(-99.07, 39.3, -71.0, 41.7), (-90.1, 25.45, -83.0, 28.0), (-82.2, 25.45, -70.52, 28.45)],
            "101": [(-89.72, 19.87, -85.09, 21.37), (-85.09, 18.39, -83.6, 22.13), (-89.28, 24.8, -84.27, 25.63),
                    (-80.22, 22.17, -77.23, 24.81), (-76.98, 21.19, -70.99, 24.81)]}
# The kitchen hood of Cafe Kitchen 102 (E-202 note; drawn dashed on the enlarged plan E-202.4 from sheetset.py HOODS):
# a Type I hood listed to UL 710 over the cook line HOOD_LINE, with a UL 300 wet chemical fire-extinguishing system
# (NYC FC 904.3.8.1, BC 904.12). Its canopy takes the whole west alcove of the room, wall to wall, open to the kitchen
# along x -90.10: the footprint the lighting keeps its general luminaires out of. Beside it on the west wall of the
# kitchen (wall_x, facing east; free from the south work table's end at y 28.0 to the alcove at 34.65), going south
# from the alcove: the release cabinet RC of the fire-extinguishing system (y from, y to along the wall, depth;
# devices.py puts the fire alarm monitor module MM over it), the hood control panel HCP (devices.py: a placed
# equipment connection, HOOD_CP, its center hcp_y along the wall and hcp_off ft above the floor) and the appliance
# contactor enclosure AC (one contactor for each appliance of the cook line). The other kitchen connections and the
# receptacles keep off the floor in front of them (HOOD_CTRL: the 3 ft working space in front of the 8 in deep
# enclosures, NEC 110.26(A), half a foot past AC) and out of the hood.
HOOD = dict(room="102", box=(-99.07, 34.65, -90.10, 41.70), wall_x=-90.104,
            rc=(33.55, 34.55, 0.67), hcp_y=32.50, hcp_off=4.5, ac=(29.75, 31.42, 0.67))
HOOD_LINE = ("K1", "K2", "K3", "K4")
HOOD_CTRL = (HOOD["wall_x"], 29.25, HOOD["wall_x"] + 0.67 + 3.0, HOOD["box"][1])
# K5, the dishwasher, a ventless door-type machine (KITCHEN): at the ware-washing counter on the north counter run, west
# of the cafe triple sink of the linked plumbing model (its connection at x -75.0 to -74.25), not under the hood
WARE_WASH = {"K5": (-80.52, 39.70)}
assert not any(HOOD["box"][0] <= x <= HOOD["box"][2] and HOOD["box"][1] <= y <= HOOD["box"][3]
               for x, y in WARE_WASH.values()), "the ware-washing spot is under the hood"


def hood_boxes(level):
    """Plan boxes (x0, y0, x1, y1) of the kitchen hoods on `level` (strobes.py keeps the CO strobes out of them)."""
    return [HOOD["box"]] if ROOMS[HOOD["room"]]["level"] == level else []


BATHROOM = ("Toilet", "Bath", "Restroom", "Washroom", "Shower")
_SPOT = {}
_CTRL = {}
_NP = os.path.join(ROOT, "data", "nudges.json")
NUDGES = json.load(open(_NP)) if os.path.exists(_NP) else {}       # coordination moves (calcs/nudges.py)


def stair_boxes(level):
    """Plan boxes (x0, y0, x1, y1) of the stairs on `level`: the flight of the cafe stair on the cafe floor and its
    landing on M1 (lighting.CAFE_STAIR), and the stairs inside the two-story units on the unit's floor
    (lofts.STAIRS)."""
    import lighting as L
    c = L.CAFE_STAIR
    out = [(c["x"][0], c["y"][0], c["x"][1], c["y"][1])] if c["base"] == level else []
    if c["top"] == level:
        (lx0, lx1), (ly0, ly1) = c["landing"]
        out.append((lx0, ly0, lx1, ly1))
    return out + [(s["x0"], s["y0"], s["x1"], s["y1"]) for n, s in lofts.STAIRS.items() if ROOMS[n]["level"] == level]


def _spot_data(level):
    """What panel_fails looks at on `level`, read once: wall bands with their kind and height, windows, door boxes,
    stairs, casework, and the equipment of the linked models with boxes (architectural specialty equipment, mechanical
    equipment of the HVAC model, plumbing equipment): [(what, (x0, y0, x1, y1), z0, z1)], z absolute."""
    if level not in _SPOT:
        import walls as WL
        eq = [("arch", e) for e in ARCH.get("specialty", [])]
        for name, key in (("HVAC", "mech_equipment"), ("Plumbing", "plumbing_equipment")):
            p = os.path.join(ROOT, "data", f"export_{name}.json")
            eq += [(name.lower(), e) for e in (json.load(open(p)).get(key, []) if os.path.exists(p) else [])]
        walls = [(w.get("kind") or "Basic", w["bbox"][0][2], w["bbox"][1][2], c, b)
                 for w in WL._G.get("walls", []) if w.get("bbox") and WL.shown(level, w["bbox"][0][2], w["bbox"][1][2])
                 for c, b in WL._wall_rects(w)]
        _SPOT[level] = dict(
            walls=walls, doors=WL.doors(level), stairs=stair_boxes(level),
            windows=[((b[0][0], b[0][1], b[1][0], b[1][1]), b[0][2], b[1][2]) for b in
                     (w.get("bbox") for w in WL._G.get("windows", [])) if b],
            casework=[c for num, cs in CASEWORK.items() if ROOMS[num]["level"] == level for c in cs],
            equipment=[(f"{src} {e.get('family')}", (b[0][0], b[0][1], b[1][0], b[1][1]), b[0][2], b[1][2])
                       for src, e in eq for b in [e.get("bbox")] if b])
    return _SPOT[level]


def wall_spot(num, x, y):
    """Where place.py sets a wall panel handed (x, y) in room num (place.wall_snap): the nearest point of the room's
    outline (sides of 0.5 ft or more), the unit vector along that side and the normal into the room."""
    import numpy as np
    import lighting as L
    best = None
    for loop in L.loops_xy(num):
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            ln = math.hypot(x1 - x0, y1 - y0)
            if ln < 0.5:
                continue
            t = max(0.0, min(1.0, ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / (ln * ln)))
            px, py = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
            if best is None or math.hypot(x - px, y - py) < best[0]:
                best = (math.hypot(x - px, y - py), px, py, (x1 - x0) / ln, (y1 - y0) / ln)
    _, px, py, ux, uy = best
    nx, ny = -uy, ux
    if not L.inside(np.array([px + nx * 0.5]), np.array([py + ny * 0.5]), L.loops_xy(num))[0]:
        nx, ny = -nx, -ny
    return px, py, (ux, uy), (nx, ny)


def placed_spot(name, num, xy):
    """wall_spot of panel `name` handed xy in room num, moved by a coordination move of data/nudges.json made from
    there (b6_coord.py panel_fixes), as place.py applies it: the move is applied where the point 0.5 ft in front of
    the moved panel stays in the room."""
    import numpy as np
    import lighting as L
    px, py, u, n = wall_spot(num, *xy)
    m = NUDGES.get(f"panel:{name}")
    if m and abs(m["orig"][0] - px) < 0.3 and abs(m["orig"][1] - py) < 0.3 and \
            L.inside(np.array([px + m["d"][0] + n[0] * 0.5]), np.array([py + m["d"][1] + n[1] * 0.5]),
                     L.loops_xy(num))[0]:
        px, py = px + m["d"][0], py + m["d"][1]
    return px, py, u, n


def control_spots(num):
    """The points where place.py puts the lighting control of room num, where it has one (the spaces of the lighting
    study but the garage, and the units it lights): CONTROL_ALONG ft along the wall from the room's first door, and
    the same point on the other side of the door where the first is in a wall (control_spot may take that one)."""
    if num not in _CTRL:
        import lighting as L
        import walls as WL
        out = []
        if num in {s["number"] for s in LT["spaces"] if s["number"] != "P01"} | {u["number"] for u in LT["units"]}:
            for d in ARCH["doors"]:
                xy = L.door_xy(d) if L.door_mark(d).startswith(num) else None
                if xy is None:
                    continue
                try:
                    px, py, u, n = wall_spot(num, xy[0], xy[1])
                except Exception:
                    continue
                cx, cy = px + u[0] * CONTROL_ALONG, py + u[1] * CONTROL_ALONG
                out = [(cx, cy)]
                if WL.in_wall(ROOMS[num]["level"], cx, cy, math.atan2(-n[0], n[1]), CONTROL_RECT):
                    out.append((2 * px - cx, 2 * py - cy))
                break
        _CTRL[num] = out
    return _CTRL[num]


def panel_head(num, px, py, u, n, kind="panelboard"):
    """The floor under a panel of `kind` set at (px, py) on the outline of room num (u along the outline, n into the
    room) and the structure over it: (floor z, z of the underside of the lowest structure over the body of the panel
    or None, what that is), z absolute. The structure is that of every level, the M1 mezzanine included (place.py
    hands the height of the dedicated space it leaves to b6_coord.py)."""
    import lighting as L
    import overhead as OH
    w, dep, _ = PANEL_BODY[kind]
    body = [(px + u[0] * a + n[0] * d, py + u[1] * a + n[1] * d) for a, d in ((-w / 2, 0.05), (w / 2, 0.05),
                                                                              (w / 2, dep), (-w / 2, dep))]
    cx, cy = px + n[0] * dep / 2, py + n[1] * dep / 2
    fz = OH.floor_at(cx, cy, L.floor_ref(ROOMS[num]["level"], cx, cy))[0]
    return (fz, *OH.head_at(cx, cy, fz, pts=body, ceilings=False))


def panel_fails(num, px, py, u, n, kind="panelboard"):
    """Why a panel of `kind` set at (px, py) on the outline of room num fails 110.26 / 240.24 (see above); [] where it
    passes. u runs along the outline, n into the room. The working space is the width of the panel or 30 in, whichever
    is greater, in front of the whole panel: centred on it, or flush with either side of it where that one is clear."""
    import numpy as np
    import lighting as L
    import overhead as OH
    import walls as WL
    level = ROOMS[num]["level"]
    w, dep, z0 = PANEL_BODY[kind]
    ww = max(WORK_WIDTH, w)
    S = _spot_data(level)
    loops = L.loops_xy(num)

    def rect(a0, a1, d0, d1):
        return [(px + u[0] * a + n[0] * d, py + u[1] * a + n[1] * d) for a, d in ((a0, d0), (a1, d0), (a1, d1),
                                                                                (a0, d1))]

    def box(c):
        return min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c)

    def meets(b, c, tol=0.0):
        return b[0] < c[2] - tol and c[0] < b[2] - tol and b[1] < c[3] - tol and c[1] < b[3] - tol

    fz, head, what = panel_head(num, px, py, u, n, kind)

    def work_fails(o):
        work = rect(o - ww / 2, o + ww / 2, dep, dep + WORK_DEPTH)
        wb = box(work)
        why = []
        A, B = np.meshgrid(np.linspace(o - ww / 2, o + ww / 2, 11), np.linspace(dep, dep + WORK_DEPTH, 13))
        X, Y = px + u[0] * A.ravel() + n[0] * B.ravel(), py + u[1] * A.ravel() + n[1] * B.ravel()
        out = ~L.inside(X, Y, loops)
        if out.any() and (L.dist_all(X[out], Y[out], loops) > NOTCH).any():
            why.append("working space leaves the room")
        if any(abs(OH.floor_at(x, y, L.floor_ref(level, x, y))[0] - fz) > 0.1 for x, y in zip(X[::13], Y[::13])):
            why.append("step in the working space")
        if any(meets(b, wb) and WL.polys_hit(c, work, 0.01) for _, _, _, c, b in S["walls"]):
            why.append("wall in the working space")
        if any(meets(d, wb, 0.1) for d in S["doors"]):
            why.append("door in the working space")
        if any(meets(s, wb) for s in S["stairs"]):
            why.append("stair in the working space")
        if any(meets(c, wb, -CASEWORK_CLEAR) for c in S["casework"]):
            why.append("casework in the working space")
        why += [f"{what} in the working space" for what, b, za, zb in S["equipment"]
                if meets(b, wb) and za < fz + WORK_HEIGHT and zb > fz + 0.05]
        return why

    why = []
    for o in (0.0, (w - ww) / 2, (ww - w) / 2) if ww > w else (0.0,):
        r = work_fails(o)
        if not r:
            why = []
            break
        why = why or r                      # the centred working space's reasons
    body, back = rect(-w / 2, w / 2, 0.05, dep), rect(-w / 2, w / 2, -1.0, 0.0)
    bb, kb = box(body), box(back)
    if any(k in (ROOMS[num].get("name") or "") for k in BATHROOM):
        why.append("in a bathroom")
    if any(meets(b, bb) and WL.polys_hit(c, body, 0.01) for _, _, _, c, b in S["walls"]):
        why.append("wall in the panel's place")
    # the wall behind: a wall band 0.15 ft behind the middle and both ends of the back, of a wall that stands from the
    # bottom of the panel or lower to its top or higher (a knee wall or a counter front does not hold a panel); no
    # glass up to 1 ft behind
    for a in (-w / 2 + 0.1, 0.0, w / 2 - 0.1):
        x, y = px + u[0] * a - n[0] * 0.15, py + u[1] * a - n[1] * 0.15
        if not any(za <= fz + z0 + 0.05 and zb >= fz + PANEL_TOP - 0.05 and b[0] <= x <= b[2] and
                   b[1] <= y <= b[3] and WL.in_poly(x, y, c) for _, za, zb, c, b in S["walls"]):
            why.append("no wall behind")
            break
    if any(k == "Curtain" and meets(b, kb) and WL.polys_hit(c, back, 0.01) and za < fz + PANEL_TOP and
           zb > fz + z0 for k, za, zb, c, b in S["walls"]) or \
            any(meets(b, kb) and za < fz + PANEL_TOP and zb > fz + z0 for b, za, zb in S["windows"]):
        why.append("storefront, curtain wall or window behind")
    if any(meets(d, bb, 0.1) or meets(d, kb, 0.1) for d in S["doors"]):
        why.append("door at the panel")
    if any(meets((x - CONTROL_CLEAR, y - CONTROL_CLEAR, x + CONTROL_CLEAR, y + CONTROL_CLEAR), bb)
           for x, y in control_spots(num)):
        why.append("lighting control at the panel")
    if any(meets(s, bb) for s in S["stairs"]):
        why.append("stair at the panel")
    if any(meets(c, bb, -CASEWORK_CLEAR) for c in S["casework"]):
        why.append("casework at the panel")
    if head is not None and head < fz + PANEL_TOP:
        why.append(f"{what} lower than the top of the panel")
    top = min(fz + PANEL_TOP + DEDICATED_OVER, head if head is not None else 1e9)
    why += [f"{what} in the dedicated space" for what, b, za, zb in S["equipment"]
            if meets(b, bb) and za < top and zb > fz + 0.05]
    return why


def panel_spot(num, toward, kind="panelboard", name=None):
    """(x, y) for place.py to set a panel of `kind` in room num at: the anchor nearest `toward` (room_anchor) where the
    panel passes there (panel_fails; with the coordination move of panel `name` made from there, placed_spot), else
    the nearest spot along the outline of the room that passes, SPOT_PULL in."""
    a = room_anchor(num, toward)
    if not panel_fails(num, *placed_spot(name, num, a), kind):
        return a
    import lighting as L
    w = PANEL_BODY[kind][0]
    cands = []
    loop = L.loops_xy(num)[0]
    for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
        ln = math.hypot(x1 - x0, y1 - y0)
        for k in range(int((ln - w) / SPOT_STEP + 1e-9) + 1 if ln >= w else 0):
            s = w / 2 + k * SPOT_STEP
            x, y = x0 + (x1 - x0) * s / ln, y0 + (y1 - y0) * s / ln
            cands.append((math.hypot(x - toward[0], y - toward[1]), x, y))
    for _, x, y in sorted(cands):
        px, py, u, n = wall_spot(num, x, y)
        if math.hypot(px - x, py - y) > 0.01 or panel_fails(num, px, py, u, n, kind):
            continue
        spot = round(px + n[0] * SPOT_PULL, 2), round(py + n[1] * SPOT_PULL, 2)
        if math.hypot(*(p - q for p, q in zip(wall_spot(num, *spot)[:2], (px, py)))) < 0.02:
            return spot
    raise AssertionError(f"no spot on the outline of room {num} passes 110.26 / 240.24 for a {kind}")


def tenant_panel_xy(rooms, use):
    """The spot of a tenant panel (panel_spot): nearest the unit feeder riser, the restaurant's nearest its kitchen
    (rooms[1]), back of house."""
    name = next(t[0] for t in TENANTS if t[1] == rooms)
    return panel_spot(rooms[0], ROOMS[rooms[1]]["pt"][:2] if use == "restaurant" else RISER_XY, name=name)


def corridor_centroid(level):
    for n, r in ROOMS.items():
        if r["level"] == level and r["name"] == "Corridor":
            return r["pt"][0], r["pt"][1]
    return RISER_XY


def route_len(xy_from, z_from, xy_to, z_to, via_riser=True):
    if via_riser:
        h = abs(xy_from[0] - RISER_XY[0]) + abs(xy_from[1] - RISER_XY[1])
        h += abs(xy_to[0] - RISER_XY[0]) + abs(xy_to[1] - RISER_XY[1])
    else:
        h = abs(xy_from[0] - xy_to[0]) + abs(xy_from[1] - xy_to[1])
    return h + abs(z_to - z_from) + 2 * 9.0 + CEIL_DROP     # up to/down from ceiling at both ends


# Unit panels go on the unit's own wall nearest the corridor (room_anchor), except where that spot is in the bathroom
# or the laundry closet (NEC 240.24(E)): rooms are whole units, so the anchor does not see them. There the panel
# goes 1 ft inside another wall of the same unit, and place.py snaps it to that wall: the entry-hall wall of the
# two-story studios 204 and 406; the corridor wall of corner units 309 and 410, east of the reach-in closet beside
# the bathroom (its opening is at x 53.45; no panel in or at a clothes closet, 240.24(D)) and short of the entry
# vestibule (x 56.45); and the entry-foyer wall south of the entry door in 507.
# Every unit panel is checked as the tenant panels are (panel_fails, at the spot place.py sets it, a coordination move
# of nudges.json included: U-405 passes only 1 ft west of its anchor, where COORD-01 moved it). The whole-unit rooms
# hide the bathrooms and closets from that check, so a unit whose spot fails gets a hand point here, read off the
# plans, rather than one the outline search (panel_spot) finds. The stacked studios 203, 304, 404 and 504: at the
# anchor beside the entry door the 30 in working space did not fit between the door swing and the party wall
# (2.0 ft clear, 1.4 ft at doors 203A and 504B, whose frames the panel body also met). Their panels go on the party
# wall, facing west, north of the door swing and 0.33 ft short of the column wrap at y 18.21, not in the bathroom,
# closets or kitchen on the far side of the unit. U-204 and U-406 are on the other face of that wall (2-hr), so they
# go 0.5 ft south, still clear of the swing of door 204A / 406B: the two recessed panels are 2 ft apart along the wall
# (place.py BACK_TO_BACK).
UNIT_PANEL_XY = {"204": (-18.76, 14.0), "406": (-18.76, 14.0), "309": (55.0, 10.26), "410": (55.0, 10.26),
                 "507": (52.38, 2.0), "203": (-20.99, 17.25), "304": (-20.99, 17.25), "404": (-20.99, 17.25),
                 "504": (-20.99, 17.25)}
for u in UNITS:
    c = corridor_centroid(u["level"] if u["level"] != "L1 - Block 37" else "L2")
    u["panel_xy"] = UNIT_PANEL_XY.get(u["number"]) or room_anchor(u["number"], c)
    u["panel_level"] = u["level"]
    _why = panel_fails(u["number"], *placed_spot(u["panel"], u["number"], u["panel_xy"]), "unit_panel")
    assert not _why, (f"unit panel {u['panel']} at {u['panel_xy']}: {', '.join(_why)} (110.26, 240.24); give it a "
                      f"spot in UNIT_PANEL_XY (panel_spot suggests one) off the bathroom and closets")


# ----------------------------------------------------------------------------------------------
# Commercial tenants, one Con Edison meter each. NYCECC C405.6.2: a meter or sub-meter for each covered tenant space
# (terms as defined in Admin Code 28-311.2; under 28-311.3 a space with its own dedicated meter needs no sub-meter)
# ----------------------------------------------------------------------------------------------
VRF_KVA_PER_TON = 1.75       # VRF heat pump incl. indoor fan coils, heating-mode input (assumed)
TENANTS = [
    # panel, rooms, use, ft2/ton
    ("RP-105", ["105"], "retail", 300.0),
    ("RP-108", ["108"], "retail", 300.0),
    ("RP-109", ["109"], "retail", 300.0),
    ("OP-301", ["301"], "office", 350.0),
    ("OP-401", ["401"], "office", 350.0),
    ("OP-501", ["501"], "office", 350.0),
    ("KP-101", ["101", "102", "200"], "restaurant", 250.0),
]

# Restaurant kitchen equipment (all electric), assumed catalogue ratings, 208 V 3-phase unless noted
KITCHEN = [
    ("K1", "Combination oven, 10-pan", 11000, 3, 50),
    ("K2", "Induction range, 4 hob with oven", 14000, 3, 50),
    ("K3", "Fryer, 50 lb", 14000, 3, 50),
    ("K4", "Griddle, 36 in", 10800, 3, 40),
    # K5: the breaker no larger than the maximum protective device marked on the unit (NEC 422.11(A), 110.3(B)): a
    # typical maker's data for a 208 V 3-phase ventless door-type machine with booster of this size (about 53.5 A)
    # gives a 60 A minimum supply circuit ampacity and a 60 A maximum protective device. Class A GFCI protection (NEC
    # 422.5(A)(7)): panels.py, its load name "K5 <this> [CL A GFCI]" (BKR) short enough to print in full in the panel
    # schedule's description column (sheetset.py layout check).
    ("K5", "Dishwasher, ventless, with booster", 18500, 3, 60),
    ("K6", "Espresso machine, 208 V 1-ph", 5600, 2, 35),
    ("K7", "Heat-pump water heater, commercial, 6 kW backup", 6000, 3, 25),
]
KITCHEN_OTHER = [
    # not subject to 220.56 (motors, refrigeration, ventilation). K8, K10 and K11 stand on the roof (KITCHEN_ROOF):
    # their load names end "(roof), with disconnect" (panels.py), short enough to print in full in the panel
    # schedule's description column (sheetset.py layout check, 247 pt; the longest name a printed set has shown in
    # full is 239.7 pt, so these stay near it); the 2-pole K8 is 208 V 1-ph, the 3-pole K10 and K11 208 V 3-ph
    ("K8", "Walk-in condensing unit, 1.5 hp", 2496, 2, 20, "Table 430.248: 12 A x 208"),
    ("K9", "Walk-in cooler evaporator", 360, 1, 15, ""),
    ("K10", "Hood exhaust fan, 2 hp", 2702, 3, 15, "Table 430.250: 7.5 A"),
    ("K11", "Make-up air unit, 7.5 ton", 13125, 3, 60, "heat pump, assumed 1.75 kVA/ton"),
    ("K12", "Ice machine", 1440, 1, 20, ""),
    ("K13", "Reach-in refrigerators (3), cord and plug", 2160, 1, 20, "3 x 720 VA"),
]
# The hood control panel HCP (HOOD): the hood lights and the controls that start the exhaust fan K10 and the make-up
# air unit K11, 120 V, on a circuit of its own that the hood's fire-extinguishing system does not trip, as it must run
# K10 through a discharge (E-202 note). An allowance, continuous (the hood lights are on whenever the kitchen works),
# counted with the sign and controls circuits of the tenant at 125 % (tenant_record misc).
HOOD_CP = ("K14", "Hood control panel (HCP), hood lights", 500.0, 1, 15)
# The kitchen equipment on the roof (E-202 kitchen roof equipment note; devices.py places each as an equipment
# connection there, as the VRF heat pumps of the roof are, and panels.py names its circuit "(roof), with disconnect"):
# the roof over Cafe Kitchen 102 is R2, the main roof, under the green roof R100 (its decking and turf 1.1 to 1.25 ft
# over R2). Over the hood alcove the roof is a pocket 9.2 ft by 7.0 ft between walls 12 ft tall (the elevator 1
# bulkhead to the south, the stair S1 bulkhead to the west) and the 4.67 ft north parapet, with a sanitary vent and a
# roof drain of the plumbing model in it; east of it a strip of decking about 7 ft wide runs between the parapet and a
# planter, above operable windows of levels 3 and 5 in the north wall. The outlet of the hood exhaust fan K10 keeps
# 10 ft (5 ft under the exception of NYC MC 506.3.13.3) from the walls standing on the roof, from the operable windows
# and from the make-up air intake, so K10 can stand neither in the pocket nor in the strip. It stands on the green roof
# east of them, where it clears every one by the full 10 ft (kitchen_fan_clearances, below); the grease duct rises from
# the hood in its own enclosure and HVAC carries it on to the fan (hood RFI of COORD-01). The make-up air unit K11
# stands in the strip beside the alcove and the walk-in condensing unit K8 over the alcove's northeast corner, both far
# from the fan's outlet. Each has its lockable disconnect within sight of it, on the roof beside it (NEC 430.102(B) for
# the fan, 440.14 for K8 and K11; 110.25), and a service receptacle stands within 25 ft of them (210.63(A);
# KITCHEN_ROOF_REC). Their circuits leave the kitchen ceiling in a chase of their own at KITCHEN_CHASE, not in the
# grease duct enclosure (NYC MC 506.3.11: the enclosure serves a single grease duct and contains no other ducts, piping
# or wiring), and rise to the roof. The hood RFI of COORD-01 asks for the chase, the walk-in cooler, the grease duct's
# route to the fan, the equipment on the roof and K11's airflow (its duct smoke detector, devices.py).
KITCHEN_ROOF = {"K10": (-72.0, 25.8), "K8": (-91.4, 40.6), "K11": (-86.8, 38.4)}
KITCHEN_ROOF_LEVEL = "R2"
KITCHEN_CHASE = (-89.6, 35.2)          # at the southeast corner of the hood alcove, out of the hood (HOOD box)
assert not (HOOD["box"][0] <= KITCHEN_CHASE[0] <= HOOD["box"][2] and HOOD["box"][1] <= KITCHEN_CHASE[1]
            <= HOOD["box"][3]), "the chase for the roof circuits is under the hood"
# The outlet of the hood exhaust fan K10 (NYC MC 506.3.13, 506.5.5): an upblast fan, its outlet KITCHEN_FAN_R ft in
# radius, discharging vertically, away from the roof surface, KITCHEN_FAN_TOP ft or more above the roof level: 40 in
# or more above the green roof deck (506.3.13.1) and above the parapet. From the edge of the outlet, in plan: 10 ft or
# more to every wall standing on the roof higher than the discharge (506.3.13.3: parts of the same building; the 5 ft
# of its exception is not taken), 2 ft or more to one no higher (506.5.5 exception: the parapet, the planter walls);
# 10 ft or more to every operable window of the building, on any story (an air intake opening into the building,
# 506.3.13.3), and to the intake of K11, taken anywhere on the unit (its point grown by KITCHEN_MUA_HALF, half the
# length of a 7.5 ton unit); and 10 ft or more to K8, out of the plume. The outlet 3 ft or more above K11's intake is
# for HVAC, which sets the heights (E-202 note). Checked against the walls and windows of the linked model
# (data/export_glazing.json).
KITCHEN_FAN_R = 1.0
KITCHEN_FAN_TOP = 5.0
KITCHEN_MUA_HALF = 3.75


def kitchen_fan_clearances():
    """Plan clearances, ft, from the edge of the outlet of hood exhaust fan K10 (KITCHEN_ROOF, KITCHEN_FAN_R; see
    above), each with what it is to: "tall", the nearest wall standing on the roof higher than the discharge
    (KITCHEN_FAN_TOP); "low", the nearest one no higher; "window", the nearest operable window of the building, any
    story; "intake", make-up air unit K11's intake anywhere on the unit; "k8", the condensing unit K8."""
    import walls as WL
    z0 = WL.LEVEL_Z[KITCHEN_ROOF_LEVEL]
    fx, fy = KITCHEN_ROOF["K10"]

    def gap(c):
        if WL.in_poly(fx, fy, c):
            return -KITCHEN_FAN_R
        out = 9e9
        for (ax, ay), (bx, by) in zip(c, c[1:] + c[:1]):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((fx - ax) * dx + (fy - ay) * dy) / ((dx * dx + dy * dy) or 1.0)))
            out = min(out, math.hypot(fx - ax - t * dx, fy - ay - t * dy))
        return out - KITCHEN_FAN_R

    out = dict(tall=(9e9, ""), low=(9e9, ""), window=(9e9, ""))
    for w in WL._G.get("walls", []):
        bb = w.get("bbox")
        if not bb or bb[1][2] <= z0 + 0.3:
            continue                    # no part of it above the roof
        k = "tall" if bb[1][2] > z0 + KITCHEN_FAN_TOP else "low"
        for c, _ in WL._wall_rects(w):
            g = gap(c)
            if g < out[k][0]:
                out[k] = (g, f"{w.get('type')}, {bb[1][2] - z0:.2f} ft over the roof")
    for w in WL._G.get("windows", []):
        if not w.get("bbox") or "fixed" in str(w.get("family")).lower():
            continue
        (x0, y0, _), (x1, y1, _) = w["bbox"]
        g = math.hypot(max(x0 - fx, 0.0, fx - x1), max(y0 - fy, 0.0, fy - y1)) - KITCHEN_FAN_R
        if g < out["window"][0]:
            out["window"] = (g, f"{w.get('family')} {w.get('type')}, {w.get('level')}")
    out["intake"] = (math.dist((fx, fy), KITCHEN_ROOF["K11"]) - KITCHEN_FAN_R - KITCHEN_MUA_HALF, "K11")
    out["k8"] = (math.dist((fx, fy), KITCHEN_ROOF["K8"]) - KITCHEN_FAN_R, "K8")
    return {k: (round(g, 2), what) for k, (g, what) in out.items()}


KITCHEN_FAN_CLEAR = kitchen_fan_clearances()
assert all(KITCHEN_FAN_CLEAR[k][0] >= v for k, v in (("tall", 10.0), ("low", 2.0), ("window", 10.0), ("intake", 10.0),
                                                     ("k8", 10.0))), \
    f"hood exhaust fan K10's outlet too near (NYC MC 506.3.13.3, 506.5.5): {KITCHEN_FAN_CLEAR}"
# The service receptacle of the kitchen equipment on the roof (NEC 210.63(A)): its circuit's load name, VA (180 VA,
# 220.14(I): a yoke of the laid-out receptacles, laid_out_yokes), poles and breaker. devices.py places it, panels.py
# gives it a KP-101 circuit of its own.
KITCHEN_ROOF_REC = ("Kitchen roof service receptacle (GFCI, 210.63)", 180.0, 1, 20)
# K9, the walk-in cooler's evaporator: a junction box on the kitchen wall nearest its walk point (devices.py), K9_OFF
# above the floor, high on the wall clear of the counters; the architectural model has no walk-in (hood RFI of COORD-01)
K9_OFF = 8.0


def kitchen_roof_circuits():
    """The KP-101 circuits of the roof equipment (KITCHEN_ROOF) with their runs and voltage drop, as the roof heat
    pumps of the units (hp_branch_len, CALC-01 Branch VD): from KP-101 to the chase, up it to the roof (R2), across the
    roof to the unit, and a 9 ft drop at each end; the conductor for the breaker (#12 at least), larger where the drop
    would pass BRANCH_VD."""
    kp = next(t for t in TENANT if t["panel"] == "KP-101")
    px, py = kp["panel_xy"]
    out = []
    for k in KITCHEN_OTHER:
        if k[0] not in KITCHEN_ROOF:
            continue
        x, y = KITCHEN_ROOF[k[0]]
        run = (abs(px - KITCHEN_CHASE[0]) + abs(py - KITCHEN_CHASE[1]) + LEVEL_ELEV[KITCHEN_ROOF_LEVEL]
               - level_z(kp["level"])
               + abs(x - KITCHEN_CHASE[0]) + abs(y - KITCHEN_CHASE[1]) + 2 * 9.0)
        three = k[3] == 3
        amps = k[2] / (SQ3 * V) if three else k[2] / V
        wire = nec.wire_for_ocpd(k[4], "12")
        base = wire
        while nec.vdrop_pct(amps, round(run), wire, V, three) > BRANCH_VD:
            wire = nec.next_size(wire)
        out.append(dict(tag=k[0], desc=k[1], va=k[2], poles=k[3], a=k[4], amps=round(amps, 1), wire=wire,
                        upsized=wire != base, run_ft=round(run), xy=[x, y],
                        vd_pct=round(nec.vdrop_pct(amps, round(run), wire, V, three), 2)))
    return out


def laid_out_yokes():
    """Receptacle yokes per tenant panel in the device layout (data/devices.json, written by devices.py from the
    room geometry only). A floor box holds two duplex receptacles."""
    p = os.path.join(ROOT, "data", "devices.json")
    out = {}
    if os.path.exists(p):
        for d in json.load(open(p))["power"]:
            n = {"DUP": 1, "CDUP": 1, "GFCI": 1, "FBOX": 2}.get(d["kind"], 0)
            if n:
                out[d["circuit"]] = out.get(d["circuit"], 0) + n
    return out


LAID_OUT = laid_out_yokes()
# Retail display track (lighting.json accent): 220.43(B) adds it to the general lighting load of the store, and its
# exception takes it at the rating of the device that limits the current to the track: one permanent current limiter
# on each run, so the track of a store counts at the sum of its limiter ratings. panels.py circuits the track at the
# same ratings and lighting.py takes them as TRK of NYCECC Equation 4-9 (LTG-01). Display lighting is on for three
# hours and more, so it is a continuous load, at 125 % in the feeder (215.2(A)(1)(a)), as the other lighting here.
TRACK_VA = {a["number"]: float(sum(r["limiter_w"] for r in a.get("runs", []))) for a in LT.get("accent", [])}
assert all(abs(TRACK_VA[a["number"]] - a.get("trk_w", TRACK_VA[a["number"]])) < 0.5 for a in LT.get("accent", [])), \
    "display track: the feeder and TRK (Eq 4-9) take different limiter ratings"
# Show windows (Article 100: any window used or designed to be used for the display of goods, open at the rear or
# not, on a platform or not): the storefronts of the stores. 220.43(A) adds at least 200 VA per linear foot of show
# window, measured along its base, to the feeder (lofts.show_windows: the glazed storefront of each store, its doors
# and the open bay of a recessed entry left out; no show-window glazing stands above them: the upper tier of glazing
# high over the storefronts of the two-story stores 108 and 109 is clerestory glazing for daylight, not used or
# designed for the display of goods, so not part of the show window; devices.py upper_glazing, the E-202 note). It is
# lighting that is on for three hours and more, so it is continuous, at 125 % (215.2(A)(1)(a)), as Annex D Example D3
# takes it. 210.62 puts a receptacle outlet within 18 in of the top of the show window for each 12 ft of its width, or
# major fraction of 12 ft (panels.py: one circuit, 180 VA per outlet, 220.14(G)(1)). The cafe glazing faces its own
# covered dining 103: a dining-room window wall, not used or designed for the display of goods, so the cafe has no
# show window.
SHOW_WINDOW_USES = ("retail",)
SHOW_WINDOW_VA_FT = 200.0
# Each tenant: a sign circuit (600.5(A): an outlet at each entrance of each tenant space accessible to pedestrians;
# the offices' entrances open off the floor corridors that visitors use, not service corridors), taken at 1,200 VA
# (220.14(F)), and a circuit for its lighting controls, EMS and fire/smoke dampers, which are always on. Both are
# continuous loads: 600.5(C) makes a sign circuit continuous for the calculations; 125 % in the feeder.
SIGN_VA = 1200.0
CONTROLS_VA = 300.0


def show_window_outlets(ft):
    """210.62: receptacle outlets for a show window ft long, one for each 12 ft or major fraction of 12 ft (one at
    least)."""
    n, rest = divmod(ft, 12.0)
    return max(1, int(n) + (1 if rest > 6.0 else 0)) if ft > 0 else 0


def tenant_record(panel, rooms, use, ft2_ton):
    # 220.12(A): the Table 220.12 unit load on the floor area of 220.11, from the outside dimensions of each floor of the
    # tenant space (lofts.space_area: its rooms and the rooms behind its own doors that have no room element in the
    # model, as its toilet rooms, to the outside face of its exterior walls and the far face of its demising walls, as
    # the dwelling units); 220.14(K) takes its 1 VA/ft2 on the same area. The conditioned area inside the walls (the
    # room areas of the model) sizes the heat pump and the receptacle allowance (one yoke per 100 or 150 ft2, and 401's
    # yokes per square foot in the offices drawn by reference to it).
    pockets = []
    area = lofts.space_area(rooms, pockets)
    cond = sum(ROOMS[n]["area"] for n in rooms)
    ltg = nec.UNIT_LOAD[use] * area                      # 125 % included in the 2020 table values
    track = sum(TRACK_VA.get(n, 0.0) for n in rooms)     # 220.43(B) exception: the current-limiter ratings
    track_dem = 1.25 * track                             # continuous (215.2(A)(1)(a))
    sw_ft = round(sum(s["base"] for s in lofts.show_windows(rooms)), 2) if use in SHOW_WINDOW_USES else 0.0
    sw = SHOW_WINDOW_VA_FT * sw_ft                       # 220.43(A)
    rec_count = math.ceil(cond / (100.0 if use == "office" else 150.0))
    # 220.14(I): 180 VA for every yoke actually installed. Offices 301 and 501 are drawn by reference to 401, so
    # they take 401's yokes per square foot.
    if panel in LAID_OUT:
        rec_count = max(rec_count, LAID_OUT[panel])
    elif use == "office" and "OP-401" in LAID_OUT:
        rec_count = max(rec_count, math.ceil(LAID_OUT["OP-401"] * cond / ROOMS["401"]["area"]))
    rec = rec_count * 180.0
    if use == "office":
        rec = max(rec, nec.OFFICE_RECEPT_VA_FT2 * area)          # 220.14(K)
    rec_demand = min(rec, 10000) + 0.5 * max(0.0, rec - 10000)       # Table 220.44
    tons = math.ceil(cond / ft2_ton * 2) / 2.0
    hvac = tons * VRF_KVA_PER_TON * 1000
    kitchen = kitchen_dem = other = 0.0
    if use == "restaurant":
        kitchen = sum(k[2] for k in KITCHEN)
        f = nec.t220_56(len(KITCHEN))
        two_largest = sum(sorted((k[2] for k in KITCHEN), reverse=True)[:2])
        kitchen_dem = max(kitchen * f, two_largest)
        other = sum(k[2] for k in KITCHEN_OTHER)
    # 440.33 / 430.24: 25 % of the largest motor or motor-compressor on the feeder, counted once
    motors = [hvac] + ([k[2] for k in KITCHEN_OTHER if "hp" in k[1] or "unit" in k[1]] if use == "restaurant" else [])
    motor25 = 0.25 * max(motors)
    other += motor25
    # sign (220.14(F)) and controls circuits; the restaurant's kitchen hood control panel too (HOOD_CP)
    misc = SIGN_VA + CONTROLS_VA + (HOOD_CP[2] if use == "restaurant" else 0.0)
    total = ltg + track_dem + 1.25 * sw + rec_demand + hvac + kitchen_dem + other + 1.25 * misc
    amps = total / (SQ3 * V)
    ocpd = nec.std_ocpd_at_least(amps)
    bus = next(b for b in (100, 125, 225, 400, 600) if b >= ocpd)
    xy = ROOMS[rooms[0]]["pt"][:2]
    return dict(panel=panel, rooms=rooms, use=use, area=round(area, 1), area_cond=round(cond, 1), lighting_va=round(ltg),
                pockets=[dict(doors=p["doors"], ft2=float(p["ft2"])) for p in pockets],
                track_va=round(track), track_demand_va=round(track_dem, 1),
                show_window_ft=sw_ft, show_window_va=round(sw), show_window_demand_va=round(1.25 * sw, 1),
                show_window_outlets=show_window_outlets(sw_ft),
                receptacles=rec_count, receptacle_va=round(rec), receptacle_demand_va=round(rec_demand),
                tons=tons, hvac_va=round(hvac), kitchen_connected_va=round(kitchen),
                kitchen_demand_va=round(kitchen_dem), kitchen_factor=nec.t220_56(len(KITCHEN)) if kitchen else None,
                other_va=round(other, 1), motor25_va=round(motor25), misc_va=round(misc),
                misc_demand_va=round(1.25 * misc, 1), demand_va=round(total),
                amps=round(amps, 1),
                feeder_ocpd=ocpd, panel_bus=bus, level=ROOMS[rooms[0]]["level"],
                panel_xy=tenant_panel_xy(rooms, use))


TENANT = [tenant_record(*t) for t in TENANTS]

# ----------------------------------------------------------------------------------------------
# House (owner) loads
# ----------------------------------------------------------------------------------------------
# 220.11: outside dimensions, for the Table 220.12 minimum below; with the room behind garage door P01 (the booster
# pump room, no room element in the model), which opens only to the garage
GARAGE_POCKETS = []
GARAGE_AREA = lofts.space_area(["P01"], GARAGE_POCKETS)
LED_PF = 0.9          # LED driver power factor, as in panels.py: luminaire VA = W / 0.9
ELI_KVA = 6.0         # central lighting inverter ELI-1, maximum output kVA


def n_on_em(s):
    """Luminaires of a lighting.json space on LP-EM: every em_every-th one, as panels.py circuits them."""
    every = s.get("em_every") or 0
    return math.ceil(s["count"] / every) if every else 0


def ext_on_em(it):
    """Exterior lighting items fed from LP-EM: the exit-landing sconces (BC 1008.3.2 item 5)."""
    return it.get("panel") == "LP-EM" or it["area"].startswith("Building entrances")


# Lighting on LP-H: the luminaires of the house spaces that are not on LP-EM, and the exterior items not on LP-EM.
# The egress lighting (garage, P05, lobby, corridors, stairs, exit landings) is on LP-EM, inside the ELI-1 input load,
# so it is not counted again here.
LPH_SPACES = [s for s in LT["spaces"] if s["panel"] == "LP-H" and s["count"] > n_on_em(s)]
LPH_LTG_VA = sum(s["watts"] * (s["count"] - n_on_em(s)) / s["count"] for s in LPH_SPACES) / LED_PF
LPH_EXT = [it for it in LT["exterior"]["items"] if not ext_on_em(it)]
LPH_EXT_VA = sum(it["watts"] for it in LPH_EXT) / LED_PF
# LP-EM luminaires, for the check that the ELI-1 allowance covers them with the garage at its Table 220.12 minimum
EM_VA = {s["number"]: s["watts"] * n_on_em(s) / s["count"] / LED_PF for s in LT["spaces"] if n_on_em(s)}
EM_VA.update({s["number"]: s["watts"] / LED_PF for s in LT["stairs"] if s["panel"] == "LP-EM"})
EM_VA.update({it["area"]: it["watts"] / LED_PF for it in LT["exterior"]["items"] if ext_on_em(it)})
GARAGE_MIN_VA = nec.UNIT_LOAD["parking garage"] * GARAGE_AREA          # Table 220.12, 125 % included
EM_CHECK_VA = GARAGE_MIN_VA + 1.25 * sum(va for k, va in EM_VA.items() if k != "P01")
assert EM_CHECK_VA <= ELI_KVA * 1000 * 1.25, f"ELI-1 input allowance below the LP-EM loads ({EM_CHECK_VA:,.0f} VA)"
# elevator auxiliary circuits on LP-H, one set per car (620.22(A), 620.23(A), 620.24(A))
ELEV_CAR_VA = 1200        # car lights, fan and car-top receptacle
ELEV_MR_REC_VA = 180 * 1  # machine-room duplex receptacle (620.23(C): at least one), 180 VA per yoke (220.14(I))
ELEV_PIT_VA = 900         # pit lighting and receptacle
MR_VA_EACH = 2400         # machine-room ductless cooling unit, 1 ton, 208 V 1-ph
HOUSE = [
    # tag, description, VA, kind ('motor', 'elev', 'cont' x 1.25, 'rec', 'heat'), phases, notes
    ("HL", "House lighting on LP-H: " + ", ".join(f"{s['number']} {s['name']}" for s in LPH_SPACES),
     round(LPH_LTG_VA), "cont", 3, "LTG-01 luminaires / 0.9 pf, x 1.25 (210.19, continuous); the egress lighting "
                                   "(garage, P05 and 107, lobby, corridors, stairs) is on LP-EM, in ELI"),
    ("XL", "Exterior lighting on LP-H: " + ", ".join(it["area"].split(" (")[0] for it in LPH_EXT),
     round(LPH_EXT_VA), "cont", 3, "LTG-01 luminaires / 0.9 pf, x 1.25 (continuous); the exit-landing sconces are "
                                   "on LP-EM, in ELI"),
    ("ELI", f"Central lighting inverter ELI-1, {ELI_KVA:.0f} kVA: all LP-EM loads (egress lighting of the garage, "
            "P05 and 107, lobby, corridors and stairs, exit-landing sconces, exit signs)", ELI_KVA * 1000 * 1.25,
     "cont", 3,
     f"input at full output plus recharge, continuous; covers every LP-EM load, the garage general lighting taken "
     f"at its Table 220.12 minimum ({nec.UNIT_LOAD['parking garage']:g} VA/ft2 on {GARAGE_AREA:,.0f} ft2, the "
     f"220.11 outside dimensions): {GARAGE_MIN_VA:,.0f} VA + 1.25 x "
     f"{sum(va for k, va in EM_VA.items() if k != 'P01'):,.0f} VA (other LP-EM luminaires) = {EM_CHECK_VA:,.0f} VA, "
     "plus the exit signs at about 2 W each"),
    ("FA", "Fire alarm control panel and power supplies", 1200, "cont", 1,
     "tapped ahead of the main (230.82(5)): in the service total, not in the HDP feeder"),
    ("EL1", "Elevator 1, hydraulic, 30 hp (soft start)", round(88 * V * SQ3), "elev", 3, "Table 430.250: 88 A"),
    ("EL2", "Elevator 2, hydraulic, 30 hp (soft start)", round(88 * V * SQ3), "elev", 3, "Table 430.250: 88 A"),
    ("ELA", "Elevator car lights and fans, machine-room receptacles, pit lighting and receptacles (6 circuits)",
     2 * (ELEV_CAR_VA + ELEV_MR_REC_VA + ELEV_PIT_VA), "cont", 1,
     "620.22(A), 620.24(A): separate circuits for each car and pit; 620.23(A): machine-room receptacle circuit "
     "separate from the machine-room lighting (in HL), 180 VA per duplex yoke (220.14(I))"),
    ("BP", "Domestic water booster pump, duplex 2 x 7.5 hp (one standby)", round(24.2 * V * SQ3), "motor", 3,
     "Table 430.250: 24.2 A; lead pump only"),
    ("GEF", "Garage exhaust fans, 2 x 5 hp (CO/NO2 control)", round(2 * 16.7 * V * SQ3), "motor", 3,
     "Table 430.250: 16.7 A each"),
    ("SP", "Sump / sewage ejector pumps, duplex 2 x 2 hp (one standby)", round(7.5 * V * SQ3), "motor", 3,
     "Table 430.250: 7.5 A"),
    ("CH", "Common-area heat pumps (lobby, corridors), VRF 12 ton", round(12 * VRF_KVA_PER_TON * 1000), "motor", 3,
     "assumed 1.75 kVA/ton"),
    ("CV", "Corridor make-up air ERV (roof)", 3000, "motor", 3, ""),
    ("UH", "Stair and vestibule electric unit heaters, 6 x 3 kW", 18000, "heat", 3, "220.51, 100 %"),
    ("MR", "Elevator machine room ductless cooling, 2 x 1 ton", 2 * MR_VA_EACH, "motor", 1, "3003.1.4 venting"),
    ("HR", "House receptacles: garage, corridors, roof service (210.63)", 40 * 180, "rec", 3, "Table 220.44"),
    ("TEL", "Telecom / BDA / access control (2 circuits)", 3000, "cont", 1, "x 1.25; 2 x 1,500 VA (210.19(A)(1))"),
    ("BS", "Roof bandstand receptacles and event power", 6 * 180 + 3600, "rec", 3, "Table 220.44"),
]
# EV: NYC EC 220.14(A) takes the load at the ampere rating of the equipment (32 A x 208 V = 6,656 VA), and 220.40
# carries it into the feeder and service loads. Each space is taken at 7,200 VA instead, a conservative design
# allowance equal to the NEC 2023 220.57 value (not adopted: the NYC EC is NFPA 70-2020).
N_EVSE, N_EV_CAPABLE = 4, 12
EVSE_A = 32
EVSE_VA = max(nec.EVSE_DESIGN_VA, EVSE_A * V)


def house_demand():
    rows = []
    rec = sum(h[2] for h in HOUSE if h[3] == "rec")
    rec_dem = min(rec, 10000) + 0.5 * max(0.0, rec - 10000)
    elev = [h for h in HOUSE if h[3] == "elev"]
    elev_dem = sum(h[2] for h in elev) * nec.T620_14[len(elev)]
    motors = [h for h in HOUSE if h[3] in ("motor", "elev")]
    largest = max(motors, key=lambda h: h[2])
    total = 0.0
    for tag, desc, va, kind, ph, note in HOUSE:
        if kind == "rec":
            d = va * rec_dem / rec
        elif kind == "elev":
            d = va * nec.T620_14[len(elev)]
        elif kind == "cont":
            d = va if tag == "ELI" else va * 1.25
        else:
            d = va
        rows.append(dict(tag=tag, desc=desc, va=round(va), demand_va=round(d), note=note))
        total += d
    # 430.24 / 220.50: 25 % of the largest motor
    total += 0.25 * largest[2]
    rows.append(dict(tag="M25", desc=f"25 % of largest motor ({largest[1].split(',')[0]})", va=0,
                     demand_va=round(0.25 * largest[2]), note="430.24, 220.50"))
    ev = (N_EVSE + N_EV_CAPABLE) * EVSE_VA
    rows.append(dict(tag="EV", desc=f"EV charging: {N_EVSE} Level 2 stations + {N_EV_CAPABLE} EV-capable spaces "
                                    f"at {EVSE_VA:.0f} VA", va=round(ev), demand_va=round(ev * 1.25),
                     note=f"220.14(A) at the equipment rating ({EVSE_A} A x 208 V = {EVSE_A * V:,.0f} VA), into the "
                          f"service by 220.40; {EVSE_VA:,.0f} VA per space used as a conservative design allowance "
                          "(the NEC 2023 220.57 value, not adopted in NYC); at 125 % as a continuous load (625.41, "
                          "625.42; 215.2(A)(1)(a), 230.42(A)(1)); no load management; BC 406.4.10 (LL55/2024)"))
    total += ev * 1.25
    return rows, total, elev_dem


HOUSE_ROWS, HOUSE_DEMAND, ELEV_DEMAND = house_demand()

# ----------------------------------------------------------------------------------------------
# Building service: 220.84 for the dwelling units + Part III for the rest
# ----------------------------------------------------------------------------------------------
N_DU = len(UNITS)
DU_CONNECTED = sum(u["general_va"] + u["hvac_va"] for u in UNITS)
F_220_84 = nec.t220_84(N_DU)
DU_DEMAND = DU_CONNECTED * F_220_84
TENANT_DEMAND = sum(t["demand_va"] for t in TENANT)
SERVICE_VA = DU_DEMAND + TENANT_DEMAND + HOUSE_DEMAND
SERVICE_A = SERVICE_VA / (SQ3 * V)

# PV (NYCECC C405.15.1)
CONDITIONED_FLOORS = {k: v for k, v in {a["name"]: a["area"] for a in ARCH["areas"] if a["scheme"] == "Gross Building"}.items()
                      if k.startswith("Level")}
THREE_LARGEST = sum(sorted(CONDITIONED_FLOORS.values(), reverse=True)[:3])
FLRA = round(min(sum(CONDITIONED_FLOORS.values()), THREE_LARGEST))   # whole ft2, as printed in CALC-01 and SPEC-01
PV_REQ_KW = 0.75 * FLRA / 1000
# C405.15.1 exception 2: more than 80 % of the roof covered by vegetated space, access pathways or occupied roof
# terrace -> the building complies with C405.15.2 (off-site procurement, Eq. 4-11) instead
_GB = [a for a in ARCH["areas"] if a["scheme"] == "Gross Building"]
ROOF_GREEN = sum(a["area"] for a in _GB if a["name"] == "Green Roof Gross")                   # R2 green roof
ROOF_TERRACE = sum(a["area"] for a in _GB if a["name"] == "Outdoor Area" and a["level"] == "L5")  # L5 terraces
ROOF_UPPER = sum(a["area"] for a in _GB if a["name"].startswith("Roof ") and a["name"].endswith(" Gross"))
ROOF_TOTAL = ROOF_GREEN + ROOF_TERRACE + ROOF_UPPER
ROOF_OBSTRUCTED_PCT = 100.0 * (ROOF_GREEN + ROOF_TERRACE) / ROOF_TOTAL
PV_EXC2 = ROOF_OBSTRUCTED_PCT > 80.0
PV_MODULE_W = 430
PV_MODULE_FT2 = 21.5  # about 2.0 m x 1.0 m
if PV_EXC2:
    # voluntary array on the upper (bulkhead) roofs: about a third of their area, which leaves the access
    # pathways and room for roof equipment; its output is credited as IREon in Eq. 4-11
    PV_MODULES, PV_INV_KW = 24, 10.0
else:
    PV_MODULES, PV_INV_KW = math.ceil(PV_REQ_KW * 1000 / PV_MODULE_W), 25.0
PV_KWDC = PV_MODULES * PV_MODULE_W / 1000
PV_INV_A = PV_INV_KW * 1000 / (SQ3 * V)          # one 208 V 3-phase string inverter
PV_YIELD = 1200.0     # kWh per kW DC per year, fixed tilt in New York City (assumed)
IRE_ON = PV_KWDC * PV_YIELD
TRE_OFF = max(0.0, (1.35 * 0.75 * FLRA - IRE_ON) * 15) if PV_EXC2 else 0.0      # C405.15.2, Eq. 4-11, kWh

# ----------------------------------------------------------------------------------------------
# Service equipment, feeders, voltage drop and fault current
# ----------------------------------------------------------------------------------------------
UTIL_FAULT = 200000.0
# C405.11: service + feeder + branch <= 5 %. Design budget: branch circuits 2 %, so the service and feeder
# chain to each panel is held to 3 %. Branch drops checked one by one: the roof heat-pump circuits
# (unit_branch_circuits) and the LP-EM circuits (route lengths in panels.json), both in CALC-01 (Branch VD).
BRANCH_VD = 2.0
SERVICE_LEN = 25.0     # Con Ed service termination box (east wall of P05) to MSB


def size_service():
    ocpd = nec.std_ocpd_at_least(SERVICE_A)
    # parallel sets of 500 kcmil, 4 per set? choose fewest sets of 500/600 kcmil with ampacity >= ocpd
    for sets in range(2, 9):
        for sz in ("500", "600"):
            if nec.AMP75[sz] * sets >= ocpd:
                return ocpd, sets, sz
    raise ValueError


def feeder(name, load_va, ocpd, length, three_phase=True, i_up=None, up_name="", minimum="8",
           neutral=True, branch_vd=BRANCH_VD, upstream_vd=0.0, egc_ocpd=None, sets=1, note="", vd_amps=None,
           min_size=None, load_a=None, upstream_raw=None):
    """upstream_vd: the source's printed (rounded) total, used to size the conductors. upstream_raw: the source's
    unrounded total, used only for the printed total (E-502 CUM VD), so it matches CALC-01 Feeders column Q."""
    amps = load_va / (SQ3 * V) if three_phase else load_va / V
    if vd_amps:
        amps = vd_amps
    length = round(length)     # the length shown on E-502 and used by CALC-01, so both give the same drop
    load_a = load_a or (load_va / (SQ3 * V) if three_phase else load_va / V)
    assert ocpd >= load_a - 1e-6, (name, ocpd, load_a)
    while True:
        # 250.122(B) base: the smallest conductor with enough ampacity for this installation, i.e. protected by the
        # OCPD (240.4, 240.4(B) next size up) and not less than the load (215.2(A)(1)); design floors and voltage
        # drop upsizing come after it, so the EGC grows with them
        base = min_size or nec.wire_for_ocpd(ocpd, "14" if sets == 1 else "1/0", sets)
        while nec.AMP75[base] * sets < load_a - 1e-6:
            base = nec.next_size(base)
        size = base if min_size else max_size(base, minimum if sets == 1 else max_size(minimum, "1/0"))
        vd = nec.vdrop_pct(amps, length, size, V, three_phase, n_sets=sets)
        # keep feeder drop so that upstream + feeder + branch <= 5 % (C405.11); target feeder <= 2 %
        while upstream_vd + vd + branch_vd > nec_limit() and size != "600":
            size = nec.next_size(size)
            vd = nec.vdrop_pct(amps, length, size, V, three_phase, n_sets=sets)
        if upstream_vd + vd + branch_vd <= nec_limit():
            break
        sets += 1          # 310.10(G): parallel sets, 1/0 and larger
    egc = nec.egc_increased(nec.egc_for(egc_ocpd or ocpd), base, size)
    n_ph = 3 if three_phase else 2
    conds = {size: (n_ph + (1 if neutral else 0))}
    conds[egc] = conds.get(egc, 0) + 1
    conduit, area = nec.conduit_for(conds)
    f_isc, f = (None, None)
    if i_up:
        f_isc, f = nec.ptp_fault(i_up, length, size, V, three_phase, sets)
        if not three_phase:
            # line-to-line fault on a 1-phase 3-wire feeder from a 3-phase source: start at 0.87 x 3-ph
            f_isc, f = nec.ptp_fault(i_up * 0.866, length, size, V, False, sets)
    # printed total: this drop added to the unrounded upstream total, then rounded once, as CALC-01 does (Feeders,
    # column Q). The sizing check above keeps the rounded upstream total, so no conductor size changes.
    tot = (upstream_vd if upstream_raw is None else upstream_raw) + vd
    return dict(name=name, from_=up_name, load_va=round(load_va), amps=round(amps, 1), load_a=round(load_a, 1),
                ocpd=ocpd, sets=sets,
                size=size, base_size=base, egc=egc, neutral=neutral, conduit=conduit, fill_in2=round(area, 3),
                length=round(length), vd_pct=round(vd, 2), vd_total_feeder=round(tot, 2), vd_total_raw=tot,
                isc_a=round(f_isc) if f_isc else None, phase="3" if three_phase else "1", note=note)


def max_size(a, b):
    return a if nec.SIZES.index(a) >= nec.SIZES.index(b) else b


def nec_limit():
    # C405.11 limit of 5 %, less 0.01 % so that CALC-01's spreadsheet recomputation (table R and X, unrounded
    # upstream drops) never lands a hair over the limit
    return 4.99


SVC_OCPD, SVC_SETS, SVC_SIZE = size_service()
SVC_VD = nec.vdrop_pct(SERVICE_A, SERVICE_LEN, SVC_SIZE, V, True, n_sets=SVC_SETS)
MSB_ISC, _ = nec.ptp_fault(UTIL_FAULT, SERVICE_LEN, SVC_SIZE, V, True, SVC_SETS)
GEC = nec.gec_for(SVC_SIZE, SVC_SETS)

FEEDERS = []
# Residential meter center MC-R (a meter position for each unit, with the unit feeder breaker sized above), from the MSB
mcr_load = DU_DEMAND
mcr_ocpd = nec.std_ocpd_at_least(mcr_load / (SQ3 * V))
mcr_sets = 1 if mcr_ocpd <= 400 else math.ceil(mcr_ocpd / 380)
FEEDERS.append(feeder("MC-R", mcr_load, mcr_ocpd, 20, i_up=MSB_ISC, up_name="MSB", minimum="1/0",
                      sets=mcr_sets, upstream_vd=SVC_VD,
                      note="220.84 demand of all units; meter center bus in P05"))
MCR_ISC = FEEDERS[-1]["isc_a"]
mcr_vd, mcr_raw = FEEDERS[-1]["vd_total_feeder"], FEEDERS[-1]["vd_total_raw"]

for u in UNITS:
    z = level_z(u["level"])
    L = route_len((63.0, -20.0), GARAGE_Z, u["panel_xy"], z)
    f = feeder(u["panel"], u["demand_va"], u["feeder_ocpd"], L, three_phase=False, i_up=MCR_ISC, up_name="MC-R",
               minimum="3", upstream_vd=mcr_vd, upstream_raw=mcr_raw,
               note=f"unit {u['number']}, 120/208 V 1-ph 3-wire from 2 phases")
    FEEDERS.append(f)
    u["feeder"] = f["name"]

# Commercial meter center MC-C (7 tenant meters, 3-phase)
mcc_load = TENANT_DEMAND
mcc_ocpd = nec.std_ocpd_at_least(mcc_load / (SQ3 * V))
FEEDERS.append(feeder("MC-C", mcc_load, mcc_ocpd, 20, i_up=MSB_ISC, up_name="MSB", minimum="1/0",
                      sets=1 if mcc_ocpd <= 400 else math.ceil(mcc_ocpd / 380), upstream_vd=SVC_VD,
                      note="tenant meter center in P05"))
MCC_ISC = FEEDERS[-1]["isc_a"]
mcc_vd, mcc_raw = FEEDERS[-1]["vd_total_feeder"], FEEDERS[-1]["vd_total_raw"]
for t in TENANT:
    z = level_z(t["level"])
    L = route_len((65.0, -20.0), GARAGE_Z, t["panel_xy"], z)
    FEEDERS.append(feeder(t["panel"], t["demand_va"], t["feeder_ocpd"], L, i_up=MCC_ISC, up_name="MC-C",
                          minimum="4", upstream_vd=mcc_vd, upstream_raw=mcc_raw, note=f"{t['use']} tenant"))

# House distribution switchboard HDP (house CT meter in the MSB): the house demand less the fire alarm, which is
# tapped ahead of the main and stays in the service total. HDP has no main of its own (main lugs, panels.py): its
# overcurrent device is the Class L fused switch in the MSB that feeds it (E-501, CALC-01)
hdp_load = HOUSE_DEMAND - next(r["demand_va"] for r in HOUSE_ROWS if r["tag"] == "FA")
hdp_ocpd = nec.std_ocpd_at_least(hdp_load / (SQ3 * V))
assert hdp_ocpd > 600, "the HDP feeder note and Section 26 24 16 take its MSB fuses as Class L (601 A and up)"
FEEDERS.append(feeder("HDP", hdp_load, hdp_ocpd, 15, i_up=MSB_ISC, up_name="MSB", minimum="1/0",
                      sets=1 if hdp_ocpd <= 400 else math.ceil(hdp_ocpd / 380), upstream_vd=SVC_VD,
                      note=f"house distribution switchboard (fusible), CT-metered house service, fed by the "
                           f"{hdp_ocpd} A Class L fused switch in the MSB (house demand less the FA tap)"))
HDP_ISC = FEEDERS[-1]["isc_a"]
hdp_vd, hdp_raw = FEEDERS[-1]["vd_total_feeder"], FEEDERS[-1]["vd_total_raw"]

# house sub-feeders
ev_va = (N_EVSE + N_EV_CAPABLE) * EVSE_VA
EV_CKTS = N_EVSE + N_EV_CAPABLE
EV_PAIRS = [EV_CKTS // 3 + (1 if k < EV_CKTS % 3 else 0) for k in range(3)]       # A-B, B-C, C-A: 6, 5, 5


def ll_line_currents(n_ab, n_bc, n_ca, i_each):
    """Line currents for 208 V line-to-line loads at unity power factor (phasor sums)."""
    import cmath
    iab = n_ab * i_each * cmath.exp(1j * math.radians(30))
    ibc = n_bc * i_each * cmath.exp(1j * math.radians(-90))
    ica = n_ca * i_each * cmath.exp(1j * math.radians(150))
    return abs(iab - ica), abs(ibc - iab), abs(ica - ibc)


EVP_LINE_A = max(ll_line_currents(*EV_PAIRS, EVSE_VA / V))
EVP_LOAD_A = 1.25 * EVP_LINE_A           # 625.42 continuous, on the heaviest line (215.3, 408.30)
# EVP on the east wall of the garage P01, facing west (place.py PANEL_ROOM), north of door P01: at y -22.0 it stood
# in that door's opening, its working space in the door swing. Here the modeled 20 in body is 2.2 ft clear of the
# door leaf and swing (y -21.06), and a 44 in wide 600 A panelboard would still be 1.2 ft clear, its working space
# (44 in wide, 110.26(A)(2)) clear of the swing; place.py checks it (panel_fails). The feeder length is the same.
# devices.py ranks the garage spaces for the EVSE and the EV-capable stubs from EV_RANK_XY, the former spot at the
# door: from the panel they are the same four and twelve spaces (devices.py checks), and this keeps their order,
# with it the device keys, the EVP circuits and the coordination moves of nudges.json.
EVP_XY = (40.0, -18.0)
EV_RANK_XY = (40.0, -22.0)
# LP-H: the house loads circuited on it, plus 25 % of its largest motor-compressor, MR-1 (430.24, 440.33)
house_lp = (sum(r["demand_va"] for r in HOUSE_ROWS if r["tag"] in ("HL", "XL", "ELA", "HR", "TEL", "BS", "MR"))
            + 0.25 * MR_VA_EACH)
SUBS = [
    # 625.41 / 625.42 / 215.2(A)(1)(a): EV charging is continuous, so the feeder and its breaker carry 125 %
    ("EVP", ev_va * 1.25, EVP_XY, GARAGE_Z, "EV charging panel in the garage: 4 EVSE circuits + 12 EV-capable spaces"),
    ("LP-H", house_lp, (66.0, -1.0), GARAGE_Z, "house lighting and receptacle panel"),
    # 430.24: 25 % of the largest motor on the panel (booster pump, 24.2 A) added to the sub-feeder
    ("MP-H", sum(r["demand_va"] for r in HOUSE_ROWS if r["tag"] in ("BP", "GEF", "SP", "CV", "UH"))
     + 0.25 * next(r["va"] for r in HOUSE_ROWS if r["tag"] == "BP"),
     (68.0, -10.0), GARAGE_Z, "house mechanical panel (pumps, fans, unit heaters)"),
    # two 6-ton VRF modules: 440.33 / 430.24, 25 % of the larger compressor added
    ("RP-H", sum(r["demand_va"] for r in HOUSE_ROWS if r["tag"] in ("CH",))
     + 0.25 * next(r["va"] for r in HOUSE_ROWS if r["tag"] == "CH") / 2, (50.0, 10.0), LEVEL_ELEV["R2"],
     "roof panel for common-area heat pumps"),
    ("EL-1", round(88 * V * SQ3 * 1.25), (-95.0, 37.0), GARAGE_Z, "elevator 1 disconnect, 125 % FLA (620.13)"),
    ("EL-2", round(88 * V * SQ3 * 1.25), (-1.0, 31.0), GARAGE_Z, "elevator 2 disconnect, 125 % FLA (620.13)"),
    ("ELI-1", ELI_KVA * 1000 * 1.25, ROOMS[EM_ROOM]["pt"][:2], LEVEL_ELEV["L1 - Block 37"],
     "central lighting inverter input (in L1 utility room 107, BC 2702.1.7.1); this fuse is the input OCPD, "
     "non-automatic switch at the inverter"),
]
ELEV_FUSE = nec.std_ocpd_at_least(1.75 * 88)
for name, va, xy, z, note in SUBS:
    L = route_len((60.0, -20.0), GARAGE_Z, xy, z, via_riser=(z > GARAGE_Z + 1))
    if name.startswith("EL-"):
        # 430.22 conductors at 125 % FLA (110 A). HDP is fusible: Table 430.52 time-delay fuse 175 % x 88 A = 154 A,
        # next standard size 175 A (430.52(C)(1) Exception 1), Class J
        f = feeder(name, 88 * V * SQ3, ELEV_FUSE, L, i_up=HDP_ISC, up_name="HDP", upstream_vd=hdp_vd,
                   upstream_raw=hdp_raw, note=note, min_size=nec.wire_for_ampacity(88 * 1.25, "3"), neutral=False,
                   vd_amps=88.0)
        f["note"] = (note + f"; conductors 430.22 (125 % x 88 A = 110 A), {ELEV_FUSE} A Class J time-delay fuses "
                     "(Table 430.52, 175 % FLA, next size up)")
        FEEDERS.append(f)
        continue
    if name == "EVP":
        ocpd = nec.std_ocpd_at_least(EVP_LOAD_A)
        FEEDERS.append(feeder(name, va, ocpd, L, i_up=HDP_ISC, up_name="HDP", minimum="6", upstream_vd=hdp_vd,
                              upstream_raw=hdp_raw,
                              note=note + f"; heaviest line {EVP_LINE_A:.0f} A x 1.25 = {EVP_LOAD_A:.0f} A "
                              f"({EV_PAIRS[0]}/{EV_PAIRS[1]}/{EV_PAIRS[2]} two-pole circuits on A-B/B-C/C-A)",
                              load_a=EVP_LOAD_A, vd_amps=EVP_LINE_A))
        continue
    ocpd = nec.std_ocpd_at_least(va / (SQ3 * V))
    FEEDERS.append(feeder(name, va, max(ocpd, 30), L, i_up=HDP_ISC, up_name="HDP", minimum="6",
                          upstream_vd=hdp_vd, upstream_raw=hdp_raw, note=note))

# ELI-1 output feeder to LP-EM, both in utility 107. It runs from the inverter, an emergency source, to the LP-EM
# branch fuses, so it is a feeder. Its load is the inverter's full output, the most the inverter can deliver. Its
# voltage drop and fault current are taken through the inverter in bypass, from the ELI-1 input feeder: the worst
# case.
ELI_OUT_A = 30         # ELI-1 output fuse, Class J: 2:1 over the 15 A Class J LP-EM branch fuses (700.32)
_eli = next(f for f in FEEDERS if f["name"] == "ELI-1")
_z_em = LEVEL_ELEV["L1 - Block 37"]
FEEDERS.append(feeder("LP-EM", ELI_KVA * 1000, ELI_OUT_A, route_len(ELI_XY, _z_em, LPEM_XY, _z_em, via_riser=False),
                      i_up=_eli["isc_a"], up_name="ELI-1", minimum="10", upstream_vd=_eli["vd_total_feeder"],
                      upstream_raw=_eli["vd_total_raw"],
                      # CALC-01 Feeders prints each note on one line, and the longest note sets the page scale. Keep
                      # this one no longer than the EL-1 and EL-2 notes. The 2:1 fuse ratio is on the Coordination
                      # sheet.
                      note=f"emergency lighting panel on the ELI-1 output (700.10); full {ELI_KVA:.0f} kVA inverter "
                           f"output; {ELI_OUT_A} A Class J output fuse (700.32); VD and fault current via the bypass"))

# Fire alarm tap ahead of the main: 30 A fused switch, 2-pole at 208 V (a service disconnecting means). It is tapped
# at the CT cabinet, at the end of the service conductors (E-501), so its drop starts at the service drop, and its
# fault current at the MSB value.
FA_DISC_A = 30
FEEDERS.append(feeder("FACP", 1200 * 1.25, FA_DISC_A, 160, three_phase=False, i_up=MSB_ISC,
                      up_name="Service (line side)", minimum="10", neutral=True, upstream_vd=SVC_VD,
                      note="Con Ed fire-alarm meter and fused disconnect ahead of the main switch (230.82(5)); "
                           "FACP in the residential lobby 106"))

# PV interconnection: backfed breaker at the far end of the HDP bus, on the load side of the house CT meter, so the
# output nets against the owner's account (Con Edison distributed generation); 705.12(B)(3)(2) on the HDP bus
PV_OCPD = nec.std_ocpd_at_least(PV_INV_A * 1.25)
# PV output circuit, HDP breaker to INV-1: the smallest copper conductor the breaker protects (240.4; 240.4(D) limits
# #10 Cu to 30 A, so a 35 A breaker needs #8), with an ampacity of at least 125 % of the inverter output current
# (705.28(B)). EGC from Table 250.122 on the breaker rating. E-501 and CALC-01 (EV_PV) show both.
PV_WIRE = nec.wire_for_ocpd(PV_OCPD, "14")
while nec.AMP75[PV_WIRE] < 1.25 * PV_INV_A - 1e-6:
    PV_WIRE = nec.next_size(PV_WIRE)
PV_EGC = nec.egc_for(PV_OCPD)
HDP_OCPD = FEEDER_BY_NAME_HDP = next(f for f in FEEDERS if f["name"] == "HDP")["ocpd"]
HDP_BUS = next(b for b in (400, 600, 800, 1000, 1200, 1600, 2000) if b >= HDP_OCPD and b > HDP_OCPD)

FEEDER_BY_NAME = {f["name"]: f for f in FEEDERS}


def msb_bus():
    bus = next(b for b in (800, 1000, 1200, 1600, 2000, 2500, 3000) if b >= SVC_OCPD)
    return bus


MSB_BUS = msb_bus()
PV_120 = (1.25 * PV_INV_A + HDP_OCPD) <= 1.2 * HDP_BUS


def aic_for(isc):
    return next(r for r in (10000, 14000, 22000, 25000, 35000, 42000, 50000, 65000, 100000, 200000) if r >= isc)


EQUIP_AIC = {f["name"]: aic_for(f["isc_a"]) for f in FEEDERS if f.get("isc_a")}


def svc_capacity():
    """DOB Electrical Plan Review, NYC EC 110.2(B)(1): a new installation of equipment totaling 1000 kVA or larger,
    the installation being the service equipment and the other sources. 110.2(C)(1): service capacity is the sum of
    the maximum ampere ratings of each service disconnecting means at the operating voltage (the main switch, and the
    fire-alarm switch ahead of it, 2-pole at 208 V); 110.2(C)(2): any other source at its maximum kVA output rating.
    The calculated demand does not enter the test."""
    main_kva = SVC_OCPD * V * SQ3 / 1000
    fa_kva = FA_DISC_A * V / 1000
    sources = [dict(name="PV inverter INV-1", kva=PV_INV_KW), dict(name="Central lighting inverter ELI-1", kva=ELI_KVA)]
    total = main_kva + fa_kva + sum(s["kva"] for s in sources)
    return dict(main_a=SVC_OCPD, main_kva=round(main_kva, 2), fa_a=FA_DISC_A, fa_kva=round(fa_kva, 2), sources=sources,
                total_kva=round(total, 2), limit_kva=1000, margin_kva=round(1000 - total, 2), plan_review=total >= 1000,
                basis="NYC EC 110.2(B)(1), (C)(1), (C)(2)")


SVC_CAP = svc_capacity()


def summary():
    # service_a is stored unrounded: the sheets, SPEC-01 and the MSB schedule note print it to the ampere, and a value
    # stored to 0.1 A was rounded twice (2,362.53 A stored as 2,362.5 printed 2,362 A in the E-001 design criteria, the
    # E-601 demand note and SPEC-01, while the E-601 service demand note and CALC-01 printed 2,363 A)
    s = dict(
        assumptions=ASSUMPTIONS,
        units=UNITS, tenants=TENANT, house=HOUSE_ROWS, feeders=FEEDERS,
        n_du=N_DU, du_connected_va=round(DU_CONNECTED), f_220_84=F_220_84, du_demand_va=round(DU_DEMAND),
        tenant_demand_va=round(TENANT_DEMAND), house_demand_va=round(HOUSE_DEMAND), hdp_demand_va=round(hdp_load),
        service_va=round(SERVICE_VA), service_a=SERVICE_A, service_ocpd=SVC_OCPD,
        service_sets=SVC_SETS, service_size=SVC_SIZE, service_vd=round(SVC_VD, 2), msb_isc=round(MSB_ISC),
        msb_bus=MSB_BUS, gec=GEC, util_fault=UTIL_FAULT, service_len=SERVICE_LEN,
        dob_plan_review=SVC_CAP["plan_review"], svc_capacity=SVC_CAP,
        pv=dict(required_kw=round(PV_REQ_KW, 2), three_largest_ft2=round(THREE_LARGEST), flra_ft2=round(FLRA),
                roof_green_ft2=round(ROOF_GREEN, 1), roof_terrace_ft2=round(ROOF_TERRACE, 1),
                roof_upper_ft2=round(ROOF_UPPER, 1), roof_obstructed_pct=round(ROOF_OBSTRUCTED_PCT, 1),
                exception_2=PV_EXC2, module_ft2=PV_MODULE_FT2, yield_kwh_per_kw=PV_YIELD, ire_on_kwh=round(IRE_ON),
                tre_off_kwh=round(TRE_OFF),
                conditioned=CONDITIONED_FLOORS, modules=PV_MODULES, module_w=PV_MODULE_W, kwdc=PV_KWDC,
                inverter_kw=PV_INV_KW, inverter_a=round(PV_INV_A, 1), ocpd=PV_OCPD, wire=PV_WIRE, egc=PV_EGC,
                rule_120=PV_120, panel="HDP", panel_bus=HDP_BUS, panel_main=HDP_OCPD),
        hdp_bus=HDP_BUS, elev_fuse=ELEV_FUSE,
        evp=dict(pairs=EV_PAIRS, line_a=round(EVP_LINE_A, 1), load_a=round(EVP_LOAD_A, 1)),
        ev=dict(evse=N_EVSE, capable=N_EV_CAPABLE, va_each=EVSE_VA),
        aic=EQUIP_AIC,
        unit_circuits={u["panel"]: unit_branch_circuits(u) for u in UNITS},
        kitchen=dict(appliances=KITCHEN, other=KITCHEN_OTHER, hood_cp=HOOD_CP, hood_line=HOOD_LINE, hood=HOOD,
                     roof=kitchen_roof_circuits(), roof_level=KITCHEN_ROOF_LEVEL, chase=KITCHEN_CHASE,
                     k9_off=K9_OFF, fan=dict(r=KITCHEN_FAN_R, top=KITCHEN_FAN_TOP, mua_half=KITCHEN_MUA_HALF,
                                             clear=KITCHEN_FAN_CLEAR), roof_rec=KITCHEN_ROOF_REC[0]),
        breaker_types=BKR,
    )
    return s


if __name__ == "__main__":
    s = summary()
    json.dump(s, open(os.path.join(ROOT, "data", "design.json"), "w"), indent=1)
    print(f"dwelling units {N_DU}, connected {DU_CONNECTED / 1000:.1f} kVA x {F_220_84} = {DU_DEMAND / 1000:.1f} kVA")
    for u in UNITS:
        f = FEEDER_BY_NAME[u["panel"]]
        print(f"  {u['number']:>4} {u['area']:7.0f} ft2 {u['tons']:.1f} t demand {u['demand_va'] / 1000:5.1f} kVA "
              f"{u['amps']:5.1f} A -> {u['feeder_ocpd']} A, {f['size']} Cu {f['length']} ft "
              f"VD {f['vd_pct']}% Isc {f['isc_a']}")
    for t in TENANT:
        f = FEEDER_BY_NAME[t["panel"]]
        print(f"  {t['panel']:7} {t['area']:7.0f} ft2 {t['demand_va'] / 1000:6.1f} kVA {t['amps']:6.1f} A -> "
              f"{t['feeder_ocpd']} A {f['size']} L{f['length']} VD {f['vd_pct']}% Isc {f['isc_a']}")
    print(f"tenants {TENANT_DEMAND / 1000:.1f} kVA, house {HOUSE_DEMAND / 1000:.1f} kVA")
    for r in HOUSE_ROWS:
        print(f"    {r['tag']:4} {r['demand_va'] / 1000:6.1f}  {r['desc']}")
    print(f"SERVICE {SERVICE_VA / 1000:.1f} kVA, {SERVICE_A:.0f} A -> {SVC_OCPD} A, {SVC_SETS} sets {SVC_SIZE} kcmil, "
          f"VD {SVC_VD:.2f} %, Isc at MSB {MSB_ISC:.0f} A, bus {MSB_BUS} A, GEC {GEC}")
    print(f"110.2(C) capacity {SVC_CAP['total_kva']:.1f} kVA (main {SVC_CAP['main_kva']:.1f} + FA "
          f"{SVC_CAP['fa_kva']:.2f} + sources {sum(s['kva'] for s in SVC_CAP['sources']):.1f}), margin "
          f"{SVC_CAP['margin_kva']:.1f} kVA, plan review {SVC_CAP['plan_review']}; HDP load {hdp_load / 1000:.1f} kVA")
    print(f"PV required {PV_REQ_KW:.1f} kW DC -> {PV_MODULES} x {PV_MODULE_W} W = {PV_KWDC:.2f} kW; inverter "
          f"{PV_INV_A:.1f} A, breaker {PV_OCPD} A, #{PV_WIRE} Cu + #{PV_EGC} EGC, 120 % rule {PV_120}")
    for f in FEEDERS:
        if not f["name"].startswith("U-"):
            print(f"  FDR {f['name']:6} {f['amps']:7.1f} A {f['ocpd']:5} A {f['sets']}x{f['size']:>4} EGC {f['egc']:>3} "
                  f"{f['conduit']:>6} L{f['length']:4} VD {f['vd_pct']:.2f} tot {f['vd_total_feeder']:.2f} Isc {f['isc_a']}")
