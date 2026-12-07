"""Review M11/M12: incremental scene update keeps unchanged actors; the project tree skips no-op rebuilds."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pyvista as pv
from PySide6.QtWidgets import QApplication

from pyfds.gui.viewport_diff import SceneDiff, mesh_digest

_app = QApplication.instance() or QApplication([])


class FakePlotter:
    def __init__(self):
        self.clears, self.removed = 0, []

    def clear(self):
        self.clears += 1

    def remove_actor(self, actor, render=True):
        self.removed.append(actor)


def _items(sigs, made):
    def builder(s):
        def build():
            made.append(s)
            return f"actor-{s}-{len(made)}"
        return build
    return [(s, builder(s)) for s in sigs]


def test_unchanged_items_are_kept_and_only_the_difference_is_touched():
    p, made = FakePlotter(), []
    d = SceneDiff(p)
    rebuilt, first = d.sync("f", _items(["a", "b", "c"], made))
    assert rebuilt and p.clears == 1 and made == ["a", "b", "c"]
    rebuilt, second = d.sync("f", _items(["a", "b", "d"], made))
    assert not rebuilt and p.clears == 1
    assert made == ["a", "b", "c", "d"]                 # only "d" was built
    assert second[:2] == first[:2] and d.reused == 2
    assert p.removed == [first[2]]                       # only "c" was removed


def test_duplicate_signatures_keep_their_own_actors():
    p, made = FakePlotter(), []
    d = SceneDiff(p)
    _, first = d.sync("f", _items(["a", "a"], made))
    _, second = d.sync("f", _items(["a"], made))
    assert len(made) == 2 and len(p.removed) == 1 and second[0] in first


def test_frame_change_rebuilds_everything():
    p, made = FakePlotter(), []
    d = SceneDiff(p)
    d.sync("f1", _items(["a"], made))
    rebuilt, _ = d.sync("f2", _items(["a"], made))
    assert rebuilt and p.clears == 2 and made == ["a", "a"]


def test_mesh_digest_follows_geometry():
    a = pv.Box(bounds=(0, 1, 0, 1, 0, 1))
    b = pv.Box(bounds=(0, 1, 0, 1, 0, 1))
    c = pv.Box(bounds=(0, 2, 0, 1, 0, 1))
    assert mesh_digest(a) == mesh_digest(b) != mesh_digest(c)


def test_explorer_skips_rebuild_when_no_row_changes():
    from pyfds.api import FdsApi
    from pyfds.gui.main_window.explorer import ProjectExplorer
    api = FdsApi()
    tree = ProjectExplorer(api)
    o = api.obstructions.add_obstruction([0, 1, 0, 1, 0, 1], name="a")
    first_item = tree.category_item("obstructions").child(0)
    tree.refresh()
    assert tree.category_item("obstructions").child(0) is first_item          # nothing changed: same items
    api.obstructions.rename(o, "b") if hasattr(api.obstructions, "rename") else setattr(o, "name", "b")
    tree.refresh()
    assert tree.category_item("obstructions").child(0).text(0) == "b"
