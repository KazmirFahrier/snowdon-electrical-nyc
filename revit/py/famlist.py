# List loadable families by category in the open template doc and in the upgraded sample models.
import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import (FilteredElementCollector, Family, OpenOptions, ModelPathUtils,
                               WorksetConfiguration, WorksetConfigurationOption)
import os

def fams(d):
    out = {}
    for f in FilteredElementCollector(d).OfClass(Family):
        cat = f.FamilyCategory.Name if f.FamilyCategory else "?"
        types = [d.GetElement(i).Name for i in f.GetFamilySymbolIds()]
        out.setdefault(cat, {})[f.Name] = types
    return out

RESULT["template"] = fams(doc)
for name in ARGS.get("models", ["Electrical"]):
    p = r"C:\Users\Public\RVT\links\Snowdon Towers Sample %s.rvt" % name
    d = app.OpenDocumentFile(ModelPathUtils.ConvertUserVisiblePathToModelPath(p), OpenOptions())
    try:
        RESULT[name] = fams(d)
    finally:
        d.Close(False)
