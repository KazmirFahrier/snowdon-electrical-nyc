# Export the glazing and walls of the linked architectural model, for the daylight zones (lighting.py) and for
# keeping labels off walls (annotate.py): windows (width, height, sill and head heights, facing), curtain walls
# (storefronts) with their panels, all walls (location line, width, base and height), the link levels with their
# elevations, and the state of every Revit link (for the backup notes). Runs in the open SNW-E model; the links
# are placed origin to origin (b1_project.py), and every point is still passed through the link transform.
# Writes C:\Users\Public\RVT\data\export_glazing.json.
import clr
clr.AddReference("RevitAPI")
import io
import json
import os
from Autodesk.Revit.DB import (BuiltInCategory, BuiltInParameter, ExternalFileUtils, FamilyInstance,
                               FilteredElementCollector, Level, ModelPathUtils, RevitLinkInstance, RevitLinkType,
                               Wall, WallKind)

DATA = r"C:\Users\Public\RVT\data"
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]


def eid(x):
    return x.Value if hasattr(x, "Value") else x.IntegerValue


def r4(v):
    return round(float(v), 4)


def lvl_name(doc, el):
    try:
        lid = el.LevelId
        if lid is not None and eid(lid) > 0:
            return doc.GetElement(lid).Name
    except Exception:
        pass
    for bip in (BuiltInParameter.FAMILY_LEVEL_PARAM, BuiltInParameter.WALL_BASE_CONSTRAINT):
        try:
            p = el.get_Parameter(bip)
            if p is not None and p.HasValue:
                lv = doc.GetElement(p.AsElementId())
                if lv is not None:
                    return lv.Name
        except Exception:
            pass
    return None


def dpar(el, bips=(), names=()):
    """First double value found among built-in parameters, then named parameters, of the element."""
    for bip in bips:
        try:
            p = el.get_Parameter(bip)
            if p is not None and p.HasValue:
                return p.AsDouble()
        except Exception:
            pass
    for n in names:
        try:
            p = el.LookupParameter(n)
            if p is not None and p.HasValue:
                return p.AsDouble()
        except Exception:
            pass
    return None


def fam_type(doc, el):
    t = doc.GetElement(el.GetTypeId())
    fam = None
    try:
        fam = el.Symbol.Family.Name
    except Exception:
        try:
            fam = t.FamilyName
        except Exception:
            pass
    return fam, (t.Name if t is not None else None)


link = None
for li in FilteredElementCollector(d).OfClass(RevitLinkInstance):
    ld = li.GetLinkDocument()
    if ld is not None and "Architectural" in ld.Title:
        link = (li, ld)
        break
if link is None:
    raise Exception("architectural link not loaded")
li, ld = link
T = li.GetTotalTransform()


def P(p):
    q = T.OfPoint(p)
    return [r4(q.X), r4(q.Y), r4(q.Z)]


def V(v):
    q = T.OfVector(v)
    return [r4(q.X), r4(q.Y), r4(q.Z)]


def bbox(el):
    try:
        bb = el.get_BoundingBox(None)
        if bb is None:
            return None
        a, b = P(bb.Min), P(bb.Max)
        return [[min(a[i], b[i]) for i in range(3)], [max(a[i], b[i]) for i in range(3)]]
    except Exception:
        return None


out = {"link": ld.Title, "transform_is_identity": T.IsIdentity, "levels": [], "windows": [], "curtain_walls": [],
       "walls": [], "links": []}
for lv in FilteredElementCollector(ld).OfClass(Level):
    out["levels"].append({"name": lv.Name, "elevation": r4(lv.Elevation)})

for el in FilteredElementCollector(ld).OfCategory(BuiltInCategory.OST_Windows).WhereElementIsNotElementType():
    fam, typ = fam_type(ld, el)
    sym = ld.GetElement(el.GetTypeId())
    w = dpar(el, (BuiltInParameter.WINDOW_WIDTH, BuiltInParameter.FAMILY_WIDTH_PARAM), ("Width",))
    if w is None and sym is not None:
        w = dpar(sym, (BuiltInParameter.WINDOW_WIDTH, BuiltInParameter.FAMILY_WIDTH_PARAM), ("Width", "Rough Width"))
    h = dpar(el, (BuiltInParameter.WINDOW_HEIGHT, BuiltInParameter.FAMILY_HEIGHT_PARAM), ("Height",))
    if h is None and sym is not None:
        h = dpar(sym, (BuiltInParameter.WINDOW_HEIGHT, BuiltInParameter.FAMILY_HEIGHT_PARAM), ("Height", "Rough Height"))
    row = {"id": eid(el.Id), "family": fam, "type": typ, "level": lvl_name(ld, el),
           "width": None if w is None else r4(w), "height": None if h is None else r4(h),
           "sill": dpar(el, (BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM,)),
           "head": dpar(el, (BuiltInParameter.INSTANCE_HEAD_HEIGHT_PARAM,)), "bbox": bbox(el)}
    for k in ("sill", "head"):
        if row[k] is not None:
            row[k] = r4(row[k])
    try:
        row["pt"] = P(el.Location.Point)
    except Exception:
        row["pt"] = None
    try:
        row["facing"] = V(el.FacingOrientation)
        row["hand"] = V(el.HandOrientation)
    except Exception:
        pass
    try:
        row["host"] = eid(el.Host.Id) if el.Host is not None else None
    except Exception:
        row["host"] = None
    out["windows"].append(row)


def curve_pts(c):
    try:
        return [P(c.GetEndPoint(0)), P(c.GetEndPoint(1))], c.GetType().Name
    except Exception:
        return None, None


for w in FilteredElementCollector(ld).OfClass(Wall):
    try:
        kind = str(w.WallType.Kind)
    except Exception:
        kind = "?"
    c = None
    try:
        c = w.Location.Curve
    except Exception:
        pass
    pts, ctype = curve_pts(c) if c is not None else (None, None)
    row = {"id": eid(w.Id), "type": w.Name, "kind": kind, "level": lvl_name(ld, w),
           "width": r4(w.Width) if kind != "Curtain" else 0.0, "pts": pts, "curve": ctype,
           "base_offset": dpar(w, (BuiltInParameter.WALL_BASE_OFFSET,)),
           "height": dpar(w, (BuiltInParameter.WALL_USER_HEIGHT_PARAM,)), "bbox": bbox(w)}
    if ctype == "Arc":
        try:
            row["tess"] = [P(p) for p in c.Tessellate()]
        except Exception:
            pass
    try:
        row["orientation"] = V(w.Orientation)
    except Exception:
        pass
    for k in ("base_offset", "height"):
        if row[k] is not None:
            row[k] = r4(row[k])
    out["walls"].append(row)
    if kind == "Curtain" or w.CurtainGrid is not None:
        panels = []
        try:
            for pid in w.CurtainGrid.GetPanelIds():
                p = ld.GetElement(pid)
                if p is None:
                    continue
                fam, typ = fam_type(ld, p)
                panels.append({"id": eid(pid), "category": p.Category.Name if p.Category else None,
                               "family": fam, "type": typ, "bbox": bbox(p)})
        except Exception as ex:
            LOG("panels failed", eid(w.Id), ex)
        cw = dict(row)
        cw["panels"] = panels
        out["curtain_walls"].append(cw)

for lt in FilteredElementCollector(d).OfClass(RevitLinkType):
    r = {"name": lt.Name, "status": str(lt.GetLinkedFileStatus())}
    try:
        ref = ExternalFileUtils.GetExternalFileReference(d, lt.Id)
        r["path"] = ModelPathUtils.ConvertModelPathToUserVisiblePath(ref.GetAbsolutePath())
        r["path_type"] = str(ref.PathType)
    except Exception as ex:
        r["error"] = str(ex)
    try:
        r["nested"] = lt.IsNestedLink
    except Exception:
        pass
    out["links"].append(r)

with io.open(os.path.join(DATA, "export_glazing.json"), "w", encoding="utf-8") as f:
    f.write(json.dumps(out))
RESULT.update({"windows": len(out["windows"]), "curtain_walls": len(out["curtain_walls"]), "walls": len(out["walls"]),
               "levels": len(out["levels"]), "identity": out["transform_is_identity"], "links": out["links"]})
