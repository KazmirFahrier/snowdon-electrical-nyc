# Build step 4: power circuits from data/place.json (one ElectricalSystem per circuit, connected to its panel),
# circuit names and ratings, then a panel schedule view for every panel on the SNW panel schedule templates, the EVP
# phase pairs and the spares.  Writes RESULT with failures.
import clr
clr.AddReference("RevitAPI")
import os
import json
import sys
import System
from System.Collections.Generic import List
from Autodesk.Revit.DB import (Transaction, SubTransaction, FilteredElementCollector, ElementId, BuiltInParameter,
                               UnitUtils, UnitTypeId, IFailuresPreprocessor, FailureProcessingResult, FailureSeverity,
                               SectionType)
from Autodesk.Revit.DB.Electrical import (ElectricalSystem, ElectricalSystemType, PanelScheduleView,
                                          PanelScheduleTemplate)

PUB = r"C:\Users\Public\RVT"
DATA = os.path.join(PUB, "data")
P = json.load(open(os.path.join(DATA, "place.json")))
PL = json.load(open(os.path.join(DATA, "placed.json")))
_DP = os.path.join(DATA, "design.json")
DES = json.load(open(_DP)) if os.path.exists(_DP) else {}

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

PAIRS_ONLY = ARGS.get("pairs_only")
# remove circuits from a previous run
if not ARGS.get("keep") and not PAIRS_ONLY:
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


def frames(c):
    """Frame sizes of a circuit's device: fusible switches in the fusible switchboards (MSB, HDP), breaker frames
    elsewhere and for the PV backfed breaker in HDP (kind 'pv': a breaker, 705.12(B)(3)(2))."""
    return FUSE_SW if c["panel"] in FUSED and c.get("kind") != "pv" else BKR_FRAME


NO_NAME = []            # circuits of a place.json without the printed load name (an older calcs run): desc used
circuits = sorted([c for c in P["circuits"] if c["kind"] != "spare"], key=lambda c: ORDER.get(c["kind"], 1))
fails = []
made = 0
only = ARGS.get("panels")
BATCH = 60
for b in range(0, 0 if PAIRS_ONLY else len(circuits), BATCH):
    t = tx("circuits %d" % b)
    for c in circuits[b:b + BATCH]:
        if only and c["panel"] not in only:
            continue
        try:
            ids = List[ElementId]([ElementId(System.Int64(PL[k])) for k in c["keys"] if k in PL])
            if ids.Count == 0:
                fails.append((c["panel"], c["desc"], "no elements"))
                continue
            try:
                sysm = ElectricalSystem.Create(d, ids, ElectricalSystemType.PowerCircuit)
            except Exception as ex0:
                # luminaires with the schedule load that holds the rest of their circuit's CALC-01 load (place.py: the
                # display track at its current-limiter ratings): if the two cannot share a circuit, the luminaires
                # are circuited alone, and the QA-01 panel check shows the load left out
                own = [k for k in c["keys"] if k in PL and not k.startswith("load:")]
                if not own or len(own) == ids.Count:
                    raise
                ids = List[ElementId]([ElementId(System.Int64(PL[k])) for k in own])
                sysm = ElectricalSystem.Create(d, ids, ElectricalSystemType.PowerCircuit)
                fails.append((c["panel"], c["desc"][:60], "made without its schedule load: " + str(ex0)[:150]))
                LOG("circuit made without its schedule load", c["panel"], c["desc"][:60], str(ex0)[:150])
            sysm.SelectPanel(PANEL[c["panel"]])
            pn = sysm.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_NAME)
            if pn is not None and not pn.IsReadOnly:
                # the load name as the schedule prints it: the description and, in brackets after it, the breaker
                # type where the breaker gives the protection (place.json name, from calcs/panels.py; legend in the
                # schedule's header notes, b3_place.py)
                if not c.get("name"):
                    NO_NAME.append(c["desc"][:40])
                pn.Set((c.get("name") or c["desc"])[:120])
            pr = sysm.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_RATING_PARAM)
            if pr is not None and not pr.IsReadOnly:
                pr.Set(UnitUtils.ConvertToInternalUnits(float(c["a"]), UnitTypeId.Amperes))
            # frame: fusible switch size in the fusible switchboards, breaker frame elsewhere (frames)
            sizes = frames(c)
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
if NO_NAME:
    LOG("circuits named by their description (no printed load name in place.json)", len(NO_NAME), NO_NAME[:5])

# panel schedules
sched = []
PSV = {}
t = tx("panel schedules")
for name, p in ({} if PAIRS_ONLY else PANEL).items():
    try:
        v = PanelScheduleView.CreateInstanceView(d, p.Id)
        v.Name = "PS - " + name
        sched.append(name)
        PSV[name] = v
    except Exception as ex:
        fails.append((name, "panel schedule", str(ex)[:200]))
t.Commit()

# Panel schedule templates (E-601 to E-610): copies of the Revit default templates, named SNW ..., applied to the views.
#  - SNW Switchboard: a row for every circuit of the largest switchboard (MC-R has 21 feeders; the default shows 20),
#    and the main device row labelled "Main OCPD:" (the MSB main is a fused switch, not a breaker); "- No Main" on a
#    switchboard without a main (HDP: main lugs, fed by the Class L fused switch in the MSB) has no MCB rating row;
#    "- Service": Supply From reads CON EDISON on the switchboard the utility feeds (MSB).
#  - SNW Branch Panel: descriptions 3.5 in and phase loads 0.625 in, 13.75 in in all (12 in by default), so the
#    descriptions and loads print in full; "- No Main": no MCB rating row on the panels without a main breaker
#    (ELI-1, LP-EM); "- <n> Slots": the panel's own slot count where it is above the template's (KP-101, 54).
# Each change is made in its own sub-transaction and checked; a change that fails is rolled back and listed in
# RESULT["template_errors"]. A view whose template could not be made keeps the Revit default.
TPL_ERR = []
TPL_USED = {}
IN_FT = 1.0 / 12.0
W_FROM = [0.5, 3.0, 0.5, 0.5] + [0.5] * 6 + [0.5, 0.5, 3.0, 0.5]     # default branch template body, inches
W_TO = [0.5, 3.5, 0.5, 0.5] + [0.625] * 6 + [0.5, 0.5, 3.5, 0.5]     # 13.75 in
PANEL_REC = {p["name"]: p for p in P.get("panels", [])}
NO_MAIN = {e["params"]["panel_name"] for e in P["elements"] if e["cat"] == "panel" and not e["params"].get("mcb")}
NCKT = {}
for c in P["circuits"]:
    NCKT[c["panel"]] = NCKT.get(c["panel"], 0) + 1


def end_tx(t, commit):
    if t.HasStarted() and not t.HasEnded():
        if commit:
            t.Commit()
        else:
            t.RollBack()


def pid(sec, r, c):
    try:
        return sec.GetCellParamId(r, c).Value
    except Exception:
        return None


def norm(txt):
    return (txt or "").strip().rstrip(":").strip().lower()


def labeled_cell(sec, bip, label):
    """(row, col, label row, label col): the one cell showing parameter bip with the text label on its left."""
    want = ElementId(bip).Value
    hits = {}
    for r in range(sec.FirstRowNumber, sec.LastRowNumber + 1):
        for c in range(sec.FirstColumnNumber, sec.LastColumnNumber + 1):
            if pid(sec, r, c) != want:
                continue
            for lc in range(c - 1, sec.FirstColumnNumber - 1, -1):
                p_ = pid(sec, r, lc)
                if p_ == want:
                    continue                                    # the same value, merged across cells
                txt = sec.GetCellText(r, lc) or ""
                if txt.strip() or p_ not in (None, -1):
                    if norm(txt) == norm(label):
                        hits.setdefault((r, lc), (r, c, r, lc))
                    break
    if len(hits) != 1:
        raise Exception("%d header cells with %s next to '%s'" % (len(hits), bip, label))
    return list(hits.values())[0]


def expect(got, want, what):
    if (got or "").strip() != want:
        raise Exception("%s reads '%s' after the change, expected '%s'" % (what, got, want))


def edit_rows(n):
    # rows (switchboard) or slots (branch panel) in the circuit table
    def f(td):
        if td.NumberOfSlots < n:
            td.UpdateCircuitTableForTemplate(td.PhaseLoadType, n, td.PhasesAsCurrents)

        def check(t2):
            if t2.NumberOfSlots < n:
                raise Exception("%d slots after the change, %d wanted" % (t2.NumberOfSlots, n))
        return check
    return f


def edit_main_label(td):
    hs = td.GetSectionData(SectionType.Header)
    r, c, lr, lc = labeled_cell(hs, BuiltInParameter.RBS_ELEC_PANEL_MCB_RATING_PARAM, "MCB Rating")
    hs.SetCellText(lr, lc, "Main OCPD:")
    return lambda t2: expect(t2.GetSectionData(SectionType.Header).GetCellText(lr, lc), "Main OCPD:", "label")


def edit_supply(td):
    hs = td.GetSectionData(SectionType.Header)
    r, c, lr, lc = labeled_cell(hs, BuiltInParameter.RBS_ELEC_PANEL_SUPPLY_FROM_PARAM, "Supply From")
    hs.SetCellText(r, c, "CON EDISON")
    return lambda t2: expect(t2.GetSectionData(SectionType.Header).GetCellText(r, c), "CON EDISON", "Supply From")


def edit_no_main(td):
    hs = td.GetSectionData(SectionType.Header)
    r, c, lr, lc = labeled_cell(hs, BuiltInParameter.RBS_ELEC_PANEL_MCB_RATING_PARAM, "MCB Rating")
    hs.ClearCell(r, c)
    hs.ClearCell(lr, lc)

    def check(t2):
        h2 = t2.GetSectionData(SectionType.Header)
        expect(h2.GetCellText(lr, lc), "", "MCB Rating label")
        if pid(h2, r, c) == ElementId(BuiltInParameter.RBS_ELEC_PANEL_MCB_RATING_PARAM).Value:
            raise Exception("MCB rating value cell still set")
    return check


def close(a, b, tol):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def edit_widen(td):
    body = td.GetSectionData(SectionType.Body)
    cols = list(range(body.FirstColumnNumber, body.LastColumnNumber + 1))
    now = [body.GetColumnWidth(c) / IN_FT for c in cols]
    if not (close(now, W_FROM, 0.02) or close(now, W_TO, 0.02)):
        raise Exception("body columns %s in, expected %s" % ([round(x, 3) for x in now], W_FROM))
    old, total = td.Width, sum(W_TO) * IN_FT
    full = []                                   # other sections that span the table: scaled to the new width
    for st in (SectionType.Header, SectionType.Summary, SectionType.Footer):
        sec = td.GetSectionData(st)
        if sec is not None and sec.NumberOfColumns > 0:
            cs = list(range(sec.FirstColumnNumber, sec.LastColumnNumber + 1))
            ws = [sec.GetColumnWidth(c) for c in cs]
            if abs(sum(ws) - old) <= 0.01 * old:
                full.append((st, cs, ws))
    td.Width = total
    for _ in range(3):                          # Revit may rebalance a section after each column change
        for c, w in zip(cols, W_TO):
            body.SetColumnWidth(c, w * IN_FT)
        for st, cs, ws in full:
            sec = td.GetSectionData(st)
            for c, w in zip(cs, ws):
                sec.SetColumnWidth(c, w * total / sum(ws))
        if close([body.GetColumnWidth(c) / IN_FT for c in cols], W_TO, 0.005):
            break

    def check(t2):
        b2 = t2.GetSectionData(SectionType.Body)
        got = [b2.GetColumnWidth(c) / IN_FT for c in cols]
        if abs(t2.Width / IN_FT - sum(W_TO)) > 0.05 or not close(got, W_TO, 0.02):
            raise Exception("width %.3f in, body %s after the change" % (t2.Width / IN_FT, [round(x, 3) for x in got]))
        for st, cs, ws in full:
            sec = t2.GetSectionData(st)
            s_ = sum(sec.GetColumnWidth(c) for c in cs) / IN_FT
            if abs(s_ - sum(W_TO)) > 0.1:
                raise Exception("%s section %.3f in wide after the change" % (st, s_))
    return check


def apply_edit(tpl, what, fn):
    st = SubTransaction(d)
    st.Start()
    try:
        td = tpl.GetTableData()
        check = fn(td)
        tpl.SetTableData(td)
        if check is not None:
            check(tpl.GetTableData())
        st.Commit()
        return True
    except Exception as ex:
        if st.HasStarted() and not st.HasEnded():
            st.RollBack()
        TPL_ERR.append((tpl.Name, what, str(ex)[:200]))
        return False


def base_template(v):
    t0 = d.GetElement(v.GetTemplate())
    if t0 is None or not t0.Name.startswith("SNW"):
        return t0
    for x in FilteredElementCollector(d).OfClass(PanelScheduleTemplate):
        if x.IsDefault and x.HasSameType(t0) and not x.Name.startswith("SNW"):
            return x
    return None


def tpl_name(kind, service, no_main, slots):
    return ("SNW " + kind + (" - Service" if service else "") + (" - No Main" if no_main else "")
            + (" - %d Slots" % slots if slots else ""))


def make_template(name, base, kind, service, no_main, slots):
    edits = []
    if kind == "Switchboard":
        edits.append(("rows %d" % SW_ROWS, edit_rows(SW_ROWS)))
    elif slots:
        edits.append(("slots %d" % slots, edit_rows(slots)))
    if no_main:
        edits.append(("no main", edit_no_main))
    elif kind == "Switchboard":
        edits.append(("main label", edit_main_label))
    if service:
        edits.append(("supply from", edit_supply))
    if kind == "Branch Panel":
        edits.append(("widen", edit_widen))
    t = tx("template " + name)
    try:
        tpl = next((x for x in FilteredElementCollector(d).OfClass(PanelScheduleTemplate) if x.Name == name), None)
        if tpl is None:
            tpl = PanelScheduleTemplate.Create(d, base.GetPanelScheduleType(), base.GetTableData().PanelConfiguration,
                                               name)
            if tpl.Name != name:
                tpl.Name = name
        elif not tpl.HasSameType(base):
            raise Exception("exists with another schedule type")
        tpl.SetTableData(base.GetTableData())          # start again from the Revit default on every run
        done = [w for w, fn in edits if apply_edit(tpl, w, fn)]
        end_tx(t, True)
        if not tpl.IsValidObject:
            raise Exception("not kept after commit")
        LOG("template", name, "edits", done)
        return tpl, done
    except Exception as ex:
        end_tx(t, False)
        TPL_ERR.append((name, "create", str(ex)[:200]))
        return None, []


SW_ROWS = 0
WIDE = set()
t_apply = None
if not PAIRS_ONLY:
    try:
        spec, want = {}, {}
        for name, v in PSV.items():
            base = base_template(v)
            if base is None:
                TPL_ERR.append((name, "base template", "none"))
                continue
            if base.IsSwitchboardSchedule:
                kind = "Switchboard"
            elif base.IsBranchPanelSchedule:
                kind = "Branch Panel"
            else:
                continue
            rec = PANEL_REC.get(name, {})
            service = kind == "Switchboard" and bool(rec) and rec.get("fed_from") not in PANEL_REC
            no_main = name in NO_MAIN
            slots = 0
            btd = base.GetTableData()
            mx = PANEL[name].get_Parameter(BuiltInParameter.RBS_ELEC_MAX_POLE_BREAKERS)
            if kind == "Branch Panel" and mx is not None and not btd.ShowSlotFromDeviceInsteadOfTemplate:
                slots = mx.AsInteger() if mx.AsInteger() > btd.NumberOfSlots else 0
            if kind == "Switchboard":
                SW_ROWS = max(SW_ROWS, btd.NumberOfSlots, NCKT.get(name, 0))
            prefs = []
            for o in ((service, no_main, slots), (service, no_main, 0), (service, False, slots),
                      (False, no_main, slots), (False, False, 0)):
                if tpl_name(kind, *o) not in prefs:
                    prefs.append(tpl_name(kind, *o))
            want[name] = prefs
            spec.setdefault(prefs[0], (base, kind, service, no_main, slots))
        tpl_made = {}
        for tn, (base, kind, service, no_main, slots) in sorted(spec.items()):
            tpl, done = make_template(tn, base, kind, service, no_main, slots)
            if tpl is not None:
                tpl_made[tn] = tpl
                if "widen" in done:
                    WIDE.add(tn)
        t_apply = tx("apply panel schedule templates")
        for name, prefs in sorted(want.items()):
            for tn in prefs:
                if tn not in tpl_made:
                    continue
                try:
                    PSV[name].GenerateInstanceFromTemplate(tpl_made[tn].Id)
                    TPL_USED[name] = tn
                    break
                except Exception as ex:
                    TPL_ERR.append((name, "apply " + tn, str(ex)[:200]))
        t_apply.Commit()
        for name, tn in sorted(TPL_USED.items()):            # a widened template gives 13.75 in schedules
            if tn in WIDE:
                w = PSV[name].GetTableData().Width / IN_FT
                if abs(w - sum(W_TO)) > 0.05:
                    TPL_ERR.append((name, "schedule width", "%.2f in" % w))
    except Exception as ex:
        TPL_ERR.append(("templates", "", str(ex)[:300]))
        if t_apply is not None:
            end_tx(t_apply, True)                             # keep the templates applied so far
RESULT["schedule_templates"] = TPL_USED
RESULT["template_errors"] = TPL_ERR[:40]
LOG("templates used", len(TPL_USED), "errors", len(TPL_ERR))


# Phase pairs of two-pole circuits. Revit fills slots in order, so the 16 two-pole EVSE circuits on EVP land 6/4/6 over
# A-B, B-C, C-A; the feeder is sized on the design split (design.json evp pairs, 6/5/5: heaviest line 330 A x 1.25,
# 625.42), so circuits are moved in the schedule until the pair counts match it.  Moved before the spares are added.
def pair_of(slot):
    row = (slot + 1) // 2
    return "ABC"[(row - 1) % 3] + "ABC"[row % 3]


def slot_cells(v, nmax):
    # slot number -> the (row, column) cells of that slot in the schedule body
    body = v.GetTableData().GetSectionData(SectionType.Body)
    cell = {}
    for r in range(body.NumberOfRows):
        for col in range(body.NumberOfColumns):
            try:
                n = v.GetSlotNumberByCell(r, col)
            except Exception:
                continue
            if n > 0:
                cell.setdefault(n, []).append((r, col))
    if cell:
        return cell
    for n in range(1, nmax + 1):
        for args in ((n,), (n, None, None)):  # out parameters: PythonNet takes them omitted or as placeholders
            try:
                res = v.GetCellsBySlotNumber(*args)
            except Exception:
                continue
            if isinstance(res, tuple) and len(res) >= 2:
                rows, cols = list(res[-2] or []), list(res[-1] or [])
                if rows and cols:
                    cell[n] = list(zip(rows, cols))
                    break
    return cell


def balance_pairs(v, target):
    pnl = d.GetElement(v.GetPanel())
    mx = pnl.get_Parameter(BuiltInParameter.RBS_ELEC_MAX_POLE_BREAKERS)
    cell = slot_cells(v, mx.AsInteger() if mx is not None else 84)
    top = max(cell) if cell else 0
    pid = v.GetPanel()
    cs = [c for c in FilteredElementCollector(d).OfClass(ElectricalSystem)
          if c.BaseEquipment is not None and c.BaseEquipment.Id == pid]
    used = set()
    for c in cs:
        used.update(c.StartSlot + 2 * k for k in range(c.PolesNumber))
    two = [c for c in cs if c.PolesNumber == 2]
    moves = []
    for _ in range(len(two)):
        cnt = {k: 0 for k in target}
        for c in two:
            cnt[pair_of(c.StartSlot)] = cnt.get(pair_of(c.StartSlot), 0) + 1
        over = [k for k in target if cnt.get(k, 0) > target[k]]
        under = [k for k in target if cnt.get(k, 0) < target[k]]
        if not over or not under:
            break
        to = [n for n in sorted(cell) if pair_of(n) == under[0] and n not in used and n + 2 not in used
              and n + 2 <= top and n + 2 in cell]
        hit = None
        for c in sorted([c for c in two if pair_of(c.StartSlot) == over[0]], key=lambda c: -c.StartSlot):
            for n in sorted(to, key=lambda n: (n % 2 != c.StartSlot % 2, n)):      # same side of the panel first
                pairs = [(a, b) for a in cell.get(c.StartSlot, []) for b in cell[n]]
                for a, b in sorted(pairs, key=lambda ab: ab[0][1] != ab[1][1]):     # same column first
                    if v.CanMoveSlotTo(a[0], a[1], b[0], b[1]):
                        hit = (c, a, b)
                        break
                if hit:
                    break
            if hit:
                break
        if hit is None:
            moves.append("no allowed move %s -> %s (free %s)" % (over[0], under[0], to[:6]))
            break
        c, a, b = hit
        old = c.StartSlot
        v.MoveSlotTo(a[0], a[1], b[0], b[1])
        d.Regenerate()
        used.difference_update(old + 2 * k for k in range(c.PolesNumber))
        used.update(c.StartSlot + 2 * k for k in range(c.PolesNumber))
        moves.append("%s %d->%d" % (c.Name, old, c.StartSlot))
    cnt = {}
    for c in two:
        cnt[pair_of(c.StartSlot)] = cnt.get(pair_of(c.StartSlot), 0) + 1
    return moves, cnt


evp = DES.get("evp", {}).get("pairs")
if evp:
    target = dict(zip(("AB", "BC", "CA"), evp))
    t = tx("phase pairs")
    for v in FilteredElementCollector(d).OfClass(PanelScheduleView):
        if not v.IsTemplate and v.Name == "PS - EVP":
            try:
                mv, cnt = balance_pairs(v, target)
                RESULT["evp_moves"] = mv
                RESULT["evp_pairs"] = cnt
                if cnt != target:
                    fails.append(("EVP", "phase pairs", "%s, design %s" % (cnt, target)))
            except Exception as ex:
                fails.append(("EVP", "phase pairs", str(ex)[:200]))
    t.Commit()

# spares from the circuit list (CALC-01): each in the first free slots that take its poles, then its poles and rating
# set as designed and checked; a spare that cannot be placed is rolled back and counted in "failed"
SPARES = {}
for c in P["circuits"]:
    if c["kind"] == "spare":
        SPARES.setdefault(c["panel"], []).append(c)


def add_spare(v, cell, used, c):
    poles = int(c["poles"])
    span = next(([n + 2 * k for k in range(poles)] for n in sorted(cell)
                 if all(n + 2 * k in cell and n + 2 * k not in used for k in range(poles))), None)
    if span is None:
        raise Exception("no %d free slots" % poles)
    sp = None
    for r, col in cell[span[0]]:                       # the first cell of the slot that takes a spare
        try:
            v.AddSpare(r, col)
        except Exception:
            continue
        d.Regenerate()
        sp = v.GetCircuitByCell(r, col)
        break
    if sp is None:
        raise Exception("no cell of slot %d takes a spare" % span[0])
    if sp.PolesNumber != poles:
        pp = sp.get_Parameter(BuiltInParameter.RBS_ELEC_NUMBER_OF_POLES)
        if pp is None or pp.IsReadOnly:
            pp = sp.LookupParameter("Number of Poles")
        pp.Set(poles)
    sp.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_RATING_PARAM).Set(
        UnitUtils.ConvertToInternalUnits(float(c["a"]), UnitTypeId.Amperes))
    try:
        sizes = frames(c)
        sp.get_Parameter(BuiltInParameter.RBS_ELEC_CIRCUIT_FRAME_PARAM).Set(
            UnitUtils.ConvertToInternalUnits(float(next(f for f in sizes if f >= float(c["a"]))), UnitTypeId.Amperes))
    except Exception:
        pass                                           # the frame is not shown for spares
    d.Regenerate()
    if sp.PolesNumber != poles or sp.StartSlot != span[0]:
        raise Exception("spare on slot %d with %d poles, design slot %d with %d poles"
                        % (sp.StartSlot, sp.PolesNumber, span[0], poles))
    used.update(span)
    return span


t = tx("spares")
for v in FilteredElementCollector(d).OfClass(PanelScheduleView):
    if v.IsTemplate:
        continue
    name = v.Name.replace("PS - ", "")
    want = [] if PAIRS_ONLY else SPARES.get(name, [])
    if not want:
        continue
    added = []
    try:
        pid_ = v.GetPanel()
        mx = d.GetElement(pid_).get_Parameter(BuiltInParameter.RBS_ELEC_MAX_POLE_BREAKERS)
        cell = slot_cells(v, mx.AsInteger() if mx is not None else 84)
        used = set()
        for s in FilteredElementCollector(d).OfClass(ElectricalSystem):
            if s.BaseEquipment is not None and s.BaseEquipment.Id == pid_:
                used.update(s.StartSlot + 2 * k for k in range(s.PolesNumber))
    except Exception as ex:
        fails.append((name, "spares", str(ex)[:200]))
        continue
    for c in want:
        st = SubTransaction(d)
        st.Start()
        try:
            added.append(add_spare(v, cell, used, c))
            st.Commit()
        except Exception as ex:
            if st.HasStarted() and not st.HasEnded():
                st.RollBack()
            fails.append((name, "spare %dP %s A" % (int(c["poles"]), c["a"]), str(ex)[:200]))
    LOG("spares", name, len(added), "of", len(want), "slots", added)
t.Commit()
d.Save()

RESULT["circuits"] = made
RESULT["failed"] = len(fails)
RESULT["fails"] = fails[:60]
RESULT["circuits_named_by_desc"] = len(NO_NAME)
RESULT["schedules"] = len(sched)
