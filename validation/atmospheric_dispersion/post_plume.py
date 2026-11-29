"""Post-processing for the atmospheric dispersion (stack plume rise) cases: plume-height comparison plot and contour plots of the SO2 mass fraction and the temperature on the y = 0 plane at the last output time.

Usage: python post_plume.py <case> <run_dir> <slice_dir> <out_dir>
  case       plume_rise_1 | plume_rise_2 | plume_rise_3
  run_dir    folder with <case>.smv and <case>_devc.csv
  slice_dir  folder with the <case>_<mesh>_<n>.sf slice files (may differ from run_dir if the large files were moved)
Slice 5 of each mesh is the temperature, slice 7 the SO2 mass fraction (see the SLCF lines of the .smv file).
"""
import csv
import os
import re
import statistics
import struct
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

REFERENCE = {"plume_rise_1": 290.0, "plume_rise_2": 443.0, "plume_rise_3": 224.0}      # empirical plume height, m (FDS Validation Guide Sec. 15.3)
LAPSE = {"plume_rise_1": -4.8, "plume_rise_2": -8.8, "plume_rise_3": 5.2}                # dT/dz, K/km


def meshes(smv):
    """[(xmin, xmax, ymin, ymax, zmin, zmax, ibar, jbar, kbar)] in mesh order."""
    lines = open(smv, encoding="latin1").read().splitlines()
    grid, pdim = [], []
    for i, ln in enumerate(lines):
        if ln.startswith("GRID") and len(grid) == len(pdim):
            grid.append([int(v) for v in lines[i + 1].split()[:3]])
        elif ln.startswith("PDIM") and len(pdim) < len(grid):
            pdim.append([float(v) for v in lines[i + 1].split()[:6]])
    return [tuple(p) + tuple(g) for p, g in zip(pdim, grid)]


def last_frame(path):
    """(time, header ints, 1-D data of the last frame) of an FDS slice file."""
    with open(path, "rb") as f:
        def rec():
            n = struct.unpack("<i", f.read(4))[0]
            b = f.read(n)
            f.read(4)
            return b
        for _ in range(3):
            rec()
        i1, i2, j1, j2, k1, k2 = struct.unpack("<6i", rec())
        n = (i2 - i1 + 1) * (j2 - j1 + 1) * (k2 - k1 + 1)
        head = f.tell()
        frame = 12 + 8 + 4 * n
        size = os.path.getsize(path)
        nframes = (size - head) // frame
        f.seek(head + (nframes - 1) * frame)
        t = struct.unpack("<f", rec())[0]
        data = np.frombuffer(rec(), dtype="<f4")
    return t, (i1, i2, j1, j2, k1, k2), data


def field(case, slice_dir, number, mesh_list):
    """List of (x nodes, z nodes, 2-D array [k, i]) per mesh for slice <number>, and the output time."""
    out, tt = [], None
    for m, (x0, x1, y0, y1, z0, z1, nx, ny, nz) in enumerate(mesh_list, start=1):
        t, (i1, i2, j1, j2, k1, k2), d = last_frame(os.path.join(slice_dir, f"{case}_{m}_{number}.sf"))
        tt = t
        ni, nk = i2 - i1 + 1, k2 - k1 + 1
        a = d.reshape((nk, ni))
        xs = x0 + (np.arange(i1, i2 + 1)) * (x1 - x0) / nx
        zs = z0 + (np.arange(k1, k2 + 1)) * (z1 - z0) / nz
        out.append((xs, zs, a))
    return out, tt


def contour(case, parts, t, title, label, fname, norm=None, cmap="inferno", vmin=None, vmax=None, hline=None):
    fig, ax = plt.subplots(figsize=(10, 4.4), dpi=130)
    im = None
    cmap = plt.get_cmap(cmap).copy()
    cmap.set_under("#eeeeee")
    for xs, zs, a in parts:
        im = ax.pcolormesh(xs, zs, a, shading="gouraud", cmap=cmap, norm=norm, vmin=None if norm else vmin, vmax=None if norm else vmax, rasterized=True)
    if hline:
        ax.axhline(hline, color="w", ls="--", lw=0.9)
        ax.text(1840, hline + 8, f"reference plume height {hline:.0f} m", color="w", ha="right", fontsize=8)
    ax.set_xlim(0, 1850)
    ax.set_ylim(0, 800)
    ax.set_aspect("equal")
    ax.set_xlabel("Distance downwind (m)")
    ax.set_ylabel("Height (m)")
    ax.set_title(f"{title}, y = 0 plane, t = {t:.0f} s")
    fig.colorbar(im, ax=ax, label=label, shrink=0.85, pad=0.02)
    fig.tight_layout()
    fig.savefig(fname)
    plt.close(fig)


def main(case, run_dir, slice_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    ref = REFERENCE[case]
    rows = [r for r in list(csv.reader(open(os.path.join(run_dir, f"{case}_devc.csv"))))[2:] if r]
    t = [float(a) for a, b in rows]
    z = [float(b) for a, b in rows]
    win = [b for a, b in zip(t, z) if a >= 400]
    mean, med, sd = statistics.mean(win), statistics.median(win), statistics.pstdev(win)
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=130)
    ax.axvspan(400, 900, color="0.92", zorder=0)
    ax.plot(t, z, color="#c2410c", lw=1, label="FDS, height of the peak SO2 concentration")
    ax.axhline(ref, color="k", ls="--", label=f"Empirical correlation {ref:.0f} m")
    ax.axhline(mean, color="#1d4ed8", ls=":", label=f"FDS mean 400-900 s: {mean:.0f} m")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Plume height (m)")
    ax.set_title(f"Plume rise, dT/dz = {LAPSE[case]} K/km")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, f"{case}_height.png"))
    plt.close(fig)
    mesh_list = meshes(os.path.join(run_dir, f"{case}.smv"))
    so2, ts = field(case, slice_dir, 7, mesh_list)
    peak = max(float(a.max()) for _, _, a in so2)
    contour(case, so2, ts, "SO$_2$ mass fraction", "SO$_2$ mass fraction (kg/kg)", os.path.join(out_dir, f"{case}_so2.png"),
            norm=LogNorm(vmin=max(peak * 1e-4, 1e-12), vmax=peak), cmap="viridis", hline=ref)
    tmp, ts = field(case, slice_dir, 5, mesh_list)
    contour(case, tmp, ts, "Temperature", "Temperature (degC)", os.path.join(out_dir, f"{case}_temperature.png"), cmap="coolwarm",
            vmin=min(float(a.min()) for _, _, a in tmp), vmax=min(float(max(a.max() for _, _, a in tmp)), 60.0))
    print(f"{case}: mean {mean:.1f} m, median {med:.1f} m, sd {sd:.1f} m, min {min(win):.0f}, max {max(win):.0f}, reference {ref:.0f}, last slice time {ts:.1f} s")


if __name__ == "__main__":
    main(*sys.argv[1:5])
