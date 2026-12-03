"""Smoke tests — MainWindow app shell (src/pyfds/gui/main_window.py). (part 5 of 6)."""


from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app

def _make_window():
    from pyfds.gui.main_window import MainWindow
    from pyfds.api import FdsApi
    return MainWindow(FdsApi())


def test_find_entity_by_name_matches_case_insensitive_substring():
    from PySide6.QtCore import Qt
    from pyfds.api import FdsApi
    from pyfds.gui.main_window import ProjectExplorer

    api = FdsApi()
    api.obstructions.add_obstruction(xb=[0, 1, 0, 1, 0, 1], name="Burner_Box")
    explorer = ProjectExplorer(api)

    match = explorer.find_entity_by_name("burner")

    assert match is not None
    assert match.data(0, Qt.UserRole)[1].name == "Burner_Box"
    explorer.shutdown()

def test_find_entity_by_name_no_match_returns_none():
    from pyfds.api import FdsApi
    from pyfds.gui.main_window import ProjectExplorer

    api = FdsApi()
    api.obstructions.add_obstruction(xb=[0, 1, 0, 1, 0, 1], name="box1")
    explorer = ProjectExplorer(api)

    assert explorer.find_entity_by_name("nope") is None
    explorer.shutdown()

def test_on_find_selects_matching_row(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    window.api.obstructions.add_obstruction(xb=[0, 1, 0, 1, 0, 1], name="target_box")
    monkeypatch.setattr(main_window_mod.QInputDialog, "getText", lambda *a, **k: ("target", True))

    window._on_find()

    assert window.explorer.selected()[1].name == "target_box"
    window.close()

def test_on_find_shows_message_when_nothing_matches(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QInputDialog, "getText", lambda *a, **k: ("nope", True))
    shown = {}
    monkeypatch.setattr(main_window_mod.QMessageBox, "information", lambda *a, **k: shown.setdefault("info", True))

    window._on_find()

    assert shown.get("info") is True
    window.close()

def _window_with_shape(tmp_path):
    window = _make_window()
    window.api.meshes.add_mesh((20, 20, 20), (-1, 3, -1, 3, -1, 3))
    obj = tmp_path / "box.obj"
    pts = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    fs = [(1, 3, 2), (1, 4, 3), (5, 6, 7), (5, 7, 8), (1, 2, 6), (1, 6, 5), (3, 4, 8), (3, 8, 7), (2, 3, 7), (2, 7, 6), (1, 5, 8), (1, 8, 4)]
    obj.write_text("".join(f"v {x} {y} {z}\n" for x, y, z in pts) + "".join(f"f {a} {b} {c}\n" for a, b, c in fs))
    window.api.geom.import_file(str(obj), name="Box")
    return window

def test_convert_to_blocks_converts_a_shape_in_one_undo_step(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod
    window = _window_with_shape(tmp_path)
    shown = {}
    monkeypatch.setattr(main_window_mod.QMessageBox, "information", lambda *a, **k: shown.setdefault("info", a[2]))
    made = window._on_convert_to_blocks("Box", "solid")
    assert made and len(window.api.obstructions.all()) == len(made)
    assert [g.name for g in window.api.geom.all()] == ["Box"]          # the shape is kept
    assert "Created" in shown["info"]
    window.api.history.undo()
    assert window.api.obstructions.all() == []
    window.close()

def test_convert_to_blocks_cancelled_does_nothing(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod
    window = _window_with_shape(tmp_path)
    monkeypatch.setattr(main_window_mod.QInputDialog, "getItem", lambda *a, **k: ("", False))
    assert window._on_convert_to_blocks() == []
    assert window.api.obstructions.all() == []
    window.close()

def test_convert_to_blocks_error_shows_critical(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod
    window = _window_with_shape(tmp_path)
    def _raise(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(window.api.geom, "convert_to_blocks", _raise)
    shown = {}
    monkeypatch.setattr(main_window_mod.QMessageBox, "critical", lambda *a, **k: shown.setdefault("crit", True))
    assert window._on_convert_to_blocks("Box", "solid") == []
    assert shown.get("crit") is True
    window.close()

def test_export_db_materials_writes_file(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    out_path = str(tmp_path / "materials.json")
    monkeypatch.setattr(main_window_mod.QFileDialog, "getSaveFileName", lambda *a, **k: (out_path, ""))
    monkeypatch.setattr(main_window_mod.QMessageBox, "information", lambda *a, **k: None)

    window._on_export_db("materials")

    import os
    assert os.path.exists(out_path)
    window.close()

def test_export_db_cancelled_does_nothing(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QFileDialog, "getSaveFileName", lambda *a, **k: ("", ""))
    called = {"export": False}
    monkeypatch.setattr(window.api.engineering, "export_surfaces", lambda p: called.__setitem__("export", True))

    window._on_export_db("surfaces")

    assert called["export"] is False
    window.close()

def test_export_db_all_writes_folder(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    out_dir = str(tmp_path / "db_export")
    monkeypatch.setattr(main_window_mod.QFileDialog, "getExistingDirectory", lambda *a, **k: out_dir)
    monkeypatch.setattr(main_window_mod.QMessageBox, "information", lambda *a, **k: None)

    window._on_export_db_all()

    import os
    assert os.path.isdir(out_dir)
    assert len(os.listdir(out_dir)) > 0
    window.close()

def test_resume_simulation_success_shows_completion_dialog(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod
    from pyfds.automation.orchestrator import OrchestratorResult

    window = _make_window()
    fds_path = str(tmp_path / "case.fds")
    monkeypatch.setattr(main_window_mod.QFileDialog, "getOpenFileName", lambda *a, **k: (fds_path, ""))
    monkeypatch.setattr(main_window_mod.QInputDialog, "getInt", lambda *a, **k: (2, True))

    received = {}
    monkeypatch.setattr(
        window.api.execution, "resume_from_checkpoint",
        lambda path, **k: received.update(path=path, **k) or OrchestratorResult(
            success=True, wall_time_seconds=5.0, output_dir=str(tmp_path)
        ),
    )
    shown = {}
    monkeypatch.setattr(main_window_mod.QMessageBox, "information", lambda *a, **k: shown.setdefault("info", True))

    window._on_resume_simulation()
    window._poll_resume_future()

    assert shown.get("info") is True
    assert received["path"] == fds_path
    assert received["num_processes"] == 2
    window.close()

def test_resume_simulation_failure_shows_warning(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod
    from pyfds.automation.orchestrator import OrchestratorResult

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QFileDialog, "getOpenFileName", lambda *a, **k: (str(tmp_path / "c.fds"), ""))
    monkeypatch.setattr(main_window_mod.QInputDialog, "getInt", lambda *a, **k: (1, True))
    monkeypatch.setattr(
        window.api.execution, "resume_from_checkpoint",
        lambda path, **k: OrchestratorResult(success=False, error="checkpoint missing"),
    )
    shown = {}
    monkeypatch.setattr(main_window_mod.QMessageBox, "warning", lambda *a, **k: shown.setdefault("warn", True))

    window._on_resume_simulation()
    window._poll_resume_future()

    assert shown.get("warn") is True
    window.close()

def test_resume_simulation_cancelled_at_file_picker_does_nothing(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QFileDialog, "getOpenFileName", lambda *a, **k: ("", ""))
    called = {"resume": False}
    monkeypatch.setattr(window.api.execution, "resume_from_checkpoint", lambda *a, **k: called.__setitem__("resume", True))

    window._on_resume_simulation()

    assert called["resume"] is False
    window.close()

def test_resume_simulation_cancelled_at_process_count_does_nothing(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QFileDialog, "getOpenFileName", lambda *a, **k: (str(tmp_path / "c.fds"), ""))
    monkeypatch.setattr(main_window_mod.QInputDialog, "getInt", lambda *a, **k: (1, False))
    called = {"resume": False}
    monkeypatch.setattr(window.api.execution, "resume_from_checkpoint", lambda *a, **k: called.__setitem__("resume", True))

    window._on_resume_simulation()

    assert called["resume"] is False
    window.close()

def test_openmp_environment_sets_thread_count_and_is_undoable(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QInputDialog, "getInt", lambda *a, **k: (4, True))

    window._on_openmp_environment()

    assert window.api.project.misc.openmp_threads == 4
    window.api.history.undo()
    assert window.api.project.misc.openmp_threads is None
    window.close()

def test_openmp_environment_zero_means_auto_unset(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    window.api.project.misc.openmp_threads = 8
    monkeypatch.setattr(main_window_mod.QInputDialog, "getInt", lambda *a, **k: (0, True))

    window._on_openmp_environment()

    assert window.api.project.misc.openmp_threads is None
    window.close()

def test_openmp_environment_cancelled_does_nothing(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QInputDialog, "getInt", lambda *a, **k: (4, False))

    window._on_openmp_environment()

    assert window.api.project.misc.openmp_threads is None
    window.close()

def test_open_results_folder_opens_url(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path))
    opened = {}
    monkeypatch.setattr(main_window_mod.QDesktopServices, "openUrl", lambda url: opened.setdefault("url", url))

    window._on_open_results_folder()

    assert "url" in opened
    window.close()

def test_open_results_folder_cancelled_does_nothing(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QFileDialog, "getExistingDirectory", lambda *a, **k: "")
    opened = {"called": False}
    monkeypatch.setattr(main_window_mod.QDesktopServices, "openUrl", lambda url: opened.__setitem__("called", True))

    window._on_open_results_folder()

    assert opened["called"] is False
    window.close()

def test_open_doc_opens_existing_file(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    doc = tmp_path / "guide.pdf"
    doc.write_text("fake pdf")
    opened = {}
    monkeypatch.setattr(main_window_mod.QDesktopServices, "openUrl", lambda url: opened.setdefault("url", url))

    window._on_open_doc(doc)

    assert "url" in opened
    window.close()

def test_open_doc_missing_file_shows_message(monkeypatch, tmp_path):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    missing = tmp_path / "does_not_exist.pdf"
    shown = {}
    monkeypatch.setattr(main_window_mod.QMessageBox, "information", lambda *a, **k: shown.setdefault("info", True))
    opened = {"called": False}
    monkeypatch.setattr(main_window_mod.QDesktopServices, "openUrl", lambda url: opened.__setitem__("called", True))

    window._on_open_doc(missing)

    assert shown.get("info") is True
    assert opened["called"] is False
    window.close()

def test_about_dialog_does_not_raise(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    monkeypatch.setattr(main_window_mod.QMessageBox, "about", lambda *a, **k: None)

    window._on_about()  # must not raise
    window.close()

def test_find_matches_name_tag_and_type_and_selects_all(monkeypatch):
    from tests.mw_proxy import main_window_mod

    window = _make_window()
    a = window.api.obstructions.add_obstruction(xb=[0, 1, 0, 1, 0, 1], name="wall_a")
    b = window.api.obstructions.add_obstruction(xb=[2, 3, 0, 1, 0, 1], name="wall_b")
    window.api.obstructions.add_obstruction(xb=[4, 5, 0, 1, 0, 1], name="desk")
    a.tags.append("structure")
    b.tags.append("structure")
    ex = window.explorer
    assert [r.data(0, 256)[1].name for r in ex.find_matches("wall")] == ["wall_a", "wall_b"]
    assert len(ex.find_matches("tag:structure")) == 2
    assert len(ex.find_matches("name:structure")) == 0          # the prefix limits the field
    assert len(ex.find_matches("structure")) == 2               # plain text also looks at tags
    assert len(ex.find_matches("type:obstruction")) == 3
    assert ex.find_matches("   ") == []
    monkeypatch.setattr(main_window_mod.QInputDialog, "getText", lambda *a_, **k: ("tag:structure", True))
    window._on_find()
    assert {e.name for _attr, e in ex.selected_entities()} == {"wall_a", "wall_b"}
    window.close()

def test_edit_properties_with_several_selected_edits_them_together(monkeypatch):
    from tests.mw_proxy import main_window_mod
    from tests.unit.test_main_window_phase2_part1 import _fake_dialog_returning

    window = _make_window()
    a = window.api.devices.add_thermocouple([1, 1, 1], devc_id="TA")
    b = window.api.devices.add_thermocouple([2, 1, 1], devc_id="TB")
    window.explorer.select_entities([("devices", a), ("devices", b)])
    monkeypatch.setattr(main_window_mod, "SchemaFormDialog", _fake_dialog_returning({"setpoint": 70.0}))
    window._on_edit_properties()
    assert a.setpoint == 70.0 and b.setpoint == 70.0
    window.api.history.undo()
    assert a.setpoint != 70.0 and b.setpoint != 70.0
    window.close()


def test_delete_of_a_used_surface_offers_a_replacement(monkeypatch):
    from tests.mw_proxy import main_window_mod
    from pyfds.domain.model import Surface

    window = _make_window()
    window.api.surfaces.add(Surface(name="OLD"))
    window.api.surfaces.add(Surface(name="NEW"))
    window.api.obstructions.add_obstruction(xb=[0, 1, 0, 1, 0, 1], name="o1", surf_id="OLD")
    old = next(s for s in window.api.surfaces.all() if s.name == "OLD")
    window.explorer.select_entity("surfaces", old)
    monkeypatch.setattr(main_window_mod.QMessageBox, "question", lambda *a, **k: main_window_mod.QMessageBox.Yes)
    asked = {}
    monkeypatch.setattr(main_window_mod.QInputDialog, "getItem",
                        lambda parent, title, label, items, *a, **k: (asked.setdefault("items", items) and "NEW", True))
    window._on_delete_selected()
    assert asked["items"][0].startswith("(leave") and "NEW" in asked["items"]
    assert [s.name for s in window.api.surfaces.all()] == ["NEW"]
    assert window.api.obstructions.all()[0].surface_id == "NEW"
    window.close()
