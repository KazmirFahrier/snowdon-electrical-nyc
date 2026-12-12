# COORD-01 model check: electrical elements against the linked structure, HVAC and plumbing (hard clashes), plus
# NEC 110.26 working-space and dedicated-space solids for the P05 equipment against everything in the links.
# Writes C:\Users\Public\RVT\data\coord.json.
import clr
clr.AddReference("RevitAPI")
import os
import json
import System
from System.Collections.Generic import List
from Autodesk.Revit.DB import (FilteredElementCollector, ElementId, XYZ, Line, CurveLoop, Options, Solid,
                               GeometryInstance, GeometryCreationUtilities, ElementIntersectsSolidFilter, SolidUtils,
                               BuiltInCategory, RevitLinkInstance, ElementMulticategoryFilter, ViewDetailLevel,
                               Outline, BoundingBoxIntersectsFilter, Transform)

PUB = r"C:\Users\Public\RVT"
P = json.load(open(os.path.join(PUB, "data", "place.json")))
PL = json.load(open(os.path.join(PUB, "data", "placed.json")))
S = json.load(open(os.path.join(PUB, "data", "sheetset.json")))
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]

LINKS = {}
for li in FilteredElementCollector(d).OfClass(RevitLinkInstance):
    for k in ("Architectural", "Structural", "HVAC", "Plumbing"):
        if k in li.Name:
            LINKS[k] = li
HARD = {
    "Structural": [BuiltInCategory.OST_StructuralFraming, BuiltInCategory.OST_StructuralColumns,
                   BuiltInCategory.OST_Floors],
    "HVAC": [BuiltInCategory.OST_DuctCurves, BuiltInCategory.OST_DuctFitting, BuiltInCategory.OST_MechanicalEquipment,
             BuiltInCategory.OST_DuctTerminal],
    "Plumbing": [BuiltInCategory.OST_PipeCurves, BuiltInCategory.OST_PipeFitting, BuiltInCategory.OST_PlumbingFixtures,
                 BuiltInCategory.OST_MechanicalEquipment],
}
FOREIGN = {  # 110.26(E)(1)(a): systems foreign to the electrical installation
    "HVAC": HARD["HVAC"], "Plumbing": HARD["Plumbing"] + [BuiltInCategory.OST_Sprinklers],
}
OBSTRUCT = {  # anything that blocks a working space
    "Architectural": [BuiltInCategory.OST_Walls, BuiltInCategory.OST_Doors, BuiltInCategory.OST_Casework,
                      BuiltInCategory.OST_GenericModel],
    "Structural": [BuiltInCategory.OST_StructuralColumns, BuiltInCategory.OST_StructuralFraming],
    "HVAC": HARD["HVAC"], "Plumbing": HARD["Plumbing"],
}


def solids(el):
    opt = Options()
    opt.DetailLevel = ViewDetailLevel.Fine
    out = []
    geo = el.get_Geometry(opt)
    if geo is None:
        return out
    for g in geo:
        if isinstance(g, GeometryInstance):
            for gg in g.GetInstanceGeometry():
                if isinstance(gg, Solid) and gg.Volume > 1e-6:
                    out.append(gg)
        elif isinstance(g, Solid) and g.Volume > 1e-6:
            out.append(g)
    return out


def outline_of(s):
    # axis-aligned box around a solid, for the quick bounding-box filter that runs before the slow solid filter
    bb = s.GetBoundingBox()
    t = bb.Transform
    pts = [t.OfPoint(XYZ(x, y, z)) for x in (bb.Min.X, bb.Max.X) for y in (bb.Min.Y, bb.Max.Y)
           for z in (bb.Min.Z, bb.Max.Z)]
    return Outline(XYZ(min(p.X for p in pts) - 0.01, min(p.Y for p in pts) - 0.01, min(p.Z for p in pts) - 0.01),
                   XYZ(max(p.X for p in pts) + 0.01, max(p.Y for p in pts) + 0.01, max(p.Z for p in pts) + 0.01))


def hits(solid, link, cats):
    ld = link.GetLinkDocument()
    tf = link.GetTotalTransform()
    s = solid if tf.IsIdentity else SolidUtils.CreateTransformed(solid, tf.Inverse)
    f = ElementMulticategoryFilter(List[BuiltInCategory](cats))
    out = []
    for e in (FilteredElementCollector(ld).WherePasses(f).WherePasses(BoundingBoxIntersectsFilter(outline_of(s)))
              .WherePasses(ElementIntersectsSolidFilter(s))):
        z = [None, None]
        bb = e.get_BoundingBox(None)
        if bb is not None:
            z0, z1 = tf.OfPoint(bb.Min).Z, tf.OfPoint(bb.Max).Z
            z = [round(min(z0, z1), 2), round(max(z0, z1), 2)]
        out.append(dict(link=link.Name.split(":")[0].replace(".rvt", "").strip(), link_id=e.Id.Value,
                        link_cat=e.Category.Name if e.Category else "", link_name=(e.Name or "")[:60],
                        link_z=z))
    return out


from Autodesk.Revit.DB import Level  # noqa: E402
LV = {l.Name: l.Elevation for l in FilteredElementCollector(d).OfClass(Level)}
EL = {e["key"]: e for e in P["elements"]}
clashes = []
checked = 0
for key, eid in PL.items():
    e = EL.get(key)
    if e is None or e["cat"] not in ("luminaire", "panel", "device", "fa"):
        continue
    if e["params"].get("Comments") == "SCHEDULE LOAD":
        continue
    inst = d.GetElement(ElementId(System.Int64(eid)))
    if inst is None:
        continue
    checked += 1
    for s in solids(inst):
        for lk, cats in HARD.items():
            if lk in LINKS:
                for h in hits(s, LINKS[lk], cats):
                    lz = LV.get(e["level"], 0.0)
                    if h["link_z"][0] is not None:
                        h["link_z"] = [round(h["link_z"][0] - lz, 2), round(h["link_z"][1] - lz, 2)]
                    clashes.append(dict(key=key, cat=e["cat"], type=e["type"], level=e["level"], x=e["x"], y=e["y"],
                                        z_off=e["off"], **h))
# de-duplicate (one host element can hit the same link element through several solids)
seen = set()
uniq = []
for c in clashes:
    k = (c["key"], c["link"], c["link_id"])
    if k not in seen:
        seen.add(k)
        uniq.append(c)

# 110.26 zones in P05 (Parking level)
lvl_z = LV["Parking"]
# P05 sits under Block 43: the structural ceiling is the underside of the L1 - Block 43 slab (about 1 ft thick)
ceil_z = LV.get("L1 - Block 43", lvl_z + 14.0) - 1.0
RESULT["p05_clear_height_ft"] = round(ceil_z - lvl_z, 2)
# (width, depth, top above the floor) in ft. MSB, HDP, MC-R and MC-C stand on 4 in housekeeping pads (E-401 note 6),
# so their tops are 4 in above the bare equipment height. The working space runs from the floor to 6.5 ft or the
# top of the equipment, whichever is greater (110.26(A)(3)); the dedicated space to 6 ft above that top (110.26(E)).
PAD = 4 / 12.0
DEDIC = {"MSB": (12.0, 3.0, 7.5 + PAD), "HDP": (6.0, 2.0, 7.5 + PAD), "MC-R": (8.0, 1.0, 7.0 + PAD),
         "MC-C": (4.0, 1.0, 7.0 + PAD), "LP-H": (1.67, 0.5, 6.5), "MP-H": (1.67, 0.5, 6.5)}
zones = []
for z in S["zones"]:
    if z.get("outline"):                    # an equipment outline drawn on E-401 (FA-SW), not a working space
        continue
    pts = z["pts"]
    loop = CurveLoop()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        loop.Append(Line.CreateBound(XYZ(a[0], a[1], lvl_z + 0.05), XYZ(b[0], b[1], lvl_z + 0.05)))
    ws = GeometryCreationUtilities.CreateExtrusionGeometry(List[CurveLoop]([loop]), XYZ.BasisZ,
                                                           max(6.5, DEDIC.get(z["name"], (0, 0, 6.5))[2]))
    found = []
    for lk, cats in OBSTRUCT.items():
        if lk in LINKS:
            found += hits(ws, LINKS[lk], cats)
    zones.append(dict(equipment=z["name"], kind="working space 110.26(A)", hits=found))
# dedicated space: equipment footprint from the floor to 6 ft above the equipment or the structural ceiling,
# whichever is lower (110.26(E)(1)(a))
import math  # noqa: E402
for e in P["elements"]:
    if e["cat"] != "panel" or e["params"]["panel_name"] not in DEDIC:
        continue
    w, dep, ht = DEDIC[e["params"]["panel_name"]]
    r = e["rot"]
    ux, uy, nx, ny = math.cos(r), math.sin(r), -math.sin(r), math.cos(r)
    c = [(e["x"] - ux * w / 2, e["y"] - uy * w / 2), (e["x"] + ux * w / 2, e["y"] + uy * w / 2),
         (e["x"] + ux * w / 2 + nx * dep, e["y"] + uy * w / 2 + ny * dep), (e["x"] - ux * w / 2 + nx * dep, e["y"] - uy * w / 2 + ny * dep)]
    loop = CurveLoop()
    for a, b in zip(c, c[1:] + c[:1]):
        loop.Append(Line.CreateBound(XYZ(a[0], a[1], lvl_z + 0.05), XYZ(b[0], b[1], lvl_z + 0.05)))
    ds = GeometryCreationUtilities.CreateExtrusionGeometry(List[CurveLoop]([loop]), XYZ.BasisZ,
                                                           min(ht + 6.0, ceil_z - lvl_z - 0.05))
    found = []
    for lk, cats in FOREIGN.items():
        if lk in LINKS:
            found += hits(ds, LINKS[lk], cats)
    zones.append(dict(equipment=e["params"]["panel_name"], kind="dedicated space 110.26(E)(1)(a)", hits=found,
                      level=e["level"]))

# every other panelboard, inverter and switch in the building: the same dedicated space, up to the structural
# ceiling (the next full floor above, less 1 ft of slab; the split street levels and the M1 mezzanine are skipped),
# or for a panel on a wall of a room to the underside of the structure over it where that is lower (place.py
# dedicated_top, ft over the panel's floor: the M1 mezzanine over KP-101 included)
FULL = ["Parking", "L1 - Block 43", "L2", "L3", "L4", "L5", "R2"]


def dedicated_top(e):
    """place.py dedicated_top of a panel (ft over its floor), None where place.json gives none; a value that does not
    read is logged in RESULT and left out (the structural ceiling holds)."""
    v = e["params"].get("dedicated_top")
    if v is None:
        return None
    try:
        return float(v)
    except Exception as ex:
        RESULT.setdefault("dedicated_top_failed", {})[e["params"].get("panel_name") or e["key"]] = str(ex)[:160]
        return None


def struct_ceiling(level):
    z0 = LV[level]
    ups = [LV[n] for n in FULL if n in LV and LV[n] > z0 + 7.0]
    return (min(ups) - 1.0 - z0) if ups else 14.0


DS = {}
for e in P["elements"]:
    if e["cat"] != "panel" or e["params"]["panel_name"] in DEDIC or e["level"] not in LV:
        continue
    w, dep, ht = 1.67, 0.5, 6.5
    # from the panel's own floor: its offset from the level (place.py: RP-108 stands on the floor of retail 108,
    # 3.458 ft below its level)
    off = float(e.get("off") or 0.0)
    lz = LV[e["level"]] + off
    r = e["rot"]
    ux, uy, nx, ny = math.cos(r), math.sin(r), -math.sin(r), math.cos(r)
    c = [(e["x"] - ux * w / 2, e["y"] - uy * w / 2), (e["x"] + ux * w / 2, e["y"] + uy * w / 2),
         (e["x"] + ux * w / 2 + nx * dep, e["y"] + uy * w / 2 + ny * dep), (e["x"] - ux * w / 2 + nx * dep, e["y"] - uy * w / 2 + ny * dep)]
    loop = CurveLoop()
    for a, b in zip(c, c[1:] + c[:1]):
        loop.Append(Line.CreateBound(XYZ(a[0], a[1], lz + 0.05), XYZ(b[0], b[1], lz + 0.05)))
    top, dt = min(ht + 6.0, struct_ceiling(e["level"]) - off - 0.05), dedicated_top(e)
    if dt is not None and dt > 0.5:
        top = min(top, dt - 0.1)
    ds = GeometryCreationUtilities.CreateExtrusionGeometry(List[CurveLoop]([loop]), XYZ.BasisZ, top)
    found = []
    for lk, cats in FOREIGN.items():
        if lk in LINKS:
            for h in hits(ds, LINKS[lk], cats):
                if h["link_z"][0] is not None:
                    h["link_z"] = [round(h["link_z"][0] - lz, 2), round(h["link_z"][1] - lz, 2)]
                found.append(h)
    DS[e["params"]["panel_name"]] = (ds, e)
    zones.append(dict(equipment=e["params"]["panel_name"], kind="dedicated space 110.26(E)(1)(a)", hits=found,
                      level=e["level"]))

# ---- nearest clear positions: for each clashing element, up to four offsets (ft) at which none of its solids meets
# the linked structure, ducts or pipes; calcs/nudges.py picks one and keeps it in data/nudges.json.  Ceiling elements
# move in plan; wall-mounted ones (exit signs, wall lights, devices, controls) along the wall or down.
RAD = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0)
PLAN = [(r * math.cos(k * math.pi / 4), r * math.sin(k * math.pi / 4), 0.0) for r in RAD for k in range(8)]


def wall_cands(rot):
    ux, uy = math.cos(rot), math.sin(rot)
    out = []
    for r in RAD:
        out += [(r * ux, r * uy, 0.0), (-r * ux, -r * uy, 0.0), (0.0, 0.0, -r)]
    return out


def clear_at(sols, off, cats_by_link):
    tr = Transform.CreateTranslation(XYZ(off[0], off[1], off[2]))
    for s in sols:
        ts = SolidUtils.CreateTransformed(s, tr)
        for lk, cats in cats_by_link.items():
            if lk in LINKS and hits(ts, LINKS[lk], cats):
                return False
    return True


fixes = {}
for key in sorted(set(c["key"] for c in uniq)):
    e = EL[key]
    inst = d.GetElement(ElementId(System.Int64(PL[key])))
    sols = solids(inst)
    cands = wall_cands(e["rot"]) if key.split(":")[0] in ("exit", "ext", "dev", "ctrl") else PLAN
    ok = []
    for off in cands:
        if clear_at(sols, off, HARD):
            ok.append([round(off[0], 3), round(off[1], 3), round(off[2], 3)])
            if len(ok) >= 4:
                break
    fixes[key] = ok

# panels with something foreign in the dedicated space: slide along the wall until the space is clear, the panel body
# meets nothing and the 3 ft working space in front meets no wall, door or casework it did not meet before
panel_fixes = {}
for z in zones:
    name = z["equipment"]
    if not z["hits"] or name not in DS:
        continue
    ds, e = DS[name]
    w, dep = 1.67, 0.5
    lz = LV[e["level"]] + float(e.get("off") or 0.0)
    r = e["rot"]
    ux, uy, nx, ny = math.cos(r), math.sin(r), -math.sin(r), math.cos(r)
    ww = max(2.5, w)
    c = [(e["x"] - ux * ww / 2 + nx * dep, e["y"] - uy * ww / 2 + ny * dep),
         (e["x"] + ux * ww / 2 + nx * dep, e["y"] + uy * ww / 2 + ny * dep),
         (e["x"] + ux * ww / 2 + nx * (dep + 3.0), e["y"] + uy * ww / 2 + ny * (dep + 3.0)),
         (e["x"] - ux * ww / 2 + nx * (dep + 3.0), e["y"] - uy * ww / 2 + ny * (dep + 3.0))]
    loop = CurveLoop()
    for a, b in zip(c, c[1:] + c[:1]):
        loop.Append(Line.CreateBound(XYZ(a[0], a[1], lz + 0.05), XYZ(b[0], b[1], lz + 0.05)))
    ws = GeometryCreationUtilities.CreateExtrusionGeometry(List[CurveLoop]([loop]), XYZ.BasisZ, 6.5)

    def ws_hits(off):
        t = SolidUtils.CreateTransformed(ws, Transform.CreateTranslation(XYZ(off[0], off[1], 0.0)))
        out = set()
        for lk, cats in OBSTRUCT.items():
            if lk in LINKS:
                out |= set((h["link"], h["link_id"]) for h in hits(t, LINKS[lk], cats))
        return out

    base = ws_hits((0.0, 0.0))
    body = solids(d.GetElement(ElementId(System.Int64(PL["panel:" + name])))) if ("panel:" + name) in PL else []
    # nearest first, in 3 in steps: a short wall segment (a unit entry between a closet and the door) may leave
    # only a few inches of play
    for a in [s_ * k_ * 0.25 for k_ in range(1, 17) for s_ in (1.0, -1.0)]:
        off = (ux * a, uy * a, 0.0)
        if not clear_at([ds], off, FOREIGN):
            continue
        if body and not clear_at(body, off, HARD):
            continue
        if ws_hits(off) - base:
            continue
        panel_fixes[name] = [round(off[0], 3), round(off[1], 3)]
        break

json.dump(dict(checked=checked, clashes=uniq, zones=zones, fixes=fixes, panel_fixes=panel_fixes),
          open(os.path.join(PUB, "data", "coord.json"), "w"), indent=1)
RESULT["fixes"] = sum(1 for v in fixes.values() if v)
RESULT["no_fix"] = [k for k, v in fixes.items() if not v]
RESULT["panel_fixes"] = panel_fixes
RESULT["checked"] = checked
RESULT["clashes"] = len(uniq)
RESULT["zones"] = [(z["equipment"], z["kind"], len(z["hits"])) for z in zones]
