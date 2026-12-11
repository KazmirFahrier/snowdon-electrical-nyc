# Build step 1: new electrical model from the electrical template, levels, links, plan views. Saves
# C:\Users\Public\RVT\model\SNW-E.rvt and leaves it open in the background for the next steps.
import clr
clr.AddReference("RevitAPI")
import os
from Autodesk.Revit.DB import (Transaction, Level, ViewPlan, ViewFamilyType, ViewFamily, FilteredElementCollector,
                               ModelPathUtils, RevitLinkOptions, RevitLinkType, RevitLinkInstance, SaveAsOptions,
                               ImportPlacement, ElementId, View, BuiltInParameter)

TEMPLATE = r"C:\ProgramData\Autodesk\RVT 2027\Templates\English-Imperial\Electrical-Default.rte"
MODEL_DIR = r"C:\Users\Public\RVT\model"
OUT = os.path.join(MODEL_DIR, "SNW-E.rvt")
LINKS = r"C:\Users\Public\RVT\links"
LEVELS = [("Parking", -16.9167), ("L1 - Block 35", -5.9167), ("L1 - Block 37", -3.4583), ("L1 - Block 43", 0.0),
          ("M1", 5.5), ("L2", 8.0833), ("L3", 18.8333), ("L4", 32.1667), ("L5", 45.5), ("R2", 58.8333),
          ("Green Roof Hardscape", 59.9167)]
PLAN_LEVELS = ["Parking", "L1 - Block 35", "L1 - Block 37", "L1 - Block 43", "M1", "L2", "L3", "L4", "L5", "R2",
               "Green Roof Hardscape"]

if not os.path.isdir(MODEL_DIR):
    os.makedirs(MODEL_DIR)

nd = None
for d in app.Documents:
    if d.Title.startswith("SNW-E"):
        nd = d
if nd is None:
    # the boot journal holds Electrical-Default.rte open, so build from a copy of it
    import shutil
    src = os.path.join(MODEL_DIR, "SNW-template-src.rte")
    shutil.copyfile(TEMPLATE, src)
    nd = app.NewProjectDocument(src)
    LOG("new project from template copy")

t = Transaction(nd, "Snowdon levels")
t.Start()
levels = {l.Name: l for l in FilteredElementCollector(nd).OfClass(Level)}
old = list(levels.values())
# reuse the template's levels for the first two names (they own the template's plan views)
for (name, elev), lv in zip(LEVELS, sorted(old, key=lambda l: l.Elevation)):
    if name not in levels:
        lv.Name = name
        lv.Elevation = elev
        levels = {l.Name: l for l in FilteredElementCollector(nd).OfClass(Level)}
for name, elev in LEVELS:
    if name not in levels:
        lv = Level.Create(nd, elev)
        lv.Name = name
        levels[name] = lv
    else:
        levels[name].Elevation = elev
t.Commit()
LOG("levels", sorted((l.Name, round(l.Elevation, 3)) for l in FilteredElementCollector(nd).OfClass(Level)))

# links (origin to origin; the sample models share their internal origin)
t = Transaction(nd, "Snowdon links")
t.Start()
have = [lt.Name for lt in FilteredElementCollector(nd).OfClass(RevitLinkType)]
for m in ("Architectural", "Structural", "HVAC", "Plumbing"):
    fn = "Snowdon Towers Sample %s.rvt" % m
    if any(fn in h for h in have):
        continue
    mp = ModelPathUtils.ConvertUserVisiblePathToModelPath(os.path.join(LINKS, fn))
    res = RevitLinkType.Create(nd, mp, RevitLinkOptions(False))
    RevitLinkInstance.Create(nd, res.ElementId, ImportPlacement.Origin)
    LOG("linked", fn)
t.Commit()

# floor plan views per level (one working plan each; sheet views are made in step 5)
t = Transaction(nd, "Snowdon plans")
t.Start()
fp = next(v for v in FilteredElementCollector(nd).OfClass(ViewFamilyType) if v.ViewFamily == ViewFamily.FloorPlan)
existing = {v.Name for v in FilteredElementCollector(nd).OfClass(ViewPlan) if not v.IsTemplate}
made = []
for name in PLAN_LEVELS:
    vn = "WORK - " + name
    if vn in existing:
        continue
    v = ViewPlan.Create(nd, fp.Id, levels[name].Id)
    v.Name = vn
    made.append(vn)
t.Commit()
LOG("plans", made)

opts = SaveAsOptions()
opts.OverwriteExistingFile = True
if not nd.PathName:
    nd.SaveAs(OUT, opts)
else:
    nd.Save()
RESULT["path"] = nd.PathName
RESULT["levels"] = sorted((l.Name, l.Elevation) for l in FilteredElementCollector(nd).OfClass(Level))
RESULT["links"] = [lt.Name for lt in FilteredElementCollector(nd).OfClass(RevitLinkType)]
RESULT["views"] = [v.Name for v in FilteredElementCollector(nd).OfClass(ViewPlan) if not v.IsTemplate]
RESULT["templates"] = [v.Name for v in FilteredElementCollector(nd).OfClass(View) if v.IsTemplate]
