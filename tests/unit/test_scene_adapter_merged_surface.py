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
