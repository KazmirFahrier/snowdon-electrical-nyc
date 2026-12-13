# Export the ducts, pipes, air terminals and equipment of the linked HVAC and plumbing models as bounding boxes: what
# hangs under the structure over a room, so the layout scripts keep the luminaires, ceiling devices, exit signs and
# boxes high on a wall clear of it (calcs/overhead.py mep_hits and mep_free, used by lighting.py, by devices.py for
# the sign outlets and show-window receptacles, and by place.py), the dwelling-unit smoke and CO alarms clear of the
# supply registers (devices.py supply_zones), and COORD-01 checks what the linked models draw at the kitchen hood
# (coord_report.py). For each element: category, family and type name, level, bounding box in the electrical model's
# coordinates (the link transform is applied) and, for ducts and pipes, the end points of the centerline. Runs in the
# open SNW-E model. Writes C:\Users\Public\RVT\data\export_mep.json.
import clr
clr.AddReference("RevitAPI")
import io
import json
import os
from Autodesk.Revit.DB import BuiltInCategory, BuiltInParameter, FilteredElementCollector, Level, RevitLinkInstance

DATA = r"C:\Users\Public\RVT\data"
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
CATS = [("duct", BuiltInCategory.OST_DuctCurves), ("duct_fitting", BuiltInCategory.OST_DuctFitting),
        ("flex_duct", BuiltInCategory.OST_FlexDuctCurves), ("duct_accessory", BuiltInCategory.OST_DuctAccessory),
        ("air_terminal", BuiltInCategory.OST_DuctTerminal), ("mech_equipment", BuiltInCategory.OST_MechanicalEquipment),
        ("pipe", BuiltInCategory.OST_PipeCurves), ("pipe_fitting", BuiltInCategory.OST_PipeFitting),
        ("pipe_accessory", BuiltInCategory.OST_PipeAccessory), ("plumbing_fixture", BuiltInCategory.OST_PlumbingFixtures),
        ("plumbing_equipment", BuiltInCategory.OST_PlumbingEquipment), ("sprinkler", BuiltInCategory.OST_Sprinklers),
        ("cable_tray", BuiltInCategory.OST_CableTray), ("conduit", BuiltInCategory.OST_Conduit)]


def eid(x):
    return x.Value if hasattr(x, "Value") else x.IntegerValue


def r3(v):
    return round(float(v), 3)


out = {"links": {}}
counts = {}
for li in FilteredElementCollector(d).OfClass(RevitLinkInstance):
    ld = li.GetLinkDocument()
    if ld is None:
        continue
    tag = None
    for k in ("HVAC", "Plumbing", "Electrical", "Structural", "Architectural"):
        if k in ld.Title:
            tag = k
    if tag not in ("HVAC", "Plumbing"):
        continue
    T = li.GetTotalTransform()
    levels = {eid(l.Id): l.Name for l in FilteredElementCollector(ld).OfClass(Level)}
    rows = []
    for kind, cat in CATS:
        n = 0
        for el in FilteredElementCollector(ld).OfCategory(cat).WhereElementIsNotElementType():
            try:
                bb = el.get_BoundingBox(None)
                if bb is None:
                    continue
                a, b = T.OfPoint(bb.Min), T.OfPoint(bb.Max)
                lv = None
                try:
                    if el.LevelId is not None and eid(el.LevelId) > 0:
                        lv = levels.get(eid(el.LevelId))
                except Exception:
                    lv = None
                if lv is None:
                    try:
                        p = el.get_Parameter(BuiltInParameter.RBS_START_LEVEL_PARAM)
                        if p is not None and p.HasValue:
                            lv = levels.get(eid(p.AsElementId()))
                    except Exception:
                        pass
                fam, typ = "", ""
                try:
                    et = ld.GetElement(el.GetTypeId())
                    typ = et.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM).AsString() or ""
                    fam = et.get_Parameter(BuiltInParameter.SYMBOL_FAMILY_NAME_PARAM).AsString() or ""
                except Exception:
                    pass
                row = {"id": eid(el.Id), "kind": kind, "family": fam, "type": typ, "level": lv,
                       "bbox": [[r3(min(a.X, b.X)), r3(min(a.Y, b.Y)), r3(min(a.Z, b.Z))],
                                [r3(max(a.X, b.X)), r3(max(a.Y, b.Y)), r3(max(a.Z, b.Z))]]}
                try:
                    c = el.Location.Curve
                    p0, p1 = T.OfPoint(c.GetEndPoint(0)), T.OfPoint(c.GetEndPoint(1))
                    row["line"] = [[r3(p0.X), r3(p0.Y), r3(p0.Z)], [r3(p1.X), r3(p1.Y), r3(p1.Z)]]
                except Exception:
                    pass
                try:
                    p = el.get_Parameter(BuiltInParameter.RBS_SYSTEM_CLASSIFICATION_PARAM)
                    if p is not None and p.HasValue:
                        row["system"] = p.AsString()
                except Exception:
                    pass
                rows.append(row)
                n += 1
            except Exception as ex:
                LOG("%s %s: %s" % (kind, eid(el.Id), ex))
        counts["%s %s" % (tag, kind)] = n
    out["links"][tag] = rows
with io.open(os.path.join(DATA, "export_mep.json"), "w", encoding="utf-8") as f:
    json.dump(out, f)
RESULT.update({"counts": counts})
