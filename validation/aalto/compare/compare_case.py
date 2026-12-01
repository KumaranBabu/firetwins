"""Compare, for one Aalto Woods case: experiment, original NIST input run and FireTwins-generated input run (same FDS version).

    python -I compare_case.py spruce_flaming_35

Reads  runs/<case>/NIST_Run/<case>_devc.csv, runs/<case>/Firetwins_Run/<case>_devc.csv, reference/Aalto_Woods/exp/<case-with-kW>.csv
Writes compare/<case>_comparison.png and compare/<case>_metrics.txt (numbers only from the files above).
"""
import csv
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
AALTO = HERE.parent
case = sys.argv[1]
flux = re.search(r"_(\d+)$", case).group(1)
exp_name = re.sub(r"_(\d+)$", r"_\1kW", case)


def load(path, col):
    rows = list(csv.reader(open(path)))
    names = [c.strip().strip('"') for c in rows[1]]
    i = names.index(col)
    a = np.array([[float(r[0]), float(r[i])] for r in rows[2:] if r and r[0].strip()])
    return a[:, 0], a[:, 1]


exp = load(AALTO.parent / "reference/Aalto_Woods/exp" / f"{exp_name}.csv", "HRRPUA")
nist = load(AALTO / f"runs/{case}/NIST_Run/{case}_cat_devc.csv", "HRRPUA")
ft = load(AALTO / f"runs/{case}/Firetwins_Run/{case}_devc.csv", "HRRPUA")
mn = load(AALTO / f"runs/{case}/NIST_Run/{case}_cat_devc.csv", "MLRPUA")
mf = load(AALTO / f"runs/{case}/Firetwins_Run/{case}_devc.csv", "MLRPUA")


def metrics(ref, test, label):
    t = ref[0]
    m = t <= min(test[0].max(), ref[0].max())
    y = np.interp(t[m], test[0], test[1])
    d = y - ref[1][m]
    peak_ref = ref[1].max()
    rel = 100 * abs(test[1].max() - peak_ref) / peak_ref
    return (f"{label:34s} MAE {np.mean(abs(d)):8.3f}  RMSE {np.sqrt(np.mean(d**2)):8.3f}  max|d| {np.max(abs(d)):8.3f}  "
            f"NRMSE {100*np.sqrt(np.mean(d**2))/peak_ref:6.2f} % of ref peak  peak {test[1].max():.2f} vs {peak_ref:.2f} ({rel:.2f} % diff)")


lines = [f"{case}  (HRRPUA, kW/m2; MLRPUA, kg/m2/s)",
         f"peak HRRPUA: experiment {exp[1].max():.2f} at {exp[0][exp[1].argmax()]:.0f} s | NIST input {nist[1].max():.2f} at {nist[0][nist[1].argmax()]:.0f} s | FireTwins input {ft[1].max():.2f} at {ft[0][ft[1].argmax()]:.0f} s",
         metrics(nist, ft, "HRRPUA FireTwins vs NIST run"),
         metrics(mn, mf, "MLRPUA FireTwins vs NIST run"),
         metrics(exp, nist, "HRRPUA NIST run vs experiment"),
         metrics(exp, ft, "HRRPUA FireTwins run vs experiment")]
(HERE / f"{case}_metrics.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))

fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
ax[0].plot(exp[0] / 60, exp[1], "k-", lw=1, label="Experiment")
ax[0].plot(nist[0] / 60, nist[1], "b-", lw=1.6, label="FDS 6.10.1, NIST input")
ax[0].plot(ft[0] / 60, ft[1], "r--", lw=1.6, label="FDS 6.10.1, FireTwins input")
ax[0].set(xlabel="Time (min)", ylabel="HRRPUA (kW/m$^2$)", title=f"{case.replace('_', ' ')} kW/m$^2$: heat release rate per unit area")
ax[0].legend(); ax[0].grid(alpha=.3)
yi = np.interp(nist[0], ft[0], ft[1])
ax[1].plot(nist[0] / 60, yi - nist[1], "g-", lw=1.2, label="HRRPUA: FireTwins - NIST")
ax[1].plot(ft[0] / 60, np.interp(ft[0], mn[0], mn[1]) * 0 + np.interp(ft[0], mf[0], mf[1]) * 1e3 - np.interp(ft[0], mn[0], mn[1]) * 1e3, "m:", lw=1.2, label="MLRPUA: FireTwins - NIST (g/m$^2$/s)")
ax[1].set(xlabel="Time (min)", ylabel="Difference", title="Difference between the two runs"); ax[1].legend(); ax[1].grid(alpha=.3)
plt.tight_layout()
plt.savefig(HERE / f"{case}_comparison.png", dpi=130)
