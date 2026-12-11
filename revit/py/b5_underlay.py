# Build step 5a: clean background views in the linked architectural model (one per level used on the sheets).
# The sample's own floor plans carry its tags, dimensions, reference planes and entourage; shown "by linked view"
# they cluttered the electrical plans and stretched the viewports. These views keep walls, doors, stairs,
# casework, furniture and grids only. The link is unloaded while its file is open, then reloaded.
import clr
clr.AddReference("RevitAPI")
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
# M1 (el. 5.5 ft, cut at 9.5 ft) is the underlay of E-102.4: the cafe stair landing and the L2 walls of dining 200
LEVELS = ARGS.get("levels") or ["Parking", "L1 - Block 35", "L1 - Block 37", "L1 - Block 43", "M1", "L4"]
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
        if v.Name.startswith("SNW-E Underlay"):
            ad.Delete(v.Id)
    made = {}
    for name in LEVELS:
        L = lv[name]
        v = ViewPlan.Create(ad, vft.Id, L.Id)
        v.ViewTemplateId = ElementId.InvalidElementId
        v.Name = "SNW-E Underlay - " + name
        v.DetailLevel = ViewDetailLevel.Coarse
        v.CropBoxActive = False
        vr = v.GetViewRange()
        for plane, off in ((PlanViewPlane.TopClipPlane, 10.0), (PlanViewPlane.CutPlane, 4.0),
                           (PlanViewPlane.BottomClipPlane, 0.0), (PlanViewPlane.ViewDepthPlane, 0.0)):
            vr.SetLevelId(plane, L.Id)
            vr.SetOffset(plane, off)
        v.SetViewRange(vr)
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
finally:
    RESULT["reload"] = str(lt.Reload().LoadResult)
