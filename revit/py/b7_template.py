# RVT-01: an electrical project template built from the finished model's standards. Saves a working copy, strips
# the model content (instances, circuits, views, sheets, schedules, links) and keeps the families, view templates,
# filters, text types, distribution systems, load classifications and panel schedule templates; saves as .rte.
# Run last: afterwards the open document is a working copy of the template, and SNW-E.rvt stays as saved (reopen.py
# opens it again).
import clr
clr.AddReference("RevitAPI")
import os
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, ElementId, FamilyInstance, View, ViewSheet,
                               ViewSchedule, RevitLinkType, RevitLinkInstance, SaveAsOptions, ViewType,
                               IFailuresPreprocessor, FailureProcessingResult, FailureSeverity)
from Autodesk.Revit.DB.Electrical import ElectricalSystem, PanelScheduleView
import sys

OUT = r"C:\Users\Public\RVT\export\RVT-01 SNW Electrical Template.rte"
WORK = r"C:\Users\Public\RVT\model\SNW-template-work.rvt"
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
d.Save()
o = SaveAsOptions()
o.OverwriteExistingFile = True
d.SaveAs(WORK, o)


class SNWDeleteWarnings(IFailuresPreprocessor):
    __namespace__ = "SNWTemplateFailures"

    def PreprocessFailures(self, fa):
        for m in list(fa.GetFailureMessages()):
            if m.GetSeverity() == FailureSeverity.Warning:
                fa.DeleteWarning(m)
        return FailureProcessingResult.Continue


def wipe(ids, label):
    t = Transaction(d, label)
    op = t.GetFailureHandlingOptions()
    op.SetFailuresPreprocessor(SNWDeleteWarnings())
    t.SetFailureHandlingOptions(op)
    t.Start()
    n = 0
    for i in ids:
        try:
            d.Delete(i)
            n += 1
        except Exception:
            pass
    t.Commit()
    RESULT[label] = n


wipe([x.Id for x in FilteredElementCollector(d).OfClass(ElectricalSystem)], "circuits")
wipe([x.Id for x in FilteredElementCollector(d).OfClass(FamilyInstance) if x.Symbol.Family.Name.startswith("SNW")],
     "instances")
wipe([x.Id for x in FilteredElementCollector(d).OfClass(ViewSheet)], "sheets")
wipe([x.Id for x in FilteredElementCollector(d).OfClass(PanelScheduleView) if not x.IsTemplate], "panel_schedules")
wipe([x.Id for x in FilteredElementCollector(d).OfClass(View)
      if not x.IsTemplate and x.ViewType == ViewType.DraftingView and x.Name.startswith("E-")
      and "LEGEND" not in x.Name], "drafting")
t = Transaction(d, "legend name")
t.Start()
for x in FilteredElementCollector(d).OfClass(View):
    if not x.IsTemplate and x.ViewType == ViewType.DraftingView and "LEGEND" in x.Name:
        x.Name = "SNW Symbol Legend"
t.Commit()
wipe([x.Id for x in FilteredElementCollector(d).OfClass(View)
      if not x.IsTemplate and x.ViewType == ViewType.FloorPlan and x.Name.startswith("E-")], "plans")
wipe([x.Id for x in FilteredElementCollector(d).OfClass(RevitLinkType)], "links")
o = SaveAsOptions()
o.OverwriteExistingFile = True
d.SaveAs(OUT, o)
RESULT["template"] = OUT
RESULT["view_templates"] = sorted(v.Name for v in FilteredElementCollector(d).OfClass(View) if v.IsTemplate and v.Name.startswith("SNW"))
# Revit keeps the file it saved to open and locked: move the open document to a working copy so the .rte can be copied
# (closing the copy a previous run left open, which still holds that path)
OPEN = WORK.replace(".rvt", "-open.rte")
for x in list(app.Documents):
    if x.PathName and x.PathName.lower() == OPEN.lower():
        x.Close(False)
d.SaveAs(OPEN, o)
