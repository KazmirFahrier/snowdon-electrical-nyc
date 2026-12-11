"""Hand time-current overlay: MSB main 2500 A and HDP feeder 1000 A Class L time-delay fuses.

Curve shape: t = A (I/In)^-p fitted to points typical of published Class L time-delay melting curves
(about 1,000 s at 2 x In and 1 s at 10 x In); total clearing drawn at 1.4 x the melting time. Below
0.01 s both fuses are current limiting and selectivity is judged by the manufacturer's ratio table, not by
the curves. These are generic shapes for the portfolio study: replace them with the chosen manufacturer's
published curves at submittal. Run: python3 calcs/tcc.py -> calcs/tcc.png
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import design as D  # noqa: E402

P = np.log(1000.0) / np.log(5.0)
A = 1000.0 * 2 ** P


def melt(i, n):
    x = i / n
    return np.where(x > 1.35, A * x ** -P, np.nan)


fig, ax = plt.subplots(figsize=(8.5, 8.5))
I = np.logspace(np.log10(1500), np.log10(250000), 400)
for n, col, lab in ((2500, "#1f4e79", "MSB main, 2500 A Class L"), (1000, "#b5651d", "HDP feeder, 1000 A Class L")):
    i = np.logspace(np.log10(n * 1.36), np.log10(250000), 300)
    tm = melt(i, n)
    tc = tm * 1.4
    ax.fill_between(i, tm, tc, color=col, alpha=0.25)
    ax.plot(i, tm, color=col, lw=1.5, label=lab + " (minimum melt / total clear)")
    ax.plot(i, tc, color=col, lw=1.0, ls="--")
hdp = next(f for f in D.FEEDERS if f["name"] == "HDP")
ax.axvline(hdp["isc_a"], color="k", ls=":", lw=1)
ax.text(hdp["isc_a"] * 0.93, 300, f"Fault at HDP {hdp['isc_a'] / 1000:.0f} kA", rotation=90, ha="right", fontsize=9)
ax.axvline(D.MSB_ISC, color="gray", ls=":", lw=1)
ax.text(D.MSB_ISC * 1.05, 300, f"Fault at MSB {D.MSB_ISC / 1000:.0f} kA", rotation=90, fontsize=9)
ax.axvline(D.SERVICE_A, color="green", ls="-.", lw=1)
ax.text(D.SERVICE_A * 1.05, 0.05, f"Service demand {D.SERVICE_A:.0f} A", rotation=90, fontsize=9, color="green")
ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlim(1000, 300000); ax.set_ylim(0.01, 10000)
ax.set_xlabel("Current, A (208 V)"); ax.set_ylabel("Time, s")
ax.grid(True, which="both", lw=0.3)
ax.set_title("CALC-01 time-current overlay: main vs. house feeder\n"
             "Generic Class L shapes: no overlap above 0.01 s; below 0.01 s the 2:1 ratio rule applies.\n"
             "Portfolio study - not for construction", fontsize=9)
ax.legend(loc="lower left", fontsize=8)
fig.tight_layout()
out = os.path.join(os.path.dirname(__file__), "tcc.png")
fig.savefig(out, dpi=150)
print("wrote", out)
