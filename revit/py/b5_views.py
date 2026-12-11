# Build step 5b: text types, view filters, plan views (crop, range, linked architecture by linked view, category
# visibility, tags, linked room tags), working-space zones on E-401, drafting views (legend, one-line, feeder
# schedule, risers, details) and the SNW view templates.  Reads data/sheetset.json and data/placed.json.
import clr
clr.AddReference("RevitAPI")
import os
import json
import math
import sys
import System
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, ElementId, XYZ, UV, Line, Arc, CurveLoop,
                               BuiltInCategory, BuiltInParameter, ViewFamilyType, ViewFamily, ViewPlan, ViewDrafting,
                               View, ViewDetailLevel, ViewDiscipline, PlanViewPlane, Level, TextNote, TextNoteType,
                               TextNoteOptions, HorizontalTextAlignment, RevitLinkInstance, OverrideGraphicSettings,
                               ParameterFilterElement, ParameterFilterRuleFactory, ElementParameterFilter,
                               ParameterFilterUtilities, SharedParameterElement, FillPatternElement, FillPatternTarget,
                               Color, FilledRegion, FilledRegionType, GraphicsStyleType, IndependentTag, TagOrientation,
                               Reference, FamilySymbol, FamilyInstance, LinkElementId, SpatialElement,
                               IFailuresPreprocessor, FailureProcessingResult, FailureSeverity)

PUB = r"C:\Users\Public\RVT"
DATA = os.path.join(PUB, "data")
S = json.load(open(os.path.join(DATA, "sheetset.json")))
P = json.load(open(os.path.join(DATA, "place.json")))
PL = json.load(open(os.path.join(DATA, "placed.json")))
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
ONLY = ARGS.get("only")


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


def cid(bic):
    return ElementId(bic)


LOG_ERR = []


def attempt(label, fn, *a):
    try:
        return fn(*a)
    except Exception as ex:
        LOG_ERR.append("%s: %s" % (label, str(ex)[:180]))
        return None


# ------------------------------------------------------------------------------------------------ cleanup
t = tx("delete old SNW views")
old = [v.Id for v in FilteredElementCollector(d).OfClass(View)
       if not v.IsTemplate and v.ViewType.ToString() not in ("DrawingSheet",) and (v.Name.startswith("E-") or v.Name.startswith("SNW"))]
tpls = [v.Id for v in FilteredElementCollector(d).OfClass(View) if v.IsTemplate and v.Name.startswith("SNW")]
for i in old + tpls:
    try:
        d.Delete(i)
    except Exception:
        pass
t.Commit()

# ------------------------------------------------------------------------------------------------ text types
SIZES = {"1/16": 1 / 16.0, "3/32": 3 / 32.0, "1/8": 1 / 8.0, "3/16": 3 / 16.0, "1/4": 1 / 4.0}
TT = {}
t = tx("text types")
base = FilteredElementCollector(d).OfClass(TextNoteType).FirstElement()
existing = {x.Name: x for x in FilteredElementCollector(d).OfClass(TextNoteType)}
for k, inch in SIZES.items():
    nm = 'SNW %s" Arial' % k
    tt = existing.get(nm) or base.Duplicate(nm)
    tt.get_Parameter(BuiltInParameter.TEXT_SIZE).Set(inch / 12.0)
    tt.get_Parameter(BuiltInParameter.TEXT_FONT).Set("Arial")
    tt.get_Parameter(BuiltInParameter.TEXT_BACKGROUND).Set(1)
    TT[k] = tt.Id
t.Commit()

# line styles
LS = {}
lines_cat = d.Settings.Categories.get_Item(BuiltInCategory.OST_Lines)
for sc in lines_cat.SubCategories:
    LS[sc.Name] = sc.GetGraphicsStyle(GraphicsStyleType.Projection)
STYLE = {"thin": LS.get("<Thin Lines>"), "med": LS.get("<Medium Lines>"), "thick": LS.get("<Wide Lines>"),
         "dash": LS.get("<Hidden>") or LS.get("<Hidden Lines>")}
RESULT["line_styles"] = sorted(LS.keys())[:30]


def text(view, x, y, s, size="3/32", align="L", width=None):
    o = TextNoteOptions(TT[size])
    o.HorizontalAlignment = {"L": HorizontalTextAlignment.Left, "C": HorizontalTextAlignment.Center,
                             "R": HorizontalTextAlignment.Right}[align]
    s = s.replace("\n", "\r")
    if width:
        return TextNote.Create(d, view.Id, XYZ(x, y, 0), float(width), s, o)
    return TextNote.Create(d, view.Id, XYZ(x, y, 0), s, o)


def dline(view, x0, y0, x1, y1, w="thin"):
    if abs(x1 - x0) < 1e-4 and abs(y1 - y0) < 1e-4:
        return None
    c = d.Create.NewDetailCurve(view, Line.CreateBound(XYZ(x0, y0, 0), XYZ(x1, y1, 0)))
    if STYLE.get(w) is not None:
        c.LineStyle = STYLE[w]
    return c


def darc(view, x, y, r, a0, a1, w="thin"):
    if a1 - a0 >= 2 * math.pi - 1e-6:
        darc(view, x, y, r, a0, a0 + math.pi, w)
        darc(view, x, y, r, a0 + math.pi, a1, w)
        return
    c = d.Create.NewDetailCurve(view, Arc.Create(XYZ(x, y, 0), r, a0, a1, XYZ.BasisX, XYZ.BasisY))
    if STYLE.get(w) is not None:
        c.LineStyle = STYLE[w]


def ann_spans_y(view, x, pad=0.15):
    """y spans (model ft) where a vertical line at x would cross a tag, room tag or text note already in the view."""
    d.Regenerate()
    out = []
    for col in (FilteredElementCollector(d, view.Id).OfClass(IndependentTag),
                FilteredElementCollector(d, view.Id).OfClass(TextNote),
                FilteredElementCollector(d, view.Id).OfCategory(BuiltInCategory.OST_RoomTags)
                .WhereElementIsNotElementType()):
        for el in col:
            bb = el.get_BoundingBox(view)
            if bb is not None and bb.Min.X - pad < x < bb.Max.X + pad:
                out.append((bb.Min.Y - pad, bb.Max.Y + pad))
    return out


def draw_track(view, tr):
    """A display track run (sheetset.json 'tracks'): the run line through its type E heads, broken where it would
    cross a tag or text, and its current limiter: a square at the end of the run with the rating below."""
    xa, ya, xb, yb = tr["run"]
    segs = [(ya, yb)]
    if abs(xb - xa) < 1e-6:
        try:
            for g0, g1 in ann_spans_y(view, xa):
                segs = [p for a, b in segs for p in ((a, min(b, g0)), (max(a, g1), b)) if p[1] - p[0] > 0.3]
        except Exception as ex:
            LOG_ERR.append("track gaps %s: %s" % (tr["room"], str(ex)[:120]))
            segs = [(ya, yb)]
        for a, b in segs:
            dline(view, xa, a, xa, b, "med")
    else:
        dline(view, xa, ya, xb, yb, "med")
    pts = tr["box"] + [tr["box"][0]]
    for p, q in zip(pts[:-1], pts[1:]):
        dline(view, p[0], p[1], q[0], q[1], "med")
    lx, ly, s = tr["label"]
    text(view, lx, ly, s, "3/32", "C")
    return len(segs)


# ------------------------------------------------------------------------------------------------ filters
t = tx("filters")
for f in list(FilteredElementCollector(d).OfClass(ParameterFilterElement)):
    if f.Name.startswith("SNW"):
        d.Delete(f.Id)
t.Commit()
t = tx("filters create")
solid = FillPatternElement.GetFillPatternElementByName(d, FillPatternTarget.Drafting, "<Solid fill>")
FILTERS = {}
# emergency luminaires carry SNW_Emergency = Yes (family shared parameter); mirror it into Comments for the filter
nem = 0
for e in P["elements"]:
    if e["cat"] != "luminaire" or e["key"] not in PL:
        continue
    fi = d.GetElement(ElementId(System.Int64(PL[e["key"]])))
    em = int(e["params"].get("SNW_Emergency", 0))
    pe = fi.LookupParameter("SNW_Emergency")
    if pe is not None and not pe.IsReadOnly:
        pe.Set(em)
    fi.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set("EMERGENCY" if em else "")
    nem += em
RESULT["emergency_luminaires"] = nem


def eq_rule(text_):
    try:
        return ParameterFilterRuleFactory.CreateEqualsRule(ElementId(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS), text_)
    except Exception:
        return ParameterFilterRuleFactory.CreateEqualsRule(ElementId(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS), text_,
                                                           False)


FILTERS["em"] = ParameterFilterElement.Create(d, "SNW - Emergency luminaires",
                                              List[ElementId]([cid(BuiltInCategory.OST_LightingFixtures)]),
                                              ElementParameterFilter(eq_rule("EMERGENCY")))
r2 = eq_rule("SCHEDULE LOAD")
FILTERS["sched"] = ParameterFilterElement.Create(d, "SNW - Schedule-only loads",
                                                 List[ElementId]([cid(BuiltInCategory.OST_ElectricalFixtures)]),
                                                 ElementParameterFilter(r2))
ECATS = List[ElementId]([cid(c) for c in (BuiltInCategory.OST_LightingFixtures, BuiltInCategory.OST_LightingDevices,
                                         BuiltInCategory.OST_ElectricalFixtures, BuiltInCategory.OST_ElectricalEquipment,
                                         BuiltInCategory.OST_FireAlarmDevices)])
common = set(x.Value for x in ParameterFilterUtilities.GetFilterableParametersInCommon(d, ECATS))
LVL_PARAM = None
for bip in (BuiltInParameter.SCHEDULE_LEVEL_PARAM, BuiltInParameter.FAMILY_LEVEL_PARAM,
            BuiltInParameter.INSTANCE_REFERENCE_LEVEL_PARAM):
    if ElementId(bip).Value in common:
        LVL_PARAM = ElementId(bip)
        break
RESULT["level_filter_param"] = str(LVL_PARAM.Value) if LVL_PARAM else None
LEVELS = {l.Name: l for l in FilteredElementCollector(d).OfClass(Level)}


def lvls(spec):
    """Levels whose elements a plan view shows: its own level and the spec's 'also' levels (E-102.4: M1 and L2)."""
    return tuple([spec["level"]] + list(spec.get("also", [])))


def multi_level_filter(ks):
    """Filter for the elements on none of the levels ks: one not-equals rule per level, all of which must hold."""
    from Autodesk.Revit.DB import FilterRule, ElementFilter, LogicalAndFilter
    rules = [ParameterFilterRuleFactory.CreateNotEqualsRule(LVL_PARAM, LEVELS[nm].Id) for nm in ks]
    try:
        ef = ElementParameterFilter(List[FilterRule](rules))
    except Exception as ex:
        LOG_ERR.append("level rules %s: %s" % (" or ".join(ks), str(ex)[:120]))
        ef = LogicalAndFilter(List[ElementFilter]([ElementParameterFilter(r) for r in rules]))
    return ParameterFilterElement.Create(d, "SNW - not on " + " or ".join(ks), ECATS, ef)


LVL_FILTER = {}
if LVL_PARAM is not None:
    for ks in set(lvls(v) for v in S["views"]):
        if len(ks) > 1:
            f_ = attempt("level filter " + " or ".join(ks), multi_level_filter, ks)
            if f_ is not None:
                LVL_FILTER[ks] = f_
            continue
        rule = ParameterFilterRuleFactory.CreateNotEqualsRule(LVL_PARAM, LEVELS[ks[0]].Id)
        LVL_FILTER[ks] = ParameterFilterElement.Create(d, "SNW - not on " + ks[0], ECATS, ElementParameterFilter(rule))
t.Commit()

# ------------------------------------------------------------------------------------------------ links
LINKS = list(FilteredElementCollector(d).OfClass(RevitLinkInstance))
ARCH = [x for x in LINKS if "Architectural" in x.Name][0]
ADOC = ARCH.GetLinkDocument()
OTHER = List[ElementId]([x.Id for x in LINKS if x.Id != ARCH.Id])
AVIEWS = {}
for v in FilteredElementCollector(ADOC).OfClass(ViewPlan):
    if v.IsTemplate or v.ViewType.ToString() != "FloorPlan" or v.GenLevel is None:
        continue
    AVIEWS.setdefault(v.GenLevel.Name, []).append(v)
ROOMS_BY_LEVEL = {}
for r in FilteredElementCollector(ADOC).OfCategory(BuiltInCategory.OST_Rooms):
    if r.Location is not None and r.Level is not None and r.Area > 0:
        ROOMS_BY_LEVEL.setdefault(r.Level.Name, []).append(r)


def pick_link_view(level):
    for v in AVIEWS.get(level, []):
        if v.Name == "SNW-E Underlay - " + level:       # clean background view made by b5_underlay.py
            return v
    c = AVIEWS.get(level, [])
    c.sort(key=lambda v: (v.Name.strip() != level, "Life" in v.Name or "Area" in v.Name or "Fire" in v.Name,
                          len(v.Name)))
    return c[0] if c else None


# ------------------------------------------------------------------------------------------------ tag types
SYM = {}
for s in FilteredElementCollector(d).OfClass(FamilySymbol):
    SYM.setdefault(s.Family.Name, {})[s.Name] = s


def tag_type(fam, typ=None):
    t_ = SYM.get(fam)
    if not t_:
        return None
    return (t_.get(typ) or list(t_.values())[0]).Id


TAG = {"ltg": tag_type("Lighting Fixture Tag", "Standard"),
       "pnl": tag_type("Electrical Equipment Panel Tag") or tag_type("Electrical Equipment Tag"),
       "dev": tag_type("Electrical Device Panel-Circuit Tag") or tag_type("Electrical Device Circuit Tag"),
       "fa": tag_type("Fire Alarm Device Tag")}
RESULT["tag_types"] = {k: (v.Value if v else None) for k, v in TAG.items()}
VFT = {}
for x in FilteredElementCollector(d).OfClass(ViewFamilyType):
    VFT.setdefault(x.ViewFamily, x)

# elements by key for tagging
EL = {}
for e in P["elements"]:
    if e["key"] in PL:
        EL[e["key"]] = e

HIDE = {"ltg": (BuiltInCategory.OST_ElectricalFixtures, BuiltInCategory.OST_FireAlarmDevices),
        "pwr": (BuiltInCategory.OST_LightingFixtures, BuiltInCategory.OST_LightingDevices,
                BuiltInCategory.OST_FireAlarmDevices),
        "fa": (BuiltInCategory.OST_LightingFixtures, BuiltInCategory.OST_LightingDevices,
               BuiltInCategory.OST_ElectricalFixtures),
        "room": (BuiltInCategory.OST_FireAlarmDevices,)}
# the linked sample's reference planes and scope boxes follow the host view's categories, not the linked view
for k_ in HIDE:
    HIDE[k_] = HIDE[k_] + (BuiltInCategory.OST_CLines, BuiltInCategory.OST_VolumeOfInterest)

made = {}
for spec in S["views"]:
    key = spec["name"].split()[0]
    if ONLY and key not in ONLY:
        continue
    lv = LEVELS[spec["level"]]
    t = tx("view " + key)
    v = ViewPlan.Create(d, VFT[ViewFamily.FloorPlan].Id, lv.Id)
    v.ViewTemplateId = ElementId.InvalidElementId
    v.Name = spec["name"]
    v.Scale = int(spec["scale"])
    v.DetailLevel = ViewDetailLevel.Medium
    attempt("discipline", setattr, v, "Discipline", ViewDiscipline.Electrical)
    p = v.get_Parameter(BuiltInParameter.VIEW_DESCRIPTION)
    if p is not None:
        p.Set(spec["title"])
    x0, y0, x1, y1 = spec["crop"]
    v.CropBoxActive = True
    bb = v.CropBox
    bb.Min = XYZ(x0, y0, bb.Min.Z)
    bb.Max = XYZ(x1, y1, bb.Max.Z)
    v.CropBox = bb
    v.CropBoxVisible = False
    pa = v.get_Parameter(BuiltInParameter.VIEWER_ANNOTATION_CROP_ACTIVE)
    if pa is not None and not pa.IsReadOnly:
        pa.Set(1)
    try:
        top_, cut_ = spec.get("range", (30.0, 29.0))      # E-102.4: 13 / 12.5 ft, below L3 (sheetset.py)
        pvr = v.GetViewRange()
        pvr.SetLevelId(PlanViewPlane.TopClipPlane, lv.Id)
        pvr.SetOffset(PlanViewPlane.TopClipPlane, top_)
        pvr.SetOffset(PlanViewPlane.CutPlane, cut_)
        pvr.SetLevelId(PlanViewPlane.BottomClipPlane, lv.Id)
        pvr.SetOffset(PlanViewPlane.BottomClipPlane, 0.0)
        pvr.SetLevelId(PlanViewPlane.ViewDepthPlane, lv.Id)
        pvr.SetOffset(PlanViewPlane.ViewDepthPlane, 0.0)
        v.SetViewRange(pvr)
    except Exception as ex:
        LOG_ERR.append("view range %s: %s" % (key, ex))
    for bic in HIDE[spec["kind"]]:
        attempt("hide cat", v.SetCategoryHidden, cid(bic), True)
    if OTHER.Count:
        attempt("hide links", v.HideElements, OTHER)
    lvw = pick_link_view(spec["level"])
    if lvw is None or lvw.Name != "SNW-E Underlay - " + spec["level"]:
        # no clean background view for this level (E-102.4 needs the M1 one): the sample's own plan, with its tags
        # and dimensions, is used instead. Step 5a must run again first (RVT-01).
        LOG_ERR.append("link view %s: no SNW-E Underlay - %s in the link, run b5_underlay.py first; using %s"
                       % (key, spec["level"], lvw.Name if lvw is not None else "none"))
    if lvw is not None:
        try:
            from Autodesk.Revit.DB import RevitLinkGraphicsSettings, LinkVisibility
            gs = RevitLinkGraphicsSettings()
            gs.LinkVisibilityType = LinkVisibility.ByLinkView
            gs.LinkedViewId = lvw.Id
            v.SetLinkOverrides(ARCH.Id, gs)
        except Exception as ex:
            LOG_ERR.append("link view %s: %s" % (key, str(ex)[:160]))
    og = OverrideGraphicSettings()
    og.SetHalftone(True)
    attempt("halftone link", v.SetElementOverrides, ARCH.Id, og)
    if "em" in FILTERS and spec["kind"] in ("ltg", "room"):
        v.AddFilter(FILTERS["em"].Id)
        o = OverrideGraphicSettings()
        o.SetSurfaceForegroundPatternId(solid.Id)
        o.SetSurfaceForegroundPatternColor(Color(96, 96, 96))
        v.SetFilterOverrides(FILTERS["em"].Id, o)
    v.AddFilter(FILTERS["sched"].Id)
    v.SetFilterVisibility(FILTERS["sched"].Id, False)
    shown = lvls(spec)
    if shown in LVL_FILTER:
        v.AddFilter(LVL_FILTER[shown].Id)
        v.SetFilterVisibility(LVL_FILTER[shown].Id, False)
    t.Commit()

    # tags and room names
    t = tx("tags " + key)
    k = spec["scale"] / 96.0
    ntag = 0

    def inside(e):
        return x0 + 1 < e["x"] < x1 - 1 and y0 + 1 < e["y"] < y1 - 1 and e["level"] in shown

    for kk, e in EL.items():
        if not inside(e):
            continue
        what = None
        off = (0.0, 1.4 * k)
        if e["cat"] == "panel":
            what = "pnl"
            off = (0.0, -2.2 * k)
        elif e["cat"] == "luminaire" and spec["kind"] in ("ltg", "room"):
            what = "ltg"
        elif e["cat"] in ("device", "load") and spec["kind"] in ("pwr", "room") and \
                e["params"].get("Comments") != "SCHEDULE LOAD":
            what = "dev"
            r = e["rot"]
            off = (-math.sin(r) * 2.2 * k, math.cos(r) * 2.2 * k)
        elif e["cat"] == "fa" and spec["kind"] == "fa":
            # the template's fire alarm tag reads a parameter these families do not carry: label with the type
            text(v, e["x"], e["y"] + 1.4 * k, e["type"], "3/32", "C")
            ntag += 1
            continue
        if what is None or TAG[what] is None:
            continue
        inst = d.GetElement(ElementId(System.Int64(PL[kk])))
        try:
            IndependentTag.Create(d, TAG[what], v.Id, Reference(inst), False, TagOrientation.Horizontal,
                                  XYZ(e["x"] + off[0], e["y"] + off[1], 0))
            ntag += 1
        except Exception as ex:
            if len(LOG_ERR) < 40:
                LOG_ERR.append("tag %s %s: %s" % (key, kk, str(ex)[:120]))
    nroom = 0
    for r in [r_ for nm_ in shown for r_ in ROOMS_BY_LEVEL.get(nm_, [])]:
        pt = r.Location.Point
        if not (x0 < pt.X < x1 and y0 < pt.Y < y1):
            continue
        try:
            d.Create.NewRoomTag(LinkElementId(ARCH.Id, r.Id), UV(pt.X, pt.Y), v.Id)
            nroom += 1
        except Exception as ex:
            if len(LOG_ERR) < 40:
                LOG_ERR.append("room tag %s: %s" % (key, str(ex)[:120]))
    # working-space zones on the enlarged electrical room
    if spec["kind"] == "room":
        for z in S["zones"]:
            pts = z["pts"] + [z["pts"][0]]
            for a, b in zip(pts[:-1], pts[1:]):
                dline(v, a[0], a[1], b[0], b[1], "dash")
            cx = sum(p_[0] for p_ in z["pts"]) / 4.0
            cy = sum(p_[1] for p_ in z["pts"]) / 4.0
            text(v, cx, cy, z["label"].replace(" WORKING SPACE ", "\nWORKING SPACE\n"), "1/16", "C")
    # display track runs and their current limiters on the lighting plans, drawn after the tags so the run lines
    # stop short of them
    ntrk = 0
    if spec["kind"] == "ltg":
        for tr in S.get("tracks", []):
            if tr["level"] in shown and x0 < tr["run"][0] < x1 and y0 < tr["run"][1] < y1:
                if attempt("track %s %s" % (key, tr["room"]), draw_track, v, tr) is not None:
                    ntrk += 1
    t.Commit()
    made[key] = dict(id=v.Id.Value, tags=ntag, rooms=nroom, link_view=(lvw.Name if lvw else None), tracks=ntrk)

# ------------------------------------------------------------------------------------------------ drafting views
def shade_type():
    """Fill type for the drafting-view fills (the legend's emergency-luminaire sample is the only one): solid gray
    (96, 96, 96), as the plan filter shades the LP-EM luminaires. Made once, then found by name."""
    for x in FilteredElementCollector(d).OfClass(FilledRegionType):
        if x.Name == "SNW Emergency Shade":
            return x
    ft = FilteredElementCollector(d).OfClass(FilledRegionType).FirstElement().Duplicate("SNW Emergency Shade")
    ft.ForegroundPatternId = solid.Id
    ft.ForegroundPatternColor = Color(96, 96, 96)
    attempt("shade background", setattr, ft, "BackgroundPatternId", ElementId.InvalidElementId)
    return ft


for spec in S["drafting"]:
    key = spec["name"].split()[0]
    if ONLY and key not in ONLY:
        continue
    t = tx("draft " + key)
    v = ViewDrafting.Create(d, VFT[ViewFamily.Drafting].Id)
    v.ViewTemplateId = ElementId.InvalidElementId
    v.Name = spec["name"]
    v.Scale = int(spec["scale"])
    p = v.get_Parameter(BuiltInParameter.VIEW_DESCRIPTION)
    if p is not None:
        p.Set(spec["title"])
    for x0_, y0_, x1_, y1_, w in spec["lines"]:
        attempt("line", dline, v, x0_, y0_, x1_, y1_, w)
    for x_, y_, r_, a0, a1, w in spec["arcs"]:
        attempt("arc", darc, v, x_, y_, r_, a0, a1, w)
    for x_, y_, s_, size, align, width in spec["texts"]:
        attempt("text", text, v, x_, y_, s_, size, align, width)
    for poly in spec["fills"]:
        try:
            frt = attempt("shade type", shade_type) or FilteredElementCollector(d).OfClass(FilledRegionType).FirstElement()
            loop = CurveLoop()
            pts = poly + [poly[0]]
            for a, b in zip(pts[:-1], pts[1:]):
                loop.Append(Line.CreateBound(XYZ(a[0], a[1], 0), XYZ(b[0], b[1], 0)))
            FilledRegion.Create(d, frt.Id, v.Id, List[CurveLoop]([loop]))
        except Exception as ex:
            LOG_ERR.append("fill: %s" % str(ex)[:120])
    t.Commit()
    made[key] = dict(id=v.Id.Value)

# ------------------------------------------------------------------------------------------------ view templates
t = tx("view templates")
for key, name in (("E-101.1", "SNW Electrical Lighting Plan"), ("E-201.1", "SNW Electrical Power Plan"),
                  ("E-301.1", "SNW Fire Alarm Plan"), ("E-401.1", "SNW Electrical Room Plan")):
    if key in made:
        try:
            src = d.GetElement(ElementId(System.Int64(made[key]["id"])))
            tpl = src.CreateViewTemplate()
            tpl.Name = name
            ctrl = [x for x in tpl.GetTemplateParameterIds()]
            keep_out = set()
            for bip in ("VIS_GRAPHICS_RVT_LINKS", "PLAN_VIEW_RANGE", "VIEW_SCALE_PULLDOWN_IMPERIAL", "VIEW_SCALE"):
                if hasattr(BuiltInParameter, bip):
                    keep_out.add(ElementId(getattr(BuiltInParameter, bip)).Value)
            tpl.SetNonControlledTemplateParameterIds(List[ElementId]([x for x in ctrl if x.Value in keep_out]))
        except Exception as ex:
            LOG_ERR.append("template %s: %s" % (name, str(ex)[:160]))
t.Commit()
d.Save()
RESULT["views"] = made
RESULT["errors"] = LOG_ERR[:60]
RESULT["n_errors"] = len(LOG_ERR)
