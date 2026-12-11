"""Interior and exterior illuminance, point by point, with a uniform interreflected component.

Direct component: E = I(C, gamma) cos^3(gamma) / h^2 at each grid point (horizontal illuminance on the
work plane), from the luminaire's IES LM-63 file, scaled by the light loss factor.
Interreflected component (interiors only): the integrating-sphere estimate used for room checks,
    E_ir = F rho_w / (A_s (1 - rho_w))
where F is the luminaire flux that leaves the luminaires (times LLF), A_s the total room surface area
(floor + ceiling + walls) and rho_w the area-weighted average reflectance. This replaces the
radiosity solution of DIALux/AGi32 (not used in this project) and is stated as such in LTG-01.
Units: feet, footcandles.
"""
import math

import numpy as np

import ies as iesmod

_TABS = {}


def tab(path):
    if path not in _TABS:
        f = iesmod.IES(path)
        _TABS[path] = (iesmod.table(f, 1.0), f)
    return _TABS[path]


def point_in_poly(x, y, poly):
    """Vectorized even-odd test; poly is a list of (x, y)."""
    inside = np.zeros_like(x, dtype=bool)
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        cond = ((y0 > y) != (y1 > y))
        xs = (x1 - x0) * (y - y0) / ((y1 - y0) if y1 != y0 else 1e-12) + x0
        inside ^= cond & (x < xs)
    return inside


def grid(poly, spacing=2.0, inset=2.0):
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    gx = np.arange(min(xs) + spacing / 2, max(xs), spacing)
    gy = np.arange(min(ys) + spacing / 2, max(ys), spacing)
    X, Y = np.meshgrid(gx, gy)
    X, Y = X.ravel(), Y.ravel()
    m = point_in_poly(X, Y, poly)
    if inset > 0:
        # drop points within `inset` of the boundary (IES practice for room grids)
        d = dist_to_poly(X, Y, poly)
        m &= d >= inset - 1e-9
    return X[m], Y[m]


def dist_to_poly(x, y, poly):
    d = np.full_like(x, np.inf, dtype=float)
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy or 1e-12
        t = np.clip(((x - x0) * dx + (y - y0) * dy) / L2, 0, 1)
        d = np.minimum(d, np.hypot(x - (x0 + t * dx), y - (y0 + t * dy)))
    return d


def direct(X, Y, lums, workplane=2.5):
    """lums: iterable of dicts {x, y, z (mounting height above floor), ies, rot (deg), llf, scale}."""
    E = np.zeros_like(X, dtype=float)
    for L in lums:
        (t, _f) = tab(L["ies"])
        h = L["z"] - workplane
        dx, dy = X - L["x"], Y - L["y"]
        r = np.hypot(dx, dy)
        g = np.degrees(np.arctan2(r, h))
        c = (np.degrees(np.arctan2(dy, dx)) - L.get("rot", 0.0)) % 360.0  # C = 0 along the luminaire axis (rot from +X)
        I = iesmod.lookup(t, c, g) * L.get("scale", 1.0) * L.get("llf", 1.0)
        cosg = h / np.sqrt(h * h + r * r)
        E += I * cosg ** 3 / (h * h)
    return E


def interreflected(lums, area, perimeter, height, rho=(0.80, 0.50, 0.20)):
    """rho = (ceiling, walls, floor). Returns E_ir in fc (uniform)."""
    rc, rw, rf = rho
    a_w = perimeter * height
    a_s = 2 * area + a_w
    rho_w = (area * rc + a_w * rw + area * rf) / a_s
    flux = sum(tab(L["ies"])[1].lumens * L.get("scale", 1.0) * L.get("llf", 1.0) for L in lums)
    return flux * rho_w / (a_s * (1 - rho_w))


def stats(E):
    avg = float(np.mean(E))
    return {"avg": avg, "max": float(np.max(E)), "min": float(np.min(E)),
            "avg_min": avg / max(float(np.min(E)), 1e-9), "max_min": float(np.max(E)) / max(float(np.min(E)), 1e-9),
            "n": int(len(E))}
