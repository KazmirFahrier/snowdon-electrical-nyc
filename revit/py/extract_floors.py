# Export the floors (slabs) and roofs of the linked architectural and structural models: what stands above each
# luminaire and sensor (mounting heights in lighting.py and place.py) and the outline of the loft stories of the
# two-story units (devices.py, lighting.py). For each floor: type, level, top elevation, thickness, bounding box and
# its sketch outline loops (outer and openings), all in the electrical model's coordinates (the link transform is
# applied). Runs in the open SNW-E model. Writes C:\Users\Public\RVT\data\export_floors.json.
import clr
clr.AddReference("RevitAPI")
import io
import json
import os
from Autodesk.Revit.DB import (BuiltInCategory, BuiltInParameter, FilteredElementCollector, Floor, Level,
                               RevitLinkInstance)

DATA = r"C:\Users\Public\RVT\data"
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]


def eid(x):
    return x.Value if hasattr(x, "Value") else x.IntegerValue


def r4(v):
    return round(float(v), 4)


def loops_of(doc, el, T):
    """The sketch loops of a floor or roof, as lists of [x, y, z] points (curves tessellated)."""
    out = []
    sk = None
    try:
        sid = el.SketchId
        if sid is not None and eid(sid) > 0:
            sk = doc.GetElement(sid)
    except Exception:
        sk = None
    if sk is None:
        return out
    for arr in sk.Profile:
        loop = []
        for c in arr:
            pts = list(c.Tessellate())
            for p in pts[:-1]:
                q = T.OfPoint(p)
                loop.append([r4(q.X), r4(q.Y), r4(q.Z)])
        if loop:
            out.append(loop)
    return out


out = {"links": {}}
for li in FilteredElementCollector(d).OfClass(RevitLinkInstance):
    ld = li.GetLinkDocument()
    if ld is None:
        continue
    tag = None
    for k in ("Architectural", "Structural"):
        if k in ld.Title:
            tag = k
    if tag is None:
        continue
    T = li.GetTotalTransform()
    levels = {eid(l.Id): (l.Name, l.Elevation) for l in FilteredElementCollector(ld).OfClass(Level)}
    rows = []
    for cat, kind in ((BuiltInCategory.OST_Floors, "floor"), (BuiltInCategory.OST_Roofs, "roof")):
        for el in FilteredElementCollector(ld).OfCategory(cat).WhereElementIsNotElementType():
            try:
                bb = el.get_BoundingBox(None)
                if bb is None:
                    continue
                a, b = T.OfPoint(bb.Min), T.OfPoint(bb.Max)
                lv = levels.get(eid(el.LevelId)) if el.LevelId is not None else None
                th = None
                try:
                    p = el.get_Parameter(BuiltInParameter.FLOOR_ATTR_THICKNESS_PARAM)
                    th = r4(p.AsDouble()) if p is not None and p.HasValue else None
                except Exception:
                    pass
                off = None
                try:
                    p = el.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM)
                    off = r4(p.AsDouble()) if p is not None and p.HasValue else None
                except Exception:
                    pass
                tname = ""
                try:
                    tname = ld.GetElement(el.GetTypeId()).get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM).AsString()
                except Exception:
                    pass
                rows.append({"id": eid(el.Id), "kind": kind, "type": tname, "level": lv[0] if lv else None,
                             "level_elev": r4(lv[1]) if lv else None, "offset": off, "thickness": th,
                             "bbox": [[r4(min(a.X, b.X)), r4(min(a.Y, b.Y)), r4(min(a.Z, b.Z))],
                                      [r4(max(a.X, b.X)), r4(max(a.Y, b.Y)), r4(max(a.Z, b.Z))]],
                             "loops": loops_of(ld, el, T)})
            except Exception as ex:
                LOG("floor %s: %s" % (eid(el.Id), ex))
    out["links"][tag] = rows
with io.open(os.path.join(DATA, "export_floors.json"), "w", encoding="utf-8") as f:
    json.dump(out, f)
RESULT.update({k: {"floors": sum(1 for r in v if r["kind"] == "floor"), "roofs": sum(1 for r in v if r["kind"] == "roof"),
                   "with_loops": sum(1 for r in v if r["loops"])} for k, v in out["links"].items()})
