"""While playing or dragging the slider the 3D volumes are thinned harder; at rest they keep the normal detail."""
import numpy as np

from pyfds.api import FdsApi
from pyfds.results.viz.primitives import RectilinearVolume
from pyfds.results.viz.tree import NavNode


def _vol(n):
    a = np.linspace(0, 1, n)
    v = np.zeros((n, n, n))
    return RectilinearVolume("m", "SOOT DENSITY", "", a, a, a, v, "smoke", v)


def test_live_lod_thins_more_and_is_cached_separately():
    viewer = FdsApi().viewer

    class DS:
        calls = 0

        def primitives(self, leaf, t):
            DS.calls += 1
            return [_vol(101)]                         # 1.03M nodes: under the normal limit (1.5M), over the live one (250k)

    viewer.dataset = DS()
    leaf = NavNode(id="a/b", label="b", kind="smoke3d")
    normal = viewer._primitives(leaf, 1.0)[0].values.size
    viewer.live_lod = True
    live = viewer._primitives(leaf, 1.0)[0].values.size
    assert live < 250_000 < normal <= 1_500_000 and normal == 101 ** 3
    viewer._primitives(leaf, 1.0)
    assert DS.calls == 2                               # each mode is cached on its own
    viewer.live_lod = False
    assert viewer._primitives(leaf, 1.0)[0].values.size == normal and DS.calls == 2
