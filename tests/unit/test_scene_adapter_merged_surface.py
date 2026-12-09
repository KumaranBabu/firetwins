"""Boundary patches of one result are drawn as one mesh (they used to replace each other, so only the last showed)."""
import numpy as np
import pytest

pv = pytest.importorskip("pyvista")

from pyfds.gui.results.scene_adapter_items import MergedSurface, merge_surfaces
from pyfds.results.viz.primitives import GridSurface


class _Node:
    id = "root/Boundaries/T/Mesh 1"
    label = "Mesh 1"


def _patch(x0, n=3):
    a = np.linspace(0, 1, n)
    y, z = np.meshgrid(a, a, indexing="ij")
    x = np.full_like(y, x0)
    return GridSurface("T", x[:, :, None], y[:, :, None], z[:, :, None], (x0 + y)[:, :, None], "C") if False else \
        GridSurface(*_args(x, y, z, x0 + y))


def _args(x, y, z, v):
    import inspect
    names = list(inspect.signature(GridSurface).parameters)
    vals = {"name": "T", "x": x[:, :, None], "y": y[:, :, None], "z": z[:, :, None], "values": v[:, :, None],
            "quantity": "T", "units": "C"}
    return [vals[n] for n in names if n in vals]


def test_patches_become_one_mesh_with_all_cells():
    items = [(_Node(), _patch(float(i))) for i in range(5)]
    out = merge_surfaces(items)
    assert len(out) == 1 and isinstance(out[0][1], MergedSurface)
    mesh = out[0][1].mesh
    assert mesh.n_cells == 5 * 4                      # 3x3 nodes = 2x2 cells per patch
    assert mesh["v"].size == mesh.n_points == 5 * 9


def test_other_primitives_are_untouched():
    n = _Node()
    assert merge_surfaces([(n, "x")]) == [(n, "x")]


def test_cached_mesh_is_reused_and_takes_the_new_colours():
    first = [_patch(float(i)) for i in range(3)]
    cache = {}
    out1 = merge_surfaces([(_Node(), p) for p in first], cache)
    m1, before = out1[0][1].mesh, out1[0][1].mesh["v"].copy()
    again = [GridSurface(*_args(p.x[:, :, 0], p.y[:, :, 0], p.z[:, :, 0], p.values[:, :, 0] + 10.0)) for p in first]
    for new, old in zip(again, first):
        new.x, new.y, new.z = old.x, old.y, old.z                  # the dataset hands out the same coordinate arrays
    out2 = merge_surfaces([(_Node(), p) for p in again], cache)
    assert out2[0][1].mesh is m1 and len(cache) == 1
    assert np.allclose(out2[0][1].mesh["v"], before + 10.0)
