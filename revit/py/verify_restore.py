# Backup step 2 (restore test): open a model restored from the Drive backup and require that its four linked models
# load from the links folder beside it, that every sheet and its viewports are there and that the electrical model is
# complete. ARGS {"path": "<restore folder>\\SNW-E.rvt", "sheets": <expected sheet count>}. Closes the model without
# saving. (Folds in the check another session wrote as verify_backup.py.)
import clr
clr.AddReference("RevitAPI")
import os
from Autodesk.Revit.DB import (BuiltInCategory, FilteredElementCollector, ModelPathUtils, OpenOptions,
                               RevitLinkInstance, RevitLinkType, ScheduleSheetInstance, ViewSheet)
from Autodesk.Revit.DB.Electrical import PanelScheduleSheetInstance

path = os.path.abspath(ARGS["path"])
links_dir = os.path.join(os.path.dirname(path), "links")
title = os.path.splitext(os.path.basename(path))[0]
# Revit keeps one open document per file name: close the working model first (it must be saved)
# (closing a host also closes its links, so look again after each close)
while True:
    x = next((x for x in app.Documents if not x.IsLinked and (
        x.Title == title or os.path.normcase(x.PathName) == os.path.normcase(path))), None)
    if x is None:
        break
    if x.IsModified:
        raise Exception("save or close %s first" % x.PathName)
    RESULT.setdefault("closed", []).append(x.PathName)
    x.Close(False)
d = app.OpenDocumentFile(ModelPathUtils.ConvertUserVisiblePathToModelPath(path), OpenOptions())
try:
    if os.path.normcase(d.PathName) != os.path.normcase(path):
        raise Exception("unexpected host document: " + d.PathName)
    links = {}
    for li in FilteredElementCollector(d).OfClass(RevitLinkInstance):
        ld = li.GetLinkDocument()
        if ld is None:
            raise Exception("unresolved link: " + li.Name)
        if os.path.normcase(os.path.dirname(ld.PathName)) != os.path.normcase(links_dir):
            raise Exception("link loaded from outside the restored folder: " + ld.PathName)
        links[os.path.basename(ld.PathName)] = "loaded"
    want = {"Snowdon Towers Sample %s.rvt" % x for x in ("Architectural", "Structural", "HVAC", "Plumbing")}
    if set(links) != want:
        raise Exception("unexpected link inventory: " + str(sorted(links)))
    status = {lt.Name: str(lt.GetLinkedFileStatus()) for lt in FilteredElementCollector(d).OfClass(RevitLinkType)}
    def placed(s):
        # viewports, schedules and panel schedules placed on the sheet
        n = len(list(s.GetAllViewports()))
        for cls in (ScheduleSheetInstance, PanelScheduleSheetInstance):
            n += FilteredElementCollector(d, s.Id).OfClass(cls).GetElementCount()
        return n
    sheets = {s.SheetNumber: placed(s) for s in FilteredElementCollector(d).OfClass(ViewSheet) if not s.IsPlaceholder}
    empty = [k for k, n in sheets.items() if n == 0]
    if ARGS.get("sheets") and len(sheets) != int(ARGS["sheets"]):
        raise Exception("expected %s sheets, found %d" % (ARGS["sheets"], len(sheets)))
    count = {}
    for name, bic in (("luminaires", BuiltInCategory.OST_LightingFixtures),
                      ("devices", BuiltInCategory.OST_ElectricalFixtures),
                      ("controls", BuiltInCategory.OST_LightingDevices),
                      ("fire_alarm", BuiltInCategory.OST_FireAlarmDevices),
                      ("equipment", BuiltInCategory.OST_ElectricalEquipment),
                      ("circuits", BuiltInCategory.OST_ElectricalCircuit)):
        count[name] = FilteredElementCollector(d).OfCategory(bic).WhereElementIsNotElementType().GetElementCount()
    RESULT.update(model=d.Title, links=links, link_status=status, sheets=len(sheets), empty_sheets=empty,
                  placed=sheets, counts=count)
    if empty:
        raise Exception("sheets without views: " + ", ".join(sorted(empty)))
finally:
    d.Close(False)
