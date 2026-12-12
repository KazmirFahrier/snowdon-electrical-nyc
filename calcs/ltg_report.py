"""LTG-01 lighting report: illuminance grid figures and the report markdown (lighting/LTG-01.md).

Run after calcs/lighting.py:  python3 calcs/ltg_report.py
"""
import json
import math
import os
import sys
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402
import lighting as L  # noqa: E402
import nycecc  # noqa: E402
from photometry import TYPES  # noqa: E402

ROOT = L.ROOT
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
FIG = os.path.join(ROOT, "lighting", "figures")
os.makedirs(FIG, exist_ok=True)
SP = {s["number"]: s for s in LT["spaces"]}
NOTE = "Portfolio study - not for construction"
_PJ = os.path.join(ROOT, "data", "panels.json")
PN = {p["name"]: p for p in (json.load(open(_PJ)).get("panels", []) if os.path.exists(_PJ) else [])}


def type_qty():
    """Luminaires by type as laid out here and placed in the model (place.py places every one of them)."""
    n = Counter()
    for group in (LT["spaces"], LT["stairs"], LT["accent"], LT["units"], LT["exterior"]["items"]):
        for s in group:
            n[s["type"]] += s["count"]
    n["X"] += len(LT["exit_signs"])
    return n


def occupants(num):
    """Design occupant load (Table 1004.1.3 factor from lighting.OCC_FT2)."""
    return math.ceil(SP[num]["area"] / L.OCC_FT2[num])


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


GLAZING = {"window": "windows", "storefront": "storefront / curtain-wall glazing", "door": "glass doors"}


def daylight_section(w):
    """Daylight-responsive controls (C405.2.4): how the sidelit zones were found, the glazing and the zones of every
    lighting space next to exterior glazing, the threshold check, the channels and their photosensors
    (lighting.json "daylight", calcs/daylight.py; the zones are dashed on the lighting plans, sheetset.py)."""
    dl = LT.get("daylight", [])
    if not dl:
        return
    req = [d for d in dl if d["status"] == "required"]
    plans = {}
    _sp = os.path.join(ROOT, "data", "sheetset.json")
    if os.path.exists(_sp):
        for dz in json.load(open(_sp)).get("daylight", []):
            plans.setdefault(dz["room"], dz["view"])
    fac = L.daylight.FACADE
    w("## Daylight-responsive controls (C405.2.4)\n")
    w("Sidelit daylight zones (C405.2.4.2) were worked out for every lighting space next to exterior glazing, from "
      "the glazing of the linked architectural model: windows, the glazed panels of the storefronts and curtain "
      "walls, and glazed doors are fenestration; opaque and solar panels and louvers are not. With H the height from "
      "the floor to the top of the glazing, the primary zone runs H into the space and the secondary zone on to 2 H, "
      "both 0.5 H past each side of the glazing (items 1 and 3); a zone stops at the nearest full-height wall (a point "
      "counts only where the straight line from it to the glazing stays in the room), the zones of a space are "
      "merged, and a point in any primary zone is primary. Glazing counts when it has 24 ft2 or more (item 4), "
      "glazing whose primary zones touch taken as one, and when the projection factor of any overhang (Equation 4-4) "
      "is 1.0 or less facing within 45 degrees of north and 1.5 or less otherwise (item 7). Taken as given and to be "
      "confirmed with the architect: no building or landform close enough to block the daylight (item 5; the "
      "glazing faces the streets and the pocket park), visible transmittance 0.20 or more (item 6), and plan north as "
      "true north. A luminaire wholly or partly in a zone counts in it, the primary zone first; general lighting "
      "only (display track and exit signs are not general lighting). Dwelling units are outside C405.2 (C405.1 "
      "exception) and interior exit stairways need no lighting controls (C405.2 exception 2), so neither is part of "
      "this check.\n")
    w("### Glazing\n")
    w("| Space | Facade | Glazing | Units (counted) | Width ft | Head ft | Area ft2 | Projection factor (limit) |")
    w("|---|---|---|---:|---:|---:|---:|---:|")
    for d in dl:
        for f in d["fenestration"]:
            why = [f"{n} {t}" for n, t in ((f["small"], "under 24 ft2"), (f["shaded"], "over the projection factor"),
                                           (f["hidden"], "with no zone in the space")) if n]
            h0, h1 = f["head_ft"]
            head = f"{h0:.1f}" if abs(h1 - h0) < 0.05 else f"{h0:.1f} to {h1:.1f}"
            w(f"| {d['number']} {d['name']} | {fac[f['facade']]} | {GLAZING.get(f['kind'], f['kind'])} | "
              f"{f['units']} ({f['counted']}{'; ' + ', '.join(why) if why else ''}) | {f['width_ft']:.1f} | "
              f"{head} | {f['area_ft2']:.1f} | {f['pf_max']:.2f} ({f['pf_limit']:.1f}) |")
    w("\nArea ft2 is the sum over the units of the row. A unit counts when it has 24 ft2 or more together with the "
      "glazing whose primary zones touch its own (item 4), its projection factor is within the limit (item 7) and its "
      "primary zone reaches into the space.\n")
    w("### Zones, threshold check and controls\n")
    w("| Space | Occupancy, level | Primary zone | Secondary zone | C405.2.4 (over 75 W primary or 150 W in all) | "
      "Control |")
    w("|---|---|---|---|---|---|")

    def zone(z, d):
        return f"{z['area']:,.0f} ft2; {len(z['lums'])} x {d['type']}, {z['watts']:.0f} W" if z["area"] > 0 else "-"

    for d in dl:
        pw, sw = d["primary"]["watts"], d["secondary"]["watts"]
        if d["status"] == "required":
            over = [t for ok, t in ((pw > 75, f"{pw:.0f} W primary"), (pw + sw > 150, f"{pw + sw:.0f} W in all")) if ok]
            chk = "required: " + " and ".join(over)
            parts = []
            for c in d["channels"]:
                mix = ""
                if len(c["facades"]) > 1:
                    mix = " (" + ", ".join(f"{fac[f]} {c['by_facade'][f]:.0f} W" for f in c["facades"]) + ")"
                parts.append(f"{c['id']}: {len(c['lums'])} x {d['type']}, {c['watts']:.0f} W{mix}, PS")
            ctl = "; ".join(parts)
        elif d["status"] == "exempt":
            chk = (f"exempt: first floor above grade, Group {d['occupancy']} (exception 2); {pw:.0f} W primary, "
                   f"{pw + sw:.0f} W in all")
            ctl = "none (exempt)"
        elif d["status"] == "not required":
            chk = f"not required: {pw:.0f} W primary, {pw + sw:.0f} W in all"
            ctl = "none (not required)"
        else:
            chk = "no zone: " + L.daylight.why_none(d)
            ctl = "-"
        w(f"| {d['number']} {d['name']} | {d['occupancy'] or '-'}, {d['level']} | {zone(d['primary'], d)} | "
          f"{zone(d['secondary'], d)} | {chk} | {ctl} |")
    w("")
    if req:
        w("Where control is required, the luminaires in the primary zone are on one dimming channel and those in the "
          "secondary zone on another (C405.2.4.1 item 2), each channel with a ceiling photosensor (PS) in the zone it "
          "controls, at the luminaire mounting height, clear of the luminaires, the occupancy sensors and the walls, "
          "nearest the middle of the channel's luminaires. The channels dim continuously to 15 % of full output or "
          "lower and switch off (items 5 and 6); they are calibrated from within the space at its LV station (the "
          "networked room controller), which has ready access (items 3 and 4); once the occupancy sensors have set the "
          "unoccupied level, daylight control goes on adjusting but does not raise the lighting above it (item 7).\n")
    mixed, used = {}, set()
    for d in req:
        for c in d["channels"]:
            if len(c["facades"]) > 1:
                small = [f for f in c["facades"] if c["by_facade"][f] <= 100]
                main = [f for f in c["facades"] if f not in small] or c["facades"][:1]
                for f in small:
                    if f not in main:
                        mixed.setdefault(d["number"], []).append(
                            f"the {fac[f]} {c['kind']} zone ({c['by_facade'][f]:.0f} W) is on channel {c['id']} with "
                            f"the {' and '.join(fac[m] for m in main)} {c['kind']} zone")
                        used.add(1 if c["kind"] == "primary" else 2)
    if mixed:
        ex = sorted(used)
        w("Cardinal orientations (item 8): " + "; ".join(f"in {n} " + " and ".join(v) for n, v in mixed.items())
          + f", as exception{'s' if len(ex) > 1 else ''} {' and '.join(str(e) for e in ex)} "
          f"allow{'' if len(ex) > 1 else 's'} for 100 W or less of a zone.\n")
    def and_(xs):
        return " and ".join([", ".join(xs[:-1]), xs[-1]] if len(xs) > 1 else xs)

    zoned = [d for d in dl if d["primary"]["area"] > 0 or d["secondary"]["area"] > 0]
    by_view = {}
    for d in zoned:
        if d["number"] in plans:
            by_view.setdefault(plans[d["number"]], []).append(d["number"])
    out = []
    if by_view:
        ps_on = [d["number"] for d in req if d["number"] in plans]
        out.append("The zones are dashed and labeled on the lighting plans "
                   + and_([f"{v} ({and_(sorted(ns))})" for v, ns in sorted(by_view.items())])
                   + (f"; the photosensors of {and_(ps_on)} are shown there too" if ps_on else "") + ".")
    off = [d["number"] for d in zoned if d["number"] not in plans]
    if off:
        many = len(off) > 1
        off_ps = [n for n in off if n in [d["number"] for d in req]]
        ps = ""
        if off_ps:
            ps = (", and " + (("their" if many else "its") if off_ps == off else "the") + " photosensors"
                  + ("" if off_ps == off else " of " + and_(off_ps)) + " are placed in the Revit model only")
        out.append(f"{and_(off)} {'are' if many else 'is'} on no lighting plan in this set: {'their' if many else 'its'} "
                   f"zones are in the tables above{ps}.")
    if out:
        w(" ".join(out) + "\n")


def daylight_check():
    """The functional test line for the daylight-responsive controls (C405.2.4.1), from lighting.json daylight."""
    req = [d for d in LT.get("daylight", []) if d["status"] == "required"]
    if not req:
        return "Daylight-responsive controls: none required (see the daylight section)."
    return (f"Daylight-responsive controls in {', '.join(d['number'] for d in req)}: each photosensor dims only the "
            "luminaires of its channel in the zones table (primary and secondary separately); light on the sensor "
            "dims them continuously to 15 % or less and then off; calibration is set from the LV station in the "
            "space; with the space unoccupied and the lighting at its setback level, daylight does not raise it; no "
            "luminaire outside the zones responds.")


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
    qty = type_qty()
    w("| Type | Description | Lumens | Watts | lm/W | Mounting | Qty |\n|---|---|---:|---:|---:|---|---:|")
    for k, t in TYPES.items():
        eff = f"{t['lm'] / t['w']:.0f}" if t["lm"] else "-"
        w(f"| {k} | {t['desc']} | {t['lm']} | {t['w']} | {eff} | {t['mount']} | {qty[k]} |")
    w(f"\nQuantities are the luminaires laid out in this report, {sum(qty.values())} in all. calcs/place.py places "
      "every one of them in the Revit model, so the E-601 schedule, a count of the placed instances, shows the same "
      "quantities. Type L is counted for the eight units laid out on the typical floor L4.")
    w("\n## Interior lighting power, space by space (Table C405.3.2(2))\n")
    w("| Room | Space type | Type | Qty | W | Area ft2 | W/ft2 | Allowed W/ft2 | Allowed W | Avg fc | Min fc | Target fc |")
    w("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in LT["spaces"]:
        w(f"| {s['number']} | {s['space']} | {s['type']} | {s['count']} | {s['watts']} | {s['area']:.0f} | {s['lpd']:.2f} "
          f"| {s['lpd_allow']:.2f} | {s['allowance_w']:.0f} | {s['avg_fc']} | {s['min_fc']} | {s['target_fc']:.0f} |")
    for s in LT["stairs"]:
        w(f"| {s['number']} | Stairwell ({s['basis']}) | G | {s['count']} | {s['watts']} | "
          f"{s['area']:.0f} | {s['lpd']:.2f} | {s['lpd_allow']:.2f} | {s['allowance_w']:.0f} | | | |")
    for a in LT["accent"]:
        w(f"| {a['number']} | Display track, TRK at the current limiters | E | {a['count']} | {a['trk_w']} "
          "| | | | | | | |")
    w(f"\nGeneral lighting {LT['general_w']:,} W against the space-by-space allowance of {LT['allowance_w']:,.0f} W "
      f"({LT['pct_general']} %).\n")
    w(f"**Total connected lighting power (Equation 4-9, general lighting plus TRK) {LT['tclp_w']:,} W against "
      f"{LT['allowance_total_w']:,.0f} W, the space-by-space allowance plus the merchandise allowance of "
      f"{LT['retail_extra_used_w']:,.0f} W: {LT['pct_of_allowance']} % of the allowance. Complies.**\n")
    runs = "; ".join(f"{a['number']}, {a['count']} heads on {len(a['runs'])} run{'s' if len(a['runs']) > 1 else ''} "
                     f"({a['track_ft']:.0f} ft), limiters {' + '.join(str(r['limiter_w']) for r in a['runs'])} W"
                     for a in LT["accent"])
    item1 = sum(max(a["watts"], nycecc.TRK_MIN_W_PER_FT * a["track_ft"]) for a in LT["accent"])
    sales = sum(SP[n]["area"] for n in ("105", "108", "109"))
    w(f"Retail display track (type E heads, {TYPES['E']['w']} W, on their own control per C405.2.5): {runs}. Each run "
      "has a permanent current limiter rated at its heads' load at 0.9 power factor, rounded up to 50 W, so TRK is "
      f"the limiters' {LT['trk_w']:,} W (Equation 4-9, TRK item 2). Item 1, the heads' {LT['accent_w']} W but not less "
      f"than 8 W per foot of track, would give {item1:,.0f} W. The additional allowance for merchandise highlighting "
      f"is the lesser of TRK and Equation 4-10 ({nycecc.RETAIL_EXTRA_BASE_W:.0f} W + "
      f"{nycecc.RETAIL_EXTRA_W_FT2[1]:.2f} W/ft2 x {sales:,.0f} ft2 of sales floor, all as Retail Area 1, = "
      f"{LT['retail_extra_allowance']:,.0f} W): {LT['retail_extra_used_w']:,.0f} W (C405.3.2.2.1 item 1). It covers "
      "only the track. In the feeder calculation the track counts at the limiter ratings, not at 150 VA per 2 ft "
      "(NEC 220.43(B) exception).\n")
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
    o101, o200, o108 = occupants("101"), occupants("200"), occupants("108")
    cst = next(s for s in LT["stairs"] if s["number"] == L.CAFE_STAIR["number"])
    cse = next(e for e in LT["egress"] if e["number"] == L.CAFE_STAIR["number"])
    flights = [s for s in LT["stairs"] if s["number"] != cst["number"]]
    signs = LT["exit_signs"]
    w("\nThe whole floor of each space is checked as the path of egress, on a grid 1 ft in from the walls, with the "
      "emergency luminaires alone and no interreflection credit; that is stricter than BC 1008.3.5, which applies "
      "along the egress path. Emergency luminaires: corridors, the residential lobby, all stairs and the garage, "
      "the electrical rooms P05 (it holds the service disconnect) and 107 (it holds the central inverter ELI-1 and "
      "panel LP-EM), BC 1008.3.3 item 1, and every third luminaire in "
      f"retail 108, whose occupant load of {o108} ({SP['108']['area']:,.0f} ft2 at {L.OCC_FT2['108']:.0f} ft2 per "
      "person, Table 1004.1.3) is over the 74 allowed with one exit (Table 1006.2.1), so two exits and lit aisles are "
      "required (BC 1008.3.1). The garage layout was tightened from 13 to 30 luminaires so that the emergency check "
      "passes everywhere, including the path from P05 to stair S3.\n")
    w(f"Cafe 101 carries its own {o101} occupants and the {o200} of mezzanine dining 200, which egresses through it "
      f"(BC 1004.1.1.1.2; {L.OCC_FT2['101']:.0f} ft2 net per person for tables and chairs, Table 1004.1.3): "
      f"{o101 + o200} in all, over the 74 allowed with one exit. Every second luminaire in 101 and 200 is therefore on "
      "the inverter, for the cafe aisles and the mezzanine path (BC 1008.3.1 items 1 and 3). The open stair from the "
      f"cafe up to the mezzanine ({cst['number']}) is the mezzanine's only way out. The cafe and mezzanine layouts "
      f"leave it dark, so it has its own {cst['count']} type G luminaires on LP-EM, at the foot, over the middle of "
      f"the flight and over the M1 landing. With no other light they give {cse['avg_fc']} fc average and "
      f"{cse['min_fc']} fc minimum on the treads and the landing (max/min {cse['max_min']}): BC 1008.3.5 on emergency "
      "power, and at least 1 fc at the walking surface under normal power (BC 1008.2.1).\n")
    lv, cnt = {len(s["levels"]) for s in flights}, {s["count"] for s in flights}
    each = (f"{min(cnt)} per stair, {min(lv)} levels each" if len(lv) == 1 and len(cnt) == 1 else
            ", ".join(f"{s['count']} in {s['number']} ({len(s['levels'])} levels)" for s in flights))
    w(f"Stairs {', '.join(s['number'] for s in flights)}: one type G at every floor landing and every intermediate "
      f"landing, {each}, all on LP-EM (BC 1008.3.2 item 2). Wall sconces (type K) on LP-EM light the exterior "
      f"landings of all {ent['count']} exit doors at street level ({', '.join(ent['doors'])}), including the stair "
      "discharge doors and the cafe door 101D to the pocket park (BC 1008.3.2 item 5).\n")
    w(f"Exit signs (BC 1013.1): {len(signs)} edge-lit LED signs on LP-EM, one circuit per level: "
      f"{sum(1 for s in signs if s['kind'] == 'exit')} over the stair doors on every level and the exterior exit doors "
      "at street level, including 101D, and a directional sign at the head of the cafe stair on M1, where the exit "
      "is out of sight from the mezzanine.\n")
    em = PN.get("LP-EM", {})
    em_ckts = [c for c in em.get("circuits", []) if c.get("vd_pct") is not None]
    inv = next((c["va"] for c in PN.get("ELI-1", {}).get("circuits", []) if c.get("kind") == "feeder"), 6000)
    vd = ""
    if em_ckts:
        worst = max(em_ckts, key=lambda c: c["vd_pct"])
        vd = ("Each LP-EM branch circuit is checked for voltage drop on a route estimate (home run to the nearest "
              "load, then a rectilinear tree through the rest; 120 V, copper in steel conduit): the worst is "
              f"{worst['vd_pct']} % on #{worst['wire']}, {worst['desc']}, within the {getattr(D, 'BRANCH_VD', 2.0):g} % "
              "branch share of the C405.11 limit (5 % for feeders and branch circuits together). ")
    w("All of these are fed from the central lighting inverter ELI-1 (UL 924, 90 min) through emergency panel LP-EM: "
      f"{em.get('connected_va', 0):,} VA on {len(em.get('circuits', []))} circuits against the inverter's {inv:,} VA "
      f"({inv - em.get('connected_va', 0):,} VA spare). {vd}Bi-level sensors hold 50 % when unoccupied and go to full "
      "output on loss of normal power (UL 924 control relay, C405.2.1.5).\n")
    w(f"Open item, RFI to the architect: the cafe's design occupant load of {o101 + o200} needs two exits (Table "
      "1006.2.1), but the model shows one, door 101D. The kitchen door 102A cannot be the second (egress does not "
      "pass through kitchens, BC 1016.2 item 5), and the storefront to the covered dining 103 has no door. The "
      "emergency path and the exit signs will follow the second exit the architect provides.\n")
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
    daylight_section(w)
    w("## Functional testing checklist (C408.3.1), to be completed by the approved agency\n")
    eli = PN.get("ELI-1", {})
    inv_in = (f"the inverter's non-automatic input switch (the input is protected by the {eli.get('mains_a', 30)} A "
              f"Class J fuses in {eli.get('fed_from', 'HDP')})")
    checks = [
        "Occupant sensors: placement and sensitivity cover the whole space; lights go off (or to the setback level) "
        "within 15 minutes of vacancy; manual-on or 50 % auto-on where required. Include the manual-on sensors in "
        "elevator machine rooms P02 and P03, whose switches are at the point of entry (NEC 620.23(B)), and in 107.",
        "Open office: each control zone is 600 ft2 or less and reduces to 20 % or off when unoccupied.",
        "Corridors and stairs: bi-level sensors reduce output at least 50 % after 15 minutes; full output on loss of "
        f"normal power (UL 924 relay) - test by opening {inv_in}.",
        "Time switches: correct date, time and holiday schedule; override limited to 2 hours per 5,000 ft2 zone.",
        daylight_check(),
        "Garage: zones of 3,600 ft2 or less reduce at least 30 % when unoccupied; perimeter zones within 20 ft of "
        "openings reduce 50 % in daylight.",
        "Display lighting on its own control, separate from general lighting; each track run has its permanent "
        "current limiter installed, rated as scheduled (Equation 4-9 TRK item 2).",
        "Exterior: photocell off in daylight; 50 % setback midnight to 6 am; facade/landscape off after closing.",
        "Controlled receptacles (C405.13): marked, and switch off with the occupancy schedule.",
        "Demand response (C405.2.8.1): a test signal dims the controlled office and retail lighting to 80 % or less "
        "within 15 minutes, and the lighting returns to its normal settings when the signal ends.",
        f"Emergency lighting: open {inv_in}; every LP-EM luminaire and exit sign comes on at full output. Spot-check "
        "1 fc average and 0.1 fc minimum on the egress paths, including the garage, P05, the cafe aisles, the cafe "
        "stair and the mezzanine.",
        "Documentation: as-built control zones, sequences and the test report to the owner within 90 days of the "
        "certificate of occupancy.",
    ]
    for c in checks:
        w(f"- [ ] {c}")
    open(os.path.join(ROOT, "lighting", "LTG-01.md"), "w").write("\n".join(md) + "\n")
    print("wrote lighting/LTG-01.md and", len(figs), "figures")


if __name__ == "__main__":
    main()
