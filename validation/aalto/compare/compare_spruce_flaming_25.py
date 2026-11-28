"""Compare the GUI-built spruce_flaming_25 run with (a) the experiment, (b) the GitHub reference input run with the same FDS,
(c) the Validation Guide Figure 14.16 panel (spruce; flaming; 25 kW). Writes compare_spruce_flaming_25.png next to this file."""
import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
A = HERE.parent


def load(path, col):
    rows = list(csv.reader(open(path)))
    names = [c.strip().strip('"') for c in rows[1]]
    i = names.index(col)
    a = np.array([[float(r[0]), float(r[i])] for r in rows[2:] if r and r[0].strip()])
    return a[:, 0] / 60.0, a[:, 1]                  # minutes, as in the guide


exp = load(HERE.parents[1] / "reference/Aalto_Woods/exp/spruce_flaming_25kW.csv", "HRRPUA")
ours = load(sys.argv[1], "HRRPUA")
base = load(A / "baseline_github_spruce_flaming_25_devc.csv", "HRRPUA")

fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1, 1.05]})
ax[0].plot(*exp, "k-", lw=1, label="Exp (HRRPUA)")
ax[0].plot(*ours, "r--", lw=1.6, label="FDS 6.10.1, built in the FireTwins GUI")
ax[0].plot(*base, "b:", lw=1.6, label="FDS 6.10.1, GitHub reference input")
ax[0].set(xlim=(0, 30), ylim=(0, 300), xlabel="Time (min)", ylabel="Heat Release Rate (kW/m2)",
          title="spruce; flaming; 25 kW")
ax[0].legend(loc="upper right", fontsize=8); ax[0].grid(alpha=.3)
ax[1].imshow(Image.open(HERE / "guide_spruce25_hrr.png")); ax[1].axis("off")
ax[1].set_title("Validation Guide Fig. 14.16 (FDS-6.9.1 master)")
plt.tight_layout()
out = HERE / "compare_spruce_flaming_25.png"
plt.savefig(out, dpi=120)

m = exp[0] <= ours[0].max()
yi = np.interp(exp[0], ours[0], ours[1]); yb = np.interp(exp[0], base[0], base[1])
print(f"peak HRRPUA  exp {exp[1].max():.1f}  GUI-built {ours[1].max():.1f}  GitHub-input {base[1].max():.1f}")
print(f"GUI-built vs GitHub-input run: max |diff| = {np.max(abs(np.interp(base[0], ours[0], ours[1]) - base[1])):.4g} kW/m2")
print(f"rms vs exp: GUI-built {np.sqrt(np.mean((yi[m]-exp[1][m])**2)):.2f}   GitHub-input {np.sqrt(np.mean((yb[m]-exp[1][m])**2)):.2f}")
print(out)
