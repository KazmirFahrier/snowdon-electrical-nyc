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
for name, p in ({} if PAIRS_ONLY else PANEL).items():
    try:
        v = PanelScheduleView.CreateInstanceView(d, p.Id)
        v.Name = "PS - " + name
        sched.append(name)
    except Exception as ex:
        fails.append((name, "panel schedule", str(ex)[:200]))
t.Commit()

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
    n = 0 if PAIRS_ONLY else spares.get(name, 0)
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
