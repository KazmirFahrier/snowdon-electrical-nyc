# Build step 4: power circuits from data/place.json (one ElectricalSystem per circuit, connected to its panel),
# circuit names and ratings, then a panel schedule view for every panel.  Writes RESULT with failures.
import clr
clr.AddReference("RevitAPI")
import os
import json
import sys
import System
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, ElementId, BuiltInParameter, UnitUtils,
                               UnitTypeId, IFailuresPreprocessor, FailureProcessingResult, FailureSeverity,
                               SectionType)
from Autodesk.Revit.DB.Electrical import (ElectricalSystem, ElectricalSystemType, PanelScheduleView,
                                          PanelScheduleTemplate)

PUB = r"C:\Users\Public\RVT"
DATA = os.path.join(PUB, "data")
P = json.load(open(os.path.join(DATA, "place.json")))
PL = json.load(open(os.path.join(DATA, "placed.json")))

d = None
for _x in app.Documents:
    if _x.Title.startswith("SNW-E"):
        d = _x


def warn_swallower():
    o = getattr(sys, "snw_fpre", None)
    if o is not None:
        return o

    class SNWWarnSwallower(IFailuresPreprocessor):
        __namespace__ = "SNWRunnerFailures"

        def PreprocessFailures(self, fa):
            for m in list(fa.GetFailureMessages()):
                if m.GetSeverity() == FailureSeverity.Warning:
                    fa.DeleteWarning(m)
            return FailureProcessingResult.Continue

    sys.snw_fpre = SNWWarnSwallower()
    return sys.snw_fpre


def tx(name):
    t = Transaction(d, name)
    o = t.GetFailureHandlingOptions()
    o.SetFailuresPreprocessor(warn_swallower())
    t.SetFailureHandlingOptions(o)
    t.Start()
    return t


def el(key):
    return d.GetElement(ElementId(System.Int64(PL[key])))


PANEL = {}
for e in P["elements"]:
    if e["cat"] == "panel" and e["key"] in PL:
        PANEL[e["params"]["panel_name"]] = el(e["key"])

# remove circuits from a previous run
if not ARGS.get("keep"):
    old = [x.Id for x in FilteredElementCollector(d).OfClass(ElectricalSystem)]
    t = tx("delete circuits")
    if old:
        d.Delete(List[ElementId](old))
    for v in FilteredElementCollector(d).OfClass(PanelScheduleView):
        if not v.IsTemplate:
            d.Delete(v.Id)
    t.Commit()

ORDER = {"feeder": 0}
FUSED = ("MSB", "HDP")
FUSE_SW = (30, 60, 100, 200, 400, 600, 800, 1200, 1600, 2000, 2500, 3000, 4000)
BKR_FRAME = (100, 225, 400, 600, 800, 1200, 1600, 2000, 2500, 3000, 4000)
circuits = sorted([c for c in P["circuits"] if c["kind"] != "spare"], key=lambda c: ORDER.get(c["kind"], 1))
fails = []
made = 0
only = ARGS.get("panels")
BATCH = 60
for b in range(0, len(circuits), BATCH):
    t = tx("circuits %d" % b)
    for c in circuits[b:b + BATCH]:
        if only and c["panel"] not in only:
            continue
        try:
            ids = List[ElementId]([ElementId(System.Int64(PL[k])) for k in c["keys"] if k in PL])
            if ids.Count == 0:
                fails.append((c["panel"], c["desc"], "no elements"))
                continue
            sysm = ElectricalSystem.Create(d, ids, ElectricalSystemType.PowerCircuit)
            sysm.SelectPanel(PANEL[c["panel"]])
            pn = sysm.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_NAME)
            if pn is not None and not pn.IsReadOnly:
                pn.Set(c["desc"][:120])
            pr = sysm.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_RATING_PARAM)
            if pr is not None and not pr.IsReadOnly:
                pr.Set(UnitUtils.ConvertToInternalUnits(float(c["a"]), UnitTypeId.Amperes))
            # frame: fusible switch size in the fusible switchboards, breaker frame elsewhere
            sizes = FUSE_SW if c["panel"] in FUSED else BKR_FRAME
            pf = sysm.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_FRAME_PARAM)
            if pf is not None and not pf.IsReadOnly:
                pf.Set(UnitUtils.ConvertToInternalUnits(float(next(f for f in sizes if f >= float(c["a"]))),
                                                        UnitTypeId.Amperes))
            cm = sysm.LookupParameter("Comments")
            if cm is not None and c.get("note"):
                cm.Set(c["note"][:250])
            made += 1
        except Exception as ex:
            fails.append((c["panel"], c["desc"][:60], str(ex)[:200]))
    t.Commit()
LOG("circuits made", made, "failed", len(fails))

# panel schedules
sched = []
t = tx("panel schedules")
for name, p in PANEL.items():
    try:
        v = PanelScheduleView.CreateInstanceView(d, p.Id)
        v.Name = "PS - " + name
        sched.append(name)
    except Exception as ex:
        fails.append((name, "panel schedule", str(ex)[:200]))
t.Commit()

# spares from the circuit list, in the first empty slots
spares = {}
for c in P["circuits"]:
    if c["kind"] == "spare":
        spares[c["panel"]] = spares.get(c["panel"], 0) + 1
t = tx("spares")
for v in FilteredElementCollector(d).OfClass(PanelScheduleView):
    if v.IsTemplate:
        continue
    name = v.Name.replace("PS - ", "")
    n = spares.get(name, 0)
    if not n:
        continue
    body = v.GetTableData().GetSectionData(SectionType.Body)
    added = 0
    for r in range(body.NumberOfRows):
        for col in range(body.NumberOfColumns):
            if added >= n:
                break
            try:
                if v.GetCircuitIdByCell(r, col) == ElementId.InvalidElementId and v.IsSpaceOrSpare is not None:
                    v.AddSpare(r, col)
                    added += 1
            except Exception:
                pass
    LOG("spares", name, added, "of", n)
t.Commit()
d.Save()

RESULT["circuits"] = made
RESULT["failed"] = len(fails)
RESULT["fails"] = fails[:60]
RESULT["schedules"] = len(sched)
