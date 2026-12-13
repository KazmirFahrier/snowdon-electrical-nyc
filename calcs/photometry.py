"""Luminaire types and their photometric files.

The luminaire types are generic LED products described by catalogue-typical lumens and watts. Their
photometric files (lighting/ies/*.ies, IES LM-63-2019 format, absolute photometry) are generated here
from simple analytic intensity distributions, normalised so the zonal flux equals the stated lumens:

    direct:   I(C, g) = I0 * cos(g)^n(C),   n(C) = n0 cos^2 C + n90 sin^2 C,   0 <= g <= 90
    indirect: an upward cos^m lobe carrying a stated share of the flux
    band:     a lateral band (bollards, wall packs) centred on g = g0 with width w

They stand in for manufacturer files, which this portfolio study does not re-host; at submittal the
manufacturer's files replace them and LTG-01 is re-run. Run: python3 calcs/photometry.py
"""
import math
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IES_DIR = os.path.join(ROOT, "lighting", "ies")

V_ANG = np.arange(0, 181, 5.0)
H_ANG = np.arange(0, 91, 15.0)          # quadrant symmetry (LM-63 last horizontal angle 90)

# tag: description, lumens, watts, distribution, mounting, CCT, notes. integral_sensor: the luminaire has its own
# occupancy sensor, which turns it up to full output by itself and holds it at a reduced level when the space is empty
# (lighting.py allows such a type only where automatic-on control is, and only where the space's controls rely on
# it, so no second control system works the same luminaires). Such a luminaire is on the central inverter, so it
# goes to full output on loss of normal power through its own listed bypass (UL 924 bypass; NEC 700.24, 26 51 00
# 2.5). base: the type whose body and photometry this one has, as another product (luminaires.json "base";
# b3_place.py makes the Revit type from that type's when the family lacks it).
TYPES = {
    "B": dict(desc="LED downlight, 4 in aperture, recessed, 0-10 V dimming", lm=1500, w=14, dist=("direct", 4.0, 4.0),
              mount="recessed", cct=3000),
    "C": dict(desc="LED linear pendant 4 ft, direct/indirect 70/30, 0-10 V dimming", lm=4400, w=34,
              dist=("dirind", 1.6, 1.0, 0.30), mount="pendant", cct=3500),
    # chain-hung: the garage and the back-of-house rooms (P02 to P05, 107) are open to the structure, whose underside
    # steps from 10 to 16 ft over their floors (LTG-01 Mounting heights). D is the garage's, with the integral bi-level
    # sensor that its control needs (C405.2.9). D1 is the same luminaire without it, for the back-of-house rooms, whose
    # lighting is on a manual switch (the electrical rooms P05 and 107: the working spaces of their switchboards and
    # panelboards are not under automatic control, NEC 110.26(D)) or on a manual-on ceiling sensor of the room (P02 and
    # P03: a vacancy sensor; storage P04)
    "D": dict(desc="LED vapor-tight linear 4 ft, garage, integral bi-level sensor, UL 924 bypass", lm=5200, w=38,
              dist=("direct", 1.6, 0.7), mount="chain-hung", cct=4000, integral_sensor=True),
    "D1": dict(desc="LED vapor-tight linear 4 ft, back-of-house rooms, no integral sensor", lm=5200, w=38,
               dist=("direct", 1.6, 0.7), mount="chain-hung", cct=4000, base="D"),
    # D2 is the same vapor-tight body without the sensor, for cafe kitchen 102 (NYC Health Code Article 81): enclosed
    # and gasketed (wet location, IP66), its LEDs behind an impact-resistant polycarbonate lens closed by end caps, so
    # nothing can break and fall onto food or food-contact surfaces (81.19(b)); listed to NSF/ANSI 2 (food equipment)
    # for the food zone; hung on stainless aircraft cable, not chain, because a smooth cable wipes clean where chain
    # links and S-hooks hold grease (81.17(e)(3): easily cleanable). Its lighting is on the kitchen's manual-on sensor.
    "D2": dict(desc="LED vapor-tight linear 4 ft, kitchen, end caps, NSF/ANSI 2, aircraft cable",
               lm=5200, w=38, dist=("direct", 1.6, 0.7), mount="pendant", cct=4000, base="D"),
    "E": dict(desc="LED track head, retail accent, 25 deg", lm=1200, w=12, dist=("direct", 14.0, 14.0),
              mount="track", cct=3000),
    # G is the egress luminaire of the stairs and of service passage 102A (on its wall, as on the stairs; lighting.py
    # POCKET_ROOMS), with the integral bi-level sensor that controls it there (they have no other control), on the
    # inverter. G1 is the same luminaire without it, for the corridors of L2 to L5, whose networked room controller,
    # with its ceiling occupancy sensor, reduces them 50 % (C405.2.1.4, C405.2.1.5) and dims those in a daylight zone
    # (C405.2.4) by 0-10 V: one control system for each luminaire
    "G": dict(desc="LED surface wrap 4 ft, egress, integral bi-level sensor, UL 924 bypass", lm=2400, w=20,
              dist=("direct", 1.0, 0.8), mount="surface", cct=3500, integral_sensor=True),
    "G1": dict(desc="LED surface wrap 4 ft, corridors, 0-10 V dimming, no integral sensor", lm=2400, w=20,
               dist=("direct", 1.0, 0.8), mount="surface", cct=3500, base="G"),
    "H": dict(desc="LED decorative pendant, cafe, mezzanine and residential lobby", lm=2000, w=19,
              dist=("dirind", 2.0, 1.0, 0.15), mount="pendant", cct=2700),
    "J": dict(desc="LED bollard, 42 in, pocket park, green roof hardscape and bandstand", lm=900, w=11,
              dist=("band", 75.0, 20.0), mount="ground", cct=3000),
    "K": dict(desc="LED wall sconce, exterior, full cutoff", lm=1800, w=16, dist=("direct", 2.0, 1.2),
              mount="wall", cct=3000),
    # on the furred ceiling or the deck; a pendant at 8'-6" in the two-story spaces of the loft units (lighting.py).
    # Descriptions stay short: the E-001 legend line (tag, desc, lumens, watts) must end before its second column.
    "L": dict(desc="LED round, dwelling units, surface or pendant (two-story), 0-10 V dimming", lm=1800, w=18,
              dist=("direct", 1.5, 1.5), mount="surface/pendant", cct=3000),
    "X": dict(desc="LED exit sign, edge-lit, on central inverter", lm=0, w=2, dist=None, mount="ceiling/wall",
              cct=None),
}
# a type made from another (base) is that luminaire with another option: the same lumens, watts, distribution and
# CCT (its own LM-63 file below has the same candela table); its mounting may be another of the product's hangers
# (D2: aircraft cable where D and D1 hang on chain)
for _k, _t in TYPES.items():
    if _t.get("base"):
        _b = TYPES[_t["base"]]
        assert all(_t[f] == _b[f] for f in ("lm", "w", "dist", "cct")), \
            f"type {_k}: lumens, watts, distribution and CCT must be those of its base type {_t['base']}"
# linear bodies, laid out and placed along the longer side of their room (lighting.py, place.py, daylight.py)
LINEAR = ("C", "D", "D1", "D2", "G", "G1")


def intensity_table(t):
    kind = t["dist"][0]
    C = np.radians(H_ANG)[:, None]
    G = np.radians(V_ANG)[None, :]
    if kind in ("direct", "dirind"):
        n0, n90 = t["dist"][1], t["dist"][2]
        n = n0 * np.cos(C) ** 2 + n90 * np.sin(C) ** 2
        down = np.where(G <= math.pi / 2, np.clip(np.cos(G), 0, None) ** n, 0.0)
        I = down
        if kind == "dirind":
            share = t["dist"][3]
            up = np.where(G >= math.pi / 2, np.clip(-np.cos(G), 0, None) ** 1.0, 0.0)
            # scale lobes separately so each carries its share of the flux
            fd, fu = flux(down), flux(up)
            I = down / fd * (1 - share) + up / fu * share
            return I * t["lm"]
    elif kind == "band":
        g0, w = math.radians(t["dist"][1]), math.radians(t["dist"][2])
        I = np.exp(-0.5 * ((G - g0) / (w / 2.355)) ** 2) * np.ones_like(C)
        I = np.where(G <= math.radians(95), I, 0.0)
    return I / flux(I) * t["lm"]


def flux(I):
    """Zonal flux of a quadrant-symmetric table (C 0..90, gamma 0..180)."""
    g = np.radians(V_ANG)
    Iavg = I.mean(axis=0) if I.ndim == 2 else I
    # trapezoid in gamma of 2*pi*I*sin(g); quadrant average over C approximated by the C-mean
    return float(np.trapezoid(2 * math.pi * Iavg * np.sin(g), g))


def write_ies(tag, t):
    I = intensity_table(t)
    lines = ["IES:LM-63-2019",
             f"[TEST] Generic distribution generated for the Snowdon Towers portfolio study (type {tag})",
             "[TESTLAB] none: analytic distribution, not a laboratory test",
             "[ISSUEDATE] 2026-12-11",
             "[MANUFAC] generic",
             f"[LUMCAT] SNW-{tag}",
             f"[LUMINAIRE] {t['desc']}",
             "[OTHER] Replace with the manufacturer's file at submittal.",
             "TILT=NONE",
             # lamps, lumens/lamp (-1 absolute), multiplier, n_v, n_h, photometric type C=1, units ft=1, w, l, h
             f"1 -1 1 {len(V_ANG)} {len(H_ANG)} 1 1 0 0 0",
             f"1 1 {t['w']}"]
    lines.append(" ".join(f"{v:g}" for v in V_ANG))
    lines.append(" ".join(f"{h:g}" for h in H_ANG))
    for row in I:
        lines.append(" ".join(f"{c:.1f}" for c in row))
    os.makedirs(IES_DIR, exist_ok=True)
    p = os.path.join(IES_DIR, f"SNW-{tag}.ies")
    with open(p, "w", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")
    return p


def ies_path(tag):
    return os.path.join(IES_DIR, f"SNW-{tag}.ies")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    import ies as iesmod
    for tag, t in TYPES.items():
        if t["dist"] is None:
            continue
        p = write_ies(tag, t)
        f = iesmod.IES(p)
        print(f"{tag}: {t['lm']} lm stated, {f.lumens:.0f} lm read back, {t['w']} W, {t['lm'] / t['w']:.0f} lm/W")
