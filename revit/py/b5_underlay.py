# Build step 5a: clean background views in the linked architectural model (one per level used on the sheets).
# The sample's own floor plans carry its tags, dimensions, reference planes and entourage; shown "by linked view"
# they cluttered the electrical plans and stretched the viewports. These views keep walls, doors, stairs,
# casework, furniture and grids only. The link is unloaded while its file is open, then reloaded.
import clr
clr.AddReference("RevitAPI")
import os
import json
import re
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Grid, FilteredElementCollector, RevitLinkType, ModelPathUtils, BasicFileInfo, Transaction,
                               ViewFamilyType, ViewFamily, Level, ViewPlan, ElementId, ViewDetailLevel, PlanViewPlane,
                               CategoryType, BuiltInCategory)
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
lt = [t for t in FilteredElementCollector(d).OfClass(RevitLinkType) if "Architectural" in t.Name][0]
path = ModelPathUtils.ConvertModelPathToUserVisiblePath(lt.GetExternalFileReference().GetAbsolutePath())
RESULT["path"] = path
RESULT["workshared"] = BasicFileInfo.Extract(path).IsWorkshared
# One view for each level that has a plan view on the sheets. The fire alarm plans (E-301 to E-304) cover every level
# with fire alarm devices, so L2, L3, L5 and R2 have plans too. M1 (el. 5.5 ft, cut at 9.5 ft) is the underlay of
# E-102.4 and E-303.3: the cafe stair landing and the L2 walls of dining 200. The levels of the plan views in
# data/sheetset.json are added to the list, so a plan on a new level gets its view without an edit here. 'levels' in
# ARGS makes only those and leaves the other underlay views as they are.
ONLY_LEVELS = ARGS.get("levels")
LEVELS = list(ONLY_LEVELS or ["Parking", "L1 - Block 35", "L1 - Block 37", "L1 - Block 43", "M1", "L2", "L3", "L4",
                              "L5", "R2"])
if not ONLY_LEVELS:
    try:
        for sv in json.load(open(os.path.join(r"C:\Users\Public\RVT", "data", "sheetset.json")))["views"]:
            if sv["level"] not in LEVELS:
                LEVELS.append(sv["level"])
    except Exception as ex:
        RESULT["sheetset_levels"] = "not read, fixed list used: %s" % str(ex)[:160]
RESULT["levels"] = LEVELS
# How far below its level the background view of a level reaches: 0, or the lowest "bottom" of the plan views of that
# level in data/sheetset.json (E-104.3 and E-204.3: 3 ft below L5, for the loft floor of unit 405, 2'-4" below the
# level). Read whatever 'levels' says; if it cannot be read every view stops at its level, as before.
BOTTOM = {}
try:
    for sv in json.load(open(os.path.join(r"C:\Users\Public\RVT", "data", "sheetset.json")))["views"]:
        if float(sv.get("bottom", 0.0)) < BOTTOM.get(sv["level"], 0.0):
            BOTTOM[sv["level"]] = float(sv["bottom"])
except Exception as ex:
    RESULT["sheetset_bottom"] = "not read, 0 used: %s" % str(ex)[:160]
RESULT["bottom"] = BOTTOM
HIDE_MODEL = set()
for n in ("OST_Entourage", "OST_Planting", "OST_Parking", "OST_Topography", "OST_Toposolid", "OST_Site", "OST_Roads",
          "OST_Hardscape", "OST_LightingFixtures", "OST_ElectricalFixtures", "OST_ElectricalEquipment",
          "OST_LightingDevices", "OST_FireAlarmDevices", "OST_DataDevices", "OST_CommunicationDevices",
          "OST_SecurityDevices", "OST_TelephoneDevices", "OST_NurseCallDevices", "OST_Mass", "OST_Ceilings",
          "OST_CLines", "OST_VolumeOfInterest"):
    b = getattr(BuiltInCategory, n, None)
    if b is not None:
        HIDE_MODEL.add(int(b))
GRIDS = int(BuiltInCategory.OST_Grids)
if RESULT["workshared"]:
    raise Exception("architectural model is workshared: detach before editing")
lt.Unload(None)
try:
    ad = app.OpenDocumentFile(path)
    vft = [x for x in FilteredElementCollector(ad).OfClass(ViewFamilyType) if x.ViewFamily == ViewFamily.FloorPlan][0]
    lv = {l.Name: l for l in FilteredElementCollector(ad).OfClass(Level)}
    t = Transaction(ad, "SNW underlay views")
    t.Start()
    for v in list(FilteredElementCollector(ad).OfClass(ViewPlan)):
        if v.Name.startswith("SNW-E Underlay") and (not ONLY_LEVELS or v.Name[len("SNW-E Underlay - "):] in LEVELS):
            ad.Delete(v.Id)
    made = {}
    missing = []
    for name in LEVELS:
        L = lv.get(name)
        if L is None:
            # no such level in the link: its plans fall back to the sample's own plan, which b5_views.py logs
            missing.append(name)
            continue
        v = ViewPlan.Create(ad, vft.Id, L.Id)
        v.ViewTemplateId = ElementId.InvalidElementId
        v.Name = "SNW-E Underlay - " + name
        v.DetailLevel = ViewDetailLevel.Coarse
        v.CropBoxActive = False
        for bot in ([BOTTOM[name], 0.0] if BOTTOM.get(name) else [0.0]):
            vr = v.GetViewRange()
            for plane, off in ((PlanViewPlane.TopClipPlane, 10.0), (PlanViewPlane.CutPlane, 4.0),
                               (PlanViewPlane.BottomClipPlane, bot), (PlanViewPlane.ViewDepthPlane, bot)):
                vr.SetLevelId(plane, L.Id)
                vr.SetOffset(plane, off)
            try:
                v.SetViewRange(vr)
                break
            except Exception as ex:
                if not bot:
                    raise
                # the deeper range did not take: the view stops at its level, as before, and the log says so
                RESULT.setdefault("bottom_failed", {})[name] = str(ex)[:160]
        hidden = 0
        for c in ad.Settings.Categories:
            cid = c.Id.Value
            if (c.CategoryType == CategoryType.Annotation and cid != GRIDS) or cid in HIDE_MODEL:
                try:
                    if v.CanCategoryBeHidden(c.Id):
                        v.SetCategoryHidden(c.Id, True)
                        hidden += 1
                except Exception:
                    pass
        try:
            v.AreImportCategoriesHidden = True
        except Exception:
            pass
        # keep the column grids (1-9, A-E, B.1); hide the sample's named layout grids ("Block 35 Facade", "X Axis")
        aux = List[ElementId]([g.Id for g in FilteredElementCollector(ad).OfClass(Grid)
                               if not re.match(r"^([0-9]+|[A-Z](\.[0-9])?)$", g.Name or "") and g.CanBeHidden(v)])
        if aux.Count:
            v.HideElements(aux)
        made[name] = [v.Id.Value, hidden, aux.Count]
    t.Commit()
    ad.Save()
    ad.Close(False)
    RESULT["views"] = made
    RESULT["missing_levels"] = missing
finally:
    RESULT["reload"] = str(lt.Reload().LoadResult)
