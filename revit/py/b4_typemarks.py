# Build step 4b: Type Mark and Description on the SNW family types in the project (tags and schedules read them), and
# the mounting of each luminaire type (SNW_Mounting, the MOUNTING column of the E-601 fixture schedule) from
# luminaires.json: a type's mounting can change after b2_families built the family (type D chain-hung, type L
# surface/pendant). That part fails soft: a type without the parameter, or one that refuses the value, is listed in
# RESULT["mounting_errors"] and the step goes on.
import clr
clr.AddReference("RevitAPI")
import os
import json
import sys
from Autodesk.Revit.DB import (FilteredElementCollector, FamilySymbol, BuiltInParameter, Transaction,
                               IFailuresPreprocessor, FailureProcessingResult, FailureSeverity)


def swallower():
    o = getattr(sys, "snw_tm_fpre", None)
    if o is None:
        class SNWTypeMarkWarnings(IFailuresPreprocessor):
            __namespace__ = "SNWTypeMarkWarnings"

            def PreprocessFailures(self, fa):
                for m in list(fa.GetFailureMessages()):
                    if m.GetSeverity() == FailureSeverity.Warning:
                        fa.DeleteWarning(m)
                return FailureProcessingResult.Continue
        o = sys.snw_tm_fpre = SNWTypeMarkWarnings()
    return o
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
_LUMS = json.load(open(r"C:\Users\Public\RVT\data\luminaires.json"))
LUM = {"Type %s" % l["tag"]: (l["tag"], l["desc"]) for l in _LUMS}
MOUNT = {"Type %s" % l["tag"]: l.get("mount") for l in _LUMS}
FA = {"SD": "Smoke detector, photoelectric, addressable",
      "HD": "Heat detector, fixed temperature, addressable: 135 F in machine rooms, 194 F weatherproof at open landings",
      "DD": "Duct smoke detector with remote test station", "WF": "Sprinkler waterflow switch (monitor module)",
      "TS": "Sprinkler valve tamper switch (monitor module)",
      "FACP": "Fire alarm control panel, addressable, central-station communicator", "ANN": "Remote annunciator, LCD",
      "BELL": "Exterior waterflow alarm bell/strobe, weatherproof",
      "SCO": "Photoelectric combination smoke/CO alarm, UL 217 8th ed. and UL 2034, 120 V with battery, interconnected"}
MARKS = {
    "SNW Wiring Device": {"Duplex": ("DUP", "Duplex receptacle 20 A 125 V"), "GFCI": ("GFCI", "GFCI duplex receptacle"),
                          "Controlled": ("CR", "Controlled receptacle, automatic control, marked"),
                          "Floor box": ("FB", "Floor box with duplex receptacle and data")},
    "SNW Lighting Control": {"Switch": ("S", "Wall switch"), "Dimmer": ("DM", "Dimmer 0-10 V"),
                             "LV station": ("LV", "Low-voltage control station"),
                             "Occupancy sensor": ("OS", "Ceiling occupancy sensor, dual technology")},
    "SNW Load Connection": {"Junction box": ("J", "Junction box / equipment connection"),
                            "Equipment connection": ("EQ", "Equipment connection"),
                            "Motor connection": ("M", "Motor connection"), "EVSE": ("EV", "Level 2 EVSE"),
                            "EV-capable box": ("EVC", "EV-capable 40 A circuit in junction box"),
                            "Disconnect": ("DS", "Disconnect switch"), "Floor box": ("FBL", "Floor box (load connection)"),
                            "Allowance": ("AL", "Load allowance (schedule only)"),
                            "Special purpose receptacle": ("SP", "Special-purpose receptacle, dwelling dryer, NEMA "
                                                                 "14-30R 30 A 3-pole 4-wire grounding")},
}
# daylight-responsive control (calcs/daylight.py): the photosensor type of the lighting control family (b2_families)
MARKS["SNW Lighting Control"]["Photosensor"] = ("PS", "Ceiling photosensor, daylight-responsive dimming")
t = Transaction(d, "type marks")
fho = t.GetFailureHandlingOptions()
fho.SetFailuresPreprocessor(swallower())
t.SetFailureHandlingOptions(fho)
t.Start()
n = 0
mounted, mount_same, mount_err = [], [], []
for s in FilteredElementCollector(d).OfClass(FamilySymbol):
    fam = s.Family.Name
    val = None
    # SNW_Mounting of an SNW Luminaire type from luminaires.json, inline and never raising (logged in mount_err)
    if fam == "SNW Luminaire" and MOUNT.get(s.Name):
        try:
            pm = s.LookupParameter("SNW_Mounting")
            if pm is None or pm.IsReadOnly:
                mount_err.append("%s: no writable SNW_Mounting" % s.Name)
            elif pm.AsString() == MOUNT[s.Name]:
                mount_same.append(s.Name)
            elif pm.Set(MOUNT[s.Name]):
                mounted.append("%s: %s" % (s.Name, MOUNT[s.Name]))
            else:
                mount_err.append("%s: SNW_Mounting refused %s" % (s.Name, MOUNT[s.Name]))
        except Exception as ex:
            mount_err.append("%s: %s" % (s.Name, ex))
    if fam == "SNW Luminaire" and s.Name in LUM:
        val = LUM[s.Name]
    elif fam == "SNW Fire Alarm Device" and s.Name in FA:
        val = (s.Name, FA[s.Name])
    elif fam in MARKS and s.Name in MARKS[fam]:
        val = MARKS[fam][s.Name]
    elif fam.startswith("SNW") and s.Name == "Standard":
        val = ({"SNW Switchboard MSB": "MSB", "SNW Distribution Switchboard HDP": "HDP", "SNW Meter Center MC-R": "MCR",
                "SNW Meter Center MC-C": "MCC", "SNW Central Lighting Inverter": "ELI", "SNW Panelboard 1PH": "PNL1",
                "SNW Panelboard 3PH": "PNL3"}.get(fam, "PNL"), fam[4:])
    if val is None:
        continue
    s.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK).Set(val[0])
    p = s.get_Parameter(BuiltInParameter.ALL_MODEL_DESCRIPTION)
    if p is not None and not p.IsReadOnly:
        p.Set(val[1])
    n += 1
t.Commit()
d.Save()
RESULT["types"] = n
# the mountings as read from the luminaires.json on the VM (a stale copy shows here; rebuild.sh pushes it)
RESULT["mounting_read"] = ", ".join("%s %s" % (l["tag"], l.get("mount")) for l in _LUMS)
RESULT["mounting_set"] = mounted
RESULT["mounting_unchanged"] = len(mount_same)
RESULT["mounting_errors"] = mount_err
