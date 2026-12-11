# Helpers shared by the build steps. exec'd by each step: exec(open(COMMON).read())
import clr
clr.AddReference("RevitAPI")
import json
import os
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, ElementId, Level, FamilySymbol, XYZ,
                               BuiltInCategory, BuiltInParameter, StorageType, ElementTransformUtils,
                               CopyPasteOptions, Transform, OpenOptions, ModelPathUtils)

PUB = r"C:\Users\Public\RVT"
DATA = os.path.join(PUB, "data")
ELEC_SAMPLE = os.path.join(PUB, "links", "Snowdon Towers Sample Electrical.rvt")


def model_doc():
    for d in app.Documents:
        if d.Title.startswith("SNW-E"):
            return d
    p = os.path.join(PUB, "model", "SNW-E.rvt")
    return app.OpenDocumentFile(ModelPathUtils.ConvertUserVisiblePathToModelPath(p), OpenOptions())


def load(name):
    return json.load(open(os.path.join(DATA, name)))


def levels(d):
    return {l.Name: l for l in FilteredElementCollector(d).OfClass(Level)}


def symbols(d, cat=None):
    c = FilteredElementCollector(d).OfClass(FamilySymbol)
    if cat is not None:
        c = c.OfCategory(cat)
    return {(s.Family.Name, s.Name): s for s in c}


def set_param(el, name, value):
    p = el.LookupParameter(name)
    if p is None or p.IsReadOnly:
        return False
    st = p.StorageType
    if st == StorageType.String:
        p.Set(str(value))
    elif st == StorageType.Integer:
        p.Set(int(value))
    elif st == StorageType.Double:
        p.Set(float(value))
    elif st == StorageType.ElementId:
        p.Set(value)
    return True


def eid(x):
    return x.Value if hasattr(x, "Value") else x.IntegerValue


class Tx(object):
    def __init__(self, d, name):
        self.t = Transaction(d, name)

    def __enter__(self):
        self.t.Start()
        return self.t

    def __exit__(self, et, ev, tb):
        if et is None:
            self.t.Commit()
        else:
            self.t.RollBack()
        return False
