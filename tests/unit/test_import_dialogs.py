"""File > Import > Geometry / BIM and Model > Generate Obstructions from BIM (dialogs), plus the backend they rely on."""
from __future__ import annotations

import os
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QDialogButtonBox  # noqa: E402

from pyfds.api import FdsApi  # noqa: E402
from tests.unit.test_b3_import_export import _make_ifc  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def qapp():
    yield QApplication.instance() or QApplication([])


def _pump(worker, app, timeout=60):
    t0 = time.time()
    while worker.isRunning() and time.time() - t0 < timeout:
        app.processEvents()
        time.sleep(0.02)
    worker.wait()
    app.processEvents()


def _obj(tmp_path, name="box.obj"):
    p = tmp_path / name
    p.write_text("v 0 0 0\nv 1000 0 0\nv 0 1000 0\nv 0 0 1000\nf 1 3 2\nf 1 2 4\nf 1 4 3\nf 2 3 4\n")
    return str(p)


def test_isolated_run_can_be_cancelled():
    from pyfds.execution.isolated import WorkerCancelled, run_isolated
    cancel = threading.Event()
    threading.Timer(0.5, cancel.set).start()
    t0 = time.time()
    with pytest.raises(WorkerCancelled):
        run_isolated("time:sleep", 30, cancel=cancel, timeout=60)
    assert time.time() - t0 < 20


def test_ifc_summary_and_storey_filter_and_skipped_list(tmp_path):
    from pyfds.io.ifc_importer import ifc_summary
    from pyfds.io.mesh_importers import import_geometry_report
    p = str(_make_ifc(tmp_path / "b.ifc"))
    s = ifc_summary(p)
    assert s["classes"] == {"IfcSlab": 1, "IfcWall": 1} and s["storeys"] == ["Level 1"]
    assert len(import_geometry_report(p)["geoms"]) == 2
    assert len(import_geometry_report(p, storey="Level 1")["geoms"]) == 2
    with pytest.raises(ValueError, match="no building elements"):
        import_geometry_report(p, storey="Nowhere")
    assert import_geometry_report(p)["skipped"] == []


def test_dialog_imports_obj_in_mm_through_a_worker(tmp_path):
    from pyfds.gui.import_geometry_dialog import ImportGeometryDialog
    api = FdsApi()
    d = ImportGeometryDialog(api, None, _obj(tmp_path))
    d.units_combo.setCurrentText("mm")
    w = d.start_import()
    _pump(w, QApplication.instance())
    assert d.result() == 1
    g = api.geom.all()[0]
    assert abs(g.bbox()[1] - 1.0) < 1e-9                       # 1000 mm -> 1 m
    assert "Imported 1 shape" in d.summary
    api.history.undo()
    assert api.geom.all() == []                                # one undo step


def test_dialog_ifc_filters_and_closed_formats(tmp_path):
    from pyfds.gui.import_geometry_dialog import ImportGeometryDialog
    api = FdsApi()
    d = ImportGeometryDialog(api, None)
    d.path_edit.setText(str(tmp_path / "x.dwg"))
    d.path_changed()
    assert d.start_import() is None and "closed format" in d.status.text()
    ifc = str(_make_ifc(tmp_path / "b.ifc"))
    d.path_edit.setText(ifc)
    d.fill_ifc({"classes": {"IfcSlab": 1, "IfcWall": 1}, "storeys": ["Level 1"]})
    d.ifc_box.setVisible(True)
    from PySide6.QtCore import Qt
    d.class_list.item(0).setCheckState(Qt.Unchecked)           # drop IfcSlab
    d.units_combo.setCurrentText("mm")
    o = d.options()
    assert o["types"] == ["IfcWall"] and "units" not in o
    w = d.start_import()
    _pump(w, QApplication.instance())
    assert [g.bim_type for g in api.geom.all()] == ["IfcWall"]


def test_dialog_reports_failure_and_cancel(tmp_path):
    from pyfds.gui.import_geometry_dialog import ImportGeometryDialog
    api = FdsApi()
    bad = tmp_path / "bad.obj"
    bad.write_text("v 0 0 0\nf 1 2 3\n")
    d = ImportGeometryDialog(api, None, str(bad))
    _pump(d.start_import(), QApplication.instance())
    assert "Import failed" in d.status.text() and api.geom.all() == []
    assert d.import_button.isEnabled()


def test_bim_dialog_generates_with_surface_per_class(tmp_path):
    from pyfds.gui.bim_dialog import BimDialog
    api = FdsApi()
    api.meshes.add_mesh((22, 10, 10), (-1, 10, -1, 4, -1, 4))
    api.geom.import_file(str(_make_ifc(tmp_path / "b.ifc")))
    api.surfaces.add(__import__("pyfds.domain.model", fromlist=["Surface"]).Surface(name="GYPSUM"))
    d = BimDialog(api)
    assert "2 shape(s)" in d.info.text() and "cells of" in d.info.text()
    d._rows["IfcSlab"][0].setChecked(False)
    assert "1 shape(s)" in d.info.text()
    d._rows["IfcWall"][1].setCurrentText("GYPSUM")
    made = d.generate()
    assert made and all(o.surface_id == "GYPSUM" for o in made)
    assert [g.bim_type for g in api.geom.all()] == ["IfcSlab"]   # only the converted class was removed


def test_bim_dialog_needs_a_mesh(tmp_path):
    from pyfds.gui.bim_dialog import BimDialog
    api = FdsApi()
    api.geom.import_file(str(_make_ifc(tmp_path / "b.ifc")))
    d = BimDialog(api)
    assert "no mesh" in d.info.text()
    assert not d.buttons.button(QDialogButtonBox.Ok).isEnabled()


def test_menu_entries_exist():
    from pyfds.gui.actions.file_menu import FILE_MENU
    ids = [getattr(i, "id", None) for sub in FILE_MENU if hasattr(sub, "items") for i in sub.items]
    assert "file.import.geometry" in ids
    from pyfds.gui.main_window import MainWindow
    w = MainWindow(FdsApi())
    texts = [a.text().replace("&", "") for m in w.menuBar().findChildren(type(w.menuBar().addMenu("x"))) for a in m.actions()]
    assert any("Generate Model from BIM" in t for t in texts)
    w.close()


def test_editor_has_the_standard_file_and_edit_shortcuts_without_clashes():
    from collections import Counter
    from PySide6.QtGui import QAction
    from pyfds.gui.main_window import MainWindow
    w = MainWindow(FdsApi())
    keys = {a.text().replace("&", ""): a.shortcut().toString() for a in w.findChildren(QAction)}
    for label, key in [("New", "Ctrl+N"), ("Open...", "Ctrl+O"), ("Save", "Ctrl+S"), ("Save As...", "Ctrl+Shift+S"),
                       ("Print...", "Ctrl+P"), ("Undo", "Ctrl+Z"), ("Redo", "Ctrl+Y"), ("Duplicate", "Ctrl+D")]:
        assert keys.get(label) == key, label
    dupes = [k for k, n in Counter(a.shortcut().toString() for a in w.findChildren(QAction) if a.shortcut().toString()).items() if n > 1]
    assert dupes == []
    w.close()


def test_convert_to_blocks_needs_a_mesh(monkeypatch):
    from pyfds.gui.main_window import MainWindow
    from PySide6.QtWidgets import QMessageBox
    w = MainWindow(FdsApi())
    shown = {}
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: shown.setdefault("info", a[2]))
    assert w._on_convert_to_blocks() == [] and "mesh" in shown["info"]
    w.close()
