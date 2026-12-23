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
import overhead as OH  # noqa: E402
from annotate import FA_SHAPE  # noqa: E402
from photometry import TYPES  # noqa: E402

ROOT = L.ROOT
LT = json.load(open(os.path.join(ROOT, "data", "lighting.json")))
FIG = os.path.join(ROOT, "lighting", "figures")
os.makedirs(FIG, exist_ok=True)
SP = {s["number"]: s for s in LT["spaces"]}
# what the text calls the spaces of an LPD space type, where it names them all at once
WHERE = {"Parking area, interior": "garage", "Stairwell": "stairs", "Corridor": "corridors"}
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
DL_COL = {"primary": "#d95f02", "secondary": "#1b9e77"}


def daylight_fig(d, fname):
    """Plan figure of the sidelit daylight zones of a space that no lighting plan shows (NYCECC 103.2.2 item 14 wants
    the daylight zones on the floor plans): the room outline, the primary and secondary zones (dashed, as on the
    plans), the glazing with its head height H, the luminaires by daylight channel and the photosensors."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.path import Path
    num = d["number"]
    loops = L.loops_xy(num)
    xs_all = [p[0] for lp in loops for p in lp]
    ys_all = [p[1] for lp in loops for p in lp]
    m = 5.0
    x0, x1, y0, y1 = min(xs_all) - m, max(xs_all) + m, min(ys_all) - m, max(ys_all) + m
    fig, ax = plt.subplots(figsize=(11, min(11.0, max(4.0, 9.5 * (y1 - y0) / (x1 - x0))) + 2.2))
    paths = [Path(lp) for lp in loops]
    for lp in loops:
        ax.plot([p[0] for p in lp] + [lp[0][0]], [p[1] for p in lp] + [lp[0][1]], color="k", lw=1)
    for rg in d["regions"]:
        kind = rg["label"][0].lower()
        for lp in rg["loops"]:
            xs = [p[0] for p in lp] + [lp[0][0]]
            ys = [p[1] for p in lp] + [lp[0][1]]
            ax.fill(xs, ys, color=DL_COL[kind], alpha=0.16, lw=0)
            ax.plot(xs, ys, color=DL_COL[kind], lw=0.9, ls="--")
    heads = {}
    for gz in d["glazing"]:
        k = (tuple(round(v, 1) for v in gz["a"]), tuple(round(v, 1) for v in gz["b"]))
        h, c = heads.get(k, (0.0, False))
        heads[k] = (max(h, gz["H"]), c or gz["counts"])
    for (a, b), (h, counts) in heads.items():
        col = "#1f5fbf" if counts else "#999999"
        ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=3.5 if counts else 2, solid_capstyle="butt")
        # the head height outside the glazing, away from the room
        ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        nx, ny = -(b[1] - a[1]) / ln, (b[0] - a[0]) / ln
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if any(p.contains_point((mx + 2 * nx, my + 2 * ny)) for p in paths):
            nx, ny = -nx, -ny
        ax.text(mx + 2.2 * nx, my + 2.2 * ny, f"H {h:.1f}" + ("" if counts else " (not counted)"), fontsize=6.5,
                ha="center", va="center", color=col)
    pts = SP[num]["points"]
    ch_of = {i: c for c in d["channels"] for i in c["lums"]}
    for i, (x, y) in enumerate(pts):
        c = ch_of.get(i)
        if c is None:
            ax.scatter([x], [y], marker="o", facecolor="none", edgecolor="#777777", s=36, zorder=3)
        else:
            ax.scatter([x], [y], marker="o", color=DL_COL[c["kind"]], s=36, zorder=3)
            ax.text(x, y - 1.1, c["id"], fontsize=5.5, ha="center", va="top", color=DL_COL[c["kind"]], zorder=3)
    for ps in d["sensors"]:
        ax.scatter([ps["x"]], [ps["y"]], marker="o", facecolor="white", edgecolor="k", s=130, zorder=4)
        ax.text(ps["x"], ps["y"], "P", fontsize=7, ha="center", va="center", zorder=5)
        ax.text(ps["x"] + 1.2, ps["y"] - 0.9, f"PS {ps['channel']}, +{ps['mount_ft']:.1f} ft", fontsize=6.5,
                ha="left", va="top", zorder=5, bbox=dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.85))
    hd = [Patch(facecolor=DL_COL["primary"], alpha=0.3, edgecolor=DL_COL["primary"], ls="--",
                label="primary sidelit zone"),
          Patch(facecolor=DL_COL["secondary"], alpha=0.3, edgecolor=DL_COL["secondary"], ls="--",
                label="secondary sidelit zone"),
          Line2D([], [], color="#1f5fbf", lw=3.5, label="glazing that counts, H = head height above the floor, ft")]
    if any(not c for _, c in heads.values()):
        hd.append(Line2D([], [], color="#999999", lw=2, label="glazing that does not count"))
    hd += [Line2D([], [], marker="o", ls="", color=DL_COL["primary"], label=f"type {d['type']} on a primary channel"),
           Line2D([], [], marker="o", ls="", color=DL_COL["secondary"],
                  label=f"type {d['type']} on a secondary channel"),
           Line2D([], [], marker="o", ls="", markerfacecolor="none", markeredgecolor="#777777",
                  label=f"type {d['type']}, no daylight channel"),
           Line2D([], [], marker="o", ls="", markerfacecolor="white", markeredgecolor="k", markersize=9,
                  label="PS photosensor: channel, mounting height above the level")]
    ax.legend(handles=hd, loc="upper center", bbox_to_anchor=(0.5, 0.0), borderaxespad=4.5, ncol=2, fontsize=7.5,
              frameon=False)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_xlabel("model x, ft")
    ax.set_ylabel("model y, ft")
    ax.set_title(f"{num} {d['name']} ({d['level']}): sidelit daylight zones, channels and photosensors\n{NOTE}",
                 fontsize=10)
    fig.savefig(os.path.join(FIG, fname), dpi=130, bbox_inches="tight")
    plt.close(fig)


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
    lz = L.LEVEL_Z
    fl = []
    for d in dl:
        if abs(d["floor_elev"] - lz[d["level"]]) < 0.05:
            continue
        base = L.daylight.room_base(L.ROOMS[d["number"]], L.LEVEL_ELEV)
        if abs(d["floor_elev"] - base) > 0.05:
            fl.append(f"{d['number']} {d['name']}, {d['floor_elev']:+.2f} ft, the floor at its glazing (part of the "
                      f"room steps down to its base, {base:+.2f} ft)")
        else:
            fl.append(f"{d['number']} {d['name']}, {d['floor_elev']:+.2f} ft (room on {d['level']}, "
                      f"{lz[d['level']]:+.2f} ft, with its base offset)")
    if fl:
        w("H is measured from the floor of the space, not from its level: " + "; ".join(fl) + ".\n")
    up = [d for d in dl if d.get("above_first") and d["status"] != "no zone"]
    if up:
        many = len(up) > 1
        w("Exception 2 (sidelit zones on the first floor above grade in Groups A-2 and M) is applied to the "
          "street-level spaces on the L1 levels only. " + ", ".join(
              f"{d['number']} {d['name']} (Group {d['occupancy']}, floor {d['floor_elev']:+.1f} ft)" for d in up)
          + f" {'are' if many else 'is'} on a floor above the street level and {'are' if many else 'is'} not taken "
          "as the first floor above grade, so the thresholds apply (the conservative reading: control that might "
          "not be required is always allowed).\n")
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
        one = [d["number"] for d in req if {c["kind"] for c in d["channels"]} == {"primary"}]
        under = [(d["number"], ps) for d in req for ps in d["sensors"] if ps.get("under")]
        w("Where control is required, the luminaires in the primary zone are on their own dimming channel, separate "
          "from those in the secondary zone (C405.2.4.1 item 2)"
          + (f"; the secondary zone of {', '.join(one)} holds no luminaires, so "
             f"{'they have' if len(one) > 1 else 'it has'} a primary channel only" if one else "")
          + ". Each channel has a ceiling photosensor (PS) in the zone it controls, clear of the luminaires, the "
          "occupancy sensors and the walls, nearest the middle of the channel's luminaires. It is on the ceiling of "
          "its space, as the occupancy sensors are: the ceiling the model has over its spot, else the underside of "
          "the deck or slab over it, between the beams and joists, clear of the linked ducts and pipes (Mounting "
          "heights)"
          + (" (" + "; ".join(f"{ps['channel']}: +{ps['mount_ft']:.2f} ft above its level, its top at "
                              f"{ps['under']}" for n, ps in under) + ")" if under else "")
          + ". The channels dim continuously to 15 % of full output or lower and switch off (items 5 and 6). Only "
          "authorized personnel can calibrate them, from within the space, through the password-protected setup of "
          "the networked room controller at the LV station, which has ready access (items 3 and 4). Once the "
          "occupancy sensors have set the unoccupied level, daylight control goes on adjusting but does not raise the "
          "lighting above it (item 7).\n")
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
    offd = sorted((d for d in zoned if d["number"] not in plans), key=lambda d: d["number"])
    off = [d["number"] for d in offd]
    if off:
        many = len(off) > 1
        out.append(f"{and_(off)} {'are' if many else 'is'} on no lighting plan in this set: the plan "
                   f"figure{'s' if many else ''} below show{'' if many else 's'} {'their' if many else 'its'} zones, "
                   "the glazing and its head height H, the luminaires by channel and the photosensors, as the plans "
                   "would (NYCECC 103.2.2 item 14).")
    if out:
        w(" ".join(out) + "\n")
    for d in offd:
        f = f"LTG-daylight-{d['number']}.png"
        daylight_fig(d, f)
        w(f"![{f}](figures/{f})\n")


def _span(vals):
    """'a' or 'a to b' (2 decimals) of heights or elevations."""
    lo, hi = min(vals), max(vals)
    return f"{lo:.2f}" if hi - lo < 0.005 else f"{lo:.2f} to {hi:.2f}"


def _and(xs):
    """'a', 'a and b' or 'a, b and c'."""
    return " and ".join([", ".join(xs[:-1]), xs[-1]] if len(xs) > 1 else xs)


def whole_floor_text():
    """The average of the open-plan offices over their whole floor, beside the average of the calculation grid, which
    leaves out the strip along the walls (lighting.GRID_STEPS)."""
    rows = []
    for s in LT["spaces"]:
        if s["space"] != "Office, open plan":
            continue
        loops, r = L.loops_xy(s["number"]), L.ROOMS[s["number"]]
        args = (loops, s["points"], s["type"], s["mount_ft"], s["workplane_ft"], r["area"], r["perimeter"],
                s["to_deck"]["cavity_ft"])
        kw = dict(zs=[m["h"] for m in s["mounts"]], rho=tuple(s["to_deck"]["rho"]))
        assert abs(float(np.mean(L.evaluate(*args, **kw)[0])) - s["avg_fc"]) < 0.06, f"{s['number']}: not the table's"
        whole = float(np.mean(L.evaluate(*args, grid=L.grid_pts(loops, 0.5, 0.0), **kw)[0]))
        rows.append((s["number"], s["avg_fc"], whole))
    return (f"The averages are of the calculation grid, which leaves out the {L.GRID_STEPS[0][1]:g} ft along the walls, "
            "the darkest part of a room. Over the whole floor, by the same calculation on a 0.5 ft grid, the open-plan "
            f"offices {_and([n for n, _, _ in rows])} average {_and([f'{w:.0f}' for _, _, w in rows])} fc, against "
            f"{_and([f'{a:.0f}' for _, a, _ in rows])} fc on the grid.")


def _set_by(how, mts):
    """What sets the height of the luminaires of a row that are not at their design height, and how they meet it: what
    is over them, or the linked MEP (mep_dz: hung that much lower, MEP_CLEAR under a duct or pipe; lighting.py
    mep_hang, accent)."""
    lim = Counter((m["lim"], round(m.get("mep_dz", 0.0), 2)) for m in mts if m["lim"])
    parts = []
    for (what, dz), n in sorted(lim.items()):
        ceiling = what.startswith("ceiling ")
        if dz > 0:
            parts.append(f"{n}{' heads: run' if how == 'track' else ':'} {dz:.2f} ft lower, "
                         f"{OH.MEP_CLEAR * 12:.0f} in under {what}")
        elif how == "pendant":
            parts.append(f"{n}: stem shortened, top at {what}")
        elif how in ("recessed", "surface"):
            parts.append(f"{n}: {'in' if how == 'recessed' else 'on'} {what}" if ceiling else
                         f"{n}: {'ceiling plane' if how == 'recessed' else 'top'} at {what}")
        elif what.startswith("moved ") or what.startswith("over "):
            parts.append(f"{n}: {what}")
        elif how == "track":
            parts.append(f"{n} heads: run lowered, top at {what}")
        else:
            parts.append(f"{n}: top at {what}")
    return "; ".join(parts) or "-"


def _placed():
    pj = os.path.join(ROOT, "data", "place.json")
    return {e["key"]: e for e in json.load(open(pj))["elements"]} if os.path.exists(pj) else {}


def as_placed(rows, keys, placed):
    """The mounting rows of lighting.json (floor, h, lim) at the height each element has in data/place.json: where a
    coordination move of data/nudges.json (the clash check, COORD-01) raised or lowered it, its height above the same
    floor changes by that much and the move is what sets it."""
    out = []
    for r, k in zip(rows, keys):
        e, n = placed.get(k), L.NUDGE.get(k)
        dz = 0.0 if e is None or not n or not n["d"][2] else \
            L.LEVEL_Z[e["level"]] + e["off"] - (L.LEVEL_Z[r["level"]] + r["off"])
        out.append(dict(r, h=r["h"] + dz, lim=f"moved {dz:+.2f} ft by the clash check (COORD-01)") if abs(dz) > 0.005
                   else r)
    return out


UNIT_ON = {"ceiling": "on a ceiling of the model", "structure": "on the deck or slab, open to the structure",
           "pendant": "pendant, in the two-story spaces"}


def unit_mounts(placed):
    """(units, {kind: mounts}) of the dwelling unit luminaires as place.py placed them (data/place.json), by what each
    is on (lighting.json units 'on', lighting.py unit_mount): kind "ceiling" (a furred ceiling of the model),
    "structure" (the deck or slab between the joists) or "pendant" (a two-story space): each one's floor (the floor
    place.py measures it from: lighting.floor_ref, then a raised floor), height above it and what sets it where its
    top is at what is over it."""
    on = {f"unit_ltg:{u['number']}:{i}": o for u in LT["units"] for i, o in enumerate(u.get("on", []))}
    units, mts = set(), {}
    for k, e in placed.items():
        if not k.startswith("unit_ltg:"):
            continue
        units.add(k.split(":")[1])
        tag = e["type"].replace("Type ", "")
        z = L.LEVEL_Z[e["level"]] + e["off"]
        fz, _ = OH.floor_at(e["x"], e["y"], L.floor_ref(e["level"], e["x"], e["y"]))
        head, what = OH.head_at(e["x"], e["y"], fz, OH.foot(e["x"], e["y"], e["rot"], L.local_rect(e)))
        at = head is not None and abs(z + L.LUM[tag]["D"] - head) < 0.02
        o = on.get(k, "")
        kind = "pendant" if o.startswith("pendant") else "ceiling" if o.startswith("ceiling ") else "structure"
        mts.setdefault(kind, []).append(dict(floor=fz, h=z - fz, lim=what if at else ""))
    return sorted(units), mts


def ceiling_devices(placed):
    """({device kind: [heights above the floor under each]} of the ceiling fire alarm devices and ceiling sensors as
    place.py placed them, the top of each body; {kind: [center heights]} of the CO detectors and their visual
    appliances, which are on walls (params wall)) from data/place.json."""
    kinds = {"SD": "spot smoke detectors", "HD": "spot heat detectors", "SCO": "smoke/CO alarms",
             "Occupancy sensor": "occupancy sensors", "Photosensor": "photosensors"}
    walls = {"CO": "CO detectors", "STA": "CO visual appliances"}
    out, wall = {}, {}
    for k, e in placed.items():
        if e["cat"] not in ("fa", "control") or e["type"] not in kinds and e["type"] not in walls:
            continue
        depth = OH.FA_DEPTH[FA_SHAPE.get(e["type"], "round")] if e["cat"] == "fa" else OH.CONTROL_DEPTH
        ref = L.floor_ref(e["level"], e["x"], e["y"])
        if e["params"].get("encl") in L.pockets():
            # a device of a room with no room element (params encl: the toilet rooms of retail 108, 3'-6" below their
            # level) is measured from that room's floor, the floor of the room its door opens from, as place.py
            # room_floor places it; floor_ref takes the level there, as the toilet rooms are in no room of the model
            ref = L.pockets()[e["params"]["encl"]]["floor"]
        elif e["type"] in walls and e["params"].get("room") in L.ROOMS:
            # a further STA of a room (place.py cover_rooms, params room) is measured from the floor of its room, which
            # the toilet rooms off it share, as place.py co_floor does: the toilet rooms of retail 108 are in no room of
            # its level, and floor_ref would take the level, 3'-6" over their floor
            ref = L.daylight.room_base(L.ROOMS[e["params"]["room"]], L.LEVEL_ELEV)
        fz, _ = OH.floor_at(e["x"], e["y"], ref)
        if e["type"] in walls:
            wall.setdefault(walls[e["type"]], []).append(L.LEVEL_Z[e["level"]] + e["off"] + depth / 2 - fz)
        elif not e["params"].get("wall"):
            out.setdefault(kinds[e["type"]], []).append(L.LEVEL_Z[e["level"]] + e["off"] + depth - fz)
    return out, wall


def deck_fc(grp):
    """(average, minimum) fc of an exterior group of ceiling luminaires (lighting.json exterior) on the floor under
    them, each luminaire at its mounted height, point by point on the 2 ft grid of the room; direct light only, as
    nothing outdoors reflects much back. None where the group has none."""
    ext = LT["exterior"]
    pts, mts = ext["points"].get(grp) or [], ext["mounts"].get(grp) or []
    num, tag, _ = L.EXT_MOUNT[grp]
    if not pts or L.mode(tag) not in L.ON_CEILING:
        return None
    base = L.daylight.room_base(L.ROOMS[num], L.LEVEL_Z)
    X, Y = L.grid_pts(L.loops_xy(num), 2.0, 2.0)
    lums = [dict(x=x, y=y, z=m["floor"] + m["h"] - base, ies=L.ies_path(tag), rot=0.0, llf=L.LLF)
            for (x, y), m in zip(pts, mts)]
    E = L.illum.direct(X, Y, lums, OH.floors_at(X, Y, base) - base)
    return float(E.mean()), float(E.min())


def mep_section(w, placed):
    """Clear of the linked HVAC and plumbing (lighting.py, overhead.py MEP; place.py checks it): the rule, and every
    luminaire moved or hung lower for it (lighting.json spaces, accent and units 'mep'; the rows of the stairs, exit
    signs, sconces and exterior groups with mep_dz) and every ceiling device or high box moved for it (place.json
    mep_moves)."""
    clear = f"{OH.MEP_CLEAR * 12:.0f} in"
    # exit doors the linked MEP hangs in front of below the head (lighting.py door_mep): an RFI each in COORD-01
    infront = [s["mark"] for s in LT["exit_signs"] if s.get("door_mep")]
    w("\n### Clear of the linked HVAC and plumbing\n")
    w("The ducts, pipes, fittings, air terminals, plumbing fixtures and equipment of the linked HVAC and plumbing "
      "models (data/export_mep.json; a sloped or diagonal run by its centerline and thickness, not its box) are in "
      f"the layout. No luminaire's body comes within {clear} of one: a hung luminaire (pendant, chain-hung) or a wall "
      f"one (exit sign, sconce, the stair type on its wall) goes lower, by up to {L.HANG_DROP * 12:.0f} in, never with "
      f"its bottom under {L.HEADROOM:.0f} ft over its floor (BC 1003.3.1: 84 in headroom over any walking surface; the "
      "80 in of 1003.3.3 limits how far an object projects, not the headroom), and an exit sign never under the head "
      "of its door's frame, where it would hang in front of the opening: where no height down to the head clears the "
      "MEP, the sign goes higher over the door, up to what is over it, or else off the wall, hung from the structure "
      "and still centred on the door (Mounting heights)" +
      ((f"; where a duct or pipe itself hangs in front of an exit door below its head (door"
        f"{'s' if len(infront) > 1 else ''} {', '.join(infront)}), COORD-01 asks its trade to raise it over the head")
       if infront else "") +
      "; a luminaire of a space that no such height clears moves in "
      f"plan to the nearest clear spot within {L.MEP_REACH:.0f} ft, out of the walls, inside its room and clear of the "
      "hood, and a sconce to the next spot along its wall beside its door; a surface or recessed one, which has no "
      "other height, only moves; a track head slides along its run, the run moves across its line by up to "
      f"{L.TRACK_SHIFT:.0f} ft to keep its height, and only where no such line does it hang lower on its stems, down "
      f"to {L.HEADROOM:.0f} ft. The ceiling devices (detectors, alarms, "
      f"sensors) move up to {OH.SHIFT:.0f} ft to a clear spot of the deck or ceiling, as they do off a beam or joist; "
      f"a box or device {OH.MEP_HIGH:.0f} ft or more above its floor moves up to 3 ft (along its wall where it is on "
      "one), and a lower one the same way where its body is in a duct, pipe or fitting (a receptacle in a sink base "
      "stays among the sink's connections, as designed); the sign outlets and show-window receptacles are set clear "
      "where devices.py places them, the wall CO "
      "devices where place.py does. calcs/place.py then checks every placed element against every linked MEP body "
      f"and stops the build if one is in a duct or pipe, or if a luminaire, a ceiling device or an element "
      f"{OH.MEP_HIGH:.0f} ft or more above its floor is within {clear} of one. The photometry takes each luminaire "
      "where it ends up. Supports go to the structure beside the ducts, never to a duct or pipe (26 51 00 3.1).\n")
    rows = [(m["key"], m["frm"], m["to"], m["dz"], m["h"], m["off"], m["under"])
            for grp in ("spaces", "accent", "units") for s in LT[grp] for m in s.get("mep", [])]
    named = [(f"stair {s['number']} {p['level']}", p) for s in LT["stairs"] for p in s["points"]] + \
        [(f"exit sign {m.get('mark', '')}".strip(), m) for m in LT["exit_signs"]] + \
        [(f"sconce {m.get('mark', '')}".strip(), m) for i in LT["exterior"]["items"]
         for m in i.get("sconces") or []] + \
        [(f"exterior {g}", m) for g, ms in LT["exterior"]["mounts"].items() for m in ms]
    for name, m in named:
        # a wall luminaire hangs lower (mep_dz); a sconce slides along its wall off a wall air terminal (mep, frm)
        if m.get("mep_dz") or m.get("mep"):
            xy = [m["x"], m["y"]] if "x" in m else None
            rows.append((name, m.get("frm", xy), xy, m.get("mep_dz", 0.0), m["h"], m.get("mep", ""),
                         m["lim"] if m.get("mep_dz") else ""))
    if rows:
        w(f"| Luminaire | From (x, y ft) | To | Lower, ft | Mounted, ft above the floor | Moved off | Hangs {clear} "
          "under |")
        w("|---|---|---|---:|---:|---|---|")
        for k, frm, to, dz, h, off, under in rows:
            xy = (lambda p: "-" if p is None else f"{p[0]:.2f}, {p[1]:.2f}")
            w(f"| {k} | {xy(frm)} | {'in place' if frm == to else xy(to)} | {dz:.2f} | {h:.2f} | {off or '-'} | "
              f"{under or '-'} |")
        w("")
    pj = os.path.join(ROOT, "data", "place.json")
    dev = json.load(open(pj)).get("mep_moves", []) if os.path.exists(pj) else []
    w(f"{len(rows)} luminaires moved or hang lower for it" +
      ("; ceiling devices and boxes moved off it: " + "; ".join(
          f"{m['key']} ({placed.get(m['key'], {}).get('type', '')}, {m['dx']:+.2f}, {m['dy']:+.2f} ft, off {m['what']})"
          for m in dev) if dev else "; no ceiling device or box needed to move for it") + ".\n")


def mounting_section(w):
    """Mounting heights (lighting.py mount, calcs/overhead.py): the rule, and the heights of every space, stair, track,
    exterior group, the exit signs, the sconces and the unit luminaires (a range where they vary), with what sets them
    where that is not the design height."""
    placed = _placed()
    w("\n## Mounting heights\n")
    rec = sorted(k for k, t in TYPES.items() if t["mount"] == "recessed")
    pend = sorted(k for k, t in TYPES.items() if t["mount"] == "pendant")
    # the chain-hung types and the spaces that have them (lighting.py SPACES), the rooms in level order
    chain = {}
    for sp in LT["spaces"]:
        if TYPES[sp["type"]]["mount"] == "chain-hung":
            chain.setdefault(sp["type"], []).append(sp)
    # the corridors' luminaire type (on the corridor ceilings) and the stairs' (on their walls)
    cor = sorted({sp[1] for sp in L.SPACES.values() if sp[0] == "Corridor"})
    stair = sorted({s["type"] for s in LT["stairs"]})
    chain = "; ".join(f"type {t}: " + _and([sp["number"] for sp in sorted(
        ss, key=lambda sp: (L.LEVEL_ELEV[sp["level"]], sp["number"]))]) for t, ss in sorted(chain.items()))
    # the rooms lit from their wall (lighting.py POCKET_ROOMS wall: service passage 102A) and those open to the
    # structure (computed to the deck)
    wallp = [f"{sp['name'].lower()} {sp['number']}" for sp in LT["spaces"] if (sp.get("pocket") or {}).get("wall")]
    opened = [sp["number"] for sp in LT["spaces"] if sp.get("to_deck")]
    w("Each luminaire is mounted as its type's mounting says (E-601), at its design height above the floor under it "
      "where the space is tall enough, and otherwise at what is over it, and none is in the air. The floor under a "
      "luminaire is its room's floor (the level plus the room's Base "
      "Offset), or the slab under it where the floor is raised above that (the terrazzo of lobby 106, the storefront "
      "floor of retail 108, the beds of the green roof, the seating steps of the bandstand). What is over it is the "
      "lowest of: the underside of the next floor, roof or structural deck whose outline takes in the luminaire, a "
      "ceiling of its story whose extent does (the export gives a ceiling as its box: a ceiling whose box takes in "
      "whole rooms, as the corridor ceilings of L2 to L5 do, extends over those rooms only, not over the units beside "
      "them; over an outdoor space, a ceiling of any level: the Exterior Soffit of the floors over covered dining "
      "103), and the beams and joists over it, their depths from the framing type "
      "names (AISC W and C shapes, SJI joist designations; a beam that carries joists sits 2.5 in below their top "
      f"chord). A surface type is on a surface. In the corridors of L2 to L5, type {_and(cor)} is on the ceiling the "
      "model has over the corridor, each luminaire wholly under it (lighting.py stops the build if one is not); in "
      f"the stairs type {_and(stair)} is on the wall (below)"
      + (f", as it is in {_and(wallp)}, at the stairs' height on its longer wall" if wallp else "") +
      ". The dwelling unit type L is on the furred ceiling of the "
      "unit where it is wholly under "
      "one, else on the structure, the top of its body at the underside of the deck or slab between the joists or at "
      "the bottom of a beam: one that falls on a joist line, or on the edge of a furred ceiling, moves up to 3 ft, "
      "wholly under the ceiling or onto the deck beside the joist, as the ceiling devices do. In the two-story spaces "
      "of the loft units, "
      f"where the roof deck is more than {L.UNIT_PENDANT:.0f} ft over the floor, type L hangs as a pendant "
      f"{L.UNIT_MH:.1f} ft above the floor (E-601: surface/pendant). A recessed type ({_and(rec)}) is only in a "
      "ceiling the model has over it, its face at the ceiling and its body above it, higher or lower than its design "
      "height. Every room the model gives no ceiling over most of its floor is open to the structure, as the architect "
      f"shows it ({_and(opened)}): no ceiling is added for the lighting. The garage and the back-of-house rooms have their chain-hung type ({chain}), on chain from the "
      f"structure to its design height (E-601: chain-hung), the pendants ({_and(pend)}) hang on aircraft cable at "
      "theirs (the kitchen's type D2 among them: Cafe kitchen 102, below) and the track (E) at its height, each with "
      "its top no higher than what is over it, a pendant's cable shortened until the top of the body is at the "
      "underside, and each clear of the linked ducts and pipes (Clear of the linked HVAC and plumbing, below). A "
      "track run is one height: it is "
      "split where what is "
      "over its line steps by more than 2 ft, each part with its own current limiter. The stair luminaires and the "
      "sconces keep their design heights on their walls, "
      "except where the clash check moved one or the linked MEP sets one lower. An exit sign is centred on its door "
      f"with its bottom {L.SIGN_MOUNT:.1f} ft above the floor, or {L.SIGN_GAP * 12:.0f} in over the head of the door's "
      "frame where the door is taller (the 96 and 108 in doors and the storefront doors), and never under that head; "
      "where what is over it leaves no room there it moves off the wall into the room, hung from the structure. The "
      "heights are measured from the "
      "floor under each luminaire; "
      "calcs/place.py turns them into offsets from the Revit level each one is placed on. The illuminance and egress "
      "results take each luminaire at its own height and each grid point on the floor under it.\n")
    cl = {f["kind"]: f["cl_in"] for f in json.load(open(os.path.join(ROOT, "data", "devices.json")))["fire_alarm"]
          if f.get("cl_in")}
    w("The ceiling devices (spot smoke and heat detectors, the dwelling unit smoke/CO alarms, occupancy sensors, "
      "photosensors) are on the ceiling of their room, the top of the device at it: the ceiling of the model wholly "
      "over them where there is one; else the structure, the underside of the deck or slab "
      "over them between the beams and joists: an open-web joist is not a ceiling, and a device that falls on a beam "
      "or joist line moves up to 3 ft to the deck beside it (NFPA 72 17.7.3.2.4, which 29.8.3.4(11) applies to smoke "
      "alarms); one within 2 in of a linked duct, pipe or terminal moves the same way (below). A room open to the "
      "structure has its devices on the structure. In "
      "a dwelling unit the smoke/CO alarm is on the furred ceiling over it where there is one, else on the deck or "
      f"slab; in the two-story units ({', '.join(sorted(D.LOFTS))}) the lower story's alarm is on the ceiling or deck "
      "under the loft, not on the roof deck high over the two-story space, and the loft story's is on the ceiling or "
      "deck over the loft floor (E-301 note 6). The CO detectors and their amber visual appliances are on walls, the "
      f"detector {cl.get('CO')} in and the visual appliance {cl.get('STA')} in above the floor to their centers, its "
      "lens 80 to 96 in (E-301 note 7, E-701.2); the other fire alarm devices are at their wall heights, under the "
      "room's ceiling. calcs/place.py checks every luminaire, sensor and fire alarm device it places against the floor "
      "under it and what is over it, every ceiling device and surface luminaire against the ceiling of its room, and "
      "the wall CO devices against their wall and heights, and stops the build if one is below its floor, reaches "
      "above what is over it, or has its top anywhere but a ceiling of the model or the structure "
      "(in the air, on the deck against a joist chord, or at the edge of a ceiling with part of its body beside it), "
      "or is a recessed luminaire whose face is at the edge of a ceiling of the model.\n")
    w("| Luminaires | Type, mounting | Qty | Design height, ft | Mounted, ft above the floor under each | "
      "Floor under, elevation ft | Not at the design height: what sets it |")
    w("|---|---|---:|---:|---:|---:|---|")

    def row(name, tag, design, mts, how=None):
        how = how or TYPES[tag]["mount"]
        w(f"| {name} | {tag}, {how} | {len(mts)} | {'-' if design is None else f'{design:.2f}'} | "
          f"{_span([m['h'] for m in mts])} | {_span([m['floor'] for m in mts])} | {_set_by(L.mode(tag), mts)} |")
    for s in LT["spaces"]:
        row(f"{s['number']} {s['name']}", s["type"], s["mount_ft"], s["mounts"],
            "on the wall" if (s.get("pocket") or {}).get("wall") else None)
    for s in LT["stairs"]:
        row(f"{s['number']} {s['name']}", s["type"], L.STAIR_MOUNT,
            as_placed(s["points"], [f"stair:{s['number']}:{p['level']}:{p['i']}" for p in s["points"]], placed),
            "on the wall")
    for a in LT["accent"]:
        row(f"{a['number']} display track, {len(a['runs'])} run{'s' if len(a['runs']) > 1 else ''}", a["type"],
            a["mount_ft"], a["mounts"])
    ext = LT["exterior"]
    for grp, mts in ext["mounts"].items():
        num, tag, h = L.EXT_MOUNT[grp]
        name = next((i["area"] for i in ext["items"] if num in i["area"]), num)
        row(name, tag, h, mts)
    row(f"Exit signs over their doors (bottom above the sill; {L.SIGN_GAP * 12:.0f} in over the frame of a taller "
        "door)", "X", L.SIGN_MOUNT,
        as_placed(LT["exit_signs"], [f"exit:{k}" for k in range(len(LT["exit_signs"]))], placed), "over the door")
    sc = next((i for i in ext["items"] if i.get("sconces")), None)
    if sc:
        row("Sconces at the exterior exit doors (bottom above the sill)", "K", L.SCONCE_MOUNT,
            as_placed(sc["sconces"], [f"ext:ent:{k}" for k in range(len(sc["sconces"]))], placed))
    units, umts = unit_mounts(placed)
    for kind in ("ceiling", "structure", "pendant"):
        if umts.get(kind):
            row(f"Dwelling units {units[0]} to {units[-1]}, {UNIT_ON[kind]}", "L",
                L.UNIT_MH if kind == "pendant" else None, umts[kind])
    dk = deck_fc("canopy")
    w("\nCovered dining 103 is lit by type B downlights recessed in the Exterior Soffit of the floors over it, "
      f"{_span([m['h'] for m in ext['mounts'].get('canopy', [])])} ft over its deck"
      + (f", {dk[0]:.1f} fc average and {dk[1]:.1f} fc minimum on the deck (direct light only, light loss factor "
         f"{L.LLF})" if dk else "") + "; the bandstand R101 by type J bollards around its seating steps and stage, "
      "3 ft in from its edge. Nothing hangs from the bandstand canopy, which the linked model gives only as the "
      "bounding boxes of the canopy and its ribs. The exit sign and sconce heights are to the bottom of the body; "
      "E-701 gives their centerlines.\n")
    dev, wall = ceiling_devices(placed)
    if dev:
        w("Ceiling devices as placed, top of the device in ft above the floor under it: " +
          "; ".join(f"{k} {_span(v)}" for k, v in sorted(dev.items())) +
          ("; on walls, center of the device in ft above the floor under it: " +
           "; ".join(f"{k} {_span(v)}" for k, v in sorted(wall.items())) if wall else "") +
          ". The occupancy sensors and photosensors "
          "are types listed for the height they are mounted at: each occupancy sensor covers its zone from that "
          "height (in the open offices a zone of 600 ft2 or less), and each photosensor is aimed down at the work "
          "surface of its daylight zone, away from the glazing.\n")
    mep_section(w, placed)


def kitchen_section(w):
    """Cafe kitchen 102, lit as a kitchen (lighting.py KITCHEN, KITCHEN_ZONES, HOOD; lighting.json spaces 'kitchen'):
    NYC Health Code Article 81 zone by zone, the type and how it hangs, the hood over the cook line with its own
    lights, the lighting power, the exposed structure the results take (lighting.OPEN_RHO: unpainted, so they do not
    depend on its finish) and the RFI on that finish (lighting.KITCHEN_RFI, COORD-01)."""
    sp = SP[L.KITCHEN]
    k = sp["kitchen"]
    t = TYPES[sp["type"]]
    rows = Counter(round(p[1], 2) for p in sp["points"])
    hood = k["hood"]
    w(f"### Cafe kitchen {sp['number']} (NYC Health Code Article 81)\n")
    deck = sp["to_deck"]
    w(f"Cafe kitchen {sp['number']} is lit as a kitchen, zone by zone, to NYC Health Code 81.19(a): at least 50 fc at "
      "the surfaces where food workers prepare food and work with utensils or equipment (81.19(a)(1)), taken as every "
      "counter and work table of the plan at 3.0 ft above the floor but the pot sink, so the prep tables are among "
      "them; and at least 20 fc 30 in above the floor where hands and wares are washed and equipment and utensils are "
      "stored (81.19(a)(2)), taken as the pot sink (ware washing) and the rest of the kitchen, so the light is there "
      f"wherever the equipment layout puts the dishwasher, the sinks and the reach-ins. Type {sp['type']} "
      f"({sp['count']}, {t['lm']} lm, {t['w']} "
      "W) is the vapor-tight linear 4 ft of the garage and the back-of-house rooms without the integral sensor: "
      "gasketed and enclosed for a wet location, its LEDs behind an impact-resistant lens closed by end caps, so that "
      "nothing can break and fall onto food or food-contact surfaces (81.19(b): shielded and encased, with end caps), "
      "listed to NSF/ANSI 2, its housing smooth and easily cleanable (81.17(e)(3)). It hangs on stainless-steel "
      "aircraft cable, not chain, whose links and hooks hold grease, from the structure under the ductwork, "
      f"{sp['mount_ft']:.2f} ft above the floor, in {len(rows)} rows over the front edges of the counters, where a "
      "cook stands (" + ", ".join(f"{n} at y {y:.2f}" for y, n in sorted(rows.items(), reverse=True)) + "), each "
      "clear of the linked ducts and pipes. The room is open to the structure as the architect shows it. The results "
      "below take the exposed deck, joists, ducts and pipes over it as they come, unpainted: "
      f"{deck['rho'][0] * 100:.0f} % reflectance (walls {deck['rho'][1] * 100:.0f} %, floor "
      f"{deck['rho'][2] * 100:.0f} %), the reflected light taken over the whole {deck['cavity_ft']:.2f} ft to the "
      "deck, not 1 ft over the luminaires as under a ceiling. Any finish the Health Code allows over them is light "
      f"colored (81.17(e)(2)) and only adds light, so the 81.19(a) results do not depend on it; {L.KITCHEN_RFI} asks "
      "the architect for that finish (COORD-01), and the luminaires hang under the ductwork either way.\n")
    w(f"The cook line (K1 to K4) is under the Type I hood over the whole west alcove (x {hood[0]:.2f} to "
      f"{hood[2]:.2f}, y {hood[1]:.2f} to {hood[3]:.2f}; drawn on E-202.4). Its own lights light the cook line, and "
      "the documents require of them (E-102 kitchen note, 26 51 00 3.1): by the hood manufacturer and listed with the "
      "hood for use in it, shielded and encased (81.19(b)), at least 50 fc at the cooking surfaces of K1 to K4 "
      "(81.19(a)(1)), with their photometry in the hood submittal. "
      f"No general luminaire's body is within {k['hood_clear']:.1f} ft of the hood (the nearest is "
      f"{k['hood_gap']:.1f} ft from it), and the hood area is left out of the calculation below. The hood lights are "
      "part of the listed hood, installed by its manufacturer, so they are not in the connected lighting power "
      "(NYCECC C405.3.1 item 8). The calculation takes each luminaire at the middle of its body, turned as it is "
      "placed, at its own height, the full-height core partition blocking the light (a counter on one side of it is "
      "lit by its own row), on a 0.5 ft grid 0.25 ft in from the edges of each counter at its work plane and over "
      "the rest of the kitchen, off the counters and the hood, at 30 in; light loss factor "
      f"{LT['llf']}, plus the interreflected component of the Method taken to the deck, as above.\n")
    w("| Work zone | Work plane, ft | Required, fc | Points | Avg fc | Min fc | Max fc | Max/min | Result |")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for z in k["zones"]:
        w(f"| {z['name']} | {z['wp']:.1f} | {z['need']:.0f} (81.19(a)({1 if z['need'] >= 50 else 2})) | {z['n']} "
          f"| {z['avg']} | {z['min']} | {z['max']} | {z['max_min']} | {'complies' if z['ok'] else 'FAILS'} |")
    w(f"\nThe whole room, off the hood, on the 2 ft grid of the other spaces at 3.0 ft: {sp['avg_fc']} fc average, "
      f"{sp['min_fc']} fc minimum, {sp['max_fc']} fc maximum. Lighting power {sp['watts']} W, {sp['lpd']:.2f} W/ft2 "
      f"against {sp['lpd_allow']:.2f} W/ft2 for a food preparation area ({sp['allowance_w']:.0f} W, Table "
      "C405.3.2(2)).\n")


# what of the linked models is in a room with no room element (lighting.pocket_mep), counted by kind
MEP_COUNT = {"duct": "duct run", "flex_duct": "flex duct", "duct_fitting": "duct fitting", "pipe": "pipe run",
             "pipe_fitting": "pipe fitting"}
LINK_NAME = {"HVAC": "HVAC", "Plumbing": "plumbing"}


def mep_list(items):
    """'exhaust air: 2 duct runs and 1 duct fitting; domestic cold water: 7 pipe runs, 5 pipe fittings and a Ball
    Valve - 2-6 Inch 1"': what of the linked models is in a room (lighting.pocket_mep contents), by the first system
    of each element; the runs and fittings counted, anything else named by its family and type."""
    by = {}
    for m in items:
        by.setdefault((m["system"].split(",")[0].strip() or "no system").lower(), []).append(m)
    out = []
    for sys_, ms in by.items():
        n = Counter(m["kind"] for m in ms if m["kind"] in MEP_COUNT)
        parts = [f"{n[k]} {MEP_COUNT[k]}{'s' if n[k] > 1 else ''}" for k in MEP_COUNT if n[k]]
        parts += [f"a {m['family']} {m['type']}".strip() for m in ms if m["kind"] not in MEP_COUNT]
        out.append(f"{sys_}: {_and(parts)}")
    return "; ".join(out)


def plain(name):
    """A room name as the text writes it: lower case, without accents ('Café' -> 'cafe')."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", name.lower()) if not unicodedata.combining(c))


def equip_name(m):
    """'the Water Heater - Tankless 0.6 Gallon of the linked plumbing model (element 1426502; its connectors domestic
    cold water, domestic hot water, exhaust air and power), 3.9 to 6.5 ft over the floor'."""
    systems = [x.strip().lower() for x in m["system"].split(",") if x.strip()]
    return (f"the {m['family']} {m['type']} of the linked {LINK_NAME.get(m['link'], m['link'])} model (element "
            f"{m['id']}" + (f"; its connectors {_and(systems)}" if systems else "") + f"), {m['z0']:.1f} to "
            f"{m['z1']:.1f} ft over the floor")


def pocket_section(w):
    """The rooms the architectural model has no room element for (lighting.py pocket_rooms; lighting.json spaces
    'pocket' and pockets_unlit): each one's door, area, what is over it, type, results, panel and controls, why it has
    that type, and the closets left without a luminaire and why."""
    pk = [s for s in LT["spaces"] if s.get("pocket")]
    unlit = LT.get("pockets_unlit", [])
    if not pk and not unlit:
        return
    w("### Rooms with no room element in the model\n")
    w(f"The architectural model has no room element for {len(pk) + len(unlit)} rooms behind the doors of the tenant "
      "spaces and the garage. calcs/lofts.py finds them from the walls round them, and each is named by the door into "
      "it (the toilet room behind door 101B of cafe 101 is 101B; the booster pump room behind garage door P01, whose "
      "door has the garage's number, is P01A). They are lit, calculated, placed, circuited and listed as the other "
      "rooms are (the tables above and below), their luminaires and sensors clear of the walls, the door swings, the "
      "linked ducts and pipes and the structure by the same rules.\n")
    w("| Room | Door, off room | Area ft2 | Over it | Type, mounting, ft above the floor | Qty | Avg / min fc "
      "(target, work plane ft) | Panel | Controls |")
    w("|---|---|---:|---|---|---:|---|---|---|")
    for s in pk:
        p = s["pocket"]
        over = ("a ceiling of the model" if p["ceiling"] else
                f"open to the structure, {s['to_deck']['cavity_ft']:.1f} ft" if s.get("to_deck") else
                "open to the structure")
        how = "on the wall" if p["wall"] else TYPES[s["type"]]["mount"]
        w(f"| {s['number']} {s['name']} | {', '.join(p['doors'])}, {p['of']} | {s['area']:.1f} | {over} | "
          f"{s['type']}, {how}, {s['mount_ft']:.2f} | {s['count']} | {s['avg_fc']} / {s['min_fc']} "
          f"({s['target_fc']:.0f}, {s['workplane_ft']:.1f}) | {s['panel']} | {s['controls']} |")
    toil = [s for s in pk if s["space"] == "Restroom"]
    rec = [s["number"] for s in toil if s["pocket"]["ceiling"]]
    hung = [s for s in toil if not s["pocket"]["ceiling"]]
    if toil:
        txt = (f"\nThe toilet rooms ({len(toil)}, a water closet of the linked plumbing model in each) are restrooms "
               f"of Table C405.3.2(2), lit to {L.TOILET_FC:.0f} fc at 30 in. ")
        if rec:
            txt += (f"Where the model has a ceiling over the whole room ({_and(rec)}: the gypsum board ceilings 9 ft "
                    "over the street-floor toilet rooms) the room has type B, the recessed downlight, in that ceiling: "
                    "the recessed type goes in a ceiling of the model, and one downlight lights a room this size. "
                    "Where a joist over the ceiling leaves no room for its body it moves off the joist, inside "
                    "the room. ")
        for t in sorted({s["type"] for s in hung}):
            ns = [s for s in hung if s["type"] == t]
            of = sorted({s["pocket"]["of"] for s in ns})
            txt += (f"Where the room is open to the structure ({_and([s['number'] for s in ns])}: the deck "
                    f"{min(s['pocket']['height'] for s in ns):.1f} ft over the floor, the ducts and pipes under it), "
                    "no type has a ceiling to go in or on: a surface type of a space goes only where a ceiling of the "
                    "model is wholly over it, and the chain-hung vapor-tight types are the garage's and the "
                    "back-of-house rooms'. Each has the pendant of the room its door opens from "
                    f"({_and(of)}), type {t} at that room's {ns[0]['mount_ft']:.1f} ft, on aircraft cable from the "
                    "structure. ")
        txt += ("Each toilet room has a ceiling occupancy sensor (C405.2.1 item 11) that turns its light on as someone "
                "enters and off within 15 minutes of vacancy, with no manual control (C405.2.1.1 item 1; exception 1 "
                "allows full automatic-on and no manual control in restrooms). With that sensor it needs no time switch "
                "(C405.2.2) and no light-reduction control (C405.2.3 item 11). The toilet rooms are on the lighting "
                "circuits of their tenants' panels.")
        w(txt + "\n")
    pas = next((s for s in pk if s["pocket"]["wall"]), None)
    if pas:
        e = next(x for x in LT["egress"] if x["number"] == pas["number"])
        w(f"Service passage {pas['number']} ({pas['area']:.1f} ft2 behind kitchen door {pas['pocket']['doors'][0]}, "
          "walled by the kitchen, the cafe toilet rooms, the north exterior wall and the stair S2 core, under the M1 "
          "floor and the cafe stair landing) is on the kitchen's way out as the set draws it (the exit sign over door "
          f"{pas['pocket']['doors'][0]}): an exit-access passage, lit as a corridor of Table "
          f"C405.3.2(2). Its {pas['count']} luminaire is egress lighting on LP-EM (BC 1008.3), shaded on the plans: "
          f"type {pas['type']}, the stair luminaire, on its longer wall {pas['mount_ft']:.1f} ft over the floor as on "
          "the stairs, since the room has no ceiling: the M1 floor and the cafe stair landing over it are "
          f"{pas['pocket']['height']:.1f} ft over its floor on average. {pas['avg_fc']} fc average and "
          f"{pas['min_fc']} fc "
          f"minimum at {pas['workplane_ft'] * 12:.0f} in on normal power (BC 1205.3.2: 10 fc average); on the "
          f"inverter alone {e['avg_fc']} fc average, {e['min_fc']} fc minimum on the floor, max/min {e['max_min']} "
          "(BC 1008.3.5). Its integral bi-level sensor (C405.2.1 item 15, corridors; C405.2.1.1 exception 1) takes it "
          "down to 50 % within 15 minutes of vacancy (C405.2.1.4), never under 1 fc on the floor (BC 1008.2.1, "
          "1008.2.3), and its listed UL 924 bypass takes it to full output when normal power fails.\n")
    pump = next((s for s in pk if s["panel"] == "LP-H"), None)
    if pump:
        # the booster pump set is the design's (design.py house load BP, devices.json motor connection in the room);
        # the linked plumbing model has only the domestic water main there (lighting.json pocket contents)
        bp = next(h for h in D.HOUSE if h[0] == "BP")
        _dp = os.path.join(ROOT, "data", "devices.json")
        lp_ = [[(q[0], q[1]) for q in lp] for lp in pump["pocket"]["loops"]]
        mot = [d for d in (json.load(open(_dp)).get("power", []) if os.path.exists(_dp) else [])
               if d["kind"] == "MOTOR" and d["level"] == pump["level"] and
               L.inside(np.array([d["x"]]), np.array([d["y"]]), lp_)[0]]
        linked = pump["pocket"].get("contents", [])
        w(f"{pump['name']} {pump['number']} ({pump['area']:.1f} ft2 behind garage door "
          f"{pump['pocket']['doors'][0]}) houses the {bp[1][0].lower() + bp[1][1:]} of the design (house load "
          f"{bp[0]}, CALC-01)"
          + (f", its motor connection in the room ({mot[0]['note']}, on {mot[0]['circuit']})" if mot else "")
          + ". " + (f"The linked plumbing model shows only the domestic water main there ({mep_list(linked)}, "
                    f"{min(m['z0'] for m in linked):.1f} to {max(m['z1'] for m in linked):.1f} ft over the floor), "
                    "not the pump set. " if linked else "The linked plumbing model shows nothing there. ")
          + "The pumps are equipment requiring servicing, so a lighting outlet at or near them and a point of control "
          f"at the usual point of entry (NEC 210.70(C)). Its {pump['count']} type {pump['type']}, the vapor-tight "
          f"back-of-house luminaire, is chain-hung {pump['mount_ft']:.1f} ft over the floor as in storage P04 and the "
          f"elevator machine rooms, {pump['target_fc']:.0f} fc at {pump['workplane_ft']:.1f} ft as the other "
          "mechanical rooms, on house lighting panel LP-H. A room of 300 ft2 or less enclosed by full-height walls, "
          "it has a vacancy sensor (C405.2.1 item 17; manual on, off within 15 minutes, C405.2.1.1) whose switch is "
          "beside its door.\n")
    for s in [s for s in pk if s["name"] == L.CLOSET_NAME]:
        p = s["pocket"]
        eq = [m for m in p.get("contents", []) if m["kind"] in L.EQUIP_KINDS and m["share"] >= 0.5]
        rest = [m for m in p.get("contents", []) if m not in eq]
        over = (f"in the ceiling the model has {p['height']:.1f} ft over its floor" if p["ceiling"] else
                f"chain-hung {s['mount_ft']:.1f} ft over its floor from the structure")
        w(f"{s['name']} {s['number']} ({s['area']:.1f} ft2 behind door {p['doors'][0]} of "
          f"{plain(L.room(p['of'])['name'])} {p['of']}) holds {_and([equip_name(m) for m in eq])}"
          + (f", with {mep_list(rest)}" if rest else "") + ". Equipment requiring servicing: a lighting outlet at or "
          "near it and a point of control at the usual point of entrance (NEC 210.70(C)). BC 1205.1 asks for "
          "artificial light in every room and space, and its exception 2 (under 40 ft2, used exclusively for storage "
          "or for mechanical facilities containing no rotating or moving parts, no combustion equipment and no other "
          "hazardous equipment) is not taken: nothing in the export shows that the equipment has no moving parts, no "
          "combustion and nothing else hazardous" + (", and it has an exhaust air connection, a vent" if any(
              "exhaust air" in m["system"].lower() for m in eq) else "") + ". "
          f"Its {s['count']} type {s['type']} ({TYPES[s['type']]['mount']}) is {over}, clear of the equipment, "
          f"ducts and pipes by {OH.MEP_CLEAR * 12:.0f} in or more (Clear of the linked HVAC and plumbing, below): "
          f"{s['avg_fc']} fc average and {s['min_fc']} fc minimum at {s['workplane_ft']:.1f} ft "
          f"({s['target_fc']:.0f} fc as the other mechanical rooms). A room of 300 ft2 or less enclosed by full-height "
          "walls, it has a vacancy sensor on its ceiling (C405.2.1 item 17; manual on, off within 15 minutes, "
          "C405.2.1.1) and its switch inside the door, on the wall beside it, and it is on a lighting circuit of "
          f"{plain(L.room(p['of'])['name'])} {p['of']} on {s['panel']}, ahead of that room's controls.\n")
    for u in unlit:
        w(f"Closet {', '.join(u['doors'])} ({u['ft2']:.1f} ft2, off room {u['of']}) has no luminaire: a "
          f"{u['reason']}. "
          + (f"What of the linked models is in it: {mep_list(u['contents'])}." if u.get("contents") else
             "Nothing of the linked models is in it.") + "\n")


def daylight_check():
    """The functional test line for the daylight-responsive controls (C408.3.1.3 items 1 to 3, with the C405.2.4.1
    functions), from lighting.json daylight."""
    req = [d for d in LT.get("daylight", []) if d["status"] == "required"]
    if not req:
        return "Daylight-responsive controls: none required (see the daylight section)."
    ns = sorted(d["number"] for d in req)
    return (f"Daylight-responsive controls in {', '.join(ns[:-1]) + ' and ' + ns[-1] if len(ns) > 1 else ns[0]} "
            "(C408.3.1.3): (1) each "
            "photosensor is where the daylight section shows it, field calibrated, with its setpoints and threshold "
            "light levels set to the design levels; (2) the luminaires of each channel in the zones table, and no "
            "others, follow the available daylight to those setpoints, primary and secondary separately, dimming "
            "continuously to 15 % or less and then off, and with the space unoccupied and the lighting at its setback "
            "level, daylight does not raise it; (3) the calibration adjustment, the room controller's setup at the "
            "LV station in the space, has ready access for authorized personnel only (password-protected).")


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
    # one method for every room (lighting.py evaluate, deck): under a ceiling of the model the ceiling at 80 %, its
    # cavity to 1 ft over the luminaires; every room open to the structure computed to the deck (lighting.json spaces
    # to_deck), the exposed structure at lighting.OPEN_RHO over the mean height of the deck over its floor
    DECK = [s for s in LT["spaces"] if s.get("to_deck")]
    assert DECK and {tuple(s["to_deck"]["rho"]) for s in DECK} == {tuple(L.OPEN_RHO)}, \
        "the rooms open to the structure are all taken at lighting.OPEN_RHO"
    assert not [s["number"] for s in LT["spaces"] if not s.get("to_deck") and s["number"] in L.ROOMS and
                "Open" in str(L.ROOMS[s["number"]]["params"].get("Ceiling Finish"))], \
        "a room the architect leaves open to the structure (Ceiling Finish Open) is not computed to the deck"
    # the rooms whose calculation grid is finer than the first of lighting.GRID_STEPS (calc_grid), by grid
    fine = {}
    for s_ in LT["spaces"]:
        g_ = L.calc_grid(L.loops_xy(s_["number"]))[2]
        if g_ != L.GRID_STEPS[0][0]:
            fine.setdefault(g_, []).append(s_["number"])
    g0, i0 = L.GRID_STEPS[0]
    w("One method for every room: point-by-point horizontal illuminance from the luminaires' LM-63 photometric files "
      f"on a {g0:g} ft grid {i0:g} ft in from the walls (where that leaves fewer than {L.GRID_MIN} points, in the "
      "smallest rooms, the grid and its inset halve until it does not: "
      + "; ".join(f"{g_:g} ft in {_and(sorted(ns))}" for g_, ns in sorted(fine.items(), reverse=True))
      + "; 1 ft in for the egress path), plus a uniform interreflected component from the "
      "integrating-sphere estimate. Under a ceiling of the model that component takes the ceiling at 80 % (walls "
      "50 %, floor 20 %), its cavity to 1 ft over the luminaires, or the room's height where that is lower. Every room "
      f"open to the structure (no ceiling of the model over more than {L.OPEN_SHARE * 100:.0f} % of its floor) is "
      "computed to the deck: its cavity is the mean height of the floor, roof or structural deck over its floor, and "
      "the deck, joists, ducts and pipes exposed overhead are taken as they come, unpainted: "
      f"{L.OPEN_RHO[0] * 100:.0f} % (walls {L.OPEN_RHO[1] * 100:.0f} %, floor {L.OPEN_RHO[2] * 100:.0f} %). Those "
      "rooms, with their cavities in ft: " + "; ".join(f"{s['number']} {s['to_deck']['cavity_ft']:.2f}" for s in DECK)
      + f". Over kitchen 102 any finish the Health Code allows is light colored (81.17(e)(2), {L.KITCHEN_RFI}) and "
      "only adds light. The layout loop sets each room's luminaire count: the spacing tightens until the room meets "
      "its target average and minimum and, where it is on the inverter, its egress test (Egress lighting, below). "
      f"Light loss factor {LT['llf']} (LED depreciation 0.90 x dirt 0.95). Room outlines come from the rooms in "
      "Autodesk's architectural model, and for the rooms it has no room element for from the walls round them (Rooms "
      "with no room element, below). DIALux evo was in the proposal; the hand method replaces its radiosity solution. "
      "The photometric files are generic distributions written for this study (lighting/ies), to be replaced by the "
      "manufacturer's files at submittal.\n")
    _np = os.path.join(ROOT, "data", "nudges.json")
    _nl = sum(1 for k in (json.load(open(_np)) if os.path.exists(_np) else {}) if k.startswith(("ltg:", "unit_ltg:")))
    w(f"Layouts are coordinated with the linked structure, ducts and pipes in the Revit model (COORD-01): {_nl} "
      "luminaires were moved up to 3 ft to the nearest clear position found by the clash check; the electrical room "
      "P05 is laid out in two rows over the working spaces and clear of the switchboards (NEC 110.26(D)); every "
      "luminaire is at its design height above the floor under it or at what is over it (Mounting heights, below); and "
      f"every one clears the ducts and pipes of the linked HVAC and plumbing models by {OH.MEP_CLEAR * 12:.0f} in, "
      "hung lower or moved where it must be (Clear of the linked HVAC and plumbing, below). "
      "The calculations use the moved positions, each luminaire at its own height, and each grid point on the floor "
      "under it.\n")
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
    mounting_section(w)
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
    moved = [(a["number"], r_["moved"]) for a in LT["accent"] for r_ in a["runs"] if r_.get("moved")]
    clr = min(r_["clear_ft"] for a in LT["accent"] for r_ in a["runs"])
    assert clr >= L.TRACK_CLEAR - 1e-6
    w(f"Retail display track (type E heads, {TYPES['E']['w']} W, on their own control per C405.2.5): {runs}. Each run "
      "has a permanent current limiter rated at its heads' load at 0.9 power factor, rounded up to 50 W, so TRK is "
      f"the limiters' {LT['trk_w']:,} W (Equation 4-9, TRK item 2). Item 1, the heads' {LT['accent_w']} W but not less "
      f"than 8 W per foot of track, would give {item1:,.0f} W. The additional allowance for merchandise highlighting "
      f"is the lesser of TRK and Equation 4-10 ({nycecc.RETAIL_EXTRA_BASE_W:.0f} W + "
      f"{nycecc.RETAIL_EXTRA_W_FT2[1]:.2f} W/ft2 x {sales:,.0f} ft2 of sales floor, all as Retail Area 1, = "
      f"{LT['retail_extra_allowance']:,.0f} W): {LT['retail_extra_used_w']:,.0f} W (C405.3.2.2.1 item 1). It covers "
      "only the track. In the feeder calculation the track counts at the limiter ratings, not at 150 VA per 2 ft "
      f"(NEC 220.43(B) exception). Each run lies between two columns of its store's general luminaires, at least "
      f"{L.TRACK_CLEAR:.0f} ft from their bodies in plan ({clr:.2f} ft at the closest), so the heads aim clear of the "
      "pendants"
      + ("; " + "; ".join(f"the {n} run is at x {m['to']}, the middle of the gap between two pendant columns, "
                          f"not on its first line at x {m['frm']}, where the layout computed to the deck puts a column"
                          for n, m in moved) if moved else "") + ".\n")
    w("## Illuminance results (IES recommended targets)\n")
    pas = SP.get("102A")
    w("Targets: open office 30-40 fc at 2.5 ft (IES RP-1), retail sales 30 fc ambient plus accent (RP-2), parking "
      "garage 5 fc average with 1 fc minimum at the floor (RP-20 basic), corridors 10 fc, the toilet rooms "
      f"{L.TOILET_FC:.0f} fc at 30 in (the IES recommendation for the wash area of a restroom)"
      + (f", service passage {pas['number']} {pas['target_fc']:.0f} fc at {pas['workplane_ft'] * 12:.0f} in (NYC BC "
         "1205.3.2, the average every room needs)" if pas else "") +
      ", the electrical and mechanical rooms 30 fc at 2.5 ft; the kitchen by work zone to NYC Health Code 81.19(a) "
      "(below).\n")
    w(whole_floor_text() + "\n")
    for f in figs:
        w(f"![{f}](figures/{f})\n")
    kitchen_section(w)
    pocket_section(w)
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
      "along the egress path. Emergency luminaires: corridors, "
      + (f"service passage {pas['number']} on the kitchen's way out (its one luminaire; the exit sign over door "
         f"{pas['pocket']['doors'][0]} marks that way, and the door, opening into the passage, has no exterior "
         f"landing and so no type K sconce), " if pas and
         pas.get("em_every") else "") +
      "the residential lobby, all stairs and the garage, "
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
      "at street level, including 101D"
      + (f" and kitchen door {pas['pocket']['doors'][0]} to the service passage" if pas else "") +
      ", and a directional sign at the head of the cafe stair on M1, where the exit is out of sight from the "
      "mezzanine.\n")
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
    # the emergency luminaires reduced in normal operation: by integral sensors (types with integral_sensor, where the
    # spaces and stairs have them) and by the room controllers of the corridors (C405.2.1.4, C405.2.1.5)
    integ = {}
    for s in LT["spaces"] + LT["stairs"]:
        if TYPES[s["type"]].get("integral_sensor"):
            integ.setdefault(s["type"], set()).add(f"{s['name'].lower()} {s['number']}" if s.get("pocket") else
                                                   WHERE.get(s["space"], s["space"].lower()))
    cor = sorted({s["type"] for s in LT["spaces"] if s["space"] == "Corridor" and s["number"] in L.EM_EVERY
                  and not TYPES[s["type"]].get("integral_sensor")})
    reduced = "; ".join(["those in " + _and([f"the {_and(sorted(ws))} (type {t})" for t, ws in sorted(integ.items())])
                         + " by their integral bi-level sensors"] * bool(integ) +
                        [f"those in the corridors (type{'s' if len(cor) > 1 else ''} {_and(cor)}) by their room "
                         "controllers and ceiling sensors"] * bool(cor))
    w("All of these are fed from the central lighting inverter ELI-1 (UL 924, 90 min) through emergency panel LP-EM: "
      f"{em.get('connected_va', 0):,} VA on {len(em.get('circuits', []))} circuits against the inverter's {inv:,} VA "
      f"({inv - em.get('connected_va', 0):,} VA spare). {vd}In normal operation some are reduced when unoccupied "
      f"({reduced}: C405.2.1.4, C405.2.1.5, C405.2.9) and others are dimmed by their room controllers. On loss of "
      "normal power every one goes to full output: the UL 924 relays bring on the switched circuits (automatic "
      "load control relays, NEC 700.26), and a luminaire dimmed or reduced in normal operation, by its integral "
      "sensor or by 0-10 V from a room controller, is a directly controlled luminaire: the luminaire and its bypass "
      "control are each listed for emergency use (UL 924), and the bypass brings it to full output (NEC 700.24; "
      "26 51 00 2.5).\n")
    w(f"RFI to the architect: the cafe's design occupant load of {o101 + o200} needs two exits (Table "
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
    for u in LT["units"]:
        if u.get("stair_fc"):                   # a loft stair drawn (lighting.py unit_layout)
            nb = sum(1 for i in u["stair"] if u["story"][i] == "unit")
            w(f"- Unit {u['number']} loft stair ({len(u['stair_fc'])} treads): its {u['story'].count('loft')} loft "
              f"luminaires and {nb} of the story below near its foot on a circuit of their own, on multi-location "
              "dimmers at the top and the foot of the stair that dim over the full range (NEC 210.70(A)(2)(3), (4)). "
              f"At full output the least illuminance on each tread run is {min(u['stair_fc']):.1f} to "
              f"{max(u['stair_fc']):.1f} fc (1 fc required, NYC BC 1205.3.3; direct light, none through the loft "
              "floor).")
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
    # the rooms whose ceiling sensor comes on by hand (C405.2.1.1 item 2), the elevator machine rooms among them, and
    # the electrical rooms on a manual switch (NEC 110.26(D)), from their control strings (lighting.py SPACES)
    mon = [s["number"] for s in LT["spaces"] if "sensor" in s["controls"] and
           any(k in s["controls"] for k in ("manual on", "manual-on"))]
    mr = [s["number"] for s in LT["spaces"] if L.MR_CONTROLS in s["controls"]]
    man = [s["number"] for s in LT["spaces"] if s["controls"].startswith("manual switch")]
    # the rooms whose sensor turns the lights on with no manual control (restrooms, C405.2.1.1 exception 1), the rooms
    # with equipment requiring servicing (NEC 210.70(C)) and the rooms with no room element on integral bi-level
    # sensors (service passage 102A)
    auto = [s["number"] for s in LT["spaces"] if "no manual control" in s["controls"]]
    serv = [s["number"] for s in LT["spaces"] if "210.70(C)" in s["controls"]]
    bil = [f"{s['name'].lower()} {s['number']}" for s in LT["spaces"]
           if s.get("pocket") and TYPES[s["type"]].get("integral_sensor")]
    checks = [
        "Occupant sensors: placement and sensitivity cover the whole space; lights go off (or to the setback level) "
        "within 15 minutes of vacancy; manual-on or 50 % auto-on where required. Include the manual-on sensors in "
        + _and(mon) + (f"; the switches of elevator machine rooms {_and(mr)} are at the point of entry (NEC "
                       "620.23(B))" if mr else "")
        + ((f"; the switches of {_and(serv)} are at their doors, their luminaires at the equipment (NEC 210.70(C))"
            if len(serv) > 1 else f"; the switch of {serv[0]} is at its door, its luminaire at the equipment (NEC "
            "210.70(C))") if serv else "")
        + (f"; the sensors of toilet rooms {_and(auto)} turn the light on as someone enters, with no manual control "
           "(C405.2.1.1 exception 1)" if auto else "") + ".",
        *([f"Electrical rooms {_and(man)}: lighting on a manual switch only, with no occupant sensor or time switch "
           "(NEC 110.26(D); C405.2 exception 1); their luminaires come on at full output with the switch off in the "
           "emergency lighting test below."] if man else []),
        "Open office: each control zone is 600 ft2 or less and reduces to 20 % or off when unoccupied.",
        "Corridors (room controllers and ceiling sensors) and stairs" + (f" and {_and(bil)}" if bil else "")
        + " (integral bi-level sensors): output reduces at least 50 % within 15 minutes of vacancy; with it reduced, "
        "open "
        f"{inv_in}: each luminaire goes to full output (its listed bypass, NEC 700.24).",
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
        "stair and the mezzanine" + (f", and {_and(bil)}" if bil else "") + ".",
        "Documentation: as-built control zones, sequences and the test report to the owner within 90 days of the "
        "certificate of occupancy.",
    ]
    for c in checks:
        w(f"- [ ] {c}")
    open(os.path.join(ROOT, "lighting", "LTG-01.md"), "w").write("\n".join(md) + "\n")
    print("wrote lighting/LTG-01.md and", len(figs), "figures")


if __name__ == "__main__":
    main()
