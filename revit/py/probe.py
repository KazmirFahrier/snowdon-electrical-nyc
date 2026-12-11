# Probe the API surface the build scripts rely on (runs in the open template document).
import clr
clr.AddReference("RevitAPI")
import os
from Autodesk.Revit.DB import (FilteredElementCollector, ViewFamilyType, ViewFamily, Level,
                               BuiltInCategory, FamilySymbol, ElementId)
from Autodesk.Revit.DB.Electrical import DistributionSysType, VoltageType, WireType

tdir = r"C:\ProgramData\Autodesk\RVT 2027\Family Templates\English-Imperial"
RESULT["templates"] = sorted(f for f in os.listdir(tdir) if f.lower().endswith(".rft"))
RESULT["vft"] = [(v.Name, str(v.ViewFamily)) for v in FilteredElementCollector(doc).OfClass(ViewFamilyType)]
RESULT["levels"] = [(l.Name, l.Elevation) for l in FilteredElementCollector(doc).OfClass(Level)]
RESULT["dist"] = [(d.Name, str(d.ElectricalPhase), str(d.NumWires)) for d in FilteredElementCollector(doc).OfClass(DistributionSysType)]
RESULT["volt"] = [(v.Name, v.ActualValue) for v in FilteredElementCollector(doc).OfClass(VoltageType)]
RESULT["wire"] = [w.Name for w in FilteredElementCollector(doc).OfClass(WireType)]
from Autodesk.Revit.DB import View, ViewType
RESULT["views"] = [(v.Name, str(v.ViewType), v.IsTemplate) for v in FilteredElementCollector(doc).OfClass(View)][:120]
import Autodesk.Revit.DB.Lighting as LT
RESULT["lighting_api"] = [n for n in dir(LT) if not n.startswith("_")]
RESULT["lightfamily"] = [n for n in dir(LT.LightFamily) if not n.startswith("_")]
RESULT["lighttype"] = [n for n in dir(LT.LightType) if not n.startswith("_")]
