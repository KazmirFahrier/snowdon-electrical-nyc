# QA-01 support: every circuit in the model (panel, number, name, poles, rating, apparent load, circuit or spare) and
# each panel's connected load, and what each panel schedule view shows (template, width, slots, circuits and header
# text), written to data\qa_panels.json so calcs/qa_panels.py can compare them with the circuit lists in CALC-01.
import clr
clr.AddReference("RevitAPI")
import os
import json
from Autodesk.Revit.DB import (FilteredElementCollector, BuiltInParameter, BuiltInCategory, UnitUtils, UnitTypeId,
                               Transaction, SectionType)
from Autodesk.Revit.DB.Electrical import ElectricalSystem, PanelScheduleView
d = [x for x in app.Documents if x.Title.startswith("SNW-E")][0]
try:
    from Autodesk.Revit.DB.Electrical import CircuitType
except Exception:
    CircuitType = None


def va(x):
    return round(UnitUtils.ConvertFromInternalUnits(x, UnitTypeId.VoltAmperes), 1)


def amps(s):
    p = s.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_RATING_PARAM)
    return round(UnitUtils.ConvertFromInternalUnits(p.AsDouble(), UnitTypeId.Amperes), 1) if p else None


def kind(s):
    try:
        ct = s.CircuitType
        return "spare" if ct == CircuitType.Spare else "space" if ct == CircuitType.Space else "circuit"
    except Exception:
        return None                                    # calcs/qa_panels.py then goes by the circuit name


rows = []
CKT = {}
for s in FilteredElementCollector(d).OfClass(ElectricalSystem):
    nm = s.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_NAME)
    rows.append(dict(panel=s.PanelName, ckt=s.CircuitNumber, name=nm.AsString() if nm else "", poles=s.PolesNumber,
                     rating=amps(s), va=va(s.ApparentLoad), elements=s.Elements.Size, kind=kind(s)))
    CKT[s.Id.Value] = s.CircuitNumber
panels = {}
for p in FilteredElementCollector(d).OfCategory(BuiltInCategory.OST_ElectricalEquipment).WhereElementIsNotElementType():
    n = p.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_NAME)
    if n is None or not n.AsString():
        continue
    tl = p.get_Parameter(BuiltInParameter.RBS_ELEC_PANEL_TOTALLOAD_PARAM)
    panels[n.AsString()] = dict(connected_va=va(tl.AsDouble()) if tl else None)

# the schedule views as printed: template, width, the slots and circuits in the body, and the header text by row.
# Read inside a transaction that is rolled back, so nothing the reading may touch is kept.
views, view_err = {}, []
t = Transaction(d, "qa read panel schedules")
try:
    t.Start()
    for v in FilteredElementCollector(d).OfClass(PanelScheduleView):
        if v.IsTemplate:
            continue
        name = v.Name.replace("PS - ", "")
        try:
            tpl = d.GetElement(v.GetTemplate())
            td = v.GetTableData()
            body = td.GetSectionData(SectionType.Body)
            slots, shown = set(), set()
            for r in range(body.NumberOfRows):
                for c in range(body.NumberOfColumns):
                    try:
                        n_ = v.GetSlotNumberByCell(r, c)
                        if n_ > 0:
                            slots.add(n_)
                        cid = v.GetCircuitIdByCell(r, c)
                        if cid is not None and cid.Value in CKT:
                            shown.add(CKT[cid.Value])
                    except Exception:
                        pass
            hs = td.GetSectionData(SectionType.Header)
            header = []
            for r in range(hs.NumberOfRows):
                cells = []
                for c in range(hs.NumberOfColumns):
                    try:
                        txt = v.GetCellText(SectionType.Header, r, c)
                    except Exception:
                        txt = ""
                    if txt and txt.strip():
                        cells.append([c, txt.strip()])
                if cells:
                    header.append(cells)
            views[name] = dict(template=tpl.Name if tpl is not None else "", width_in=round(td.Width * 12.0, 3),
                               slots=sorted(slots), circuits=sorted(shown), header=header)
        except Exception as ex:
            view_err.append((name, str(ex)[:160]))
except Exception as ex:                                # the circuit export above is kept without the views
    view_err.append(("panel schedule views", str(ex)[:160]))
    LOG("schedule views not read", str(ex)[:160])
finally:
    if t.HasStarted() and not t.HasEnded():
        t.RollBack()

json.dump(dict(circuits=rows, panels=panels, views=views),
          open(os.path.join(r"C:\Users\Public\RVT\data", "qa_panels.json"), "w"), indent=0)
RESULT["circuits"] = sum(1 for r in rows if (r["kind"] or "circuit") == "circuit")
RESULT["spares"] = sum(1 for r in rows if r["kind"] == "spare")
RESULT["panels"] = len(panels)
RESULT["views"] = len(views)
RESULT["view_errors"] = view_err[:20]
