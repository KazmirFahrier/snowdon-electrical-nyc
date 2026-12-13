# Build step 2: the SNW families, written to C:\Users\Public\RVT\families and loaded into SNW-E.rvt.
#   SNW Luminaire           Lighting Fixtures. Parametric Length / Width / Depth (labeled, locked reference planes),
#                           one type per luminaire tag with its own LM-63 photometric web, lumens, watts and the
#                           SNW shared parameters; 120 V power connector (RVT-01).
#   SNW Fire Alarm Device   Fire Alarm Devices, one type per device kind.
#   SNW Load Connection     Electrical Fixtures. Power connector whose load, voltage, poles and load classification
#                           are instance parameters (appliances, equipment, floors drawn by reference).
#   SNW equipment           Electrical Equipment: panelboards (3-phase and 1-phase 3-wire), switchboard, meter
#                           centers, house distribution switchboard, central lighting inverter.
import clr
clr.AddReference("RevitAPI")
import os
import sys
import json
import math
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, XYZ, Line, Arc, CurveArray, CurveArrArray,
                               SketchPlane, Plane, Options, Solid, PlanarFace, ReferenceArray, ReferencePlane,
                               ViewPlan, ViewType, BuiltInParameter, SaveAsOptions, ExternalDefinitionCreationOptions,
                               SpecTypeId, GroupTypeId, IFamilyLoadOptions, FamilySource, UnitUtils, UnitTypeId,
                               ElementId, Family, IFailuresPreprocessor, FailureProcessingResult,
                               FailureSeverity)
from Autodesk.Revit.DB.Electrical import ElectricalSystemType, ElectricalLoadClassification
from Autodesk.Revit.DB import ConnectorElement
from Autodesk.Revit.DB.Lighting import (LightFamily, LightDistributionStyle, LightShapeStyle,
                                        PhotometricWebLightDistribution, InitialFluxIntensity, BasicLossFactor,
                                        CustomInitialColor)

PUB = r"C:\Users\Public\RVT"
FAM = os.path.join(PUB, "families")
IES = os.path.join(PUB, "ies")
TPL = r"C:\ProgramData\Autodesk\RVT 2027\Family Templates\English-Imperial"
SP = os.path.join(PUB, "revit", "SNW_SharedParameters.txt")
for _d in (FAM, os.path.dirname(SP)):
    if not os.path.isdir(_d):
        os.makedirs(_d)
ONLY = ARGS.get("only")          # optional list of family names to (re)build

d = None
for _x in app.Documents:
    if _x.Title.startswith("SNW-E"):
        d = _x
if d is None:
    raise Exception("SNW-E.rvt is not open: run b1 first")


def va(x):
    return UnitUtils.ConvertToInternalUnits(float(x), UnitTypeId.VoltAmperes)


def volts(x):
    return UnitUtils.ConvertToInternalUnits(float(x), UnitTypeId.Volts)


# ------------------------------------------------------------------------------------------------ shared params
if not os.path.exists(SP):
    open(SP, "w").close()
app.SharedParametersFilename = SP
DFILE = app.OpenSharedParameterFile()
GRP = DFILE.Groups.get_Item("SNW Electrical")
if GRP is None:
    GRP = DFILE.Groups.Create("SNW Electrical")
SHARED = [("SNW_Lumens", SpecTypeId.Number, "Initial luminaire lumens (absolute photometry)"),
          ("SNW_InputWatts", SpecTypeId.Number, "Luminaire input watts"),
          ("SNW_Efficacy", SpecTypeId.Number, "Luminaire efficacy, lm/W (formula)"),
          ("SNW_CCT", SpecTypeId.Number, "Correlated color temperature, K"),
          ("SNW_Mounting", SpecTypeId.String.Text, "Mounting"),
          ("SNW_PhotometricFile", SpecTypeId.String.Text, "LM-63 file name"),
          ("SNW_Emergency", SpecTypeId.Boolean.YesNo, "On the central lighting inverter (UL 924)"),
          ("SNW_LumensText", SpecTypeId.String.Text, "Lumens as scheduled (N/A for the exit sign)"),
          ("SNW_EfficacyText", SpecTypeId.String.Text, "Efficacy as scheduled, lm/W (N/A for the exit sign)"),
          ("SNW_CCTText", SpecTypeId.String.Text, "CCT as scheduled, K (N/A for the exit sign)"),
          ("SNW_DeviceNote", SpecTypeId.String.Text, "Device note / code basis")]      # DeviceNote stays last
SDEF = {}
for name, spec, desc in SHARED:
    dfn = GRP.Definitions.get_Item(name)
    if dfn is None:
        o = ExternalDefinitionCreationOptions(name, spec)
        o.Description = desc
        dfn = GRP.Definitions.Create(o)
    SDEF[name] = dfn


# ------------------------------------------------------------------------------------------------ helpers
def warn_swallower():
    """Deletes warnings when a transaction commits. Symbols that share a line (the dimmer underline on the LV
    station box) raise "Highlighted lines overlap" in the family editor, whose dialog stops the runner until someone
    clicks OK. Same class and cache as b3_place.py and b4_circuits.py."""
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


def tx(doc, name):
    t = Transaction(doc, name)
    try:
        o = t.GetFailureHandlingOptions()
        o.SetFailuresPreprocessor(warn_swallower())
        t.SetFailureHandlingOptions(o)
    except Exception as e:
        LOG("warnings will show as dialogs:", e)
    t.Start()
    return t


def plan_view(fd):
    for v in FilteredElementCollector(fd).OfClass(ViewPlan):
        if not v.IsTemplate and v.ViewType == ViewType.FloorPlan:
            return v


def rect_loop(x0, y0, x1, y1, z):
    pts = [XYZ(x0, y0, z), XYZ(x1, y0, z), XYZ(x1, y1, z), XYZ(x0, y1, z)]
    ca = CurveArray()
    for i in range(4):
        ca.Append(Line.CreateBound(pts[i], pts[(i + 1) % 4]))
    return ca


def circle_loop(cx, cy, r, z):
    ca = CurveArray()
    c = XYZ(cx, cy, z)
    ca.Append(Arc.Create(c, r, 0.0, math.pi, XYZ.BasisX, XYZ.BasisY))
    ca.Append(Arc.Create(c, r, math.pi, 2 * math.pi, XYZ.BasisX, XYZ.BasisY))
    return ca


def extrude(fd, loop, z0, h):
    prof = CurveArrArray()
    prof.Append(loop)
    sp = SketchPlane.Create(fd, Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ(0, 0, z0)))
    return fd.FamilyCreate.NewExtrusion(True, prof, sp, h)


def solid_faces(el):
    opt = Options()
    opt.ComputeReferences = True
    out = []
    for g in el.get_Geometry(opt):
        try:
            fs = g.Faces
        except Exception:
            try:
                fs = clr.Convert(g, Solid).Faces
            except Exception:
                continue
        for f in fs:
            out.append(f)
    return out


def face_n(el, n):
    for f in solid_faces(el):
        try:
            fn = f.FaceNormal
        except Exception:
            try:
                fn = clr.Convert(f, PlanarFace).FaceNormal
            except Exception:
                continue
        if fn.IsAlmostEqualTo(n):
            return f
    return None


def load_class(fd, name):
    for lc in FilteredElementCollector(fd).OfClass(ElectricalLoadClassification):
        if lc.Name == name:
            return lc.Id
    return None


def add_connector(fd, el, poles, v, load_param=None, volt_param=None, poles_param=None, lc_param=None,
                  lc_name=None, pf=1.0, normal=XYZ.BasisZ):
    f = face_n(el, normal)
    conn = ConnectorElement.CreateElectricalConnector(fd, ElectricalSystemType.PowerBalanced, f.Reference)
    fm = fd.FamilyManager
    pp = conn.get_Parameter(BuiltInParameter.RBS_ELEC_NUMBER_OF_POLES)
    if poles_param is not None:
        fm.AssociateElementParameterToFamilyParameter(pp, poles_param)
    else:
        pp.Set(int(poles))
    pv = conn.get_Parameter(BuiltInParameter.RBS_ELEC_VOLTAGE)
    if volt_param is not None:
        fm.AssociateElementParameterToFamilyParameter(pv, volt_param)
    else:
        pv.Set(volts(v))
    if load_param is not None:
        fm.AssociateElementParameterToFamilyParameter(conn.get_Parameter(BuiltInParameter.RBS_ELEC_APPARENT_LOAD),
                                                      load_param)
    if lc_param is not None:
        fm.AssociateElementParameterToFamilyParameter(
            conn.get_Parameter(BuiltInParameter.RBS_ELEC_LOAD_CLASSIFICATION), lc_param)
    elif lc_name:
        lc = load_class(fd, lc_name)
        if lc is not None:
            conn.get_Parameter(BuiltInParameter.RBS_ELEC_LOAD_CLASSIFICATION).Set(lc)
    try:
        conn.get_Parameter(BuiltInParameter.RBS_ELEC_POWER_FACTOR).Set(pf)
    except Exception:
        pass
    return conn


def get_opts():
    o = getattr(sys, "snw_loadopts", None)
    if o is not None:
        return o

    class SNWLoadOpts(IFamilyLoadOptions):
        __namespace__ = "SNWRunnerLoadOpts"

        def OnFamilyFound(self, familyInUse, overwriteParameterValues):
            return (True, True)

        def OnSharedFamilyFound(self, sharedFamily, familyInUse, source, overwriteParameterValues):
            return (True, FamilySource.Family, True)

    sys.snw_loadopts = SNWLoadOpts()
    return sys.snw_loadopts


def finish(fd, name):
    path = os.path.join(FAM, name + ".rfa")
    o = SaveAsOptions()
    o.OverwriteExistingFile = True
    fd.SaveAs(path, o)
    try:
        fam = fd.LoadFamily(d, get_opts())
        LOG("loaded", name, "id", fam.Id)
    except Exception as e:
        LOG("LoadFamily with options failed for", name, ":", e, "- trying LoadFamily(path)")
        t = tx(d, "load " + name)
        ok = d.LoadFamily(path)
        t.Commit()
        LOG("  loaded from file:", ok)
    fd.Close(False)
    RESULT.setdefault("families", []).append(name)


def want(name):
    return not ONLY or name in ONLY


# ------------------------------------------------------------------------------------------------ SNW Luminaire
LUM = json.load(open(os.path.join(PUB, "data", "luminaires.json")))
if want("SNW Luminaire"):
    fd = app.NewFamilyDocument(os.path.join(TPL, "Lighting Fixture.rft"))
    fm = fd.FamilyManager
    v = plan_view(fd)
    t = tx(fd, "luminaire")
    if fm.Types.Size == 0:
        fm.NewType("tmp")
    pL = fm.AddParameter("Length", GroupTypeId.Geometry, SpecTypeId.Length, False)
    pW = fm.AddParameter("Width", GroupTypeId.Geometry, SpecTypeId.Length, False)
    pD = fm.AddParameter("Depth", GroupTypeId.Geometry, SpecTypeId.Length, False)
    pLoad = fm.AddParameter("SNW Apparent Load", GroupTypeId.ElectricalLoads, SpecTypeId.ApparentPower, False)
    pVolt = fm.AddParameter("SNW Voltage", GroupTypeId.ElectricalLoads, SpecTypeId.ElectricalPotential, False)
    sp = {}
    for name, spec, desc in SHARED[:-1]:         # all but SNW_DeviceNote
        sp[name] = fm.AddParameter(SDEF[name], GroupTypeId.LightPhotometrics if name != "SNW_Emergency"
                                   else GroupTypeId.ElectricalLighting, name == "SNW_Emergency")
    fm.Set(pL, 4.0)
    fm.Set(pW, 2.0)
    fm.Set(pD, 0.33)
    fd.Regenerate()
    planes = {rp.Name: rp for rp in FilteredElementCollector(fd).OfClass(ReferencePlane)}
    cLR = planes.get("Center (Left/Right)")
    cFB = planes.get("Center (Front/Back)")

    def rp(x0, y0, x1, y1, name):
        p = fd.FamilyCreate.NewReferencePlane(XYZ(x0, y0, 0), XYZ(x1, y1, 0), XYZ.BasisZ, v)
        p.Name = name
        return p

    left, right = rp(-2.0, -6, -2.0, 6, "SNW Left"), rp(2.0, -6, 2.0, 6, "SNW Right")
    front, back = rp(-6, -1.0, 6, -1.0, "SNW Front"), rp(-6, 1.0, 6, 1.0, "SNW Back")
    fd.Regenerate()

    def dim(refs, p0, p1):
        ra = ReferenceArray()
        for r in refs:
            ra.Append(r)
        return fd.FamilyCreate.NewDimension(v, Line.CreateBound(p0, p1), ra)

    dL = dim([left.GetReference(), right.GetReference()], XYZ(-6, 4, 0), XYZ(6, 4, 0))
    dL.FamilyLabel = pL
    dW = dim([front.GetReference(), back.GetReference()], XYZ(4, -6, 0), XYZ(4, 6, 0))
    dW.FamilyLabel = pW
    if cLR is not None:
        e1 = dim([left.GetReference(), cLR.GetReference(), right.GetReference()], XYZ(-6, 3, 0), XYZ(6, 3, 0))
        e1.AreSegmentsEqual = True
    if cFB is not None:
        e2 = dim([front.GetReference(), cFB.GetReference(), back.GetReference()], XYZ(3, -6, 0), XYZ(3, 6, 0))
        e2.AreSegmentsEqual = True
    ext = extrude(fd, rect_loop(-2.0, -1.0, 2.0, 1.0, 0.0), 0.0, 0.33)
    fd.Regenerate()
    fm.AssociateElementParameterToFamilyParameter(ext.get_Parameter(BuiltInParameter.EXTRUSION_END_PARAM), pD)
    locked = 0
    for plane, n in ((left, XYZ(-1, 0, 0)), (right, XYZ(1, 0, 0)), (front, XYZ(0, -1, 0)), (back, XYZ(0, 1, 0))):
        f = face_n(ext, n)
        try:
            al = fd.FamilyCreate.NewAlignment(v, plane.GetReference(), f.Reference)
            al.IsLocked = True
            locked += 1
        except Exception as e:
            LOG("alignment failed", plane.Name, e)
    RESULT["luminaire_locked_faces"] = locked
    # round luminaires: one cylinder per type, shown by type (the box shows for the rectangular types)
    pBox = fm.AddParameter("Show Box", GroupTypeId.Visibility, SpecTypeId.Boolean.YesNo, False)
    fm.AssociateElementParameterToFamilyParameter(ext.get_Parameter(BuiltInParameter.IS_VISIBLE_PARAM), pBox)
    ROUND = {"B": 0.33, "E": 0.17, "H": 0.75, "J": 0.3, "L": 0.58}
    rnd = {}
    for _tag, _r in ROUND.items():
        _c = extrude(fd, circle_loop(0, 0, _r, 0.0), 0.0, 0.25)
        fd.Regenerate()
        fm.AssociateElementParameterToFamilyParameter(_c.get_Parameter(BuiltInParameter.EXTRUSION_END_PARAM), pD)
        _p = fm.AddParameter("Show Round " + _tag, GroupTypeId.Visibility, SpecTypeId.Boolean.YesNo, False)
        fm.AssociateElementParameterToFamilyParameter(_c.get_Parameter(BuiltInParameter.IS_VISIBLE_PARAM), _p)
        rnd[_tag] = _p
    # the connector's apparent load is input watts / 0.9 (the CALC-01 basis); its power factor stays 1.0 so the panel
    # schedule totals are plain sums of the circuit loads, as in CALC-01 (at 0.9 Revit adds them as phasors)
    add_connector(fd, ext, 1, 120, load_param=pLoad, volt_param=pVolt, lc_name="Lighting", pf=1.0)
    fm.SetFormula(sp["SNW_Efficacy"], "if(SNW_InputWatts > 0, round(SNW_Lumens / SNW_InputWatts * 10) / 10, 0)")
    t.Commit()
    # types
    t = tx(fd, "luminaire types")
    tm = fm.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK)
    ds = fm.get_Parameter(BuiltInParameter.ALL_MODEL_DESCRIPTION)
    flex = []
    for L in LUM:
        name = "Type %s" % L["tag"]
        fm.NewType(name)
        fm.Set(pL, L["L"])
        fm.Set(pW, L["W"])
        fm.Set(pD, L["D"])
        fm.Set(pBox, 0 if L["tag"] in ROUND else 1)
        for _tag, _p in rnd.items():
            fm.Set(_p, 1 if _tag == L["tag"] else 0)
        fm.Set(pLoad, va(L["w"] / 0.9))
        fm.Set(pVolt, volts(120))
        fm.Set(sp["SNW_Lumens"], float(L["lm"]))
        fm.Set(sp["SNW_InputWatts"], float(L["w"]))
        fm.Set(sp["SNW_CCT"], float(L["cct"]))
        fm.Set(sp["SNW_Mounting"], L["mount"])
        fm.Set(sp["SNW_PhotometricFile"], L["ies"] or "none (exit sign)")
        # E-601 schedules these text copies: N/A where the value is zero (exit sign); efficacy rounded half up to
        # 0.1 lm/W like the SNW_Efficacy formula, without a trailing .0
        eff = "%.1f" % (math.floor(float(L["lm"]) / float(L["w"]) * 10.0 + 0.5) / 10.0) if L["lm"] and L["w"] else ""
        fm.Set(sp["SNW_LumensText"], "%d" % L["lm"] if L["lm"] else "N/A")
        fm.Set(sp["SNW_EfficacyText"], (eff[:-2] if eff.endswith(".0") else eff) or "N/A")
        fm.Set(sp["SNW_CCTText"], "%d" % L["cct"] if L["cct"] else "N/A")
        if tm is not None:
            fm.Set(tm, L["tag"])
        if ds is not None:
            fm.Set(ds, L["desc"])
        fd.Regenerate()
        bb = ext.get_BoundingBox(None)
        flex.append((L["tag"], round(bb.Max.X - bb.Min.X, 2), round(bb.Max.Y - bb.Min.Y, 2), round(bb.Max.Z - bb.Min.Z, 2)))
    for ft in list(fm.Types):
        if ft.Name == "tmp" or ft.Name.startswith("Family"):
            fm.CurrentType = ft
            fm.DeleteCurrentType()
    t.Commit()
    RESULT["luminaire_flex_check"] = flex
    # light source: photometric web per type
    t = tx(fd, "light sources")
    lf = LightFamily.GetLightFamily(fd)
    if lf is None:
        LOG("no light source in the template family")
    else:
        lf.SetLightShapeStyle(LightShapeStyle.Point)
        lf.SetLightDistributionStyle(LightDistributionStyle.PhotometricWeb)
        bytag = {"Type %s" % L["tag"]: L for L in LUM}
        tags = {L["tag"]: L for L in LUM}
        done, light_err = [], []
        for i in range(lf.GetNumberOfLightTypes()):
            nm = lf.GetLightTypeName(i)
            L = bytag.get(nm)
            if L is None:
                continue
            # each type's own LM-63 file (lighting/ies, pushed to the VM's ies folder); a type made from a base type
            # (luminaires.json "base": D1 from D, the same photometry) whose file is not there yet takes its base
            # type's file. Fails soft: a light type that refuses its values is logged and the family is still built.
            try:
                lt = lf.GetLightType(i)
                ies = os.path.join(IES, L["ies"] or "SNW-L.ies")
                base = tags.get(L.get("base") or "")
                if not os.path.exists(ies) and base is not None and base.get("ies"):
                    light_err.append("%s: no %s, light source from %s" % (nm, ies, base["ies"]))
                    ies = os.path.join(IES, base["ies"])
                lt.SetLightDistribution(PhotometricWebLightDistribution(ies, 0.0))
                lt.SetInitialIntensity(InitialFluxIntensity(float(L["lm"] or 1.0)))
                lt.SetLossFactor(BasicLossFactor(0.85))
                if L["cct"]:
                    lt.SetInitialColor(CustomInitialColor(float(L["cct"])))
                done.append(nm)
            except Exception as ex:
                light_err.append("%s: %s" % (nm, ex))
        RESULT["light_types"] = done
        RESULT["light_type_errors"] = light_err
        if light_err:
            LOG("light sources:", light_err)
    t.Commit()
    finish(fd, "SNW Luminaire")

# ------------------------------------------------------------------------------------------------ SNW Fire Alarm Device
FA_TYPES = [("SD", "Smoke detector, photoelectric, addressable", "round"),
            # the recall heat detectors: at the landings open to the outdoors and in the hoistway pits, at the pit
            # sprinkler (calcs/devices.py PIT_HD)
            ("HD", "Heat detector, fixed temperature, addressable, weatherproof: 194 F at the landings open to the "
                   "outdoors, 135 F in the hoistway pits", "round"),
            ("DD", "Duct smoke detector with remote test station", "box_s"),
            ("WF", "Sprinkler waterflow switch (monitor module)", "box_s"),
            ("TS", "Sprinkler valve tamper switch (monitor module)", "box_s"),
            ("FACP", "Fire alarm control panel, addressable, 4 NACs, dual-path central-station communicator", "box_l"),
            ("ANN", "Remote annunciator, LCD", "box_m"),
            ("BELL", "Exterior waterflow alarm bell, 24 VDC, weatherproof (BC 903.4.2)", "round"),
            ("SCO", "Photoelectric combination smoke/CO alarm, UL 217 8th ed. and UL 2034, 120 V with battery, interconnected", "round"),
            ("CO", "Carbon monoxide detector with sounder base, addressable, on the FACP (BC 915.1.2)", "round"),
            ("STA", "CO visual notification appliance, amber lens, marked CARBON MONOXIDE (1 RCNY 915-01(g))", "box_s"),
            # the kitchen hood's fire-extinguishing system on the fire alarm system (NYC FC 904.3.5, BC 907.4.4):
            # an addressable monitor module on a release switch in the system's release cabinet (calcs/devices.py MM)
            ("MM", "Monitor module, addressable, kitchen hood fire-extinguishing system release switch", "box_s"),
            # the control relays of the elevator recall and of the ERV fan shutdown, and the NAC power supply of
            # NACs 5 and 6 (calcs/devices.py RM, NPS)
            ("RM", "Control relay module, addressable, Form C: elevator recall and fan shutdown", "box_s"),
            ("NPS", "NAC power supply, 24 VDC, 4 Class B NACs (3.0 A each), with batteries", "box_m")]
if want("SNW Fire Alarm Device"):
    fd = app.NewFamilyDocument(os.path.join(TPL, "Fire Alarm Device.rft"))
    fm = fd.FamilyManager
    t = tx(fd, "fa")
    if fm.Types.Size == 0:
        fm.NewType("tmp")
    vis = {}
    geo = {"round": extrude(fd, circle_loop(0, 0, 0.25, 0.0), 0.0, 0.15),
           "box_s": extrude(fd, rect_loop(-0.25, -0.15, 0.25, 0.15, 0.0), 0.0, 0.4),
           "box_m": extrude(fd, rect_loop(-0.6, -0.15, 0.6, 0.15, 0.0), 0.0, 0.8),
           "box_l": extrude(fd, rect_loop(-1.25, -0.25, 1.25, 0.25, 0.0), 0.0, 3.0)}
    for k, el in geo.items():
        p = fm.AddParameter("Show " + k, GroupTypeId.Visibility, SpecTypeId.Boolean.YesNo, False)
        fm.AssociateElementParameterToFamilyParameter(el.get_Parameter(BuiltInParameter.IS_VISIBLE_PARAM), p)
        vis[k] = p
    pnote = fm.AddParameter(SDEF["SNW_DeviceNote"], GroupTypeId.IdentityData, True)
    t.Commit()
    t = tx(fd, "fa types")
    tm = fm.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK)
    ds = fm.get_Parameter(BuiltInParameter.ALL_MODEL_DESCRIPTION)
    # each type fails soft: one that refuses its values is logged (RESULT fa_type_errors) and the family is still built
    # with the others; b3_place.py logs the devices whose type is missing
    fa_err = []
    for tag, desc, shape in FA_TYPES:
        try:
            fm.NewType(tag)
            for k, p in vis.items():
                fm.Set(p, 1 if k == shape else 0)
            if tm is not None:
                fm.Set(tm, tag)
            if ds is not None:
                fm.Set(ds, desc)
        except Exception as ex:
            fa_err.append("%s: %s" % (tag, str(ex)[:160]))
    RESULT["fa_types"] = [ft.Name for ft in fm.Types]
    RESULT["fa_type_errors"] = fa_err
    if fa_err:
        LOG("fire alarm types:", fa_err)
    for ft in list(fm.Types):
        if ft.Name == "tmp" or ft.Name.startswith("Family"):
            fm.CurrentType = ft
            fm.DeleteCurrentType()
    t.Commit()
    finish(fd, "SNW Fire Alarm Device")

# ------------------------------------------------------------------------------------------------ SNW Load Connection
LC_TYPES = [("Junction box", "J"), ("Equipment connection", "EQ"), ("Motor connection", "M"), ("EVSE", "EV"),
            ("EV-capable box", "EVC"), ("Disconnect", "DS"), ("Floor box", "FB"), ("Allowance", "AL"),
            ("Special purpose receptacle", "SP")]
# the types drawn as a receptacle symbol from the wall face (family +Y faces the room, as the wiring devices) instead
# of the box: the 30 A NEMA 14-30R dwelling dryer receptacle on a 2-pole circuit, which needs this family's voltage
# and poles
LC_RCPT = ("Special purpose receptacle",)
if want("SNW Load Connection"):
    fd = app.NewFamilyDocument(os.path.join(TPL, "Electrical Fixture.rft"))
    fm = fd.FamilyManager
    t = tx(fd, "lc")
    if fm.Types.Size == 0:
        fm.NewType("tmp")
    pLoad = fm.AddParameter("SNW Load", GroupTypeId.ElectricalLoads, SpecTypeId.ApparentPower, True)
    pVolt = fm.AddParameter("SNW Voltage", GroupTypeId.ElectricalLoads, SpecTypeId.ElectricalPotential, True)
    pPol = fm.AddParameter("SNW Poles", GroupTypeId.ElectricalLoads, SpecTypeId.Int.NumberOfPoles, True)
    pLC = None
    try:
        pLC = fm.AddParameter("SNW Load Class", GroupTypeId.ElectricalLoads, SpecTypeId.Reference.LoadClassification,
                              True)
        # the associated connector parameter may never be empty: give it a default classification first
        lc0 = load_class(fd, "Power") or load_class(fd, "Other")
        if lc0 is None:
            _lcs = list(FilteredElementCollector(fd).OfClass(ElectricalLoadClassification))
            lc0 = _lcs[0].Id if _lcs else ElectricalLoadClassification.Create(fd, "Power").Id
        fm.Set(pLC, lc0)
    except Exception as e:
        LOG("load classification parameter not created:", e)
    pnote = fm.AddParameter(SDEF["SNW_DeviceNote"], GroupTypeId.IdentityData, True)
    fm.Set(pVolt, volts(120))
    fm.Set(pPol, 1)
    fm.Set(pLoad, va(180))
    ext = extrude(fd, rect_loop(-0.25, -0.25, 0.25, 0.25, 0.0), 0.0, 0.33)
    fd.Regenerate()
    add_connector(fd, ext, 1, 120, load_param=pLoad, volt_param=pVolt, poles_param=pPol, lc_param=pLC)
    # special-purpose receptacle symbol (E-001 legend): a circle on a stem from the wall face, a triangle in it; shown
    # by type, with the box hidden (the connector stays on the hidden box, as on the round luminaires). Its 3D body is
    # a small block on the wall face, as on the SNW Wiring Device types, shown by the same parameter and hidden in plan
    # views, so 3D views, the exports and the COORD-01 clash check (b6_coord.py) still see the receptacle. If any part
    # fails, the family keeps its box on every type.
    pBox = pRcp = None
    rcpt_ok = False
    rcpt_els = []
    try:
        from Autodesk.Revit.DB import FamilyElementVisibility, FamilyElementVisibilityType
        pRcp = fm.AddParameter("Show Receptacle", GroupTypeId.Visibility, SpecTypeId.Boolean.YesNo, False)
        sk = SketchPlane.Create(fd, Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ.Zero))
        c0 = XYZ(0, 0.6, 0)
        for c in [Arc.Create(c0, 0.4, 0.0, math.pi, XYZ.BasisX, XYZ.BasisY),
                  Arc.Create(c0, 0.4, math.pi, 2 * math.pi, XYZ.BasisX, XYZ.BasisY),
                  Line.CreateBound(XYZ(0, 0, 0), XYZ(0, 0.2, 0)),
                  Line.CreateBound(XYZ(-0.3, 0.42, 0), XYZ(0.3, 0.42, 0)),
                  Line.CreateBound(XYZ(0.3, 0.42, 0), XYZ(0, 0.92, 0)),
                  Line.CreateBound(XYZ(0, 0.92, 0), XYZ(-0.3, 0.42, 0))]:
            sc = fd.FamilyCreate.NewSymbolicCurve(c, sk)
            rcpt_els.append(sc)
            fm.AssociateElementParameterToFamilyParameter(sc.get_Parameter(BuiltInParameter.IS_VISIBLE_PARAM), pRcp)
        rb = extrude(fd, rect_loop(-0.15, 0.0, 0.15, 0.1, 0.0), 0.0, 0.33)
        rcpt_els.append(rb)
        fd.Regenerate()
        rv = FamilyElementVisibility(FamilyElementVisibilityType.Model)
        rv.IsShownInTopBottom = False
        rb.SetVisibility(rv)
        fm.AssociateElementParameterToFamilyParameter(rb.get_Parameter(BuiltInParameter.IS_VISIBLE_PARAM), pRcp)
        pBox = fm.AddParameter("Show Box", GroupTypeId.Visibility, SpecTypeId.Boolean.YesNo, False)
        fm.AssociateElementParameterToFamilyParameter(ext.get_Parameter(BuiltInParameter.IS_VISIBLE_PARAM), pBox)
        rcpt_ok = True
    except Exception as e:
        LOG("special-purpose receptacle symbol not made, every type shows the box:", e)
        RESULT["lc_receptacle_error"] = str(e)[:200]
        for el_ in rcpt_els:
            try:
                fd.Delete(el_.Id)
            except Exception:
                pass
    t.Commit()
    t = tx(fd, "lc types")
    tm = fm.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK)
    for name, mark in LC_TYPES:
        fm.NewType(name)
        if tm is not None:
            fm.Set(tm, mark)
        rc = 1 if rcpt_ok and name in LC_RCPT else 0
        for p_, v_ in ((pRcp, rc), (pBox, 1 - rc)):
            if p_ is not None:
                fm.Set(p_, v_)
    for ft in list(fm.Types):
        if ft.Name == "tmp" or ft.Name.startswith("Family"):
            fm.CurrentType = ft
            fm.DeleteCurrentType()
    t.Commit()
    finish(fd, "SNW Load Connection")

# ------------------------------------------------------------------------------------------------ wiring devices
def sym(fd, sk, curves, vis_param=None):
    out = []
    for c in curves:
        sc = fd.FamilyCreate.NewSymbolicCurve(c, sk)
        if vis_param is not None:
            fd.FamilyManager.AssociateElementParameterToFamilyParameter(
                sc.get_Parameter(BuiltInParameter.IS_VISIBLE_PARAM), vis_param)
        out.append(sc)
    return out


def seg(x0, y0, x1, y1):
    return Line.CreateBound(XYZ(x0, y0, 0), XYZ(x1, y1, 0))


def circ(cx, cy, r):
    c = XYZ(cx, cy, 0)
    return [Arc.Create(c, r, 0.0, math.pi, XYZ.BasisX, XYZ.BasisY),
            Arc.Create(c, r, math.pi, 2 * math.pi, XYZ.BasisX, XYZ.BasisY)]


def box(x0, y0, x1, y1):
    return [seg(x0, y0, x1, y0), seg(x1, y0, x1, y1), seg(x1, y1, x0, y1), seg(x0, y1, x0, y0)]


def letter_s(cx, cy, r):
    # two arcs: upper bowl open to the right, lower bowl open to the left
    return [Arc.Create(XYZ(cx, cy + r, 0), r, 0.0, 1.5 * math.pi, XYZ.BasisX, XYZ.BasisY),
            Arc.Create(XYZ(cx, cy - r, 0), r, math.pi, 2.5 * math.pi, XYZ.BasisX, XYZ.BasisY)]


def hide_in_plan(el):
    from Autodesk.Revit.DB import FamilyElementVisibility, FamilyElementVisibilityType
    v = FamilyElementVisibility(FamilyElementVisibilityType.Model)
    v.IsShownInTopBottom = False
    el.SetVisibility(v)


# plan symbols are symbolic lines (always drawn in plan at true size for 1/8" and 1/4" plans); family +Y faces the room
WD_TYPES = [("Duplex", "DUP", 180), ("GFCI", "GFCI", 180), ("Controlled", "CR", 180), ("Floor box", "FB", 360)]
if want("SNW Wiring Device"):
    fd = app.NewFamilyDocument(os.path.join(TPL, "Electrical Fixture.rft"))
    fm = fd.FamilyManager
    v = plan_view(fd)
    t = tx(fd, "wd")
    if fm.Types.Size == 0:
        fm.NewType("tmp")
    pLoad = fm.AddParameter("SNW Load", GroupTypeId.ElectricalLoads, SpecTypeId.ApparentPower, True)
    pnote = fm.AddParameter(SDEF["SNW_DeviceNote"], GroupTypeId.IdentityData, True)
    vis = {k: fm.AddParameter("Show " + k, GroupTypeId.Visibility, SpecTypeId.Boolean.YesNo, False)
           for k in ("wall", "gfci", "ctrl", "floor")}
    fm.Set(pLoad, va(180))
    ext = extrude(fd, rect_loop(-0.15, 0.0, 0.15, 0.1, 0.0), 0.0, 0.33)
    fd.Regenerate()
    hide_in_plan(ext)
    add_connector(fd, ext, 1, 120, load_param=pLoad, lc_name="Power")
    sk = SketchPlane.Create(fd, Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ.Zero))
    sym(fd, sk, circ(0, 0.6, 0.4) + [seg(-0.15, 0.1, -0.15, 1.1), seg(0.15, 0.1, 0.15, 1.1), seg(0, 0, 0, 0.2)],
        vis["wall"])
    sym(fd, sk, box(-0.2, 1.1, 0.2, 1.4) + [seg(-0.2, 1.4, 0.2, 1.1)], vis["gfci"])        # GFCI: boxed slash
    sym(fd, sk, [seg(-0.5, 0.6, -0.4, 0.6), seg(0.4, 0.6, 0.5, 0.6), seg(-0.4, 0.2, 0.4, 1.0)], vis["ctrl"])
    sym(fd, sk, box(-0.6, -0.6, 0.6, 0.6) + circ(0, 0, 0.4) + [seg(-0.15, -0.5, -0.15, 0.5),
                                                                seg(0.15, -0.5, 0.15, 0.5)], vis["floor"])
    t.Commit()
    t = tx(fd, "wd types")
    tm = fm.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK)
    for name, mark, load in WD_TYPES:
        fm.NewType(name)
        fm.Set(vis["wall"], 0 if name == "Floor box" else 1)
        fm.Set(vis["gfci"], 1 if name == "GFCI" else 0)
        fm.Set(vis["ctrl"], 1 if name == "Controlled" else 0)
        fm.Set(vis["floor"], 1 if name == "Floor box" else 0)
        fm.Set(pLoad, va(load))
        if tm is not None:
            fm.Set(tm, mark)
    for ft in list(fm.Types):
        if ft.Name == "tmp" or ft.Name.startswith("Family"):
            fm.CurrentType = ft
            fm.DeleteCurrentType()
    t.Commit()
    finish(fd, "SNW Wiring Device")

# Photosensor: ceiling sensor of a daylight-responsive channel (calcs/daylight.py, NYCECC C405.2.4), placed by
# calcs/place.py in the sidelit zone it serves
LC_CTRL = [("Switch", "S"), ("Dimmer", "SD"), ("LV station", "LV"), ("Occupancy sensor", "OS"), ("Photosensor", "PS")]
SENSORS = ("Occupancy sensor", "Photosensor")      # ceiling sensors: no switch S
if want("SNW Lighting Control"):
    from Autodesk.Revit.DB import Category, BuiltInCategory
    fd = app.NewFamilyDocument(os.path.join(TPL, "Electrical Fixture.rft"))
    fm = fd.FamilyManager
    t = tx(fd, "lcd")
    fd.OwnerFamily.FamilyCategory = Category.GetCategory(fd, BuiltInCategory.OST_LightingDevices)
    if fm.Types.Size == 0:
        fm.NewType("tmp")
    pnote = fm.AddParameter(SDEF["SNW_DeviceNote"], GroupTypeId.IdentityData, True)
    vis = {k: fm.AddParameter("Show " + k, GroupTypeId.Visibility, SpecTypeId.Boolean.YesNo, False)
           for k in ("s", "dim", "lv", "os", "ps")}
    ext = extrude(fd, rect_loop(-0.15, 0.0, 0.15, 0.1, 0.0), 0.0, 0.33)
    fd.Regenerate()
    hide_in_plan(ext)
    sk = SketchPlane.Create(fd, Plane.CreateByNormalAndOrigin(XYZ.BasisZ, XYZ.Zero))
    sym(fd, sk, letter_s(0, 0.6, 0.2) + [seg(0, 0, 0, 0.2)], vis["s"])
    sym(fd, sk, [seg(-0.3, 0.05, 0.3, 0.05), seg(0.3, 0.05, 0.3, 1.2)], vis["dim"])        # dimmer: underline + bar
    sym(fd, sk, box(-0.4, 0.05, 0.4, 1.15), vis["lv"])                                     # LV station: boxed S
    sym(fd, sk, circ(0, 0, 0.5) + circ(0, 0, 0.2) + [seg(-0.5, 0, -0.2, 0), seg(0.2, 0, 0.5, 0)], vis["os"])
    # photosensor: circle with a letter P (stem and bowl), 0.9 ft across like the occupancy sensor (annotate.py CONTROL)
    sym(fd, sk, circ(0, 0, 0.45) + [seg(-0.08, -0.22, -0.08, 0.22),
                                    Arc.Create(XYZ(-0.08, 0.1, 0), 0.12, 1.5 * math.pi, 2.5 * math.pi, XYZ.BasisX,
                                               XYZ.BasisY)], vis["ps"])
    t.Commit()
    t = tx(fd, "lcd types")
    tm = fm.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK)
    for name, mark in LC_CTRL:
        fm.NewType(name)
        fm.Set(vis["s"], 0 if name in SENSORS else 1)
        fm.Set(vis["dim"], 1 if name == "Dimmer" else 0)
        fm.Set(vis["lv"], 1 if name == "LV station" else 0)
        fm.Set(vis["os"], 1 if name == "Occupancy sensor" else 0)
        fm.Set(vis["ps"], 1 if name == "Photosensor" else 0)
        if tm is not None:
            fm.Set(tm, mark)
    for ft in list(fm.Types):
        if ft.Name == "tmp" or ft.Name.startswith("Family"):
            fm.CurrentType = ft
            fm.DeleteCurrentType()
    t.Commit()
    finish(fd, "SNW Lighting Control")

# ------------------------------------------------------------------------------------------------ SNW equipment
from Autodesk.Revit.DB.Electrical import ElectricalSystemType as EST  # noqa: E402
from Autodesk.Revit.DB import PartType  # noqa: E402
EQUIP = [  # name, part type, W, D, H, z0, poles, mark
    ("SNW Panelboard 3PH", "PanelBoard", 1.67, 0.5, 5.0, 1.5, 3, "PNL"),
    ("SNW Panelboard 1PH", "PanelBoard", 1.25, 0.33, 3.5, 3.0, 2, "PNL"),
    ("SNW Switchboard MSB", "SwitchBoard", 12.0, 3.0, 7.5, 0.0, 3, "MSB"),
    ("SNW Meter Center MC-R", "SwitchBoard", 8.0, 1.0, 7.0, 0.0, 3, "MC"),
    ("SNW Meter Center MC-C", "SwitchBoard", 4.0, 1.0, 7.0, 0.0, 3, "MC"),
    ("SNW Distribution Switchboard HDP", "SwitchBoard", 6.0, 2.0, 7.5, 0.0, 3, "HDP"),
    ("SNW Central Lighting Inverter", "PanelBoard", 3.0, 2.0, 6.0, 0.0, 3, "ELI"),
]
for name, part, W, D, H, z0, poles, mark in EQUIP:
    if not want(name):
        continue
    fd = app.NewFamilyDocument(os.path.join(TPL, "Electrical Equipment.rft"))
    fm = fd.FamilyManager
    t = tx(fd, name)
    if fm.Types.Size == 0:
        fm.NewType("Standard")
    try:
        fd.OwnerFamily.get_Parameter(BuiltInParameter.FAMILY_CONTENT_PART_TYPE).Set(int(getattr(PartType, part)))
    except Exception as e:
        LOG("part type", name, e)
    ext = extrude(fd, rect_loop(-W / 2, 0.0, W / 2, D, z0), z0, H)
    fd.Regenerate()
    add_connector(fd, ext, poles, 208)
    t.Commit()
    t = tx(fd, "type mark")
    tm = fm.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK)
    if tm is not None:
        fm.Set(tm, mark)
    t.Commit()
    finish(fd, name)

RESULT["shared_param_file"] = SP
