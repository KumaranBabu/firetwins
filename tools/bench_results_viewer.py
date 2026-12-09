"""Benchmark of the results-viewer pipeline on one FDS run (.smv).

Stages, per result kind (slice2d, slice3d, boundary, smoke3d, particles, plot3d, isosurface ...):

  open     parse_smv + ResultsViewer.open_results + build tree
  index    first open of the binary streams with no .pyfcache (cold) and with it (warm)
  data     viewer.frame(t): files -> numpy -> primitives (the frame cache is cleared every frame)
  draw     SceneAdapter.draw(frame): primitives -> VTK actors
  render   plotter.render() / screenshot, off-screen

It works on a COPY of the run (default: a folder under --work) so the .pyfcache files of the original are never
touched.  Run:  python tools/bench_results_viewer.py examples/example-2/couch.smv --work F:/scratch/bench --profile
"""
from __future__ import annotations

import argparse
import cProfile
import io
import json
import os
import pstats
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np                      # noqa: E402


def timed(fn, *a, **k):
    t0 = time.perf_counter()
    out = fn(*a, **k)
    return out, time.perf_counter() - t0


def stat(xs):
    xs = sorted(xs)
    return {"n": len(xs), "mean": float(np.mean(xs)), "median": xs[len(xs) // 2], "p95": xs[min(len(xs) - 1, int(len(xs) * .95))],
            "max": xs[-1]} if xs else {"n": 0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("smv")
    ap.add_argument("--work", default="F:/scratch/bench_results_viewer", help="folder for the working copy")
    ap.add_argument("--frames", type=int, default=12, help="frames sampled per kind")
    ap.add_argument("--leaves", type=int, default=4, help="leaves of a kind activated together (a multi-mesh model has many)")
    ap.add_argument("--size", default="1280x720")
    ap.add_argument("--profile", action="store_true", help="cProfile the slowest kind")
    ap.add_argument("--json", default=None)
    ap.add_argument("--kinds", default=None, help="comma list; default all that exist")
    args = ap.parse_args()

    src = Path(args.smv).resolve()
    work = Path(args.work)
    if work.exists():
        shutil.rmtree(work)
    t0 = time.perf_counter()
    shutil.copytree(src.parent, work, ignore=shutil.ignore_patterns("*.pyfcache", "*.pyfstats", "*.pyfds", "*.bak*", "*.~*"))
    print(f"copy of {src.parent} -> {work}: {time.perf_counter() - t0:.1f} s")
    smv = work / src.name
    w, h = (int(x) for x in args.size.split("x"))
    res: dict = {"run": str(src), "size": [w, h]}

    from pyfds.api import FdsApi
    from pyfds.results.viz.fds_run import parse_smv
    from pyfds.results.viz.streams import open_stream

    _, res["parse_smv_s"] = timed(parse_smv, str(smv))
    api = FdsApi()
    viewer = api.viewer
    _, res["open_results_s"] = timed(viewer.open_results, str(smv))
    print(f"parse_smv {res['parse_smv_s']:.3f} s   open_results (parse + tree + first-view) {res['open_results_s']:.3f} s")

    leaves = [n for n in viewer.tree.leaves() if n.kind not in ("view", "devices")]
    by_kind = defaultdict(list)
    for n in leaves:
        by_kind[n.kind].append(n)
    print("leaves:", {k: len(v) for k, v in by_kind.items()})
    sizes = defaultdict(int)
    for p in work.iterdir():
        sizes[p.suffix] += p.stat().st_size
    res["bytes_by_ext"] = dict(sizes)

    # -- index: cold vs warm ----------------------------------------------------------------------------------
    idx = {}
    stream_kind = {"slice2d": "slice", "slice3d": "slice", "boundary": "boundary", "smoke3d": "smoke3d", "particles": "particles",
                   "isosurface": "isosurface", "slice_vectors": "slice"}
    for kind, ls in by_kind.items():
        sk = stream_kind.get(kind)
        if not sk:
            continue
        files = [str(viewer.run.resolve(n.files[0])) for n in ls[:args.leaves * 4] if n.files]
        for f in files:
            for c in (f + ".pyfcache",):
                if os.path.exists(c):
                    os.remove(c)
        cold = [timed(open_stream, sk, f)[1] for f in files]
        warm = [timed(open_stream, sk, f)[1] for f in files]
        tm = []
        for f in files:                                  # times of every frame
            s = open_stream(sk, f)
            tm.append(timed(lambda s=s: s.times)[1])
        idx[kind] = {"files": len(files), "mb": sum(os.path.getsize(f) for f in files) / 1e6, "cold_s": sum(cold),
                     "warm_s": sum(warm), "times_s": sum(tm)}
        print(f"index {kind:14s} {len(files):3d} files {idx[kind]['mb']:8.1f} MB   cold {sum(cold):.3f} s   warm {sum(warm):.3f} s   times {sum(tm):.3f} s")
    res["index"] = idx

    # -- per kind: data / draw / render --------------------------------------------------------------------------
    import pyvista as pv
    from pyfds.gui.results.scene_adapter import SceneAdapter
    pl = pv.Plotter(off_screen=True, window_size=(w, h))
    ad = SceneAdapter(pl)
    out = {}
    wanted = args.kinds.split(",") if args.kinds else list(by_kind)
    for kind in wanted:
        ls = by_kind.get(kind)
        if not ls:
            continue
        for n in list(viewer.active_leaves()):
            viewer.deactivate(n.id)
        viewer.viz.general.begin_playback_on_activation = False
        use = ls[:args.leaves]
        for n in use:
            viewer.activate(n.id)
        tl = viewer.timeline()
        if len(tl) == 0:
            print(f"{kind}: no timeline")
            continue
        ts = [float(tl[i]) for i in np.linspace(0, len(tl) - 1, min(args.frames, len(tl))).astype(int)]
        d, dr, rd = [], [], []
        n_actors = 0
        for t in ts:
            viewer._pcache.clear()
            fr, dt = timed(viewer.frame, t)
            d.append(dt)
            n_actors, dt = timed(ad.draw, fr, viewer.viz, True)
            dr.append(dt)
            _, dt = timed(pl.screenshot, return_img=True)
            rd.append(dt)
        # second pass with the cache warm: what a replayed frame costs
        _, warm = timed(lambda: [viewer.frame(t) for t in ts])
        out[kind] = {"leaves": len(use), "frames": len(ts), "data": stat(d), "draw": stat(dr), "render": stat(rd),
                     "cached_frame_s": warm / len(ts), "actors": int(n_actors) if isinstance(n_actors, (int, np.integer)) else None}
        sd, sr, sw = out[kind]["data"], out[kind]["draw"], out[kind]["render"]
        print(f"{kind:14s} x{len(use)} leaves  data {sd['median']*1e3:7.1f} ms (p95 {sd['p95']*1e3:7.1f})   draw {sr['median']*1e3:7.1f} ms   "
              f"render {sw['median']*1e3:7.1f} ms   cached {out[kind]['cached_frame_s']*1e3:6.2f} ms")
    res["kinds"] = out

    # -- everything on at once (what the user actually does) -------------------------------------------------------
    for n in list(viewer.active_leaves()):
        viewer.deactivate(n.id)
    for kind in ("slice2d", "boundary", "smoke3d", "particles"):
        for n in by_kind.get(kind, [])[:args.leaves]:
            viewer.activate(n.id)
    tl = viewer.timeline()
    if len(tl):
        ts = [float(tl[i]) for i in np.linspace(0, len(tl) - 1, min(args.frames, len(tl))).astype(int)]
        tot = []
        for t in ts:
            viewer._pcache.clear()
            t0 = time.perf_counter()
            fr = viewer.frame(t)
            ad.draw(fr, viewer.viz, True)
            pl.screenshot(return_img=True)
            tot.append(time.perf_counter() - t0)
        res["combined"] = stat(tot)
        print(f"COMBINED (slices+boundary+smoke+particles): median {res['combined']['median']*1e3:.0f} ms/frame = {1 / res['combined']['median']:.1f} fps")

    # -- profile the slowest kind -----------------------------------------------------------------------------------
    if args.profile and out:
        worst = max(out, key=lambda k: out[k]["data"]["median"] + out[k]["draw"]["median"] + out[k]["render"]["median"])
        print(f"\nprofile of {worst}")
        for n in list(viewer.active_leaves()):
            viewer.deactivate(n.id)
        for n in by_kind[worst][:args.leaves]:
            viewer.activate(n.id)
        tl = viewer.timeline()
        ts = [float(tl[i]) for i in np.linspace(0, len(tl) - 1, min(args.frames, len(tl))).astype(int)]
        pr = cProfile.Profile()
        pr.enable()
        for t in ts:
            viewer._pcache.clear()
            ad.draw(viewer.frame(t), viewer.viz, True)
            pl.screenshot(return_img=True)
        pr.disable()
        s = io.StringIO()
        pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(28)
        print(s.getvalue())
        res["profile_kind"] = worst
    pl.close()
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
