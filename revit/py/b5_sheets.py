# Build step 5c: project information, schedules (sheet index, lighting fixture schedule, equipment connection
# schedule), sheets E-001 to E-701 on the template's 30 x 42 title block, viewports, panel schedules packed onto
# E-60x sheets, sheet notes and the portfolio stamp on every sheet.
import clr
clr.AddReference("RevitAPI")
import os
import json
import sys
import System
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, FilteredElementCollector, ElementId, XYZ, BuiltInCategory, BuiltInParameter,
                               ViewSheet, View, Viewport, ViewSchedule, ScheduleSheetInstance, ScheduleFieldType,
                               ScheduleSortGroupField, ScheduleFilter, ScheduleFilterType, FamilySymbol, TextNote,
                               TextNoteType, TextNoteOptions, HorizontalTextAlignment, ElementTransformUtils,
                               IFailuresPreprocessor, FailureProcessingResult, FailureSeverity, SectionType)
from Autodesk.Revit.DB.Electrical import PanelScheduleView, PanelScheduleSheetInstance

PUB = r"C:\Users\Public\RVT"
S = json.load(open(os.path.join(PUB, "data", "sheetset.json")))
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
ERR = []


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


IN = 1 / 12.0
TT = {x.Name: x.Id for x in FilteredElementCollector(d).OfClass(TextNoteType)}


def text(view, x, y, s, size="3/32", width=None, align="L"):
    o = TextNoteOptions(TT['SNW %s" Arial' % size])
    o.HorizontalAlignment = {"L": HorizontalTextAlignment.Left, "C": HorizontalTextAlignment.Center}[align]
    s = s.replace("\n", "\r")
    if width:
        return TextNote.Create(d, view.Id, XYZ(x * IN, y * IN, 0), width * IN, s, o)
    return TextNote.Create(d, view.Id, XYZ(x * IN, y * IN, 0), s, o)


def stamp(sheet, num):
    """The portfolio stamp: one line at (1.8, 2.6) in, or where sheetset.py STAMP_AT puts it on that sheet."""
    x, y, s = S.get("stamp_at", {}).get(num, [1.8, 2.6, S["stamp"]])
    return text(sheet, x + OX, y + OY, s, "1/4")


# ------------------------------------------------------------------------------------------------ cleanup
t = tx("delete old sheets and schedules")
for v in list(FilteredElementCollector(d).OfClass(ViewSheet)):
    if v.SheetNumber.startswith("E-"):
        d.Delete(v.Id)
for v in list(FilteredElementCollector(d).OfClass(ViewSchedule)):
    if v.Name.startswith("SNW"):
        d.Delete(v.Id)
t.Commit()

# ------------------------------------------------------------------------------------------------ project info
t = tx("project info")
pi = d.ProjectInformation
pj = S["project"]
for bip, val in ((BuiltInParameter.PROJECT_NAME, pj["name"]), (BuiltInParameter.PROJECT_NUMBER, pj["number"]),
                 (BuiltInParameter.PROJECT_ADDRESS, pj["address"]), (BuiltInParameter.CLIENT_NAME, pj["client"]),
                 (BuiltInParameter.PROJECT_STATUS, pj["status"]), (BuiltInParameter.PROJECT_ISSUE_DATE, pj["issue"]),
                 (BuiltInParameter.PROJECT_BUILDING_NAME, "SNOWDON TOWERS")):
    p = pi.get_Parameter(bip)
    if p is not None and not p.IsReadOnly:
        p.Set(val)
t.Commit()

# ------------------------------------------------------------------------------------------------ schedules


def field(sch, name):
    dfn = sch.Definition
    for sf in dfn.GetSchedulableFields():
        if sf.GetName(d) == name:
            return dfn.AddField(sf)
    ERR.append("no field %s in %s" % (name, sch.Name))
    return None


def has_field(sch, name):
    return any(sf.GetName(d) == name for sf in sch.Definition.GetSchedulableFields())


t = tx("schedules")
sl = ViewSchedule.CreateSheetList(d)
sl.Name = "SNW Sheet Index"
for n, w_ in (("Sheet Number", 0.85), ("Sheet Name", 5.6)):
    f_ = field(sl, n)
    if f_ is not None:
        f_.GridColumnWidth = w_ * IN
        f_.ColumnHeading = n.upper()
f0 = sl.Definition.GetField(0)
sl.Definition.AddSortGroupField(ScheduleSortGroupField(f0.FieldId))

lfs = ViewSchedule.CreateSchedule(d, ElementId(BuiltInCategory.OST_LightingFixtures))
lfs.Name = "SNW Lighting Fixture Schedule"
# lumens, efficacy and CCT print from their text copies (N/A for the exit sign) when the family has them (b2)
LFIELD = {n: n + "Text" for n in ("SNW_Lumens", "SNW_Efficacy", "SNW_CCT") if has_field(lfs, n + "Text")}
lf = {}
for n in ("Type Mark", "Description", "SNW_Lumens", "SNW_InputWatts", "SNW_Efficacy", "SNW_CCT", "SNW_Mounting",
          "SNW_PhotometricFile", "Count"):
    lf[n] = field(lfs, LFIELD.get(n, n))
RESULT["fixture_text_fields"] = sorted(LFIELD.values())
hdr = {"Type Mark": "TYPE", "Description": "DESCRIPTION", "SNW_Lumens": "LUMENS", "SNW_InputWatts": "WATTS",
       "SNW_Efficacy": "LM/W", "SNW_CCT": "CCT (K)", "SNW_Mounting": "MOUNTING", "SNW_PhotometricFile": "IES FILE",
       "Count": "QTY"}
LW = {"Type Mark": 0.6, "Description": 3.75, "SNW_Lumens": 0.85, "SNW_InputWatts": 0.75, "SNW_Efficacy": 0.6,
      "SNW_CCT": 0.65, "SNW_Mounting": 1.45, "SNW_PhotometricFile": 1.1, "Count": 0.45}
for n, f in lf.items():
    if f is not None:
        f.ColumnHeading = hdr[n]
        f.GridColumnWidth = LW[n] * IN
lfs.Definition.IsItemized = False
if lf.get("Type Mark") is not None:
    lfs.Definition.AddSortGroupField(ScheduleSortGroupField(lf["Type Mark"].FieldId))

eqs = ViewSchedule.CreateSchedule(d, ElementId(BuiltInCategory.OST_ElectricalFixtures))
eqs.Name = "SNW Equipment Connection Schedule"
ef = {}
for n in ("Panel", "Circuit Number", "Type Mark", "SNW_DeviceNote", "Electrical Data"):
    ef[n] = field(eqs, n)
hdr = {"Type Mark": "CONN.", "SNW_DeviceNote": "EQUIPMENT / LOAD", "Electrical Data": "V / POLES / VA",
       "Panel": "PANEL", "Circuit Number": "CKT"}
EW = {"Panel": 0.7, "Circuit Number": 0.8, "Type Mark": 0.75, "SNW_DeviceNote": 5.2, "Electrical Data": 1.75}
for n, f in ef.items():
    if f is not None:
        f.ColumnHeading = hdr[n]
        f.GridColumnWidth = EW[n] * IN
# connection types only (J, EQ, M, EV, EVC, DS): drop allowances and wiring devices; unit appliances are on the
# unit panel schedules, so the schedule lists house and tenant equipment
for mark in ("AL", "DUP", "GFCI", "CR", "FB", "FBL"):
    try:
        eqs.Definition.AddFilter(ScheduleFilter(ef["Type Mark"].FieldId, ScheduleFilterType.NotEqual, mark))
    except Exception as ex:
        ERR.append("eq filter %s: %s" % (mark, str(ex)[:120]))
try:
    eqs.Definition.AddFilter(ScheduleFilter(ef["Panel"].FieldId, ScheduleFilterType.NotBeginsWith, "U-"))
except Exception as ex:
    ERR.append("eq filter panel: %s" % str(ex)[:120])
for n in ("Panel", "Circuit Number"):
    if ef.get(n) is not None:
        eqs.Definition.AddSortGroupField(ScheduleSortGroupField(ef[n].FieldId))
# schedule titles (the view names keep the SNW prefix for cleanup)
for sch_, title_ in ((sl, "SHEET INDEX"), (lfs, "LIGHTING FIXTURE SCHEDULE"), (eqs, "EQUIPMENT CONNECTION SCHEDULE")):
    try:
        sch_.GetTableData().GetSectionData(SectionType.Header).SetCellText(0, 0, title_)
    except Exception as ex:
        ERR.append("title %s: %s" % (title_, str(ex)[:120]))
t.Commit()


# ------------------------------------------------------------------------------------------------ sheets
TB = None
for s in FilteredElementCollector(d).OfClass(FamilySymbol).OfCategory(BuiltInCategory.OST_TitleBlocks):
    if "30" in s.Name and "42" in s.Name:
        TB = s
TB = TB or FilteredElementCollector(d).OfClass(FamilySymbol).OfCategory(BuiltInCategory.OST_TitleBlocks).FirstElement()
VIEWS = {v.Name.split()[0]: v for v in FilteredElementCollector(d).OfClass(View)
         if not v.IsTemplate and v.Name.startswith("E-")}
SHEETS = {}


def set_ident(sheet):
    # title block identity, on every sheet including the panel schedule overflow sheets
    for nm, val in (("Drawn By", "SNW"), ("Checked By", "QA-01"), ("Designed By", "SNW"), ("Approved By", "N/A")):
        p = sheet.LookupParameter(nm)
        if p is not None and not p.IsReadOnly:
            p.Set(val)


t = tx("sheets")
if not TB.IsActive:
    TB.Activate()
for sh in S["sheets"]:
    s = ViewSheet.Create(d, TB.Id)
    s.SheetNumber = sh["number"]
    s.Name = sh["name"]
    set_ident(s)
    SHEETS[sh["number"]] = s
t.Commit()
tb_inst = FilteredElementCollector(d, SHEETS["E-001"].Id).OfCategory(BuiltInCategory.OST_TitleBlocks).FirstElement()
bb = tb_inst.get_BoundingBox(SHEETS["E-001"])
OX, OY = bb.Min.X / IN, bb.Min.Y / IN
RESULT["titleblock_in"] = [round(bb.Min.X / IN, 2), round(bb.Min.Y / IN, 2), round(bb.Max.X / IN, 2),
                           round(bb.Max.Y / IN, 2)]

t = tx("viewports and notes")
placed = []
VPS = {}
for key, (x, y) in S["layout"].items():
    v = VIEWS.get(key)
    if v is None:
        ERR.append("missing view %s" % key)
        continue
    sheet = SHEETS[key.split(".")[0]]
    try:
        VPS[key] = Viewport.Create(d, sheet.Id, v.Id, XYZ((x + OX) * IN, (y + OY) * IN, 0))
        placed.append(key)
    except Exception as ex:
        ERR.append("viewport %s: %s" % (key, str(ex)[:160]))
# sheet notes
for num, sheet in SHEETS.items():
    stamp(sheet, num)
    # a sheet's own entry first (E-204: the power notes and its dwelling-unit notes), else its kind's
    kind = num if num in S["notes"] else "ltg" if num.startswith("E-1") else "pwr" if num.startswith("E-2") else num
    note = S["notes"].get(kind)
    if isinstance(note, list):
        for x, y, s_, size, w in note:
            text(sheet, x + OX, y + OY, s_, size, w)
    elif note and num in S["note_pos"]:
        x, y, w = S["note_pos"][num]
        text(sheet, x + OX, y + OY, note, "3/32", w)
# plan view titles (sheetset.json 'labels', sheet inches): each title moves right, so its bubble is under the box,
# and down, so a title of up to three lines sits below the box, clear of the grid lines. Its line is shortened by
# the same amount, so it still ends at the right edge of the box; if the line cannot be set, the title only moves down.
d.Regenerate()
TITLES = {}
for key, (dx, dy) in S.get("labels", {}).items():
    vp = VPS.get(key)
    if vp is None:
        continue
    try:
        if dx > 0:
            try:
                vp.LabelLineLength = vp.LabelLineLength - dx * IN
            except Exception as ex:
                ERR.append("title line %s: %s" % (key, str(ex)[:120]))
                dx = 0.0
        o = vp.LabelOffset
        vp.LabelOffset = XYZ(o.X + dx * IN, o.Y + dy * IN, o.Z)
        TITLES[key] = [dx, dy]
    except Exception as ex:
        ERR.append("title %s: %s" % (key, str(ex)[:120]))
RESULT["titles_moved"] = TITLES
# every viewport, title included, inside the border of the title block (sheetset.json 'border', sheet inches): one
# that crosses it moves back in by the overrun. Viewports that overlap each other or a note are logged.
d.Regenerate()
BX0, BY0, BX1, BY1 = [(c + o_) * IN for c, o_ in zip(S.get("border", [1.252, 1.5, 35.502, 29.0]), (OX, OY, OX, OY))]
PAD = 0.05 * IN
EXT, MOVED, ISSUES = {}, {}, []


def sheet_in(x0, y0, x1, y1):
    return [round(x0 / IN - OX, 2), round(y0 / IN - OY, 2), round(x1 / IN - OX, 2), round(y1 / IN - OY, 2)]


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


for key, vp in VPS.items():
    try:
        bo = vp.GetBoxOutline()
        x0, y0, x1, y1 = bo.MinimumPoint.X, bo.MinimumPoint.Y, bo.MaximumPoint.X, bo.MaximumPoint.Y
        try:
            lo = vp.GetLabelOutline()
            x0, y0 = min(x0, lo.MinimumPoint.X), min(y0, lo.MinimumPoint.Y)
            x1, y1 = max(x1, lo.MaximumPoint.X), max(y1, lo.MaximumPoint.Y)
        except Exception as ex:
            ERR.append("title outline %s: %s" % (key, str(ex)[:120]))
        mx = max(0.0, BX0 + PAD - x0) - max(0.0, x1 - (BX1 - PAD))
        my = max(0.0, BY0 + PAD - y0) - max(0.0, y1 - (BY1 - PAD))
        if mx or my:
            if x1 - x0 < BX1 - BX0 - 2 * PAD and y1 - y0 < BY1 - BY0 - 2 * PAD:
                c = vp.GetBoxCenter()
                vp.SetBoxCenter(XYZ(c.X + mx, c.Y + my, c.Z))
                x0, y0, x1, y1 = x0 + mx, y0 + my, x1 + mx, y1 + my
                MOVED[key] = [round(mx / IN, 3), round(my / IN, 3)]
            else:
                ISSUES.append("viewport %s is larger than the drawing area" % key)
        EXT[key] = sheet_in(x0, y0, x1, y1)
    except Exception as ex:
        ERR.append("fit %s: %s" % (key, str(ex)[:120]))
for a in sorted(EXT):
    for b in sorted(EXT):
        if a < b and a.split(".")[0] == b.split(".")[0] and overlap(EXT[a], EXT[b]):
            ISSUES.append("viewports %s and %s overlap" % (a, b))
for num, sheet in SHEETS.items():
    try:
        for tn in FilteredElementCollector(d, sheet.Id).OfClass(TextNote):
            nb = tn.get_BoundingBox(sheet)
            if nb is None:
                continue
            ne = sheet_in(nb.Min.X, nb.Min.Y, nb.Max.X, nb.Max.Y)
            if nb.Max.X > BX1 - PAD:
                ISSUES.append("note on %s ends at x %.2f, past the border" % (num, ne[2]))
            for key in sorted(EXT):
                if key.split(".")[0] == num and overlap(ne, EXT[key]):
                    ISSUES.append("note on %s at %s overlaps viewport %s" % (num, ne, key))
    except Exception as ex:
        ERR.append("note check %s: %s" % (num, str(ex)[:120]))
RESULT["viewport_in"] = EXT
RESULT["viewport_moved"] = MOVED
RESULT["layout_issues"] = ISSUES[:40]
# schedules on E-001 and E-601
ScheduleSheetInstance.Create(d, SHEETS["E-001"].Id, sl.Id, XYZ((1.8 + OX) * IN, (28.2 + OY) * IN, 0))
lf_inst = ScheduleSheetInstance.Create(d, SHEETS["E-601"].Id, lfs.Id, XYZ((1.8 + OX) * IN, (28.2 + OY) * IN, 0))
d.Regenerate()
lb = lf_inst.get_BoundingBox(SHEETS["E-601"])
eq_top = lb.Min.Y / IN - OY - 0.5
eq_inst = ScheduleSheetInstance.Create(d, SHEETS["E-601"].Id, eqs.Id, XYZ((1.8 + OX) * IN, (eq_top + OY) * IN, 0))
d.Regenerate()
eb = eq_inst.get_BoundingBox(SHEETS["E-601"])
SCHED_RIGHT = max(eb.Max.X, lb.Max.X) / IN - OX
if eb.Min.Y / IN - OY < 3.4:
    # too tall for the sheet: split the body in two and set the second segment beside the first
    try:
        body = eqs.GetSegmentHeight(0) if eqs.IsSplit() else (eb.Max.Y - eb.Min.Y)
        half = body / 2.0 + 0.5 * IN
        eqs.Split(List[float]([half, body - half + 1.0 * IN]))
        d.Delete(eq_inst.Id)
        eq_inst = ScheduleSheetInstance.Create(d, SHEETS["E-601"].Id, eqs.Id,
                                               XYZ((1.8 + OX) * IN, (eq_top + OY) * IN, 0), 0)
        w_ = (eb.Max.X - eb.Min.X) / IN
        eq2 = ScheduleSheetInstance.Create(d, SHEETS["E-601"].Id, eqs.Id,
                                           XYZ((1.8 + w_ + 0.4 + OX) * IN, (eq_top + OY) * IN, 0), 1)
        d.Regenerate()
        eb = eq_inst.get_BoundingBox(SHEETS["E-601"])
        SCHED_RIGHT = max(SCHED_RIGHT, eq2.get_BoundingBox(SHEETS["E-601"]).Max.X / IN - OX)
    except Exception as ex:
        ERR.append("equipment schedule split: %s" % str(ex)[:200])
t.Commit()
RESULT["fixture_schedule_in"] = [round(lb.Min.X / IN - OX, 2), round(lb.Min.Y / IN - OY, 2),
                                 round(lb.Max.X / IN - OX, 2), round(lb.Max.Y / IN - OY, 2)]
RESULT["equipment_schedule_in"] = [round(eb.Min.X / IN - OX, 2), round(eb.Min.Y / IN - OY, 2),
                                   round(eb.Max.X / IN - OX, 2), round(eb.Max.Y / IN - OY, 2)]

# ------------------------------------------------------------------------------------------------ panel schedules
ORDER = ["MSB", "HDP", "MC-R", "MC-C", "LP-H", "MP-H", "RP-H", "EVP", "ELI-1", "LP-EM", "KP-101", "RP-105", "RP-108",
         "RP-109", "OP-301", "OP-401", "OP-501"]
psvs = {v.Name.replace("PS - ", ""): v for v in FilteredElementCollector(d).OfClass(PanelScheduleView)
        if not v.IsTemplate}
names = [n for n in ORDER if n in psvs] + sorted(n for n in psvs if n not in ORDER)
X0, X1, YTOP, YBOT = 1.8, 35.8, 28.2, 3.4
# E-601 has the two schedules on the left: start panel schedules to the right of them
right_of_eq = max(SCHED_RIGHT + 0.6, 1.8)
cur_sheet = SHEETS["E-601"]
sheet_no = 1
x, y, colw = right_of_eq, YTOP, 0.0
t = tx("panel schedules on sheets")
for n in names:
    try:
        inst = PanelScheduleSheetInstance.Create(d, psvs[n].Id, cur_sheet)
        d.Regenerate()
        b = inst.get_BoundingBox(cur_sheet)
        w, h = (b.Max.X - b.Min.X) / IN, (b.Max.Y - b.Min.Y) / IN
        if y - h < YBOT:                               # next column
            x, y, colw = x + colw + 0.4, YTOP, 0.0
        if x + w > X1:                                 # next sheet
            sheet_no += 1
            num = "E-%d" % (600 + sheet_no)
            ns = ViewSheet.Create(d, TB.Id)
            ns.SheetNumber = num
            ns.Name = "PANEL SCHEDULES (%d)" % sheet_no
            set_ident(ns)
            SHEETS[num] = ns
            stamp(ns, num)
            d.Delete(inst.Id)
            cur_sheet = ns
            inst = PanelScheduleSheetInstance.Create(d, psvs[n].Id, cur_sheet)
            d.Regenerate()
            b = inst.get_BoundingBox(cur_sheet)
            x, y, colw = X0, YTOP, 0.0
        ElementTransformUtils.MoveElement(d, inst.Id, XYZ((x + OX) * IN - b.Min.X, (y + OY) * IN - b.Max.Y, 0))
        y -= h + 0.3
        colw = max(colw, w)
    except Exception as ex:
        ERR.append("panel schedule %s: %s" % (n, str(ex)[:160]))
t.Commit()
d.Save()
RESULT["sheets"] = sorted(SHEETS.keys())
RESULT["viewports"] = placed
RESULT["errors"] = ERR[:50]
