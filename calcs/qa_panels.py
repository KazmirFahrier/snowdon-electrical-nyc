"""QA-01 check: the Revit circuits and panel schedules against the circuit lists in CALC-01 (data/place.json).

Pull data/qa_panels.json from the VM (written by revit/py/b6_qa.py), then:  python3 calcs/qa_panels.py
Writes qa/panel-check.md.
"""
import json
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = json.load(open(os.path.join(ROOT, "data", "qa_panels.json")))
P = json.load(open(os.path.join(ROOT, "data", "place.json")))

data = defaultdict(dict)
for c in P["circuits"]:
    if c["kind"] == "spare":
        continue
    data[c["panel"]][c["desc"][:80]] = c
model = defaultdict(dict)
for c in M["circuits"]:
    model[c["panel"]][(c["name"] or "")[:80]] = c

rows, bad = [], []
for pn in sorted(set(data) | set(model)):
    dset, mset = data.get(pn, {}), model.get(pn, {})
    missing = sorted(set(dset) - set(mset))
    extra = sorted(set(mset) - set(dset))
    branch_d = sum(c["va"] for c in dset.values() if c["kind"] != "feeder")
    branch_m = sum(mset[k]["va"] for k in mset if k in dset and dset[k]["kind"] != "feeder")
    worst = 0.0
    for k in set(dset) & set(mset):
        if dset[k]["kind"] == "feeder":
            continue
        dv, mv = dset[k]["va"], mset[k]["va"]
        if dv:
            worst = max(worst, abs(mv - dv) / dv)
    ok = not missing and not extra and abs(branch_m - branch_d) <= max(1.0, 0.005 * branch_d)
    rows.append((pn, len(dset), len(mset), branch_d, branch_m, worst, ok))
    if not ok:
        bad.append((pn, missing[:3], extra[:3]))

L = ["# QA-01 panel check: Revit model against CALC-01", "",
     "Portfolio study - not for construction.", "",
     "Each circuit in the Revit model (`revit/py/b6_qa.py`) is matched by panel and circuit name to the circuit list "
     "behind CALC-01 (`data/place.json`). Branch-circuit loads must agree within 0.5 %; feeder circuits are compared "
     "by name only, because Revit carries the downstream connected load on a feeder and CALC-01 carries the demand "
     "load. Spares are not modeled as circuits.", "",
     f"Panels: {len(rows)}. Circuits in CALC-01 (no spares): {sum(r[1] for r in rows)}. Circuits in the model: "
     f"{sum(r[2] for r in rows)}. Panels with a difference: {len(bad)}.", "",
     "| Panel | Circuits CALC-01 | Circuits model | Branch VA CALC-01 | Branch VA model | Largest circuit difference | OK |",
     "|---|---|---|---|---|---|---|"]
for pn, nd, nm, bd, bm, worst, ok in rows:
    L.append(f"| {pn} | {nd} | {nm} | {bd:,.0f} | {bm:,.0f} | {worst * 100:.2f} % | {'yes' if ok else 'NO'} |")
if bad:
    L += ["", "## Differences", ""]
    for pn, missing, extra in bad:
        L.append(f"- {pn}: missing in model {missing}; only in model {extra}")
os.makedirs(os.path.join(ROOT, "qa"), exist_ok=True)
open(os.path.join(ROOT, "qa", "panel-check.md"), "w").write("\n".join(L) + "\n")
print(len(rows), "panels,", len(bad), "with differences")
