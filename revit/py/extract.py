# -*- coding: utf-8 -*-
"""Upgrade the Autodesk Snowdon Towers sample models to Revit 2027 and export what the design needs as JSON.

ARGS: {"models": ["Architectural", ...]}  (default: all six)
Reads  C:\\Users\\Public\\RVT\\samples\\Snowdon Towers Sample <name>.rvt  (Autodesk's 2024-format files)
Writes C:\\Users\\Public\\RVT\\links\\Snowdon Towers Sample <name>.rvt (saved in 2027 format, opened detached? no:
       saved as a new local file) and C:\\Users\\Public\\RVT\\export\\<name>.json
Units in the JSON: feet, square feet, degrees; parameter values as their display strings plus raw doubles.
"""
import io
import json
import os

import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import (TransmissionData, ExternalFileReferenceType,
                               BuiltInCategory, BuiltInParameter, FilteredElementCollector, Level,
                               ModelPathUtils, OpenOptions, SaveAsOptions, SpatialElementBoundaryOptions,
                               StorageType, Grid, BasePoint, RevitLinkInstance, ElementId)

ROOT = r"C:\Users\Public\RVT"
SRC = os.path.join(ROOT, "samples")
LINKS = os.path.join(ROOT, "links")
EXP = os.path.join(ROOT, "export")
for d in (LINKS, EXP):
    if not os.path.isdir(d):
        os.makedirs(d)

ELEC_WORDS = ("volt", "load", "phase", "pole", "mca", "mocp", "amp", "power", "kw", "hp", "va", "circuit",
              "panel", "electrical", "motor", "fla", "watt", "wattage", "lumen", "mounting", "elevation",
              "mark", "comments", "description", "model", "manufacturer", "type name", "number of")


def eid(x):
    return x.Value if hasattr(x, "Value") else x.IntegerValue


def pval(p):
    try:
        st = p.StorageType
        if st == StorageType.String:
            return p.AsString()
        if st == StorageType.Integer:
            return p.AsInteger()
        if st == StorageType.Double:
            return p.AsDouble()
        if st == StorageType.ElementId:
            return eid(p.AsElementId())
    except Exception:
        return None


def params(el, filt=True):
    out = {}
    for p in el.Parameters:
        try:
            n = p.Definition.Name
        except Exception:
            continue
        if filt and not any(w in n.lower() for w in ELEC_WORDS):
            continue
        if not p.HasValue:
            continue
        out[n] = [pval(p), p.AsValueString()]
    return out


def xyz(p):
    return [round(p.X, 4), round(p.Y, 4), round(p.Z, 4)]


def loc(el):
    l = el.Location
    if l is None:
        return None
    if hasattr(l, "Point"):
        try:
            return {"pt": xyz(l.Point), "rot": round(getattr(l, "Rotation", 0.0), 5)}
        except Exception:
            pass
    if hasattr(l, "Curve"):
        c = l.Curve
        return {"p0": xyz(c.GetEndPoint(0)), "p1": xyz(c.GetEndPoint(1))}
    return None


def level_name(doc, el):
    try:
        lid = el.LevelId
        if lid and eid(lid) > 0:
            return doc.GetElement(lid).Name
    except Exception:
        pass
    p = el.get_Parameter(BuiltInParameter.FAMILY_LEVEL_PARAM)
    if p and p.HasValue:
        lv = doc.GetElement(p.AsElementId())
        return lv.Name if lv else None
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
            fam = None
    return fam, (t.Name if t else None)


def instances(doc, bic, filt=True, with_type_params=False):
    rows = []
    for el in FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType():
        fam, typ = fam_type(doc, el)
        r = {"id": eid(el.Id), "family": fam, "type": typ, "level": level_name(doc, el), "loc": loc(el),
             "params": params(el, filt)}
        if with_type_params:
            t = doc.GetElement(el.GetTypeId())
            if t:
                r["type_params"] = params(t, filt)
        try:
            bb = el.get_BoundingBox(None)
            if bb:
                r["bbox"] = [xyz(bb.Min), xyz(bb.Max)]
        except Exception:
            pass
        rows.append(r)
    return rows


def rooms(doc):
    opt = SpatialElementBoundaryOptions()
    rows = []
    for r in FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Rooms):
        if r.Area <= 0:
            continue
        loops = []
        for loop in r.GetBoundarySegments(opt) or []:
            pts = []
            for seg in loop:
                c = seg.GetCurve()
                for p in c.Tessellate():
                    pts.append([round(p.X, 3), round(p.Y, 3)])
            loops.append(pts)
        rows.append({"id": eid(r.Id), "number": r.Number,
                     "name": r.get_Parameter(BuiltInParameter.ROOM_NAME).AsString(),
                     "level": r.Level.Name if r.Level else None, "area": round(r.Area, 2),
                     "perimeter": round(r.Perimeter, 2), "height": round(r.UnboundedHeight, 3),
                     "pt": xyz(r.Location.Point) if r.Location else None, "loops": loops,
                     "params": params(r, False)})
    return rows


def export_model(name):
    src = os.path.join(SRC, "Snowdon Towers Sample %s.rvt" % name)
    dst = os.path.join(LINKS, "Snowdon Towers Sample %s.rvt" % name)
    LOG("open", src)
    oo = OpenOptions()
    mp = ModelPathUtils.ConvertUserVisiblePathToModelPath(src)
    # The samples link each other; unload every Revit link in the file's transmission data first, so the
    # open does not try to load (and upgrade) the other models and stop at an error dialog.
    td = TransmissionData.ReadTransmissionData(mp)
    if td is not None:
        n = 0
        for rid in td.GetAllExternalFileReferenceIds():
            ref = td.GetLastSavedReferenceData(rid)
            if ref.ExternalFileReferenceType == ExternalFileReferenceType.RevitLink:
                td.SetDesiredReferenceData(rid, ref.GetPath(), ref.PathType, False)
                n += 1
        td.IsTransmitted = True
        TransmissionData.WriteTransmissionData(mp, td)
        LOG("links unloaded:", n)
    doc = app.OpenDocumentFile(mp, oo)
    try:
        out = {"model": name, "title": doc.Title}
        out["levels"] = sorted([{"name": l.Name, "elev": round(l.Elevation, 4), "id": eid(l.Id)}
                                for l in FilteredElementCollector(doc).OfClass(Level)], key=lambda x: x["elev"])
        out["grids"] = []
        for g in FilteredElementCollector(doc).OfClass(Grid):
            c = g.Curve
            out["grids"].append({"name": g.Name, "p0": xyz(c.GetEndPoint(0)), "p1": xyz(c.GetEndPoint(1))})
        bps = []
        for bp in FilteredElementCollector(doc).OfClass(BasePoint):
            bps.append({"shared": bp.IsShared, "pos": xyz(bp.Position)})
        out["base_points"] = bps
        out["links"] = [l.Name for l in FilteredElementCollector(doc).OfClass(RevitLinkInstance)]
        counts = {}
        for el in FilteredElementCollector(doc).WhereElementIsNotElementType():
            c = el.Category
            if c is None:
                continue
            counts[c.Name] = counts.get(c.Name, 0) + 1
        out["category_counts"] = counts
        if name == "Architectural":
            out["rooms"] = rooms(doc)
            out["doors"] = instances(doc, BuiltInCategory.OST_Doors)
            out["windows_count"] = len(list(FilteredElementCollector(doc).OfCategory(
                BuiltInCategory.OST_Windows).WhereElementIsNotElementType()))
            out["parking"] = instances(doc, BuiltInCategory.OST_Parking)
            out["specialty"] = instances(doc, BuiltInCategory.OST_SpecialityEquipment)
            out["casework_count"] = len(list(FilteredElementCollector(doc).OfCategory(
                BuiltInCategory.OST_Casework).WhereElementIsNotElementType()))
            out["areas"] = [{"name": a.get_Parameter(BuiltInParameter.ROOM_NAME).AsString(), "area": round(a.Area, 2),
                             "level": a.Level.Name if a.Level else None,
                             "scheme": a.AreaScheme.Name if a.AreaScheme else None}
                            for a in FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Areas) if a.Area > 0]
            out["ceilings"] = instances(doc, BuiltInCategory.OST_Ceilings, filt=True)
            out["vertical_circulation"] = instances(doc, BuiltInCategory.OST_GenericModel)
        if name == "HVAC":
            out["mech_equipment"] = instances(doc, BuiltInCategory.OST_MechanicalEquipment, False, True)
            out["air_terminals_count"] = len(list(FilteredElementCollector(doc).OfCategory(
                BuiltInCategory.OST_DuctTerminal).WhereElementIsNotElementType()))
            out["spaces"] = [{"number": s.Number, "name": s.get_Parameter(BuiltInParameter.ROOM_NAME).AsString(),
                              "level": s.Level.Name if s.Level else None, "area": round(s.Area, 2)}
                             for s in FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_MEPSpaces) if s.Area > 0]
        if name == "Plumbing":
            out["plumbing_equipment"] = instances(doc, BuiltInCategory.OST_PlumbingEquipment, False, True) \
                if hasattr(BuiltInCategory, "OST_PlumbingEquipment") else []
            out["mech_equipment"] = instances(doc, BuiltInCategory.OST_MechanicalEquipment, False, True)
            fx = {}
            for r in instances(doc, BuiltInCategory.OST_PlumbingFixtures):
                k = "%s : %s" % (r["family"], r["type"])
                fx[k] = fx.get(k, 0) + 1
            out["plumbing_fixture_types"] = fx
        if name == "Electrical":
            out["elec_equipment"] = instances(doc, BuiltInCategory.OST_ElectricalEquipment, False, True)
            for bic, key in ((BuiltInCategory.OST_LightingFixtures, "lighting_fixture_types"),
                             (BuiltInCategory.OST_ElectricalFixtures, "electrical_fixture_types"),
                             (BuiltInCategory.OST_LightingDevices, "lighting_device_types"),
                             (BuiltInCategory.OST_FireAlarmDevices, "fire_alarm_types")):
                d = {}
                for el in FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType():
                    f, t = fam_type(doc, el)
                    k = "%s : %s" % (f, t)
                    d[k] = d.get(k, 0) + 1
                out[key] = d
            out["circuits_count"] = len(list(FilteredElementCollector(doc).OfCategory(
                BuiltInCategory.OST_ElectricalCircuit).WhereElementIsNotElementType()))
        if name == "Structural":
            out["columns_count"] = len(list(FilteredElementCollector(doc).OfCategory(
                BuiltInCategory.OST_StructuralColumns).WhereElementIsNotElementType()))
            out["framing"] = [{"type": r["type"], "level": r["level"], "loc": r["loc"]} for r in
                              instances(doc, BuiltInCategory.OST_StructuralFraming)]
        with io.open(os.path.join(EXP, name + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(out, indent=1, ensure_ascii=False, default=str))
        if not os.path.exists(dst):
            so = SaveAsOptions()
            so.OverwriteExistingFile = True
            doc.SaveAs(dst, so)
            LOG("saved", dst)
        RESULT[name] = {"levels": len(out["levels"]), "categories": len(counts)}
    finally:
        doc.Close(False)


for m in ARGS.get("models") or ["Architectural", "Structural", "HVAC", "Plumbing", "Electrical", "Site"]:
    try:
        export_model(m)
    except Exception as e:
        import traceback
        LOG("FAILED", m, traceback.format_exc())
        RESULT[m] = "failed: %s" % e
