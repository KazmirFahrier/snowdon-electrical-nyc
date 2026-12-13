"""QA-01 check: the Revit circuits and panel schedules against the circuit lists in CALC-01 (data/place.json).

Pull data/qa_panels.json from the VM (written by revit/py/b6_qa.py), then:  python3 calcs/qa_panels.py
Writes qa/panel-check.md.
"""
import cmath
import json
import math
import os
import sys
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


def model_kind(c):
    """circuit, spare or space. Exports written before b6_qa.py exported the kind: a circuit named Spare is a spare."""
    return c.get("kind") or ("spare" if (c.get("name") or "").strip().lower() == "spare" else "circuit")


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


data, data_sp = defaultdict(dict), defaultdict(list)
for c in P["circuits"]:
    if c["kind"] == "spare":
        data_sp[c["panel"]].append((int(c["poles"]), float(c["a"])))
        continue
    # the load name as b4_circuits.py sets it: the printed name (the description and its breaker type), else the
    # description of a place.json without names
    data[c["panel"]][(c.get("name") or c["desc"])[:80]] = c
model, model_sp = defaultdict(dict), defaultdict(list)
for c in M["circuits"]:
    k = model_kind(c)
    if k == "spare":
        model_sp[c["panel"]].append((int(c["poles"]), float(c["rating"] or 0)))
    elif k == "circuit":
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
        # each branch circuit on its own, as the panel total below: a load left off one circuit (a schedule load that
        # Revit would not join to its luminaires, b4_circuits.py) is a difference even where the panel total hides it
        if abs(m["va"] - d["va"]) > max(1.0, 0.005 * d["va"]):
            problems[pn].append(f"{k}: {m['va']:,.0f} VA in the model, {d['va']:,.0f} VA in CALC-01")
    if missing or extra:
        problems[pn].append(f"missing in model {missing[:3]}; only in model {extra[:3]}")
    if abs(branch_m - branch_d) > max(1.0, 0.005 * branch_d):
        problems[pn].append(f"branch load {branch_m:,.0f} VA in the model, {branch_d:,.0f} VA in CALC-01")
    if sorted(data_sp.get(pn, [])) != sorted(model_sp.get(pn, [])):
        problems[pn].append("spares (poles, A) " + f"{sorted(data_sp.get(pn, []))} in CALC-01, "
                            f"{sorted(model_sp.get(pn, []))} in the model")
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

# Schedule totals: with every load at unity power factor in the model, a panel's Total Conn. Load is the plain sum of
# its circuit loads, as in CALC-01. A load at another power factor makes Revit add them as phasors.
n_rows = defaultdict(int)
va_sum = defaultdict(float)
for c in M["circuits"]:
    n_rows[c["panel"]] += 1
    va_sum[c["panel"]] += c["va"]
for pn, pm in sorted(M["panels"].items()):
    if pm.get("connected_va") is not None and abs(va_sum[pn] - pm["connected_va"]) > max(1.0, 0.1 * n_rows[pn]):
        problems[pn].append(f"schedule total {pm['connected_va']:,.0f} VA, its circuits add to {va_sum[pn]:,.0f} VA "
                            "(loads at another power factor are added as phasors)")

# Panels whose schedule total (connected load at 100 %) is above the main rating: E-601 note 1 must name them all,
# and each states its CALC-01 demand in its header notes (revit/py/b3_place.py).
PANEL_REC = {p["name"]: p for p in P.get("panels", [])}
over_model = sorted(pn for pn, pm in M["panels"].items() if pn in PANEL_REC and pm.get("connected_va")
                    and pm["connected_va"] / (208 * (math.sqrt(3) if PANEL_REC[pn]["phases"] == 3 else 1))
                    > PANEL_REC[pn]["mcb"])
sheet_problems = []
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import sheetset as SS  # noqa: E402
    over_note = sorted(o[0] for o in SS.over_main())
    if over_note != over_model:
        sheet_problems.append(f"E-601 note 1 names {', '.join(over_note) or 'no panel'} above its main; the model "
                              f"totals put {', '.join(over_model) or 'no panel'} above their mains")
except Exception as ex:  # the sheet check needs the whole calcs pipeline
    sheet_problems.append(f"E-601 note 1 not checked: {str(ex)[:120]}")

# The schedule views as printed (b6_qa.py exports them): every slot of every circuit and spare shown, no MCB rating
# row on a panel without a main breaker, Supply From filled in, the CALC-01 demand on the panels above their mains.
VIEWS = M.get("views", {})
NO_MAIN = {e["params"]["panel_name"] for e in P["elements"] if e["cat"] == "panel" and not e["params"].get("mcb")}


def header_cells(v):
    return [(r, c, t) for r, row in enumerate(v.get("header", [])) for c, t in row]


for pn, v in sorted(VIEWS.items()):
    shown, shown_ckt = set(v.get("slots", [])), set(v.get("circuits", []))
    for c in M["circuits"]:
        if c["panel"] != pn or model_kind(c) == "space":
            continue
        cut = sorted(set(slots(c)) - shown) if shown else []
        if cut:
            problems[pn].append(f"{c['name'] or 'circuit'} {c['ckt']}: slots {cut} are not on the schedule "
                                f"(it shows slots up to {max(shown)})")
        elif shown_ckt and c["ckt"] not in shown_ckt:
            problems[pn].append(f"{c['name'] or 'circuit'} {c['ckt']}: not on the schedule")
    cells = header_cells(v)
    labels = [t.rstrip(":").strip().lower() for _, _, t in cells]
    if pn in NO_MAIN and "mcb rating" in labels:
        problems[pn].append("the schedule shows an MCB rating; the panel has no main breaker")
    for r, c, t in cells:
        if t.rstrip(":").strip().lower() == "supply from":
            nxt = [t2 for r2, c2, t2 in cells if r2 == r and c2 > c]
            if not nxt or nxt[0].endswith(":"):
                problems[pn].append("Supply From is blank on the schedule")
    if pn in over_model and not any("CALC-01 DEMAND" in t.upper() for _, _, t in cells):
        problems[pn].append("the total is above the main rating and the header notes do not give the CALC-01 demand")

bad = sorted(problems)

# calcs/reports.py ticks the QA-01 panel check only when the summary reads "Panels with a difference: 0." and
# "Sheet-note differences: 0.": keep both phrases as they are.
L = ["# QA-01 panel check: Revit model against CALC-01", "",
     "Portfolio study - not for construction.", "",
     "Each circuit in the Revit model (`revit/py/b6_qa.py`) is matched by panel and circuit name to the circuit list "
     "behind CALC-01 (`data/place.json`). Branch-circuit loads must agree within 0.5 % (1 VA at least), each circuit "
     "and each panel's branch total; feeder circuits are compared by name only, because Revit carries the downstream "
     "connected load on a feeder and CALC-01 carries the demand load. Spares are matched by panel, poles and rating. "
     "Each schedule total must be the plain sum of its circuit loads, and E-601 note 1 must name every panel whose "
     "total is above its main rating. Each schedule view must show every slot of its circuits and spares, Supply "
     "From, no MCB rating on a panel without a main breaker, and the CALC-01 demand on a panel whose total is above "
     "its main. Where the model export carries the overcurrent device rating, it must "
     f"equal the CALC-01 rating, and no LP-EM branch circuit may be above {LPEM_MAX_A} A. The phase of each pole is "
     "read from the circuit number (slots 1-2 on A, 3-4 on B, 5-6 on C); the EVP two-pole circuits must sit on "
     "A-B, B-C and C-A as in CALC-01, and its heaviest line current must not exceed the CALC-01 value. A phase or "
     "rating problem counts as a difference.", "",
     f"Panels: {len(rows)}. Circuits in CALC-01 (no spares): {sum(r[1] for r in rows)}. Circuits in the model: "
     f"{sum(r[2] for r in rows)}. Spares in CALC-01: {sum(len(x) for x in data_sp.values())}; in the model: "
     f"{sum(len(x) for x in model_sp.values())}. Panels with a difference: {len(bad)}. Sheet-note differences: "
     f"{len(sheet_problems)}.", "",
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
if VIEWS:
    L += ["", "## Schedule views", "",
          "| Panel | Template | Width (in) | Slots shown |", "|---|---|---|---|"]
    for pn, v in sorted(VIEWS.items()):
        L.append(f"| {pn} | {v.get('template', '')} | {v.get('width_in', 0):.2f} | {len(v.get('slots', []))} |")
if bad or sheet_problems:
    L += ["", "## Differences", ""]
    for pn in bad:
        for p in problems[pn]:
            L.append(f"- {pn}: {p}")
    for p in sheet_problems:
        L.append(f"- {p}")
os.makedirs(os.path.join(ROOT, "qa"), exist_ok=True)
open(os.path.join(ROOT, "qa", "panel-check.md"), "w").write("\n".join(L) + "\n")
print(len(rows), "panels,", len(bad), "with differences;", f"EVP pairs {evp_cnt}, heaviest line {evp_heavy:.1f} A;",
      len(sheet_problems), "sheet-note differences;", len(VIEWS), "schedule views checked")
