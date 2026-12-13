# Build step 4b: Type Mark and Description on the SNW family types in the project (tags and schedules read them), and
# the mounting and LM-63 file of each luminaire type (SNW_Mounting and SNW_PhotometricFile, the MOUNTING and IES FILE
# columns of the E-601 fixture schedule) from luminaires.json: a type's mounting can change after b2_families built
# the family (type D chain-hung, type L surface/pendant), and a type b3_place.py made as a copy of its base type (types
# D1 and G1 from D and G, luminaires.json "base") has the base type's values until this step. That part fails soft: a
# type without the parameter, or one that refuses the value, is listed in RESULT["mounting_errors"] or
# RESULT["photometric_errors"] and the step goes on.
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
IESF = {"Type %s" % l["tag"]: l.get("ies") or "none (exit sign)" for l in _LUMS}     # as b2_families.py sets it


def set_text(s, name, value, done, same, err):
    """Set the text type parameter name of type s to value, never raising: the outcome goes in done, same or err."""
    try:
        pm = s.LookupParameter(name)
        if pm is None or pm.IsReadOnly:
            err.append("%s: no writable %s" % (s.Name, name))
        elif pm.AsString() == value:
            same.append(s.Name)
        elif pm.Set(value):
            done.append("%s: %s" % (s.Name, value))
        else:
            err.append("%s: %s refused %s" % (s.Name, name, value))
    except Exception as ex:
        err.append("%s: %s" % (s.Name, ex))


FA = {"SD": "Smoke detector, photoelectric, addressable",
      "HD": "Heat detector, fixed temperature, addressable, weatherproof: 194 F at the landings open to the outdoors, "
            "135 F in the hoistway pits",
      "DD": "Duct smoke detector with remote test station", "WF": "Sprinkler waterflow switch (monitor module)",
      "TS": "Sprinkler valve tamper switch (monitor module)",
      "FACP": "Fire alarm control panel, addressable, 4 NACs, dual-path central-station communicator",
      "ANN": "Remote annunciator, LCD", "BELL": "Exterior waterflow alarm bell, 24 VDC, weatherproof (BC 903.4.2)",
      "RM": "Control relay module, addressable, Form C: elevator recall and fan shutdown",
      "NPS": "NAC power supply, 24 VDC, 4 Class B NACs (3.0 A each), with batteries",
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
ies_set, ies_same, ies_err = [], [], []
for s in FilteredElementCollector(d).OfClass(FamilySymbol):
    fam = s.Family.Name
    val = None
    # SNW_Mounting and SNW_PhotometricFile of an SNW Luminaire type from luminaires.json, never raising
    if fam == "SNW Luminaire" and MOUNT.get(s.Name):
        set_text(s, "SNW_Mounting", MOUNT[s.Name], mounted, mount_same, mount_err)
    if fam == "SNW Luminaire" and s.Name in IESF:
        set_text(s, "SNW_PhotometricFile", IESF[s.Name], ies_set, ies_same, ies_err)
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
RESULT["photometric_set"] = ies_set
RESULT["photometric_unchanged"] = len(ies_same)
RESULT["photometric_errors"] = ies_err
