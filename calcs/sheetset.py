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
    cats = "; ".join(f"{name(k)} {sum(v.values()) / 1000:.1f} ({', '.join(f'{p} {x / 1000:.1f}' for p, x in v.items())})"
                     for k, v in end_use_va().items() if v)
    return (f"House energy monitoring (NYCECC C405.14) is by circuit: submeters with current sensors accurate to within "
            f"2 % (C405.14.3) on the {join(FEEDER_CT)} feeders, which each serve one end-use category, and multi-circuit "
            f"CT meters with a CT on each circuit of {join(BY_CKT)}, which serve more than one, so no category carries "
            f"load from another (C405.14.2 allows 5 %). The data acquisition system (DAS) in P05 totals each Table "
            f"C405.14.2 category, in connected kVA: {cats}. Fans count as HVAC; the elevators, the elevator car, "
            "machine-room and pit circuits, telecom, access control and the booster and sump pumps as building "
            "operations; the LP-EM entrance and exit-landing circuit as exterior lighting. Process load and electric "
            "water heating: none on the house service (the kitchen equipment and the water heaters are on the tenant and "
            "dwelling-unit meters). The DAS stores hourly data for 36 months (C405.14.4) and produces the graphical "
            "energy report (C405.14.5). A PV production meter on the INV-1 output reports hourly to the DAS (C405.14.6).")


STAMP = "PORTFOLIO STUDY - NOT FOR CONSTRUCTION"


def crop(x0, y0, x1, y1, m=3.0):
    return [round(x0 - m, 2), round(y0 - m, 2), round(x1 + m, 2), round(y1 + m, 2)]


# ------------------------------------------------------------------------------------------------ plan views
AREAS = {
    "GAR": [("Parking", crop(-109.5, -29.5, 69.8, 40.8), 96, "PARKING GARAGE")],
    "STR": [("L1 - Block 35", crop(-111.5, -29.2, -49.8, 41.8), 96, "STREET LEVEL - BLOCK 35 (CAFE 101, KITCHEN 102, DINING 103, POCKET PARK 104)"),
            ("L1 - Block 37", crop(-49.0, -28.4, 8.9, 42.8), 96, "STREET LEVEL - BLOCK 37 (RETAIL 105, LOBBY 106, UTILITY 107)"),
            ("L1 - Block 43", crop(3.8, -30.4, 70.6, 41.7), 96, "STREET LEVEL - BLOCK 43 (RETAIL 108, 109)")],
    "OFF": [("L4", crop(-110.4, -8.3, -50.0, 41.7), 48, "OFFICE 401")],
    "RES": [("L4", crop(-49.0, -29.6, 70.6, 41.7), 96, "LEVEL 4 RESIDENTIAL (UNITS 403-410)"),
            ("L4", crop(-19.8, -29.6, 3.1, 2.2), 48, "ENLARGED LOFT UNIT 405")],
}
SHEET_OF = {"GAR": "1", "STR": "2", "OFF": "3", "RES": "4"}
VIEWS = []
for area, lst in AREAS.items():
    for kind, prefix in (("ltg", "E-10"), ("pwr", "E-20")):
        for i, (lvl, cr, sc, title) in enumerate(lst):
            VIEWS.append(dict(name=f"{prefix}{SHEET_OF[area]}.{i + 1} {'LIGHTING' if kind == 'ltg' else 'POWER'} - {title}",
                              title=f"{'LIGHTING' if kind == 'ltg' else 'POWER'} PLAN - {title}", level=lvl, crop=cr,
                              scale=sc, kind=kind, sheet=f"{prefix}{SHEET_OF[area]}"))
VIEWS.append(dict(name="E-301.1 FIRE ALARM - LEVEL 4", title="FIRE ALARM PLAN - LEVEL 4 (TYPICAL FOR LEVELS 2, 3 AND 5)",
                  level="L4", crop=crop(-110.4, -29.6, 70.6, 41.7, 2), scale=96, kind="fa", sheet="E-301"))
VIEWS.append(dict(name="E-401.1 ELECTRICAL ROOM P05", title="ENLARGED PLAN - MAIN ELECTRICAL ROOM P05",
                  level="Parking", crop=[47.0, -31.5, 73.0, 6.0], scale=24, kind="room", sheet="E-401"))

# working space zones in P05 (NEC 110.26(A)): 120/208 V is 0-150 V to ground, so 3 ft for every condition;
# width >= 30 in or the equipment width; height 6.5 ft or the equipment height, whichever is greater
# (110.26(A)(3)); MSB gets the doubled 6 ft depth that allows one entrance (110.26(C)(2)(b)).
# (width, depth, working-space depth, top of equipment) in ft; heights as b2_families EQUIP and b6_coord DEDIC
ZONES = []
EQUIP_P05 = {"MSB": (12.0, 3.0, 6.0, 7.5), "HDP": (6.0, 2.0, 3.0, 7.5), "MC-R": (8.0, 1.0, 3.0, 7.0),
             "MC-C": (4.0, 1.0, 3.0, 7.0), "LP-H": (1.67, 0.5, 3.0, 6.5), "MP-H": (1.67, 0.5, 3.0, 6.5)}


def ft_in(ft):
    """Feet as a feet-inches label, e.g. 7.5 -> 7'-6"."""
    inch = int(round(ft * 12))
    return f"{inch // 12}'-{inch % 12}\""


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
                                f"{ft_in(max(6.5, ht))} HIGH"))

# ------------------------------------------------------------------------------------------------ drafting views
DRAFT = []


def dv(name, scale, title):
    v = dict(name=name, scale=scale, title=title, lines=[], arcs=[], texts=[], fills=[])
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


DEVS = [("DUP", "DUPLEX RECEPTACLE, 20 A 125 V, +18 IN AFF (TAMPER-RESISTANT IN DWELLINGS, 406.12)"),
        ("GFCI", "GFCI DUPLEX RECEPTACLE (210.8), +18 IN OR +44 IN ABOVE COUNTERS"),
        ("CR", "CONTROLLED RECEPTACLE, AUTOMATIC CONTROL PER NYCECC C405.13, MARKED (406.3(E))"),
        ("FB", "FLUSH FLOOR BOX WITH DUPLEX RECEPTACLE AND DATA"),
        ("S", "WALL SWITCH, +48 IN AFF"),
        ("SD", "DIMMER, 0-10 V, +48 IN AFF"),
        ("LV", "LOW-VOLTAGE LIGHTING CONTROL STATION (NETWORKED ROOM CONTROLLER), +48 IN AFF"),
        ("OS", "CEILING OCCUPANCY SENSOR, DUAL TECHNOLOGY (C405.2.1)")]
for k, txt in DEVS:
    y = -1.8 * (r2 + 1)
    dev_sym(lg, X2 + 1.5, y - 0.5, k)
    T(lg, X2 + 4.5, y + 0.25, txt)
    r2 += 1
EQ = [("box", 1.67, 0.5, "PANELBOARD, SURFACE OR FLUSH, NAME PER TAG"),
      ("box", 4.0, 1.0, "SWITCHBOARD / METER CENTER (SEE E-401, E-501)"),
      ("sq", 0.5, 0.5, "EQUIPMENT CONNECTION / JUNCTION BOX; LOAD PER EQUIPMENT SCHEDULE E-601"),
      ("sq", 0.5, 0.5, "EV: LEVEL 2 EVSE 40 A 2P (EV) OR EV-CAPABLE 40 A 2P CIRCUIT IN JUNCTION BOX (EVC), BC 406.4.10"),
      ("round", 0.25, 0.25, "FIRE ALARM: SMOKE (SD), HEAT (HD), CO DETECTOR (CO), BELL"),
      ("round", 0.25, 0.25, "SMOKE/CO ALARM IN UNITS (SCO): PHOTOELECTRIC, LISTED TO UL 217 (8TH EDITION OR LATER) "
                            "AND UL 2034"),
      ("sq", 0.5, 0.3, "FIRE ALARM: DUCT DETECTOR (DD), WATERFLOW (WF), TAMPER (TS) MONITOR MODULES; AMBER CO STROBE (STA)"),
      ("box", 2.5, 0.5, "FIRE ALARM CONTROL PANEL (FACP) / ANNUNCIATOR (ANN)")]
for kind, w, h, txt in EQ:
    y = -1.8 * (r2 + 1)
    if kind == "round":
        C(lg, X2 + 1.5, y, w)
    else:
        R(lg, X2 + 1.5 - w / 2, y - h / 2, X2 + 1.5 + w / 2, y + h / 2)
    T(lg, X2 + 4.5, y + 0.25, txt)
    r2 += 1
T(lg, X2, -1.8 * (r2 + 1.5), "TAGS: FIXTURE TYPE (LETTER), PANEL-CIRCUIT (E.G. LP-H-12), PANEL NAME. AFF = ABOVE FINISHED FLOOR.")

# ---- one-line diagram (12" = 1'-0", coordinates in sheet inches / 12)
ol = dv("E-501.1 ONE-LINE DIAGRAM", 1, "ONE-LINE DIAGRAM")
IN = 1 / 12.0


def ol_l(x0, y0, x1, y1, w="med"):
    L(ol, x0 * IN, y0 * IN, x1 * IN, y1 * IN, w)


def ol_t(x, y, s, size="3/32", align="L", width=None):
    T(ol, x * IN, y * IN, s, size, align, width * IN if width else None)


def brk(x, y):
    # breaker: arc bulging left across the vertical line
    C(ol, x * IN, y * IN, 0.18 * IN, 0.5 * math.pi, 1.5 * math.pi, "med")


def meter(x, y):
    C(ol, x * IN, y * IN, 0.22 * IN, w="med")
    ol_t(x - 0.08, y + 0.05, "M", "3/32")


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
R(ol, 2.4 * IN, 18.2 * IN, 3.6 * IN, 19.0 * IN)
ol_t(3.0, 18.5, "CT CABINET / SERVICE END BOX", "1/16", "C", 2.2)
ol_l(3.0, 18.2, 3.0, 16.8)
# fire alarm tap ahead of the main
ol_l(3.0, 17.7, 1.2, 17.7)
ol_l(1.2, 17.7, 1.2, 16.6)
meter(1.2, 16.4)
ol_l(1.2, 16.18, 1.2, 15.6)
brk(1.2, 15.4)
ol_l(1.2, 15.2, 1.2, 13.4)
panel_box(1.2, 13.1, "FACP", "LOBBY 106")
FA_GEC = nec.gec_for(FEED["FACP"]["size"])          # Table 250.66 on the fire alarm service conductors
ol_t(0.2, 12.3, f"FIRE ALARM METER + {FEED['FACP']['ocpd']} A FUSED SWITCH, CLASS J FUSES, 200 kA, AHEAD OF THE MAIN "
                "(230.82(5); NYC EC 760.41(A)(1)), PAINTED RED, LOCKED ON, MARKED FIRE ALARM CIRCUIT (760.41(D)(2), "
                "(E)). IT IS SERVICE EQUIPMENT: NEUTRAL RUN TO IT, MAIN BONDING JUMPER IN THE SWITCH (250.24(B), (C)), "
                f"ITS OWN #{FA_GEC} CU GEC FROM THE SWITCH NEUTRAL TERMINAL TO THE WATER PIPE ELECTRODE, NOT TO THE MSB "
                "GEC (NYC EC 760.33(A); 250.64(D)(2)), IN RACEWAY (250.64(B), (E)). " + cond_txt(FEED["FACP"]) +
                " (GREEN INSULATED EGC, 760.33(B)).", "1/16", width=3.4)
brk(3.0, 16.6)
ol_t(3.35, 16.95, f"MAIN {DES['service_ocpd']} A FUSED BOLTED-PRESSURE SWITCH, CLASS L FUSES, SHUNT TRIP. ARC ENERGY "
                  "REDUCTION 240.67(B)(3): ACTIVE ARC-FLASH MITIGATION RELAY TRIPS THE SWITCH. GFP NOT REQUIRED: "
                  "120 V TO GROUND (230.95)", "1/16", width=4.4)
ol_l(3.0, 16.4, 3.0, 15.6)
ol_l(1.8, 15.6, 33.6, 15.6, "thick")
ol_t(7.2, 15.85, f"MSB  MAIN SWITCHBOARD, {DES['msb_bus']} A BUS, 120/208 V 3 PH 4 W, 200 kA FULLY RATED.  ISC = "
                 f"{DES['msb_isc'] / 1000:.1f} kA (POINT-TO-POINT, CALC-01).  MAIN BONDING JUMPER {MBJ_KCMIL} KCMIL CU "
                 "(250.28(D)(1))", "3/32", width=24)
# feeders from MSB
TOPS = [("MC-R", 6.0), ("MC-C", 13.0), ("HDP", 24.0)]
for name, x in TOPS:
    brk(x, 15.2)
    ol_l(x, 15.6, x, 15.38)
    ol_l(x, 15.02, x, 12.6)
    feeder_txt(x + 0.3, 14.6, name)
# MC-R
ol_l(4.0, 12.6, 9.0, 12.6, "thick")
ol_t(4.0, 12.85, f"MC-R RESIDENTIAL METER CENTER {PNL['MC-R']['bus_a']} A BUS, {FEED['MC-R']['ocpd']} A MAIN, "
                f"{PNL['MC-R']['aic_ka']} kA, ISC {FEED['MC-R']['isc_a'] / 1000:.0f} kA", "1/16", width=8)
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
ol_t(4.0, 8.7, f"({len(UF)}) DWELLING UNIT PANELS, 120/208 V 1 PH 3 W, 125 A BUS (225 A AT LOFT UNIT 405), "
               f"{min(f['ocpd'] for f in UF)}-{max(f['ocpd'] for f in UF)} A MAINS. FEEDER BREAKERS IN MC-R ARE FULLY "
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
    panel_box(x, 9.6, n, f"{FEED[n]['ocpd']} A, #{FEED[n]['size']}")
# HDP
HX = 1.4
ol_l(21.8, 12.6, 33.6, 12.6, "thick")
ol_t(24.3, 12.85, f"HDP HOUSE DISTRIBUTION SWITCHBOARD (FUSIBLE) {PNL['HDP']['bus_a']} A BUS, FED BY A {FEED['HDP']['ocpd']} A "
                  f"CLASS L FUSED SWITCH IN THE MSB, {PNL['HDP']['aic_ka']} kA, ISC {FEED['HDP']['isc_a'] / 1000:.0f} kA, "
                  "CT-METERED HOUSE SERVICE", "1/16", width=9.0)
pv = DES["pv"]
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
        ol_t(x, 9.0, f"{pv['ocpd']} A, {pv['inverter_kw']:.0f} kW", "1/16", "C", 1.5)
        ol_t(29.6, 14.55, f"PV: {pv['ocpd']} A BACKFED BREAKER AT THE FAR END OF THE HDP BUS, LOAD SIDE OF THE HOUSE "
                          f"METER (705.12(B)(3)(2): 1.25 x {pv['inverter_a']} A + {pv['panel_main']} A = "
                          f"{1.25 * pv['inverter_a'] + pv['panel_main']:,.0f} A <= 1.2 x {pv['panel_bus']} A = "
                          f"{1.2 * pv['panel_bus']:,.0f} A). {pv['inverter_kw']:.0f} kW 208 V INVERTER, {pv['modules']} x "
                          f"{pv['module_w']} W = {pv['kwdc']} kW DC ON THE UPPER ROOFS, RAPID SHUTDOWN 690.12. VOLUNTARY: "
                          f"NYCECC C405.15.1 EXC. 2 APPLIES ({pv['roof_obstructed_pct']:.0f} % OF THE ROOF IS GREEN ROOF "
                          "OR TERRACE), SO C405.15.2 GOVERNS (E-001).", "1/16", width=4.0)
        continue
    brk(x, 12.2)
    ol_l(x, 12.6, x, 12.38)
    ol_l(x, 12.02, x, 9.9)
    if n == "ELI-1":
        pass                                        # metered by circuit on the inverter output, in LP-EM
    elif one_category(n):
        C(ol, x * IN, 11.3 * IN, 0.12 * IN)         # CT submeter on the feeder
        ol_t(x + 0.2, 11.38, "CT", "1/16")
    else:
        ol_t(x + 0.12, 11.38, "CT ON EACH CKT", "1/16")
    if n.startswith("EL-"):
        C(ol, x * IN, 9.6 * IN, 0.3 * IN, w="med")
        ol_t(x, 9.55, "M", "3/32", "C")
        ol_t(x, 9.0, f"ELEVATOR {n[-1]} DISC.\n{FEED[n]['ocpd']} A CLASS J, #{FEED[n]['size']}", "1/16", "C", 1.5)
    else:
        panel_box(x, 9.6, n, f"{FEED[n]['ocpd']} A, #{FEED[n]['size']}")
# ELI-1 -> LP-EM: the inverter input device is a non-automatic switch, its OCPD is the Class J fuse in HDP
ELI_OUT = PNL["ELI-1"]["circuits"][0]["a"]
EM_BR = max(c["a"] for c in PNL["LP-EM"]["circuits"])
x = 22.4 + 6 * HX
ol_l(x, 9.3, x, 8.2)
brk(x, 8.0)
ol_l(x, 7.8, x, 7.2)
panel_box(x, 6.9, "LP-EM", "EGRESS LTG + EXIT SIGNS")
ol_t(x + 0.7, 7.05, "CT ON EACH CIRCUIT", "1/16")
ol_t(x + 0.3, 8.25, f"{ELI_OUT} A CLASS J OUTPUT FUSE;\nLP-EM {EM_BR} A CLASS J BRANCH\nFUSES, 2:1 SELECTIVE (700.32)",
     "1/16", width=2.4)
ol_t(x - 3.0, 7.6, "ELI-1: 6 kVA UL 924 CENTRAL\nLIGHTING INVERTER, 90 MIN\n(BC 1008.3, 2702.1.7.1).\nINPUT: NON-AUTOMATIC "
                   f"SWITCH;\nINPUT OCPD {FEED['ELI-1']['ocpd']} A CLASS J IN HDP", "1/16", width=2.6)
# energy-monitoring data acquisition system (NYCECC C405.14; categories in E-501 note 6)
R(ol, 22.0 * IN, 7.55 * IN, 26.0 * IN, 8.35 * IN, "med")
ol_t(22.1, 8.25, "DAS: ENERGY-MONITORING DATA ACQUISITION SYSTEM IN P05: HOURLY DATA, 36 MONTHS STORED, GRAPHICAL "
                 "REPORT (C405.14.4, C405.14.5). INPUTS: SUBMETERS MARKED CT, A CT ON EACH CIRCUIT OF "
                 f"{sheet_case(join(BY_CKT))} AND THE PV PRODUCTION METER. CATEGORIES: NOTE 6.", "1/16", width=3.8)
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
        ("PHASE COND. CU", 1.9), ("AMPACITY A", 1.3), ("EGC", 0.8), ("CONDUIT", 1.1), ("LENGTH FT", 1.2),
        ("VD %", 0.8), ("CUM VD %", 1.2), ("ISC kA", 0.9)]
rows = [f for f in DES["feeders"]]
rh = 0.28
W = sum(w for _, w in COLS)
x = 0.0
T(fs, 0, (len(rows) + 2) * rh * IN + 0.12 * IN, "FEEDER SCHEDULE (CALC-01: COPPER THHN/THWN-2 AT 75 C, VOLTAGE DROP AT "
                                                  "DEMAND LOAD, CUM VD FROM THE SERVICE; SERVICE + FEEDER + BRANCH <= 5 %, "
                                                  "NYCECC C405.11)", "1/8")
top = (len(rows) + 1) * rh
L(fs, 0, top * IN, W * IN, top * IN, "med")
L(fs, 0, (top - rh) * IN, W * IN, (top - rh) * IN, "med")
for name, w in COLS:
    T(fs, (x + 0.06) * IN, (top - rh + 0.08) * IN, name, "3/32")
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
        T(fs, (x + 0.06) * IN, (y + 0.08) * IN, v, "3/32")
        x += w
    L(fs, 0, y * IN, W * IN, y * IN, "thin")
x = 0.0
for name, w in COLS + [("", 0)]:
    L(fs, x * IN, (top - rh * (len(rows) + 1)) * IN, x * IN, top * IN, "thin")
    x += w
T(fs, 0, (top - rh * (len(rows) + 1) - 0.3) * IN,
  f"ELEVATOR FEEDERS: LOAD A IS THE MOTOR FLA (88 A), NO NEUTRAL; CONDUCTORS AT 125 % (430.22), {DES['elev_fuse']} A CLASS J "
  f"TIME-DELAY FUSES (TABLE 430.52, 175 % FLA). EVP: 16 TWO-POLE EV CIRCUITS ON A-B/B-C/C-A "
  f"({'/'.join(str(n) for n in DES['evp']['pairs'])}); LOAD A = HEAVIEST LINE {DES['evp']['line_a']:.0f} A x 1.25 = "
  f"{DES['evp']['load_a']:.0f} A (625.42). AMPACITY: TABLE 310.16, 75 C, TIMES PARALLEL SETS.", "3/32")

# ---- fire alarm riser (12" = 1'-0")
fr = dv("E-301.2 FIRE ALARM RISER", 1, "FIRE ALARM RISER DIAGRAM")
LEVELS = ["Parking", "L1 - Block 35", "L1 - Block 37", "L1 - Block 43", "M1", "L2", "L3", "L4", "L5", "R2",
          "Green Roof Hardscape"]
cnt = {lv: Counter(f["kind"] for f in FA if f["level"] == lv) for lv in LEVELS}
ROWS = [lv for lv in LEVELS if cnt[lv]]
h = 1.0
for i, lv in enumerate(reversed(ROWS)):
    y = i * h
    L(fr, 0, y * IN, 14 * IN, y * IN, "thin")
    T(fr, 0.05 * IN, (y + 0.1) * IN, lv.upper(), "3/32")
    x = 3.2
    for k in ("SD", "HD", "CO", "STA", "DD", "WF", "TS", "SCO", "BELL", "ANN", "FACP"):
        n = cnt[lv].get(k, 0)
        if not n:
            continue
        C(fr, x * IN, (y + 0.45) * IN, 0.17 * IN)
        T(fr, (x + 0.25) * IN, (y + 0.4) * IN, f"{n} {k}", "1/16")
        L(fr, x * IN, (y + 0.28) * IN, x * IN, (y + 0.12) * IN, "thin")
        x += 1.05
    L(fr, 3.0 * IN, (y + 0.12) * IN, 13.5 * IN, (y + 0.12) * IN, "med")
L(fr, 13.5 * IN, 0.12 * IN, 13.5 * IN, ((len(ROWS) - 1) * h + 0.12) * IN, "thick")
T(fr, 0, (len(ROWS) * h + 0.3) * IN, "ADDRESSABLE SIGNALING LINE CIRCUIT (CLASS B, 2-HOUR RATED OR SPRINKLERED SHAFT PER "
                                     "NFPA 72 12.4) FROM FACP IN RESIDENTIAL LOBBY 106. SCO = 120 V PHOTOELECTRIC "
                                     "COMBINATION SMOKE/CO ALARMS LISTED TO UL 217 (8TH EDITION OR LATER) AND UL 2034 "
                                     "(BC 907.2.11.6, 915.5.3) ON UNIT CIRCUITS, INTERCONNECTED WITHIN EACH UNIT, NOT ON "
                                     "THE FACP (907.2.11, 915). CO = CO "
                                     "DETECTOR WITH SOUNDER BASE ON THE FACP IN THE A-2 AND M SPACES OVER THE GARAGE, STA = "
                                     "AMBER CO VISUAL APPLIANCE WITHIN 10 FT (BC 915.1.2, 1 RCNY 915-01).",
  "1/16", width=14 * IN)

# ---- grounding riser (12" = 1'-0")
gr = dv("E-701.1 GROUNDING AND BONDING RISER", 1, "GROUNDING AND BONDING RISER")
R(gr, 0, 4.0 * IN, 3.0 * IN, 5.0 * IN, "med")
T(gr, 0.2 * IN, 4.4 * IN, f"MSB NEUTRAL BAR + MBJ {MBJ_KCMIL} KCMIL", "1/16")
L(gr, 1.5 * IN, 4.0 * IN, 1.5 * IN, 2.0 * IN, "thick")
L(gr, 0.3 * IN, 2.0 * IN, 6.9 * IN, 2.0 * IN, "thick")
for i, (xx, s) in enumerate(((0.6, "CONCRETE-ENCASED\nELECTRODE (FOOTING\nREBAR, 20 FT), #4 CU\n(250.66(B))"),
                             (3.4, f"STRUCTURAL STEEL,\nBONDED (250.104(C)),\nNOT AN ELECTRODE ON\nFOOTINGS, #{DES['gec']} CU"),
                             (6.2, f"METAL UNDERGROUND WATER\nPIPE, WITHIN 5 FT OF ENTRY\n(250.52(A)(1), 250.68(C)(1)),\n"
                                   f"#{DES['gec']} CU FROM THE MSB"))):
    L(gr, (xx + 0.5) * IN, 2.0 * IN, (xx + 0.5) * IN, 1.2 * IN, "med")
    T(gr, xx * IN, 1.0 * IN, s, "1/16", width=2.6 * IN)
T(gr, 1.65 * IN, 3.7 * IN, f"GEC #{DES['gec']} CU, CONTINUOUS OR\nIRREVERSIBLE SPLICES (250.64(C))", "1/16", width=2.6 * IN)
# fire alarm service switch: its own GEC to the electrode system at the water pipe, not to the MSB GEC
# (NYC EC 760.33(A); individual GEC, 250.64(D)(2))
L(gr, 6.4 * IN, 1.2 * IN, 8.6 * IN, 1.2 * IN, "thick")
R(gr, 6.6 * IN, 4.0 * IN, 9.6 * IN, 5.0 * IN, "med")
T(gr, 6.75 * IN, 4.75 * IN, "FIRE ALARM SERVICE SWITCH:\nNEUTRAL BAR + MBJ (250.24(B), (C))", "1/16", width=2.8 * IN)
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
                         "THE MSB GEC (NYC EC 760.33(A); 250.64(D)(2)), CONTINUOUS (250.64(C)), IN RACEWAY WITH A FERROUS "
                         "RACEWAY BONDED AT BOTH ENDS (250.64(B), (E)); "
                         f"#{FEED['FACP']['egc']} GREEN INSULATED EGC TO THE FACP (760.33(B), TABLE 250.122)")):
    T(gr, 10.0 * IN, (5.0 - i * 0.55) * IN, f"{i + 1}. {s}", "1/16", width=6.5 * IN)

# ---- typical mounting heights (12" = 1'-0")
mh = dv("E-701.2 TYPICAL MOUNTING HEIGHTS", 1, "TYPICAL MOUNTING HEIGHTS (TO CENTERLINE, ABOVE FINISHED FLOOR)")
L(mh, 0, 0, 10 * IN, 0, "thick")
T(mh, 0, -0.25 * IN, "FINISHED FLOOR", "1/16")
HT = [("RECEPTACLE", 18), ("RECEPTACLE ABOVE COUNTER", 44), ("SWITCH / DIMMER / LV STATION", 48), ("THERMOSTAT (BY HVAC)", 48),
      ("FIRE ALARM ANNUNCIATOR", 60), ("PANELBOARD TOP CB HANDLE <= 6'-7\" (240.24(A))", 79), ("EXIT SIGN (BOTTOM >= 80 IN)", 90),
      ("WALL SCONCE (EXTERIOR)", 96)]
for i, (s, inch) in enumerate(HT):
    xx = 0.4 + i * 1.2
    y = inch / 96.0 * 3.0           # 1 in on paper = 32 in of height
    L(mh, xx * IN, 0, xx * IN, y * IN, "thin")
    C(mh, xx * IN, y * IN, 0.06 * IN)
    T(mh, (xx + 0.08) * IN, (y + 0.1) * IN, f"{inch}\"", "1/16")
    T(mh, (xx - 0.05) * IN, (-0.5 - (i % 2) * 0.45) * IN, s, "1/16", width=1.6 * IN)
T(mh, 0, 3.4 * IN, "ACCESSIBLE REACH 15-48 IN (ICC A117.1 308, NYC BC CHAPTER 11). VERTICAL SCALE 1 IN = 32 IN.", "1/16",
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
WS_HT = {}
for _n, (_w, _d, _ws, _h) in EQUIP_P05.items():
    WS_HT.setdefault(max(6.5, _h), []).append(_n)
WS_HEIGHTS = ", ".join(f"{ft_in(h)} AT {join(ns).upper()}" for h, ns in sorted(WS_HT.items(), reverse=True))
MON_TXT = monitoring_text()


def num_range(nums):
    n = [int(x) for x in nums]
    return f"{nums[0]}-{nums[-1]}" if len(n) > 2 and n == list(range(n[0], n[-1] + 1)) else join(nums).upper()


LEVEL_ORDER = ("Parking", "L1 - Block 35", "L1 - Block 37", "L1 - Block 43", "M1", "L2", "L3", "L4", "L5", "R2",
               "Green Roof Hardscape")
EXT_PLACE = {"park": "POCKET PARK 104", "canopy": "COVERED DINING 103", "roof": "GREEN ROOF R100",
             "band": "BANDSTAND R101", "ent": "ENTRANCES"}


def off_plan_luminaires():
    """Luminaires that no lighting plan shows. b5_views.py shows a plan's own level only (the 'not on' filters) and
    crops it, so a luminaire is on a plan when a lighting view has its level and its point is inside the crop."""
    views = [v for v in VIEWS if v["kind"] == "ltg"]
    lums = [e for e in PLACE["elements"] if e["cat"] == "luminaire"]
    off = [e for e in lums if not any(v["level"] == e["level"] and v["crop"][0] <= e["x"] <= v["crop"][2]
                                      and v["crop"][1] <= e["y"] <= v["crop"][3] for v in views)]
    return views, lums, off


def off_plan_text(off, views):
    """'L2 27 (MEZZANINE DINING 200 H 11, ...); ...': the luminaires no plan shows, by level, room and type."""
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
        label = lvl + (", OUTSIDE ITS PLAN VIEW" if any(v["level"] == lvl for v in views) else "")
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
        parts.append(f"TYPE L IS SHOWN IN UNITS {num_range(units)} ({', '.join(lv)}); THE OTHER {len(other)} DWELLING "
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
         "2022 NYC BUILDING CODE 406.4.10 (AS AMENDED BY LL55/2024), 907, 1008, 2702, 3002; NFPA 72 AS REFERENCED.\n"
         "2. ALL WORK SUBJECT TO DOB ELECTRICAL PERMIT AND INSPECTION; CON EDISON SERVICE APPLICATION (EO-2080 REQUIREMENTS "
         "FOR METERING, CT CABINET AND SERVICE TERMINATION).\n"
         "3. WORKING SPACE AND DEDICATED SPACE PER 110.26 AT ALL PANELS; SEE E-401 FOR THE MAIN ELECTRICAL ROOM.\n"
         "4. AFCI (210.12) AND GFCI (210.8) PROTECTION IN DWELLING UNITS PER THE NYC EC; TAMPER-RESISTANT RECEPTACLES (406.12).\n"
         "5. COPPER CONDUCTORS, THHN/THWN-2, 75 C TERMINATION RATING. NO ALUMINUM. MC CABLE PERMITTED ONLY WHERE THE NYC "
         "EC ALLOWS IT; EMT/RMC RACEWAYS ELSEWHERE.\n"
         "6. AUTODESK SNOWDON TOWERS SAMPLE MODELS (ARCHITECTURE, STRUCTURE, HVAC, PLUMBING) ARE LINKED AS BACKGROUNDS. "
         "THE ELECTRICAL DESIGN, FAMILIES AND CALCULATIONS ARE ORIGINAL TO THIS PORTFOLIO STUDY.")
NOTES = {
    "E-001": [(22.4, 28.2, CRIT, "3/32", 12.6), (22.4, 15.6, CODES, "3/32", 12.6)],
    "ltg": "LIGHTING NOTES\n1. LUMINAIRE TYPES, LUMENS, WATTS AND EFFICACY: SEE LIGHTING FIXTURE SCHEDULE ON E-601; IES FILES "
           "SNW-<TYPE>.IES (RVT-01).\n2. CONTROLS PER NYCECC C405.2: OCCUPANCY / VACANCY SENSORS, TIME SWITCH, DAYLIGHT-"
           "RESPONSIVE CONTROL IN PRIMARY AND SECONDARY SIDELIT ZONES, 0-10 V DIMMING. NETWORKED ROOM CONTROLLERS AT LV "
           "STATIONS. DEMAND-RESPONSIVE CONTROL (C405.2.8): GENERAL LIGHTING IN THE OFFICES (301, 401, 501) AND RETAIL "
           "(105, 108, 109) DIMS TO 80 % OR LESS WITHIN 15 MIN ON A UTILITY DEMAND-RESPONSE SIGNAL.\n3. SHADED "
           f"LUMINAIRES ARE FED FROM LP-EM (CENTRAL INVERTER ELI-1): {em_text(True)}. "
           f"{exit_text(True)}, ON LP-EM (BC 1013.1, 1013.5). MINIMUM 1 FC AVERAGE, 0.1 FC AT ANY POINT ALONG THE EGRESS "
           "PATH, 40:1 MAX/MIN (BC 1008.3.5); SEE LTG-01.\n4. CIRCUIT TAGS SHOW PANEL-CIRCUIT; "
           "HOMERUNS AND BRANCH WIRING NOT SHOWN (MODEL CIRCUITS DRIVE THE PANEL SCHEDULES).",
    "pwr": "POWER NOTES\n1. DEVICE TAGS SHOW PANEL-CIRCUIT FROM THE MODEL CIRCUITS; SEE PANEL SCHEDULES E-601 TO E-610.\n"
           "2. GFCI PROTECTION PER 210.8 (KITCHENS, BATHROOMS, GARAGE, OUTDOORS, WITHIN 6 FT OF SINKS); AFCI PER 210.12 "
           "IN DWELLING UNITS.\n3. CONTROLLED RECEPTACLES: AT LEAST 50 % OF 125 V 15/20 A RECEPTACLES IN PRIVATE OFFICES, "
           "OPEN OFFICES AND CONFERENCE ROOMS, AUTOMATICALLY CONTROLLED AND MARKED (NYCECC C405.13, NEC 406.3(E)).\n"
           "4. EQUIPMENT CONNECTIONS: SEE EQUIPMENT CONNECTION SCHEDULE E-601; VERIFY NAMEPLATE DATA WITH APPROVED "
           "SUBMITTALS BEFORE ROUGH-IN.",
    "E-301": "FIRE ALARM NOTES\n1. GOVERNING REQUIREMENT: NYC BC 907.2.9 (GROUP R-2 WITH MORE THAN 16 DWELLING UNITS AND UNITS "
             "THREE OR MORE STORIES ABOVE THE LOWEST LEVEL OF EXIT DISCHARGE). NYC BC 907.2.9 REQUIRES A FIRE ALARM SYSTEM "
             "WITHOUT OCCUPANT NOTIFICATION APPLIANCES IN R-2, TRANSMITTING TO AN APPROVED CENTRAL STATION.\n"
             "2. MANUAL FIRE ALARM BOXES: NOT PROVIDED; 907.2 EXCEPTION 2 (R-2) UNLESS THE FIRE DEPARTMENT REQUIRES THEM.\n"
             "3. SMOKE DETECTORS IN EVERY ELECTRICAL, MECHANICAL AND TELEPHONE ROOM, ELEVATOR MACHINE ROOMS AND ELEVATOR "
             "LOBBIES AT ALL 14 LANDINGS, EACH ON ITS OWN LEVEL (RECALL PER ASME A17.1 2.27.3.2); DUCT DETECTOR PER NYC "
             "MC 606.\n"
             "4. SPRINKLER WATERFLOW AND VALVE TAMPER SUPERVISED BY THE FACP (903.4); EXTERIOR WATERFLOW BELL AT THE FDC.\n"
             "5. GROUP B, M AND A-2 PORTIONS ARE BELOW THEIR 907.2 THRESHOLDS (OCCUPANT LOAD, FIRE AREA), SO NO "
             "SEPARATE SYSTEMS ARE TRIGGERED.\n6. DWELLING UNITS: 120 V PHOTOELECTRIC COMBINATION SMOKE/CO ALARMS LISTED "
             "TO UL 217 (8TH EDITION OR LATER) AND UL 2034 (BC 907.2.11.6, 915.5.3), WITH BATTERY BACKUP, INTERCONNECTED "
             f"WITHIN THE UNIT (907.2.11, 915); ONE ON EACH STORY OF THE TWO-STORY UNITS ({', '.join(sorted(D.LOFTS))}: "
             "LOFT STORY, 907.2.11.1 ITEM 3); NOT LESS THAN 6 FT FROM COOKTOPS (907.2.11.3 ITEM 3, PHOTOELECTRIC)."
             + SCO_20 + "\n7. CARBON MONOXIDE "
             "DETECTION (BC 915.1.2, 1 RCNY 915-01): THE BUILDING HAS A FIRE ALARM SYSTEM AND A-2, B AND M OCCUPANCIES, "
             "SO CO DETECTORS WITH SOUNDER BASES, MONITORED AT THE FACP, ARE INSTALLED IN THE A-2 AND M SPACES ON THE FLOOR "
             "ABOVE THE ENCLOSED GARAGE (101, 102, 105, 108, 109), EACH WITH AN AMBER VISUAL APPLIANCE WITHIN 10 FT MARKED "
             "CARBON MONOXIDE. SEE RISER.\n8. FACP POWER: DEDICATED BRANCH CIRCUIT FROM THE FIRE ALARM METER AND FUSED "
             "SWITCH AHEAD OF THE SERVICE MAIN (E-501; NYC EC 760.41(A)(1)); SWITCH PAINTED RED, LOCKED ON AND MARKED FIRE "
             "ALARM CIRCUIT (NYC EC 760.41(D)(2), (E)). BATTERIES (FACP AND NAC/AUXILIARY POWER SUPPLIES) SIZED FOR 24 H "
             "SUPERVISORY FOLLOWED BY 15 MIN AT FULL LOAD (NYC EC 760.41(C)(2); 760.121(B)), FULL LOAD INCLUDING THE CO "
             "SOUNDER BASES, THE AMBER CO VISUAL APPLIANCES AND THE FDC WATERFLOW BELL.",
    "E-401": "ELECTRICAL ROOM NOTES (P05)\n1. WORKING SPACE (110.26(A)): 120/208 V EQUIPMENT IS 0-150 V TO GROUND, SO 3 FT "
             "DEPTH FOR CONDITIONS 1, 2 AND 3; WIDTH THE GREATER OF 30 IN OR THE EQUIPMENT; HEIGHT 6.5 FT OR THE "
             f"EQUIPMENT HEIGHT, WHICHEVER IS GREATER (110.26(A)(3)): {WS_HEIGHTS}. DASHED ZONES SHOW EACH WORKING "
             "SPACE.\n2. LARGE EQUIPMENT (110.26(C)(2)): MSB IS 2500 A AND "
             "OVER 6 FT WIDE. A SINGLE ENTRANCE IS USED UNDER 110.26(C)(2)(b): THE WORKING SPACE IN FRONT OF THE MSB IS "
             "DOUBLED TO 6 FT, AND THE ENTRANCE IS NOT LESS THAN 3 FT FROM THE EQUIPMENT.\n3. PERSONNEL DOOR (110.26(C)(3)): "
             "EQUIPMENT 800 A AND ABOVE IS WITHIN 25 FT OF THE DOOR. THE ARCHITECTURAL MODEL SHOWS DOOR P05 SWINGING INTO "
             "THE ROOM; IT MUST OPEN OUTWARD WITH LISTED PANIC HARDWARE (RFI-01, COORD-01).\n4. DEDICATED ELECTRICAL SPACE "
             "(110.26(E)): NO DUCTS, PIPES OR EQUIPMENT FOREIGN TO THE ELECTRICAL INSTALLATION FROM THE FLOOR TO 6 FT ABOVE "
             "THE EQUIPMENT OR TO THE STRUCTURAL CEILING; SEE COORD-01 FOR THE MODEL CHECK.\n5. ILLUMINATION OF WORKING "
             "SPACES (110.26(D)) BY TYPE F LUMINAIRES; NOT CONTROLLED BY AUTOMATIC MEANS ONLY.\n6. MSB, MC-R AND MC-C ARE "
             "FLOOR-STANDING ON 4 IN HOUSEKEEPING PADS; LP-H AND MP-H WALL-MOUNTED, TOP BREAKER HANDLE NOT OVER 6'-7\" "
             "(240.24(A)).",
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
             "HOUSE (CT METER, HDP). " + MON_TXT.upper()).replace(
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
             "A CONCRETE-ENCASED ELECTRODE.\n3. MOUNTING HEIGHTS ARE TYPICAL UNLESS NOTED ON PLANS; COORDINATE WITH "
             "CASEWORK AND ACCESSIBILITY REQUIREMENTS.",
}

# ------------------------------------------------------------------------------------------------ sheets
SHEETS = [
    dict(number="E-001", name="TITLE SHEET, SHEET INDEX, LEGEND AND DESIGN CRITERIA"),
    dict(number="E-101", name="LIGHTING PLAN - PARKING GARAGE"),
    dict(number="E-102", name="LIGHTING PLAN - STREET LEVEL RETAIL AND RESTAURANT"),
    dict(number="E-103", name="LIGHTING PLAN - OFFICE 401"),
    dict(number="E-104", name="LIGHTING PLAN - LEVEL 4 RESIDENTIAL AND LOFT UNIT 405"),
    dict(number="E-201", name="POWER PLAN - PARKING GARAGE"),
    dict(number="E-202", name="POWER PLAN - STREET LEVEL RETAIL AND RESTAURANT"),
    dict(number="E-203", name="POWER PLAN - OFFICE 401"),
    dict(number="E-204", name="POWER PLAN - LEVEL 4 RESIDENTIAL AND LOFT UNIT 405"),
    dict(number="E-301", name="FIRE ALARM PLAN, RISER AND NOTES"),
    dict(number="E-401", name="ENLARGED MAIN ELECTRICAL ROOM P05"),
    dict(number="E-501", name="ONE-LINE DIAGRAM"),
    dict(number="E-502", name="FEEDER SCHEDULE"),
    dict(number="E-601", name="SCHEDULES - LIGHTING FIXTURES, EQUIPMENT CONNECTIONS, PANELS"),
    dict(number="E-701", name="GROUNDING AND BONDING, TYPICAL MOUNTING HEIGHTS"),
]
# viewport centers in sheet inches (drawing area about x 1.5-36, y 1.5-28.5 on the 42 x 30 title block)
LAYOUT = {
    "E-101.1": (18.5, 18.0), "E-201.1": (18.5, 18.0),
    "E-102.1": (6.4, 19.0), "E-102.2": (15.6, 19.0), "E-102.3": (25.4, 19.0),
    "E-202.1": (6.4, 19.0), "E-202.2": (15.6, 19.0), "E-202.3": (25.4, 19.0),
    "E-103.1": (11.0, 16.5), "E-203.1": (11.0, 16.5),
    "E-104.1": (10.5, 19.5), "E-104.2": (26.0, 19.5), "E-204.1": (10.5, 19.5), "E-204.2": (26.0, 19.5),
    "E-301.1": (14.0, 21.5), "E-301.2": (9.0, 8.9),
    "E-401.1": (8.5, 15.5),
    "E-501.1": (19.3, 18.0), "E-502.1": (18.0, 16.0),
    "E-701.1": (9.5, 20.0), "E-701.2": (27.0, 20.0),
    "E-001.2": (11.0, 9.0),
}
NOTE_POS = {"E-101": (1.8, 8.6, 16.0), "E-201": (1.8, 8.6, 16.0), "E-102": (1.8, 11.2, 16.0), "E-202": (1.8, 11.2, 16.0),
            "E-103": (21.5, 26.0, 14.0), "E-203": (21.5, 26.0, 14.0), "E-104": (1.8, 11.6, 16.0),
            "E-204": (1.8, 11.6, 16.0), "E-301": (19.5, 13.8, 16.0), "E-401": (17.5, 27.0, 18.0), "E-501": (19.0, 8.8, 16.0),
            "E-701": (1.8, 11.0, 18.0)}

OUT = dict(stamp=STAMP, views=VIEWS, zones=ZONES, drafting=DRAFT, sheets=SHEETS, layout=LAYOUT, notes=NOTES,
           note_pos=NOTE_POS,
           project=dict(name="SNOWDON TOWERS - ELECTRICAL", number="SNW-E-2026",
                        address="BROOKLYN, NY (ASSUMED SITE)", client="PORTFOLIO STUDY",
                        status=STAMP, issue="2026-12-11"))
if __name__ == "__main__":
    json.dump(OUT, open(os.path.join(ROOT, "data", "sheetset.json"), "w"), indent=0)
    print(len(VIEWS), "plan views,", len(DRAFT), "drafting views,", len(SHEETS), "sheets,", len(ZONES), "zones")
    for v in DRAFT:
        print(v["name"], len(v["lines"]), "lines", len(v["arcs"]), "arcs", len(v["texts"]), "texts")
