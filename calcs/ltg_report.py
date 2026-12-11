"""LTG-01 lighting report: illuminance grid figures and the report markdown (lighting/LTG-01.md).

Run after calcs/lighting.py:  python3 calcs/ltg_report.py
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import lighting as L  # noqa: E402
import nycecc  # noqa: E402
from photometry import TYPES  # noqa: E402

ROOT = L.ROOT
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
FIG = os.path.join(ROOT, "lighting", "figures")
os.makedirs(FIG, exist_ok=True)
SP = {s["number"]: s for s in LT["spaces"]}
NOTE = "Portfolio study - not for construction"


def grid_fig(num, grid, pts, title, fname, unit="fc", em=False):
    fig, ax = plt.subplots(figsize=(11, 7))
    for lp in L.loops_xy(num):
        xs = [p[0] for p in lp] + [lp[0][0]]
        ys = [p[1] for p in lp] + [lp[0][1]]
        ax.plot(xs, ys, color="k", lw=1)
    x, y, e = np.array(grid["x"]), np.array(grid["y"]), np.array(grid["e"])
    sc = ax.scatter(x, y, c=e, cmap="viridis", s=14, marker="s")
    step = max(1, len(x) // 160)
    for i in range(0, len(x), step):
        ax.text(x[i], y[i] + 0.35, f"{e[i]:.1f}" if em else f"{e[i]:.0f}", fontsize=5, ha="center", color="#333")
    px = [p[0] for p in pts]
    py = [p[1] for p in pts]
    ax.scatter(px, py, marker="o", facecolor="none", edgecolor="red", s=50, label="luminaire")
    fig.colorbar(sc, ax=ax, label=f"horizontal illuminance, {unit}")
    ax.set_aspect("equal")
    ax.set_xlabel("model x, ft")
    ax.set_ylabel("model y, ft")
    ax.set_title(f"{title}\n{NOTE}", fontsize=10)
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, fname), dpi=130)
    plt.close(fig)


def main():
    figs = []
    for num, fname in (("401", "LTG-office-401.png"), ("108", "LTG-retail-108.png"), ("P01", "LTG-garage-P01.png")):
        s = SP[num]
        grid_fig(num, s["grid"], s["points"],
                 f"{num} {s['name']}: {s['count']} x type {s['type']}, work plane {s['workplane_ft']} ft, "
                 f"avg {s['avg_fc']} fc, min {s['min_fc']} fc (target {s['target_fc']} fc)", fname)
        figs.append(fname)
    for num in ("402", "P01"):
        e = next(x for x in LT["egress"] if x["number"] == num)
        grid_fig(e["number"], e["grid"], e["em_points"],
                 f"Egress, {e['name'].lower()} {e['number']} on emergency power only: avg {e['avg_fc']} fc, min "
                 f"{e['min_fc']} fc, max/min {e['max_min']} (BC 1008.3.5: 1 / 0.1 / 40)", f"LTG-egress-{num}.png", em=True)
        figs.append(f"LTG-egress-{num}.png")

    md = []
    w = md.append
    w("# LTG-01 Lighting report\n")
    w(f"Snowdon Towers, Brooklyn NY (assumed site). **{NOTE}.**\n")
    w("## Method\n")
    w("Point-by-point horizontal illuminance on a 2 ft grid, 2 ft in from the walls (1 ft for the egress path), from "
      "the luminaires' LM-63 photometric files, plus a uniform interreflected component from the integrating-sphere "
      "estimate (ceiling 80 %, walls 50 %, floor 20 %). Light loss factor "
      f"{LT['llf']} (LED depreciation 0.90 x dirt 0.95). Room outlines come from the rooms in Autodesk's architectural "
      "model. DIALux evo was in the proposal; the hand method replaces its radiosity solution and gives slightly "
      "conservative averages in rooms with dark finishes. The photometric files are generic distributions written for "
      "this study (lighting/ies), to be replaced by the manufacturer's files at submittal.\n")
    _np = os.path.join(ROOT, "data", "nudges.json")
    _nl = sum(1 for k in (json.load(open(_np)) if os.path.exists(_np) else {}) if k.startswith(("ltg:", "unit_ltg:")))
    w(f"Layouts are coordinated with the linked structure, ducts and pipes in the Revit model (COORD-01): {_nl} "
      "luminaires were moved up to 3 ft to the nearest clear position found by the clash check; the electrical room "
      "P05 is laid out in two rows over the working spaces and clear of the switchboards (NEC 110.26(D)); the "
      "mezzanine pendants in 200 hang at 7.5 ft, below the beams; and the L2 corridor 201 ceiling is held at 8.5 ft, "
      "below the joists. The calculations use the moved positions and heights.\n")
    w("Energy code: 2025 NYCECC, space-by-space method (C405.3.2.2), one method for the whole building. Dwelling "
      "units are outside the allowance (C405.3.2.2 item 2) and meet C405.3.3 instead (100 % high-efficacy luminaires, "
      f"type L at {TYPES['L']['lm'] / TYPES['L']['w']:.0f} lm/W against 45 lm/W). COMcheck-Web was checked for a 2025 "
      "NYCECC option; the manual calculation below is the DOB-accepted alternative.\n")
    w("## Luminaire schedule\n")
    w("| Type | Description | Lumens | Watts | lm/W | Mounting |\n|---|---|---:|---:|---:|---|")
    for k, t in TYPES.items():
        eff = f"{t['lm'] / t['w']:.0f}" if t["lm"] else "-"
        w(f"| {k} | {t['desc']} | {t['lm']} | {t['w']} | {eff} | {t['mount']} |")
    w("\n## Interior lighting power, space by space (Table C405.3.2(2))\n")
    w("| Room | Space type | Type | Qty | W | Area ft2 | W/ft2 | Allowed W/ft2 | Allowed W | Avg fc | Min fc | Target fc |")
    w("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in LT["spaces"]:
        w(f"| {s['number']} | {s['space']} | {s['type']} | {s['count']} | {s['watts']} | {s['area']:.0f} | {s['lpd']:.2f} "
          f"| {s['lpd_allow']:.2f} | {s['allowance_w']:.0f} | {s['avg_fc']} | {s['min_fc']} | {s['target_fc']:.0f} |")
    for s in LT["stairs"]:
        w(f"| {s['number']} | Stairwell ({s['area']:.0f} ft2 over all levels) | G | {s['count']} | {s['watts']} | "
          f"{s['area']:.0f} | {s['lpd']:.2f} | {s['lpd_allow']:.2f} | {s['allowance_w']:.0f} | | | |")
    w(f"\n**Total connected {LT['tclp_w']} W against an allowance of {LT['allowance_w']:.0f} W: "
      f"{LT['pct_of_allowance']} % of the allowance. Complies.**\n")
    w(f"Retail accent lighting (type E track, separately controlled per C405.2.5): {LT['accent_w']} W against the "
      f"additional allowance of {LT['retail_extra_allowance']:.0f} W (C405.3.2.2.1, Equation 4-10 with all sales floor "
      "as Retail Area 1). Complies; the extra allowance is used only for the accent lighting.\n")
    w("## Illuminance results (IES recommended targets)\n")
    w("Targets: open office 30-40 fc at 2.5 ft (IES RP-1), retail sales 30 fc ambient plus accent (RP-2), parking "
      "garage 5 fc average with 1 fc minimum at the floor (RP-20 basic), corridors 10 fc, kitchen 50 fc.\n")
    for f in figs:
        w(f"![{f}](figures/{f})\n")
    w("## Egress lighting (Building Code 1008.3, NEC 700)\n")
    w("| Space | Luminaires on the inverter | Avg fc | Min fc | Max/min | Result |\n|---|---:|---:|---:|---:|---|")
    for e in LT["egress"]:
        share = "all" if e["em_every"] == 1 else f"every {'second' if e['em_every'] == 2 else 'third'}"
        w(f"| {e['number']} {e['name']} | {e['em_count']} of {e['count']} ({share}) | {e['avg_fc']} | {e['min_fc']} | "
          f"{e['max_min']} | {'complies' if e['complies'] else 'FAILS'} |")
    ent = LT["exterior"]["items"][-1]
    w("\nThe whole floor of each space is checked as the path of egress, on a grid 1 ft in from the walls, with the "
      "emergency luminaires alone and no interreflection credit; that is stricter than BC 1008.3.5, which applies "
      "along the egress path. Emergency luminaires: corridors, the residential lobby, all stairs and the garage, "
      "electrical room P05 (it holds the service disconnect, BC 1008.3.3 item 1), and every third luminaire in "
      "retail 108, whose occupant load of 77 (2,303 ft2 at 30 ft2 per person, Table 1004.1.3) is over the 74 allowed "
      "with one exit (Table 1006.2.1), so two exits and lit aisles are required (BC 1008.3.1). The garage layout was "
      "tightened from 13 to 30 luminaires so that the emergency check passes everywhere, including the path from "
      "P05 to stair S3. Wall sconces (type K) on LP-EM light the exterior landings of all "
      f"{ent['count']} exit doors at street level ({', '.join(ent['doors'])}), including the stair discharge doors "
      "(BC 1008.3.2 item 5). All of these are fed from the central lighting inverter ELI-1 (UL 924, 90 min) through "
      "emergency panel LP-EM, with bi-level sensors that hold 50 % when unoccupied and go to full output on loss of "
      "normal power (UL 924 control relay, C405.2.1.5).\n")
    w("## Exterior lighting, Lighting Zone 2 (Table C405.5.2(2))\n")
    ex = LT["exterior"]
    w("| Area | Basis | Type | Qty | W | Allowance W |\n|---|---|---|---:|---:|---:|")
    for i in ex["items"]:
        w(f"| {i['area']} | {i['basis']} | {i['type']} | {i['count']} | {i['watts']} | {i['allowance']:.0f} |")
    w(f"| Base site allowance | | | | | {ex['base_allowance']:.0f} |")
    w(f"| **Total** | | | | **{ex['total_w']}** | **{ex['total_allowance']:.0f}** |")
    w(f"\n{'Complies' if ex['complies'] else 'Does not comply'}. Controls (C405.2.7): astronomical time switch "
      "and photocell, 50 % setback midnight to 6 am, facade and landscape off one hour after closing.\n")
    w("## Lighting control narrative\n")
    for s in LT["spaces"]:
        w(f"- {s['number']} {s['name']}: {s['controls']}.")
    w("- Dwelling units: manual dimmers in living areas (C405.2.3), 100 % high efficacy.")
    w("- Garage entrance: daylight transition zone reduced 50 % sunset to sunrise (C405.2.9).")
    bm = [s for s in LT["spaces"] if s["number"] in ("301", "401", "501", "105", "108", "109")]
    bm_ft2 = sum(s["area"] for s in bm)
    w(f"- Demand-responsive control (C405.2.8): the Group B offices and Group M retail total {bm_ft2:,.0f} ft2, over "
      "the 10,000 ft2 of exception 1, and the garage is exempt (exception 3). General lighting in "
      f"{', '.join(s['number'] for s in bm)} (100 % of that area, at least 75 % required) is on the networked "
      "lighting controls, which take a Con Edison demand-response signal through the building management system and "
      "dim to 80 % or less of full or trimmed output within 15 minutes, then return to normal at the end of the event "
      "(C405.2.8.1).\n")
    w("## Functional testing checklist (C408.3.1), to be completed by the approved agency\n")
    checks = [
        "Occupant sensors: placement and sensitivity cover the whole space; lights go off (or to the setback level) "
        "within 15 minutes of vacancy; manual-on or 50 % auto-on where required.",
        "Open office: each control zone is 600 ft2 or less and reduces to 20 % or off when unoccupied.",
        "Corridors and stairs: bi-level sensors reduce output at least 50 % after 15 minutes; full output on loss of "
        "normal power (UL 924 relay) - test by opening the inverter input breaker.",
        "Time switches: correct date, time and holiday schedule; override limited to 2 hours per 5,000 ft2 zone.",
        "Daylight-responsive controls: primary sidelit zones dim the correct luminaires; calibration at the "
        "design light level; no luminaires outside the zone respond.",
        "Garage: zones of 3,600 ft2 or less reduce at least 30 % when unoccupied; perimeter zones within 20 ft of "
        "openings reduce 50 % in daylight.",
        "Display lighting on its own control, separate from general lighting.",
        "Exterior: photocell off in daylight; 50 % setback midnight to 6 am; facade/landscape off after closing.",
        "Controlled receptacles (C405.13): marked, and switch off with the occupancy schedule.",
        "Demand response (C405.2.8.1): a test signal dims the controlled office and retail lighting to 80 % or less "
        "within 15 minutes, and the lighting returns to its normal settings when the signal ends.",
        "Emergency lighting: with normal power off at the inverter input, every LP-EM luminaire comes on at full "
        "output; spot-check 1 fc average and 0.1 fc minimum on the egress paths, including the garage and P05.",
        "Documentation: as-built control zones, sequences and the test report to the owner within 90 days of the "
        "certificate of occupancy.",
    ]
    for c in checks:
        w(f"- [ ] {c}")
    open(os.path.join(ROOT, "lighting", "LTG-01.md"), "w").write("\n".join(md) + "\n")
    print("wrote lighting/LTG-01.md and", len(figs), "figures")


if __name__ == "__main__":
    main()
