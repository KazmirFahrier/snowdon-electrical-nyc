# QA-01 support: every circuit in the model (panel, number, name, poles, rating, apparent load) and each panel's connected
# load, written to data\qa_panels.json so calcs/qa_panels.py can compare them with the circuit lists in CALC-01.
import clr
clr.AddReference("RevitAPI")
import os
import json
from Autodesk.Revit.DB import (FilteredElementCollector, BuiltInParameter, BuiltInCategory, UnitUtils, UnitTypeId)
from Autodesk.Revit.DB.Electrical import ElectricalSystem
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]


def va(x):
    return round(UnitUtils.ConvertFromInternalUnits(x, UnitTypeId.VoltAmperes), 1)


def amps(s):
    p = s.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_RATING_PARAM)
    return round(UnitUtils.ConvertFromInternalUnits(p.AsDouble(), UnitTypeId.Amperes), 1) if p else None


rows = []
for s in FilteredElementCollector(d).OfClass(ElectricalSystem):
    nm = s.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_NAME)
    rows.append(dict(panel=s.PanelName, ckt=s.CircuitNumber, name=nm.AsString() if nm else "", poles=s.PolesNumber,
                     rating=amps(s), va=va(s.ApparentLoad), elements=s.Elements.Size))
panels = {}
for p in FilteredElementCollector(d).OfCategory(BuiltInCategory.OST_ElectricalEquipment).WhereElementIsNotElementType():
    n = p.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_NAME)
    if n is None or not n.AsString():
        continue
    tl = p.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_TOTALLOAD_PARAM)
    panels[n.AsString()] = dict(connected_va=va(tl.AsDouble()) if tl else None)
json.dump(dict(circuits=rows, panels=panels), open(os.path.join(r"C:\Users\Public\RVT\data", "qa_panels.json"), "w"),
          indent=0)
RESULT["circuits"] = len(rows)
RESULT["panels"] = len(panels)
