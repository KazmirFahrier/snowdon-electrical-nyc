"""Sheet set definition for the Revit build -> data/sheetset.json.

Plan views (level, crop, scale, kind), drafting views drawn from the design data (legend, one-line diagram, feeder
schedule, fire alarm riser, grounding riser, mounting heights), sheet notes, and the layout of every sheet in
sheet inches. revit/py/b5_views.py, b5_draft.py and b5_sheets.py read this file.
Run after design.py, panels.py and place.py:  python3 calcs/sheetset.py
"""
import json
import math
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import nec  # noqa: E402
import nycecc  # noqa: E402

ROOT = D.ROOT
DES = json.load(open(os.path.join(ROOT, "data", "design.json")))
PAN = json.load(open(os.path.join(ROOT, "data", "panels.json")))
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
FA = json.load(open(os.path.join(ROOT, "data", "devices.json")))["fire_alarm"]
PLACE = json.load(open(os.path.join(ROOT, "data", "place.json")))
# the further amber CO visual appliances (STA) place.py adds where the ones by the CO detectors do not cover their room
# (strobes.py; place.json params cover, fa:<n> after the devices of devices.json): counted, noted and checked with them.
# encl: the enclosed room off the room the STA is in (a toilet room behind its door, named for the door; toilet=1)
FA = FA + [dict(kind="STA", level=e["level"], x=e["x"], y=e["y"], note=e["params"]["SNW_DeviceNote"], z=None, wall=1,
                cl_in=e["params"]["cl_in"], zone=e["params"].get("zone"), room=e["params"]["room"], cover=1,
                encl=e["params"].get("encl"), toilet=e["params"].get("toilet"))
           for e in PLACE["elements"] if e["cat"] == "fa" and e["params"].get("cover")]
# the rating (cd) of every STA of the rooms themselves, by room, highest first, and of those of their enclosed rooms, by
# enclosed room (place.json params cd: place.py cover_rooms)
STA_CD, STA_ENCL = {}, {}
for _e in PLACE["elements"]:
    if _e["cat"] == "fa" and _e["type"] == "STA":
        if _e["params"].get("encl"):
            STA_ENCL.setdefault(_e["params"]["encl"], []).append(_e["params"].get("cd"))
        else:
            STA_CD.setdefault(_e["params"].get("room") or FA[int(_e["key"].split(":")[1])].get("room"), []).append(
                _e["params"].get("cd"))
STA_CD = {k: sorted(v, reverse=True) for k, v in sorted(STA_CD.items())}
STA_ENCL = {k: sorted(v, reverse=True) for k, v in sorted(STA_ENCL.items())}
# the enclosed rooms with an STA are toilet rooms (strobes.TOILET_FIT on their floor): the notes say so
assert all(f.get("toilet") for f in FA if f.get("encl")), "an enclosed room with an STA is not a toilet room"
FEED = {f["name"]: f for f in DES["feeders"]}
PNL = {p["name"]: p for p in PAN["panels"]}
MBJ_KCMIL = math.ceil(0.125 * DES["service_sets"] * int(DES["service_size"]) / 50.0) * 50   # Table 250.102(C)(1) note 1


def cond_txt(f):
    """Conductor callout from the feeder record: phase conductors plus the neutral only where one is run."""
    n = (3 if f["phase"] == "3" else 2) + (1 if f.get("neutral", True) else 0)
    sets = f"{f['sets']} SETS " if f["sets"] > 1 else ""
    unit = " KCMIL" if f["size"].isdigit() and int(f["size"]) >= 250 else ""
    return f"{sets}{n}#{f['size']}{unit} + #{f['egc']} G, {f['conduit']}\"C"


# ------------------------------------------------------------------------------------------------ shared text data
# reports.py imports these, so SPEC-01 and QA-01 state the same values as the sheets

def svc_capacity():
    """DOB electrical plan review test (NYC EC 110.2(B)(1), (C)): the service disconnect ratings at 208 V plus the
    other sources at their maximum output rating, against 1,000 kVA. design.json svc_capacity, else the same sum."""
    c = DES.get("svc_capacity")
    if c:
        return c
    main = DES["service_ocpd"] * 208 * 3 ** 0.5 / 1000              # 110.2(C)(1): 3-phase main switch
    fa = FEED["FACP"]["ocpd"] * 208 / 1000                          # 110.2(C)(1): fire alarm switch, 2-pole at 208 V
    src = [dict(name="PV INV-1", kva=float(DES["pv"]["inverter_kw"])),
           dict(name="ELI-1", kva=PNL["ELI-1"]["connected_va"] / 1000)]   # 110.2(C)(2): maximum output rating
    tot = main + fa + sum(s["kva"] for s in src)
    return dict(main_a=DES["service_ocpd"], main_kva=round(main, 1), fa_a=FEED["FACP"]["ocpd"], fa_kva=round(fa, 1),
                sources=src, total_kva=round(tot, 1), limit_kva=1000, margin_kva=round(1000 - tot, 1),
                plan_review=tot >= 1000, basis="NYC EC 110.2(B)(1), (C)")


def svc_trigger_a(c):
    """Main switch rating at which the capacity reaches the limit, everything else unchanged."""
    other = c["fa_kva"] + sum(s["kva"] for s in c["sources"])
    return (c.get("limit_kva", 1000) - other) * 1000 / (208 * 3 ** 0.5)


def ltg_power():
    """Interior lighting power against the allowance (NYCECC C405.3.2.2, C405.3.2.2.1). lighting.json without the
    track keys has general lighting in tclp_w and the track heads in accent_w."""
    gen = LT.get("general_w", LT["tclp_w"])
    trk = LT.get("trk_w", LT.get("accent_w", 0))
    eq410 = LT.get("retail_extra_allowance", 0)
    used = LT.get("retail_extra_used_w", min(trk, eq410))
    total = LT.get("allowance_total_w", LT["allowance_w"] + used)
    tclp = LT["tclp_w"] if "general_w" in LT else gen + trk
    pct = LT["pct_of_allowance"] if "allowance_total_w" in LT else round(100 * tclp / total, 1)
    return dict(general_w=gen, pct_general=LT.get("pct_general", round(100 * gen / LT["allowance_w"], 1)), trk_w=trk,
                tclp_w=tclp, allowance_w=LT["allowance_w"], eq410_w=eq410, extra_used_w=used, allowance_total_w=total,
                pct_of_allowance=pct, limiters=all(a.get("limiter_w") for a in LT.get("accent", [])))


def vd_branches():
    """Branch circuits in CALC-01 (Branch VD), NYCECC C405.11: the roof heat-pump circuits of the dwelling units with
    their service + feeder drop (E-502 CUM VD) and the LP-EM circuits that carry vd_pct (branch drop only)."""
    roof = []
    for u in DES["units"]:
        for c in DES.get("unit_circuits", {}).get(u["panel"], []):
            if c["desc"].endswith("(roof)") and "vd_pct" in c:
                roof.append(dict(name=u["panel"], run_ft=c.get("run_ft"), branch=c["vd_pct"],
                                 total=round(FEED[u["panel"]]["vd_total_feeder"] + c["vd_pct"], 2)))
    em = [dict(name=c["desc"], run_ft=c.get("run_ft"), branch=c["vd_pct"]) for c in PNL["LP-EM"]["circuits"]
          if "vd_pct" in c]
    return roof, em


def sco_cooktop_ft():
    """Plan distance from each dwelling-unit smoke/CO alarm on the cooktop story to the edge of its unit's cooktop
    (None where no cooktop is found): 6 ft or more for photoelectric alarms (BC 907.2.11.3 item 3); within 20 ft
    they must be listed to UL 217 8th edition (907.2.11.6). Loft-story alarms are a story away and left out."""
    import numpy as np
    import lighting as L
    level = {u["number"]: u["level"] for u in D.UNITS}
    tops = [s for s in D.ARCH["specialty"] if s["family"].startswith("Cook Top") and s.get("bbox")]
    out = []
    for f in FA:
        m = re.search(r"unit (\d+)", f["note"])
        if f["kind"] != "SCO" or not m or level.get(m.group(1)) != f["level"]:
            continue
        num = m.group(1)
        loops = L.loops_xy(num)
        mine = [c for c in tops if c["level"] == level[num]
                and L.inside(np.array([c["loc"]["pt"][0]]), np.array([c["loc"]["pt"][1]]), loops)[0]]
        gaps = [math.hypot(max(x0 - f["x"], 0, f["x"] - x1), max(y0 - f["y"], 0, f["y"] - y1))
                for (x0, y0, _), (x1, y1, _) in (c["bbox"] for c in mine)]
        out.append(min(gaps) if gaps else None)
    return out


EM_ALIAS = {"Commercial/Retail": "retail", "Utility": "electrical room"}
ORDINAL = {2: "every second luminaire", 3: "every third luminaire", 4: "every fourth luminaire"}


def join(xs):
    xs = [str(x) for x in xs]
    if len(xs) < 2:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def em_label(r):
    """'retail 108', or 'every third luminaire in retail 108' where only part of the room is on the inverter."""
    k = r.get("em_every", 1)
    part = f"{ORDINAL.get(k, f'1 in {k} luminaires')} in " if k > 1 else ""
    return f"{part}{EM_ALIAS.get(r['name'], r['name']).lower()} {r['number']}"


def em_coverage():
    """Emergency lighting on LP-EM (ELI-1) as lighting.json has it: the egress rows checked point by point in LTG-01,
    grouped by BC 1008.3 item, the stairs and the exterior exit-door landings."""
    space = {s["number"]: s["space"] for s in LT["spaces"]}
    rows = LT.get("egress", [])
    kind = {r["number"]: space.get(r["number"], "") for r in rows}
    cor = [r for r in rows if "corridor" in r["name"].lower()]
    elec = [r for r in rows if kind[r["number"]].startswith("Electrical")]
    stair_rows = [r for r in rows if "stair" in r["name"].lower() or kind[r["number"]] == "Stairwell"]
    common = [r for r in rows if kind[r["number"]] in ("Lobby", "Parking area, interior")]
    rooms = [r for r in rows if r not in cor + elec + stair_rows + common]
    stairs = LT.get("stairs", [])
    other_st = [("the " + s["name"][0].lower() + s["name"][1:]).replace("cafe", "café") if s.get("name")
                else f"stair {s['number']}" for s in stairs if s.get("name") != "Stair"]
    other_st += [em_label(r) for r in stair_rows if r["number"] not in {s["number"] for s in stairs}]
    doors = LT["exterior"]["items"][-1].get("doors", [])
    return dict(building=[f"corridors {join([r['number'] for r in cor])}"] * bool(cor) + [em_label(r) for r in common],
                rooms=[em_label(r) for r in sorted(rooms, key=lambda r: r.get("em_every", 1))],   # partial rooms last
                stairs=[s["number"] for s in stairs if s.get("name") == "Stair"],
                other_stairs=other_st, elec=[em_label(r) for r in elec], doors=doors,
                cafe_doors=[d for d in doors if d.startswith("101")], checked=[r["number"] for r in rows],
                ok=bool(rows) and all(r["complies"] for r in rows))


def sheet_case(s):
    return s.upper().replace("É", "E")


def em_text(cap=False):
    """The emergency lighting list as one sentence part (cap: sheet text in upper case)."""
    e = em_coverage()
    parts = [join(e["building"])] * bool(e["building"])
    if e["rooms"]:
        parts.append(f"{join(e['rooms'])} (BC 1008.3.1)")
    st = [f"stairs {join(e['stairs'])} at all landings"] * bool(e["stairs"]) + e["other_stairs"]
    if st:
        parts.append(f"{join(st)} (BC 1008.3.1 item 3, 1008.3.2)")
    if e["elec"]:
        parts.append(f"{join(e['elec'])} (BC 1008.3.3)")
    parts.append((f"the landings at the {len(e['doors'])} exterior exit doors" if e["doors"] else
                  "the exterior exit-door landings") + " (BC 1008.3.2 item 5)")
    s = "; ".join(parts)
    return sheet_case(s) if cap else s


def exit_text(cap=False):
    e = em_coverage()
    s = "exit signs at the stair doors and the exterior exit doors" + (
        f", including café exit {join(e['cafe_doors'])}" if e["cafe_doors"] else "")
    return sheet_case(s) if cap else s


# NYCECC C405.14 energy monitoring: Table C405.14.2 end-use category of each house circuit (panels.json kind and
# description); fans are ventilation (HVAC), the other motors (elevators, booster and sump pumps) building operations
HOUSE_PANELS = ("LP-H", "MP-H", "RP-H", "LP-EM", "EVP", "HDP")
CATS = ("HVAC", "INTERIOR LIGHTING", "EXTERIOR LIGHTING", "PLUG LOADS", "BUILDING OPERATIONS", "EV CHARGING")


def end_use(c):
    k, d = c["kind"], c["desc"].lower()
    if k == "ltg":
        return "EXTERIOR LIGHTING" if d.startswith("exterior") else "INTERIOR LIGHTING"
    if k == "rec":
        return "PLUG LOADS"
    if k == "ev":
        return "EV CHARGING"
    if k == "hvac" or (k == "motor" and "fan" in d):
        return "HVAC"
    if k in ("motor", "other"):
        return "BUILDING OPERATIONS"
    return None                                     # feeders, PV source, spares


def end_use_va():
    """Connected VA of each category, by the house panel that feeds it."""
    out = {k: {} for k in CATS}
    for p in HOUSE_PANELS:
        for c in PNL[p]["circuits"]:
            k = end_use(c)
            if k:
                out[k][p] = out[k].get(p, 0) + c["va"]
    return out


def one_category(name):
    """True where one CT submeter on the feeder measures a single category; mixed panels are metered by circuit."""
    p = "LP-EM" if name == "ELI-1" else name
    if p not in PNL:
        return True                                 # elevator branches: one motor each
    return len({end_use(c) for c in PNL[p]["circuits"]} - {None}) == 1


HB = ["LP-H", "MP-H", "RP-H", "EVP", "EL-1", "EL-2", "ELI-1", "PV"]          # HDP branches in one-line order
FEEDER_CT = [n for n in HB if n not in ("ELI-1", "PV") and one_category(n)]
BY_CKT = ["LP-EM" if n == "ELI-1" else n for n in HB if n != "PV" and not one_category(n)]


def monitoring_text():
    """NYCECC C405.14 energy monitoring in plain sentences: E-501 note 6 (upper case) and SPEC-01 section 9."""
    def name(k):
        return k if k == "HVAC" else k.lower().replace("ev ", "EV ")
    # whole VA per panel; each category total is the sum of the parts shown, so the two always agree
    parts = {k: {p: int(round(x)) for p, x in v.items()} for k, v in end_use_va().items() if v}
    cats = "; ".join(f"{name(k)} {sum(v.values()):,} ({', '.join(f'{p} {x:,}' for p, x in v.items())})"
                     for k, v in parts.items())
    return (f"House energy monitoring (NYCECC C405.14) is by circuit: submeters with current sensors accurate to within "
            f"2 % (C405.14.3) on the {join(FEEDER_CT)} feeders, which each serve one end-use category, and multi-circuit "
            f"CT meters with a CT on each circuit of {join(BY_CKT)}, which serve more than one, so no category carries "
            f"load from another (C405.14.2 allows 5 %). The data acquisition system (DAS) in P05 totals each Table "
            f"C405.14.2 category, in connected VA: {cats}. Fans count as HVAC; the elevators, the elevator car, "
            "machine-room and pit circuits, telecom, access control and the booster and sump pumps as building "
            "operations; the LP-EM entrance and exit-landing circuit as exterior lighting. Process load and electric "
            "water heating: none on the house service (the kitchen equipment and the water heaters are on the tenant and "
            "dwelling-unit meters). The DAS stores hourly data for 36 months (C405.14.4) and produces the graphical "
            "energy report (C405.14.5). A PV production meter on the INV-1 output reports hourly to the DAS (C405.14.6).")


STAMP = "PORTFOLIO STUDY - NOT FOR CONSTRUCTION"
# The stamp is one line at (1.8, 2.6) in on every sheet (b5_sheets.py; its box measured in Revit: x 1.72-9.89, y
# 2.13-2.68). On E-302 the garage plan and its title start at x 9.9, so the stamp there is two lines, raised to
# (1.8, 3.1), well left of the plan (sheet: x, y, text).
STAMP_AT = {"E-302": [1.8, 3.1, "PORTFOLIO STUDY -\nNOT FOR CONSTRUCTION"]}


def crop(x0, y0, x1, y1, m=3.0):
    return [round(x0 - m, 2), round(y0 - m, 2), round(x1 + m, 2), round(y1 + m, 2)]


# ------------------------------------------------------------------------------------------------ plan views
# The Block 35 street crop runs 3.45 ft past the north face of the exterior wall (y 42.75), 1.4 ft more than the 3 ft
# margin: on the lighting plan the light of service passage 102A could be tagged there, outside, as two lines (type
# over circuit; the type K entrance light that stood at door 102A, also tagged there, is gone: the door opens into the
# passage, lighting.py exterior_exit_doors); the passage, beside the cafe stair and
# closet 101A, takes the tags of their lights (annotate.py pocket_rooms). The Block 37 crop runs 1.4 ft farther south
# of the storefronts of retail 105 and lobby 106 (to y -32.8) for the same reason: the tag of the type K entrance
# light at lobby door 106D (ext:ent:9) sits outside on the sidewalk, so the exit sign over that door (exit:27) and
# the entrance light at door 106C (ext:ent:8) are tagged in the lobby without their leaders crossing (with 13
# pendants in the lobby they had crossed). The views of the Block 35 crop (E-102.1, E-202.1, E-302.2) are 0.0875 in
# (0.7 ft at 1/8 in) higher on their sheets, and those of the Block 37 crop (E-102.2, E-202.2, E-302.3) 0.0875 in
# lower (LAYOUT), so their grids stay where they were.
AREAS = {
    "GAR": [("Parking", crop(-109.5, -29.5, 69.8, 40.8), 96, "PARKING GARAGE")],
    "STR": [("L1 - Block 35", crop(-111.5, -29.2, -49.8, 43.2), 96, "STREET LEVEL - BLOCK 35 (CAFE 101, KITCHEN 102, DINING 103, POCKET PARK 104)"),
            ("L1 - Block 37", crop(-49.0, -29.8, 8.9, 42.8), 96, "STREET LEVEL - BLOCK 37 (RETAIL 105, LOBBY 106, UTILITY 107)"),
            ("L1 - Block 43", crop(3.8, -30.4, 70.6, 41.7), 96, "STREET LEVEL - BLOCK 43 (RETAIL 108, 109)")],
    "OFF": [("L4", crop(-110.4, -8.3, -50.0, 41.7), 48, "OFFICE 401")],
    "RES": [("L4", crop(-49.0, -29.6, 70.6, 41.7), 96, "LEVEL 4 RESIDENTIAL (UNITS 403-410)"),
            # top edge 1.8 ft past the unit's north wall face (y 2.24): the corridor 402 luminaires (y 4.4) stay out
            ("L4", [-22.8, -32.6, 6.1, 4.0], 48, "ENLARGED LOFT UNIT 405"),
            # the loft story of unit 405 (lofts.py): on L5, its floor 2'-4" below the level, so the view range starts
            # 3 ft below L5 (b5_views.py "bottom") to take in the loft receptacles and floor boxes; the crop as E-104.2
            # in x, from 2.1 ft south of the stair landing to the top edge of E-104.2
            ("L5", [-22.8, -18.5, 6.1, 4.0], 48, "ENLARGED LOFT UNIT 405, LOFT STORY (LEVEL 5)", dict(bottom=-3.0))],
}
SHEET_OF = {"GAR": "1", "STR": "2", "OFF": "3", "RES": "4"}
VIEWS = []
for area, lst in AREAS.items():
    for kind, prefix in (("ltg", "E-10"), ("pwr", "E-20")):
        for i, (lvl, cr, sc, title, *more) in enumerate(lst):
            VIEWS.append(dict(name=f"{prefix}{SHEET_OF[area]}.{i + 1} {'LIGHTING' if kind == 'ltg' else 'POWER'} - {title}",
                              title=f"{'LIGHTING' if kind == 'ltg' else 'POWER'} PLAN - {title}", level=lvl, crop=cr,
                              scale=sc, kind=kind, sheet=f"{prefix}{SHEET_OF[area]}", **(more[0] if more else {})))
# mezzanine dining 200 (L2) and the cafe stair landing (M1) on E-102: the view sits on M1 and also shows the L2
# elements ("also"), so the emergency luminaires of 200 and the stair-head luminaire and directional exit sign that
# lighting note 3 lists are on a plan. View range (top, cut) in ft above M1 (el. 5.5 ft): the top at 18.5 ft stays
# below L3 (18.83 ft); the underlay is the M1 view of b5_underlay.py, cut at 9.5 ft, through the L2 walls (8.08 ft).
# Code that picks a view's elements or rooms by level must take the "also" levels too, as b5_views.py lvls() does.
VIEWS.append(dict(name="E-102.4 LIGHTING - MEZZANINE DINING 200 AND CAFE STAIR LANDING",
                  title="LIGHTING PLAN - MEZZANINE DINING 200 (L2) AND CAFE STAIR LANDING (M1)", level="M1",
                  also=["L2"], range=[13.0, 12.5], crop=crop(-99.4, 18.8, -50.6, 41.7), scale=96, kind="ltg",
                  sheet="E-102"))
# Cafe Kitchen 102 at 1/4 in = 1 ft on E-202. At 1/8 in its 13 equipment connections and 6 GFCI receptacles leave no
# room in the kitchen for their circuit tags: on E-202.1 eight of the 19 tags sat outside it (three in stair S1, three
# on the elevator core, two in the cafe) and six leaders crossed the kitchen walls. annotate.py leave_to_enlarged()
# leaves the tags of a room drawn whole on an enlarged power plan of its level to that plan; E-202.1 keeps the symbols,
# and the E-202 kitchen note (kitchen_note below) sends the reader here. The crop takes in the kitchen and its walls
# (west face of the stair wall x -100.6, north face of the exterior wall y 42.75), the swings of both kitchen doors
# (the double-acting door 102B to the cafe and the exterior door 102A on the east wall, whose swing ends at x -61.1)
# and panel KP-101, which feeds the kitchen, on the cafe face of the kitchen wall (y 25.04) with its 3 ft working
# space down to y 22.04 (design.panel_spot), so the panel is tagged here as well (annotate.py faces_off_view leaves a
# panel untagged where its room side is off the view), but not the whole cafe, so the cafe keeps its tags on E-202.1. At this scale every kitchen tag sits in the room beside its own symbol, three
# with a short leader: K2 (in the corner between the west wall, a GFCI receptacle and K1), and K4 and K10, whose
# circuits would otherwise span the gap between their own box and the next one (annotate.py BETWEEN_MARGIN).
# check_kitchen_note() checks that the tags E-202.4 takes from E-202.1 are the kitchen devices of the note.
VIEWS.append(dict(name="E-202.4 POWER - ENLARGED CAFE KITCHEN 102", title="POWER PLAN - ENLARGED CAFE KITCHEN 102",
                  level="L1 - Block 35", crop=[-101.5, 21.8, -60.5, 43.5], scale=48, kind="pwr", sheet="E-202"))
# fire alarm plans: one for every level with fire alarm devices (data/devices.json), each device on the plan of its own
# level and on no other (the layout check below). Levels 2, 3 and 5 differ from level 4 (units, lofts, offices), so
# no plan is called typical. The street level is split across three levels, as on E-102. The cafe stair landing M1
# has one device, the elevator 1 lobby smoke detector, at the same plan point as the one on L1 - Block 35, so a
# small M1 view shows it apart from the Block 35 plan. The full floors (levels 2 to 5 and the roof) share the E-301.1
# crop in x, so their grids line up from sheet to sheet; the roof crop runs 1 ft past the north walls of R2 (y 44.0).
# The garage crop is 1 ft narrower each side than E-101's: on E-302 the plan sits right of the stamp (LAYOUT).
# The views keep the default view range (b5_views.py: cut 29 ft above the level), which takes in every device, but
# for the bottom of a plan whose level has a device below it: the heat detectors of the hoistway pits (devices.py
# PIT_HD), 4 ft below Parking, so the Parking plan looks down to 0.5 ft or more under the lowest device's bottom
# (b5_views.py "bottom", as E-104.3 has it; the FA view check below).
FA_FLOOR = crop(-110.4, -29.6, 70.6, 41.7, 2)
FA_PLANS = [("E-301", "L4", FA_FLOOR, "LEVEL 4"),
            ("E-302", "Parking", [-111.5, -32.5, 71.8, 43.8], "PARKING GARAGE")] + \
           [("E-302", lvl, cr, title) for lvl, cr, _, title in AREAS["STR"]] + \
           [("E-303", "L2", FA_FLOOR, "LEVEL 2"), ("E-303", "L3", FA_FLOOR, "LEVEL 3"),
            ("E-303", "M1", crop(-100.5, 18.5, -89.0, 34.5), "CAFE STAIR LANDING (M1)"),
            ("E-304", "L5", FA_FLOOR, "LEVEL 5"), ("E-304", "R2", FA_FLOOR[:3] + [45.0], "ROOF (R2)")]
# A fire alarm plan also shows ("also") a level 1.5 ft or less above its own that has no plan of its own: the roof
# deck level Green Roof Hardscape, 1.08 ft above R2, where the roof rooms are. The roof plan then tags green roof
# R100, onto which the two roof elevator landings open (E-301 note 3), and annotate.py keeps the labels of their heat
# detectors on the roof side of the hoistway walls, by the R100 outline.
_plan_levels = {v["level"] for v in VIEWS} | {p[1] for p in FA_PLANS}
for _i, (_sh, _lvl, _cr, _title) in enumerate(FA_PLANS):
    _n = sum(1 for p in FA_PLANS[:_i + 1] if p[0] == _sh)
    _also = [lv for lv, el in D.LEVEL_ELEV.items()
             if 0.0 < el - D.LEVEL_ELEV[_lvl] <= 1.5 and lv not in _plan_levels]
    _low = min([e["off"] for e in PLACE["elements"] if e["cat"] == "fa" and e["level"] == _lvl] + [0.0])
    VIEWS.append(dict(name=f"{_sh}.{_n} FIRE ALARM - {_title}", title=f"FIRE ALARM PLAN - {_title}", level=_lvl,
                      crop=list(_cr), scale=96, kind="fa", sheet=_sh, **({"also": _also} if _also else {}),
                      **({"bottom": math.floor((_low - 0.5) * 2) / 2} if _low < 0 else {})))
# the sheet of each level's fire alarm plan (riser rows, FA notes)
FA_SHEET = {}
for _v in VIEWS:
    if _v["kind"] == "fa":
        for _lvl in [_v["level"]] + list(_v.get("also", [])):
            FA_SHEET.setdefault(_lvl, _v["sheet"])
VIEWS.append(dict(name="E-401.1 ELECTRICAL ROOM P05", title="ENLARGED PLAN - MAIN ELECTRICAL ROOM P05",
                  level="Parking", crop=[47.0, -31.5, 73.0, 6.0], scale=24, kind="room", sheet="E-401"))

# working space zones in P05 (NEC 110.26(A)): 120/208 V is 0-150 V to ground, so 3 ft for every condition;
# width >= 30 in or the equipment width; height from the floor to 6.5 ft or to the top of the equipment, whichever
# is greater (110.26(A)(3)); MSB gets the doubled 6 ft depth that allows one entrance (110.26(C)(2)(b)).
# (width, depth, working-space depth, height of the equipment itself) in ft; heights as b2_families EQUIP. The pad
# under the floor-standing gear is added in ws_height() below, and b6_coord DEDIC adds the same pad.
ZONES = []
EQUIP_P05 = {"MSB": (12.0, 3.0, 6.0, 7.5), "HDP": (6.0, 2.0, 3.0, 7.5), "MC-R": (8.0, 1.0, 3.0, 7.0),
             "MC-C": (4.0, 1.0, 3.0, 7.0), "LP-H": (1.67, 0.5, 3.0, 6.5), "MP-H": (1.67, 0.5, 3.0, 6.5),
             "FA-SW": (2.5, 0.67, 3.0, 6.5)}


def ft_in(ft):
    """Feet as a feet-inches label, e.g. 7.5 -> 7'-6"."""
    inch = int(round(ft * 12))
    return f"{inch // 12}'-{inch % 12}\""


# MSB, HDP, MC-R and MC-C stand on 4 in housekeeping pads (E-401 note 6). 110.26(A)(3) measures the working-space
# height from the floor, so the top of that equipment is its own height plus the pad.
PAD_FT = 4 / 12.0
ON_PAD = ("MSB", "HDP", "MC-R", "MC-C")


def ws_height(name):
    """Working-space height in ft: 6.5 ft or the top of the equipment above the floor, whichever is greater."""
    return max(6.5, EQUIP_P05[name][3] + (PAD_FT if name in ON_PAD else 0.0))


for e in PLACE["elements"]:
    if e["cat"] == "panel" and e["params"]["panel_name"] in EQUIP_P05:
        w, dep, ws, ht = EQUIP_P05[e["params"]["panel_name"]]
        w = max(w, 2.5)
        r = e["rot"]
        ux, uy = math.cos(r), math.sin(r)          # along the equipment face
        nx, ny = -math.sin(r), math.cos(r)         # family +Y: front of the equipment
        fx, fy = e["x"] + nx * dep, e["y"] + ny * dep
        pts = [(fx - ux * w / 2, fy - uy * w / 2), (fx + ux * w / 2, fy + uy * w / 2),
               (fx + ux * w / 2 + nx * ws, fy + uy * w / 2 + ny * ws), (fx - ux * w / 2 + nx * ws, fy - uy * w / 2 + ny * ws)]
        ZONES.append(dict(name=e["params"]["panel_name"], depth=ws, pts=[[round(a, 3), round(b, 3)] for a, b in pts],
                          label=f"{e['params']['panel_name']} WORKING SPACE {ft_in(ws)} DEEP x {w:.1f} FT WIDE x "
                                f"{ft_in(ws_height(e['params']['panel_name']))} HIGH"))

# Fire alarm meter and 30 A fused switch (E-501): service equipment ahead of the main (230.82(5)), on the west wall
# between MSB and HDP so it is grouped with the MSB service section (230.72(A)). It is not a model element, so E-401
# draws its outline (outline=True: solid, labelled with its name, skipped by b6_coord) and its working space,
# which annotate.py labels and b6_coord checks like the others.
_w, _dep, _ws, _ht = EQUIP_P05["FA-SW"]
_x0, _yc = 51.125, -10.5                                   # wall face (MSB and HDP backs) and the switch center
ZONES.append(dict(name="FA-SW", depth=_dep, outline=True,
                  pts=[[_x0, _yc - _w / 2], [_x0 + _dep, _yc - _w / 2], [_x0 + _dep, _yc + _w / 2], [_x0, _yc + _w / 2]],
                  label="FA-SW"))
ZONES.append(dict(name="FA-SW", depth=_ws,
                  pts=[[_x0 + _dep, _yc - _w / 2], [_x0 + _dep + _ws, _yc - _w / 2], [_x0 + _dep + _ws, _yc + _w / 2],
                       [_x0 + _dep, _yc + _w / 2]],
                  label=f"FA-SW WORKING SPACE {ft_in(_ws)} DEEP x {_w:.1f} FT WIDE x {ft_in(ws_height('FA-SW'))} HIGH"))

# retail display track runs (lighting.json accent) for the lighting plans: the run line through its type E heads,
# and the permanent current limiter (CL) of the run as a 0.8 ft square at its south (or west) end with its rating
# below (Equation 4-9 TRK item 2). Model feet; b5_views.py draws them on the 'ltg' views of the level.
TRACKS = []
for _a in LT.get("accent", []):
    for _r in _a["runs"]:
        (_xa, _ya), (_xb, _yb) = sorted([(_r["x0"], _r["y0"]), (_r["x1"], _r["y1"])], key=lambda p: (p[1], p[0]))
        _n = math.hypot(_xb - _xa, _yb - _ya)
        _cx, _cy = _xa - 0.4 * (_xb - _xa) / _n, _ya - 0.4 * (_yb - _ya) / _n
        TRACKS.append(dict(room=_a["number"], level=_a["level"], heads=_r["heads"], limiter_w=_r["limiter_w"],
                           run=[_xa, _ya, _xb, _yb],
                           box=[[round(_cx + dx_, 3), round(_cy + dy_, 3)]
                                for dx_, dy_ in ((-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4))],
                           label=[round(_cx, 3), round(_cy - 0.7, 3), f"CL {_r['limiter_w']} W"]))

# ------------------------------------------------------------------------------------------------ drafting views
DRAFT = []


NTS = "NOT TO SCALE"


def dv(name, scale, title, scale_name=None):
    """A drafting view. scale is the drawing scale its content is drawn for; scale_name, if given, is the text the
    view title and the sheet Scale field show instead of that scale (b5_views sets it as the custom scale name)."""
    v = dict(name=name, scale=scale, title=title, lines=[], arcs=[], texts=[], fills=[])
    if scale_name:
        v["scale_name"] = scale_name
    DRAFT.append(v)
    return v


def L(v, x0, y0, x1, y1, w="thin"):
    v["lines"].append([round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4), w])


def T(v, x, y, s, size="3/32", align="L", width=None):
    v["texts"].append([round(x, 4), round(y, 4), s, size, align, width])


def C(v, x, y, r, a0=0.0, a1=2 * math.pi, w="thin"):
    v["arcs"].append([round(x, 4), round(y, 4), r, a0, a1, w])


def R(v, x0, y0, x1, y1, w="thin"):
    L(v, x0, y0, x1, y0, w)
    L(v, x1, y0, x1, y1, w)
    L(v, x1, y1, x0, y1, w)
    L(v, x0, y1, x0, y0, w)


# ---- legend (1/4" = 1'-0": symbols at model size, as they appear on 1/8" and 1/4" plans)
# the sheets whose notes give the heights of the sign outlets and of the show-window receptacles (sign_note and
# show_window_note write the notes; the assert after them checks these lists)
SIGN_SHEETS, SW_SHEETS = ["E-202", "E-203"], ["E-202"]
lg = dv("E-001.2 SYMBOL LEGEND", 48, "SYMBOL LEGEND")
LUMS = json.load(open(os.path.join(ROOT, "data", "luminaires.json")))
ROUND = {"B": 0.33, "E": 0.17, "H": 0.75, "J": 0.3, "L": 0.58}
row = 0
T(lg, 0, 2.0, "LUMINAIRES (TYPE MARK IN TAG; SHADED = ON CENTRAL INVERTER ELI-1)", "1/8")
for Lm in LUMS:
    y = -1.8 * row
    if Lm["tag"] in ROUND:
        C(lg, 1.5, y, ROUND[Lm["tag"]])
    else:
        R(lg, 1.5 - Lm["L"] / 2, y - Lm["W"] / 2, 1.5 + Lm["L"] / 2, y + Lm["W"] / 2)
    T(lg, 4.5, y + 0.25, f"{Lm['tag']}  {Lm['desc'].upper()}" + (f", {Lm['lm']} LM, {Lm['w']} W" if Lm['lm'] else f", {Lm['w']} W"))
    row += 1
y = -1.8 * row
lg["fills"].append([[0.0, y - 0.5], [3.0, y - 0.5], [3.0, y + 0.5], [0.0, y + 0.5]])
T(lg, 4.5, y + 0.25, "EMERGENCY LUMINAIRE: NORMAL LUMINAIRE FED FROM LP-EM (ELI-1), SHOWN SHADED")
# display track and its current limiter, drawn as on the lighting plans (TRACKS, b5_views.py)
row += 1
y = -1.8 * row
L(lg, 0.0, y, 3.0, y, "med")
C(lg, 0.75, y, ROUND["E"])
C(lg, 2.25, y, ROUND["E"])
T(lg, 4.5, y + 0.25, "DISPLAY TRACK WITH TYPE E HEADS (RETAIL "
  + sheet_case(join([a["number"] for a in LT.get("accent", [])])) + "), ONE LINE PER RUN")
row += 1
y = -1.8 * row
L(lg, 0.0, y, 1.1, y, "med")
R(lg, 1.1, y - 0.4, 1.9, y + 0.4, "med")
T(lg, 4.5, y + 0.25, "CL  PERMANENT CURRENT LIMITER ON EACH TRACK RUN, RATING IN W (TRK, EQ. 4-9 ITEM 2)")
# sidelit daylight zone boundary, dashed as b5_views.py draws it on the lighting plans (DAYLIGHT), and its labels
row += 1
y = -1.8 * row
L(lg, 0.0, y, 3.0, y, "dash")
T(lg, 4.5, y + 0.25, "SIDELIT DAYLIGHT ZONE BOUNDARY (C405.2.4.2), LABELED PRIMARY OR SECONDARY ZONE AND:")
T(lg, 4.5, y - 0.37, "DIMMED (BY THE PS IN THE ZONE), EXEMPT OR NOT REQUIRED; SEE LIGHTING NOTE 2")
row += 2
# the kitchen hood on the enlarged kitchen plan, dashed as b5_views.py draws it (HOODS), with the release cabinet and
# the appliance contactor enclosure on the wall beside it in medium lines; the hood control panel is an equipment
# connection marked HCP under its tag (annotate.dev_mark)
y = -1.8 * row
for _a, _b in (((0.0, y - 0.45), (2.2, y - 0.45)), ((2.2, y - 0.45), (2.2, y + 0.45)), ((2.2, y + 0.45), (0.0, y + 0.45)),
               ((0.0, y + 0.45), (0.0, y - 0.45))):
    L(lg, _a[0], _a[1], _b[0], _b[1], "dash")
R(lg, 2.4, y - 0.33, 3.0, y + 0.33, "med")
T(lg, 4.5, y + 0.25, "KITCHEN HOOD ABOVE (TYPE I), DASHED; RC = ITS RELEASE CABINET, AC = APPLIANCE CONTACTORS,")
T(lg, 4.5, y - 0.37, "HCP = HOOD CONTROL PANEL, MARKED UNDER ITS CIRCUIT TAG; SEE E-202 NOTES")
row += 2
X2 = 34.0
r2 = 0
T(lg, X2, 2.0, "WIRING DEVICES, CONTROLS AND EQUIPMENT", "1/8")


def dev_sym(v, x, y, kind):
    def s(x0, y0, x1, y1):
        L(v, x + x0, y + y0, x + x1, y + y1)
    if kind in ("DUP", "GFCI", "CR"):
        C(v, x, y + 0.6, 0.4)
        s(-0.15, 0.1, -0.15, 1.1)
        s(0.15, 0.1, 0.15, 1.1)
        s(0, 0, 0, 0.2)
        L(v, x - 0.6, y, x + 0.6, y, "med")
    if kind == "GFCI":
        R(v, x - 0.2, y + 1.1, x + 0.2, y + 1.4)
        s(-0.2, 1.4, 0.2, 1.1)
    if kind == "SP":                # SNW Load Connection "Special purpose receptacle" (b2_families.py)
        C(v, x, y + 0.6, 0.4)
        s(0, 0, 0, 0.2)
        s(-0.3, 0.42, 0.3, 0.42)
        s(0.3, 0.42, 0, 0.92)
        s(0, 0.92, -0.3, 0.42)
        L(v, x - 0.6, y, x + 0.6, y, "med")
    if kind == "CR":
        s(-0.5, 0.6, -0.4, 0.6)
        s(0.4, 0.6, 0.5, 0.6)
        s(-0.4, 0.2, 0.4, 1.0)
    if kind == "FB":
        R(v, x - 0.6, y - 0.6 + 0.6, x + 0.6, y + 0.6 + 0.6)
        C(v, x, y + 0.6, 0.4)
        s(-0.15, 0.1, -0.15, 1.1)
        s(0.15, 0.1, 0.15, 1.1)
    if kind in ("S", "SD", "LV"):
        C(v, x, y + 0.8, 0.2, 0.0, 1.5 * math.pi)
        C(v, x, y + 0.4, 0.2, math.pi, 2.5 * math.pi)
        s(0, 0, 0, 0.2)
        L(v, x - 0.6, y, x + 0.6, y, "med")
    if kind == "SD":
        s(-0.3, 0.05, 0.3, 0.05)
        s(0.3, 0.05, 0.3, 1.2)
    if kind == "LV":
        R(v, x - 0.4, y + 0.05, x + 0.4, y + 1.15)
    if kind == "OS":
        C(v, x, y + 0.5, 0.5)
        C(v, x, y + 0.5, 0.2)
        s(-0.5, 0.5, -0.2, 0.5)
        s(0.2, 0.5, 0.5, 0.5)
    if kind == "PS":            # photosensor: circle with a letter P, as b2_families.py draws it
        C(v, x, y + 0.5, 0.45)
        s(-0.08, 0.28, -0.08, 0.72)
        C(v, x - 0.08, y + 0.6, 0.12, 1.5 * math.pi, 2.5 * math.pi)


DEVS = [("DUP", "DUPLEX RECEPTACLE, 20 A 125 V, +18 IN AFF (TAMPER-RESISTANT IN DWELLINGS, 406.12)"),
        ("GFCI", "GFCI DUPLEX RECEPTACLE (210.8), +18 IN OR +44 IN ABOVE COUNTERS"),
        ("SP", "SPECIAL-PURPOSE RECEPTACLE (DRYER): NEMA 14-30R, 30 A 125/250 V 3-POLE 4-WIRE GROUNDING, "
               "HEIGHT AS NOTED"),
        ("CR", "CONTROLLED RECEPTACLE, AUTOMATIC CONTROL PER NYCECC C405.13, MARKED (406.3(E))"),
        # the show-window receptacles (devices.py SWR), marked SW under their tag (annotate.dev_mark)
        ("DUP", "SW: SHOW-WINDOW RECEPTACLE WITHIN 18 IN OF THE TOP OF THE SHOW WINDOW (210.62), HEIGHT PER "
                f"{sheet_case(join(SW_SHEETS))} NOTES"),
        ("FB", "FLUSH FLOOR BOX WITH DUPLEX RECEPTACLE AND DATA"),
        ("S", "WALL SWITCH, +46 IN AFF"),
        ("SD", "DIMMER, 0-10 V, +46 IN AFF"),
        ("LV", "LOW-VOLTAGE LIGHTING CONTROL STATION (NETWORKED ROOM CONTROLLER), +46 IN AFF"),
        ("OS", "CEILING OCCUPANCY SENSOR, DUAL TECHNOLOGY (C405.2.1)"),
        ("PS", "CEILING PHOTOSENSOR: DIMS THE LUMINAIRES OF ITS DAYLIGHT ZONE (C405.2.4.1)")]
for k, txt in DEVS:
    y = -1.8 * (r2 + 1)
    dev_sym(lg, X2 + 1.5, y - 0.5, k)
    T(lg, X2 + 4.5, y + 0.25, txt)
    r2 += 1
EQ = [("box", 1.67, 0.5, "PANELBOARD, SURFACE OR FLUSH, NAME PER TAG"),
      ("box", 4.0, 1.0, "SWITCHBOARD / METER CENTER (SEE E-401, E-501)"),
      ("sq", 0.5, 0.5, "EQUIPMENT CONNECTION / JUNCTION BOX; LOAD PER EQUIPMENT SCHEDULE E-601 (DWELLING UNITS: UNIT "
                       "PANEL SCHEDULE)"),
      ("sq", 0.5, 0.5, "EV: LEVEL 2 EVSE 40 A 2P (EV) OR EV-CAPABLE 40 A 2P CIRCUIT IN JUNCTION BOX (EVC), BC 406.4.10"),
      # the sign outlet at each tenant entrance (devices.py SIGN), marked SIGN under its tag as the EV boxes are
      ("sq", 0.5, 0.5, "SIGN: SIGN OUTLET BOX OVER A TENANT ENTRANCE, 20 A SIGN CIRCUIT (600.5(A)), HEIGHT PER "
                       f"{sheet_case(join(SIGN_SHEETS))} NOTES"),
      ("round", 0.25, 0.25, "FIRE ALARM: SMOKE (SD), HEAT (HD), CO DETECTOR (CO), BELL"),
      ("round", 0.25, 0.25, "SMOKE/CO ALARM IN UNITS (SCO): PHOTOELECTRIC, LISTED TO UL 217 (8TH EDITION OR LATER) "
                            "AND UL 2034"),
      # the STA rating (cd) on a second line of the same row, so the legend keeps its rows and its width
      # MM: the monitor module of the kitchen hood's fire-extinguishing system (devices.py; E-301 note HOOD_FA_N)
      ("sq", 0.5, 0.3, "FIRE ALARM: DUCT DETECTOR (DD); MONITOR MODULES: WATERFLOW (WF), TAMPER (TS), KITCHEN HOOD SYSTEM "
                       "(MM);\nAMBER CO STROBE (STA), ITS RATING IN ITS LABEL ON THE PLANS: STA 15cd = 15 CANDELA (E-301 "
                       "NOTE 7)"),
      # RM: the control relays of the elevator recall and of the ERV fan shutdown (devices.py; E-302 and E-304 notes)
      ("sq", 0.5, 0.3, "FIRE ALARM: CONTROL RELAY MODULE (RM): ELEVATOR RECALL, ERV FAN SHUTDOWN (E-301 RISER)"),
      ("box", 2.5, 0.5, "FIRE ALARM CONTROL PANEL (FACP) / ANNUNCIATOR (ANN)"),
      # NPS: the NAC power supply of NACs 5 and 6 beside the FACP (devices.py; E-301 note 8)
      ("box", 1.2, 0.3, "FIRE ALARM NAC POWER SUPPLY (NPS) (E-301 NOTE 8)")]
for kind, w, h, txt in EQ:
    y = -1.8 * (r2 + 1)
    if kind == "round":
        C(lg, X2 + 1.5, y, w)
    else:
        R(lg, X2 + 1.5 - w / 2, y - h / 2, X2 + 1.5 + w / 2, y + h / 2)
    T(lg, X2 + 4.5, y + 0.25, txt)
    r2 += 1
T(lg, X2, -1.8 * (r2 + 1.5), "TAGS: FIXTURE TYPE MARK (E.G. A, D1), PANEL/CIRCUIT (E.G. LP-EM/3), PANEL NAME. "
  "AFF = ABOVE FINISHED FLOOR.")
LEGEND_ROWS = r2        # rows of the right column, the lowest of the legend (LAYOUT keeps its bottom in place)

# ---- one-line diagram: a schematic, labeled NOT TO SCALE; drawn at view scale 1 with coordinates in sheet inches / 12
ol = dv("E-501.1 ONE-LINE DIAGRAM", 1, "ONE-LINE DIAGRAM", scale_name=NTS)
IN = 1 / 12.0


def ol_l(x0, y0, x1, y1, w="med"):
    L(ol, x0 * IN, y0 * IN, x1 * IN, y1 * IN, w)


def ol_t(x, y, s, size="3/32", align="L", width=None):
    T(ol, x * IN, y * IN, s, size, align, width * IN if width else None)


# Overcurrent devices sit in a gap of the vertical conductor from y - g to y + g (g = 0.18 or 0.2 in); the symbols
# are defined in the ONE-LINE SYMBOLS legend below.
def brk(x, y):
    # circuit breaker: arc bulging left across the vertical line
    C(ol, x * IN, y * IN, 0.18 * IN, 0.5 * math.pi, 1.5 * math.pi, "med")


def fuse(x, y, g=0.18):
    # fuse: small box with the conductor through it
    R(ol, (x - 0.06) * IN, (y - 0.14) * IN, (x + 0.06) * IN, (y + 0.14) * IN, "med")
    ol_l(x, y - g, x, y + g, "thin")


def fsw(x, y, g=0.18):
    # fused switch: open blade hinged at the upper contact, over a fuse
    ol_l(x, y + g, x - 0.13, y + 0.03)
    R(ol, (x - 0.06) * IN, (y - 0.16) * IN, (x + 0.06) * IN, (y - 0.01) * IN, "med")
    ol_l(x, y - g, x, y - 0.01, "thin")


def meter(x, y):
    # revenue meter or submeter (kWh), drawn on its conductor
    C(ol, x * IN, y * IN, 0.22 * IN, w="med")
    ol_t(x, y + 0.05, "kWh", "1/16", "C")


def ct(x, y):
    # current transformer: small circle around the conductor
    C(ol, x * IN, y * IN, 0.12 * IN)


def motor(x, y):
    # elevator driving machine (motor)
    C(ol, x * IN, y * IN, 0.3 * IN, w="med")
    ol_t(x, y + 0.075, "M", "3/32", "C")


def wire(f):
    """Phase conductor size for a short label: #4, 600 KCMIL, or 3 SETS 400 KCMIL."""
    s = f"{f['size']} KCMIL" if f["size"].isdigit() and int(f["size"]) >= 250 else f"#{f['size']}"
    return f"{f['sets']} SETS {s}" if f["sets"] > 1 else s


def rating(n):
    """Equipment short-circuit rating and the available fault current at it (CALC-01 fault sheet), for a label. The
    elevator disconnects are not panels: their rating is the design.json aic value that CALC-01 prints."""
    ka = PNL[n]["aic_ka"] if n in PNL else DES["aic"][n] // 1000
    return f"{ka} kA, ISC {FEED[n]['isc_a'] / 1000:.1f} kA"


def panel_box(x, y, name, sub=""):
    R(ol, (x - 0.55) * IN, (y - 0.3) * IN, (x + 0.55) * IN, (y + 0.3) * IN, "med")
    ol_t(x, y + 0.08, name, "3/32", "C")
    if sub:
        ol_t(x, y - 0.5, sub, "1/16", "C", 1.6)


def feeder_txt(x, y, name):
    f = FEED[name]
    ol_t(x, y, f"{f['ocpd']} A", "1/16")
    ol_t(x, y - 0.22, cond_txt(f), "1/16", width=2.0)


# utility, service and MSB
ol_t(0.3, 21.6, "CON EDISON NETWORK (UTILITY VAULT)", "3/32")
C(ol, 3.0 * IN, 20.9 * IN, 0.3 * IN, w="med")
C(ol, 3.0 * IN, 20.45 * IN, 0.3 * IN, w="med")
ol_t(3.6, 20.9, "120/208 V, 3 PH, 4 W NETWORK SERVICE. AVAILABLE FAULT CURRENT 200 kA SYM AT THE SERVICE "
                "TERMINATION: CON EDISON EO-2080 NETWORK DESIGN VALUE (WRITTEN VALUE FROM CON EDISON AT FILING)", "1/16",
     width=9.0)
ol_l(3.0, 20.15, 3.0, 19.0)
ol_t(3.3, 19.5, f"SERVICE: {DES['service_sets']} SETS 4#{DES['service_size']} KCMIL CU, {int(DES['service_len'])} FT, "
                f"VD {DES['service_vd']} %", "1/16", width=6.0)
# service termination only: the house is metered on the HDP feeder (CTs in the MSB), the units and tenants in MC-R/MC-C
R(ol, 2.4 * IN, 18.2 * IN, 3.6 * IN, 19.0 * IN)
ol_t(3.0, 18.72, "CON EDISON\nSERVICE END BOX", "1/16", "C", 1.1)
ol_l(3.0, 18.2, 3.0, 16.8)
# fire alarm tap ahead of the main
ol_l(3.0, 17.7, 1.2, 17.7)
ol_l(1.2, 17.7, 1.2, 16.6)
meter(1.2, 16.4)
ol_l(1.2, 16.18, 1.2, 15.6)
fsw(1.2, 15.4, 0.2)
ol_l(1.2, 15.2, 1.2, 13.4)
panel_box(1.2, 13.1, "FACP", "LOBBY 106")
FA_GEC = nec.gec_for(FEED["FACP"]["size"])          # Table 250.66 on the fire alarm service conductors
ol_t(0.2, 12.3, f"FIRE ALARM METER + {FEED['FACP']['ocpd']} A FUSED SWITCH, CLASS J FUSES, 200 kA, AHEAD OF THE MAIN "
                "(230.82(5); NYC EC 760.41(A)(1)), PAINTED RED, LOCKED ON, MARKED FIRE ALARM CIRCUIT (760.41(D)(2), "
                "(E)). IT IS SERVICE EQUIPMENT: NEUTRAL RUN TO IT, MAIN BONDING JUMPER IN THE SWITCH (250.24(B), (C)), "
                f"ITS OWN #{FA_GEC} CU GEC FROM THE SWITCH NEUTRAL TERMINAL TO THE WATER PIPE ELECTRODE, NOT TO THE MSB "
                "GEC (NYC EC 760.33(A); 250.64(D)(2)), IN RACEWAY (250.64(B), (E)). " + cond_txt(FEED["FACP"]) +
                " (GREEN INSULATED EGC, 760.33(B)).", "1/16", width=3.4)
fsw(3.0, 16.6, 0.2)
ol_t(3.35, 16.95, f"MAIN {DES['service_ocpd']} A FUSED BOLTED-PRESSURE SWITCH, CLASS L FUSES, SHUNT TRIP. ARC ENERGY "
                  "REDUCTION 240.67(B)(3): ACTIVE ARC-FLASH MITIGATION RELAY TRIPS THE SWITCH. GFP NOT REQUIRED: "
                  "120 V TO GROUND (230.95)", "1/16", width=4.4)
ol_l(3.0, 16.4, 3.0, 15.6)
ol_l(1.8, 15.6, 22.6, 15.6, "thick")
ol_t(7.2, 15.85, f"MSB  MAIN SWITCHBOARD, {DES['msb_bus']} A BUS, 120/208 V 3 PH 4 W, 200 kA FULLY RATED.  ISC = "
                 f"{DES['msb_isc'] / 1000:.1f} kA (POINT-TO-POINT, CALC-01).  MAIN BONDING JUMPER {MBJ_KCMIL} KCMIL CU "
                 "(250.28(D)(1))", "3/32", width=15)
# feeders from MSB: Class L fused switches. HDP is fed at the left end of its bus, opposite the PV breaker (K38).
TOPS = [("MC-R", 6.0), ("MC-C", 13.0), ("HDP", 21.8)]
for name, x in TOPS:
    fsw(x, 15.2)
    ol_l(x, 15.6, x, 15.38)
    ol_l(x, 15.02, x, 12.6)
    feeder_txt(x + 0.3, 14.6, name)
# house revenue meter: Con Edison CT meter, CTs in the MSB on the HDP feeder (conductors over 4/0 are CT-metered)
HX0 = TOPS[-1][1]
ct(HX0, 13.55)
ol_l(HX0 + 0.12, 13.55, HX0 + 0.36, 13.55, "thin")
meter(HX0 + 0.58, 13.55)
ol_t(HX0 + 0.95, 13.75, "HOUSE METER: CON EDISON CT METER, CTS IN THE MSB ON THE HDP FEEDER (CON EDISON BLUE BOOK: "
                        "CT METERING FOR CONDUCTORS LARGER THAN 4/0)", "1/16", width=3.6)
# MC-R (label right of the feeder so the feeder does not cross it)
ol_l(4.0, 12.6, 9.0, 12.6, "thick")
ol_t(6.3, 12.95, f"MC-R RESIDENTIAL METER CENTER, {PNL['MC-R']['bus_a']} A BUS,\n{FEED['MC-R']['ocpd']} A MAIN, "
                f"{PNL['MC-R']['aic_ka']} kA, ISC {FEED['MC-R']['isc_a'] / 1000:.0f} kA", "1/16", width=3.4)
for i, x in enumerate((4.8, 6.2, 7.6)):
    ol_l(x, 12.6, x, 12.1)
    meter(x, 11.88)
    ol_l(x, 11.66, x, 11.2)
    brk(x, 11.0)
    ol_l(x, 10.8, x, 9.9)
    panel_box(x, 9.6, ("U-202", "U-405", "U-507")[i])
ol_t(8.3, 11.4, "...", "1/8")
UF = [FEED[u["panel"]] for u in DES["units"]]
SZ = sorted({f["size"] for f in UF}, key=lambda z: nec.SIZES.index(z))
UBUS = {}
for u in DES["units"]:
    UBUS.setdefault(u["panel_bus"], []).append(u["number"])
UBUS_T = f"{max(UBUS, key=lambda b: len(UBUS[b]))} A BUS" + "".join(
    f" ({b} A AT UNIT{'S' * (len(n) > 1)} {join(n)})" for b, n in sorted(UBUS.items())
    if b != max(UBUS, key=lambda b: len(UBUS[b])))
UOCP = sorted({f["ocpd"] for f in UF})
ol_t(4.0, 8.7, f"({len(UF)}) DWELLING UNIT PANELS, 120/208 V 1 PH 3 W, {UBUS_T}, "
               f"{UOCP[0]}{'-' + str(UOCP[-1]) if len(UOCP) > 1 else ''} A MAINS. FEEDER BREAKERS IN MC-R ARE FULLY "
               f"RATED {PNL['MC-R']['aic_ka']} kA (ISC {FEED['MC-R']['isc_a'] / 1000:.0f} kA AT THE MC-R BUS); UNIT "
               f"PANELS 10 kA (ISC {min(f['isc_a'] for f in UF) / 1000:.1f}-{max(f['isc_a'] for f in UF) / 1000:.1f} kA). "
               f"FEEDERS {SZ[0]} TO {SZ[-1]} AWG CU, SIZED FOR VOLTAGE DROP. SEE PANEL SCHEDULES.", "1/16", width=5.6)
# MC-C
TEN = ["RP-105", "RP-108", "RP-109", "OP-301", "OP-401", "OP-501", "KP-101"]
ol_l(9.8, 12.6, 21.0, 12.6, "thick")
ol_t(13.3, 12.85, f"MC-C COMMERCIAL METER CENTER {PNL['MC-C']['bus_a']} A BUS, {FEED['MC-C']['ocpd']} A MAIN, "
                 f"{PNL['MC-C']['aic_ka']} kA, ISC {FEED['MC-C']['isc_a'] / 1000:.0f} kA", "1/16", width=8)
for i, n in enumerate(TEN):
    x = 10.4 + i * 1.6
    ol_l(x, 12.6, x, 12.1)
    meter(x, 11.88)
    ol_l(x, 11.66, x, 11.2)
    brk(x, 11.0)
    ol_l(x, 10.8, x, 9.9)
    panel_box(x, 9.6, n, f"{FEED[n]['ocpd']} A, {wire(FEED[n])}\n{rating(n)}")
# HDP: supply at the left end of the bus, PV backfed breaker at the right end (705.12(B)(3)(2))
HX = 1.4
ol_l(HX0, 12.6, 22.4 + (len(HB) - 1) * HX, 12.6, "thick")
ol_t(HX0 + 0.3, 12.85, f"HDP HOUSE DISTRIBUTION SWITCHBOARD (FUSIBLE) {PNL['HDP']['bus_a']} A BUS, FED BY A "
                       f"{FEED['HDP']['ocpd']} A CLASS L FUSED SWITCH IN THE MSB, {PNL['HDP']['aic_ka']} kA, ISC "
                       f"{FEED['HDP']['isc_a'] / 1000:.0f} kA, CT-METERED HOUSE SERVICE", "1/16", width=9.0)
pv = DES["pv"]
# PV output circuit (design.py PV_WIRE): where 240.4(D) keeps the size that the 125 % ampacity alone would give off the
# breaker, the PV note says so, so the conductor on the label can be checked from the sheet
PV_AMP_ONLY = nec.wire_for_ampacity(1.25 * pv["inverter_a"], "14")
PV_WHY = (f" #{PV_AMP_ONLY} CU WOULD BE LIMITED TO A {nec.SMALL_OCPD[PV_AMP_ONLY]} A DEVICE (240.4(D))."
          if PV_AMP_ONLY != pv["wire"] and pv["ocpd"] > nec.SMALL_OCPD.get(PV_AMP_ONLY, pv["ocpd"]) else "")
for i, n in enumerate(HB):
    x = 22.4 + i * HX
    if n == "PV":
        brk(x, 12.2)
        ol_l(x, 12.6, x, 12.38)
        ol_l(x, 12.02, x, 11.22)
        meter(x, 11.0)                              # PV production meter (NYCECC C405.14.6)
        ol_l(x, 10.78, x, 9.9)
        ol_t(x - 1.15, 11.45, "PV PRODUCTION\nMETER, HOURLY\nDATA TO DAS\n(C405.14.6)", "1/16", width=0.9)
        R(ol, (x - 0.55) * IN, 9.3 * IN, (x + 0.55) * IN, 9.9 * IN, "med")
        ol_t(x, 9.55, "PV INV", "3/32", "C")
        ol_t(x, 9.0, f"{pv['ocpd']} A, #{pv['wire']}, {pv['inverter_kw']:.0f} kW", "1/16", "C", 1.2)
        ol_t(28.6, 15.0, f"PV: {pv['ocpd']} A BACKFED BREAKER AT THE END OF THE HDP BUS OPPOSITE THE "
                         f"{FEED['HDP']['ocpd']} A SUPPLY, LOAD SIDE OF THE HOUSE METER (705.12(B)(3)(2): 1.25 x "
                         f"{pv['inverter_a']} A + {pv['panel_main']} A = {1.25 * pv['inverter_a'] + pv['panel_main']:,.0f} A "
                         f"<= 1.2 x {pv['panel_bus']} A = {1.2 * pv['panel_bus']:,.0f} A). OUTPUT CIRCUIT: #{pv['wire']} CU + "
                         f"#{pv['egc']} G, {nec.AMP75[pv['wire']]} A AMPACITY, AT LEAST 125 % OF THE {pv['inverter_a']} A "
                         f"INVERTER OUTPUT (705.28(B)).{PV_WHY} PERMANENT LABEL AT THE BREAKER: "
                         "WARNING: POWER SOURCE OUTPUT CONNECTION - DO NOT RELOCATE THIS OVERCURRENT DEVICE "
                         f"(705.12(B)(3)(2), 110.21(B)). {pv['inverter_kw']:.0f} kW 208 V INVERTER, {pv['modules']} x "
                         f"{pv['module_w']} W = {pv['kwdc']} kW DC ON THE UPPER ROOFS, RAPID SHUTDOWN 690.12. VOLUNTARY: "
                         f"NYCECC C405.15.1 EXC. 2 APPLIES ({pv['roof_obstructed_pct']:.0f} % OF THE ROOF IS GREEN ROOF "
                         "OR TERRACE), SO C405.15.2 GOVERNS (E-001).", "1/16", width=4.2)
        continue
    fsw(x, 12.2)                                    # HDP is fusible: Class J fused switches
    ol_l(x, 12.6, x, 12.38)
    ol_l(x, 12.02, x, 9.9)
    if n == "ELI-1":
        # metered by circuit on the inverter output, in LP-EM; the input feeder label sits beside the input
        # conductor, clear of the output conductor below the box
        ol_t(x + 0.12, 10.65, f"INPUT {FEED[n]['ocpd']} A, {wire(FEED[n])}\n{rating(n)}", "1/16")
    elif one_category(n):
        ct(x, 11.3)                                 # CT submeter on the feeder
        ol_t(x + 0.2, 11.38, "CT", "1/16")
    else:
        ol_t(x + 0.12, 11.38, "CT ON EACH CKT", "1/16")
    if n.startswith("EL-"):
        motor(x, 9.6)
        ol_t(x, 9.0, f"ELEVATOR {n[-1]} DISC.\n{FEED[n]['ocpd']} A CLASS J, {wire(FEED[n])}\n{rating(n)}", "1/16",
             "C", 1.5)
    elif n == "ELI-1":
        panel_box(x, 9.6, n)
    else:
        panel_box(x, 9.6, n, f"{FEED[n]['ocpd']} A, {wire(FEED[n])}\n{rating(n)}")
# ELI-1 -> LP-EM: the inverter input device is a non-automatic switch, its OCPD is the Class J fuse in HDP
ELI_OUT = PNL["ELI-1"]["circuits"][0]["a"]
ELI_WIRE = PNL["ELI-1"]["circuits"][0]["wire"]
EM_BR = max(c["a"] for c in PNL["LP-EM"]["circuits"])
x = 22.4 + 6 * HX
ol_l(x, 9.3, x, 8.2)
fuse(x, 8.0, 0.2)
ol_l(x, 7.8, x, 7.2)
panel_box(x, 6.9, "LP-EM", f"EGRESS LTG + EXIT SIGNS\n{rating('LP-EM')}")
ol_t(x + 0.7, 7.05, "CT ON EACH CIRCUIT", "1/16")
ol_t(x + 0.3, 8.25, f"{ELI_OUT} A CLASS J OUTPUT FUSE, #{ELI_WIRE};\nLP-EM {EM_BR} A CLASS J BRANCH\nFUSES, 2:1 "
                    "SELECTIVE (700.32)", "1/16", width=1.65)
ol_t(x - 3.0, 7.6, "ELI-1: 6 kVA UL 924 CENTRAL\nLIGHTING INVERTER, 90 MIN\n(BC 1008.3, 2702.1.7.1).\nINPUT: NON-AUTOMATIC "
                   f"SWITCH;\nINPUT OCPD {FEED['ELI-1']['ocpd']} A CLASS J IN HDP", "1/16", width=2.6)
# energy-monitoring data acquisition system (NYCECC C405.14; categories in E-501 note 6)
R(ol, 22.0 * IN, 7.55 * IN, 26.0 * IN, 8.35 * IN, "med")
ol_t(22.1, 8.25, "DAS: ENERGY-MONITORING DATA ACQUISITION SYSTEM IN P05: HOURLY DATA, 36 MONTHS STORED, GRAPHICAL "
                 "REPORT (C405.14.4, C405.14.5). INPUTS: SUBMETERS MARKED CT, A CT ON EACH CIRCUIT OF "
                 f"{sheet_case(join(BY_CKT))} AND THE PV PRODUCTION METER. CATEGORIES: NOTE 6.", "1/16", width=3.8)
# one-line symbol legend (the E-001 legend covers the plan symbols only)
ol_t(10.0, 8.6, "ONE-LINE SYMBOLS", "3/32")
for col, row, k, s in (
        (0, 0, "brk", "CIRCUIT BREAKER (MC-R AND MC-C BRANCHES; PV BACKFED BREAKER)"),
        (0, 1, "fsw", "FUSED SWITCH (MSB MAIN AND FEEDERS, HDP BRANCHES, FIRE ALARM SWITCH): CLASS L FUSES ABOVE "
                      "600 A, CLASS J AT 600 A AND BELOW"),
        (0, 2, "fuse", "FUSE, CLASS J (ELI-1 OUTPUT)"),
        (1, 0, "kwh", "REVENUE METER OR SUBMETER (kWh)"),
        (1, 1, "ct", "CURRENT TRANSFORMER (CT) FOR A METER OR SUBMETER"),
        (1, 2, "mot", "ELEVATOR DRIVING MACHINE (MOTOR)")):
    sx, sy = 10.2 + col * 5.6, 8.0 - row * 0.7
    if k == "kwh":
        ol_l(sx, sy + 0.32, sx, sy + 0.22)
        meter(sx, sy)
        ol_l(sx, sy - 0.22, sx, sy - 0.32)
    elif k == "ct":
        ol_l(sx, sy + 0.25, sx, sy - 0.25)
        ct(sx, sy)
    elif k == "mot":
        motor(sx, sy)
    else:
        ol_l(sx, sy + 0.3, sx, sy + 0.18)
        {"brk": brk, "fsw": fsw, "fuse": fuse}[k](sx, sy)
        ol_l(sx, sy - 0.18, sx, sy - 0.3)
    ol_t(sx + 0.45, sy + 0.1, s, "1/16", width=4.6)
# grounding
ol_t(0.2, 6.6, f"GROUNDING ELECTRODE SYSTEM AT THE MSB (250.50): CONCRETE-ENCASED ELECTRODE (250.52(A)(3)) AND METAL "
               f"UNDERGROUND WATER PIPE WITHIN 5 FT OF ENTRY (250.52(A)(1)). STRUCTURAL STEEL BONDED (250.104(C)). GEC "
               f"#{DES['gec']} CU (250.66) FROM THE MSB; THE FIRE ALARM SERVICE DISCONNECT HAS ITS OWN #{FA_GEC} CU GEC "
               "TO THE WATER PIPE ELECTRODE (NYC EC 760.33(A), 250.64(D)(2)). MAIN BONDING JUMPERS IN THE MSB "
               f"({MBJ_KCMIL} KCMIL CU) AND IN THE FIRE ALARM SERVICE DISCONNECT; NO NEUTRAL-TO-GROUND BOND DOWNSTREAM "
               "OF THE SERVICE (250.24(A)(5)). SEE E-701.", "1/16", width=8.0)
ol_t(0.2, 4.9, "TYPICAL: EVERY FEEDER CARRIES AN INSULATED COPPER EQUIPMENT GROUNDING CONDUCTOR SIZED PER 250.122, "
               "INCREASED IN PROPORTION WHERE PHASE CONDUCTORS ARE UPSIZED FOR VOLTAGE DROP (250.122(B)).", "1/16",
     width=8.0)

# ---- feeder schedule (12" = 1'-0"): 3/32" text, load amps beside the conductor ampacity (215.2(A)(1))
fs = dv("E-502.1 FEEDER SCHEDULE", 1, "FEEDER SCHEDULE")
COLS = [("FEEDER", 1.3), ("FROM", 2.0), ("LOAD kVA", 1.1), ("LOAD A", 1.0), ("OCPD A", 1.0), ("SETS", 0.7),
        ("CONDUCTORS PER SET", 1.9), ("AMPACITY A", 1.3), ("EGC", 0.8), ("CONDUIT", 1.1), ("LENGTH FT", 1.2),
        ("VD %", 0.8), ("CUM VD %", 1.2), ("ISC kA", 0.9)]
rows = [f for f in DES["feeders"]]
rh = 0.28
# Revit puts the top of a text note at its point (b5_views text() sets no vertical alignment). Text hung 0.07" below
# a row's top line puts the 3/32" capitals in the middle of the 0.28" row, clear of both lines.
TOP_GAP = 0.07
W = sum(w for _, w in COLS)
x = 0.0
T(fs, 0, (len(rows) + 2) * rh * IN + 0.12 * IN, "FEEDER SCHEDULE (CALC-01: COPPER THHN/THWN-2 AT 75 C, VOLTAGE DROP AT "
                                                  "DEMAND LOAD, CUM VD FROM THE SERVICE; SERVICE + FEEDER + BRANCH <= 5 %, "
                                                  "NYCECC C405.11)", "1/8")
top = (len(rows) + 1) * rh
L(fs, 0, top * IN, W * IN, top * IN, "med")
L(fs, 0, (top - rh) * IN, W * IN, (top - rh) * IN, "med")
for name, w in COLS:
    T(fs, (x + 0.06) * IN, (top - TOP_GAP) * IN, name, "3/32")
    x += w
for i, f in enumerate(rows):
    y = top - rh * (i + 2)
    vals = [f["name"], f["from_"].replace("Service (line side)", "SERVICE LINE SIDE"), f"{f['load_va'] / 1000:.1f}",
            f"{f['load_a']:.0f}", str(f["ocpd"]), str(f["sets"]),
            f"{(3 if f['phase'] == '3' else 2) + (1 if f.get('neutral', True) else 0)}#{f['size']}",
            str(nec.AMP75[f["size"]] * f["sets"]), f"#{f['egc']}", f"{f['conduit']}\"", str(f["length"]),
            f"{f['vd_pct']:.2f}", f"{f['vd_total_feeder']:.2f}", f"{f['isc_a'] / 1000:.1f}"]
    x = 0.0
    for (name, w), v in zip(COLS, vals):
        T(fs, (x + 0.06) * IN, (y + rh - TOP_GAP) * IN, v, "3/32")
        x += w
    L(fs, 0, y * IN, W * IN, y * IN, "thin")
x = 0.0
for name, w in COLS + [("", 0)]:
    L(fs, x * IN, (top - rh * (len(rows) + 1)) * IN, x * IN, top * IN, "thin")
    x += w
# notes under the table, one text note per line, none longer than the first, so the view gets no wider
for i, s in enumerate([
        f"ELEVATOR FEEDERS: LOAD A IS THE MOTOR FLA (88 A), NO NEUTRAL; CONDUCTORS AT 125 % (430.22), {DES['elev_fuse']} A "
        f"CLASS J TIME-DELAY FUSES (TABLE 430.52, 175 % FLA). EVP: 16 TWO-POLE EV CIRCUITS ON A-B/B-C/C-A "
        f"({'/'.join(str(n) for n in DES['evp']['pairs'])}); LOAD A = HEAVIEST LINE {DES['evp']['line_a']:.0f} A x 1.25 = "
        f"{DES['evp']['load_a']:.0f} A (625.42). AMPACITY: TABLE 310.16, 75 C, TIMES PARALLEL SETS.",
        "CONDUCTORS PER SET: THE PHASE CONDUCTORS PLUS THE NEUTRAL WHERE ONE IS RUN; THE EGC IS IN ITS OWN COLUMN. "
        "4# = 3 PHASES + N (3-PHASE 4-WIRE). 3# = 2 PHASES + N (120/208 V 1-PHASE 3-WIRE UNIT AND FACP FEEDERS), "
        "OR 3 PHASES, NO NEUTRAL (ELEVATORS).",
        f"CUM VD: FROM THE SERVICE. EVERY ROW, THE FACP TAP INCLUDED, STARTS WITH THE {DES['service_vd']:.2f} % DROP IN "
        "THE SERVICE CONDUCTORS (E-501). EACH ROW ADDS ITS OWN VD TO ITS SOURCE'S CUM VD BEFORE ROUNDING, AS CALC-01 "
        "DOES (FEEDERS, COLUMN Q).",
        f"LP-EM: THE ELI-1 OUTPUT FEEDER, AT THE INVERTER'S FULL {FEED['LP-EM']['load_va'] / 1000:.0f} kVA OUTPUT. ITS "
        "CUM VD AND ISC CARRY ON FROM THE ELI-1 INPUT FEEDER, AS WITH THE INVERTER IN BYPASS (THE WORST CASE)."]):
    T(fs, 0, (top - rh * (len(rows) + 1) - 0.3 - 0.25 * i) * IN, s, "3/32")

# ---- notification appliance circuits (NACs): the amber CO strobes (STA) of each room, its toilet rooms with it, on
# one NAC of their own that any CO detector of the room turns on (E-301 note 7; 1 RCNY 915-01(g)(2)), and the FDC
# waterflow bell on one (903.4.2): NACs 1 to 4 on the FACP, which has four, and the rest on the NAC power supply (NPS)
# beside it in lobby 106 (devices.py), every NAC Class B. Each NAC's alarm current is the sum of its appliances' listed
# maximum currents: a listed amber wall strobe at its candela setting, the UL maximum RMS current at 16 to 33 V on
# full-wave rectified input, the greater of DC and FWR (System Sensor L-Series wall strobes, AVDS871-03), and the
# 24 VDC bell at its FWR current (System Sensor SSM24-10). Checked against the ratings of a typical listed panel and
# power supply: FACP 2.5 A on any NAC and 2.7 A shared by its NACs and its annunciator bus (Fire-Lite ES-200X,
# DF-60957:D); NPS 3.0 A on any NAC and 4.0 A in all, its continuous rating (Fire-Lite FCPS-24FS6, DF-52301: 6.0 A
# short-term as a NAC expander). Voltage drop: the circuit length to its farthest appliance, NAC_ROUTE times the plan
# run |dx| + |dy| (a rectangular run, with room for its bends) plus the rise or fall plus NAC_DROPS (the drops at both
# ends), all of the NAC's current taken at that farthest appliance, #14 copper at nec.R_PVC (NEC chapter 9 table 9),
# from NAC_V0 at the source (24 V batteries at the end of their discharge, 85 % of 24 V): the far appliance keeps at
# least its lowest operating voltage (strobes 17 V, the bell 16 V).
# The CO sounder bases (SB): the addressable sounder base of each CO detector takes its 24 VDC from the NAC of the
# detector's room, which any CO alarm of the room turns on (E-301 note 7), as its listed installation instructions
# allow (NAC or constant 24 V power; System Sensor B200S-LF, I56-4151). The NAC supervises that power in standby, when
# the base draws nothing from it. Not the NPS's 500 mA auxiliary output (Fire-Lite FCPS-24FS6, DF-52301: "specific
# application power"): the eight bases at high volume, the setting for public mode, take 90 mA each at 24 V, 720 mA;
# and every FACP output circuit is a NAC. Each base adds its listed maximum alarm current at high volume over its
# operating range, BASE_MA (at 16 V; 90 mA at 24 V), to the NAC's current, and its distance counts for the NAC's
# farthest appliance. Its CO detector, on the SLC, gives each its room (devices.json room).
STROBE_MA = {15: 60, 30: 86, 75: 142, 95: 164, 110: 179, 135: 209, 185: 257}
BELL_MA = 53.5
BASE_MA, BASE_MA_24 = 140.0, 90.0
NAC_V0, NAC_VMIN = 20.4, {"STA": 17.0, "BELL": 16.0}
NAC_AWG, NAC_ROUTE, NAC_DROPS = "14", 1.2, 20.0
FACP_NAC_N, FACP_NAC_A, FACP_NAC_TOTAL = 4, 2.5, 2.7
FACP_WALL_HR = 2                    # the rating of the party wall the FACP is semi-flush in (checked after wall_behind)
NPS_NAC_N, NPS_NAC_A, NPS_NAC_TOTAL = 4, 3.0, 4.0
_PL_FA = [e for e in PLACE["elements"] if e["cat"] == "fa"]
_SRC = {k: next(e for e in _PL_FA if e["type"] == k) for k in ("FACP", "NPS")}


def _z(e):
    return D.LEVEL_ELEV[e["level"]] + e["off"]


def nac_table():
    """The NACs: [dict(n, source, kind, room, rooms, level, n_dev, n_base, ma, run_ft, vd, v_far, v_min)] in NAC
    order: the STA groups by room (place.json params room, the toilet rooms by their door marks, params encl), each with
    the CO sounder bases of its room (n_base), then the bell; the FACP's NACs first (its last one the bell's), the
    NPS's after."""
    groups, bases = {}, {}
    for e in _PL_FA:
        if e["type"] == "STA":
            room = e["params"].get("room") or FA[int(e["key"].split(":")[1])].get("room")
            groups.setdefault(room, []).append(e)
        elif e["type"] == "CO":
            bases.setdefault(FA[int(e["key"].split(":")[1])].get("room"), []).append(e)
    bell = [e for e in _PL_FA if e["type"] == "BELL"]
    order = [("STA", r, groups[r]) for r in sorted(groups)]
    n_facp = FACP_NAC_N - (1 if bell else 0)
    spec = [(k, r, es, "FACP") for k, r, es in order[:n_facp]] + ([("BELL", "FDC", bell, "FACP")] if bell else []) + \
        [(k, r, es, "NPS") for k, r, es in order[n_facp:]]
    out = []
    for i, (kind, room, es, src) in enumerate(spec):
        sx = _SRC[src]
        sb = bases.get(room, []) if kind == "STA" else []
        ma = (sum(STROBE_MA[e["params"]["cd"]] for e in es) + BASE_MA * len(sb) if kind == "STA" else
              BELL_MA * len(es))
        run = max(NAC_ROUTE * (abs(e["x"] - sx["x"]) + abs(e["y"] - sx["y"])) + abs(_z(e) - _z(sx)) + NAC_DROPS
                  for e in es + sb)
        vd = 2 * run * nec.R_PVC[NAC_AWG] / 1000.0 * ma / 1000.0
        encl = sorted({e["params"]["encl"] for e in es if e["params"].get("encl")})
        assert len({e["level"] for e in es}) == 1, f"NAC {i + 1}: its appliances are on more than one level"
        out.append(dict(n=i + 1, source=src, kind=kind, room=room, rooms=([room] if kind == "STA" else []) + encl,
                        level=es[0]["level"], n_dev=len(es), n_base=len(sb), ma=round(ma, 1), run_ft=round(run),
                        vd=round(vd, 2), v_far=round(NAC_V0 - vd, 2), v_min=NAC_VMIN[kind]))
    assert sum(len(v) for v in bases.values()) == sum(c["n_base"] for c in out), \
        "a CO sounder base whose room has no NAC: " + ", ".join(sorted(str(r) for r in bases if r not in groups))
    return out


NACS = nac_table()
for _src, _n, _a, _tot in (("FACP", FACP_NAC_N, FACP_NAC_A, FACP_NAC_TOTAL), ("NPS", NPS_NAC_N, NPS_NAC_A, NPS_NAC_TOTAL)):
    _mine = [c for c in NACS if c["source"] == _src]
    assert len(_mine) <= _n, f"{_src}: {len(_mine)} NACs, over its {_n}"
    assert all(c["ma"] / 1000.0 <= _a for c in _mine), f"{_src}: a NAC over its {_a} A"
    assert sum(c["ma"] for c in _mine) / 1000.0 <= _tot, f"{_src}: its NACs over its {_tot} A"
assert all(c["v_far"] >= c["v_min"] for c in NACS), "a NAC's farthest appliance under its lowest operating voltage"
assert sum(c["n_dev"] for c in NACS) == sum(1 for f in FA if f["kind"] in ("STA", "BELL")), \
    "the NACs do not carry every STA and the bell"
NAC_LOAD = {src: round(sum(c["ma"] for c in NACS if c["source"] == src) / 1000.0, 2) for src in ("FACP", "NPS")}
N_BASE = sum(c["n_base"] for c in NACS)


# Synchronization (NFPA 720 6.5.5.4.2: visible appliances in the same room or adjacent space within the field of view
# flash in synchronization): the FACP synchronizes the strobes across its NACs, and the NPS, the sync generator of its
# own NACs (FCPS-24FS6, DF-52301), across its own; the two are not synchronized with each other. That holds only while
# no door joins a room of an NPS NAC with a room of an FACP NAC (E-301 note 8 says so): every door of the linked model
# on the levels of the NACs, with the rooms SIDE_FT either side of it (lighting.door_frame), is checked.
SIDE_FT = 2.5


def nac_door_joins():
    """[(door mark, level, rooms)] of the doors with a room of an FACP NAC on one side and a room of an NPS NAC on the
    other (NACS)."""
    import lighting as LG
    src = {c["room"]: c["source"] for c in NACS if c["kind"] == "STA"}
    on = {c["level"] for c in NACS if c["kind"] == "STA"}
    out = []
    for d in LG.ARCH["doors"]:
        if not d.get("bbox") or d.get("level") not in LG.LEVEL_ELEV or LG.door_xy(d) is None or \
                not any(d["level"] == lv or (d["level"].startswith("L1") and lv.startswith("L1")) for lv in on):
            continue
        f = LG.door_frame(d)
        (wx, wy), (nx, ny) = f["W"], f["n"]
        nums = [n for n in LG.rooms_at(d["level"]) if n in src]
        sides = [{n for n in nums if LG.in_rooms(wx + g * SIDE_FT * nx, wy + g * SIDE_FT * ny, [n])} for g in (1, -1)]
        if len({src[n] for side in sides for n in side}) > 1 and sides[0] != sides[1]:
            out.append((LG.door_mark(d), d["level"], sorted(sides[0] | sides[1])))
    return out


NAC_DOOR_JOINS = nac_door_joins()
assert not NAC_DOOR_JOINS, f"doors join rooms of FACP and NPS NACs (E-301 note 8 says none do): {NAC_DOOR_JOINS}"


def nac_rooms(c):
    return "FDC BELL" if c["kind"] == "BELL" else join(c["rooms"]).upper()


# ---- fire alarm riser: a schematic, labeled NOT TO SCALE (view scale 1, coordinates in sheet inches / 12). One row
# for each level with devices, the lowest at the bottom. On the left of each row, the devices on the addressable
# signaling line circuit (SLC), each kind a bubble stemmed to the row's SLC line, which runs to the SLC riser (thick).
# The head end on the row of its level (lobby 106): the FACP box on the SLC riser, with its dual-path communicator to
# the central station above it, and the NPS box, on the SLC as well (the control modules that turn on its NACs). The
# NACs are dashed, each from its source box to its appliances' bubble at the right of their level's row, marked with
# its class, rooms and alarm current (NACS, E-301 note 8). The smoke/CO alarms of the dwelling units (SCO) are counted
# on their rows, not tied to the SLC: they are on the unit circuits.
fr = dv("E-301.2 FIRE ALARM RISER", 1, "FIRE ALARM RISER DIAGRAM", scale_name=NTS)
LEVELS = ["Parking", "L1 - Block 35", "L1 - Block 37", "L1 - Block 43", "M1", "L2", "L3", "L4", "L5", "R2",
          "Green Roof Hardscape"]
cnt = {lv: Counter(f["kind"] for f in FA if f["level"] == lv) for lv in LEVELS}
ROWS = [lv for lv in LEVELS if cnt[lv]]
SLC_KINDS = ("SD", "HD", "CO", "DD", "WF", "TS", "MM", "RM", "ANN", "SCO")
HEAD_KINDS = ("FACP", "NPS")
NAC_KINDS = ("STA", "BELL")
RISER_KINDS = SLC_KINDS + HEAD_KINDS + NAC_KINDS
assert sum(cnt[lv][k] for lv in LEVELS for k in RISER_KINDS) == len(FA), \
    "the riser counts every fire alarm device on its level: a kind or level is missing from RISER_KINDS or LEVELS"
HEAD_LVL = _SRC["FACP"]["level"]
# the head end is one FACP and one NPS, both on the row of their level (lobby 106), drawn as its boxes
assert _SRC["NPS"]["level"] == HEAD_LVL and HEAD_LVL in ROWS and \
    [cnt[lv][k] for lv in LEVELS for k in HEAD_KINDS if cnt[lv][k]] == [1, 1] == [cnt[HEAD_LVL][k] for k in HEAD_KINDS]
NAC_ROWS = {lv: [c for c in NACS if c["level"] == lv] for lv in ROWS}
# every STA and bell of a level is on a NAC bubble of its row (the per-level count, NAC devices included)
assert all(sum(c["n_dev"] for c in NAC_ROWS[lv]) == cnt[lv]["STA"] + cnt[lv]["BELL"] for lv in ROWS), \
    "the NAC bubbles of a row do not count the STAs and the bell of its level"
ROW_H = {lv: 1.3 if NAC_ROWS[lv] or lv == HEAD_LVL else 0.85 for lv in ROWS}
Y0, _y = {}, 0.0
for lv in ROWS:
    Y0[lv], _y = _y, _y + ROW_H[lv]
R_TOP = _y
X_SLC = 8.1                         # the SLC riser
X_END = 17.2                        # the right end of the floor lines
X_NAC = 13.8                        # the NAC bubbles
NAC_DY = 0.4                        # the NAC bubbles of a row apart, 0.06 in between (0.34 in across)
FACP_BOX = (8.5, 10.9)
NPS_BOX = (11.6, 13.2)
yh = Y0[HEAD_LVL]
BOX_Y = (yh + 0.55, yh + 1.1)
for lv in ROWS:
    y = Y0[lv]
    L(fr, 0, y * IN, X_END * IN, y * IN, "thin")
    # the level and the sheet of its fire alarm plan; sits on its floor line, baseline about 0.1 in above
    T(fr, 0.05 * IN, (y + 0.22) * IN, lv.upper() + (f" ({FA_SHEET[lv]})" if lv in FA_SHEET else ""), "3/32")
    x = 2.4
    for k in SLC_KINDS:
        n = cnt[lv].get(k, 0)
        if not n:
            continue
        C(fr, x * IN, (y + 0.45) * IN, 0.17 * IN)
        # the unit smoke/CO alarms are on the unit circuits, not on the FACP (riser note): counted, not tied to the SLC
        dev_lab = f"{n} {k}" + (" (UNIT CIRCUITS, NOT ON FACP)" if k == "SCO" else "")
        T(fr, (x + 0.25) * IN, (y + 0.4) * IN, dev_lab, "1/16")
        if k != "SCO":
            L(fr, x * IN, (y + 0.28) * IN, x * IN, (y + 0.12) * IN, "thin")
        # 1/16 in capitals are under 0.06 in wide: a long label pushes on; all stay left of the SLC riser
        assert x + 0.25 + 0.06 * len(dev_lab) < X_SLC - 0.1, f"riser row {lv}: its SLC devices reach the SLC riser"
        x += max(1.05, 0.55 + 0.06 * len(dev_lab))
    L(fr, 2.2 * IN, (y + 0.12) * IN, X_SLC * IN, (y + 0.12) * IN, "med")
# the SLC riser past the FACP box, the FACP and NPS boxes and the SLC to each
L(fr, X_SLC * IN, (Y0[ROWS[0]] + 0.12) * IN, X_SLC * IN, (Y0[ROWS[-1]] + 0.12) * IN, "thick")
L(fr, X_SLC * IN, (BOX_Y[0] + 0.3) * IN, FACP_BOX[0] * IN, (BOX_Y[0] + 0.3) * IN, "med")
R(fr, FACP_BOX[0] * IN, BOX_Y[0] * IN, FACP_BOX[1] * IN, BOX_Y[1] * IN, "med")
T(fr, (FACP_BOX[0] + 0.1) * IN, (BOX_Y[1] - 0.08) * IN, "FACP, LOBBY 106", "3/32")
T(fr, (FACP_BOX[0] + 0.1) * IN, (BOX_Y[1] - 0.3) * IN, f"{FACP_NAC_N} NACS, CLASS B", "1/16")
R(fr, NPS_BOX[0] * IN, BOX_Y[0] * IN, NPS_BOX[1] * IN, BOX_Y[1] * IN, "med")
T(fr, (NPS_BOX[0] + 0.1) * IN, (BOX_Y[1] - 0.08) * IN, "NPS, LOBBY 106", "3/32")
T(fr, (NPS_BOX[0] + 0.1) * IN, (BOX_Y[1] - 0.3) * IN, "NAC POWER SUPPLY", "1/16")
L(fr, FACP_BOX[1] * IN, (BOX_Y[0] + 0.3) * IN, NPS_BOX[0] * IN, (BOX_Y[0] + 0.3) * IN, "med")
T(fr, (FACP_BOX[1] + 0.06) * IN, (BOX_Y[0] + 0.45) * IN, "SLC", "1/16")
# the dual-path communicator to the central station: up from the FACP box, past the rows of NACs, then right
_up = next(lv for lv in ROWS[ROWS.index(HEAD_LVL) + 1:] if not NAC_ROWS[lv])
_cy = Y0[_up] + ROW_H[_up] / 2
_cx = FACP_BOX[0] + 0.4
L(fr, _cx * IN, BOX_Y[1] * IN, _cx * IN, _cy * IN, "thin")
L(fr, _cx * IN, _cy * IN, (_cx + 0.4) * IN, _cy * IN, "thin")
T(fr, (_cx + 0.5) * IN, (_cy + 0.08) * IN, "DUAL-PATH COMMUNICATOR (IP AND CELLULAR) TO THE CENTRAL SUPERVISING STATION "
  "(BC 907.6.5; NFPA 72 26.6.3.3, 26.6.4.1.4 AS BC APPENDIX Q MODIFIES THEM)", "1/16", width=(X_END - _cx - 0.6) * IN)
# the NACs: each leaves its source box (down from its bottom to a lower row, up from its top to a higher one) at its own
# x, turns at its own height in the row of its appliances and runs right to their bubble, so no two cross
_trunk = {}
for src, box in (("FACP", FACP_BOX), ("NPS", NPS_BOX)):
    mine = [c for c in NACS if c["source"] == src]
    xs = iter([box[0] + 0.5 + 0.4 * i for i in range(len(mine))])
    for grp in ([c for c in mine if Y0[c["level"]] < yh], [c for c in mine if c["level"] == HEAD_LVL],
                [c for c in mine if Y0[c["level"]] > yh]):
        for c in grp:
            _trunk[c["n"]] = next(xs)
    assert max([_trunk[c["n"]] for c in mine] or [box[0]]) <= box[1] - 0.2, f"riser: the NACs of {src} leave past its box"
for lv in ROWS:
    mine = NAC_ROWS[lv]
    if not mine:
        continue
    y = Y0[lv]
    if y > yh:
        # above the boxes: the trunk farthest right turns lowest
        mine = sorted(mine, key=lambda c: -_trunk[c["n"]])
        ys = [y + 0.25 + NAC_DY * i for i in range(len(mine))]
    elif y < yh:
        # below the boxes: the trunk farthest right turns highest
        mine = sorted(mine, key=lambda c: -_trunk[c["n"]])
        ys = [y + ROW_H[lv] - 0.4 - NAC_DY * i for i in range(len(mine))]
    else:
        # the boxes' own row: under the boxes
        mine = sorted(mine, key=lambda c: -_trunk[c["n"]])
        ys = [BOX_Y[0] - 0.3 - NAC_DY * i for i in range(len(mine))]
    assert all(y + 0.18 <= yy <= y + ROW_H[lv] - 0.18 for yy in ys), f"riser row {lv}: its NACs do not fit"
    for c, yy in zip(mine, ys):
        tx = _trunk[c["n"]]
        y_box = BOX_Y[1] if yy > BOX_Y[1] else BOX_Y[0]
        L(fr, tx * IN, y_box * IN, tx * IN, yy * IN, "dash")
        L(fr, tx * IN, yy * IN, (X_NAC - 0.17) * IN, yy * IN, "dash")
        C(fr, X_NAC * IN, yy * IN, 0.17 * IN)
        # the rooms in a comma list, to keep the label short with the sounder bases (SB) in it
        nac_lab = (f"{c['n_dev']} {c['kind']}" + (f", {c['n_base']} SB" if c["n_base"] else "")
                   + f": NAC {c['n']}, CLASS B, "
                   + (", ".join(c["rooms"]).upper() if c["kind"] == "STA" else nac_rooms(c))
                   + f", {c['ma'] / 1000:.2f} A")
        T(fr, (X_NAC + 0.25) * IN, (yy + 0.05) * IN, nac_lab, "1/16")
        assert X_NAC + 0.25 + 0.06 * len(nac_lab) <= X_END, f"riser: the label of NAC {c['n']} runs past the floor lines"
T(fr, 0, (R_TOP + 0.3) * IN, "ADDRESSABLE SIGNALING LINE CIRCUIT (SLC, SOLID: CLASS B, PATHWAY SURVIVABILITY LEVEL 0) "
                             "FROM THE FACP IN RESIDENTIAL LOBBY 106. NOTIFICATION APPLIANCE CIRCUITS (NAC, DASHED: "
                             "CLASS B, #14 CU, PATHWAY SURVIVABILITY LEVEL 0) FROM THE FACP AND THE NAC POWER SUPPLY "
                             "(NPS) BESIDE IT, EACH WITH ITS APPLIANCES' ALARM CURRENT (E-301 NOTE 8). LEVEL 0 (NFPA 72 "
                             "12.4.1): THE SYSTEM HAS NO VOICE EVACUATION, RELOCATION OR PARTIAL EVACUATION, FOR WHICH "
                             "NFPA 72 CALLS FOR A HIGHER LEVEL. WIRING METHODS PER NYC EC 760.130: IN RMC, IMC OR EMT "
                             "IN THE HOISTWAYS (760.130(B)(3)). SB = CO SOUNDER BASE, ITS 24 VDC FROM THE NAC "
                             "OF ITS ROOM (E-301 NOTE 8). "
                             "RM = ADDRESSABLE CONTROL RELAY: ELEVATOR RECALL (E-301 NOTE 3) AND THE FAN SHUTDOWN OF "
                             "THE ERV AND MAKE-UP AIR UNIT "
                             + next(k[0] for k in D.KITCHEN_OTHER if k[1].startswith("Make-up air")) + " (E-304). SEQUENCE OF OPERATION: E-304 MATRIX. SCO = 120 V PHOTOELECTRIC "
                             "COMBINATION SMOKE/CO ALARMS LISTED TO UL 217 (8TH EDITION OR LATER) AND UL 2034 "
                             "(BC 907.2.11.6, 915.5.3) ON UNIT CIRCUITS, INTERCONNECTED WITHIN EACH UNIT, NOT ON "
                             "THE FACP (907.2.11, 915). CO = CO "
                             "DETECTOR WITH SOUNDER BASE ON THE FACP IN THE A-2 AND M SPACES OVER THE GARAGE, STA = "
                             "AMBER CO VISUAL APPLIANCE (STROBE): ONE WITHIN 10 FT OF EACH CO DETECTOR AND MORE "
                             "WHERE ITS ROOM NEEDS THEM" + (", ITS TOILET ROOMS INCLUDED" if STA_ENCL else "")
                             + ", THE STAS OF EACH ROOM ON ONE NAC (BC 915.1.2, 1 RCNY 915-01; NFPA 720 6.5; "
                             "E-301 NOTE 7).",
  "1/16", width=X_END * IN)
RISER_NOTE = fr["texts"][-1]       # the riser's note: the E-301 notes add the monitor module (MM) to it (HOOD_FA_N)

def recall_levels():
    """{elevator: (designated level, alternate level)} (devices.json): the designated level is the level of its lobby
    detector tagged designated, its street level (devices.py DESIGNATED); the alternate level is its next landing up
    (the levels of its landing detectors, by elevation), so a recall detector below the designated landing, the pit's,
    sends the car up, away from it (ASME A17.1 2.27.3.2.3(c) as BC Appendix K modifies it). Both as the fire
    department approves."""
    out = {}
    for f in FA:
        if not f.get("designated"):
            continue
        n = f["elev"]
        up = sorted({g["level"] for g in FA if g.get("elev") == n and (g.get("outdoors") or "elevator lobby" in g["note"])
                     and D.LEVEL_ELEV[g["level"]] > D.LEVEL_ELEV[f["level"]]}, key=D.LEVEL_ELEV.get)
        assert n not in out and up, f"elevator {n}: not one designated level with a landing above it"
        out[n] = (f["level"], up[0])
    return out


RECALL_LVL = recall_levels()
assert sorted(RECALL_LVL) == sorted({f["elev"] for f in FA if f["kind"] == "RM" and f.get("elev")}), \
    "an elevator with recall relays and no designated level"


# ---- fire alarm sequence of operation matrix (NYC BC 907.1.1 item 11: the sequence of operation in a matrix format):
# a table, labeled NOT TO SCALE (view scale 1, coordinates in sheet inches / 12), on E-304 under its notes (LAYOUT).
# One row for each group of inputs that act alike, from devices.json, with the number of devices in it: for each
# elevator, its recall detectors by what they recall it to (the lobby detectors of the levels other than its designated
# level, the lobby detector at that level, a landing open to the outdoors, its machine room, its hoistway pit); the
# other smoke detectors; the one at the FACP; the waterflow and tamper switches; the duct detectors; the CO detectors of
# each room, which turn on that room's NAC; the hood system's monitor module; the NPS trouble input and the system's
# own faults. One column for each output: the signals of the FACP (each shown at the FACP and the annunciator and sent
# to the central station), the three recall relays of each elevator, the ERV shutdown relay, the amber strobes of each
# room NAC, the CO sounder bases, the FDC bell. X where the input operates the output. Every initiating device of
# devices.json is in one row (asserted). Recall to the designated level (2.27.3.2.3 (a), (b)) or the alternate level
# (2.27.3.2.3(c), 2.27.3.2.4) as devices.py tags the detectors (elev, designated, pit).
MX = dv("E-304.3 FIRE ALARM SEQUENCE OF OPERATION MATRIX", 1, "FIRE ALARM SEQUENCE OF OPERATION MATRIX",
        scale_name=NTS)
MX_IN = ("SD", "HD", "CO", "DD", "WF", "TS", "MM")
ELEV_N = sorted({f["elev"] for f in FA if f.get("elev")})
STA_NAC = [c for c in NACS if c["kind"] == "STA"]
BELL_NAC = [c for c in NACS if c["kind"] == "BELL"]
MX_COLS = ([("SIGNAL", [("ALM", "alm"), ("CO", "co"), ("SUP", "sup"), ("TBL", "tbl")])]
           + [(f"ELEVATOR {n}", [("PRI", f"pri{n}"), ("ALT", f"alt{n}"), ("VIS", f"vis{n}")]) for n in ELEV_N]
           + [("ERV", [("OFF", "erv")]), ("STROBES, NAC", [(str(c["n"]), f"nac{c['n']}") for c in STA_NAC]),
              ("CO", [("SB", "sb")])] + ([("FDC", [("BELL", "bell")])] if BELL_NAC else []))
_mr_room = {f["elev"]: f["room"] for f in FA if f["kind"] == "RM" and f.get("elev")}


def mx_rows():
    """[(label, devices or None, output keys)] of the matrix, and the devices of devices.json it covers."""
    rows, used = [], []

    def add(label, devs, outs, count=True):
        if count and not devs:
            return
        rows.append((label, devs if count else None, set(outs)))
        used.extend(id(f) for f in devs)
    for n in ELEV_N:
        mine = [f for f in FA if f.get("elev") == n]
        lobby = [f for f in mine if f["kind"] == "SD" and "elevator lobby" in f["note"]]
        add(f"SD, ELEVATOR {n} LOBBIES, OTHER LEVELS", [f for f in lobby if not f.get("designated")], ["alm", f"pri{n}"])
        add(f"SD, ELEVATOR {n} LOBBY, DESIGNATED LEVEL", [f for f in lobby if f.get("designated")], ["alm", f"alt{n}"])
        for room in sorted({f["outdoors"] for f in mine if f.get("outdoors")}):
            add(f"HD, ELEVATOR {n} LANDING OPEN TO {room}",
                [f for f in mine if f.get("outdoors") == room], ["alm", f"pri{n}"])
        mr = [f for f in mine if f["kind"] == "SD" and "machine room" in f["note"]]
        # a machine room at the designated level would recall to the alternate level (2.27.3.2.4)
        assert all(f["level"] != RECALL_LVL[n][0] for f in mr), f"elevator {n}: its machine room at its designated level"
        add(f"SD, ELEVATOR {n} MACHINE ROOM {_mr_room.get(n, '')}".rstrip(), mr, ["alm", f"pri{n}", f"vis{n}"])
        add(f"HD, ELEVATOR {n} HOISTWAY PIT", [f for f in mine if f.get("pit")], ["alm", f"alt{n}", f"vis{n}"])
    other = [f for f in FA if f["kind"] == "SD" and not f.get("elev") and "907.4.1" not in f["note"]]
    assert all("electrical" in f["note"] or "utility" in f["note"] for f in other), \
        "a smoke detector the matrix row 'electrical and utility rooms' does not name"
    add("SD, ELECTRICAL AND UTILITY ROOMS", other, ["alm"])
    add("SD AT THE FACP AND NPS (907.4.1)", [f for f in FA if f["kind"] == "SD" and "907.4.1" in f["note"]], ["alm"])
    add("WF, SPRINKLER WATERFLOW", [f for f in FA if f["kind"] == "WF"],
        ["alm"] + [f"pri{n}" for n in ELEV_N] + (["bell"] if BELL_NAC else []))
    add("TS, SPRINKLER VALVE TAMPER", [f for f in FA if f["kind"] == "TS"], ["sup"])
    add("DD, ERV RETURN AND SUPPLY AIR", [f for f in FA if f["kind"] == "DD" and "ERV" in f["note"]], ["alm", "erv"])
    # a duct detector of another air unit (its note: "..., <unit> > 2,000 cfm (...)", the unit after the last comma):
    # its alarm signal and the shutdown of its unit (MC 606.4), a column of its own
    for f in (f for f in FA if f["kind"] == "DD" and "ERV" not in f["note"]):
        unit = re.split(r"\s*[>(]", f["note"].rsplit(", ", 1)[-1])[0].upper()
        add(f"DD, {unit}", [f], ["alm", f"off {unit}"])
    for c in STA_NAC:
        add(f"CO, {sheet_case(D.ROOMS[c['room']]['name'])} {c['room']}",
            [f for f in FA if f["kind"] == "CO" and f.get("room") == c["room"]], ["co", f"nac{c['n']}", "sb"])
    add("MM, KITCHEN HOOD SYSTEM DISCHARGE", [f for f in FA if f["kind"] == "MM"], ["alm"])
    add("NPS TROUBLE (ITS MONITOR MODULE)", [], ["tbl"], count=False)
    # short, as the longest label sets the width of the label column: the matrix fits the E-304 notes column with
    # room for the column of another air unit's shutdown
    add("WIRING FAULT; AC OR BATTERY LOSS", [], ["tbl"], count=False)
    return rows, used


MX_ROWS, _mx_used = mx_rows()
# the shutdown of each other air unit with a duct detector (mx_rows), after the ERV's
_i = next(i for i, (g, _) in enumerate(MX_COLS) if g == "ERV") + 1
MX_COLS[_i:_i] = [(k[4:].split()[-1], [("OFF", k)]) for k in sorted({o for r in MX_ROWS for o in r[2]
                                                                     if o.startswith("off ")})]
assert sorted(_mx_used) == sorted(id(f) for f in FA if f["kind"] in MX_IN) and len(set(_mx_used)) == len(_mx_used), \
    "the sequence of operation matrix does not take every initiating device of devices.json exactly once"
_keys = [k for _, cols in MX_COLS for _, k in cols]
assert all(r[2] <= set(_keys) for r in MX_ROWS), "a matrix row operates an output with no column"
from annotate import text_w as _tw  # noqa: E402  Arial widths, to size the label column
MX_PT = 0.0625 / 0.716 * 72        # 1/16 in capitals: the em in points (Arial capitals are 0.716 em)
MX_CW, MX_RH, MX_HH = 0.27, 0.2, 0.25          # column width, row height, header row height (in)
MX_LW = round(max(_tw(r[0], MX_PT) for r in MX_ROWS) / 72 + 0.25, 2)   # 0.06 in before the text, 0.19 after
MX_NW = 0.35                                    # the device count column
MX_X0 = MX_LW + MX_NW                           # the first output column
MX_W = round(MX_X0 + MX_CW * len(_keys), 2)
for _lab, _w in [(g, MX_CW * len(c)) for g, c in MX_COLS] + [(t, MX_CW) for _, c in MX_COLS for t, _ in c]:
    assert _tw(_lab, MX_PT) / 72 <= _w - 0.04, f"matrix header {_lab!r} wider than its columns"
_yb = -2 * MX_HH - MX_RH * len(MX_ROWS)          # the bottom of the table
R(MX, 0, 0, MX_W * IN, _yb * IN, "med")
L(MX, MX_LW * IN, 0, MX_LW * IN, _yb * IN, "thin")
L(MX, 0, -2 * MX_HH * IN, MX_W * IN, -2 * MX_HH * IN, "med")
T(MX, 0.06 * IN, -0.06 * IN, "INPUT (DEVICES)", "1/16")
T(MX, (MX_LW + MX_NW / 2) * IN, (-MX_HH - 0.06) * IN, "NO.", "1/16", "C")
_x = MX_X0
for _g, _cols in MX_COLS:
    L(MX, _x * IN, 0, _x * IN, _yb * IN, "med")
    T(MX, (_x + MX_CW * len(_cols) / 2) * IN, -0.06 * IN, _g, "1/16", "C")
    L(MX, _x * IN, -MX_HH * IN, (_x + MX_CW * len(_cols)) * IN, -MX_HH * IN, "thin")
    for _i, (_t, _k) in enumerate(_cols):
        if _i:
            L(MX, (_x + MX_CW * _i) * IN, -MX_HH * IN, (_x + MX_CW * _i) * IN, _yb * IN, "thin")
        T(MX, (_x + MX_CW * (_i + 0.5)) * IN, (-MX_HH - 0.06) * IN, _t, "1/16", "C")
    _x += MX_CW * len(_cols)
for _j, (_lab, _devs, _outs) in enumerate(MX_ROWS):
    _y = -2 * MX_HH - MX_RH * _j
    if _j:
        L(MX, 0, _y * IN, MX_W * IN, _y * IN, "thin")
    T(MX, 0.06 * IN, (_y - 0.04) * IN, _lab, "1/16")
    T(MX, (MX_LW + MX_NW / 2) * IN, (_y - 0.04) * IN, str(len(_devs)) if _devs is not None else "-", "1/16", "C")
    for _i, _k in enumerate(_keys):
        if _k in _outs:
            T(MX, (MX_X0 + MX_CW * (_i + 0.5)) * IN, (_y - 0.04) * IN, "X", "1/16", "C")
MX_KEY = ("ALM, CO, SUP, TBL: FIRE ALARM, CO ALARM, SUPERVISORY AND TROUBLE SIGNALS, EACH SHOWN AT THE FACP AND THE "
          "ANNUNCIATOR AND SENT TO THE CENTRAL STATION; WIRING FAULT = AN OPEN, SHORT OR GROUND FAULT ON A CIRCUIT. "
          "ELEVATOR 1 AND 2, THROUGH THE CONTROL RELAYS (RM) AT THE "
          "ELEVATOR'S CONTROLLER: PRI = PRIMARY RECALL TO THE DESIGNATED LEVEL, ITS STREET LEVEL; ALT = RECALL TO THE "
          "ALTERNATE LEVEL, ITS NEXT LANDING UP; VIS = MACHINE ROOM/HOISTWAY VISUAL SIGNAL IN THE CAR; THE FIRST "
          "DETECTOR TO OPERATE SETS THE RECALL LEVEL (ASME A17.1 2.27.3.2.5; E-301 NOTE 3). ERV OFF = CORRIDOR "
          "MAKE-UP AIR ERV SHUTDOWN THROUGH "
          "ITS RELAY, RESTART BY HAND ONLY (MC 606.4, 606.4.3)"
          + "".join(f"; {g} OFF = KITCHEN MAKE-UP AIR UNIT {g} SHUTDOWN THROUGH ITS RELAY, THE SAME WAY (E-202 "
                    "KITCHEN HOOD NOTE)" for g, _ in MX_COLS if re.fullmatch(r"K\d+", g))
          + ". STROBES, NAC N = THE AMBER CO STROBES OF NAC N; SB = "
          "THE SOUNDER BASES OF THE ROOM'S CO DETECTORS, CO ALARM SIGNAL (E-301 NOTES 7, 8)"
          + (f"; BELL = THE FDC WATERFLOW BELL, NAC {BELL_NAC[0]['n']}" if BELL_NAC else "")
          + ". THE DWELLING UNIT SMOKE/CO ALARMS (SCO) ARE NOT ON THE FACP.")
T(MX, 0, (_yb - 0.12) * IN, MX_KEY, "1/16", width=MX_W * IN)
# the extent of the matrix in sheet inches: the table and its key (1/16 in text, lines about 0.1 in apart)
MX_KEY_LINES = math.ceil(_tw(MX_KEY, MX_PT) / 72 / (MX_W - 0.1)) + 1
MX_H = round(-_yb + 0.12 + 0.1 * MX_KEY_LINES, 2)

# ---- grounding riser: a schematic, labeled NOT TO SCALE (view scale 1, coordinates in sheet inches / 12).
# Its notes are numbered R1-R6 under a RISER NOTES heading and keyed on the riser, apart from the sheet's GROUNDING NOTES.
gr = dv("E-701.1 GROUNDING AND BONDING RISER", 1, "GROUNDING AND BONDING RISER", scale_name=NTS)
R(gr, 0, 4.0 * IN, 3.0 * IN, 5.0 * IN, "med")
T(gr, 0.2 * IN, 4.4 * IN, f"MSB NEUTRAL BAR + MBJ {MBJ_KCMIL} KCMIL\n(NOTES R1, R3)", "1/16")
L(gr, 1.5 * IN, 4.0 * IN, 1.5 * IN, 2.0 * IN, "thick")
L(gr, 0.3 * IN, 2.0 * IN, 6.9 * IN, 2.0 * IN, "thick")
for i, (xx, s) in enumerate(((0.6, "CONCRETE-ENCASED\nELECTRODE (FOOTING\nREBAR, 20 FT), #4 CU\n(250.66(B))"),
                             (3.4, f"STRUCTURAL STEEL,\nBONDED (250.104(C)),\nNOT AN ELECTRODE ON\nFOOTINGS, #{DES['gec']} CU\n"
                                   "(NOTE R2)"),
                             (6.2, f"METAL UNDERGROUND WATER\nPIPE, WITHIN 5 FT OF ENTRY\n(250.52(A)(1), 250.68(C)(1)),\n"
                                   f"#{DES['gec']} CU FROM THE MSB\n(NOTE R2)"))):
    L(gr, (xx + 0.5) * IN, 2.0 * IN, (xx + 0.5) * IN, 1.2 * IN, "med")
    T(gr, xx * IN, 1.0 * IN, s, "1/16", width=2.6 * IN)
T(gr, 1.65 * IN, 3.7 * IN, f"GEC #{DES['gec']} CU, CONTINUOUS OR\nIRREVERSIBLE SPLICES (250.64(C))", "1/16", width=2.6 * IN)
# fire alarm service switch: its own GEC to the electrode system at the water pipe, not to the MSB GEC
# (NYC EC 760.33(A); individual GEC, 250.64(D)(2))
L(gr, 6.4 * IN, 1.2 * IN, 8.6 * IN, 1.2 * IN, "thick")
R(gr, 6.6 * IN, 4.0 * IN, 9.6 * IN, 5.0 * IN, "med")
T(gr, 6.75 * IN, 4.75 * IN, "FIRE ALARM SERVICE SWITCH:\nNEUTRAL BAR + MBJ (250.24(B), (C))\n(NOTE R6)", "1/16",
  width=2.8 * IN)
L(gr, 8.3 * IN, 4.0 * IN, 8.3 * IN, 1.2 * IN, "med")
T(gr, 6.3 * IN, 3.7 * IN, f"#{FA_GEC} CU FA GEC IN\nRACEWAY (NYC EC\n760.33(A), 250.64(D)(2))", "1/16", width=1.9 * IN)
for i, (s) in enumerate(("HDP, MC-R, MC-C: EGC IN EACH FEEDER; NO NEUTRAL-GROUND BOND DOWNSTREAM OF THE SERVICE (250.24(A)(5))",
                         "BOND METAL WATER PIPING, SPRINKLER PIPING AND EXPOSED STRUCTURAL STEEL (250.104(A), (C))",
                         "BOND TELECOM / CATV ENTRANCE TO THE INTERSYSTEM BONDING TERMINATION AT THE SERVICE (250.94)",
                         "EV CHARGING AND PV: EGC WITH EACH CIRCUIT; PV ARRAY EGC PER 690.43, 690.45",
                         "ELEVATOR MACHINE / CONTROLLER: EGC PER 620.81-620.84; HOISTWAY RAILS BONDED",
                         "FIRE ALARM SERVICE DISCONNECT (230.82(5)): SERVICE EQUIPMENT, NEUTRAL BROUGHT IN, MAIN BONDING "
                         f"JUMPER IN THE SWITCH (250.24(B), (C)); ITS OWN #{FA_GEC} CU GEC (TABLE 250.66) FROM THE SWITCH "
                         "NEUTRAL TERMINAL TO THE METAL WATER PIPE ELECTRODE WITHIN 5 FT OF ENTRY (250.68(C)(1)), NOT TO "
                         "THE MSB GEC (NYC EC 760.33(A); 250.64(D)(2)), CONTINUOUS (250.64(C)), IN RACEWAY (250.64(B)); "
                         "A FERROUS RACEWAY IS BONDED AT BOTH ENDS (250.64(E)); "
                         f"#{FEED['FACP']['egc']} GREEN INSULATED EGC TO THE FACP (760.33(B), TABLE 250.122)")):
    T(gr, 10.0 * IN, (5.0 - i * 0.55) * IN, f"R{i + 1}. {s}", "1/16", width=6.5 * IN)
T(gr, 10.0 * IN, 5.35 * IN, "RISER NOTES", "3/32")

# ---- typical mounting heights: a diagram, labeled NOT TO SCALE (view scale 1; heights drawn 1 in = 32 in).
# Controls are set so their highest operable part is not over 48 in (ICC A117.1 309.3): a switch, dimmer or LV
# station about 4 in tall at 46 in to its centerline, a thermostat about 5 in tall at 44 in. calcs/place.py sets the
# model controls to match.
mh = dv("E-701.2 TYPICAL MOUNTING HEIGHTS", 1, "TYPICAL MOUNTING HEIGHTS (TO CENTERLINE, ABOVE FINISHED FLOOR)",
        scale_name=NTS)
L(mh, 0, 0, 10 * IN, 0, "thick")
T(mh, 0, -0.25 * IN, "FINISHED FLOOR", "1/16")
# The exit sign and the exterior sconce to their centerline as the model has them: the design height of their
# bottom above the floor at the door (lighting.json, the typical one) plus half the body (luminaires.json D)


def _cl(rows, tag):
    h = Counter(round(r["h"], 2) for r in rows).most_common(1)[0][0]
    return round((h + next(t["D"] for t in LUMS if t["tag"] == tag) / 2) * 12)


_SC = next((i["sconces"] for i in LT["exterior"]["items"] if i.get("sconces")), [])
# the CO detectors and their amber visual appliances on the walls of the A-2 and M spaces over the garage, to their
# centers as devices.json gives them (cl_in): the detector as its listed installation instructions allow, the whole
# lens of the visual appliance 80 to 96 in above the floor (NFPA 720 6.5.5.1)
_CL = {f["kind"]: f["cl_in"] for f in FA if f.get("cl_in")}
HT = [("RECEPTACLE", 18), ("RECEPTACLE ABOVE COUNTER", 44), ("SWITCH / DIMMER / LV STATION", 46), ("THERMOSTAT (BY HVAC)", 44),
      ("FIRE ALARM ANNUNCIATOR", 60), ("PANELBOARD TOP CB HANDLE <= 6'-7\" (240.24(A))", 79),
      ("EXIT SIGN (BOTTOM >= 84 IN, OVER DOOR FRAME)", _cl(LT["exit_signs"], "X"))] + \
    ([("WALL SCONCE (EXTERIOR)", _cl(_SC, "K"))] if _SC else []) + \
    ([("CO DETECTOR, WALL (1 RCNY 915-01)", _CL["CO"])] if "CO" in _CL else []) + \
    ([("AMBER CO VISUAL APPLIANCE, LENS 80-96 IN", _CL["STA"])] if "STA" in _CL else [])
MH_STEP = min(1.2, 9.4 / len(HT))  # the floor line is 10 in long; labels alternate between two rows
for i, (s, inch) in enumerate(HT):
    xx = 0.4 + i * MH_STEP
    y = inch / 96.0 * 3.0           # 1 in on paper = 32 in of height
    L(mh, xx * IN, 0, xx * IN, y * IN, "thin")
    C(mh, xx * IN, y * IN, 0.06 * IN)
    T(mh, (xx + 0.08) * IN, (y + 0.1) * IN, f"{inch}\"", "1/16")
    T(mh, (xx - 0.05) * IN, (-0.5 - (i % 2) * 0.45) * IN, s, "1/16", width=1.6 * IN)
# The reach rule covers occupant controls only: the annunciator (60 in) and the panelboard handle (79 in) in this
# detail are not occupant controls. The wording makes the note wrap to 2 lines after "CHAPTER 11):" even if Revit's
# text runs 1 % wider or narrower than measured.
T(mh, 0, 3.55 * IN, "DIAGRAM NOT TO SCALE; HEIGHTS AS DIMENSIONED, TYPICAL UNLESS NOTED ON PLANS; COORDINATE WITH "
                    "CASEWORK. ACCESSIBLE REACH FOR OCCUPANT CONTROLS (ICC A117.1 308, 309.3; NYC BC CHAPTER 11): "
                    "OPERABLE PARTS 15 IN TO 48 IN, MEASURED TO THE OPERABLE PART, NOT THE CENTERLINE, SO SWITCHES, "
                    "DIMMERS AND LV STATIONS ARE AT 46 IN AND THERMOSTATS AT 44 IN TO CENTERLINE.", "1/16",
  width=10 * IN)

# ------------------------------------------------------------------------------------------------ sheet notes
SVC = DES["service_va"] / 1000
CAP = svc_capacity()
CAP_SUM = " + ".join([f"{CAP['main_a']} A MAIN {CAP['main_kva']:.1f}", f"{CAP['fa_a']} A FIRE ALARM SWITCH "
                      f"{CAP['fa_kva']:.1f}"] + [f"{s['name'].upper()} {s['kva']:.1f}" for s in CAP["sources"]])
CAP_TXT = (f"{CAP_SUM} = {CAP['total_kva']:.1f} kVA, " + (
    f"AT OR ABOVE {CAP.get('limit_kva', 1000):,.0f} kVA: DOB ELECTRICAL PLAN REVIEW REQUIRED, 230.42(E) AND 230.64 "
    "APPLY" if CAP["plan_review"] else
    f"BELOW {CAP.get('limit_kva', 1000):,.0f} kVA BY {CAP['margin_kva']:.1f} kVA: NO DOB ELECTRICAL PLAN REVIEW, "
    "230.42(E) AND 230.64 NOT APPLICABLE"))
ROOF_VD, EM_VD = vd_branches()
LTP = ltg_power()
TRK_TXT = ("WITH PERMANENT CURRENT LIMITERS (EQ. 4-9 ITEM 2)" if LTP["limiters"] else "AT THE HEAD WATTAGE (EQ. 4-9)")
SCO_FT = sco_cooktop_ft()
SCO_OK = bool(SCO_FT) and None not in SCO_FT and max(SCO_FT) <= 20
SCO_20 = (f" EVERY ALARM ON A UNIT'S COOKTOP STORY IS WITHIN 20 FT OF THE COOKTOP ({min(SCO_FT):.0f} TO "
          f"{max(SCO_FT):.0f} FT), SO THE UL 217 8TH EDITION LISTING IS REQUIRED (907.2.11.6)." if SCO_OK else "")


def sco_note():
    """E-301 note 6: the dwelling unit smoke/CO alarms, where each one is (devices.py alarm_spot, place.py on_ceiling):
    one on each story, on the ceiling over it (a furred ceiling, else the deck or slab between the joists; NFPA 72
    29.8.3.4(11) sends a room with joists or beams to 17.7.3.2.4), the lower story of a two-story unit under its loft,
    the cooktop, bathroom door and supply register distances (devices.json cook_ft; the registers of the linked HVAC
    model and the throw taken for them: keep registers, devices.py supply_zones)."""
    need = sorted({f.get("cook_ft") for f in FA if f["kind"] == "SCO" and f.get("cook_ft")})
    throw = max((f["keep"]["registers"]["throw"] for f in FA if f["kind"] == "SCO" and
                 (f.get("keep") or {}).get("registers")), default=None)
    cook = ("OUT OF THE 10 FT AREA OF EXCLUSION AROUND THE COOKTOP (NFPA 72 29.8.3.4(4); NOT LESS THAN 6 FT, BC "
            "907.2.11.3 ITEM 3)" if need == [10.0] else
            "OUT OF THE 10 FT AREA OF EXCLUSION AROUND THE COOKTOP (NFPA 72 29.8.3.4(4)) OR, ON A STORY WHERE THAT "
            f"LEAVES NO SPOT, NOT LESS THAN {min(need):.0f} FT FROM IT (PHOTOELECTRIC, THE EXCEPTION TO 29.8.3.4(4); "
            "BC 907.2.11.3 ITEM 3)")
    lofts = sheet_case(join(sorted(D.LOFTS)))
    return ("DWELLING UNITS: 120 V PHOTOELECTRIC COMBINATION SMOKE/CO ALARMS LISTED TO UL 217 (8TH EDITION OR LATER) "
            "AND UL 2034 (BC 907.2.11.6, 915.5.3), WITH BATTERY BACKUP, INTERCONNECTED WITHIN THE UNIT (907.2.11, "
            "915), ONE ON EACH STORY (907.2.11.1 ITEM 3), IN THE UNIT'S MAIN SPACE OUTSIDE THE BATHROOM. EACH IS ON "
            "THE CEILING OVER IT: THE FURRED CEILING WHERE THERE IS ONE, ELSE THE UNDERSIDE OF THE DECK OR SLAB "
            f"BETWEEN THE JOISTS (NFPA 72 29.8.3.4(11), 17.7.3.2.4). IN THE TWO-STORY UNITS ({lofts}) THE LOWER "
            "STORY'S ALARM IS UNDER THE LOFT, NOT ON THE DECK OF THE TWO-STORY SPACE, AND THE LOFT STORY'S IS ON THE "
            f"CEILING OR DECK OVER THE LOFT. EACH ALARM IS {cook}, AND 3 FT OR MORE FROM THE BATHROOM DOOR AND EVERY "
            "OTHER DOOR OR OPENING INSIDE THE UNIT (907.2.11.4; 29.8.3.4(5)), AND 36 IN OR MORE FROM EVERY SUPPLY "
            "REGISTER OF THE UNIT'S AIR SYSTEM AND OUT OF ITS DIRECT AIRFLOW (29.8.3.4(6))" + (
                f", TAKEN AS {throw:.0f} FT OUT FROM THE FACE OF A SIDEWALL GRILLE OR SLOT DIFFUSER AND ALL ROUND A "
                "CEILING DIFFUSER. A REGISTER MOVED IN THE HVAC DESIGN KEEPS THESE DISTANCES." if throw else "."))


def sta_text():
    """The amber CO visual appliances in short, for E-301 note 7 and SPEC-01: (how many more than one by each detector
    the rooms themselves have, in which rooms; the ratings by room and of the toilet rooms; the toilet rooms, each with
    an STA of its own) from devices.json and place.json (STA_CD, STA_ENCL)."""
    more = Counter(f["room"] for f in FA if f["kind"] == "STA" and f.get("cover") and not f.get("encl"))
    by_n = {}
    for num, n in sorted(more.items()):
        by_n.setdefault(n, []).append(num)
    words = {1: "ONE", 2: "TWO", 3: "THREE", 4: "FOUR", 5: "FIVE", 6: "SIX"}
    where = "; ".join(f"{words.get(n, str(n))} IN {join(r).upper()}" if len(r) == 1 else
                      f"{words.get(n, str(n))} IN EACH OF {join(r).upper()}" for n, r in sorted(by_n.items(), reverse=True))
    rates = "; ".join(f"{num}: {', '.join(str(c) for c in cds)}" for num, cds in STA_CD.items())
    # one STA in each toilet room (place.py cover_rooms asserts each has one of its own)
    assert all(len(v) == 1 for v in STA_ENCL.values()), STA_ENCL
    ecd = sorted({v[0] for v in STA_ENCL.values()})
    if STA_ENCL:
        rates += ("; EACH TOILET ROOM: " + str(ecd[0]) if len(ecd) == 1 else
                  "; TOILET ROOMS: " + "; ".join(f"{k}: {v[0]}" for k, v in STA_ENCL.items()))
    return where, rates, sorted(STA_ENCL)


def sta_passages():
    """The rooms off the rooms with CO detection that have no STA as service passages or storage rooms, not areas
    occupied on a regular basis (strobes.passages: behind a door of an exterior type, enclosed, no other door or
    opening; the room behind kitchen door 102A), for E-301 note 7 and SPEC-01 (NFPA 720 6.5.2.1): [(room number, door
    marks, ft2 inside the walls)]."""
    import strobes as ST
    return [(num, E["doors"], E["ft2"]) for num in sorted(PLACE.get("sta_rooms", {})) for E in ST.passages(num)]


STA_PASS = sta_passages()


def pass_text(cap=False):
    """'the room behind door 102A of cafe kitchen 102 (70 ft2)' for each of STA_PASS, joined (cap: sheet case)."""
    t = join([f"the room behind door{'s' * (len(m) > 1)} {join(m)} of {D.ROOMS[num]['name'].lower()} {num} "
              f"({ft2:.0f} ft2)" for num, m, ft2 in STA_PASS]).replace("é", "e")
    return sheet_case(t) if cap else t


def co_note():
    """E-301 note 7: CO detection, a detector in every HVAC zone of each room (devices.json zone); the amber visual
    appliances, one by each detector and the further ones that cover the room and its toilet rooms, with their ratings
    (place.json cover, encl, cd; strobes.py); the spaces without them (place.json sta_rooms: the closets, the stair;
    STA_PASS: the room behind kitchen door 102A), as NFPA 720 6.5.2.1 asks; all on a wall at the heights of
    devices.json (cl_in, E-701.2)."""
    co = [f for f in FA if f["kind"] == "CO"]
    rooms = sorted({m.group(1) for f in co for m in [re.search(r"room (\d+)", f["note"])] if m})
    zoned = {}
    for f in co:
        m = re.search(r"room (\d+)", f["note"])
        if m and f.get("zone") and sum(1 for g in co if re.search(rf"room {m.group(1)}\b", g["note"])) > 1:
            zoned.setdefault(m.group(1), []).append(f["zone"])
    two = ""
    if zoned:
        n = " OR ".join({2: "TWO", 3: "THREE", 4: "FOUR"}.get(k, str(k))
                        for k in sorted({len(u) for u in zoned.values()}))
        two = (f": {n} IN {sheet_case(join(sorted(zoned)))}, ONE FOR EACH OF THEIR HEAT RECOVERY UNITS ("
               + "; ".join(sheet_case(join(sorted(u))) for _, u in sorted(zoned.items()))
               + ", EACH WITH ITS OWN SUPPLY AND RETURN AIR SYSTEMS IN THE HVAC MODEL), EACH IN THE PART OF THE ROOM "
               "NEARER ITS UNIT, ONE IN EACH OF THE OTHER ROOMS")
    cl = {f["kind"]: f["cl_in"] for f in FA if f.get("cl_in")}
    where, rates, toilets = sta_text()
    sheets = join(sorted({FA_SHEET[f["level"]] for f in FA if f["kind"] == "STA" and f["level"] in FA_SHEET}))
    sr = PLACE.get("sta_rooms", {})
    closets = sorted(k for r in sr.values() for k in r["closets"])
    stair = sorted(num for num, r in sr.items() if r["stair"])
    # the only stair in a room with CO detection is the cafe stair in 101 (design.stair_boxes, lighting.CAFE_STAIR)
    assert stair in ([], ["101"]), stair
    further = "; ".join(([where] if where else []) +
                        ["ONE ON THE WALLS OF EACH TOILET ROOM, WITH ITS DOOR TAKEN AS CLOSED"] * bool(toilets))
    return ("CARBON MONOXIDE DETECTION (BC 915.1.2, 1 RCNY 915-01): THE BUILDING HAS A FIRE ALARM SYSTEM AND A-2, B "
            "AND M OCCUPANCIES, SO CO DETECTORS WITH SOUNDER BASES, MONITORED AT THE FACP, ARE INSTALLED IN THE A-2 "
            f"AND M SPACES ON THE FLOOR ABOVE THE ENCLOSED GARAGE ({', '.join(rooms)}), IN EVERY HVAC ZONE OF EACH "
            f"(NFPA 720 5.8.5.3.1(2) AS 1 RCNY 3616-08 MODIFIES IT; 915-01(e)){two}. EACH DETECTOR HAS AN AMBER CO "
            "VISUAL APPLIANCE (STROBE, STA) MARKED CARBON MONOXIDE WITHIN 10 FT (915-01(g)). THE AMBER CO VISIBLE "
            "NOTIFICATION COVERS THE WHOLE FLOOR OF EACH OF THESE ROOMS (1 RCNY 3616-08 6.4.1.1; NFPA 720 6.5.1.2)" +
            (f". THIS INCLUDES THE SINGLE-USER TOILET ROOMS OFF THEM, BEHIND DOORS {join(toilets).upper()}: THEY ARE "
             "OCCUPIED ON A REGULAR BASIS, SO OCCUPIABLE AREAS (NFPA 720 6.5.1.2, 3.3.19)" if toilets else "") +
            ". EVERY POINT IS IN SIGHT OF AN STA, NO WALL BETWEEN, AND WITHIN THE ROOM SIZE OF ITS RATING IN NFPA 720 "
            "TABLE 6.5.5.4.1(a), TAKEN AS THE GREATER OF THE POINT'S DISTANCE OUT FROM THE STA'S WALL AND TWICE ITS "
            "DISTANCE ALONG THAT WALL (6.5.5.4.3 TO 6.5.5.4.5)" +
            (f". WHERE THE STAS BY THE DETECTORS DO NOT SEE OR REACH ALL OF IT, FURTHER STAS ARE ADDED: {further}"
             if further else "") + "." +
            (f" NO STA IS IN CLOSET{'S' * (len(closets) > 1)} {join(closets).upper()}: A CLOSET IS NOT AN OCCUPIABLE "
             "AREA (NFPA 720 6.5.1.2, A.6.5.1.2)." if closets else "") +
            (f" NO STA IS IN {pass_text(True)}: " + ("A SERVICE PASSAGE OR STORAGE ROOM, NOT AN AREA" if
                                                      len(STA_PASS) == 1 else
                                                      "SERVICE PASSAGES OR STORAGE ROOMS, NOT AREAS") +
             " OCCUPIED ON A REGULAR BASIS (NFPA 720 6.5.1.2, 3.3.19)." if STA_PASS else "") +
            (" NONE IS ON THE CAFE STAIR IN 101 OR UNDER ITS FLIGHT: THE STAIR IS A PASSAGE TO MEZZANINE 200, NOT AN "
             "AREA OCCUPIED ON A REGULAR BASIS (3.3.19), THE SPACE UNDER ITS FLIGHT IS CLOSED, AND THE FLOOR AT ITS FOOT "
             "IS COVERED." if stair else "") +
            " NO OTHER SPACE HAS AMBER CO VISIBLE NOTIFICATION (6.5.2.1)."
            f" THE RATING OF EACH STA IS IN ITS LABEL ON {sheets} (STA 15cd = 15 CD). RATINGS BY ROOM, CD: "
            f"{rates}. EACH IS A WALL SETTING OF A LISTED AMBER STROBE AT ITS RATED OUTPUT THROUGH THE AMBER LENS, ITS "
            "POLAR DISPERSION THAT OF ANSI/UL 1971 OR EQUIVALENT (6.5.4), NOT OVER 1000 CD (6.5.3.4). THE STAS OF A ROOM"
            + (", ITS TOILET ROOMS INCLUDED," if toilets else "") +
            " ARE ON ONE NAC AND FLASH ON AN ALARM OF ANY CO DETECTOR OF THE ROOM (915-01(g)(2)); " +
            ("THE STAS ON THE FACP'S NACS FLASH IN SYNCHRONIZATION WITH EACH OTHER, AND THOSE ON THE NPS'S NACS WITH "
             "EACH OTHER (6.5.5.4.2; NOTE 8)" if len({c["source"] for c in NACS if c["kind"] == "STA"}) > 1 else
             "ALL THE STAS FLASH IN SYNCHRONIZATION, ACROSS THEIR NACS (6.5.5.4.2)") +
            ". ALL ARE ON A WALL OF THE ROOM, CLEAR OF " +
            join(["DOORS", "WINDOWS", "STOREFRONTS"] + ["THE STAIR"] * bool(stair) +
                 ["THE KITCHEN HOOD"] * any(D.hood_boxes(f["level"]) for f in FA if f["kind"] == "STA") +
                 ["THE TOILET ROOM MIRRORS"] * bool(toilets)).upper() + ": THE DETECTOR "
            f"{cl['CO']} IN ABOVE THE FLOOR TO ITS CENTER, AS ITS LISTED INSTALLATION INSTRUCTIONS ALLOW ON A WALL (NOT "
            "LOWER THAN A LIGHT SWITCH, NOT WITHIN 6 IN OF THE CEILING); EACH STA WITH ITS WHOLE LENS 80 TO 96 IN "
            f"ABOVE THE FLOOR (NFPA 720 6.5.5.1), {cl['STA']} IN TO ITS CENTER (E-701.2). SEE RISER.")


SCO_NOTE, CO_NOTE = sco_note(), co_note()
WS_HT = {}
for _n in EQUIP_P05:
    WS_HT.setdefault(ws_height(_n), []).append(_n)
WS_HEIGHTS = ", ".join(f"{ft_in(h)} AT {join(ns).upper()}" for h, ns in sorted(WS_HT.items(), reverse=True))
MON_TXT = monitoring_text()


def daylight_note():
    """Lighting note 2, daylight part, from lighting.json daylight (calcs/daylight.py) and the zones on the plans
    (DAYLIGHT): how the sidelit zones are drawn, the spaces with daylight-responsive control and how it works, and
    why each other space next to glazing has none. Sheet case."""
    dl = LT.get("daylight", [])
    drawn = {dz["room"] for dz in DAYLIGHT}

    def rooms(ds):
        by = {}
        for d in ds:
            by.setdefault(d["name"], []).append(d["number"])
        return join([f"{n}{'s' if len(v) > 1 and n.endswith('Unit') else ''} {join(v)}" for n, v in by.items()])

    req = [d for d in dl if d["status"] == "required"]
    out = ("Sidelit daylight zones (C405.2.4.2) are dashed on the plans and labeled PRIMARY or SECONDARY and DIMMED, "
           "EXEMPT or NOT REQUIRED. They are drawn for windows, glazed storefront and curtain-wall panels and glass "
           "doors of 24 ft2 or more (item 4); glazing whose primary zones touch counts as one. With H the height from "
           "the floor to the top of the glazing, the primary zone runs H into the space and the secondary zone on to "
           "2 H; both reach 0.5 H past each side of the glazing and stop at full-height walls. ")
    if req:
        off = sorted(d["number"] for d in req if d["number"] not in drawn)
        one = sorted(d["number"] for d in req if {c["kind"] for c in d["channels"]} == {"primary"})
        out += (f"Daylight-responsive control (C405.2.4) is required in {rooms(req)}. "
                + (f"{join(off)} {'are' if len(off) > 1 else 'is'} on no plan in this set: LTG-01 shows "
                   f"{'their' if len(off) > 1 else 'its'} zones, channels and photosensors on plan figures. "
                   if off else "")
                + "The luminaires wholly or partly in the primary zone are on their own dimming channel, separate "
                "from those in the secondary zone"
                + (f" ({join(one)}: primary channel only, {'their' if len(one) > 1 else 'its'} secondary zone has no "
                   "luminaires)" if one else "")
                + ". Each channel has a ceiling photosensor (PS) in its zone. The channels dim "
                "continuously to 15 % of full output or less and off. They do not raise the unoccupied level set by "
                "the occupancy sensors. Only authorized personnel can calibrate them, from within the space at its LV "
                "station (password-protected setup, ready access) (C405.2.4.1 items 2 to 7). ")
        mixed = {}
        for d in req:
            for c in d["channels"]:
                if len(c["facades"]) > 1:
                    main = max(c["facades"], key=lambda f: c["by_facade"][f])
                    for f in c["facades"]:
                        if f != main:
                            mixed.setdefault((f, main), {}).setdefault(d["number"], []).append(
                                f"{c['by_facade'][f]:.0f} W {c['kind']}")
        for (f, main), by in mixed.items():
            txt = {n: join(v) for n, v in by.items()}
            for t_ in sorted(set(txt.values())):
                ns = sorted(n for n, v in txt.items() if v == t_)
                out += (f"In {join(ns)} the {FACE[f]} zones, {t_}, are on the {FACE[main]} channels: 100 W or "
                        "less (C405.2.4.1 item 8 exceptions). ")
    exempt = [d for d in dl if d["status"] == "exempt"]
    if exempt:
        occ = {}
        for d in exempt:
            occ.setdefault(d["occupancy"], []).append(d)
        out += (f"Exempt as sidelit zones on the first floor above grade in Groups A-2 and M (C405.2.4 exception 2): "
                + join([f"{rooms(ds)} ({o})" for o, ds in sorted(occ.items())]) + ". ")
    upper = [d for d in dl if d.get("above_first") and d["status"] != "no zone"]
    if upper:
        out += (f"{rooms(upper)} ({join(sorted({d['occupancy'] for d in upper}))}) {'are' if len(upper) > 1 else 'is'} "
                "on a floor above the street level, so exception 2 is not applied. ")
    under = [d for d in dl if d["status"] == "not required"]
    if under:
        out += ("Not required, 75 W or less in the primary zones and 150 W or less in all (C405.2.4 items 1, 2): "
                + join([f"{rooms([d])}, {d['primary']['watts']:.0f} W primary and "
                        f"{d['primary']['watts'] + d['secondary']['watts']:.0f} W in all" for d in under]) + ". ")
    none = [d for d in dl if d["status"] == "no zone"]
    if none:
        out += "No daylight zone: " + join([f"{rooms([d])}, {d['clause'].split(': ', 1)[-1]}" for d in none]) + ". "
    return sheet_case(out + "Zone areas, watts, luminaires and channels: LTG-01.")


FACE = {"N": "north", "E": "east", "S": "south", "W": "west"}
# lighting note 5: the display track runs and their current limiters, as drawn on the plans (TRACKS)
ACC = LT.get("accent", [])
TRK_NOTE = ("5. RETAIL DISPLAY TRACK, TYPE E HEADS: " + "; ".join(
    f"{a['number']}: {len(a['runs'])} RUN{'S' if len(a['runs']) > 1 else ''}, {a['count']} HEADS, CL "
    + " + ".join(str(r["limiter_w"]) for r in a["runs"]) + " W" for a in ACC)
    + ". EACH RUN ENDS IN A PERMANENT CURRENT LIMITER (CL), SO THE TRACK COUNTS AT THE CL RATINGS, "
    f"{LTP['trk_w']:,.0f} W IN ALL (TRK, EQ. 4-9 ITEM 2; E-001 DESIGN CRITERIA 4). THE DISPLAY LIGHTING OF EACH STORE "
    "IS ON ITS OWN CONTROL AT THE STORE'S LV STATION (C405.2.5).") if ACC and LTP["limiters"] else ""


def fa_levels_text(levels):
    """What a sheet's fire alarm plans show, in view order: 'PARKING GARAGE AND STREET LEVEL (BLOCKS 35, 37 AND
    43)', 'LEVELS 2 AND 3, CAFE STAIR LANDING (M1)'. The street blocks and the numbered floors are named once each."""
    items, blocks, floors = [], [], []
    for lv in levels:
        b, n = re.match(r"^L1 - Block (\d+)$", lv), re.match(r"^L(\d+)$", lv)
        if b:
            items += [] if blocks else ["STREET"]
            blocks.append(b.group(1))
        elif n:
            items += [] if floors else ["FLOORS"]
            floors.append(n.group(1))
        else:
            items.append({"Parking": "PARKING GARAGE", "M1": "CAFE STAIR LANDING (M1)", "R2": "ROOF (R2)"}.get(
                lv, sheet_case(lv)))
    items = [f"STREET LEVEL (BLOCK{'S' * (len(blocks) > 1)} {join(blocks).upper()})" if i == "STREET" else
             f"LEVEL{'S' * (len(floors) > 1)} {join(floors).upper()}" if i == "FLOORS" else i for i in items]
    # 'AND' between the items, unless one has its own AND outside brackets ('LEVELS 2 AND 3'): then commas
    if any(" AND " in re.sub(r"\(.*?\)", "", i) for i in items):
        return ", ".join(items)
    return word_join(items, "AND")


def fa_sheet_levels(sheet):
    """The levels of a sheet's fire alarm plans, in view order."""
    return [v["level"] for v in VIEWS if v["kind"] == "fa" and v["sheet"] == sheet]


def fa_plans_note():
    """E-301 note 9: the fire alarm plan of each level and its sheet (VIEWS)."""
    sheets = list(dict.fromkeys(v["sheet"] for v in VIEWS if v["kind"] == "fa"))
    return ("9. FIRE ALARM PLANS, ONE FOR EACH LEVEL WITH DEVICES: "
            + "; ".join(f"{fa_levels_text(fa_sheet_levels(s))} ON {'THIS SHEET' if s == 'E-301' else s}"
                        for s in sheets)
            + ". EACH PLAN SHOWS THE DEVICES OF ITS OWN LEVEL ONLY. THE RISER COUNTS THEM BY LEVEL AND NAMES THE SHEET "
              "OF EACH LEVEL'S PLAN. THE SEQUENCE OF OPERATION MATRIX (BC 907.1.1 ITEM 11) IS ON E-304.")


def fa_open_landings(levels=None):
    """The recall heat detectors of the elevator landings open to the outdoors (devices.json 'outdoors': the outdoor
    room they open onto), on the given levels or all: the devices, their levels in level order, and the outdoor rooms
    ('GREEN ROOF R100')."""
    hd = [f for f in FA if f.get("outdoors") and (levels is None or f["level"] in levels)]
    lv = sorted({f["level"] for f in hd}, key=lambda v: LEVEL_ORDER.index(v) if v in LEVEL_ORDER else 99)
    return hd, lv, join(sheet_case(f"{D.ROOMS[n]['name']} {n}") for n in sorted({f["outdoors"] for f in hd}))


def fa_recall_text():
    """E-301 note 3, the elevator recall part: a detector at every landing, a lobby smoke detector or, where the landing
    is open to the outdoors, a weatherproof heat detector (devices.json); the recall levels (RECALL_LVL)."""
    hd, levels, rooms = fa_open_landings()
    n_all = sum(1 for f in FA if f.get("outdoors") or "elevator lobby" in f["note"])
    s = (f"EACH OF THE {n_all} ELEVATOR LANDINGS HAS A RECALL DETECTOR ON ITS OWN LEVEL (ASME A17.1 2.27.3.2): A SMOKE "
         "DETECTOR IN THE ELEVATOR LOBBY")
    s2 = (" RECALL LEVELS, AS THE FIRE DEPARTMENT APPROVES: "
          + "; ".join(f"ELEVATOR {e}, DESIGNATED {fa_levels_text([d])}, ALTERNATE {fa_levels_text([a])}"
                      for e, (d, a) in sorted(RECALL_LVL.items()))
          + ". THE LOBBY DETECTOR AT THE DESIGNATED LEVEL RECALLS ITS ELEVATOR TO THE ALTERNATE LEVEL (2.27.3.2.4), "
          "EVERY OTHER LANDING DETECTOR TO THE DESIGNATED LEVEL (2.27.3.2.3(a)); THE FIRST DETECTOR TO OPERATE SETS THE "
          "RECALL LEVEL (2.27.3.2.5).")
    if not hd:
        return s + "." + s2
    many = len(hd) > 1
    return (s + f" OF {n_all - len(hd)} LANDINGS, AND A WEATHERPROOF HEAT DETECTOR (HD) AT THE "
            f"{f'{len(hd)} ' * many}{fa_levels_text(levels)} LANDING{'S' * many}. {'THESE OPEN' if many else 'IT OPENS'} "
            f"ONTO {rooms}, OUTDOORS, WHERE SMOKE DETECTORS ARE NOT SUITABLE (NFPA 72 17.7.1.8). "
            f"{'EACH LANDING HEAT DETECTOR IS' if many else 'THE LANDING HEAT DETECTOR IS'} "
            "ON THE HOISTWAY WALL ABOVE THE DOOR, FIXED TEMPERATURE 194 F, SO SUN ON ITS HOUSING DOES NOT TRIP IT (ASME "
            "A17.1 2.27.3.2.1; NFPA 72 21.3.9, 17.6.2.1). NO CEILING IS OVER "
            f"{'THESE LANDINGS' if many else 'THE LANDING'}, SO THE DETECTOR CANNOT BE ON A CEILING OR 4 TO 12 IN "
            "BELOW ONE (NFPA 72 17.6.3.1.3.1). THIS LOCATION IS AN ALTERNATIVE THAT NEEDS THE ACCEPTANCE OF THE "
            "AUTHORITY HAVING JURISDICTION (FDNY). IF IT IS NOT ACCEPTED, A CANOPY GOES OVER THE DOOR, WITH THE "
            "DETECTOR ON ITS UNDERSIDE (COORDINATE WITH THE ARCHITECT)." + s2)


def fa_machine_text():
    """E-301 note 3, the elevator machine rooms, the hoistway pits and the recall relays (devices.json): the machine
    rooms are not sprinklered (NYC BC 3005.5), so the smoke detector of each is its machine-room recall detector, no
    heat detector; each hoistway of a hydraulic elevator has a pit sprinkler, so a heat detector in its pit is its
    hoistway recall detector (devices.py PIT_HD); no shunt trip, and why; the control relays (RM) at each elevator
    controller, their outputs from devices.py."""
    rms = [f for f in FA if f["kind"] == "RM" and "elevator" in f["note"]]
    rooms = sorted({f["room"] for f in rms})
    per = len(rms) // len(rooms)
    assert per * len(rooms) == len(rms), "the elevator controllers do not have the same recall relays"
    assert sum(1 for f in FA if f["kind"] == "SD" and "machine room" in f["note"]) == len(rooms) and \
        not any(f["kind"] == "HD" and "machine room" in f["note"] for f in FA), \
        "a machine room without its recall smoke detector, or with a heat detector"
    # the controller on the north wall between two of its relays, which face south (devices.py RECALL_WALL)
    assert all(sum(1 for f in rms if f["room"] == r and round(math.cos(f["rot"])) == -1) == 2 for r in rooms), \
        "the recall relays of a machine room are not round a controller on its north wall"
    # one pit heat detector for each elevator with recall relays, at the height of the pit sprinkler (devices.py)
    pits = [f for f in FA if f.get("pit")]
    assert sorted(f["elev"] for f in pits) == sorted({f["elev"] for f in rms}), "an elevator without its pit detector"
    # below the designated landing (2.27.3.2.3(c)), the alternate level above it, away from the pit
    assert all(D.LEVEL_ELEV[RECALL_LVL[f["elev"]][1]] > D.LEVEL_ELEV[RECALL_LVL[f["elev"]][0]] > f["floor"] + f["off"]
               for f in pits), "a pit detector not below the designated landing, or an alternate level below it"
    pit_in = {round(f["off"] * 12) for f in pits}
    assert len(pit_in) == 1 and pit_in.pop() <= 24, "the pit detectors are not at the pit sprinkler, 24 in or less up"
    return (f"THE ELEVATOR MACHINE ROOMS {join(rooms).upper()} ARE NOT SPRINKLERED (NYC BC 3005.5): THE SMOKE DETECTOR "
            "OF EACH IS ITS MACHINE-ROOM RECALL DETECTOR (ASME A17.1 2.27.3.2.1(b)), WITH NO HEAT DETECTOR IN THE "
            "ROOM. EACH HOISTWAY HOLDS THE COMBUSTIBLE FLUID OF A HYDRAULIC ELEVATOR, SO IT HAS A SIDEWALL SPRINKLER "
            "IN ITS PIT NOT MORE THAN 2 FT ABOVE THE PIT FLOOR (NFPA 13 8.15.5.1, 8.15.5.2) AND A HEAT DETECTOR IN "
            f"THE PIT, {round(pits[0]['off'] * 12)} IN ABOVE ITS FLOOR (E-302), ITS HOISTWAY RECALL DETECTOR "
            "(2.27.3.2.1(c)): 135 F, WEATHERPROOF, AS THE PIT, WET FROM ITS SPRINKLER, IS NOT SUITABLE FOR A SMOKE "
            "DETECTOR (NFPA 72 21.3.9). IT IS BELOW THE DESIGNATED LANDING, SO IT SENDS THE CAR TO THE ALTERNATE LEVEL "
            "(2.27.3.2.3(c) AS BC APPENDIX K MODIFIES IT). NO SHUNT TRIP OF THE ELEVATOR POWER: BC 3005.5 CALLS FOR "
            "ONE WHERE "
            "REQUIRED, AND ASME A17.1 2.8.3.3.2 REQUIRES IT WHERE WATER FROM THE SPRINKLERS COULD CAUSE UNSAFE "
            "ELEVATOR OPERATION. HERE THE HOISTWAY'S ONLY SPRINKLER IS THE ONE IN ITS PIT, NOT MORE THAN 24 IN ABOVE "
            "THE PIT FLOOR, AND THE ELEVATOR EQUIPMENT IN THE HOISTWAY LESS THAN 48 IN ABOVE THE PIT FLOOR IS "
            "WEATHERPROOF, ITS WIRING RATED FOR WET LOCATIONS (2.8.3.3.4; BY THE ELEVATOR CONTRACTOR, COORDINATE WITH "
            "THE SPRINKLER DESIGN). THE SPRINKLER WATERFLOW ALARM ALSO INITIATES RECALL (2.27.3.2.2). EACH ELEVATOR "
            "CONTROLLER, ON THE NORTH WALL OF ITS MACHINE ROOM BESIDE THE FUSED DISCONNECT, HAS "
            f"{per} ADDRESSABLE CONTROL RELAYS (RM) WITHIN 3 FT OF IT (NFPA 72 21.2.4), SEPARATE OUTPUTS TO IT (NFPA "
            "72 21.3.13 AS BC APPENDIX Q MODIFIES IT; ASME A17.1 2.27.3.2.7): PRIMARY RECALL TO THE DESIGNATED LEVEL, "
            "ALTERNATE-LEVEL RECALL AND THE MACHINE ROOM/HOISTWAY VISUAL SIGNAL IN THE CAR (2.27.3.1.6(h)), FROM ITS "
            "MACHINE-ROOM OR PIT DETECTOR. THE MACHINE ROOM DOORS TAKE GROUP 2 SECURITY KEYS (2.7.3.4.2), SO THE "
            "RELAYS MAY BE IN THE ROOMS (2.27.3.2.7(c)). WHAT EACH DETECTOR OPERATES: THE MATRIX ON E-304.")


def nac_text():
    """E-301 note 8, the NACs (NACS): the source, rooms, appliances, alarm current and voltage at the farthest
    appliance of each, the loads on the FACP and the NPS against their ratings, and how the NPS is turned on and
    synchronized."""
    def one(c):
        return (f"NAC {c['n']} ({nac_rooms(c)}): {c['n_dev']} {c['kind']}"
                + (f" + {c['n_base']} SB" if c["n_base"] else "") + f", {c['ma'] / 1000:.2f} A, {c['v_far']:.1f} V")
    by = {s: "; ".join(one(c) for c in NACS if c["source"] == s) for s in ("FACP", "NPS")}
    return ("NOTIFICATION APPLIANCE CIRCUITS (NAC), CLASS B, #14 CU, PATHWAY SURVIVABILITY LEVEL 0, EACH WITH THE SUM "
            "OF ITS APPLIANCES' LISTED MAXIMUM CURRENTS AT THEIR CANDELA SETTINGS (16 TO 33 V, THE GREATER OF DC "
            "AND FULL-WAVE RECTIFIED) AND THE VOLTAGE AT ITS FARTHEST APPLIANCE: ON THE FACP, "
            f"{by['FACP']}; ON THE NPS, {by['NPS']}. SB: THE SOUNDER BASE OF EACH CO DETECTOR TAKES ITS 24 VDC FROM "
            "THE NAC OF ITS ROOM, AS ITS LISTED INSTRUCTIONS ALLOW, POWERED WHEN THE ROOM'S CO ALARM TURNS THE NAC ON: "
            f"{BASE_MA:.0f} MA AT HIGH VOLUME AT 16 V ({BASE_MA_24:.0f} MA AT 24 V), IN THE NAC CURRENTS ABOVE, AND "
            "NONE FROM THE NAC IN STANDBY. THE VOLTAGE IS "
            f"FROM {NAC_V0} V AT THE SOURCE (24 V BATTERIES AT THE END OF THEIR DISCHARGE) WITH ALL OF THE NAC'S "
            f"CURRENT AT ITS FARTHEST APPLIANCE, OVER {NAC_ROUTE} TIMES THE PLAN RUN PLUS THE RISE PLUS {NAC_DROPS:.0f} "
            f"FT, AND STAYS OVER THE LOWEST OPERATING VOLTAGE OF THE APPLIANCES (STROBES {NAC_VMIN['STA']:.0f} V, BELL "
            f"AND SOUNDER BASES {NAC_VMIN['BELL']:.0f} V). FACP {NAC_LOAD['FACP']:.2f} A IN ALL ({FACP_NAC_A} A ON A "
            f"NAC, {FACP_NAC_TOTAL} A IN ALL); NPS {NAC_LOAD['NPS']:.2f} A ({NPS_NAC_A} A ON A NAC, {NPS_NAC_TOTAL} A "
            "IN ALL). THE NPS, BESIDE THE FACP, TURNS ON EACH OF ITS NACS THROUGH AN ADDRESSABLE CONTROL MODULE ON THE "
            "SLC IN ITS CABINET AND REPORTS ITS TROUBLE THROUGH A MONITOR MODULE. THE FACP SYNCHRONIZES THE STROBES "
            "ACROSS ITS NACS AND THE NPS ACROSS ITS OWN; NO ROOM OF AN NPS NAC HAS A DOOR TO A ROOM OF AN FACP NAC.")


def fa_lofts(levels):
    """[(lower level, loft level, [unit, ...])]: the two-story units whose loft-story alarm is on one of levels
    (devices.json; the unit's other alarm gives its lower level)."""
    lower = {m.group(1): f["level"] for f in FA if f["kind"] == "SCO" and "loft story" not in f["note"]
             for m in [re.search(r", unit (\d+) \(", f["note"])] if m}
    out = {}
    for f in FA:
        m = re.search(r"loft story, unit (\d+)", f["note"])
        if f["kind"] == "SCO" and m and f["level"] in levels:
            out.setdefault((lower.get(m.group(1), "?"), f["level"]), []).append(m.group(1))
    return [(lo, up, sorted(u)) for (lo, up), u in sorted(out.items())]


def fa_head():
    """Where the FACP, the NPS and the annunciator are (place.json): the wall of their room they are on (EAST...), the
    room, the annunciator's center and the FACP's and NPS's tops above the floor (in), and whether those two are north
    of the annunciator."""
    from annotate import FA_SHAPE
    import lighting as LG
    import overhead as OH               # FA_DEPTH: body heights of the fire alarm devices (b2_families.py)
    e = {k: next(x for x in _PL_FA if x["type"] == k) for k in ("FACP", "NPS", "ANN")}
    sd = next(x for x in _PL_FA if x["type"] == "SD" and "907.4.1" in FA[int(x["key"].split(":")[1])]["note"])

    def aff(v):
        """The bottom of a wall device over the floor in front of it (place.py measures from that floor), ft."""
        px, py = v["x"] - math.sin(v["rot"]), v["y"] + math.cos(v["rot"])
        return LG.LEVEL_Z[v["level"]] + v["off"] - OH.floor_at(px, py, LG.floor_ref(v["level"], px, py))[0]
    # the wall a wall-mounted device is on: behind it, opposite its facing (-sin rot, cos rot)
    side = {(-1, 0): "EAST", (1, 0): "WEST", (0, 1): "SOUTH", (0, -1): "NORTH"}
    wall = {side[(round(-math.sin(v["rot"])), round(math.cos(v["rot"])))] for v in e.values()}
    room = {FA[int(v["key"].split(":")[1])].get("room") for v in e.values()}
    tops = {round((aff(e[k]) + OH.FA_DEPTH[FA_SHAPE[k]]) * 12) for k in ("FACP", "NPS")}
    up = {e[k]["y"] > e["ANN"]["y"] for k in ("FACP", "NPS")}
    assert len(wall) == len(room) == len(tops) == len(up) == 1, "the FACP, the NPS and the annunciator are apart"
    assert any(f["kind"] == "SD" and "907.4.1" in f["note"] for f in FA), "no smoke detector at the FACP (907.4.1)"
    (wall,), (room,), (top,), (up,) = wall, room, tops, up
    # the 907.4.1 smoke detector on the same wall, above the FACP and the NPS, between them along the wall, its bottom
    # within 60 in of their tops (devices.py)
    sd_in = round(aff(sd) * 12)
    along = sorted(x["x"] * math.cos(x["rot"]) + x["y"] * math.sin(x["rot"]) for x in (e["FACP"], e["NPS"]))
    assert "rot" in FA[int(sd["key"].split(":")[1])] and \
        side[(round(-math.sin(sd["rot"])), round(math.cos(sd["rot"])))] == wall and \
        along[0] < sd["x"] * math.cos(sd["rot"]) + sd["y"] * math.sin(sd["rot"]) < along[1] and \
        0 < sd_in - top <= 60, "the 907.4.1 smoke detector is not on the wall above the FACP and the NPS"
    # the FACP semi-flush (devices.py FACP_RECESS): its backbox in the wall, its body not over 4 in out (place.py)
    rec = round(e["FACP"]["params"].get("recess", 0.0) * 12 * 2) / 2
    assert rec > 0, "the E-302 note is written for a semi-flush FACP"
    return dict(wall=wall, room=room, ann_c=round((aff(e["ANN"]) + OH.FA_DEPTH[FA_SHAPE["ANN"]] / 2) * 12), top=top,
                north=up, sd_in=sd_in, recess=f"{int(rec)}" + ("-1/2" if rec % 1 else ""))


def fa_head_text():
    """Fire alarm plan note: where the FACP, the NPS and the annunciator are (fa_head), the annunciator at the main
    building entrance (BC 907.6.3.1), and the smoke detector at the FACP and the NPS (907.4.1)."""
    h = fa_head()
    wall, room, ann_c, top, up = h["wall"], h["room"], h["ann_c"], h["top"], h["north"]
    return (f"FACP, NAC POWER SUPPLY (NPS) AND ANNUNCIATOR (ANN) ON THE {wall} WALL OF "
            f"{sheet_case(D.ROOMS[room]['name'] + ' ' + room)}, THE MAIN BUILDING ENTRANCE. THE ANNUNCIATOR, THE "
            "ZONING INDICATOR PANEL, IS BY THE ENTRANCE DOORS FOR RESPONDING FIRE DEPARTMENT PERSONNEL (BC 907.6.3.1), "
            f"{ann_c} IN ABOVE THE FLOOR TO ITS CENTER; THE FACP AND THE NPS ARE {'NORTH' if up else 'SOUTH'} OF IT, "
            f"THEIR TOPS {top} IN ABOVE THE FLOOR. THE FACP IS SEMI-FLUSH IN A TRIM RING, ITS BACKBOX RECESSED "
            f"{h['recess']} IN INTO THE {FACP_WALL_HR}-HR PARTY WALL, THE RECESS PROTECTED AS FOR THE RECESSED UNIT "
            "PANELS (E-001 CODE NOTE 3); IT, THE NPS AND THE ANNUNCIATOR STAND NOT MORE THAN 4 IN OUT FROM THE WALL "
            "(BC 1003.3.3). THE LOBBY IS NOT CONTINUOUSLY OCCUPIED, SO A SMOKE DETECTOR AT THE FACP AND THE NPS "
            f"(907.4.1): ON THE WALL ABOVE AND BETWEEN THEM, ITS BOTTOM {h['sd_in']} IN ABOVE THE FLOOR, "
            f"{h['sd_in'] - top} IN OVER THEIR TOPS, AS NFPA 72'S ANNEX ADVISES WHERE THE CEILING IS OVER 15 FT, AS "
            "THE ATRIUM CEILING OF THE LOBBY IS.")


def fa_dd_text():
    """Fire alarm plan note on the duct detectors (devices.json): the air systems of the unit they are in, the relay that
    shuts it down, the signal, the restart, and where the unit's location comes from."""
    rm = [f for f in FA if f["kind"] == "RM" and f.get("unit")]
    assert len(rm) == 1, "the duct detectors shut down one unit, through one relay"
    u = rm[0]["unit"]
    sides = [s for s in ("RETURN", "SUPPLY") if any(f["kind"] == "DD" and f"{s.lower()} air" in f["note"] for f in FA)]
    cite = {"RETURN": "NYC MC 606.2.1", "SUPPLY": "606.2.4"}
    assert all("NEMA 4" in f["note"] for f in FA if f["kind"] == "DD" and "ERV" in f["note"]) and \
        "enclosure" in rm[0]["note"], \
        "the E-304 note is written for duct detectors in NEMA 4 housings and the relay in the ERV control enclosure"
    return ("DD: DUCT SMOKE DETECTORS, EACH WITH A REMOTE TEST STATION, IN THE "
            + " AND THE ".join(f"{s} AIR ({cite[s]})" for s in sides)
            + f" OF THE CORRIDOR MAKE-UP AIR ERV ON THE ROOF ({u['cfm']:,} CFM). EITHER ONE SHUTS THE ERV DOWN THROUGH "
            "THE CONTROL RELAY (RM) AT ITS CONTROL PANEL (606.4) AND IS A VISIBLE AND AUDIBLE ALARM SIGNAL AT THE FACP "
            "AND THE ANNUNCIATOR, SENT ON TO THE CENTRAL STATION, THE CONSTANTLY ATTENDED LOCATION (606.4.1; BC "
            "907.3.1); THE ERV RESTARTS BY HAND ONLY (606.4.3). THEY ARE OUTDOORS: EACH DETECTOR IN A LISTED "
            "WATERTIGHT (NEMA 4) DUCT DETECTOR HOUSING RATED FOR THE OUTDOOR TEMPERATURES, AND THE RELAY INSIDE THE "
            "ERV'S CONTROL ENCLOSURE, OR IN A LISTED WEATHERPROOF ENCLOSURE THAT KEEPS IT WITHIN ITS LISTED TEMPERATURE "
            "RANGE. THE ERV IS NOT IN THE HVAC MODEL: THE SET TAKES IT TO BE BESIDE THE DETECTORS, AND ITS LOCATION, "
            "THE DETECTORS', THE TEST STATIONS' AND THE RELAY'S ENCLOSURE ARE TO BE CONFIRMED BY HVAC (COORD-01). "
            "SEQUENCE OF OPERATION: THE MATRIX ON THIS SHEET.")


def fa_sheet_note(sheet):
    """The short note block of a fire alarm plan sheet after E-301: where the notes, riser and symbols are, and what
    the plans of this sheet need said (devices.json, VIEWS)."""
    levels = fa_sheet_levels(sheet)
    kinds = {f["kind"] for f in FA if f["level"] in levels}
    out = ["FIRE ALARM NOTES", "1. SEE E-301 FOR THE FIRE ALARM NOTES AND RISER AND E-001 FOR THE SYMBOLS. EACH PLAN "
                               "SHOWS THE DEVICES OF ITS OWN LEVEL ONLY."]

    def add(s):
        out.append(f"{len(out)}. {s}")
    if "FACP" in kinds:
        add(fa_head_text())
    if kinds & {"CO", "STA"}:
        co = sorted({m.group(1) for f in FA if f["kind"] == "CO" and f["level"] in levels
                     for m in [re.search(r"room (\d+)", f["note"])] if m})
        cl = {f["kind"]: f["cl_in"] for f in FA if f.get("cl_in")}
        more = any(f.get("cover") for f in FA if f["level"] in levels)
        loo = any(f.get("encl") for f in FA if f["level"] in levels)
        add(f"CO: CARBON MONOXIDE DETECTOR WITH SOUNDER BASE ON THE FACP, IN THE A-2 AND M SPACES OVER THE ENCLOSED "
            f"GARAGE ({join(co).upper()}), ONE IN EACH HVAC ZONE. STA: AMBER CO VISUAL APPLIANCE (STROBE) MARKED "
            "CARBON MONOXIDE, ONE WITHIN 10 FT OF EACH CO DETECTOR" +
            (" AND MORE WHERE THE ROOM NEEDS THEM TO COVER ITS WHOLE FLOOR" if more else "") +
            (", ITS TOILET ROOMS INCLUDED" if loo else "") +
            "; ITS RATING IS IN ITS LABEL (STA 15cd = 15 CD). ALL ON A WALL: CO "
            f"{cl.get('CO')} IN, STA {cl.get('STA')} IN ABOVE THE FLOOR TO CENTER (E-301 NOTE 7, E-701.2).")
    if "MM" in kinds:
        add("MM: MONITOR MODULE ON THE WALL OVER THE RELEASE CABINET OF THE KITCHEN HOOD FIRE-EXTINGUISHING SYSTEM IN "
            f"CAFE KITCHEN 102, ON ITS RELEASE SWITCH: A DISCHARGE IS AN ALARM SIGNAL (E-301 NOTE {HOOD_FA_N}).")
    if kinds & {"WF", "TS"}:
        add("WF AND TS: WATERFLOW AND VALVE TAMPER SWITCHES AT THE SPRINKLER FLOOR CONTROL VALVE ON THE FLOOR LANDING "
            "OF STAIR S3, BY THE LANDING'S EAST CORNER (WF ON THE END WALL, TS ON THE EAST SIDE WALL), CLEAR OF THE "
            "DOOR AND ITS SWING, THEIR BOTTOMS 84 IN OR MORE ABOVE THE LANDING, ITS HEADROOM (BC 1003.3.1) (E-301 "
            "NOTE 4)."
            + (" BELL: EXTERIOR WATERFLOW ALARM AT THE FIRE DEPARTMENT CONNECTION." if "BELL" in kinds else ""))
    # the elevator recall relays in the machine rooms, which are not sprinklered (devices.json)
    rms = sorted({f["room"] for f in FA if f["kind"] == "RM" and "elevator" in f["note"] and f["level"] in levels})
    if rms:
        add(f"RM: ADDRESSABLE CONTROL RELAYS AT EACH ELEVATOR CONTROLLER, WITHIN 3 FT OF IT, IN MACHINE ROOMS "
            f"{join(rms).upper()}: PRIMARY RECALL, ALTERNATE-LEVEL RECALL AND THE MACHINE ROOM/HOISTWAY VISUAL SIGNAL. "
            "THE MACHINE ROOMS ARE NOT SPRINKLERED (NYC BC 3005.5): THE SMOKE DETECTOR OF EACH IS ITS RECALL DETECTOR, "
            "WITH NO HEAT DETECTOR (E-301 NOTE 3).")
    # the heat detectors of the hoistway pits (devices.json pit), below the level of the plan
    pits = [f for f in FA if f.get("pit") and f["level"] in levels]
    if pits:
        side = {(-1, 0): "EAST", (1, 0): "WEST", (0, 1): "SOUTH", (0, -1): "NORTH"}
        walls = {side[(round(-math.sin(f["rot"])), round(math.cos(f["rot"])))] for f in pits}
        assert len(walls) == 1 and len({(f["off"], f["floor"], f["level"]) for f in pits}) == 1, \
            "the pit detectors are not alike"
        add(f"HD IN HOISTWAYS {join(sorted(f['pit'] for f in pits)).upper()}: A WEATHERPROOF HEAT DETECTOR, 135 F, IN "
            f"THE PIT OF EACH, ON ITS {walls.pop()} WALL, {round(pits[0]['off'] * 12)} IN ABOVE THE PIT FLOOR, "
            f"{round(D.LEVEL_ELEV[pits[0]['level']] - pits[0]['floor'] - pits[0]['off'], 1):g} FT BELOW THIS LEVEL, "
            "AT THE PIT SPRINKLER: THE HOISTWAY RECALL DETECTOR, TO THE ALTERNATE LEVEL. NO SHUNT TRIP (E-301 NOTE 3; "
            "E-304 MATRIX).")
    # the recall heat detectors of the landings open to the outdoors (devices.json 'outdoors'), said where they are
    hd = [f for f in FA if f["kind"] == "HD" and f["level"] in levels]
    if any(f.get("outdoors") for f in hd):
        _, lv, rooms = fa_open_landings(levels)
        add(f"HD AT THE {fa_levels_text(lv)} ELEVATOR DOORS: A WEATHERPROOF HEAT DETECTOR, 194 F, ON THE HOISTWAY WALL "
            f"ABOVE EACH DOOR, THE RECALL DETECTOR OF ITS LANDING, WHICH OPENS ONTO {rooms}, OUTDOORS, WHERE SMOKE "
            "DETECTORS ARE NOT SUITABLE (E-301 NOTE 3).")
    if "SCO" in kinds:
        add("SCO: SMOKE/CO ALARMS IN THE DWELLING UNITS, ON THE UNIT CIRCUITS, NOT ON THE FACP, EACH ON THE CEILING OR "
            "DECK OVER IT (E-301 NOTE 6)."
            + "".join(f" {'UNITS' if len(u) > 1 else 'UNIT'} {join(u).upper()} ({fa_levels_text([lo])}) "
                      f"{'HAVE' if len(u) > 1 else 'HAS'} TWO STORIES: THE SCO OVER {'EACH' if len(u) > 1 else 'IT'} "
                      f"ON THE {fa_levels_text([up])} PLAN IS IN ITS UPPER (LOFT) STORY (907.2.11.1 ITEM 3)."
                      for lo, up, u in fa_lofts(levels)))
    # the M1 landing's detector has the plan point of the L1 - Block 35 one: the Block 35 plan says where it is
    m1 = [f for f in FA if f["level"] == "M1"]
    if "L1 - Block 35" in levels and m1 and FA_SHEET.get("M1") not in (None, sheet):
        add("ELEVATOR 1 ALSO STOPS AT THE CAFE STAIR LANDING (M1). THE SMOKE DETECTOR OF THAT LANDING, AT THE SAME "
            f"PLAN POINT AS THE STREET LEVEL ONE IN BLOCK 35, IS ON {FA_SHEET['M1']}.")
    if "M1" in levels:
        add("THE CAFE STAIR LANDING (M1) IS THE ELEVATOR 1 STOP BETWEEN THE STREET LEVEL OF BLOCK 35 AND MEZZANINE "
            "DINING 200 ON LEVEL 2." + (" ITS ELEVATOR LOBBY SMOKE DETECTOR IS THE ONLY DEVICE ON M1."
                                        if [f["kind"] for f in m1] == ["SD"] else ""))
    if "DD" in kinds:
        add(fa_dd_text())
    # the duct smoke detector of the kitchen's make-up air unit on the roof (devices.py; the E-202 hood note)
    if any(f["kind"] == "DD" and "kitchen make-up air unit" in f["note"] for f in FA if f["level"] in levels):
        mua = k_tag("Make-up air")
        rly = any(f["kind"] == "RM" and f"{mua} control enclosure" in f["note"] for f in FA if f["level"] in levels)
        add(f"DD AT {mua}: DUCT SMOKE DETECTOR WITH REMOTE TEST STATION IN THE SUPPLY DUCT OF MAKE-UP AIR UNIT {mua} "
            f"OF CAFE KITCHEN 102, ON THE ROOF (NYC MC 606.2.4), IN A LISTED WATERTIGHT (NEMA 4) DUCT DETECTOR HOUSING; "
            + (f"THE CONTROL RELAY (RM) BESIDE IT, IN {mua}'S CONTROL ENCLOSURE, SHUTS {mua} DOWN (606.4; " if rly
               else f"IT SHUTS {mua} DOWN (")
            + f"E-202 NOTE {HOOD_PWR_N}). DROPPED IF {mua} SUPPLIES 2,000 CFM OR LESS (COORD-01).")
    return "\n".join(out)


def num_range(nums):
    n = [int(x) for x in nums]
    return f"{nums[0]}-{nums[-1]}" if len(n) > 2 and n == list(range(n[0], n[-1] + 1)) else join(nums).upper()


LEVEL_ORDER = ("Parking", "L1 - Block 35", "L1 - Block 37", "L1 - Block 43", "M1", "L2", "L3", "L4", "L5", "R2",
               "Green Roof Hardscape")
EXT_PLACE = {"park": "POCKET PARK 104", "canopy": "COVERED DINING 103", "roof": "GREEN ROOF R100",
             "band": "BANDSTAND R101", "ent": "ENTRANCES"}


def view_levels(v):
    """Levels whose elements a plan view shows: its own and its 'also' levels, as b5_views.py lvls() (E-102.4)."""
    return [v["level"]] + list(v.get("also", []))


def on_view(e, v):
    """True where plan view v shows element e: b5_views.py hides the elements of every level but view_levels(v)
    (the 'not on' filters) and crops the view; annotate.py tags by the same rule."""
    x0, y0, x1, y1 = v["crop"]
    return e["level"] in view_levels(v) and x0 <= e["x"] <= x1 and y0 <= e["y"] <= y1


# ------------------------------------------------------------------------------------------------ daylight zones
# Sidelit daylight zones on the lighting plans (lighting.json daylight, calcs/daylight.py; NYCECC 103.2.2 item 14,
# the location of the daylight zones on the floor plans). A lighting view draws the zones of each room it tags (its
# location point inside the crop: the rule b5_views.py and annotate.py tag rooms by): the zone boundaries away from
# the walls as dashed lines, and a label in each zone that names it and says what it means for the controls
# (daylight.py region labels). A label sits inside its zone where it fits, clear of the symbols, the track runs and
# their limiters, the zone lines and the other labels, and of the column grid lines where a spot allows, and never over
# a wall of the linked plan (wall_bands: its mask would hide the wall); the zones of a room too small for their label
# share one label beside them, outside every zone, with a thin leader to each.
# b5_views.py draws them (labels in masked 3/32" text hanging from their top centre); annotate.py keeps the tags and
# room tags off the labels, the leaders and the zone lines.
DL_TEXT = "3/32m"
DL_WARN = []                       # labels that found no clear spot (layout check)
# walls of the linked architecture as the plans show them (b5_underlay.py: the background view of a level is cut
# DL_CUT above it, with the view depth at the level): a wall shows where it stands across that range. A label keeps
# off the wall bands (location line +- half the width; curtain walls 0.5 ft deep), so no mask of a label hides a wall
DL_CUT = 4.0
_GLZ = json.load(open(os.path.join(ROOT, "data", "export_glazing.json")))
DL_WALLS = _GLZ.get("walls", [])
DL_LEVEL_Z = {lv["name"]: lv["elevation"] for lv in _GLZ.get("levels", [])}


def wall_bands(level, box):
    """Wall bands shown on the plan of `level` within box: [(p, q, half width)], arcs by their tessellation."""
    z = DL_LEVEL_Z.get(level)
    out = []
    for w in DL_WALLS if z is not None else ():
        bb, pts = w.get("bbox"), w.get("tess") or w.get("pts")
        if not bb or not pts or not (bb[0][2] <= z + DL_CUT + 1e-6 and bb[1][2] > z + 0.05):
            continue
        hw = 0.25 if w.get("kind") == "Curtain" else (w.get("width") or 0.0) / 2
        for p, q in zip(pts[:-1], pts[1:]):
            p, q = (p[0], p[1]), (q[0], q[1])
            if hw > 0 and (min(p[0], q[0]) - hw < box[2] and max(p[0], q[0]) + hw > box[0]
                           and min(p[1], q[1]) - hw < box[3] and max(p[1], q[1]) + hw > box[1]):
                out.append((p, q, hw))
    return out


def clip_seg(p, q, b):
    """Segment pq clipped to box b (Liang-Barsky), or None."""
    t0, t1 = 0.0, 1.0
    dx, dy = q[0] - p[0], q[1] - p[1]
    for pv, qv in ((-dx, p[0] - b[0]), (dx, b[2] - p[0]), (-dy, p[1] - b[1]), (dy, b[3] - p[1])):
        if abs(pv) < 1e-12:
            if qv < 0:
                return None
        else:
            t = qv / pv
            if pv < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    if t1 - t0 < 1e-9:
        return None
    return (p[0] + dx * t0, p[1] + dy * t0), (p[0] + dx * t1, p[1] + dy * t1)


def crosses(p, q, a, b):
    """True when segments pq and ab cross."""
    def side(o, u, w):
        return (u[0] - o[0]) * (w[1] - o[1]) - (u[1] - o[1]) * (w[0] - o[0])
    return side(a, b, p) * side(a, b, q) < 0 and side(p, q, a) * side(p, q, b) < 0


def lead_ends(r, inset, hard):
    """Where a leader from a daylight zone label outside zone region r may end (numpy array of points): a 0.25 ft
    grid inside the region, at least inset from its edges and clear of the symbols and text in hard; the deepest
    of them where none is inset deep, the region's anchor where the region has no grid point at all."""
    import numpy as np
    import annotate as A
    segs = A.loop_segs(r["loops"])
    bx = A.bbox([p for lp in r["loops"] for p in lp])

    def edge_d(x, y):
        out = float("inf")
        for (ax, ay), (bx_, by) in segs:
            dx, dy = bx_ - ax, by - ay
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
            out = min(out, math.hypot(x - ax - t * dx, y - ay - t * dy))
        return out

    pts = []
    for i in range(int(math.ceil(bx[0] / 0.25)), int(math.floor(bx[2] / 0.25)) + 1):
        for j in range(int(math.ceil(bx[1] / 0.25)), int(math.floor(bx[3] / 0.25)) + 1):
            x, y = i * 0.25, j * 0.25
            if A.in_loops(x, y, r["loops"]) and not any(it[3] is None for it in hard.hits((x, y, x, y))):
                pts.append((edge_d(x, y), x, y))
    deep = [(x, y) for d_, x, y in pts if d_ >= inset]
    if not deep and pts:
        m = max(d_ for d_, _, _ in pts)
        deep = [(x, y) for d_, x, y in pts if d_ >= m - 1e-9]
    return np.array(deep or [tuple(r["anchor"])], dtype=float)


def daylight_plans():
    """sheetset.json "daylight": one record for each lighting view and room with zones: view key, room, status,
    lines [[x0, y0, x1, y1]] and labels [{text: [lines], at: [x, top y], box: [x0, y0, x1, y1], leaders: [[x0, y0,
    x1, y1]]}], model ft."""
    import numpy as np
    import annotate as A
    pt = {r["number"]: r["pt"] for r in D.ARCH["rooms"]}
    grids = [g for g in D.ARCH.get("grids", []) if A.GRID_NAME.match(g.get("name") or "")]
    arooms = [r for r in D.ARCH["rooms"] if r.get("loops") and r.get("area", 0) > 0]      # as annotate.place
    aroom = {r["number"]: r for r in arooms}
    ckt = A.circuit_text(PLACE)
    out = []
    for v in VIEWS:
        if v["kind"] != "ltg":
            continue
        key = v["name"].split()[0]
        x0, y0, x1, y1 = crop = v["crop"]
        lv = view_levels(v)
        mine = [dz for dz in LT.get("daylight", []) if dz["level"] in lv and dz["regions"]
                and x0 < pt[dz["number"]][0] < x1 and y0 < pt[dz["number"]][1] < y1]
        if not mine:
            continue
        s = v["scale"] / 864.0                              # model ft per sheet point (annotate View.s)
        m = 3.0 * s
        inner = (x0 + m, y0 + m, x1 - m, y1 - m)           # annotate View.inner
        pad = A.PAD * s
        step = 0.25 if v["scale"] <= 48 else 0.5
        hard = A.Index(max(2.0, 24.0 * s))                  # what a label may not touch
        soft = A.Index(max(2.0, 24.0 * s))                  # column grid lines: kept off where a spot allows
        walls = A.Index(max(2.0, 24.0 * s))                 # room outlines: a label beside its zones stays off them
        for e in PLACE["elements"]:
            if e["level"] in lv and e["cat"] in ("luminaire", "control", "panel"):
                b = A.bbox(A.corners(e, A.local_rect(e)))
                if A.overlap(b, crop):
                    hard.add(A.grow(b, 0.5 * s), "sym", e["key"])
        for tr in TRACKS:
            if tr["level"] in lv and x0 < tr["run"][0] < x1 and y0 < tr["run"][1] < y1:
                p, q = tuple(tr["run"][:2]), tuple(tr["run"][2:])
                hard.add(A.bbox([p, q]), "line", "trk", (p, q))
                hard.add(A.grow(A.bbox(tr["box"]), 0.5 * s), "sym", "trk")
                lx, ly, lab = tr["label"]
                hw = (A.text_w(lab) + 1.0) * s / 2
                hard.add((lx - hw, ly - A.NOTE_H * s, lx + hw, ly), "text", "trk")
        for g in grids:
            p, q = tuple(g["p0"][:2]), tuple(g["p1"][:2])
            soft.add(A.bbox([p, q]), "grid", g["name"], (p, q))
        doors = A.Index(max(2.0, 24.0 * s))                 # door leaves and swings: a label beside its zones keeps off
        for dr in D.ARCH.get("doors", []):
            if dr.get("level") in lv and dr.get("bbox"):
                bb = (dr["bbox"][0][0], dr["bbox"][0][1], dr["bbox"][1][0], dr["bbox"][1][1])
                if A.overlap(bb, crop):
                    doors.add(bb, "door", dr.get("id"))
        bands = A.Index(max(2.0, 24.0 * s))                 # wall bands of the plan's own level: no label on them
        band = wall_bands(v["level"], crop)
        for k_, (p, q, hw_) in enumerate(band):
            bands.add(A.grow(A.bbox([p, q]), hw_), "band", k_)
        floors = []                                         # rooms: a label beside its zones sits on one
        for r in D.ARCH["rooms"]:
            if r["level"] in lv and r.get("loops"):
                floors.append((A.bbox([p for lp in r["loops"] for p in lp]), r["loops"]))
                for p, q in A.loop_segs(r["loops"]):
                    walls.add(A.bbox([p, q]), "wall", r["number"], (p, q))
        # the rooms with no room element (place.json pockets, lighting.json pockets_unlit: the toilet rooms 101B and
        # 101C of cafe 101...) are no rooms of the export, so neither a room's floor a label may sit on nor floor that
        # no room takes: a label keeps out of them (hard; the cafe label had gone into toilet room 101C and pushed its
        # tag out into the cafe), and a leader crosses their outlines as it does a room's (walls)
        for k_, pk_ in list(PLACE.get("pockets", {}).items()) + [
                (u["doors"][0], u) for u in LT.get("pockets_unlit", [])]:
            if pk_.get("level") in lv:
                lp_ = [[tuple(p[:2]) for p in lp] for lp in pk_["loops"]]
                hard.add(A.bbox([p for lp in lp_ for p in lp]), "pocket", "pocket:" + k_)
                for p, q in A.loop_segs(lp_):
                    walls.add(A.bbox([p, q]), "wall", k_, (p, q))
        recs, regs = [], []
        for dz in mine:
            rec = dict(view=key, room=dz["number"], status=dz["status"], lines=[], labels=[])
            for ln in dz["lines"]:
                for p, q in zip(ln[:-1], ln[1:]):
                    c = clip_seg(p, q, crop)
                    if c:
                        rec["lines"].append([round(c[0][0], 3), round(c[0][1], 3), round(c[1][0], 3),
                                             round(c[1][1], 3)])
                        hard.add(A.bbox(c), "line", "dl:" + dz["number"], c)
            recs.append(rec)
            for r in dz["regions"]:
                regs.append((rec, r, A.loop_segs(r["loops"])))
        # the room tags first, where annotate.View puts them with the zone lines in the way but no zone label yet:
        # the labels and leaders keep off them, so the final pass (annotate.place) puts them in the same spots
        tmp = A.View(v, PLACE, arooms, ckt, [], TRACKS, D.ARCH.get("doors", []), grids,
                     [dict(view=key, room=rec["room"], labels=[], lines=rec["lines"]) for rec in recs])
        tmp.place_rooms()
        for num, rp in tmp.out["rooms"].items():
            for b in tmp.room_boxes(aroom[num], rp[0], rp[1]):
                hard.add(A.grow(b, A.ROOM_GAP * s), "room", "room:" + num)
            if len(rp) == 4:
                hard.add(A.bbox([rp[:2], rp[2:]]), "line", "room:" + num, (tuple(rp[:2]), tuple(rp[2:])))

        def size(lines):
            return (max(A.text_w(t) for t in lines) + 1.0) * s / 2, A.NOTE_H * len(lines) * s / 2

        def on_wall(g):
            """True when the text of a label (g less its pad) lies over a wall band by more than half a point: the
            label's mask would hide that part of the wall."""
            t = A.grow(g, -(pad + 0.5 * s))
            for it in bands.hits(t):
                p, q, hw_ = band[it[2]]
                if A.seg_hits_box(p, q, A.grow(t, hw_)):
                    return True
            return False

        def clear(g, use_soft):
            return (inner[0] <= g[0] and inner[1] <= g[1] and g[2] <= inner[2] and g[3] <= inner[3]
                    and not any(True for _ in hard.hits(g)) and not (use_soft and any(True for _ in soft.hits(g)))
                    and not on_wall(g))

        def put(rec, lines, cx, cy, hw, hh, leaders=()):
            b = (cx - hw, cy - hh, cx + hw, cy + hh)
            hard.add(b, "text", "dl:" + rec["room"])
            for ld in leaders:
                hard.add(A.bbox([ld[:2], ld[2:]]), "line", "dl:" + rec["room"], (tuple(ld[:2]), tuple(ld[2:])))
            rec["labels"].append(dict(text=list(lines), at=[round(cx, 3), round(cy + hh, 3)],
                                      box=[round(c, 3) for c in b], leaders=[[round(c, 3) for c in ld] for ld in leaders]))

        # 1. each zone's label inside it, nearest its anchor (the deepest point of the zone, daylight.py)
        left = []
        for rec, r, rs in sorted(regs, key=lambda t: -t[1]["area"]):
            hw, hh = size(r["label"])
            bx = A.bbox([p for lp in r["loops"] for p in lp])
            ax, ay = r["anchor"]
            cands = []
            i0, i1 = int(math.ceil((bx[0] + hw + pad - ax) / step)), int(math.floor((bx[2] - hw - pad - ax) / step))
            j0, j1 = int(math.ceil((bx[1] + hh + pad - ay) / step)), int(math.floor((bx[3] - hh - pad - ay) / step))
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    cands.append((i * i + j * j, ax + i * step, ay + j * step))
            cands.sort()
            spot = None
            for use_soft in (True, False):
                for _, cx, cy in cands:
                    g = (cx - hw - pad, cy - hh - pad, cx + hw + pad, cy + hh + pad)
                    if clear(g, use_soft) and all(A.in_loops(x_, y_, r["loops"]) for x_, y_ in
                                                  ((g[0], g[1]), (g[2], g[1]), (g[2], g[3]), (g[0], g[3]))) \
                            and not any(A.seg_hits_box(p, q, g) for p, q in rs):
                        spot = (cx, cy)
                        break
                if spot:
                    break
            if spot:
                put(rec, r["label"], spot[0], spot[1], hw, hh)
            else:
                left.append((rec, r))
        # 2. the zones left: one label for each room and label text, outside every zone, off the walls and doors,
        # with a leader to each of its zones ending 1/8 in on the sheet inside it (lead_ends). The label sits on its
        # own room's floor; failing that inside another zone of its own room, wholly (cafe 101, all of it in its
        # zones: its secondary label beside the two small secondary zones by the cafe stair, not in a toilet room or
        # out on covered dining 103); failing that on another room's floor; failing that on floor inside the building
        # that no room takes (a stair, a vestibule: enclosed, room outlines on three sides of each corner of it at
        # least), not over a notch in the outline or outside. Cost: leader lengths, 20 ft more for each wall a
        # leader crosses (the label stays in its own room where it can), 50 ft for text, 1000 ft for a room tag (it
        # would move off the leader), 10 ft for a symbol or a line of another room or a track. Leaders up to
        # 1 1/2 in on the sheet, then 4 1/2 in.
        def enclosed(g):
            for x_, y_ in ((g[0], g[1]), (g[2], g[1]), (g[2], g[3]), (g[0], g[3])):
                x_, y_ = x_ + 1e-3, y_ + 1e-3                # off the outline vertices
                if sum(any(crosses((x_, y_), q, it[3][0], it[3][1]) for it in walls.hits(A.bbox([(x_, y_), q])))
                       for q in ((x1, y_), (x0, y_), (x_, y1), (x_, y0))) < 3:
                    return False
            return True

        groups = {}
        for rec, r in left:
            groups.setdefault((rec["room"], tuple(r["label"])), (rec, []))[1].append(r)
        rbox = [A.bbox([p for lp in r2["loops"] for p in lp]) for _, r2, _ in regs]
        for (room, lines), (rec, rr) in groups.items():
            hw, hh = size(lines)
            ends = [lead_ends(r, 9.0 * s, hard) for r in rr]
            zb = A.bbox([p for r in rr for lp in r["loops"] for p in lp])
            best = None
            own = aroom.get(room)
            for lim, where in ((108.0 * s, "own"), (108.0 * s, "own zone"), (108.0 * s, "floor"), (108.0 * s, "any"),
                               (324.0 * s, "own"), (324.0 * s, "own zone"), (324.0 * s, "floor"), (324.0 * s, "any")):
                if where.startswith("own") and own is None:
                    continue
                i0, i1 = int(math.floor((zb[0] - lim - hw) / step)), int(math.ceil((zb[2] + lim + hw) / step))
                j0, j1 = int(math.floor((zb[1] - lim - hh) / step)), int(math.ceil((zb[3] + lim + hh) / step))
                for i in range(i0, i1 + 1):
                    for j in range(j0, j1 + 1):
                        cx, cy = i * step, j * step
                        g = (cx - hw - pad, cy - hh - pad, cx + hw + pad, cy + hh + pad)
                        if not clear(g, False) or any(True for _ in walls.hits(g)) or any(True for _ in doors.hits(g)):
                            continue
                        if where.startswith("own"):
                            if not A.in_loops(cx, cy, own["loops"]):
                                continue
                        elif not any(A.overlap(fb, g) and A.in_loops(cx, cy, fl) for fb, fl in floors) and not (
                                where == "any" and enclosed(g)):
                            continue
                        near = [k_ for k_, b_ in enumerate(rbox) if A.overlap(b_, g)]
                        if any(A.seg_hits_box(p, q, g) for k_ in near for p, q in regs[k_][2]):
                            continue
                        zin = [k_ for k_ in near if any(A.in_loops(x_, y_, regs[k_][1]["loops"]) for x_, y_ in (
                            (g[0], g[1]), (g[2], g[1]), (g[2], g[3]), (g[0], g[3]), (cx, cy)))]
                        if zin and not (where == "own zone" and all(regs[k_][0]["room"] == room for k_ in zin)):
                            continue
                        leaders, cost = [], 0.0
                        for E in ends:
                            ex, ey = E[:, 0], E[:, 1]
                            lf, rt = ex < cx - hw, ex > cx + hw
                            sx = np.where(lf, cx - hw, np.where(rt, cx + hw, cx))
                            sy = np.where(lf | rt, cy, np.where(ey < cy, cy - hh, cy + hh))
                            ln = np.hypot(ex - sx, ey - sy)
                            k_ = int(np.argmin(ln))
                            if ln[k_] > lim:
                                cost = None
                                break
                            a_, b_ = (float(sx[k_]), float(sy[k_])), (float(ex[k_]), float(ey[k_]))
                            leaders.append([a_[0], a_[1], b_[0], b_[1]])
                            cost += float(ln[k_])
                            for it in hard.hits(A.bbox([a_, b_])):
                                if it[3] is None:
                                    if A.seg_hits_box(a_, b_, it[0]):
                                        cost += {"text": 50.0, "room": 1000.0}.get(it[1], 10.0)
                                elif it[2] != "dl:" + room and crosses(a_, b_, it[3][0], it[3][1]):
                                    cost += 10.0
                            for it in walls.hits(A.bbox([a_, b_])):
                                if crosses(a_, b_, it[3][0], it[3][1]):
                                    cost += 20.0
                        if cost is not None and (best is None or cost < best[0] - 1e-9):
                            best = (cost, cx, cy, leaders)
                if best is not None:
                    break
            if best is None:
                # fail soft: the label at the anchor of the largest of its zones, without a leader, and a layout
                # warning (layout check below), so the set is still written and the spot is looked at
                r0 = max(rr, key=lambda r_: r_["area"])
                DL_WARN.append("daylight zone label %s of %s on %s: no clear spot, put at its zone anchor"
                               % (" ".join(lines), room, key))
                put(rec, lines, r0["anchor"][0], r0["anchor"][1], hw, hh)
                continue
            put(rec, lines, best[1], best[2], hw, hh, best[3])
        out.extend(recs)
    return out


DAYLIGHT = daylight_plans()
DL_NOTE = daylight_note()          # lighting note 2 (NOTES below)


def off_plan_luminaires():
    """Luminaires that no lighting plan shows: none of the lighting views shows them (on_view)."""
    views = [v for v in VIEWS if v["kind"] == "ltg"]
    lums = [e for e in PLACE["elements"] if e["cat"] == "luminaire"]
    off = [e for e in lums if not any(on_view(e, v) for v in views)]
    return views, lums, off


def off_plan_text(off, views):
    """'L3: 39 (OFFICE UNIT 301 C 24, ...); ...': the luminaires no plan shows, by level, room and type. A level that a
    lighting view shows (its own or an 'also' level) is marked OUTSIDE ITS PLAN VIEW."""
    rooms = {s["number"]: s["name"] for s in LT["spaces"]}
    stair_name = {s["number"]: s["name"].split(" to ")[0] for s in LT["stairs"]}      # 'Stair', 'Cafe stair'
    rank = {"ltg": 0, "trk": 1, "unit_ltg": 2, "stair": 3, "exit": 4, "ext": 5}
    lv_of = {}
    for e in off:
        k = e["key"].split(":")
        if k[0] == "stair":
            place, one = "STAIR", "STAIR"
        elif k[0] == "ltg":
            place = one = f"{rooms.get(k[1], 'ROOM')} {k[1]}"
        elif k[0] == "exit":
            place, one = "EXIT SIGNS", "EXIT SIGN"
        elif k[0] == "ext":
            place = EXT_PLACE.get(k[1], "EXTERIOR")
            one = "ENTRANCE" if k[1] == "ent" else place
        elif k[0] == "trk":
            place = one = f"TRACK {k[1]}"
        else:
            place = one = f"UNIT {k[1]}" if k[0] == "unit_ltg" else k[0]
        sort = (rank.get(k[0], 9), k[1] if k[0] in ("ltg", "trk", "unit_ltg") else place)
        rec = lv_of.setdefault(e["level"], {}).setdefault(sort, [place, one, Counter(), set()])
        rec[2][e["type"].replace("Type ", "")] += 1
        if k[0] == "stair":
            rec[3].add(k[1])
    out = []
    for lvl in sorted(lv_of, key=lambda x: (LEVEL_ORDER.index(x) if x in LEVEL_ORDER else 99, x)):
        items = []
        for _, (place, one, cnt, ids) in sorted(lv_of[lvl].items()):
            if place == "STAIR":
                place = ("STAIRS " + join(sorted(ids)) if len(ids) > 1 else
                         f"{stair_name.get(min(ids), 'Stair')} {min(ids)}")
            elif sum(cnt.values()) == 1:
                place = one
            items.append(f"{place} " + ", ".join(f"{t} {n}" for t, n in sorted(cnt.items())))
        label = lvl + (", OUTSIDE ITS PLAN VIEW" if any(lvl in view_levels(v) for v in views) else "")
        out.append(f"{label}: {sum(sum(r[2].values()) for r in lv_of[lvl].values())} ({', '.join(items)})")
    return sheet_case("; ".join(out))


def track_text():
    """The retail display track behind TRK on E-001: runs, heads and the current limiter on each run (LTG-01)."""
    acc = [a for a in LT.get("accent", []) if a.get("runs")]
    if not acc or not LTP["limiters"]:
        return ""
    per = []
    for a in acc:
        n = len(a["runs"])
        s = "S" if n > 1 else ""
        ft = " + ".join(f"{r['length_ft']:.1f}" for r in a["runs"])
        lim = " + ".join(str(r["limiter_w"]) for r in a["runs"])
        per.append(f"{a['number']}: {a['count']} HEADS, {n} RUN{s} ({ft} FT), LIMITER{s} {lim} W")
    item1 = sum(max(a["watts"], nycecc.TRK_MIN_W_PER_FT * a["track_ft"]) for a in acc)
    return (f"TYPE E HEADS MOUNT ON 120 V DISPLAY TRACK IN RETAIL {join([a['number'] for a in acc]).upper()}. FURNISH "
            "AND INSTALL A PERMANENT CURRENT LIMITER ON EACH TRACK RUN, RATED AS LISTED: " + "; ".join(per)
            + f". THE DISPLAY TRACK POWER ON E-001 (TRK) IS THE SUM OF THE LIMITER RATINGS, {LTP['trk_w']:,.0f} W "
            f"(NYCECC EQ. 4-9, TRK ITEM 2). WITHOUT THE LIMITERS IT WOULD BE AT LEAST "
            f"{nycecc.TRK_MIN_W_PER_FT:.0f} W PER FT OF TRACK, {item1:,.0f} W (ITEM 1). "
            "SEE SPECIFICATION 26 51 00, 2.7.")


def fixture_note():
    """E-601 notes beside the fixture schedule. QTY counts every modeled luminaire: say how many the lighting plans
    show and list the rest; the track and current limiters behind TRK; design luminaires not modeled (LTG-01)."""
    views, lums, off = off_plan_luminaires()
    modeled = Counter(e["type"].replace("Type ", "") for e in lums)
    design = Counter()
    for grp in ("spaces", "stairs", "accent", "units"):
        for s in LT.get(grp, []):
            design[s["type"]] += s["count"]
    for i in LT["exterior"]["items"]:
        design[i["type"]] += i["count"]
    short = []
    for t in sorted(design):
        if design[t] > modeled[t]:
            where = [f"{s['number']}: {s['count']}" for g in ("stairs", "accent") for s in LT.get(g, []) if s["type"] == t]
            short.append(f"TYPE {t} {design[t] - modeled[t]}" + (f" ({', '.join(where)})" if where else "")
                         + (f", DESIGN TOTAL {design[t]}" if modeled[t] else ""))
    sheets = sorted({v["sheet"] for v in views})
    qty = (f"QTY = ALL {len(lums)} LUMINAIRES IN THE MODEL. THE LIGHTING PLANS ({sheets[0]} TO {sheets[-1]}) SHOW "
           f"{len(lums) - len(off)} OF THEM.")
    if off:
        qty += (f" THE OTHER {len(off)} ARE ON LEVELS OR IN AREAS WITHOUT A LIGHTING PLAN; LTG-01 LISTS THEM. "
                f"BY LEVEL (ROOM, TYPE AND COUNT): {off_plan_text(off, views)}.")
    parts = [qty]
    units = sorted({e["key"].split(":")[1] for e in lums if e["key"].startswith("unit_ltg:")})
    other = [u for u in DES["units"] if u["number"] not in units]
    if other and units:
        lv = sorted({u["level"] for u in DES["units"] if u["number"] in units})
        # the units' loft stories with luminaires (lighting.py: the loft of 405 on L5)
        lofts = sorted({(e["key"].split(":")[1], e["level"]) for e in lums if e["key"].startswith("unit_ltg:")
                        and e["level"] not in lv})
        parts.append(f"TYPE L IS SHOWN IN UNITS {num_range(units)} ({', '.join(lv)})"
                     + "".join(f" AND IN THE LOFT STORY OF UNIT {n} ({lvl})" for n, lvl in lofts)
                     + f"; THE OTHER {len(other)} DWELLING "
                     "UNITS FOLLOW THE TYPICAL LAYOUTS IN LTG-01, THEIR LIGHTING CARRIED AS ALLOWANCE LOADS ON THE UNIT "
                     "PANEL SCHEDULES.")
    trk = track_text()
    if trk:
        parts.append(trk)
    if short:
        parts.append(f"IN THE DESIGN BUT NOT MODELED, CARRIED AS ALLOWANCE LOADS (LTG-01): {'; '.join(short)}.")
    return "LIGHTING FIXTURE SCHEDULE NOTES\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(parts, 1))


def over_main():
    """Panels whose Revit schedule total is above their main rating: [(panel, connected A, main A)]. The schedule
    total is the connected load at 100 %, with a feeder carrying the connected load of the panel it feeds, as Revit
    adds it. E-601 note 1 names these panels; calcs/qa_panels.py checks the list against the model totals."""
    def conn(n):
        return sum(sum(conn(e["name"]) for e in c["elems"] if e.get("src") == "panel")
                   if c["kind"] == "feeder" and any(e.get("src") == "panel" for e in c["elems"]) else c["va"]
                   for c in PNL[n]["circuits"])
    out = []
    for n, p in PNL.items():
        amps = conn(n) / (208 * (math.sqrt(3) if p["phases"] == 3 else 1))
        if amps > p["mains_a"]:
            out.append((n, amps, p["mains_a"]))
    return out


def demand_a(n):
    """CALC-01 demand current of a panel: its feeder, or the service for the panel the utility feeds."""
    if n in FEED:
        return FEED[n]["amps"]
    return DES["service_a"] if PNL[n]["fed_from"] not in PNL else None


def word_join(xs, word):
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) < 2 else ", ".join(xs[:-1]) + f" {word} " + xs[-1]


def over_main_text():
    """E-601 note 1: the panels whose connected totals are above their mains, and their CALC-01 demand."""
    lead = "THEIR TOTALS, INCLUDING TOTAL EST. DEMAND, ARE CONNECTED LOAD AT 100 % (NO DEMAND FACTORS IN THE MODEL)"
    over = [o for o in over_main() if demand_a(o[0]) is not None]
    if not over:
        return lead + ". THE DEMAND LOADS ARE IN CALC-01."
    units = [o for o in over if o[0].startswith("U-")]
    rest = [o for o in over if not o[0].startswith("U-")]
    all_units = bool(units) and len(units) == len(DES["units"])
    names = [o[0] for o in rest] + ([f"ALL {len(units)} UNIT PANELS (U-xxx)"] if all_units else [o[0] for o in units])
    dem = [f"{n} {demand_a(n):,.0f} A ON {m:,} A" for n, _, m in rest]
    if units:
        ua = [demand_a(n) for n, _, _ in units]
        dem.append(f"UNIT PANELS {min(ua):.0f} TO {max(ua):.0f} A, EACH ON ITS "
                   f"{word_join(sorted({m for _, _, m in units}), 'OR')} A MAIN")
    ok = all(demand_a(n) <= m for n, _, m in over)
    return (f"{lead}, SO THE TOTALS OF {word_join(names, 'AND')} ARE ABOVE THEIR MAIN RATINGS ON PAPER. "
            + ("THEIR CALC-01 DEMAND IS WITHIN EACH MAIN AND IS ALSO GIVEN IN THEIR SCHEDULE NOTES: " if ok else
               "THEIR CALC-01 DEMAND IS GIVEN IN THEIR SCHEDULE NOTES: ") + "; ".join(dem) + ".")
CRIT = (f"DESIGN CRITERIA\n"
        f"1. UTILITY: CON EDISON 120/208 V, 3 PH, 4 W NETWORK. AVAILABLE FAULT CURRENT 200 kA SYM (CON EDISON EO-2080 "
        f"DESIGN VALUE; ACTUAL VALUE BY WRITTEN REQUEST AT FILING).\n"
        f"2. SERVICE: {SVC:.0f} kVA CALCULATED DEMAND (ARTICLE 220: 220.84 FOR {DES['n_du']} DWELLING UNITS, 220.56 "
        f"RESTAURANT KITCHEN, 220.87 NOT USED), {DES['service_a']:.0f} A AT 208 V; {DES['service_ocpd']} A FUSED MAIN, "
        f"{DES['service_sets']} SETS {DES['service_size']} KCMIL CU. DOB ELECTRICAL PLAN REVIEW IS SET BY SERVICE "
        f"CAPACITY, NOT DEMAND (NYC EC 110.2(B)(1), (C)): {CAP_TXT} (CALC-01).\n"
        f"3. VOLTAGE DROP: SERVICE + FEEDER + BRANCH <= 5 % (NYCECC C405.11). FEEDERS ON E-502 AND IN CALC-01 "
        f"(FEEDERS)" + (f"; {sheet_case(join(['ROOF HEAT-PUMP'] * bool(ROOF_VD) + ['LP-EM'] * bool(EM_VD)))} BRANCH "
                        "CIRCUITS IN CALC-01 (BRANCH VD)" if ROOF_VD or EM_VD else "") + (
            f"; WORST ROOF HEAT-PUMP TOTAL {max(r['total'] for r in ROOF_VD):.1f} % "
            f"({max(ROOF_VD, key=lambda r: r['total'])['name']})" if ROOF_VD else "") + ".\n"
        f"4. LIGHTING: 2025 NYCECC COMMERCIAL PROVISIONS (C401.2.1); 2025 NYC ASHRAE 90.1 PATH (C401.2.2) NOT USED. "
        f"GENERAL LIGHTING {LTP['general_w']:,.0f} W = {LTP['pct_general']:.1f} % OF THE {LTP['allowance_w']:,.0f} W "
        f"SPACE-BY-SPACE ALLOWANCE (C405.3.2.2); RETAIL DISPLAY TRACK {LTP['trk_w']:,.0f} W {TRK_TXT}, ADDITIONAL "
        f"ALLOWANCE {LTP['extra_used_w']:,.0f} W (LESSER OF TRK AND EQ. 4-10, {LTP['eq410_w']:,.0f} W; C405.3.2.2.1); "
        f"TOTAL {LTP['tclp_w']:,.0f} W = {LTP['pct_of_allowance']:.1f} % OF {LTP['allowance_total_w']:,.0f} W. EXTERIOR "
        f"WITHIN ZONE 2 ALLOWANCE (LTG-01).\n"
        f"5. EMERGENCY: EGRESS ILLUMINATION AND EXIT SIGNS ON A 90-MINUTE UL 924 CENTRAL INVERTER ELI-1 (BC 1008.3, "
        f"1013.5, 2702). BUILDING IS NOT HIGH-RISE (BC 403), SO NO STANDBY POWER FOR ELEVATORS.\n"
        f"6. EV (BC 406.4.10, LOCAL LAW 55 OF 2024): 20 SPACES; 4 LEVEL 2 EVSE (20 %) + 12 EV-CAPABLE = 16 SPACES "
        f"(80 %, ABOVE THE 60 % MINIMUM). RENEWABLE ENERGY (NYCECC C405.15): {DES['pv']['roof_obstructed_pct']:.0f} % OF "
        f"THE ROOF IS GREEN ROOF OR OCCUPIED TERRACE, SO C405.15.1 EXCEPTION 2 APPLIES AND THE OWNER PROCURES "
        f"{DES['pv']['tre_off_kwh']:,} KWH OF OFF-SITE RENEWABLE ENERGY (C405.15.2, EQ. 4-11), NET OF A "
        f"{DES['pv']['kwdc']} kW DC VOLUNTARY ARRAY ON THE UPPER ROOFS (HOUSE SERVICE, E-501).\n"
        f"7. ALL-ELECTRIC BUILDING (LOCAL LAW 154 OF 2021): HEAT PUMPS, HEAT-PUMP WATER HEATERS, ELECTRIC COOKING.")
CODES = ("CODE NOTES\n"
         "1. 2025 NEW YORK CITY ELECTRICAL CODE (2020 NEC WITH NYC AMENDMENTS); 2025 NYC ENERGY CONSERVATION CODE; "
         "2022 NYC BUILDING CODE 406.4.10 (AS AMENDED BY LL55/2024), 714, 907, 1008, 2702, 3002; NFPA 72 AS "
         "REFERENCED.\n"
         "2. ALL WORK SUBJECT TO DOB ELECTRICAL PERMIT AND INSPECTION; CON EDISON SERVICE APPLICATION (EO-2080 REQUIREMENTS "
         "FOR METERING, CT CABINET AND SERVICE TERMINATION).\n"
         "3. WORKING SPACE AND DEDICATED SPACE PER 110.26 AT ALL PANELS; SEE E-401 FOR THE MAIN ELECTRICAL ROOM. "
         "3-PHASE PANELBOARDS ARE SURFACE-MOUNTED. UNIT PANELS RECESSED IN FIRE-RESISTANCE-RATED WALLS (2 HR "
         "MAXIMUM): EACH CABINET PROTECTED WITH LISTED PUTTY PADS OR OTHER LISTED MATERIALS AND METHODS (NYC BC "
         "714.3.2 EXCEPTION 6), NO TWO BACK TO BACK (24 IN APART ALONG THE WALL); RACEWAYS THROUGH RATED WALLS AND "
         "FLOORS FIRESTOPPED WITH LISTED SYSTEMS (714.3.1.2, 714.4.1.2).\n"
         "4. AFCI (210.12) AND GFCI (210.8) PROTECTION IN DWELLING UNITS PER THE NYC EC; TAMPER-RESISTANT RECEPTACLES (406.12).\n"
         "5. COPPER CONDUCTORS, THHN/THWN-2, 75 C TERMINATION RATING. NO ALUMINUM. MC CABLE PERMITTED ONLY WHERE THE NYC "
         "EC ALLOWS IT; EMT/RMC RACEWAYS ELSEWHERE.\n"
         "6. AUTODESK SNOWDON TOWERS SAMPLE MODELS (ARCHITECTURE, STRUCTURE, HVAC, PLUMBING) ARE LINKED AS BACKGROUNDS. "
         "THE ELECTRICAL DESIGN, FAMILIES AND CALCULATIONS ARE ORIGINAL TO THIS PORTFOLIO STUDY.")
# E-204 power notes 5 on (b5_sheets.py takes a sheet's own NOTES entry before its kind's): the unit bathroom GFCI
# receptacles mounted between two basins, and their height (devices.py BATH_REC); unit 405, drawn with an outlet or
# connection for each appliance and equipment circuit (devices.py UNIT_APPL) and tagged on its enlarged plan only
# (annotate.py leave_to_enlarged), and its roof heat pump, which no plan shows; the other L4 units, typical of unit 405
# (not drawn at 1/8 in = 1 ft, where they would not be legible)
PWR_DEV = json.load(open(os.path.join(ROOT, "data", "devices.json")))["power"]
BASIN2 = [d for d in PWR_DEV if d["kind"] == "GFCI" and "between the basins" in d["note"]]
assert len({d["off"] for d in BASIN2}) <= 1, "one mounting height for the receptacles between two basins"
APPL_UNITS = sorted({d["room"] for d in PWR_DEV if d["circuit"].startswith("U-") and d.get("ckt")
                     and d["ckt"] != "Bathroom receptacles"})
assert APPL_UNITS == ["405"], f"the E-204 notes describe the appliance outlets of unit 405 only, not {APPL_UNITS}"
U405 = next(u for u in D.UNITS if u["number"] == "405")
U405_HP = next(c for c in D.unit_branch_circuits(U405) if c["desc"].endswith("(roof)"))
U405_TYP = [u["number"] for u in D.UNITS if u["level"] == U405["level"] and u["number"] not in APPL_UNITS]
# general receptacles of unit 405 within 6 ft of its sink, which devices.py puts on a small-appliance circuit (their
# tags give the circuit numbers)
U405_SINK = sum(1 for d in PWR_DEV if d["room"] == "405" and d["kind"] == "DUP" and
                (d.get("ckt") or "").startswith("Kitchen countertop SA"))
# roof heat pumps (210.8(F), design.py): GFCI on the circuits of 50 A or less
HP_GFCI = "GFCI" in U405_HP["prot"]
E204_NOTES = ([f"UNITS {join(sorted(d['room'] for d in BASIN2)).upper()}: THE BATHROOM GFCI RECEPTACLE BETWEEN THE "
               "TWO BASINS (210.52(D)) IS MOUNTED HORIZONTALLY ABOVE THE BACKSPLASH AND BELOW THE MIRROR, "
               f"+{BASIN2[0]['off'] * 12:.0f} IN TO CENTER. COORDINATE WITH THE VANITY."] if BASIN2 else []) + [
    "UNIT 405 (ENLARGED PLAN): EACH APPLIANCE AND EQUIPMENT CIRCUIT OF U-405 HAS ITS OUTLET OR CONNECTION AT ITS "
    "EQUIPMENT, TAGGED WITH ITS CIRCUIT ON THE ENLARGED PLAN; THE LEVEL 4 PLAN SHOWS THE UNIT 405 OUTLETS WITHOUT "
    "CIRCUIT TAGS. THE ROOF HEAT PUMP IS IN NOTE {HP}. KITCHENETTE: THE ONE WALL COUNTERTOP SPACE IS ABOVE THE "
    "DISHWASHER, WITH A GFCI RECEPTACLE ON EACH SMALL-APPLIANCE CIRCUIT, +44 IN (210.52(B)(3), 210.52(C)(1), (C)(3)); "
    "NONE IS REQUIRED BEHIND THE SINK AND THE COOKTOP OR IN THE 5 IN BETWEEN THEM (210.52(C)(1) AND ITS EXCEPTION). "
    "REFRIGERATOR RECEPTACLE BEHIND THE REFRIGERATOR, +44 IN; DISHWASHER RECEPTACLE (CORD AND PLUG, 422.16(B)(2)) AND "
    "DISPOSER RECEPTACLE IN THE SINK BASE, +12 IN, THE DISPOSER SWITCHED AT THE COUNTER; MICROWAVE/HOOD RECEPTACLE IN "
    "THE CABINET ABOVE THE COOKTOP, +72 IN (422.16(B)(4)); INDUCTION COOKTOP HARDWIRED FROM A JUNCTION BOX IN ITS BASE "
    "CABINET, +18 IN, DISCONNECTED BY ITS U-405 BREAKER WITH A LOCK-OFF THAT STAYS IN PLACE WITHOUT THE LOCK "
    "(422.31(B), 110.25). GFCI PROTECTION AT THE PANEL (GFCI BREAKER; NO AFCI, NYC EC 210.12(A) EXCEPTION NO. 2) FOR "
    "THE REFRIGERATOR, DISPOSER "
    "AND MICROWAVE/HOOD RECEPTACLES"
    + (" AND THE KITCHEN WALL RECEPTACLE ON A SMALL-APPLIANCE CIRCUIT (210.52(B)(1))" if U405_SINK == 1 else
       f" AND THE {U405_SINK} KITCHEN WALL RECEPTACLES ON THE SMALL-APPLIANCE CIRCUITS (210.52(B)(1))" if U405_SINK
       else "")
    + ", WITHIN 6 FT OF THE SINK (210.8(A)(7)), AND FOR THE DISHWASHER (210.8(D)).",
    "UNIT 405 LAUNDRY: THE COMBINATION WASHER/DRYER STANDS IN THE BATHROOM. GFCI WASHER RECEPTACLE (210.52(F)) AND "
    "DRYER RECEPTACLE, NEMA 14-30R (30 A 125/250 V 3-POLE 4-WIRE GROUNDING) ON A 2-POLE 30 A GFCI BREAKER, BEHIND IT, "
    "+44 IN (210.8(A)(1), (A)(10)). CONNECT THE UNIT PER ITS NAMEPLATE.",
    "UNIT 405 EQUIPMENT: WATER HEATER CONNECTION IN A JUNCTION BOX +84 IN IN THE CLOSET OFF THE ENTRY, WHERE THE "
    "PLUMBING MODEL SHOWS THE UNIT'S WATER HEATER (A 0.6 GAL TANKLESS HEATER). THE CIRCUIT IS SIZED FOR THE DESIGN "
    "BASIS, A 50 GAL HEAT-PUMP WATER HEATER WITH A 4.5 KW ELEMENT, 2-POLE 30 A (422.13; CALC-01): CONFIRM THE HEATER "
    "TYPE AND NAMEPLATE WITH PLUMBING BEFORE ROUGH-IN. DISCONNECT: ITS U-405 BREAKER WITH A LOCK-OFF (422.31(B), (C), "
    "110.25). THE AIR HANDLER AND THE ERV ARE NOT IN THE HVAC MODEL: THE AIR HANDLER IS PLACED IN THE CLOSET SOUTH OF "
    "THE SHOWER, WITH A DISCONNECT SWITCH AT THE UNIT, AND THE ERV ABOVE THE BATHROOM CEILING, AS HRU403 AND HRU407 "
    "ARE IN UNITS 403 AND 407; THE ERV IS ON THE SMOKE/CO ALARMS, ERV CIRCUIT WITH THE SMOKE/CO ALARMS OF BOTH STORIES "
    "(FIRE ALARM PLANS).",
    "UNIT 405 LOFT STORY ({LOFTV}, {LOFTAT}): RECEPTACLES ALONG THE WHOLE FLOOR LINE OF THE "
    "LOFT, FROM THE TOP OF THE STAIR ROUND TO IT AGAIN, NO POINT OF IT MORE THAN 6 FT FROM ONE (210.52(A)(1)); WALL "
    "RECEPTACLES +18 IN ABOVE THE LOFT FLOOR. THE GUARD AT THE OPEN EDGE OF THE LOFT IS WALL SPACE (210.52(A)(2)(3)), "
    "SERVED BY FLOOR BOXES 1 FT FROM IT, WITHIN THE 18 IN THAT LETS A FLOOR RECEPTACLE COUNT (210.52(A)(3)). ALL "
    "TAMPER-RESISTANT (406.12), ON AFCI RECEPTACLE CIRCUITS OF THEIR OWN ON U-405 (210.12(A)). {LOFTAS}",
    f"UNIT 405 HEAT PUMP OUTDOOR UNIT, {U405['tons']:.1f} TON: ON THE ROOF (R2), ABOUT 20 FT FROM THE TOP OF THE UNIT "
    f"FEEDER RISER AT THE EAST END OF THE CORRIDORS, ON U-405 CIRCUIT \"{U405_HP['desc'].upper()}\", 2-POLE "
    f"{U405_HP['a']} A, #{U405_HP['wire']} CU, {U405_HP['run_ft']} FT (CALC-01, BRANCH VD); DISCONNECT WITHIN SIGHT OF "
    "THE UNIT (440.14). "
    + ("2-POLE GFCI BREAKER (210.8(F)). " if HP_GFCI else
       f"NO GFCI: 210.8(F) COVERS OUTDOOR OUTLETS ON CIRCUITS OF 50 A OR LESS, AND THIS ONE IS {U405_HP['a']} A. ")
    + "NO ROOF POWER PLAN IS PART OF THIS SET.",
    f"UNITS {join(U405_TYP).upper()}: OUTLETS AND CONNECTIONS FOR THE KITCHENETTE, LAUNDRY, WATER HEATER, AIR "
    "HANDLER AND ERV AS FOR UNIT 405, AT EACH UNIT'S OWN APPLIANCES AND EQUIPMENT AND ON ITS OWN UNIT PANEL (CIRCUITS "
    "ON THE UNIT PANEL SCHEDULES); NOT DRAWN AT 1/8 IN = 1 FT, FOR LEGIBILITY. THE HRU CONNECTIONS ON THIS LEVEL ARE "
    "SHOWN AT THE HRUS OF THE HVAC MODEL. ROOF HEAT PUMPS AS NOTE {HP}, WITH A 2-POLE GFCI BREAKER WHERE THE CIRCUIT "
    "IS 50 A OR LESS (210.8(F))."]
E204_HP = 5 + next(k for k, s_ in enumerate(E204_NOTES) if "HEAT PUMP OUTDOOR UNIT" in s_)
E204_UNIT = 5 + next(k for k, s_ in enumerate(E204_NOTES) if s_.startswith("UNIT 405 (ENLARGED PLAN)"))
E204_TYP = 5 + next(k for k, s_ in enumerate(E204_NOTES) if "AS FOR UNIT 405" in s_)
E204_LOFT = 5 + next(k for k, s_ in enumerate(E204_NOTES) if s_.startswith("UNIT 405 LOFT STORY"))
E204_NOTES = "".join(f"\n{5 + k}. {s_}" for k, s_ in enumerate(E204_NOTES)).replace("{HP}", str(E204_HP))
# power note 4: dwelling-unit outlets and connections are drawn on the power plans of their level (E-204: level 4,
# unit 405 in full) and the loft story of unit 405 on E-204.3 (level 5): a unit is drawn where a power view of its
# level takes in its room, a loft where lofts.py draws it (lofts.DRAWN) and a power view of its level takes in its
# floor. The units on the levels with no unit drawn are on no power plan; the loft stories above the drawn level that
# are not drawn (the loft smoke/CO alarms of devices.py name them) are laid out as the drawn one, and the note says so
import lofts as LF  # noqa: E402


def on_plan(kind, level, x, y):
    """The plan views of `kind` that show `level` and take in plan point (x, y): their keys."""
    return [v["name"].split()[0] for v in VIEWS if v["kind"] == kind and level in view_levels(v) and
            v["crop"][0] <= x <= v["crop"][2] and v["crop"][1] <= y <= v["crop"][3]]


UNIT_LV = sorted({u["level"] for u in D.UNITS}, key=LEVEL_ORDER.index)
DRAWN_LV = [lv for lv in UNIT_LV if any(on_plan("pwr", lv, *D.ROOMS[u["number"]]["pt"][:2]) for u in D.UNITS
                                        if u["level"] == lv)]
assert DRAWN_LV == [U405["level"]], "power note 4 is written for one drawn unit level"
UNDRAWN_LV = [lv for lv in UNIT_LV if lv not in DRAWN_LV]
LOFT_UP = {}
for f in FA:
    m = re.search(r"loft story, unit (\d+)", f["note"])
    if f["kind"] == "SCO" and m and next(u for u in D.UNITS if u["number"] == m.group(1))["level"] in DRAWN_LV:
        LOFT_UP.setdefault(f["level"], set()).add(m.group(1))
LOFT_DRAWN = sorted(n for us in LOFT_UP.values() for n in us
                    if n in LF.DRAWN and on_plan("pwr", LF.FLOORS[n]["level"], *LF.at_line(n, 0.0)[:2]))
LOFT_AS = sorted(n for us in LOFT_UP.values() for n in us if n not in LOFT_DRAWN)
assert LOFT_DRAWN == ["405"], f"power note 4 and the loft notes are written for the loft of unit 405: {LOFT_DRAWN}"
# the views of that loft (E-104.3, E-204.3) and where its floor is
LOFT_F = LF.FLOORS["405"]
LOFT_VIEW, LOFT_VIEW_L = (on_plan(k, LOFT_F["level"], *LF.at_line("405", 0.0)[:2])[0] for k in ("pwr", "ltg"))
LOFT_AT = f"ITS FLOOR {ft_in(-LOFT_F['off'])} BELOW LEVEL {LOFT_F['level'][1:]}"
AS_405 = (f"THE LOFT {'STORIES OF UNITS' if len(LOFT_AS) > 1 else 'STORY OF UNIT'} {join(LOFT_AS)} AS THAT OF UNIT "
          "405") if LOFT_AS else ""
NO_PWR = ([f"THE UNITS ON LEVEL{'S' * (len(UNDRAWN_LV) > 1)} {join([lv[1:] for lv in UNDRAWN_LV])}"]
          if UNDRAWN_LV else [])
PWR_NOTE4 = (
    "4. EQUIPMENT CONNECTIONS: HOUSE AND TENANT EQUIPMENT ON THE EQUIPMENT CONNECTION SCHEDULE E-601; THE CIRCUITS OF "
    f"EVERY DWELLING UNIT ON THE UNIT PANEL SCHEDULES. THE OUTLETS AND CONNECTIONS OF THE LEVEL "
    f"{U405['level'][1:]} UNITS ARE ON E-204 (UNIT 405 IN FULL, E-204 NOTE {E204_UNIT}, ITS LOFT STORY ON {LOFT_VIEW}, "
    f"E-204 NOTE {E204_LOFT}; THE APPLIANCE AND EQUIPMENT OUTLETS OF THE OTHER UNITS PER E-204 NOTE {E204_TYP}"
    + (f"; {AS_405}" if AS_405 else "") + ")"
    + (f"; NO POWER PLAN IN THIS SET SHOWS {', OR '.join(NO_PWR)}" if NO_PWR else "")
    + ". VERIFY NAMEPLATE DATA WITH APPROVED SUBMITTALS BEFORE ROUGH-IN.").upper()
# E-401 note 5: the electrical room's luminaire type and its control (lighting.json; lighting.py keeps a type with an
# integral sensor out of a room whose lighting is switched by hand)
P05_LTG = next(sp for sp in LT["spaces"] if sp["number"] == "P05")
assert P05_LTG["controls"].startswith("manual switch"), "E-401 note 5: P05's lighting is on a manual switch"
# lighting note 2: the electrical rooms on a manual switch (lighting.py EQ_ROOM_CONTROLS; place.py checks every house
# electrical room that holds a panel)
MAN_SW = [sp["number"] for sp in LT["spaces"] if sp["controls"].startswith("manual switch")]
MAN_NOTE = (f"ELECTRICAL ROOM{'S' if len(MAN_SW) > 1 else ''} {join(MAN_SW).upper()}: MANUAL SWITCH, NO "
            "AUTOMATIC SHUTOFF (NEC 110.26(D); C405.2 EXCEPTION 1). " if MAN_SW else "")
# power note 2: Class A GFCI protection for the appliances of NEC 2020 422.5(A) in the design (panels.py GFCI_422, the
# circuit notes): item 6, the sump/ejector pump control panel on MP-H, and item 7, the cafe dishwasher K5 on KP-101 (one
# line in the 13.6 in note block of E-203: 183 characters or fewer)
G422 = sorted(re.match(r"Class A GFCI, 422\.5\(A\)\((\d)\)", c["note"]).group(1) + " " + c["desc"].split()[0]
              for p in PAN["panels"] for c in p["circuits"] if c["note"].startswith("Class A GFCI, 422.5(A)"))
assert G422 == ["6 Sump", "7 K5"], f"power note 2 names the sump pumps and the dishwasher K5, not {G422}"
NOTES = {
    "E-001": [(22.4, 28.2, CRIT, "3/32", 12.6), (22.4, 15.6, CODES, "3/32", 12.6)],
    "ltg": "LIGHTING NOTES\n1. LUMINAIRE TYPES, LUMENS, WATTS AND EFFICACY: SEE LIGHTING FIXTURE SCHEDULE ON E-601; IES FILES "
           "SNW-<TYPE>.IES (RVT-01).\n2. CONTROLS PER NYCECC C405.2: OCCUPANCY / VACANCY SENSORS, TIME SWITCH, 0-10 V "
           f"DIMMING, NETWORKED ROOM CONTROLLERS AT LV STATIONS. {MAN_NOTE}{DL_NOTE} DEMAND-RESPONSIVE CONTROL "
           "(C405.2.8): "
           "GENERAL LIGHTING IN THE OFFICES (301, 401, 501) AND RETAIL "
           "(105, 108, 109) DIMS TO 80 % OR LESS WITHIN 15 MIN ON A UTILITY DEMAND-RESPONSE SIGNAL.\n3. SHADED "
           f"LUMINAIRES ARE FED FROM LP-EM (CENTRAL INVERTER ELI-1): {em_text(True)}. "
           f"{exit_text(True)}, ON LP-EM (BC 1013.1, 1013.5). MINIMUM 1 FC AVERAGE, 0.1 FC AT ANY POINT ALONG THE EGRESS "
           "PATH, 40:1 MAX/MIN (BC 1008.3.5); SEE LTG-01.\n4. LUMINAIRE TAGS SHOW THE TYPE. ONE PANEL/CIRCUIT LABEL "
           "SERVES ALL LUMINAIRES OF THE SAME TYPE AND SHADING IN A ROOM; WHERE THEY ARE ON MORE THAN ONE CIRCUIT, AND "
           "OUTSIDE ROOMS, EACH LUMINAIRE IS LABELED. HOMERUNS AND BRANCH WIRING NOT SHOWN (MODEL CIRCUITS DRIVE THE "
           "PANEL SCHEDULES).",
    "pwr": "POWER NOTES\n1. DEVICE TAGS SHOW PANEL-CIRCUIT FROM THE MODEL CIRCUITS; SEE PANEL SCHEDULES E-601 TO E-610.\n"
           "2. GFCI PROTECTION PER 210.8 (KITCHENS, BATHROOMS, GARAGE, OUTDOORS, WITHIN 6 FT OF SINKS) AND 422.5(A) "
           "(CLASS A: DISHWASHER K5, SUMP PUMPS); AFCI PER 210.12 IN DWELLING UNITS.\n3. CONTROLLED "
           "RECEPTACLES: AT LEAST 50 % OF 125 V 15/20 A RECEPTACLES IN PRIVATE OFFICES, "
           "OPEN OFFICES AND CONFERENCE ROOMS, AUTOMATICALLY CONTROLLED AND MARKED (NYCECC C405.13, NEC 406.3(E)).\n"
           + PWR_NOTE4,
    "E-301": "FIRE ALARM NOTES\n1. GOVERNING REQUIREMENT: NYC BC 907.2.9 (GROUP R-2 WITH MORE THAN 16 DWELLING UNITS AND UNITS "
             "THREE OR MORE STORIES ABOVE THE LOWEST LEVEL OF EXIT DISCHARGE). NYC BC 907.2.9 REQUIRES A FIRE ALARM SYSTEM "
             "WITHOUT OCCUPANT NOTIFICATION APPLIANCES IN R-2, TRANSMITTING TO AN APPROVED CENTRAL STATION.\n"
             "2. MANUAL FIRE ALARM BOXES: NOT PROVIDED; 907.2 EXCEPTION 2 (R-2) UNLESS THE FIRE DEPARTMENT REQUIRES THEM.\n"
             "3. SMOKE DETECTORS IN EVERY ELECTRICAL, MECHANICAL AND TELEPHONE ROOM, THE ELEVATOR MACHINE ROOMS AND THE "
             "ELEVATOR LOBBIES, AND AT THE FACP AND THE NPS (907.4.1); DUCT DETECTORS PER NYC MC 606 (E-304). "
             + fa_recall_text() + " " + fa_machine_text() + "\n"
             "4. SPRINKLER WATERFLOW AND VALVE TAMPER SUPERVISED BY THE FACP (903.4); EXTERIOR WATERFLOW BELL AT THE FDC.\n"
             "5. GROUP B, M AND A-2 PORTIONS ARE BELOW THEIR 907.2 THRESHOLDS (OCCUPANT LOAD, FIRE AREA), SO NO "
             "SEPARATE SYSTEMS ARE TRIGGERED.\n6. " + SCO_NOTE + SCO_20 + "\n7. " + CO_NOTE + "\n8. FACP AND NPS POWER: DEDICATED BRANCH CIRCUIT FROM THE FIRE ALARM METER AND "
             "FUSED SWITCH AHEAD OF THE SERVICE MAIN (E-501; NYC EC 760.41(A)(1)); SWITCH PAINTED RED, LOCKED ON AND MARKED "
             "FIRE ALARM CIRCUIT (NYC EC 760.41(D)(2), (E)). " + nac_text() + " BATTERIES (IN THE FACP AND IN THE NPS) "
             "SIZED FOR 24 H "
             "SUPERVISORY FOLLOWED BY 15 MIN AT FULL LOAD (NYC EC 760.41(C)(2); 760.121(B)), FULL LOAD INCLUDING THE "
             "NAC CURRENTS ABOVE: THE AMBER CO VISUAL APPLIANCES, THE CO SOUNDER BASES ON THEIR NACS AND THE FDC "
             "WATERFLOW BELL. THE CO DETECTION IS ON THIS "
             "COMBINATION (FIRE) SYSTEM, SO NFPA 720 4.5.6.2.3 ALSO APPLIES (4.5.6.2.1). THE 15 MIN IS MORE THAN THE "
             "5 MIN OF ALARM THAT ITS EXCEPTION ALLOWS IN PLACE OF 12 H: THE CENTRAL STATION OF NOTE 1 MONITORS THE "
             "SYSTEM AND ACTS ON A CO ALARM SIGNAL AS NFPA 720 7.2.2 REQUIRES.",
    "E-401": "ELECTRICAL ROOM NOTES (P05)\n1. WORKING SPACE (110.26(A)): 120/208 V EQUIPMENT IS 0-150 V TO GROUND, SO 3 FT "
             "DEPTH FOR CONDITIONS 1, 2 AND 3; WIDTH THE GREATER OF 30 IN OR THE EQUIPMENT; HEIGHT FROM THE FLOOR TO "
             "6.5 FT OR TO THE TOP OF THE EQUIPMENT ON ITS PAD, WHICHEVER IS GREATER (110.26(A)(3)): "
             f"{WS_HEIGHTS}. DASHED ZONES SHOW EACH WORKING "
             "SPACE.\n2. LARGE EQUIPMENT (110.26(C)(2)): MSB IS 2500 A AND "
             "OVER 6 FT WIDE. A SINGLE ENTRANCE IS USED UNDER 110.26(C)(2)(b): THE WORKING SPACE IN FRONT OF THE MSB IS "
             "DOUBLED TO 6 FT, AND THE ENTRANCE IS NOT LESS THAN 3 FT FROM THE EQUIPMENT.\n3. PERSONNEL DOOR (110.26(C)(3)): "
             "EQUIPMENT 800 A AND ABOVE IS WITHIN 25 FT OF THE DOOR. THE ARCHITECTURAL MODEL SHOWS DOOR P05 SWINGING INTO "
             "THE ROOM; IT MUST OPEN OUTWARD WITH LISTED PANIC HARDWARE (RFI-01, COORD-01).\n4. DEDICATED ELECTRICAL SPACE "
             "(110.26(E)): NO DUCTS, PIPES OR EQUIPMENT FOREIGN TO THE ELECTRICAL INSTALLATION FROM THE FLOOR TO 6 FT ABOVE "
             "THE EQUIPMENT OR TO THE STRUCTURAL CEILING; SEE COORD-01 FOR THE MODEL CHECK.\n5. ILLUMINATION OF WORKING "
             f"SPACES (110.26(D)) BY TYPE {P05_LTG['type']} LUMINAIRES (NO INTEGRAL SENSOR) ON A MANUAL SWITCH; NOT "
             "CONTROLLED BY AUTOMATIC MEANS ONLY.\n6. MSB, HDP, MC-R AND MC-C ARE "
             "FLOOR-STANDING ON 4 IN HOUSEKEEPING PADS; LP-H AND MP-H WALL-MOUNTED, TOP BREAKER HANDLE NOT OVER 6'-7\" "
             "(240.24(A)).\n7. FA-SW (OUTLINE ONLY, NOT IN THE MODEL): FIRE ALARM METER AND 30 A FUSED SWITCH, CLASS J "
             "FUSES, 200 kA, SERVICE EQUIPMENT AHEAD OF THE MAIN (230.82(5); E-501), WALL-MOUNTED BETWEEN MSB AND HDP AND "
             "GROUPED WITH THE MSB (230.72(A)), HANDLE NOT OVER 6'-7\"; WORKING SPACE AS NOTE 1. THE CON EDISON SERVICE "
             "END BOX AND CT COMPARTMENT ARE THE SERVICE SECTION OF THE MSB LINEUP. THE DAS (ENERGY MONITORING, E-501) "
             "IS WALL-MOUNTED IN P05 CLEAR OF ALL WORKING AND DEDICATED SPACES.",
    "E-501": ("ONE-LINE NOTES\n1. AVAILABLE FAULT CURRENT: 200 kA SYMMETRICAL AT THE SERVICE TERMINATION, CON EDISON EO-2080 "
             "NETWORK DESIGN VALUE. VALUES AT EACH BUS ARE POINT-TO-POINT RESULTS FROM CALC-01 (FAULT SHEET) AND SET "
             "THE EQUIPMENT RATINGS SHOWN (110.9, 110.10). MARK THE SERVICE EQUIPMENT WITH THE AVAILABLE FAULT CURRENT AND "
             "DATE (110.24).\n2. SELECTIVE COORDINATION IS REQUIRED FOR THE EMERGENCY SYSTEM (700.32). THE ELI-1 INPUT "
             "DEVICE IS A NON-AUTOMATIC SWITCH; ITS OVERCURRENT DEVICE IS THE {EI} A CLASS J FUSE IN HDP. PAIRS: {HF} A "
             "CLASS L HDP FEEDER FUSES OVER THE {EI} A CLASS J ELI-1 INPUT FUSE; {EI} A CLASS J INPUT FUSE (NORMAL "
             "OPERATION) OVER THE {EB} A CLASS J LP-EM BRANCH FUSES; {EO} A CLASS J ELI-1 OUTPUT FUSE OVER THE {EB} A "
             "CLASS J LP-EM BRANCH FUSES. SELECTIVE COORDINATION IS ALSO REQUIRED FOR THE ELEVATORS, TWO DRIVING-MACHINE "
             "DISCONNECTS ON ONE SOURCE (620.62): {EF} A CLASS J ELEVATOR FUSES UNDER THE {HF} A CLASS L HDP FUSES AND THE "
             "{SF} A CLASS L SERVICE FUSES. FUSE RATIOS AT OR ABOVE THE MANUFACTURER'S SELECTIVITY RATIOS, DOCUMENTED IN "
             "CALC-01 (COORDINATION SHEET, TCC.PNG). THE NORMAL SYSTEM WAS CHECKED THE SAME WAY. FINAL SETTINGS BY THE "
             "SWITCHBOARD MANUFACTURER'S STUDY.\n3. ARC-FLASH LABELS PER 110.16(B) ON THE MSB AND HDP. ARC ENERGY "
             "REDUCTION FOR THE {SF} A SERVICE FUSES (240.67): DOCUMENTATION IN THE SWITCHBOARD SUBMITTAL (240.67(A)) AND "
             "AN ACTIVE ARC-FLASH MITIGATION SYSTEM SET BELOW THE AVAILABLE ARCING CURRENT, TRIPPING THE SHUNT-TRIP MAIN "
             "SWITCH (240.67(B)(3)), PERFORMANCE TESTED AT INSTALLATION (240.67(C)).\n4. SURGE PROTECTIVE DEVICE TYPE 2 AT THE MSB (230.67 FOR DWELLING "
             "UNIT SERVICES).\n5. CONDUCTORS: COPPER, 75 C. EGC SIZES PER 250.122, INCREASED WITH UPSIZED PHASE "
             "CONDUCTORS.\n6. METERING: CON EDISON REVENUE METERS FOR {NU} UNITS (MC-R), {NT} TENANTS (MC-C) AND THE "
             "HOUSE (CT METER ON THE HDP FEEDER, CTS IN THE MSB). " + MON_TXT.upper()).replace(
                 "{EF}", str(DES["elev_fuse"])).replace("{HF}", str(FEED["HDP"]["ocpd"])).replace(
                 "{SF}", str(DES["service_ocpd"])).replace("{EI}", str(FEED["ELI-1"]["ocpd"])).replace(
                 "{EO}", str(ELI_OUT)).replace("{EB}", str(EM_BR)).replace("{NU}", str(len(DES["units"]))).replace(
                 "{NT}", str(len(DES["tenants"]))),
    # fixture schedule note beside the fixture schedule, left of the panel schedules (b5_sheets)
    "E-601": [(21.4, 7.4, "PANEL SCHEDULE NOTES\n1. PANEL SCHEDULES (E-601 TO E-610) ARE REVIT PANEL SCHEDULE VIEWS OF "
               "THE MODEL CIRCUITS. {OVER}\n2. SERVICE AND FEEDER SIZES USE THE DEMAND LOADS IN CALC-01: NEC 220.82 "
               "FOR EACH DWELLING UNIT FEEDER, 220.84 FOR THE {NDU} UNITS ON MC-R AND IN THE SERVICE, 220.56 FOR THE "
               "RESTAURANT KITCHEN, 25 % OF THE LARGEST MOTOR (430.24), EV CHARGING AT 125 % (625.42). SERVICE DEMAND "
               "{SVC}.\n3. UNIT PANELS U-xxx: 120/208 V 1-PHASE 3-WIRE FROM THE NETWORK SERVICE; APPLIANCE LOADS PER "
               "UNIT ON THEIR OWN SCHEDULES.".replace("{OVER}", over_main_text()).replace(
                   "{NDU}", str(DES["n_du"])).replace(
                   "{SVC}", f"{D.SERVICE_VA / 1000:.0f} KVA, {D.SERVICE_A:,.0f} A ON THE {D.SVC_OCPD:,} A MAIN"),
               "3/32", 13.6)] + [(12.5, 28.2, n, "3/32", 7.8) for n in [fixture_note()] if n],
    "E-701": "GROUNDING NOTES\n1. ONE GROUNDING ELECTRODE SYSTEM FOR THE BUILDING (250.50, 250.58). NO SEPARATELY DERIVED "
             "SYSTEMS.\n2. TEST THE ELECTRODE SYSTEM AND REPORT THE RESISTANCE; A SUPPLEMENTAL ELECTRODE IS NOT REQUIRED FOR "
             "A CONCRETE-ENCASED ELECTRODE.\nRISER NOTES R1-R6: SEE DETAIL 1. MOUNTING HEIGHT NOTES: SEE DETAIL 2.",
}
E204_NOTES = E204_NOTES.replace("{LOFTV}", LOFT_VIEW).replace("{LOFTAT}", LOFT_AT).replace(
    "{LOFTAS}", f"{AS_405}, ON {join([f'U-{n}' for n in LOFT_AS])}." if AS_405 else "")
NOTES["E-204"] = NOTES["pwr"] + E204_NOTES          # the power notes, then the dwelling-unit notes of E-204


def note_kind(sheet):
    """The NOTES entry of a sheet (b5_sheets.py picks it the same way): the sheet's own, else its kind's."""
    if sheet in NOTES:
        return sheet
    return "ltg" if sheet.startswith("E-1") else "pwr" if sheet.startswith("E-2") else sheet


if TRK_NOTE:
    NOTES["ltg"] += "\n" + TRK_NOTE


def ceilings_note():
    """Lighting note: every room the architectural model gives no ceiling is open to the structure, as the model shows
    it (no ceiling is added for the lighting): how its luminaires and ceiling devices are mounted (LTG-01 Mounting
    heights); the clearance every luminaire, ceiling device and high box keeps from the linked HVAC and plumbing
    (overhead.MEP_CLEAR, MEP_HIGH) and how it gets it (lighting.py HANG_DROP, HEADROOM, MEP_REACH, the exit signs; the
    devices move in plan: overhead.on_ceiling, place.py); the dwelling unit pendants of the two-story spaces
    (lighting.json units 'on')."""
    import lighting as L
    import overhead as OH
    pend = sorted(u["number"] for u in LT["units"] if any(o.startswith("pendant") for o in u.get("on", [])))
    chain = [t["tag"] for t in LUMS if t["mount"] == "chain-hung"]      # the garage's D and the back-of-house D1
    # the pendant types of the spaces (C, D2, H), and those on aircraft cable of a room of their own (the kitchen's
    # D2, luminaires.json desc)
    hung = [t["tag"] for t in LUMS if t["mount"] == "pendant" and any(sp["type"] == t["tag"] for sp in LT["spaces"])]
    cable = [(t["tag"], sp) for t in LUMS if t["mount"] == "pendant" and "aircraft cable" in t["desc"]
             for sp in LT["spaces"] if sp["type"] == t["tag"]]
    # the rooms lit from their wall, open to the structure (lighting.py POCKET_ROOMS wall: service passage 102A)
    wl = [f"{sp['name']} {sp['number']}" for sp in LT["spaces"] if (sp.get("pocket") or {}).get("wall")]
    out = ("CEILINGS (LTG-01): EVERY ROOM WITHOUT A CEILING IN THE MODEL IS OPEN TO THE STRUCTURE, AS THE "
           f"ARCHITECTURAL MODEL SHOWS IT: ITS LUMINAIRES ARE PENDANT (TYPE{'S' if len(hung) > 1 else ''} "
           f"{sheet_case(join(hung))}" + "".join(
               f"; {t} IN {sheet_case(sp['name'] + ' ' + sp['number'])} ON AIRCRAFT CABLE" for t, sp in cable) +
           f"), CHAIN-HUNG (TYPE{'S' if len(chain) > 1 else ''} {sheet_case(join(chain))}), ON TRACK, "
           + (f"SURFACE-MOUNTED ON THE DECK BETWEEN THE JOISTS, OR ON THE WALL AS IN THE STAIRS ({sheet_case(join(wl))})"
              if wl else "OR SURFACE-MOUNTED ON THE DECK BETWEEN THE JOISTS") +
           ", AT THE HEIGHTS IN LTG-01, AND ITS OCCUPANCY SENSORS, "
           "PHOTOSENSORS AND SMOKE AND HEAT DETECTORS ARE ON THE DECK OR SLAB BETWEEN THE BEAMS AND JOISTS. EVERY "
           f"LUMINAIRE AND CEILING DEVICE, AND EVERY BOX OR DEVICE {OH.MEP_HIGH:.0f} FT OR MORE ABOVE ITS FLOOR, "
           f"CLEARS THE DUCTS, PIPES AND EQUIPMENT OF THE LINKED HVAC AND PLUMBING MODELS BY {OH.MEP_CLEAR * 12:.0f} "
           f"IN: A HUNG OR WALL LUMINAIRE GOES UP TO {L.HANG_DROP * 12:.0f} IN LOWER AND A TRACK RUN LOWER ON ITS "
           f"STEMS, NEVER WITH ITS BOTTOM UNDER {ft_in(L.HEADROOM)} ABOVE THE FLOOR (84 IN HEADROOM, BC 1003.3.1), OR "
           f"MOVES UP TO {L.MEP_REACH:.0f} FT IN PLAN; AN EXIT SIGN STAYS OVER THE HEAD OF ITS DOOR, HIGHER ON THE "
           "WALL OR HUNG FROM THE STRUCTURE; A CEILING DEVICE OR BOX MOVES IN PLAN. LTG-01 LISTS EACH. SUPPORTS GO TO "
           "THE STRUCTURE, NOT TO A DUCT OR PIPE.")
    if pend:
        out += (f" IN THE TWO-STORY SPACES OF UNIT{'S' if len(pend) > 1 else ''} {sheet_case(join(pend))}, TYPE L "
                f"HANGS AS A PENDANT {ft_in(L.UNIT_MH)} ABOVE THE FLOOR.")
    return out


NOTES["ltg"] += f"\n{NOTES['ltg'].count(chr(10)) + 1}. " + ceilings_note()


def kitchen_ltg_note(n):
    """Lighting note n of E-102, the lighting plan of cafe kitchen 102 (lighting.py KITCHEN): its luminaires and how
    they meet NYC Health Code Article 81 zone by zone (lighting.json spaces 'kitchen', LTG-01), what the hood's own
    lights must do over the cook line, the lighting power, the exposed structure the results take (lighting.OPEN_RHO:
    unpainted, so they do not depend on its finish) and the RFI to the architect on that finish (lighting.KITCHEN_RFI,
    COORD-01)."""
    import lighting as L
    sp = next(s for s in LT["spaces"] if s["number"] == L.KITCHEN)
    k = sp["kitchen"]
    prep = [z for z in k["zones"] if z["kind"] == "prep"]
    wash = [z for z in k["zones"] if z["kind"] in ("wash", "rest")]
    assert prep and wash and all(z["ok"] for z in k["zones"]), "kitchen 102 short of 81.19(a)"
    assert {z["need"] for z in prep} == {50.0} and {(z["need"], z["wp"]) for z in wash} == {(20.0, 2.5)}, \
        "the kitchen note is written for 50 fc at the prep surfaces and 20 fc at 30 in elsewhere (81.19(a))"
    deck = sp["to_deck"]
    # written in capitals as it prints, the paragraphs of the Health Code in its own lower case: 81.19(b)
    return (
        f"{n}. CAFE KITCHEN {sp['number']} (NYC HEALTH CODE ARTICLE 81; LTG-01): {sp['count']} TYPE {sp['type']} "
        "VAPOR-TIGHT LUMINAIRES, GASKETED, SHIELDED AND ENCASED (AN IMPACT-RESISTANT LENS SEALED WITH END CAPS, "
        "81.19(b)), SMOOTH AND EASILY CLEANABLE (81.17(e)(3)), ON AIRCRAFT CABLE FROM THE STRUCTURE UNDER THE "
        f"DUCTWORK, {ft_in(sp['mount_ft'])} ABOVE THE FLOOR, IN ROWS OVER THE FRONT EDGES OF THE COUNTERS. EVERY PREP "
        f"COUNTER GETS AT LEAST 50 FC AT {ft_in(prep[0]['wp'])} (81.19(a)(1)): "
        f"{min(z['min'] for z in prep):.1f} FC MINIMUM, {min(z['avg'] for z in prep):.1f} TO "
        f"{max(z['avg'] for z in prep):.1f} FC AVERAGE, MAX/MIN {max(z['max_min'] for z in prep):.1f} OR LESS; THE "
        "POT SINK AND THE OTHER WARE AND HAND WASHING AND STORAGE AREAS (81.19(a)(2)), AND THE AISLES, AT LEAST 20 FC "
        f"30 IN ABOVE THE FLOOR: {min(z['min'] for z in wash):.1f} FC MINIMUM. THE TYPE I HOOD OVER THE COOK LINE (THE WEST "
        "ALCOVE, E-202.4) HAS ITS OWN LIGHTS, BY THE HOOD MANUFACTURER AND LISTED WITH THE HOOD FOR USE IN IT, "
        "SHIELDED AND ENCASED (81.19(b)). THEY GIVE AT LEAST 50 FC AT THE COOKING SURFACES OF K1 TO K4 (81.19(a)(1)), "
        "SHOWN BY PHOTOMETRY IN THE HOOD SUBMITTAL, AND ARE NOT LIGHTING POWER (NYCECC C405.3.1 ITEM 8). NO GENERAL "
        f"LUMINAIRE IS WITHIN {k['hood_clear'] * 12:.0f} IN OF THE HOOD (THE NEAREST {k['hood_gap']:.1f} FT), AND THE "
        f"HOOD AREA IS LEFT OUT OF THE CALCULATION. {sp['watts']:.0f} W, {sp['lpd']:.2f} W/FT2 AGAINST "
        f"{sp['lpd_allow']:.2f} W/FT2 (FOOD PREPARATION AREA). THE ROOM IS OPEN TO THE STRUCTURE AS THE ARCHITECT "
        "SHOWS IT. THE RESULTS TAKE THE EXPOSED DECK, JOISTS, DUCTS AND PIPES AS THEY COME, UNPAINTED, "
        f"{deck['rho'][0] * 100:.0f} % REFLECTANCE; THE LIGHT-COLORED FINISH OF 81.17(e)(2) ONLY ADDS LIGHT, SO THEY "
        f"DO NOT DEPEND ON IT. THAT FINISH IS {L.KITCHEN_RFI} TO THE ARCHITECT (COORD-01). THE LUMINAIRES HANG UNDER "
        "THE DUCTWORK EITHER WAY.")


# E-102, the street level plans with the kitchen: the lighting notes and the kitchen note
NOTES["E-102"] = NOTES["ltg"] + "\n" + kitchen_ltg_note(NOTES["ltg"].count(chr(10)) + 1)
# E-104: the lighting notes and one on the loft story of unit 405 (E-104.3)
LOFT_LTG = next(u for u in LT["units"] if u["number"] == "405")
LOFT_MH = {round(m[1] - LOFT_F["off"], 3) for m, st in zip(LOFT_LTG["mount"], LOFT_LTG["story"]) if st == "loft"}
assert len(LOFT_MH) == 1, "the loft luminaires of unit 405 are all at one height"
# what they are on (lighting.py unit_mount): the ceiling over the loft, else the deck
LOFT_ON = {o.startswith("ceiling ") for o, st in zip(LOFT_LTG["on"], LOFT_LTG["story"]) if st == "loft"}
assert len(LOFT_ON) == 1, "the loft luminaires of unit 405 are all on a ceiling or all on the deck"
# the luminaires of the story below on the loft and stair circuit (lighting.py unit_layout: stair, stair_fc)
LOFT_BELOW = [i for i in LOFT_LTG["stair"] if LOFT_LTG["story"][i] == "unit"]
assert len(LOFT_BELOW) == 1, "E-104 note 6 is written for one luminaire of the story below on the loft stair circuit"
NOTES["E-104"] = NOTES["ltg"] + (
    f"\n{NOTES['ltg'].count(chr(10)) + 1}. UNIT 405 LOFT STORY ({LOFT_VIEW_L}, {LOFT_AT}): "
    f"{LOFT_LTG['story'].count('loft')} TYPE L LUMINAIRES ON THE {'CEILING' if LOFT_ON.pop() else 'DECK'} OVER "
    f"THE LOFT, {ft_in(LOFT_MH.pop())} ABOVE ITS FLOOR, ONE OVER THE "
    "STAIR LANDING. THEY AND THE LUMINAIRE OF THE STORY BELOW NEAR THE FOOT OF THE STAIR (E-104.2) ARE ON A U-405 "
    "CIRCUIT OF THEIR OWN. A MULTI-LOCATION DIMMER PAIR AT THE TOP AND THE FOOT OF THE STAIR CONTROLS THE CIRCUIT. "
    "EACH DIMMER DIMS OVER THE FULL RANGE (210.70(A)(2)(3), (4)). AT FULL OUTPUT EVERY TREAD HAS "
    f"{min(LOFT_LTG['stair_fc']):.1f} FC OR MORE (1 FC REQUIRED, BC 1205.3.3; LTG-01). THE REST OF THE STORY BELOW IS "
    "ON THE DIMMER AT THE ENTRY. NO LUMINAIRE OF THE STORY BELOW IS OVER THE STAIR."
    + (f" THE LOFT {'STORIES AND STAIRS OF UNITS' if len(LOFT_AS) > 1 else 'STORY AND STAIR OF UNIT'} {join(LOFT_AS)} "
       f"AS THOSE OF UNIT 405, ON {join([f'U-{n}' for n in LOFT_AS])}." if LOFT_AS else ""))
NOTES["E-301"] += "\n" + fa_plans_note()
# The kitchen hood (design.HOOD): its notes refer to each other by number. E-202: the power notes, the kitchen note
# (kitchen_note), then the hood note (hood_note) and the KP-101 note; E-301: the hood's fire-extinguishing system on the
# fire alarm system, after the notes above (hood_fa_note), where devices.json has its monitor module (MM).
HOOD_PWR_N = 2 + len(re.findall(r"^\d+\. ", NOTES["pwr"], re.M))
HOOD_MM = [f for f in FA if f["kind"] == "MM"]
HOOD_FA_N = 1 + len(re.findall(r"^\d+\. ", NOTES["E-301"], re.M)) if HOOD_MM else None


def k_tag(word):
    """The tag of the kitchen load (design.KITCHEN, KITCHEN_OTHER) whose description has word in it."""
    return next(k[0] for k in D.KITCHEN + D.KITCHEN_OTHER if word in k[1])


def hood_fa_note(n):
    """E-301 note on the kitchen hood's fire-extinguishing system: monitored by the building fire alarm system, a
    discharge an alarm signal; the hood's own interlocks are E-202's (hood_note)."""
    assert len(HOOD_MM) == 1, "the E-301 hood note is written for one monitor module"
    return (f"{n}. KITCHEN HOOD FIRE-EXTINGUISHING SYSTEM, CAFE KITCHEN 102: MONITORED BY THE BUILDING FIRE ALARM SYSTEM "
            "(NYC FC 904.3.5: WHERE A BUILDING FIRE ALARM SYSTEM IS INSTALLED, EVERY INDOOR FIRE-EXTINGUISHING SYSTEM "
            "BUT A DOMESTIC COOKING ONE; BC 904.3.5, 907.4.4). AN ADDRESSABLE MONITOR MODULE (MM, ON "
            f"{FA_SHEET[HOOD_MM[0]['level']]}) ON THE SLC, ON THE WALL OVER THE SYSTEM'S RELEASE CABINET, IS WIRED TO A "
            "RELEASE SWITCH IN THE CABINET. A DISCHARGE IS AN ALARM SIGNAL: AN AUTOMATIC FIRE-EXTINGUISHING SYSTEM "
            "ACTIVATES THE FIRE ALARM SYSTEM (BC 907.5 ITEM 4; NFPA 72, 2016 EDITION AS MODIFIED BY BC APPENDIX Q). IT "
            "IS ANNUNCIATED AT THE FACP AND THE ANNUNCIATOR AND TRANSMITTED TO THE CENTRAL STATION OF NOTE 1, WITHOUT "
            "OCCUPANT NOTIFICATION (BC 907.2.9; 907.5 EXCEPTION). THE HOOD'S OWN INTERLOCKS DO NOT DEPEND ON THE FIRE "
            "ALARM SYSTEM: ON A DISCHARGE THE HOOD CONTROL PANEL TRIPS THE COOK LINE'S SHUNT-TRIP BREAKERS, KEEPS "
            f"EXHAUST FAN {k_tag('exhaust fan')} RUNNING AND STOPS MAKE-UP AIR UNIT {k_tag('Make-up air')} (E-202 "
            f"NOTE {HOOD_PWR_N}).")


if HOOD_MM:
    NOTES["E-301"] += "\n" + hood_fa_note(HOOD_FA_N)
    RISER_NOTE[2] += (" MM = MONITOR MODULE ON A RELEASE SWITCH OF THE KITCHEN HOOD FIRE-EXTINGUISHING SYSTEM IN CAFE "
                      "KITCHEN 102: A DISCHARGE IS AN ALARM SIGNAL (FC 904.3.5; BC 907.4.4, 907.5; E-301 NOTE "
                      f"{HOOD_FA_N}).")
# the other fire alarm plan sheets: a short note block each (fa_sheet_note), placed by NOTE_POS
for _s in dict.fromkeys(v["sheet"] for v in VIEWS if v["kind"] == "fa"):
    if _s != "E-301":
        NOTES[_s] = fa_sheet_note(_s)


def kitchen_devices():
    """The enlarged kitchen plan E-202.4 and the Cafe Kitchen 102 devices of devices.json on its level, by their
    place.json keys ('dev:<i>', i the index in devices.json power, as place.py names them)."""
    v = next(v_ for v_ in VIEWS if v_["name"].startswith("E-202.4 "))
    return v, {f"dev:{i}": d for i, d in enumerate(PWR_DEV)
               if d.get("room") == "102" and d["level"] in view_levels(v)}


def kitchen_roof_devices(v):
    """The Cafe Kitchen 102 devices of devices.json on no level of view v (E-202.4): the kitchen equipment on the roof
    over the kitchen (design.KITCHEN_ROOF), by their K numbers."""
    return {int(m.group(1)): d for d in PWR_DEV if d.get("room") == "102" and d["level"] not in view_levels(v)
            for m in [re.match(r"K(\d+) ", d["note"])] if m}


def kitchen_note():
    """The E-202 note after the power notes, as E-204 has for unit 405: Cafe Kitchen 102 is the room drawn whole on the
    enlarged plan E-202.4 (annotate.drawn_whole, the rule leave_to_enlarged uses), so its equipment connections (the K
    numbers of devices.py, on the E-601 equipment connection schedule) and GFCI receptacles are tagged there only; the
    Block 35 plan keeps their symbols. The K numbers on the roof over the kitchen are in the roof equipment note
    (kitchen_roof_note, three notes on). check_kitchen_note() checks the note against the placement."""
    import annotate as A
    v, kit = kitchen_devices()
    drawn = [r["number"] for r in D.ARCH["rooms"] if r["level"] in view_levels(v) and r.get("loops")
             and r.get("area", 0) > 0 and A.drawn_whole(r, v["crop"])]
    assert drawn == ["102"], \
        f"the E-202 kitchen note is written for Cafe Kitchen 102 drawn whole on E-202.4, not {drawn}"
    ks = sorted(int(m.group(1)) for d in kit.values() for m in [re.match(r"K(\d+) ", d["note"])] if m)
    roof = sorted(kitchen_roof_devices(v))
    assert [f"K{k}" for k in roof] == sorted(D.KITCHEN_ROOF, key=lambda t: int(t[1:])), \
        f"the kitchen equipment off the enlarged plan is K{roof}, not the roof equipment {sorted(D.KITCHEN_ROOF)}"
    allk = sorted(ks + roof)
    assert ks and allk == list(range(allk[0], allk[-1] + 1)), \
        f"kitchen equipment connections not numbered in a row: {allk}"
    assert len(ks) + sum(1 for d in kit.values() if d["kind"] == "GFCI") == len(kit), \
        "every kitchen device is an equipment connection (K number) or a GFCI receptacle"
    n = 1 + len(re.findall(r"^\d+\. ", NOTES["pwr"], re.M))       # the next number after the power notes
    return (f"{n}. CAFE KITCHEN 102 (ENLARGED PLAN): EACH KITCHEN EQUIPMENT CONNECTION (K{allk[0]} TO K{allk[-1]}, "
            "EQUIPMENT CONNECTION SCHEDULE E-601) AND GFCI RECEPTACLE IS TAGGED WITH ITS CIRCUIT ON THE ENLARGED PLAN; "
            "THE BLOCK 35 PLAN SHOWS THE KITCHEN OUTLETS AND CONNECTIONS WITHOUT CIRCUIT TAGS."
            + (f" {join(f'K{k}' for k in roof).upper()} ARE ON THE ROOF: NOTE {n + 3}." if roof else ""))


def kitchen_roof_note(n):
    """The E-202 note on the kitchen equipment on the roof over Cafe Kitchen 102, as E-204 note 10 has for the unit 405
    heat pump: where the exhaust fan, the make-up air unit and the walk-in condensing unit stand (design.KITCHEN_ROOF,
    devices.py), the clearances of the fan's outlet (design.KITCHEN_FAN_CLEAR: NYC MC 506.3.13, 506.5.5), how their
    KP-101 circuits get there (design.kitchen_roof_circuits, CALC-01 Branch VD), the disconnect within sight of each and
    their service receptacle (design.KITCHEN_ROOF_REC, devices.py: NEC 210.63(A)), that the hood control panel starts
    the fan and the make-up air unit (the hood note, two before), and the walk-in evaporator's wall box K9 (devices.py,
    design.K9_OFF). The positions and clearances it states are checked against the data."""
    v, _ = kitchen_devices()
    roof = kitchen_roof_devices(v)
    fan, mua, cu, evap = k_tag("exhaust fan"), k_tag("Make-up air"), k_tag("condensing unit"), k_tag("evaporator")
    xy = {t: D.KITCHEN_ROOF[t] for t in (fan, mua, cu)}
    assert {f"K{k}" for k in roof} == set(xy) and all(d["level"] == D.KITCHEN_ROOF_LEVEL == "R2"
                                                     for d in roof.values()), \
        "the E-202 roof equipment note is written for the fan, make-up air unit and condensing unit on R2"
    hb = D.HOOD["box"]
    east = math.floor(xy[fan][0] - hb[2])
    assert east >= 10, "the E-202 roof equipment note puts the exhaust fan on the green roof east of the hood alcove"
    assert all(hb[0] <= xy[t][0] <= hb[2] + 5.0 and hb[3] - 4.0 <= xy[t][1] <= hb[3] for t in (mua, cu)), \
        "the E-202 roof equipment note puts the make-up air unit and the condensing unit by the hood alcove, along " \
        "the north parapet (on the kitchen's north wall, the alcove's north edge)"
    import lighting as L
    import overhead as OH
    cl, lv = D.KITCHEN_FAN_CLEAR, D.KITCHEN_ROOF_LEVEL
    wall, win, intake = (math.floor(x) for x in (min(cl["tall"][0], cl["low"][0]), cl["window"][0], cl["intake"][0]))
    deck = OH.floor_at(*xy[fan], L.floor_ref(lv, *xy[fan]))[0] - D.LEVEL_ELEV[lv]      # the green roof under the fan
    assert min(wall, win, intake) >= 10 and D.KITCHEN_FAN_TOP - deck >= 40 / 12, \
        "the E-202 roof equipment note gives the fan's outlet 10 ft from walls, windows and the intake, 40 in up"
    ck = {c["tag"]: c for c in D.kitchen_roof_circuits()}
    runs = "; ".join(f"{t} {ck[t]['poles']}-POLE {ck[t]['a']} A, #{ck[t]['wire']} CU"
                     + (" (UPSIZED FOR VOLTAGE DROP)" if ck[t]["upsized"] else "") + f", {ck[t]['run_ft']} FT"
                     for t in (fan, mua, cu))
    rr = D.KITCHEN_ROOF_REC
    rec = [d for d in PWR_DEV if d.get("ckt") == rr[0]]
    assert len(rec) == 1 and rec[0]["level"] == D.KITCHEN_ROOF_LEVEL and rec[0]["kind"] == "GFCI" and all(
        math.dist((rec[0]["x"], rec[0]["y"]), p) <= 25.0 for p in D.KITCHEN_ROOF.values()), \
        "the E-202 roof equipment note puts the service receptacle on the roof within 25 ft of every unit"
    k9 = next(d for d in PWR_DEV if d.get("room") == "102" and d["note"].startswith(evap + " "))
    wall_of = {0.0: "SOUTH", round(math.pi, 5): "NORTH", round(-math.pi / 2, 5): "WEST", round(math.pi / 2, 5): "EAST"}
    side = wall_of.get(round(float(k9.get("rot", 99.0)), 5))
    assert side and k9.get("off") == D.K9_OFF, "the E-202 roof equipment note gives K9's wall and height"
    return (f"{n}. KITCHEN EQUIPMENT ON THE ROOF (R2) OVER CAFE KITCHEN 102: HOOD EXHAUST FAN {fan} ON THE GREEN ROOF "
            f"{east} FT EAST OF THE HOOD ALCOVE, ITS OUTLET DISCHARGING UP, 40 IN OR MORE ABOVE THE ROOF SURFACE, "
            f"{wall} FT OR MORE FROM EVERY WALL STANDING ON THE ROOF, {win} FT FROM THE NEAREST OPERABLE WINDOW AND "
            f"{intake} FT FROM MAKE-UP AIR UNIT {mua}, AND 3 FT OR MORE ABOVE ITS INTAKE (NYC MC 506.3.13); HVAC "
            "CARRIES THE GREASE DUCT TO IT FROM THE HOOD'S ENCLOSURE. "
            f"{mua} AND WALK-IN CONDENSING UNIT {cu} BY THE ALCOVE, ALONG THE NORTH PARAPET. THEIR KP-101 "
            "CIRCUITS RISE FROM THE KITCHEN CEILING TO THE ROOF IN A CHASE OF THEIR OWN, NOT IN THE GREASE DUCT "
            f"ENCLOSURE (NYC MC 506.3.11): {runs} (CALC-01, BRANCH VD). A LOCKABLE DISCONNECT WITHIN SIGHT OF EACH, "
            f"ON THE ROOF BESIDE IT (430.102(B) FOR {fan}; 440.14 FOR {mua} AND {cu}; 110.25). A 125 V {rr[3]} A "
            "WEATHER-RESISTANT GFCI RECEPTACLE WITH AN EXTRA-DUTY IN-USE COVER ON THE NORTH FACE OF THE ELEVATOR 1 "
            "BULKHEAD, WITHIN 25 FT OF ALL THREE, ON A KP-101 CIRCUIT OF ITS OWN, NOT ON THE LOAD SIDE OF A DISCONNECT "
            f"(210.63(A), 210.8(B)(3), 406.9(B)(1)). {fan} AND {mua} START AND STOP AT THE HCP (NOTE {n - 2}). {evap}, "
            "THE WALK-IN COOLER "
            f"EVAPORATOR: A JUNCTION BOX ON THE {side} WALL OF THE KITCHEN, +{D.K9_OFF * 12:.0f} IN; THE "
            "ARCHITECTURAL MODEL DOES NOT SHOW THE WALK-IN. THE WALK-IN, THE CHASE, THE GREASE DUCT'S ROUTE AND THE "
            "ROOF EQUIPMENT ARE IN THE HOOD RFI (COORD-01). NO ROOF POWER PLAN IS PART OF THIS SET.")


def wall_behind(e):
    """(the types of the walls of the linked plan behind a placed wall panel e, 0.15 ft behind the middle of its back;
    their fire-resistance ratings, hours, read off the type names)."""
    import walls as WL
    x, y = e["x"] + math.sin(e["rot"]) * 0.15, e["y"] - math.cos(e["rot"]) * 0.15
    types = {w.get("type") or "" for w in WL._G.get("walls", []) if w.get("bbox") and
             WL.shown(e["level"], w["bbox"][0][2], w["bbox"][1][2])
             for c, b in WL._wall_rects(w) if b[0] <= x <= b[2] and b[1] <= y <= b[3] and WL.in_poly(x, y, c)}
    return sorted(types), sorted({int(m.group(1)) for t in types for m in [re.search(r"\((\d+)-hr\)", t)] if m})


# E-001 code note 3: the recessed unit panels (1-phase, b3_place.py FLUSH) in rated walls are covered by NYC BC 714.3.2
# exception 6, which is for walls of 2 hr or less
_OVER_2HR = [e["params"]["panel_name"] for e in PLACE["elements"]
             if e["family"] == "SNW Panelboard 1PH" and any(h > 2 for h in wall_behind(e)[1])]
assert not _OVER_2HR, f"E-001 code note 3: unit panels recessed in walls rated over 2 hr: {_OVER_2HR}"
# the semi-flush FACP in lobby 106 (devices.py FACP_RECESS): its wall is the party wall of the rating the E-302 note
# gives (fa_head_text), 2 hr or less as for the unit panels of E-001 code note 3
assert wall_behind(_SRC["FACP"])[1] == [FACP_WALL_HR], \
    f"the FACP's wall is not {FACP_WALL_HR}-hr: {wall_behind(_SRC['FACP'])}"


def kp101_note(n):
    """The E-202 note on KP-101: it hangs on the partition between Cafe 101 and Cafe Kitchen 102 (design.panel_spot),
    a fire-resistance-rated wall of the linked model. A 3-phase panelboard is surface-mounted (b3_place.py), so its
    cabinet does not open the wall (a recessed one would need the protection of NYC BC 714.3.2), and the raceways
    that pass through the wall are firestopped (714.3.1.2). The note reads the rating off the type of the wall behind
    the placed panel, and fails where that wall is not rated."""
    e = next(e for e in PLACE["elements"] if e["key"] == "panel:KP-101")
    assert e["family"] == "SNW Panelboard 3PH", "the E-202 KP-101 note is written for a surface-mounted panelboard"
    types, hr = wall_behind(e)
    assert len(hr) == 1, f"the E-202 KP-101 note is written for a panel on a rated wall, not on {types}"
    return (f"{n}. KP-101 HANGS ON THE {hr[0]}-HR PARTITION BETWEEN CAFE 101 AND CAFE KITCHEN 102: SURFACE-MOUNTED, "
            "NOT RECESSED. FIRESTOP EVERY RACEWAY THROUGH THE PARTITION WITH A LISTED THROUGH-PENETRATION FIRESTOP "
            f"SYSTEM, F RATING NOT LESS THAN {hr[0]} HR (NYC BC 714.3.1.2).")


def hood_note(n):
    """The E-202 note on the kitchen hood of Cafe Kitchen 102 (design.HOOD; drawn on the enlarged plan from HOODS):
    what is under it and beside it, and the sequence of its interlocks: NYC MC 506.5.6, 507.1.1, 507.3 and 508.1, NYC
    FC 609.5.2.1 and 904.3.8, NYC BC 904.12, and the fire mode of the listed hood controls for the make-up air and the
    hood lights. The cook line under the hood is design.HOOD_LINE (devices.py puts it there, panels.py on shunt-trip
    breakers), the hood control panel design.HOOD_CP, the dishwasher at the ware-washing counter design.WARE_WASH."""
    line, cp = D.HOOD_LINE, D.HOOD_CP
    k1, k4 = line[0], line[-1]
    fan, mua, dw = k_tag("exhaust fan"), k_tag("Make-up air"), k_tag("Dishwasher")
    assert dw in D.WARE_WASH, "the E-202 hood note puts the dishwasher at the ware-washing counter"
    mua_dd = [f for f in FA if f["kind"] == "DD" and f"make-up air unit {mua} " in f["note"]]   # devices.py
    assert len(mua_dd) <= 1, f"the E-202 hood note is written for one duct smoke detector at {mua}"
    return (f"{n}. KITCHEN HOOD, CAFE KITCHEN 102 (DASHED ON THE ENLARGED PLAN): A TYPE I HOOD (NYC MC 507.2) OVER THE "
            "WHOLE WEST ALCOVE, WITH A WET CHEMICAL FIRE-EXTINGUISHING SYSTEM TO NFPA 17A AS MODIFIED BY FC APPENDIX B, "
            "TESTED TO UL 300 (NYC FC 904.3.8.1; BC 904.12). THE "
            f"COOK LINE {k1} TO {k4} IS UNDER IT, NO OTHER CONNECTION OR RECEPTACLE. ON THE WALL SOUTH OF THE ALCOVE: RC "
            f"= THE SYSTEM'S RELEASE CABINET; HCP = HOOD CONTROL PANEL, {cp[0]}, ON A CIRCUIT OF ITS OWN THAT IS NOT "
            f"SHUNT-TRIPPED; AC = APPLIANCE CONTACTOR ENCLOSURE, A 3-POLE CONTACTOR WITH A 120 V COIL FOR EACH OF {k1} "
            f"TO {k4}. SEQUENCE: (A) COOKING: THE COOK LINE IS SWITCHED ON AT THE HCP, WHICH STARTS EXHAUST FAN {fan} "
            f"AND MAKE-UP AIR UNIT {mua} TOGETHER (NYC MC 507.1.1, 508.1) AND CLOSES THE AC CONTACTORS ONLY WHILE {fan} "
            "IS PROVEN RUNNING, SO NO APPLIANCE OF THE COOK LINE OPERATES WITHOUT THE EXHAUST (MC 506.5.6 ITEM 3). THIS "
            "INTERLOCK USES NO PART OF THE FIRE-EXTINGUISHING SYSTEM (MC 507.1.1). (B) DISCHARGE, BY ITS FUSIBLE LINKS "
            "OR ITS MANUAL PULL STATION (NEAR A MEANS OF EGRESS FROM THE COOKING AREA, 10 TO 20 FT FROM THE "
            "APPLIANCES, 42 TO 48 IN ABOVE THE FLOOR; FC 904.3.8.2): A RELEASE SWITCH IN RC PUTS THE HCP IN FIRE MODE. "
            f"ITS 120 V SHUNT OUTPUT TRIPS THE SHUNT-TRIP BREAKERS OF {k1} TO {k4} IN KP-101, RESET BY HAND ONLY (FC "
            f"904.3.8.3; BC 904.12.2). {fan} RUNS ON (MC 506.5.6 ITEM 1; FC 609.5.2.1). {mua} AND THE HOOD LIGHTS GO "
            "OFF (THE FIRE MODE OF THE LISTED HOOD CONTROLS)."
            + (f" A SECOND RELEASE SWITCH IS MONITORED BY THE FIRE ALARM SYSTEM (MM, E-301 NOTE {HOOD_FA_N})."
               if HOOD_MM else "") +
            f" (C) DISHWASHER {dw}, A VENTLESS DOOR-TYPE MACHINE WITH ITS OWN VAPOR CONDENSER, IS AT THE WARE-WASHING "
            "COUNTER, NOT UNDER THE HOOD: NO TYPE II HOOD, PROVIDED ITS HEAT AND MOISTURE GAIN TO THE SPACE (THE "
            "APPROVED UNIT'S DATA) IS INCLUDED IN THE KITCHEN HVAC DESIGN (NYC MC 507.3; HVAC RFI IN COORD-01)."
            + (f" (D) SMOKE IN THE SUPPLY OF {mua}: ITS DUCT SMOKE DETECTOR (DD, {FA_SHEET[mua_dd[0]['level']]}), "
               "DOWNSTREAM OF THE FILTERS AND UPSTREAM OF ANY BRANCH (NYC MC 606.2.4), IS ON THE FIRE ALARM SYSTEM, "
               f"ANNUNCIATED AT THE FACP AND THE CENTRAL STATION (606.4.1). A FIRE ALARM CONTROL RELAY (RM) AT ITS CONTROL "
               "PANEL SHUTS IT DOWN "
               "(606.4); IT RESTARTS ONLY BY HAND, APART FROM THE RESET OF THE FIRE ALARM SYSTEM (606.4.3). THE "
               f"DETECTOR IS DROPPED IF HVAC SETS {mua} AT 2,000 CFM OR LESS (COORD-01)." if mua_dd else ""))


# the power notes, then the enlarged kitchen plan's note, the hood note, the KP-101 note and the kitchen roof
# equipment note
_KITCHEN_NOTE = kitchen_note()
_KN = int(re.match(r"(\d+)\. ", _KITCHEN_NOTE).group(1))
assert _KN + 1 == HOOD_PWR_N, "the E-301 hood note gives the E-202 hood note's number"
NOTES["E-202"] = (NOTES["pwr"] + "\n" + _KITCHEN_NOTE + "\n" + hood_note(_KN + 1) + "\n" + kp101_note(_KN + 2) + "\n"
                  + kitchen_roof_note(_KN + 3))


# ---- the kitchen hood on the enlarged kitchen plan (sheetset.json "hoods"): the Type I hood of Cafe Kitchen 102
# (design.HOOD) on the power plan that draws the room whole at the largest scale (E-202.4): its outline dashed over the
# cook line, the release cabinet RC and the appliance contactor enclosure AC on the wall beside it, each labelled; the
# hood control panel is a placed equipment connection, tagged with its circuit and marked HCP (annotate.dev_mark).
# b5_views.py draws them as it draws the daylight zones; annotate.py keeps the tags, room tags and leaders off them.
# A label sits clear of the symbols the plan shows, the room tags, the other labels and the wall bands; one that finds
# no clear spot is put at its first spot with a layout warning. The hood's own label takes the clear spot nearest the
# middle of the hood's north edge, not its centre: the middle of the hood is where the circuit tags of the cook line
# go (at its centre the label pushed the tag of K1 out over the pier at the alcove's north-east corner).
HOOD_TOL = 0.05        # ft: an outline piece this near the room's outline is on a wall face


def _seg_d(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    t = 0.0 if n2 < 1e-12 else max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / n2))
    return math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)


def hood_outline(box, loops):
    """The edges of plan box (x0, y0, x1, y1) over the room's floor or on its wall faces, [[x0, y0, x1, y1]]: each
    edge is cut where it crosses the room's outline (loops) or passes one of its corners, and a piece is kept where
    its middle is inside the room or within HOOD_TOL of the outline, so no line is drawn over a pier or wall standing
    in the box (the pier at the north end of the alcove of 102)."""
    import annotate as A
    segs = A.loop_segs(loops)
    x0, y0, x1, y1 = box
    out = []
    for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        dx, dy = q[0] - p[0], q[1] - p[1]
        n = math.hypot(dx, dy)
        ts = {0.0, 1.0}
        for a, b in segs:
            ex, ey = b[0] - a[0], b[1] - a[1]
            den = dx * ey - dy * ex
            if abs(den) > 1e-12:
                t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den
                u = ((a[0] - p[0]) * dy - (a[1] - p[1]) * dx) / den
                if 0.0 < t < 1.0 and -1e-9 <= u <= 1.0 + 1e-9:
                    ts.add(t)
            for c in (a, b):
                t = ((c[0] - p[0]) * dx + (c[1] - p[1]) * dy) / (n * n)
                if 0.0 < t < 1.0 and abs((c[0] - p[0]) * dy - (c[1] - p[1]) * dx) / n <= HOOD_TOL:
                    ts.add(t)
        ts = sorted(ts)
        pieces = []                                    # [t0, t1] runs of kept pieces along the edge
        for t0, t1 in zip(ts[:-1], ts[1:]):
            if (t1 - t0) * n < 1e-3:
                continue
            mx, my = p[0] + dx * (t0 + t1) / 2, p[1] + dy * (t0 + t1) / 2
            if A.in_loops(mx, my, loops) or min(_seg_d(mx, my, a, b) for a, b in segs) <= HOOD_TOL:
                if pieces and abs(pieces[-1][1] - t0) * n < 1e-3:
                    pieces[-1][1] = t1
                else:
                    pieces.append([t0, t1])
        out += [[round(p[0] + dx * a_, 3), round(p[1] + dy * a_, 3), round(p[0] + dx * b_, 3), round(p[1] + dy * b_, 3)]
                for a_, b_ in pieces]
    return out


def hood_plans():
    """sheetset.json "hoods": one record for each kitchen hood: view key, room, lines [[x0, y0, x1, y1]] (the outline,
    hood_outline), boxes [[x0, y0, x1, y1]] (RC and AC on the wall) and labels as daylight_plans gives them ({text:
    [lines], at: [x, top y], box, leaders: []}), model ft."""
    import annotate as A
    h = D.HOOD
    room = next(r for r in D.ARCH["rooms"] if r["number"] == h["room"] and r.get("loops"))
    views = [v for v in VIEWS if v["kind"] == "pwr" and room["level"] in view_levels(v)
             and A.drawn_whole(room, v["crop"])]
    assert views, f"no power plan draws room {h['room']} whole for its kitchen hood"
    v = min(views, key=lambda v_: v_["scale"])
    key = v["name"].split()[0]
    x0, y0, x1, y1 = crop = v["crop"]
    lv = view_levels(v)
    s = v["scale"] / 864.0                              # model ft per sheet point (annotate View.s)
    m = 3.0 * s
    inner = (x0 + m, y0 + m, x1 - m, y1 - m)
    pad = A.PAD * s
    lines = hood_outline(h["box"], room["loops"])
    boxes = [[round(h["wall_x"], 3), round(a, 3), round(h["wall_x"] + dep, 3), round(b, 3)]
             for a, b, dep in (h["rc"], h["ac"])]
    hard = A.Index(max(2.0, 24.0 * s))
    for e in PLACE["elements"]:
        if e["level"] in lv and e["cat"] in A.SHOWN["pwr"]:
            b = A.bbox(A.corners(e, A.local_rect(e)))
            if A.overlap(b, crop):
                hard.add(A.grow(b, 0.5 * s), "sym", e["key"])
    for ln in lines:
        hard.add(A.bbox([ln[:2], ln[2:]]), "line", "hood", (tuple(ln[:2]), tuple(ln[2:])))
    for b in boxes:
        hard.add(A.grow(tuple(b), 0.5 * s), "sym", "hood")
    band = wall_bands(v["level"], crop)
    bands = A.Index(max(2.0, 24.0 * s))
    for k_, (p, q, hw_) in enumerate(band):
        bands.add(A.grow(A.bbox([p, q]), hw_), "band", k_)
    # the room tags where annotate.View puts them with the hood in the way but no label yet (as daylight_plans)
    arooms = [r for r in D.ARCH["rooms"] if r.get("loops") and r.get("area", 0) > 0]
    aroom = {r["number"]: r for r in arooms}
    grids = [g for g in D.ARCH.get("grids", []) if A.GRID_NAME.match(g.get("name") or "")]
    rec = dict(view=key, room=h["room"], lines=lines, boxes=boxes, labels=[])
    tmp = A.View(v, PLACE, arooms, A.circuit_text(PLACE), ZONES, TRACKS, D.ARCH.get("doors", []), grids, [], [rec])
    tmp.place_rooms()
    for num, rp in tmp.out["rooms"].items():
        for b in tmp.room_boxes(aroom[num], rp[0], rp[1]):
            hard.add(A.grow(b, A.ROOM_GAP * s), "room", "room:" + num)
        if len(rp) == 4:
            hard.add(A.bbox([rp[:2], rp[2:]]), "line", "room:" + num, (tuple(rp[:2]), tuple(rp[2:])))

    def on_wall(g):
        t = A.grow(g, -(pad + 0.5 * s))
        for it in bands.hits(t):
            p, q, hw_ = band[it[2]]
            if A.seg_hits_box(p, q, A.grow(t, hw_)):
                return True
        return False

    def clear(g):
        return (inner[0] <= g[0] and inner[1] <= g[1] and g[2] <= inner[2] and g[3] <= inner[3]
                and not any(True for _ in hard.hits(g)) and not on_wall(g)
                and all(A.in_loops(x_, y_, room["loops"]) for x_, y_ in ((g[0], g[1]), (g[2], g[1]), (g[2], g[3]),
                                                                        (g[0], g[3]))))

    def label(lines_, cx0, cy0, within, what):
        """Put a label of lines_ at the clear spot nearest (cx0, cy0) whose box is inside within (x0, y0, x1, y1)."""
        hw = (max(A.text_w(t) for t in lines_) + 1.0) * s / 2
        hh = A.NOTE_H * len(lines_) * s / 2
        step = 0.25
        cands = []
        for i in range(int(math.ceil((within[0] + hw + pad) / step)), int(math.floor((within[2] - hw - pad) / step)) + 1):
            for j in range(int(math.ceil((within[1] + hh + pad) / step)),
                           int(math.floor((within[3] - hh - pad) / step)) + 1):
                cx, cy = i * step, j * step
                cands.append((math.hypot(cx - cx0, cy - cy0), cx, cy))
        spot = next(((cx, cy) for _, cx, cy in sorted(cands)
                     if clear((cx - hw - pad, cy - hh - pad, cx + hw + pad, cy + hh + pad))), None)
        if spot is None:
            DL_WARN.append(f"kitchen hood label {what} of {h['room']} on {key}: no clear spot, put at its first spot")
            spot = (cx0, cy0)
        cx, cy = spot
        b = (cx - hw, cy - hh, cx + hw, cy + hh)
        hard.add(b, "text", "hood")
        rec["labels"].append(dict(text=list(lines_), at=[round(cx, 3), round(cy + hh, 3)], box=[round(c, 3) for c in b],
                                  leaders=[]))

    hb = h["box"]
    label(["TYPE I HOOD ABOVE", f"SEE NOTE {HOOD_PWR_N}"], (hb[0] + hb[2]) / 2, hb[3], hb, "TYPE I HOOD")
    for b, name in zip(boxes, ("RC", "AC")):
        # beside its box on the kitchen floor, within 3 ft of it
        label([name], b[2] + pad + 0.6, (b[1] + b[3]) / 2, (b[2], b[1] - 3.0, b[2] + 3.0, b[3] + 3.0), name)
    return [rec]


HOODS = hood_plans()


def check_kitchen_note(out):
    """The E-202 kitchen note against the placement (run after annotate.place(out)). kitchen_note() finds the kitchen
    devices in devices.json (room 102), while annotate.leave_to_enlarged() leaves a tag to E-202.4 by the room that
    the placed symbol's centre is in (place.json). A kitchen device that place.py off_wall() or a data/nudges.json
    move puts outside the room keeps its tag on E-202.1, and the note would be false with no other warning. So the
    devices tagged on E-202.4 and not on E-202.1 must be exactly the kitchen devices, each one shown on E-202.1."""
    _, kit = kitchen_devices()
    v1 = next(v_ for v_ in out["views"] if v_["name"].startswith("E-202.1 "))
    tags = {v_["name"].split()[0]: set(v_["annot"]["tags"]) for v_ in out["views"]}
    only = tags["E-202.4"] - tags["E-202.1"]
    shown = {e["key"] for e in PLACE["elements"] if on_view(e, v1)}
    bad = ["tagged on E-202.4 only, not a Cafe Kitchen 102 device: " + ", ".join(sorted(only - set(kit))),
           "Cafe Kitchen 102 devices not tagged on E-202.4 only: " + ", ".join(sorted(set(kit) - only)),
           "Cafe Kitchen 102 devices not shown on E-202.1: " + ", ".join(sorted(set(kit) - shown))]
    bad = [b for b in bad if not b.endswith(": ")]
    assert not bad, "the E-202 kitchen note does not hold for the placement; " + "; ".join(bad)


# ---- sign outlets (NEC 600.5(A)) and show windows (NEC Article 100, 220.43(A), 210.62): the notes after the power
# notes of E-202 and E-203, from devices.json (the sign outlet boxes over the entrances of each tenant space, SIGN, a
# box at an elevator landing with entry "elevator" and its hoistway as its door; every door of a tenant space and what
# it is to 600.5(A), sign_doors; the show-window receptacles, SWR; each with its center above the floor under it, aff,
# and a receptacle's center over the top of the glazing, sw_dz; the top of each show window and the upper tier of
# glazing over it, show_windows) and design.py (the show windows of the stores, as CALC-01 and SPEC-01 give them). A
# sign outlet is noted on the sheet whose power plan shows it; one on a level that no power plan shows (offices 301
# and 501, laid out as office 401; the elevator E1 landing in mezzanine dining 200 on M1) on the sheet that shows the
# sign outlets of the tenants of the same use, with its panel, as it has no tag. check_sign_notes() checks the notes
# against the placement.
_DEVJ = json.load(open(os.path.join(ROOT, "data", "devices.json")))
SIGN_DOORS = _DEVJ["sign_doors"]
SHOW_WINDOWS = _DEVJ["show_windows"]
TENANT_OF = {t["panel"]: t for t in D.TENANT}
SIGN_DEV = {f"dev:{i}": d for i, d in enumerate(PWR_DEV) if d["kind"] == "SIGN"}
SW_DEV = {f"dev:{i}": d for i, d in enumerate(PWR_DEV) if d["kind"] == "SWR"}
SPACE_WORD = {"Commercial/Retail": "RETAIL", "Office Unit": "OFFICE"}       # as the other notes name these rooms


def space_name(num):
    """A tenant room as the sheet notes name it: RETAIL 105, OFFICE 401, CAFE 101."""
    name = D.ROOMS[num]["name"]
    return f"{SPACE_WORD.get(name, sheet_case(name))} {num}"


def door_list(marks):
    return ("DOORS " if len(marks) > 1 else "DOOR ") + join(marks)


def entrance_list(lift, marks):
    """The entrances marks as the sign note names them: 'DOORS 108C AND 108D'; 'THE ELEVATOR E1 LANDING' where they
    are elevator landings (lift; the mark is the hoistway)."""
    many = "S" * (len(marks) > 1)
    return f"THE ELEVATOR{many} {join(marks)} LANDING{many}" if lift else door_list(marks)


def spaces(nums):
    """Tenant rooms as the notes name them together: 'RETAIL 105, 108 AND 109', 'OFFICE 301, 401 AND 501' for rooms of
    one name; 'CAFE 101 AND MEZZANINE DINING 200' else."""
    names = [space_name(n_) for n_ in nums]
    words = {nm.rsplit(" ", 1)[0] for nm in names}
    return f"{words.pop()} {join(nums)}" if len(words) == 1 else join(names)


def level_names(levels):
    """'LEVEL M1', 'LEVELS 3 AND 5' (L3, L5)."""
    return f"LEVEL{'S' * (len(levels) > 1)} " + join([lv[1:] if re.fullmatch(r"L\d+", lv) else lv for lv in levels])


def pwr_sheets(d):
    """The sheets whose power plans tag device d: the plans that show it (on_plan), less a plan that leaves its room to
    an enlarged power plan of the same levels that draws the room whole (annotate.leave_to_enlarged: office 401 is
    tagged on E-203.1, though the west end of E-204.1 shows its door 401A). check_sign_notes() checks the placement."""
    import annotate as A
    vs = [v for v in VIEWS if v["name"].split()[0] in on_plan("pwr", d["level"], d["x"], d["y"])]
    rooms = [r for r in D.ARCH["rooms"] if r["number"] == d["room"] and r.get("loops") and r.get("area", 0) > 0]
    big = [b for b in vs if any(r["level"] in view_levels(b) and A.drawn_whole(r, b["crop"]) for r in rooms)]
    keep = [v for v in vs if not any(b["scale"] < v["scale"] and set(view_levels(b)) == set(view_levels(v))
                                     for b in big)]
    return sorted({v["name"].split()[0].split(".")[0] for v in keep})


def sign_sheet(d):
    """(sheet, shown) of sign outlet d: the sheet whose power plan shows it, else the sheet that shows the sign outlets
    of the tenants of the same use (shown False)."""
    own = pwr_sheets(d)
    assert len(own) <= 1, f"the sign outlet at door {d['door']} is on the power plans of {own}"
    if own:
        return own[0], True
    use = TENANT_OF[d["circuit"]]["use"]
    by = sorted({s for o in SIGN_DEV.values() if TENANT_OF[o["circuit"]]["use"] == use for s in pwr_sheets(o)})
    assert len(by) == 1, f"the sign outlet at door {d['door']} is on no power plan, and the {use} tenants' on {by}"
    return by[0], False


def no_sign(use, marks):
    """The doors of tenant spaces that take no sign outlet (devices.py door_use), with the reason."""
    many = len(marks) > 1
    word, why = {"service": ("FLUSH EXTERIOR", ("ENTRANCES" if many else "AN ENTRANCE") + " FOR DELIVERIES, USED ONLY "
                             "BY SERVICE PERSONNEL AND EMPLOYEES, 600.5(A)"),
                 "balcony": ("BALCONY", "ONTO THE TENANT'S OWN BALCONY, NOT A WAY IN"),
                 "exit": ("STAIR", "EXITS INTO THE EXIT STAIRS, NOT ENTRANCES" if many else
                          "AN EXIT INTO THE EXIT STAIR, NOT AN ENTRANCE")}[use]
    return f"THE {word} {door_list(marks)} ({why})"


# why a door of a tenant of this use is an entrance accessible to pedestrians, where the plan does not show it (the
# rule of devices.py door_use; CALC-01 column P)
ENTRANCE_WHY = {"office": "THE OFFICE SUITE DOORS OPEN OFF THE FLOOR CORRIDORS, WHICH VISITORS USE, NOT SERVICE "
                          "CORRIDORS."}


# what a sign outlet box or show-window receptacle that is not on its wall or frame is on (devices.py mount: "on")
ON_WHAT = {"ceiling": "HUNG FROM THE CEILING, ", "structure": "ON THE UNDERSIDE OF THE STRUCTURE, "}


def sign_note(sheet, n):
    """Note n of a power plan sheet on the sign outlets it shows and those it stands for (sign_sheet); None where
    there are none."""
    mine = [(d,) + sign_sheet(d)[1:] for d in SIGN_DEV.values() if sign_sheet(d)[0] == sheet]
    if not mine:
        return None
    tenants = [t for t in D.TENANT if any(d["circuit"] == t["panel"] for d, _ in mine)]

    def where(ds, panel=False):
        """'RETAIL 108 AT DOORS 108C AND 108D, 9'-0"' for the sign outlets ds of one tenant, by room, kind of
        entrance (a door, an elevator landing), mounting and height."""
        rooms = {}
        for d in ds:
            rooms.setdefault(d["room"], {}).setdefault(
                (d.get("entry") == "elevator", ON_WHAT.get(d["on"], "") + ft_in(d["aff"])), []).append(d["door"])
        return "; ".join(f"{space_name(r)} AT " + " AND AT ".join(
            f"{entrance_list(lift, marks)}, {h}" for (lift, h), marks in by.items()) for r, by in rooms.items()) + \
            (f" (ON {ds[0]['circuit']})" if panel else "")
    shown = [where([d for d, s in mine if s and d["circuit"] == t["panel"]]) for t in tenants
             if any(s and d["circuit"] == t["panel"] for d, s in mine)]
    rest = [where([d for d, s in mine if not s and d["circuit"] == t["panel"]], True) for t in tenants
            if any(not s and d["circuit"] == t["panel"] for d, s in mine)]
    assert shown, f"{sheet}: the sign note is written for a sheet that shows some of its sign outlets"
    levels = sorted({d["level"] for d, s in mine if not s}, key=LEVEL_ORDER.index)
    txt = (f"{n}. SIGN OUTLETS (600.5(A)): A JUNCTION BOX MARKED SIGN AT EACH ENTRANCE OF EACH TENANT SPACE ACCESSIBLE "
           "TO PEDESTRIANS, ON THE 20 A SIGN CIRCUIT OF ITS TENANT PANEL, WHICH SUPPLIES NO OTHER LOAD. EACH BOX IS "
           "OVER ITS DOOR, ITS BOTTOM AT OR ABOVE THE DOOR HEAD, ON THE WALL OR FRAME OVER THE DOOR UNLESS NOTED; "
           "HEIGHTS TO CENTER ABOVE FINISHED FLOOR: " + "; ".join(shown) + ".")
    if rest:
        txt += f" THE SAME ON {level_names(levels)}, WHICH NO POWER PLAN IN THIS SET SHOWS: " + "; ".join(rest) + "."
    txt += "".join(" " + ENTRANCE_WHY[u] for u in dict.fromkeys(t["use"] for t in tenants) if u in ENTRANCE_WHY)
    lifts = {}
    for d, _ in mine:
        if d.get("entry") == "elevator":
            lifts.setdefault(d["door"], set()).add(d["room"])
    for shaft, rooms in lifts.items():
        many = len(rooms) > 1
        txt += (f" ELEVATOR {shaft} OPENS STRAIGHT INTO {spaces(sorted(rooms))} AND ALSO STOPS OUTSIDE " +
                ("THEM, SO ITS LANDINGS IN THEM ARE ENTRANCES: EACH" if many else
                 "IT, SO ITS LANDING THERE IS AN ENTRANCE: THE") +
                " BOX IS OVER THE HOISTWAY ENTRANCE, SURFACE-MOUNTED ON THE LANDING FACE OF THE HOISTWAY WALL, WITH "
                "ITS RACEWAY ON THE LANDING SIDE, NOT IN THE HOISTWAY (620.37(A)).")
    other = {}
    for t in tenants:
        for mark, use in SIGN_DOORS[t["panel"]]:
            if use != "entrance":
                other.setdefault(use, []).append(mark)
    if other:
        txt += " NO SIGN OUTLET AT " + join([no_sign(u, sorted(m)) for u, m in other.items()]) + "."
    return sheet_case(txt)


def show_window_note(sheet, n):
    """Note n of the power plan sheet that shows the show-window receptacles: the show windows of the stores (the
    storefronts; 220.43(A) load in the feeders, as CALC-01 takes it; 210.62 receptacles), why the upper tier of glazing
    of the two-story stores is not part of them (devices.py upper_glazing) and why the cafe glazing is not one, as
    SPEC-01 and CALC-01 give it; None on another sheet."""
    if not any(pwr_sheets(d) == [sheet] for d in SW_DEV.values()):
        return None
    assert all(pwr_sheets(d) == [sheet] for d in SW_DEV.values()), "show-window receptacles on more than one sheet"
    sw = [t for t in D.TENANT if t["show_window_ft"]]
    assert all(len(t["rooms"]) == 1 for t in sw) and \
        [sum(1 for d in SW_DEV.values() if d["circuit"] == t["panel"]) for t in sw] == \
        [t["show_window_outlets"] for t in sw], "show-window receptacles drawn and counted (210.62) differ"
    # the cafe: its glazing faces its own covered dining 103 (design.py SHOW_WINDOW_USES: no show window)
    cafe = [t for t in D.TENANT if t["use"] == "restaurant"]
    assert len(cafe) == 1 and not cafe[0]["show_window_ft"] and "101" in cafe[0]["rooms"] and \
        D.ROOMS["103"]["name"] == "Outdoor Covered Dining", "the show-window note is written for cafe 101 and dining 103"
    assert any(sign_sheet(d)[0] == sheet for d in SIGN_DEV.values() if d["circuit"] == cafe[0]["panel"]), \
        f"the show-window note on {sheet} speaks of the cafe, which that sheet does not show"
    stores = spaces([t["rooms"][0] for t in sw])
    # the upper tier of glazing over the storefronts of the two-story stores (devices.py upper_glazing, which asserts
    # that it is the only other glazing of their rooms, all of it above the show window): its height above the floor
    # in front of it, store by store
    assert sorted(SHOW_WINDOWS) == sorted(t["panel"] for t in sw), \
        "the show windows of devices.json and design.py differ"
    upper = [(t, min(g["aff0"] for g in SHOW_WINDOWS[t["panel"]]["upper"]),
              max(g["aff1"] for g in SHOW_WINDOWS[t["panel"]]["upper"]))
             for t in sw if SHOW_WINDOWS[t["panel"]]["upper"]]

    def at(t):
        """'2 IN RETAIL 108, ON THE FRAME OR WALL, 8 IN ABOVE THE TOP OF THE GLAZING, 9'-5"' for the receptacles of
        store t, by mounting and height."""
        by = Counter()
        for d in SW_DEV.values():
            if d["circuit"] == t["panel"]:
                by[(ON_WHAT[d["on"]][:-2] if d["on"] in ON_WHAT else "ON THE FRAME OR WALL") +
                   f", {round(abs(d['sw_dz']) * 12)} IN {'ABOVE' if d['sw_dz'] >= 0 else 'BELOW'} THE TOP OF THE "
                   f"GLAZING, {ft_in(d['aff'])}"] += 1
        room = space_name(t["rooms"][0])
        if len(by) == 1:
            return f"{t['show_window_outlets']} IN {room}, {next(iter(by))}"
        return f"{t['show_window_outlets']} IN {room}: " + ", ".join(f"{k} {w}" for w, k in by.items())
    return sheet_case(
        f"{n}. SHOW WINDOWS: THE STOREFRONTS OF {stores} ARE SHOW WINDOWS (NEC ARTICLE 100: WINDOWS USED OR DESIGNED TO "
        "BE USED FOR THE DISPLAY OF GOODS), " + join([f"{t['show_window_ft']:.2f}" for t in sw]) + " FT ALONG THEIR "
        "BASES (THE GLAZED STOREFRONT WITHOUT ITS DOORS AND THE OPEN BAY OF A RECESSED ENTRY), TAKEN AT "
        f"{D.SHOW_WINDOW_VA_FT:.0f} VA PER FOOT, CONTINUOUS, IN THE TENANT FEEDERS (220.43(A); CALC-01). RECEPTACLE "
        "OUTLETS MARKED SW, ONE FOR EACH 12 FT OR MAJOR FRACTION OF 12 FT, WITHIN 18 IN OF THE TOP OF THE SHOW WINDOW "
        "(210.62), ON THE SHOW-WINDOW CIRCUIT OF EACH STORE; HEIGHTS TO CENTER ABOVE FINISHED FLOOR: " +
        "; ".join(at(t) for t in sw) + "." +
        (f" THE UPPER TIER OF GLAZING OVER THE STOREFRONT{'S' * (len(upper) > 1)} OF "
         f"{spaces([t['rooms'][0] for t, _, _ in upper])} (" +
         join([f"{ft_in(a0)} TO {ft_in(a1)}" for _, a0, a1 in upper]) + " ABOVE THE FLOOR) IS CLERESTORY GLAZING FOR "
         "DAYLIGHT, NOT USED OR DESIGNED FOR THE DISPLAY OF GOODS, SO NOT A SHOW WINDOW: THE TOP OF THE SHOW WINDOW IS "
         "THE HEAD OF THE STOREFRONT GLAZING." if upper else "") +
        " THE CAFE 101 GLAZING FACES ITS OWN COVERED DINING 103: A DINING-ROOM WINDOW WALL, NOT FOR THE DISPLAY OF "
        "GOODS, SO NOT A SHOW WINDOW.")


def next_note(text):
    """The number of the note after the numbered notes of text."""
    return 1 + len(re.findall(r"^\d+\. ", text, re.M))


# E-202: the power notes, the kitchen and KP-101 notes, then these; E-203: the power notes, then the sign outlet note
for _s in ("E-202", "E-203"):
    _t = NOTES.get(_s, NOTES["pwr"])
    for _f in (sign_note, show_window_note):
        _n = _f(_s, next_note(_t))
        _t += "\n" + _n if _n else ""
    NOTES[_s] = _t
assert sorted({sign_sheet(d)[0] for d in SIGN_DEV.values()}) == SIGN_SHEETS and \
    sorted({s for d in SW_DEV.values() for s in pwr_sheets(d)}) == SW_SHEETS, \
    "the E-001 legend gives the heights of the sign outlets and show-window receptacles on other sheets"


def check_sign_notes(out):
    """The sign outlet and show-window notes against the placement (run after annotate.place(out)): each device a note
    says a power plan shows is tagged on that plan, marked as the E-001 legend gives it (annotate.dev_mark: SIGN, SW);
    one the note gives on a level no plan shows is tagged nowhere. The boxes at the elevator landings are among them
    (the one in office 401 tagged on E-203.1; those in offices 301 and 501 and mezzanine dining 200 on no plan), each
    on the wall, as the note puts it on the hoistway wall."""
    want = {**{k: (sign_sheet(d), "SIGN") for k, d in SIGN_DEV.items()},
            **{k: ((pwr_sheets(d)[0], True), "SW") for k, d in SW_DEV.items()}}
    bad = [f"{k} at elevator {d['door']} is {d['on']}-mounted, not on the hoistway wall" for k, d in SIGN_DEV.items()
           if d.get("entry") == "elevator" and d["on"] != "wall"]
    for k, ((sheet, shown), mark) in sorted(want.items()):
        on = [v_["name"].split()[0] for v_ in out["views"] if v_["kind"] == "pwr" and k in v_["annot"]["tags"]]
        marks = {v_["annot"].get("marks", {}).get(k, [None] * 3)[2] for v_ in out["views"] if k in v_["annot"]["tags"]}
        if shown and (not on or {v.split(".")[0] for v in on} != {sheet} or marks != {mark}):
            bad.append(f"{k} tagged on {on or 'no plan'}, marked {sorted(map(str, marks))}, noted on {sheet}")
        if not shown and on:
            bad.append(f"{k} tagged on {on}, noted as on no plan")
    assert not bad, "the sign outlet and show-window notes do not hold for the placement: " + "; ".join(bad)


# ------------------------------------------------------------------------------------------------ sheets
SHEETS = [
    dict(number="E-001", name="TITLE SHEET, SHEET INDEX, LEGEND AND DESIGN CRITERIA"),
    dict(number="E-101", name="LIGHTING PLAN - PARKING GARAGE"),
    dict(number="E-102", name="LIGHTING PLAN - STREET LEVEL RETAIL AND RESTAURANT, MEZZANINE DINING 200"),
    dict(number="E-103", name="LIGHTING PLAN - OFFICE 401"),
    dict(number="E-104", name="LIGHTING PLAN - LEVEL 4 RESIDENTIAL AND LOFT UNIT 405"),
    dict(number="E-201", name="POWER PLAN - PARKING GARAGE"),
    dict(number="E-202", name="POWER PLAN - STREET LEVEL RETAIL AND RESTAURANT, ENLARGED CAFE KITCHEN 102"),
    dict(number="E-203", name="POWER PLAN - OFFICE 401"),
    dict(number="E-204", name="POWER PLAN - LEVEL 4 RESIDENTIAL AND LOFT UNIT 405"),
    dict(number="E-301", name="FIRE ALARM PLAN - LEVEL 4, RISER AND NOTES"),
    dict(number="E-302", name="FIRE ALARM PLANS - PARKING GARAGE AND STREET LEVEL"),
    dict(number="E-303", name="FIRE ALARM PLANS - LEVELS 2 AND 3, CAFE STAIR LANDING (M1)"),
    dict(number="E-304", name="FIRE ALARM PLANS - LEVEL 5 AND ROOF (R2)"),
    dict(number="E-401", name="ENLARGED MAIN ELECTRICAL ROOM P05"),
    dict(number="E-501", name="ONE-LINE DIAGRAM"),
    dict(number="E-502", name="FEEDER SCHEDULE"),
    dict(number="E-601", name="SCHEDULES - LIGHTING FIXTURES, EQUIPMENT CONNECTIONS, PANELS"),
    dict(number="E-701", name="GROUNDING AND BONDING, TYPICAL MOUNTING HEIGHTS"),
]
# Viewport centers in sheet inches. Drawing area inside the border of the 42 x 30 title block: x 1.252-35.502,
# y 1.5-29.0 (BORDER). A plan viewport's box is its crop plus about 1.0 in left and bottom and 1.5 in right and top
# (annotation crop and grid bubbles, measured on the exported set; VP_MARGIN). Plan views are placed so that the box
# starts at x 1.56 or more: the title bubble, 0.25 in left of the box when Revit places the title, stays inside the
# border. The street views of E-102 and E-202 sit side by side 0.33 in apart, at heights that line up their grids;
# mezzanine view E-102.4 is under view 1, lined up with it. The enlarged kitchen E-202.4 (1/4 in) is under view 1 of
# E-202, between its title and the stamp, with grid 2 in line with view 1's; the E-202 notes are right of it, where
# E-102 has its notes. The fire alarm sheets: E-302 has the street views at the E-102 places, raised to the top of
# the sheet, and the garage under them, right of the stamp (its box starts at x 9.98, the stamp ends at 9.9), with
# the note block left of it; E-303 and E-304 have two full floors each at the
# x of E-301.1, the lower one clear above the stamp, with the grids at the same places on both sheets, and the M1
# landing view and the notes on the right. On E-104 and E-204 the loft story views (.3) are under the enlarged unit 405
# views (.2), lined up with them in x.
BORDER = (1.252, 1.5, 35.502, 29.0)
VP_MARGIN = (1.007, 1.007, 1.507, 1.507)                  # left, bottom, right, top (in)
VP_MARGIN_KEY = {"E-401.1": (1.529, 1.007, 1.508, 1.535)}
LAYOUT = {
    "E-101.1": (18.5, 18.0), "E-201.1": (18.5, 18.0),
    "E-102.1": (7.05, 19.0875), "E-102.2": (18.12, 19.0225), "E-102.3": (29.51, 18.92), "E-102.4": (7.76, 8.4),
    "E-202.1": (7.05, 19.0875), "E-202.2": (18.12, 19.0225), "E-202.3": (29.51, 18.92), "E-202.4": (8.23, 7.82),
    "E-103.1": (11.12, 16.5), "E-203.1": (11.12, 16.5),
    "E-104.1": (10.67, 19.5), "E-104.2": (26.0, 19.5), "E-204.1": (10.67, 19.5), "E-204.2": (26.0, 19.5),
    "E-104.3": (26.0, 7.6), "E-204.3": (26.0, 7.6),
    # the fire alarm riser E-301.2: its content, 17.2 x 10.2 in, centred here by Viewport.Create, from x 1.9 to 19.1
    # and y 3.8 to 14.0: its title bubble, about 0.33 in left of it, in line with that of the plan above (1.57 in),
    # and the content 0.4 in short of the E-301 notes at 19.5
    "E-301.1": (14.38, 21.5), "E-301.2": (10.5, 8.9),
    "E-302.1": (22.69, 8.6), "E-302.2": (7.05, 22.7375), "E-302.3": (18.12, 22.6725), "E-302.4": (29.51, 22.57),
    "E-303.1": (14.38, 22.95), "E-303.2": (14.38, 9.7), "E-303.3": (31.6, 25.9),
    "E-304.1": (14.38, 22.95), "E-304.2": (14.38, 9.78),
    "E-401.1": (9.58, 15.5),
    "E-501.1": (18.5, 18.0), "E-502.1": (18.0, 16.0),
    "E-701.1": (10.1, 20.0), "E-701.2": (27.0, 20.0),
    # the legend: its box (the extent of its content, centred here by Viewport.Create) at 9.0 in with 18 rows in its
    # right column, half a row (0.225 in at 1/4 in = 1 ft) higher for each row more, so its bottom row, the TAGS line
    # and its title stay where they were, clear of the stamp, and its top stays under the sheet index
    "E-001.2": (11.0, 9.0 + 0.225 * (LEGEND_ROWS - 18)),
}
# plan view titles: b5_sheets.py moves each title 0.26 in right (its bubble under the box) and 0.315 in down from
# where Revit puts it, so a title of up to three lines sits below the box, clear of the grid lines, and shortens the
# title line by the same 0.26 in so it ends at the box edge (sheet inches: dx, dy)
LABELS = {v["name"].split()[0]: [0.26, -0.315] for v in VIEWS if v["name"].split()[0] in LAYOUT}
# note blocks (x, top y, width); every block ends at x 35.2 or less, clear of the title block at 35.502
NOTE_POS = {"E-101": (1.8, 8.6, 16.0), "E-201": (1.8, 8.6, 16.0), "E-102": (19.0, 11.4, 16.0), "E-202": (19.0, 11.4, 16.0),
            "E-103": (21.5, 26.0, 13.6), "E-203": (21.5, 26.0, 13.6), "E-104": (1.8, 11.6, 16.0),
            "E-204": (1.8, 11.6, 16.0), "E-301": (19.5, 13.8, 15.6), "E-401": (18.3, 27.0, 16.8), "E-501": (19.0, 8.8, 16.0),
            "E-701": (1.8, 11.0, 18.0)}

# the note blocks of the fire alarm plan sheets after E-301 (fa_sheet_note): E-302 left of the garage plan, E-303
# under the M1 view, E-304 at the top right
NOTE_POS.update({"E-302": (1.8, 15.2, 7.9), "E-303": (27.6, 21.7, 7.5), "E-304": (27.6, 28.6, 7.5)})


def vp_ext(key):
    """Estimated extent of a plan viewport in sheet inches (x0, y0, x1, y1): the box and, below it, the title
    (0.95 in with the LABELS shift). None for a drafting view, whose size the view content sets."""
    if key in DRAFT_EXT and key in LAYOUT:
        (cx, cy), (w, h) = LAYOUT[key], DRAFT_EXT[key]
        return cx - w / 2, cy - h / 2 - 0.95, cx + w / 2, cy + h / 2
    v = next((v for v in VIEWS if v["name"].split()[0] == key), None)
    if v is None or key not in LAYOUT:
        return None
    ml, mb, mr, mt = VP_MARGIN_KEY.get(key, VP_MARGIN)
    x0, y0, x1, y1 = v["crop"]
    w = (x1 - x0) * 12.0 / v["scale"] + ml + mr
    h = (y1 - y0) * 12.0 / v["scale"] + mb + mt
    cx, cy = LAYOUT[key]
    return cx - w / 2, cy - h / 2 - 0.95, cx + w / 2, cy + h / 2


def note_ext(sheet):
    """Estimated extent of the note block of a sheet: 3/32 in capitals average 0.074 in a character, lines 0.151 in
    apart."""
    kind = note_kind(sheet)
    if sheet not in NOTE_POS or not isinstance(NOTES.get(kind), str):
        return None
    x, y, w = NOTE_POS[sheet]
    lines = sum(max(1, math.ceil(len(p) * 0.074 / w)) for p in NOTES[kind].split("\n"))
    return x, y - 0.151 * lines, x + w, y


# the sequence of operation matrix E-304.3, a drafting view (Viewport.Create centres its content on the LAYOUT point):
# under the E-304 notes, at their x, 0.5 in below their last line; its extent (DRAFT_EXT, sheet inches) for the layout
# check below
DRAFT_EXT = {"E-304.3": (MX_W, MX_H)}
LAYOUT["E-304.3"] = (round(NOTE_POS["E-304"][0] + MX_W / 2, 2), round(note_ext("E-304")[1] - 0.5 - MX_H / 2, 2))


# layout check (printed, not fatal): plan viewports with their titles inside the border (a box 0.3 in or more from
# the left border, room for Revit's own title bubble), viewports and note blocks on a sheet apart, note blocks clear
# of the title block and of the stamp. b5_sheets.py checks the placed viewports again in Revit.
LAYOUT_WARN = list(DL_WARN)        # daylight zone labels without a clear spot (daylight_plans)
_STAMP = (1.72, 2.13, 9.89, 2.68)          # the one-line stamp as Revit draws it (b5_sheets.py viewport check)


def stamp_box(sheet):
    """Extent of the stamp on a sheet in sheet inches: 1/4 in Arial capitals 0.215 in a character, the first line
    0.08 in above and 0.47 in below the insertion point, each further line 0.45 in lower."""
    if sheet not in STAMP_AT:
        return _STAMP
    x, y, s = STAMP_AT[sheet]
    lines = s.split("\n")
    return x - 0.08, y - 0.47 - 0.45 * (len(lines) - 1), x - 0.08 + 0.215 * max(len(l) for l in lines), y + 0.08


_ext = {k: vp_ext(k) for k in LAYOUT}
for _s in NOTE_POS:
    _ext["notes " + _s] = note_ext(_s)
for _k, _b in _ext.items():
    if _b is None:
        continue
    if not (BORDER[0] + (0.3 if "." in _k else 0.0) <= _b[0] and _b[2] <= BORDER[2] - 0.3 * (" " in _k) - 0.05
            and BORDER[1] + 0.05 <= _b[1] and _b[3] <= BORDER[3] - 0.05):
        LAYOUT_WARN.append("%s %s outside the border" % (_k, [round(c, 2) for c in _b]))
    _st = stamp_box(_k.split()[-1].split(".")[0])
    if _b[0] < _st[2] and _st[0] < _b[2] and _b[1] < _st[3] and _st[1] < _b[3]:
        LAYOUT_WARN.append("%s over the stamp" % _k)
    for _j, _c in _ext.items():
        if _c and _k < _j and _k.split()[-1].split(".")[0] == _j.split()[-1].split(".")[0] and \
                _b[0] < _c[2] and _c[0] < _b[2] and _b[1] < _c[3] and _c[1] < _b[3]:
            LAYOUT_WARN.append("%s and %s overlap" % (_k, _j))
for _n, _l in NOTES.items():
    for _p in (_l if isinstance(_l, list) else []):
        if _p[0] + _p[4] > BORDER[2] - 0.3:
            LAYOUT_WARN.append("note block %s ends at x %.2f" % (_n, _p[0] + _p[4]))
# panel schedules (E-601 to E-610, revit/py/b4_circuits.py): every circuit name, the circuit's Load Name in Revit,
# prints in full in its description column: 3.5 in on the SNW Branch Panel template (W_TO; the switchboard
# template's is wider), in the template's 9.5 pt Arial (as the printed set shows), less 2.5 pt margins
from annotate import text_w  # noqa: E402  Arial character widths
PS_DESC_PT = 3.5 * 72 - 2 * 2.5
for _p in PAN["panels"]:
    for _c in _p["circuits"]:
        _nm = _c.get("name", _c["desc"])[:120]          # the load name with its breaker type (panels.py)
        if text_w(_nm, 9.5) > PS_DESC_PT:
            LAYOUT_WARN.append("panel %s circuit %r: %.0f pt, over the %.0f pt of the panel schedule's description "
                               "column" % (_p["name"], _nm, text_w(_nm, 9.5), PS_DESC_PT))
# and the header notes of every panel schedule, built as revit/py/b3_place.py builds them (ps_header): Revit prints
# them on one line across the schedule and cuts what does not fit with "...", so the whole line fits the schedule's
# width less the 2.5 pt margins, in the same 9.5 pt Arial: 13.75 in on the SNW Branch Panel template (W_TO), 12 in on
# the SNW Switchboard one, which the equipment of part type SwitchBoard takes (revit/py/b2_families.py: the MSB, the
# meter centers, HDP); and b3_place.py keeps 250 characters of it
PS_SWBD = ("SNW Switchboard MSB", "SNW Meter Center MC-R", "SNW Meter Center MC-C", "SNW Distribution Switchboard HDP")
_PS_REC = {_q["name"]: _q for _q in PLACE.get("panels", [])}


def ps_connected(name, seen=()):
    """The connected VA of a panel's schedule, its feeders' panels included (b3_place.py connected_va)."""
    tot = 0.0
    for c in PLACE["circuits"]:
        if c["panel"] != name:
            continue
        sub = [k[6:] for k in c.get("keys", []) if k.startswith("panel:") and k[6:] not in seen]
        tot += sum(ps_connected(x, seen + (name,)) for x in sub) if c["kind"] == "feeder" and sub else c["va"]
    return tot


def ps_header(e):
    """The header notes of the schedule of the placed panel e, as revit/py/b3_place.py writes them: its note, the main
    device and rating, the CALC-01 demand where the schedule's total passes the main (demand_note) and the legend of
    the breaker types of its circuits (bkr_note)."""
    pr = e["params"]
    name = pr["panel_name"]
    mtype = {"SNW Switchboard MSB": "FUSED SWITCH", "SNW Central Lighting Inverter": "INPUT SWITCH, NON-AUTOMATIC"}.get(
        e["family"], "MCB" if pr["mcb"] else "MLO")
    demand, rec = "", _PS_REC.get(name)
    if rec is not None and rec.get("mcb"):
        k = 208.0 * (math.sqrt(3.0) if rec["phases"] == 3 else 1.0)
        feed = [c for c in PLACE["circuits"] if c["kind"] == "feeder" and "panel:" + name in c.get("keys", [])]
        va_a = ((float(feed[0]["va"]), float(feed[0]["va"]) / k) if feed else
                (float(DES["service_va"]), float(DES["service_a"])) if rec["fed_from"] not in _PS_REC and
                DES.get("service_va") else None)
        if ps_connected(name) / k > rec["mcb"] and va_a:
            demand = " CALC-01 DEMAND %.1f KVA, %s A (E-601 NOTE 1)." % (va_a[0] / 1000.0, "{:,.0f}".format(va_a[1]))
    codes = list(dict.fromkeys(c["bkr"] for c in PLACE["circuits"] if c["panel"] == name and c.get("bkr")))
    bkr = (" BREAKER TYPES: %s." % "; ".join("[%s] %s" % (k, DES["breaker_types"].get(k, k).upper()) for k in codes)
           if codes else "")
    return "%s. MAIN: %s%s.%s%s" % ((pr.get("note") or name).upper(), mtype, (" %d A" % pr["mcb"]) if pr["mcb"] and
                                    mtype not in ("MLO", "INPUT SWITCH, NON-AUTOMATIC") else "", demand, bkr)


for _e in PLACE["elements"]:
    if _e["cat"] != "panel":
        continue
    _h, _w = ps_header(_e), (12.0 if _e["family"] in PS_SWBD else 13.75) * 72 - 2 * 2.5
    if len(_h) > 250 or text_w(_h, 9.5) > _w:
        LAYOUT_WARN.append("panel %s schedule header notes: %d characters (b3_place.py keeps 250), %.0f pt, over the "
                           "%.0f pt of the schedule's width: %r" % (_e["params"]["panel_name"], len(_h),
                                                                    text_w(_h, 9.5), _w, _h))
# fire alarm plans (warnings with the layout check): every fire alarm device of devices.json (place.json 'fa:<i>', in
# the same order) is on exactly one fire alarm plan: inside the crop of one plan that shows its level, and 1 ft or
# more inside it, where b5_views.py and annotate.py label it. The whole device is inside that view's range, so Revit
# draws it: from the view's bottom (b5_views.py: the level, offset 0, or the view's 'bottom') up to the cut plane
# (b5_views.py: the 'range' cut offset, default 29 ft), from its mounting offset to the top of its shape (shape heights
# as b2_families.py FA_TYPES). A plan with no device on it is reported too.
FA_TOP = {"SD": 0.15, "HD": 0.15, "BELL": 0.15, "SCO": 0.15, "CO": 0.15, "DD": 0.4, "WF": 0.4, "TS": 0.4,
          "STA": 0.4, "MM": 0.4, "RM": 0.4, "ANN": 0.8, "NPS": 0.8, "FACP": 3.0}
# Plan view ranges: the cut plane of a plan view (b5_views.py 'range', (top, cut) in ft over its level, default 30 and
# 29) takes in every luminaire, lighting control and fire alarm device the view shows, whole. Where the top of one is
# higher (a ceiling sensor on the structure of the lobby 106 atrium; the photosensors of mezzanine 200 on the L3
# deck, over the E-102.4 cut that keeps that view below L3), the cut goes up to 0.05 ft or more over it and the top
# to 0.1 ft over the cut, or stays where the view's own top is higher. Only the categories the view draws count.
from annotate import SHOWN  # noqa: E402  the categories each kind of plan draws (b5_views.py HIDE)
_TOP = {"luminaire": lambda e: next(t["D"] for t in LUMS if f"Type {t['tag']}" == e["type"]),
        "control": lambda e: 4.0 / 12, "fa": lambda e: FA_TOP.get(e["type"], 3.0)}   # control body 4 in (b2_families)
for _v in VIEWS:
    _top, _cut = _v.get("range", (30.0, 29.0))
    _hi = max((D.LEVEL_ELEV[_e["level"]] + _e["off"] + _TOP[_e["cat"]](_e) - D.LEVEL_ELEV[_v["level"]]
               for _e in PLACE["elements"] if _e["cat"] in _TOP and _e["cat"] in SHOWN[_v["kind"]] and
               on_view(_e, _v)), default=0.0)
    if _hi > _cut:
        _cut = math.ceil((_hi + 0.05) * 10) / 10
        _v["range"] = [round(max(_top, _cut + 0.1), 1), _cut]
_fa_views = [v for v in VIEWS if v["kind"] == "fa"]
_fa_el = [e for e in PLACE["elements"] if e["cat"] == "fa"]
_fa_used = Counter()
if len(_fa_el) != len(FA):
    LAYOUT_WARN.append("fire alarm: %d devices in devices.json, %d in place.json" % (len(FA), len(_fa_el)))
for _e in _fa_el:
    _on = [v for v in _fa_views if on_view(_e, v)]
    _lab = [v for v in _on if v["crop"][0] + 1 < _e["x"] < v["crop"][2] - 1
            and v["crop"][1] + 1 < _e["y"] < v["crop"][3] - 1]
    _what = "%s %s on %s at (%.2f, %.2f)" % (_e["key"], _e["type"], _e["level"], _e["x"], _e["y"])
    if len(_on) != 1 or len(_lab) != 1:
        LAYOUT_WARN.append("fire alarm %s: on %d fire alarm plans (%s), labelled on %d" % (
            _what, len(_on), ", ".join(v["name"].split()[0] for v in _on) or "none", len(_lab)))
        continue
    _v = _on[0]
    _fa_used[_v["name"]] += 1
    _cut, _bot = _v.get("range", (30.0, 29.0))[1], _v.get("bottom", 0.0)
    _z0 = D.LEVEL_ELEV[_e["level"]] + _e["off"] - D.LEVEL_ELEV[_v["level"]]
    _z1 = _z0 + FA_TOP.get(_e["type"], 3.0)
    if not (_bot <= _z0 and _z1 <= _cut):
        LAYOUT_WARN.append("fire alarm %s: %.2f to %.2f ft above %s, outside the range of %s (%.1f to the cut at %.1f "
                           "ft)" % (_what, _z0, _z1, _v["level"], _v["name"].split()[0], _bot, _cut))
for _v in _fa_views:
    if not _fa_used[_v["name"]]:
        LAYOUT_WARN.append("fire alarm plan %s shows no device" % _v["name"].split()[0])
for _w in LAYOUT_WARN:
    print("LAYOUT WARNING:", _w, file=sys.stderr)

OUT = dict(stamp=STAMP, stamp_at=STAMP_AT, views=VIEWS, zones=ZONES, drafting=DRAFT, sheets=SHEETS, layout=LAYOUT, notes=NOTES,
           note_pos=NOTE_POS, labels=LABELS, border=BORDER, tracks=TRACKS, daylight=DAYLIGHT, hoods=HOODS,
           project=dict(name="SNOWDON TOWERS - ELECTRICAL", number="SNW-E-2026",
                        address="BROOKLYN, NY (ASSUMED SITE)", client="PORTFOLIO STUDY",
                        status=STAMP, issue="2026-12-12"))
if __name__ == "__main__":
    import annotate  # noqa: E402  tag, room tag and label points for b5_views.py (each plan view's "annot")
    for line in annotate.place(OUT):
        print(line)
    check_kitchen_note(OUT)
    check_sign_notes(OUT)
    json.dump(OUT, open(os.path.join(ROOT, "data", "sheetset.json"), "w"), indent=0)
    print(len(VIEWS), "plan views,", len(DRAFT), "drafting views,", len(SHEETS), "sheets,", len(ZONES), "zones,",
          len(TRACKS), "track runs; layout check:", len(LAYOUT_WARN), "warnings")
    for v in DRAFT:
        print(v["name"], len(v["lines"]), "lines", len(v["arcs"]), "arcs", len(v["texts"]), "texts")
