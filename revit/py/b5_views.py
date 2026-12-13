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


def hidden_none(v):
    """Set the view's Show Hidden Lines to None (stored as 0); raise if the parameter is missing or reads otherwise."""
    for p in v.Parameters:
        if p.Definition.Name == "Show Hidden Lines" and not p.IsReadOnly:
            p.Set(0)
            if p.AsValueString() != "None":
                raise Exception("Show Hidden Lines reads %s after setting 0" % p.AsValueString())
            return
    raise Exception("no writable Show Hidden Lines parameter")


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


def masked_type(nm, inch):
    """An opaque copy of the 3/32" type for the text notes on the plans that calcs/annotate.py places (circuit labels,
    EV marks, fire alarm labels): the halftone walls and grid lines of the linked plan are masked under them, as the
    tags' own masks do. The border offset, which the mask reaches past the text, is cut to 1/256 in (0.3 pt), less
    than the 1 1/2 pt annotate keeps between text and symbols or other text and the 1/2 pt it keeps between a leader
    and text, so no mask covers a symbol, a label or a leader. If the offset cannot be cut, the type is not used: a
    mask with the template's offset (5/64 in) would cover the symbols and tags next to the labels. The track limiter
    ratings (draw_track) keep the transparent type: their point is fixed in sheetset.py, not checked against the
    symbols, and 'CL 200 W' of Retail 105 run 1 reaches the corner of a type A troffer, which a mask would cut."""
    tt = existing.get(nm) or base.Duplicate(nm)
    tt.get_Parameter(BuiltInParameter.TEXT_SIZE).Set(inch / 12.0)
    tt.get_Parameter(BuiltInParameter.TEXT_FONT).Set("Arial")
    p = tt.LookupParameter("Leader/Border Offset")
    if p is None:
        bip = getattr(BuiltInParameter, "LEADER_OFFSET_SHEET", None)    # the same parameter, by its built-in id
        p = tt.get_Parameter(bip) if bip is not None else None
    if p is None or p.IsReadOnly:
        raise Exception("no Leader/Border Offset to set; labels keep the transparent type")
    p.Set(1 / 256.0 / 12.0)
    if p.AsDouble() > 1 / 64.0 / 12.0:
        raise Exception("Leader/Border Offset kept at %.4f in; labels keep the transparent type" % (p.AsDouble() * 12))
    tt.get_Parameter(BuiltInParameter.TEXT_BACKGROUND).Set(0)          # 0 opaque, 1 transparent
    return tt.Id


# the plan labels use "3/32m"; if the masked type cannot be made they keep the plain 3/32" type (logged)
mt_ = attempt("masked text type", masked_type, 'SNW 3/32" Arial Masked', 3 / 32.0)
TT["3/32m"] = mt_ if mt_ is not None else TT["3/32"]
RESULT["masked_text_type"] = mt_ is not None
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


def head_box(el, bb):
    """(x0, y0, x1, y1) of the text of tag el with a leader. Its bounding box takes in the leader as well, which made
    the Retail 108 track runs stop short (set-r3). The tag text is centred on TagHeadPosition, and the leader leaves it
    on one side only, so the nearer box edge on each axis gives the text's half size. None: use the whole box."""
    if not isinstance(el, IndependentTag) or not el.HasLeader:
        return None
    h = el.TagHeadPosition
    hw = min(h.X - bb.Min.X, bb.Max.X - h.X)
    hh = min(h.Y - bb.Min.Y, bb.Max.Y - h.Y)
    if hw <= 0 or hh <= 0:
        return None
    return (h.X - hw, h.Y - hh, h.X + hw, h.Y + hh)


def ann_spans_y(view, x, pad=0.15):
    """y spans (model ft) where a vertical line at x would cross a tag, room tag or text note already in the view.
    A tag with a leader counts by its text only (head_box): the run crosses leaders but not text."""
    d.Regenerate()
    out = []
    for col in (FilteredElementCollector(d, view.Id).OfClass(IndependentTag),
                FilteredElementCollector(d, view.Id).OfClass(TextNote),
                FilteredElementCollector(d, view.Id).OfCategory(BuiltInCategory.OST_RoomTags)
                .WhereElementIsNotElementType()):
        for el in col:
            bb = el.get_BoundingBox(view)
            if bb is None:
                continue
            b = (bb.Min.X, bb.Min.Y, bb.Max.X, bb.Max.Y)
            try:
                b = head_box(el, bb) or b
            except Exception:
                pass                            # the whole box, leader and all
            if b[0] - pad < x < b[2] + pad:
                out.append((b[1] - pad, b[3] + pad))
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
    text(view, lx, ly, s, "3/32", "C")         # transparent: no mask over the troffer next to 105 run 1 (masked_type)
    return len(segs)


def ann_boxes(view, pad=0.15):
    """Boxes (model ft, grown by pad) of the tags, text notes and room tags already in the view; a tag with a
    leader by its text only (head_box), as ann_spans_y."""
    d.Regenerate()
    out = []
    for col in (FilteredElementCollector(d, view.Id).OfClass(IndependentTag),
                FilteredElementCollector(d, view.Id).OfClass(TextNote),
                FilteredElementCollector(d, view.Id).OfCategory(BuiltInCategory.OST_RoomTags)
                .WhereElementIsNotElementType()):
        for el in col:
            bb = el.get_BoundingBox(view)
            if bb is None:
                continue
            b = (bb.Min.X, bb.Min.Y, bb.Max.X, bb.Max.Y)
            try:
                b = head_box(el, bb) or b
            except Exception:
                pass                            # the whole box, leader and all
            out.append((b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad))
    return out


def seg_gaps(p, q, boxes, keep=0.3):
    """The pieces of segment pq outside the boxes (Liang-Barsky), each at least keep ft long: [(x0, y0, x1, y1)]."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    pieces = [(0.0, 1.0)]
    for b in boxes:
        t0, t1, hit = 0.0, 1.0, True
        for pv, qv in ((-dx, p[0] - b[0]), (dx, b[2] - p[0]), (-dy, p[1] - b[1]), (dy, b[3] - p[1])):
            if abs(pv) < 1e-12:
                if qv < 0:
                    hit = False
                    break
            else:
                tt = qv / pv
                if pv < 0:
                    t0 = max(t0, tt)
                else:
                    t1 = min(t1, tt)
        if hit and t0 < t1:
            pieces = [r for a, c in pieces for r in ((a, min(c, t0)), (max(a, t1), c)) if r[1] - r[0] > 1e-9]
    n = math.hypot(dx, dy)
    return [(p[0] + dx * a, p[1] + dy * a, p[0] + dx * c, p[1] + dy * c) for a, c in pieces if (c - a) * n >= keep]


def draw_daylight(view, dz):
    """The sidelit daylight zones of one room on a lighting plan (sheetset.json 'daylight', calcs/daylight.py): the
    zone labels (masked 3/32" text, centred, hanging from their top centre) with a thin leader where the label sits
    beside its zones, then the zone boundaries as dashed lines, broken where they would cross a tag or text. Returns
    the number of line pieces drawn."""
    for lb in dz["labels"]:
        text(view, lb["at"][0], lb["at"][1], "\n".join(lb["text"]), "3/32m", "C")
        for x0_, y0_, x1_, y1_ in lb.get("leaders", []):
            dline(view, x0_, y0_, x1_, y1_, "thin")
    try:
        boxes = ann_boxes(view)
    except Exception as ex:
        LOG_ERR.append("daylight gaps %s: %s" % (dz["room"], str(ex)[:120]))
        boxes = []
    n = 0
    for x0_, y0_, x1_, y1_ in dz["lines"]:
        for a in seg_gaps((x0_, y0_), (x1_, y1_), boxes):
            if dline(view, a[0], a[1], a[2], a[3], "dash") is not None:
                n += 1
    return n


def draw_hood(view, hd):
    """The kitchen hood of a room on its enlarged power plan (sheetset.json 'hoods', calcs/sheetset.py hood_plans): its
    labels and dashed outline as draw_daylight draws a daylight zone's, then the release cabinet and the appliance
    contactor enclosure on the wall beside it in medium lines. Returns the number of lines drawn."""
    n = draw_daylight(view, hd)
    for x0_, y0_, x1_, y1_ in hd.get("boxes", []):
        for a in ((x0_, y0_, x1_, y0_), (x1_, y0_, x1_, y1_), (x1_, y1_, x0_, y1_), (x0_, y1_, x0_, y0_)):
            if dline(view, a[0], a[1], a[2], a[3], "med") is not None:
                n += 1
    return n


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

# circuit of each element in the model, as the device tags print it: "PANEL/CIRCUIT". The luminaire circuit labels on
# the lighting plans print it and nothing else: calcs/annotate.py only places them (its text sizes the box). Only
# circuits connected to a panel, with a panel name and a circuit number, count.
CKT = {}
try:
    from Autodesk.Revit.DB.Electrical import ElectricalSystem
    for es in FilteredElementCollector(d).OfClass(ElectricalSystem):
        if es.BaseEquipment is None or not es.PanelName or not es.CircuitNumber:
            continue
        for m in es.Elements:
            CKT[m.Id.Value] = "%s/%s" % (es.PanelName, es.CircuitNumber)
except Exception as ex:
    LOG_ERR.append("circuits for labels: %s" % str(ex)[:160])
RESULT["circuit_label_elements"] = len(CKT)
RESULT["circuit_label_misses"] = 0      # labels left off: the luminaire has no model circuit (LOG_ERR names them)


def room_leader(rt, head, end):
    # a room too small for its tag: the tag (made at the leader end, in the room) moves out to head, in a large room
    # next to it, with a leader back to the end point
    z = rt.TagHeadPosition.Z
    rt.HasLeader = True
    rt.TagHeadPosition = XYZ(head[0], head[1], z)
    rt.LeaderEnd = XYZ(end[0], end[1], z)
    return True


try:
    from Autodesk.Revit.DB import LeaderEndCondition
except Exception as ex:
    LeaderEndCondition = None
    LOG_ERR.append("LeaderEndCondition: %s; tag leaders keep Revit's default end" % str(ex)[:120])


def tag_leader(tg, head):
    # a tag that calcs/annotate.py gives a leader: IndependentTag.Create with addLeader=True does not put the head at
    # the point given (set-r3: every leader tag printed off its planned head, five of them at the view origin), so the
    # tag is made without a leader, at its head, and the leader is added here the way room_leader() does it
    z = tg.TagHeadPosition.Z
    tg.HasLeader = True
    if LeaderEndCondition is not None:
        try:
            tg.LeaderEndCondition = LeaderEndCondition.Attached      # the leader ends on the element
        except Exception as ex:
            if "tag_leader_end" not in RESULT:                       # logged once
                RESULT["tag_leader_end"] = str(ex)[:160]
                LOG_ERR.append("tag leader end: %s" % str(ex)[:120])
    tg.TagHeadPosition = XYZ(head[0], head[1], z)
    return True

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
    # Show Hidden Lines = None.  With "By Discipline" Revit cuts a 1/32 in gap in a device or luminaire symbol wherever a
    # line of the linked casework crosses it (the K2 box and two counter receptacles on E-202, a kitchen D2 on E-102);
    # None draws the symbols whole and changed nothing else on those sheets in a test export.
    attempt("hidden lines", hidden_none, v)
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
        # bottom and view depth, ft from the level: 0, or the spec's "bottom" (E-104.3 and E-204.3: -3 ft, the loft
        # of unit 405 is 2'-4" below L5); the other levels' elements stay hidden by the level filter below
        bot_ = float(spec.get("bottom", 0.0))
        pvr = v.GetViewRange()
        pvr.SetLevelId(PlanViewPlane.TopClipPlane, lv.Id)
        pvr.SetOffset(PlanViewPlane.TopClipPlane, top_)
        pvr.SetOffset(PlanViewPlane.CutPlane, cut_)
        pvr.SetLevelId(PlanViewPlane.BottomClipPlane, lv.Id)
        pvr.SetOffset(PlanViewPlane.BottomClipPlane, bot_)
        pvr.SetLevelId(PlanViewPlane.ViewDepthPlane, lv.Id)
        pvr.SetOffset(PlanViewPlane.ViewDepthPlane, bot_)
        v.SetViewRange(pvr)
        if bot_:
            RESULT.setdefault("view_bottom", {})[key] = bot_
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

    # tags and room names. calcs/annotate.py works out where each one goes (spec["annot"]): a clear spot near its
    # element, with a leader where it cannot sit next to it. A view without that data keeps the old fixed offsets.
    t = tx("tags " + key)
    k = spec["scale"] / 96.0
    ntag = 0
    nlead = 0
    nlab = 0
    nskip = 0           # elements annotate leaves untagged on this view (tagged on their own room's plan)
    leads = []          # (key, tag, planned head) of the tags given a leader, checked after the loop
    AN = spec.get("annot") or {}
    A_TAG = AN.get("tags") or {}        # key: [x, y, leader] tag head
    A_LAB = AN.get("labels") or {}      # key: [x, y(, text)] fire alarm label (text note, top centre)
    A_CKT = AN.get("ckt") or {}         # key: [x, y, text] luminaire PANEL/CIRCUIT label (text note, top centre)
    A_MARK = AN.get("marks") or {}      # key: [x, y, text] EV or EVC and the parking space under an EV tag
    A_ROOM = AN.get("rooms") or {}      # room number: [x, y] or [x, y, leader end x, leader end y]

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
            lab = A_LAB.get(kk) or (e["x"], e["y"] + 1.4 * k)
            # the label text annotate.py gives where it is more than the type (an amber CO strobe with its rating,
            # "STA 15cd"); an older annot file without it keeps the type alone
            text(v, lab[0], lab[1], lab[2] if len(lab) > 2 and lab[2] else e["type"], "3/32m", "C")
            ntag += 1
            continue
        if what is None or TAG[what] is None:
            continue
        if AN and kk not in A_TAG:
            # annotate leaves it off this view: a wall device or panel whose room side is off the view is tagged on
            # that room's plan only (office 401 receptacles on E-204.1); no fixed-offset tag across the wall here
            nskip += 1
            continue
        inst = d.GetElement(ElementId(System.Int64(PL[kk])))
        head = A_TAG.get(kk)
        lead = bool(head and len(head) > 2 and head[2])
        pos = XYZ(head[0], head[1], 0) if head else XYZ(e["x"] + off[0], e["y"] + off[1], 0)
        tg = None
        try:
            # always made without a leader: the head then lands on pos; a leader is added after (tag_leader)
            tg = IndependentTag.Create(d, TAG[what], v.Id, Reference(inst), False, TagOrientation.Horizontal, pos)
            ntag += 1
        except Exception as ex:
            if len(LOG_ERR) < 40:
                LOG_ERR.append("tag %s %s: %s" % (key, kk, str(ex)[:120]))
        if tg is not None and lead and attempt("tag leader %s %s" % (key, kk), tag_leader, tg, (pos.X, pos.Y)):
            nlead += 1
            leads.append((kk, tg, pos))
        if kk in A_CKT:
            # the label prints the luminaire's circuit in the model, never annotate's text (that is from the last
            # QA read or an estimate); a luminaire with no model circuit gets no label, and is logged
            c_ = A_CKT[kk]
            lab = CKT.get(inst.Id.Value) if inst is not None else None
            if not lab:
                RESULT["circuit_label_misses"] += 1
                if len(LOG_ERR) < 40:
                    LOG_ERR.append("no model circuit for the label of %s %s" % (key, kk))
            elif attempt("circuit label %s %s" % (key, kk), text, v, c_[0], c_[1], lab, "3/32m", "C") is not None:
                nlab += 1
        if kk in A_MARK:
            m_ = A_MARK[kk]
            if attempt("EV mark %s %s" % (key, kk), text, v, m_[0], m_[1], m_[2], "3/32m", "C") is not None:
                nlab += 1
    # each leader tag's head must be where annotate put it: set it once more where it is not, then log what is still
    # off (more than 0.25 ft; RESULT["annot"][key]["heads_off"]). A head still more than 1 ft off loses its leader and
    # goes back to its point, as a tag without a leader lands where it is put: no stray leader across the plan.
    heads_off = []
    if leads:
        try:
            d.Regenerate()
            for kk, tg, p_ in leads:
                h_ = tg.TagHeadPosition
                if math.hypot(h_.X - p_.X, h_.Y - p_.Y) > 0.25:
                    tg.TagHeadPosition = XYZ(p_.X, p_.Y, h_.Z)
                    heads_off.append((kk, tg, p_))
            if heads_off:
                d.Regenerate()
                still = []
                for kk, tg, p_ in heads_off:
                    h_ = tg.TagHeadPosition
                    off_ = math.hypot(h_.X - p_.X, h_.Y - p_.Y)
                    if off_ > 1.0:
                        tg.HasLeader = False
                        tg.TagHeadPosition = XYZ(p_.X, p_.Y, h_.Z)
                        nlead -= 1
                        still.append("%s (%.1f ft off, leader dropped)" % (kk, off_))
                    elif off_ > 0.25:
                        still.append("%s (%.1f ft off)" % (kk, off_))
                heads_off = still
                if heads_off:
                    LOG_ERR.append("tag heads off the annotate point on %s: %s" % (key, ", ".join(heads_off[:12])))
        except Exception as ex:
            heads_off = ["check failed"]
            LOG_ERR.append("tag head check %s: %s" % (key, str(ex)[:120]))
    nroom = 0
    for r in [r_ for nm_ in shown for r_ in ROOMS_BY_LEVEL.get(nm_, [])]:
        pt = r.Location.Point
        if not (x0 < pt.X < x1 and y0 < pt.Y < y1):
            continue
        ap = A_ROOM.get(r.Number)
        try:
            if ap and len(ap) >= 4:
                rt = d.Create.NewRoomTag(LinkElementId(ARCH.Id, r.Id), UV(ap[2], ap[3]), v.Id)
                if attempt("room leader %s %s" % (key, r.Number), room_leader, rt, ap[:2], ap[2:4]):
                    nlead += 1
            elif ap:
                d.Create.NewRoomTag(LinkElementId(ARCH.Id, r.Id), UV(ap[0], ap[1]), v.Id)
            else:
                d.Create.NewRoomTag(LinkElementId(ARCH.Id, r.Id), UV(pt.X, pt.Y), v.Id)
            nroom += 1
        except Exception as ex:
            if len(LOG_ERR) < 40:
                LOG_ERR.append("room tag %s: %s" % (key, str(ex)[:120]))
    # what the annotate data gave this view (kept apart from made[key])
    RESULT.setdefault("annot", {})[key] = dict(placed=bool(AN), leaders=nlead, labels=nlab, skipped=nskip,
                                               heads_off=heads_off)
    # working-space zones on the enlarged electrical room; the label fits inside its zone (label_at, label_text)
    if spec["kind"] == "room":
        for z in S["zones"]:
            pts = z["pts"] + [z["pts"][0]]
            for a, b in zip(pts[:-1], pts[1:]):
                dline(v, a[0], a[1], b[0], b[1], "thin" if z.get("outline") else "dash")
            if z.get("label_at") and z.get("label_text"):
                text(v, z["label_at"][0], z["label_at"][1], z["label_text"], "1/16", "C")
                continue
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
    # sidelit daylight zones of the rooms this view tags (sheetset.json "daylight"), drawn last so their lines break
    # at every tag and text; a room that fails is logged and the view goes on (fail-soft)
    ndl = 0
    if spec["kind"] == "ltg":
        for dz in S.get("daylight", []):
            if dz["view"] == key and attempt("daylight %s %s" % (key, dz["room"]), draw_daylight, v, dz) is not None:
                ndl += 1
    # the kitchen hood on the enlarged power plan of its room (sheetset.json "hoods"), drawn last as the daylight zones
    # are, so its dashed outline breaks at the tags; a hood that fails is logged and the view goes on (fail-soft)
    nhd = 0
    if spec["kind"] == "pwr":
        for hd in S.get("hoods", []):
            if hd["view"] == key and attempt("hood %s %s" % (key, hd["room"]), draw_hood, v, hd) is not None:
                nhd += 1
    t.Commit()
    made[key] = dict(id=v.Id.Value, tags=ntag, rooms=nroom, link_view=(lvw.Name if lvw else None), tracks=ntrk,
                     daylight=ndl, hoods=nhd)

# ------------------------------------------------------------------------------------------------ drafting views
def scale_state(v):
    """[View.Scale, display name, display-name flag, View Scale as listed] of view v, for RESULT and the checks."""
    out = [v.Scale]
    for bip, read in (("VIEW_SCALE_CUSTOMNAME", "AsString"), ("VIEW_SCALE_HAVENAME", "AsInteger"),
                      ("VIEW_SCALE_PULLDOWN_IMPERIAL", "AsValueString")):
        b = getattr(BuiltInParameter, bip, None)
        p = v.get_Parameter(b) if b is not None else None
        out.append(getattr(p, read)() if p is not None else None)
    return out


def scale_named(st, want, label):
    """True if state st shows the name at the drawn ratio 1:want. The View Scale list still reads 12" = 1'-0"
    once the ratio is back at 1, but the display name is what the view title and the sheet Scale field print
    (checked on the 2026-12-11 export: NOT TO SCALE on E-301, E-501 and E-701), so only the ratio, the name and
    the flag are tested."""
    return st[0] == want and st[1] == label and st[2] == 1


def scale_name(v, want, label):
    """Show `label` (NOT TO SCALE) as the scale of drafting view v, in its view title and the sheet Scale field,
    while the view keeps the drawn ratio 1:want. Revit shows a scale display name only on a custom scale, and
    1:1 is the predefined 12" = 1'-0", so the view goes to a custom ratio first, gets the name, and has its ratio
    set back through Scale Value 1:. Raises if a step is refused, if the ratio does not come back to 1:want or if
    the name is lost on the way; the caller then rolls the step back, so the view is never left on a custom scale
    without its name. The caller checks the committed state again."""
    bn = getattr(BuiltInParameter, "VIEW_SCALE_CUSTOMNAME", None)
    bh = getattr(BuiltInParameter, "VIEW_SCALE_HAVENAME", None)
    if bn is None or bh is None:
        raise Exception("VIEW_SCALE_CUSTOMNAME / VIEW_SCALE_HAVENAME not in this API")

    def put():
        # Tick Display Name, then type the name, as in the Custom Scale dialog: the name may stay read-only until
        # the flag is 1. A second pass covers the other order (a flag that needs the name first). Only values
        # that differ are set. Returns the last refusal, for the error text.
        err = None
        for _ in (1, 2):
            ph = v.get_Parameter(bh)
            if ph is not None and not ph.IsReadOnly and ph.AsInteger() != 1:
                try:
                    ph.Set(1)
                except Exception as ex:
                    err = "flag: %s" % str(ex)[:80]
            pn = v.get_Parameter(bn)
            if pn is not None and not pn.IsReadOnly and pn.AsString() != label:
                try:
                    pn.Set(label)
                except Exception as ex:
                    err = "name: %s" % str(ex)[:80]
        return err

    v.Scale = 3                                     # not a predefined scale, so the view is on a custom scale
    err = put()
    st = scale_state(v)
    if st[1] != label or st[2] != 1:
        raise Exception("display name not taken on a custom scale: %s%s" % (st, "; " + err if err else ""))
    ps = v.get_Parameter(BuiltInParameter.VIEW_SCALE)                      # "Scale Value 1:"
    if ps is None or ps.IsReadOnly:
        raise Exception("Scale Value 1: read-only on a custom scale")
    ps.Set(want)
    if v.Scale != want:
        raise Exception("Scale Value 1: did not take %d: %s" % (want, scale_state(v)))
    err = put()                                     # again, in case the ratio change cleared the name
    st = scale_state(v)
    if st[1] != label or st[2] != 1:
        raise Exception("display name lost at 1:%d: %s%s" % (want, st, "; " + err if err else ""))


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
    # optional: diagrams and details show NOT TO SCALE instead of 12" = 1'-0". Own transaction after the content.
    # It commits only with the view back at its drawn ratio and the name set; anything else rolls it back to the
    # view as drawn. The state is read after the commit or rollback, so RESULT views[key]["scale_name"] is what
    # the sheet gets: [1, "NOT TO SCALE", 1, '12" = 1'-0"'] when it worked. Any other state is logged.
    if spec.get("scale_name"):
        want, label = int(spec["scale"]), spec["scale_name"]
        t = tx("scale name " + key)
        try:
            scale_name(v, want, label)
            t.Commit()
        except Exception as ex:
            if not t.HasEnded():
                t.RollBack()
            LOG_ERR.append("scale name %s: %s; rolled back" % (key, str(ex)[:180]))
        st = attempt("scale state " + key, scale_state, v)
        made[key]["scale_name"] = st
        if st is not None and st[0] != want:
            LOG_ERR.append("scale name %s: view left at 1:%s, not the drawn 1:%d" % (key, st[0], want))
        elif st is not None and not scale_named(st, want, label):
            LOG_ERR.append("scale name %s: name not kept at 1:%d (%s)" % (key, want, st))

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
