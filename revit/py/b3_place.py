# Build step 3: distribution systems, annotation families from the Autodesk sample, and every element in
# data/place.json (luminaires, devices, controls, fire alarm devices, panels and schedule loads).
# Writes data/placed.json (key -> element id) for b4; a re-run deletes what the previous run placed.
import clr
clr.AddReference("RevitAPI")
import os
import json
import math
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, XYZ, Line, Level, FamilySymbol, ElementId,
                               BuiltInParameter, StorageType, UnitUtils, UnitTypeId, ElementTransformUtils,
                               CopyPasteOptions, Transform, OpenOptions, ModelPathUtils, SaveOptions,
                               IFailuresPreprocessor, FailureProcessingResult, FailureSeverity, BuiltInCategory)
from Autodesk.Revit.DB.Structure import StructuralType
from Autodesk.Revit.DB.Electrical import (ElectricalSetting, ElectricalPhase, ElectricalPhaseConfiguration,
                                          DistributionSysType, VoltageType, ElectricalLoadClassification)
import sys
import System

PUB = r"C:\Users\Public\RVT"
DATA = os.path.join(PUB, "data")
SAMPLE = os.path.join(PUB, "links", "Snowdon Towers Sample Electrical.rvt")
P = json.load(open(os.path.join(DATA, "place.json")))
PLACED = os.path.join(DATA, "placed.json")

d = None
for _x in app.Documents:
    if _x.Title.startswith("SNW-E"):
        d = _x
if d is None:
    raise Exception("SNW-E.rvt is not open")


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


def conv(v, unit):
    return UnitUtils.ConvertToInternalUnits(float(v), unit)


# ------------------------------------------------------------------------------------------------ cleanup
ONLY_KEYS = ARGS.get("only_keys")
if ONLY_KEYS:
    fams = {e["family"] for e in P["elements"] if e["key"] in ONLY_KEYS}
    from Autodesk.Revit.DB import FamilyInstance  # noqa: E402
    ids = List[ElementId]([x.Id for x in FilteredElementCollector(d).OfClass(FamilyInstance)
                           if x.Symbol.Family.Name in fams])
    t = Transaction(d, "delete for re-place")
    t.Start()
    if ids.Count:
        d.Delete(ids)
    t.Commit()
    P["elements"] = [e for e in P["elements"] if e["key"] in ONLY_KEYS]
elif os.path.exists(PLACED) and not ARGS.get("keep"):
    old = json.load(open(PLACED))
    ids = List[ElementId]()
    for v in old.values():
        e = d.GetElement(ElementId(System.Int64(v)))
        if e is not None:
            ids.Add(e.Id)
    t = tx("delete previous placement")
    if ids.Count:
        d.Delete(ids)
    t.Commit()
    LOG("deleted", ids.Count, "previous elements")

# ------------------------------------------------------------------------------------------------ distribution
es = ElectricalSetting.GetElectricalSettings(d)
vts = {v.Name: v for v in FilteredElementCollector(d).OfClass(VoltageType)}
dst = {x.Name: x for x in FilteredElementCollector(d).OfClass(DistributionSysType)}
t = tx("distribution systems")
if "120/208 1PH 3W" not in dst:
    es.AddDistributionSysType("120/208 1PH 3W", ElectricalPhase.SinglePhase, ElectricalPhaseConfiguration.Undefined,
                              3, vts["208"], vts["120"])
t.Commit()
dst = {x.Name: x for x in FilteredElementCollector(d).OfClass(DistributionSysType)}
RESULT["distribution"] = sorted(dst.keys())

# ------------------------------------------------------------------------------------------------ tags from sample
want_tags = [("Lighting Fixture Tag", None), ("Fire Alarm Device Tag", None),
             ("Electrical Device Panel-Circuit Tag", None), ("Electrical Equipment Panel Tag", None)]
have = {(s.Family.Name, s.Name) for s in FilteredElementCollector(d).OfClass(FamilySymbol)}
missing = [f for f, _ in want_tags if not any(h[0] == f for h in have)]
if missing and not ARGS.get("skip_sample"):
    sd = None
    for _x in app.Documents:
        if _x.Title.startswith("Snowdon Towers Sample Electrical"):
            sd = _x
    opened = sd is None
    if sd is None:
        sd = app.OpenDocumentFile(ModelPathUtils.ConvertUserVisiblePathToModelPath(SAMPLE), OpenOptions())
    ids = List[ElementId]()
    for s in FilteredElementCollector(sd).OfClass(FamilySymbol):
        if s.Family.Name in missing:
            ids.Add(s.Id)
    t = tx("copy tags")
    copied = ElementTransformUtils.CopyElements(sd, ids, d, Transform.Identity, CopyPasteOptions())
    t.Commit()
    if opened:
        sd.Close(False)
    RESULT["copied_from_sample"] = missing
    LOG("copied", copied.Count, "symbols from the sample:", missing)

# ------------------------------------------------------------------------------------------------ placement
from Autodesk.Revit.DB import Family  # noqa: E402
RESULT["snw_families"] = sorted("%s (%d types)" % (f.Name, len(list(f.GetFamilySymbolIds())))
                                for f in FilteredElementCollector(d).OfClass(Family) if f.Name.startswith("SNW"))
LV = {l.Name: l for l in FilteredElementCollector(d).OfClass(Level)}
SYM = {}
for s in FilteredElementCollector(d).OfClass(FamilySymbol):
    SYM[(s.Family.Name, s.Name)] = s
LCL = {x.Name: x.Id for x in FilteredElementCollector(d).OfClass(ElectricalLoadClassification)}
RESULT["load_classes"] = sorted(LCL.keys())

# A luminaire type made from another (luminaires.json "base": types D1 and G1 are types D and G without their
# integral sensors) that the loaded SNW Luminaire family lacks (the family was built before the type was added) is
# made here as a copy of its base type, as the MLO panel types are below: the same body, load and light source (the
# same photometry).
# b4_typemarks.py then sets its Type Mark, Description, SNW_Mounting and SNW_PhotometricFile from luminaires.json.
# Fails soft: a type that cannot be made is logged in RESULT["derived_type_errors"] and its elements are counted in
# RESULT["missing_symbols"], as any missing type is.
derived, derive_err = [], []
try:
    _used = {(e["family"], e["type"]) for e in P["elements"] if e["family"] == "SNW Luminaire"}
    _todo = []
    for _l in json.load(open(os.path.join(DATA, "luminaires.json"))):
        _k = ("SNW Luminaire", "Type %s" % _l["tag"])
        if _l.get("base") and _k in _used and _k not in SYM:
            _todo.append((_k, ("SNW Luminaire", "Type %s" % _l["base"])))
    if _todo:
        t = tx("derived luminaire types")
        try:
            for _k, _bk in _todo:
                if _bk not in SYM:
                    derive_err.append("%s: the family has no %s to copy" % (_k[1], _bk[1]))
                    continue
                try:
                    SYM[_bk].Duplicate(_k[1])
                    derived.append("%s from %s" % (_k[1], _bk[1]))
                except Exception as ex:
                    derive_err.append("%s: %s" % (_k[1], ex))
            t.Commit()
        except Exception as ex:
            derive_err.append("derived luminaire types: %s" % ex)
            try:
                t.RollBack()
            except Exception:
                pass
        # the new types as FamilySymbol objects, for activation and placement
        for s in FilteredElementCollector(d).OfClass(FamilySymbol):
            SYM[(s.Family.Name, s.Name)] = s
except Exception as ex:
    derive_err.append("luminaires.json: %s" % ex)
RESULT["derived_types"] = derived
RESULT["derived_type_errors"] = derive_err
if derived or derive_err:
    LOG("derived luminaire types:", derived, derive_err)

t = tx("activate")
for e in P["elements"]:
    s = SYM.get((e["family"], e["type"]))
    if s is not None and not s.IsActive:
        s.Activate()
t.Commit()

PANEL_POLES = {}
for c in P["circuits"]:
    PANEL_POLES[c["panel"]] = PANEL_POLES.get(c["panel"], 0) + c["poles"]

# E-601 note 1: a schedule total is the connected load at 100 % (a feeder carries the connected load of the panel it
# feeds), so a panel whose total is above its main rating states its CALC-01 demand in its header notes. A feeder
# circuit in place.json carries the demand of the panel it feeds; design.json has the service demand (MSB).
_DP = os.path.join(DATA, "design.json")
DES = json.load(open(_DP)) if os.path.exists(_DP) else {}
PANEL_REC = {p["name"]: p for p in P.get("panels", [])}
PANEL_CKTS = {}
for c in P["circuits"]:
    PANEL_CKTS.setdefault(c["panel"], []).append(c)
DEMAND_NOTED = []
# Breaker types (calcs/design.py BKR, design.json breaker_types): the code printed in brackets after a circuit's load
# name where its breaker gives the protection (place.json bkr; the name b4_circuits.py sets), and the legend of the
# codes on the panel in its header notes
BKR_TEXT = DES.get("breaker_types", {})
PANEL_BKR = {}
for c in P["circuits"]:
    if c.get("bkr"):
        PANEL_BKR.setdefault(c["panel"], [])
        if c["bkr"] not in PANEL_BKR[c["panel"]]:
            PANEL_BKR[c["panel"]].append(c["bkr"])
HEADER_CUT = []


def bkr_note(name):
    """' BREAKER TYPES: [AFCI] COMBINATION AFCI; [GFCI] GFCI.' for the codes on the panel: the legend of the codes
    printed in brackets after the load names. Revit prints the header notes on one line across the schedule, so the
    whole header must fit its width (calcs/sheetset.py checks it, building the header as this file does)."""
    codes = PANEL_BKR.get(name, [])
    if not codes:
        return ""
    missing = [k for k in codes if k not in BKR_TEXT]
    if missing:
        LOG("breaker types without a legend text (design.json breaker_types)", name, missing)
    return " BREAKER TYPES: %s." % "; ".join("[%s] %s" % (k, BKR_TEXT.get(k, k).upper()) for k in codes)


def connected_va(name, seen=()):
    tot = 0.0
    for c in PANEL_CKTS.get(name, []):
        sub = [k[6:] for k in c.get("keys", []) if k.startswith("panel:") and k[6:] not in seen]
        tot += sum(connected_va(x, seen + (name,)) for x in sub) if c["kind"] == "feeder" and sub else c["va"]
    return tot


def demand_note(name):
    """' CALC-01 DEMAND 25.4 KVA, 122 A (E-601 NOTE 1).' when the schedule total is above the main rating."""
    try:
        p = PANEL_REC.get(name)
        if p is None or not p.get("mcb"):
            return ""
        k = 208.0 * (math.sqrt(3.0) if p["phases"] == 3 else 1.0)
        if connected_va(name) / k <= p["mcb"]:
            return ""
        feed = [c for c in P["circuits"] if c["kind"] == "feeder" and "panel:" + name in c.get("keys", [])]
        if feed:
            va, a = float(feed[0]["va"]), float(feed[0]["va"]) / k
        elif p["fed_from"] not in PANEL_REC and DES.get("service_va"):
            va, a = float(DES["service_va"]), float(DES["service_a"])
        else:
            return ""
        DEMAND_NOTED.append(name)
        return " CALC-01 DEMAND %.1f KVA, %s A (E-601 NOTE 1)." % (va / 1000.0, "{:,.0f}".format(a))
    except Exception as ex:
        LOG("demand note", name, str(ex)[:160])
        return ""


def setp(el, name, value):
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


placed = {}
missing_sym = {}
errors = []
t = tx("place elements")
for e in P["elements"]:
    s = SYM.get((e["family"], e["type"]))
    if s is None:
        missing_sym[e["family"] + " : " + e["type"]] = missing_sym.get(e["family"] + " : " + e["type"], 0) + 1
        continue
    lv = LV[e["level"]]
    try:
        inst = d.Create.NewFamilyInstance(XYZ(e["x"], e["y"], lv.Elevation), s, lv, StructuralType.NonStructural)
        pe = inst.get_Parameter(BuiltInParameter.INSTANCE_ELEVATION_PARAM)
        if pe is not None and not pe.IsReadOnly:
            pe.Set(float(e["off"]))
        if abs(e["rot"]) > 1e-6:
            ElementTransformUtils.RotateElement(d, inst.Id, Line.CreateBound(XYZ(e["x"], e["y"], 0),
                                                                            XYZ(e["x"], e["y"], 1)), e["rot"])
        pr = e["params"]
        for k in ("SNW_Emergency", "SNW_DeviceNote", "Comments"):
            if k in pr:
                setp(inst, k, pr[k])
        if "load_va" in pr:
            setp(inst, "SNW Load", conv(pr["load_va"], UnitTypeId.VoltAmperes))
        if "volts" in pr:
            setp(inst, "SNW Voltage", conv(pr["volts"], UnitTypeId.Volts))
        if "poles" in pr:
            setp(inst, "SNW Poles", int(pr["poles"]))
        if "load_class" in pr and pr["load_class"] in LCL:
            setp(inst, "SNW Load Class", LCL[pr["load_class"]])
        if e["cat"] == "panel":
            inst.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_NAME).Set(pr["panel_name"])
            ds = dst.get(pr["distribution"])
            if ds is not None:
                inst.get_Parameter(BuiltInParameter.RBS_FAMILY_CONTENT_DISTRIBUTION_SYSTEM).Set(ds.Id)
            pm = inst.get_Parameter(BuiltInParameter.RBS_ELEC_MAINS)
            if pm is not None and not pm.IsReadOnly:
                pm.Set(conv(pr["mains"], UnitTypeId.Amperes))
            poles = PANEL_POLES.get(pr["panel_name"], 0)
            step = 2 if pr["distribution"].startswith("120/208 1PH") else 6
            slots = max(12, int(math.ceil((poles + step) / float(step)) * step))
            pp = inst.get_Parameter(BuiltInParameter.RBS_ELEC_MAX_POLE_BREAKERS)
            if pp is not None and not pp.IsReadOnly:
                pp.Set(slots)
            setp(inst, "Mark", pr["panel_name"])
            setp(inst, "Comments", (pr.get("note") or "")[:250])
            sc = inst.get_Parameter(BuiltInParameter.RBS_ELEC_SHORT_CIRCUIT_RATING)
            if sc is not None and not sc.IsReadOnly:
                if sc.StorageType == StorageType.String:
                    sc.Set("%d kA" % pr["aic_ka"])
                elif sc.StorageType == StorageType.Double:
                    sc.Set(conv(pr["aic_ka"] * 1000.0, UnitTypeId.Amperes))
            # panel schedule header: main device, mounting, enclosure and notes (the template reads these)
            fam_name = e["family"]
            # main device: the service switchboard MSB has a fused main switch; the inverter takes its 30 A Class J
            # feeder fuse at HDP through a non-automatic input switch; a panel or switchboard with no main device is
            # MLO: HDP has main lugs, fed by the Class L fused switch in the MSB (its fusible branch devices are not a
            # main fused switch)
            if fam_name == "SNW Switchboard MSB":
                mtype = "FUSED SWITCH"
            elif fam_name == "SNW Central Lighting Inverter":
                mtype = "INPUT SWITCH, NON-AUTOMATIC"
            else:
                mtype = "MCB" if pr["mcb"] else "MLO"
            mp = inst.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_MCB_RATING_PARAM)
            if pr["mcb"] and mp is not None and not mp.IsReadOnly:
                mp.Set(conv(pr["mcb"], UnitTypeId.Amperes))
            qi = inst.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_MAINSTYPE_PARAM)
            if (qi is None or qi.IsReadOnly) and mtype == "MLO":
                # Mains Type is a type parameter in these families: MLO panels get their own type so the MCB panels
                # placed later do not overwrite it
                nt = SYM.get((fam_name, "MLO"))
                if nt is None:
                    nt = s.Duplicate("MLO")
                    SYM[(fam_name, "MLO")] = nt
                inst.ChangeTypeId(nt.Id)
            for tgt in (inst, inst.Symbol):
                q = tgt.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_MAINSTYPE_PARAM)
                if q is not None and not q.IsReadOnly:
                    q.Set(mtype)
                    break
            if "Switchboard" in fam_name or "Meter Center" in fam_name or "Inverter" in fam_name:
                mounting = "FLOOR"
            elif "1PH" in fam_name:
                mounting = "FLUSH"
            else:
                mounting = "SURFACE"
            hdr = "%s. MAIN: %s%s.%s%s" % ((pr.get("note") or pr["panel_name"]).upper(), mtype,
                                            (" %d A" % pr["mcb"]) if pr["mcb"] and mtype not in
                                            ("MLO", "INPUT SWITCH, NON-AUTOMATIC") else "",
                                            demand_note(pr["panel_name"]), bkr_note(pr["panel_name"]))
            if len(hdr) > 250:
                HEADER_CUT.append(pr["panel_name"])
                LOG("header notes over 250 characters, cut", pr["panel_name"], len(hdr))
            for bip, val in ((BuiltInParameter.RBS_ELEC_MOUNTING, mounting),
                             (BuiltInParameter.RBS_ELEC_ENCLOSURE, "NEMA 3R" if pr["panel_name"] == "RP-H" else "NEMA 1"),
                             (BuiltInParameter.RBS_ELEC_PANEL_SCHEDULE_HEADER_NOTES_PARAM, hdr[:250])):
                q = inst.get_Parameter(bip)
                if q is not None and not q.IsReadOnly:
                    q.Set(val)
        placed[e["key"]] = inst.Id.Value
    except Exception as ex:
        errors.append((e["key"], str(ex)[:160]))
t.Commit()
if ONLY_KEYS and os.path.exists(PLACED):
    _all = json.load(open(PLACED))
    _all.update(placed)
    placed = _all
json.dump(placed, open(PLACED, "w"))
RESULT["placed"] = len(placed)  # all keys on record
RESULT["header_notes_cut"] = HEADER_CUT
RESULT["missing_symbols"] = missing_sym
RESULT["errors"] = errors[:30]
RESULT["n_errors"] = len(errors)
RESULT["demand_notes"] = DEMAND_NOTED
d.Save()
LOG("saved")
