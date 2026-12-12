# One-off: set the height of already placed elements to data/place.json 'off' without re-placing them, so the
# views keep their tags. ARGS: {"keys": [...]}. Same parameter b3_place.py sets.
import clr
clr.AddReference("RevitAPI")
import json
import os
import System
from Autodesk.Revit.DB import Transaction, ElementId, BuiltInParameter
DATA = r"C:\Users\Public\RVT\data"
P = json.load(open(os.path.join(DATA, "place.json")))
PL = json.load(open(os.path.join(DATA, "placed.json")))
EL = {e["key"]: e for e in P["elements"]}
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
done = {}
t = Transaction(d, "heights")
t.Start()
for k in ARGS.get("keys") or []:
    inst = d.GetElement(ElementId(System.Int64(PL[k])))
    pe = inst.get_Parameter(BuiltInParameter.INSTANCE_ELEVATION_PARAM)
    old = pe.AsDouble()
    pe.Set(float(EL[k]["off"]))
    done[k] = [round(old, 3), EL[k]["off"]]
t.Commit()
d.Save()
RESULT["set"] = done
