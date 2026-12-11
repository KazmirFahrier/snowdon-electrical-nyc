"""QA-01 check: the Revit circuits and panel schedules against the circuit lists in CALC-01 (data/place.json).

Pull data/qa_panels.json from the VM (written by revit/py/b6_qa.py), then:  python3 calcs/qa_panels.py
Writes qa/panel-check.md.
"""
import cmath
import json
import math
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = json.load(open(os.path.join(ROOT, "data", "qa_panels.json")))
P = json.load(open(os.path.join(ROOT, "data", "place.json")))
DES = json.load(open(os.path.join(ROOT, "data", "design.json")))
LPEM_MAX_A = 15         # LP-EM branch fuses: 15 A Class J, 2:1 under the 30 A Class J inverter fuses (700.32)
PAIRS = ("AB", "BC", "CA")
UNIT = {p: cmath.exp(1j * math.radians(a)) for p, a in (("A", 0.0), ("B", -120.0), ("C", 120.0))}


def slots(c):
    """Breaker slots of a model circuit, from its circuit number: "7", "1,3" or "1,3,5"."""
    return [int(s) for s in str(c["ckt"]).replace(" ", "").split(",") if s.isdigit()]


def phase(slot):
    """Phase of a slot in a 3-phase panelboard: slots 1-2 on A, 3-4 on B, 5-6 on C, then A again."""
    return "ABC"[((slot + 1) // 2 - 1) % 3]


def pair(c):
    """Phase pair of a 2-pole circuit: AB, BC or CA."""
    ph = "".join(sorted({phase(s) for s in slots(c)}))
    return {"AC": "CA"}.get(ph, ph)


def line_currents(circuits):
    """Line currents of 120/208 V loads at unity power factor, as phasor sums: a 1-pole load on its phase,
    a 2-pole load line to line (+ on the first phase, - on the second), a 3-pole load balanced."""
    i = {p: 0j for p in "ABC"}
    for c in circuits:
        ph = [phase(s) for s in slots(c)]
        if len(ph) == 1:
            i[ph[0]] += c["va"] / 120 * UNIT[ph[0]]
        elif len(ph) == 2 and ph[0] != ph[1]:
            i_ll = c["va"] / 208 * (UNIT[ph[0]] - UNIT[ph[1]]) / math.sqrt(3)
            i[ph[0]] += i_ll
            i[ph[1]] -= i_ll
        elif len(ph) == 3:
            for p in ph:
                i[p] += c["va"] / (math.sqrt(3) * 208) * UNIT[p]
    return {p: abs(v) for p, v in i.items()}


data = defaultdict(dict)
for c in P["circuits"]:
    if c["kind"] == "spare":
        continue
    data[c["panel"]][c["desc"][:80]] = c
model = defaultdict(dict)
for c in M["circuits"]:
    model[c["panel"]][(c["name"] or "")[:80]] = c
has_rating = any(c.get("rating") is not None for c in M["circuits"])

rows, problems = [], defaultdict(list)
for pn in sorted(set(data) | set(model)):
    dset, mset = data.get(pn, {}), model.get(pn, {})
    missing = sorted(set(dset) - set(mset))
    extra = sorted(set(mset) - set(dset))
    branch_d = sum(c["va"] for c in dset.values() if c["kind"] != "feeder")
    branch_m = sum(mset[k]["va"] for k in mset if k in dset and dset[k]["kind"] != "feeder")
    worst, n_rating = 0.0, 0
    for k in sorted(set(dset) & set(mset)):
        d, m = dset[k], mset[k]
        if m.get("rating") is not None and abs(float(m["rating"]) - d["a"]) > 0.01:
            n_rating += 1
            problems[pn].append(f"{k}: {float(m['rating']):g} A in the model, {d['a']} A in CALC-01")
        if d["kind"] == "feeder":
            continue
        if d["va"]:
            worst = max(worst, abs(m["va"] - d["va"]) / d["va"])
    if missing or extra:
        problems[pn].append(f"missing in model {missing[:3]}; only in model {extra[:3]}")
    if abs(branch_m - branch_d) > max(1.0, 0.005 * branch_d):
        problems[pn].append(f"branch load {branch_m:,.0f} VA in the model, {branch_d:,.0f} VA in CALC-01")
    if pn == "LP-EM":
        for k, d in sorted(dset.items()):
            if d["kind"] != "feeder" and d["a"] > LPEM_MAX_A:
                problems[pn].append(f"{k}: {d['a']} A in CALC-01, above the {LPEM_MAX_A} A LP-EM branch fuses")
        for k, m in sorted(mset.items()):
            if k in dset and dset[k]["kind"] != "feeder" and (m.get("rating") or 0) > LPEM_MAX_A:
                problems[pn].append(f"{k}: {float(m['rating']):g} A in the model, above the {LPEM_MAX_A} A "
                                    "LP-EM branch fuses")
    rows.append((pn, len(dset), len(mset), branch_d, branch_m, worst, n_rating))

# EVP: the two-pole EV circuits spread over A-B, B-C and C-A as in CALC-01 (the feeder is sized on the heaviest line)
evp = [c for c in M["circuits"] if c["panel"] == "EVP"]
evp_des = DES.get("evp", {})
evp_cnt = [sum(1 for c in evp if len(slots(c)) == 2 and pair(c) == p) for p in PAIRS]
evp_line = line_currents(evp)
evp_heavy = max(evp_line.values()) if evp else 0.0
if evp and evp_des:
    if evp_cnt != list(evp_des["pairs"]):
        problems["EVP"].append(f"two-pole circuits on A-B/B-C/C-A {'/'.join(map(str, evp_cnt))} in the model, "
                               f"{'/'.join(map(str, evp_des['pairs']))} in CALC-01")
    if evp_heavy > evp_des["line_a"] + 0.5:
        problems["EVP"].append(f"heaviest line {evp_heavy:.1f} A in the model, {evp_des['line_a']:.1f} A in CALC-01 "
                               f"(feeder sized on {evp_des['load_a']:.1f} A = 1.25 x {evp_des['line_a']:.1f} A)")
bad = sorted(problems)

L = ["# QA-01 panel check: Revit model against CALC-01", "",
     "Portfolio study - not for construction.", "",
     "Each circuit in the Revit model (`revit/py/b6_qa.py`) is matched by panel and circuit name to the circuit list "
     "behind CALC-01 (`data/place.json`). Branch-circuit loads must agree within 0.5 %; feeder circuits are compared "
     "by name only, because Revit carries the downstream connected load on a feeder and CALC-01 carries the demand "
     "load. Spares are not modeled as circuits. Where the model export carries the overcurrent device rating, it must "
     f"equal the CALC-01 rating, and no LP-EM branch circuit may be above {LPEM_MAX_A} A. The phase of each pole is "
     "read from the circuit number (slots 1-2 on A, 3-4 on B, 5-6 on C); the EVP two-pole circuits must sit on "
     "A-B, B-C and C-A as in CALC-01, and its heaviest line current must not exceed the CALC-01 value. A phase or "
     "rating problem counts as a difference.", "",
     f"Panels: {len(rows)}. Circuits in CALC-01 (no spares): {sum(r[1] for r in rows)}. Circuits in the model: "
     f"{sum(r[2] for r in rows)}. Panels with a difference: {len(bad)}.", "",
     "| Panel | Circuits CALC-01 | Circuits model | Branch VA CALC-01 | Branch VA model | Largest circuit difference "
     "| Ratings differing | OK |",
     "|---|---|---|---|---|---|---|---|"]
for pn, nd, nm, bd, bm, worst, n_rating in rows:
    L.append(f"| {pn} | {nd} | {nm} | {bd:,.0f} | {bm:,.0f} | {worst * 100:.2f} % | "
             f"{n_rating if has_rating else 'not exported'} | {'NO' if pn in problems else 'yes'} |")
if evp:
    L += ["", "## EVP phase pairs", "",
          f"Two-pole circuits on A-B/B-C/C-A: model {'/'.join(map(str, evp_cnt))}, CALC-01 "
          f"{'/'.join(map(str, evp_des.get('pairs', [])))}. Line currents in the model (phasor sums): "
          + ", ".join(f"{p} {evp_line[p]:.1f} A" for p in "ABC")
          + f"; heaviest {evp_heavy:.1f} A, CALC-01 {evp_des.get('line_a', 0):.1f} A.", "",
          "| Circuit | Slots | Phases |", "|---|---|---|"]
    for c in sorted(evp, key=lambda c: slots(c)[:1]):
        L.append(f"| {c['name']} | {c['ckt']} | {pair(c) if len(slots(c)) == 2 else '-'} |")
if bad:
    L += ["", "## Differences", ""]
    for pn in bad:
        for p in problems[pn]:
            L.append(f"- {pn}: {p}")
os.makedirs(os.path.join(ROOT, "qa"), exist_ok=True)
open(os.path.join(ROOT, "qa", "panel-check.md"), "w").write("\n".join(L) + "\n")
print(len(rows), "panels,", len(bad), "with differences;", f"EVP pairs {evp_cnt}, heaviest line {evp_heavy:.1f} A")
