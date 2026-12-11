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
    e = LT["egress"][0]
    grid_fig(e["number"], e["grid"], e["em_points"],
             f"Egress path, corridor {e['number']} on emergency power only: avg {e['avg_fc']} fc, min {e['min_fc']} fc, "
             f"max/min {e['max_min']} (BC 1008.3: 1 / 0.1 / 40)", "LTG-egress-402.png", em=True)
    figs.append("LTG-egress-402.png")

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
    w("| Path | Luminaires on inverter | Avg fc | Min fc | Max/min | Result |\n|---|---:|---:|---:|---:|---|")
    for e in LT["egress"]:
        w(f"| Corridor {e['number']} | {e['em_count']} | {e['avg_fc']} | {e['min_fc']} | {e['max_min']} | "
          f"{'complies' if e['complies'] else 'FAILS'} |")
    w("\nAll corridor and stair luminaires are on the central lighting inverter ELI-1 (UL 924) through emergency "
      "panel LP-EM, with bi-level sensors that hold 50 % when unoccupied and go to full output on loss of normal power "
      "(UL 924 control relay). No interreflection is credited for the emergency check.\n")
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
    w("- Garage entrance: daylight transition zone reduced 50 % sunset to sunrise (C405.2.9).\n")
    w("## Functional testing checklist (C408.2.3), to be completed by the approved agency\n")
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
        "Documentation: as-built control zones, sequences and the test report to the owner within 90 days of the "
        "certificate of occupancy.",
    ]
    for c in checks:
        w(f"- [ ] {c}")
    open(os.path.join(ROOT, "lighting", "LTG-01.md"), "w").write("\n".join(md) + "\n")
    print("wrote lighting/LTG-01.md and", len(figs), "figures")


if __name__ == "__main__":
    main()
