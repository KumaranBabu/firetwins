"""File > Import > Geometry / BIM: one dialog for STL, OBJ, DXF, glTF/GLB, DAE and IFC.

The file is read in a separate process (``run_isolated``) from a worker thread, so a huge or damaged CAD file can neither
freeze the window nor take the program down, and the Cancel button really stops it. The project is changed afterwards, on
the GUI thread, in one undo step (``api.geom.add_imported``). For an IFC the dialog first lists what the file holds
(classes with counts, storeys) so the import can be limited before any geometry is built; elements that could not be
turned into shapes are counted and listed in the result message instead of vanishing.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

FILE_FILTER = ("Geometry and BIM files (*.stl *.obj *.dxf *.gltf *.glb *.dae *.ifc);;"
               "STL (*.stl);;OBJ (*.obj);;DXF 3DFACE (*.dxf);;glTF / GLB (*.gltf *.glb);;COLLADA (*.dae);;"
               "IFC (BIM) (*.ifc);;All files (*)")
_CLOSED = {".fbx": "FBX", ".dwg": "DWG"}
_UNITS = ["mm", "cm", "m", "in", "ft"]


class _Worker(QThread):
    """Runs one read off the GUI thread. ``done(result, error)``; *error* is "" on success, "cancelled" if stopped."""

    done = Signal(object, str)

    def __init__(self, api: Any, kind: str, path: str, options: Dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self._api, self._kind, self._path, self._options = api, kind, path, options
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        from pyfds.api.geom_import import ImportCancelled
        try:
            if self._kind == "summary":
                result = self._api.geom.inspect_ifc(self._path, cancel=self._cancel)
            else:
                result = self._api.geom.parse_file(self._path, cancel=self._cancel, **self._options)
        except ImportCancelled:
            self.done.emit(None, "cancelled")
        except Exception as exc:                      # a damaged file: show it, don't die
            self.done.emit(None, str(exc))
        else:
            self.done.emit(result, "")


class ImportGeometryDialog(QDialog):
    def __init__(self, api: Any, parent: Optional[QWidget] = None, path: str = "") -> None:
        super().__init__(parent)
        self.api = api
        self.setWindowTitle("Import Geometry / BIM")
        self.resize(560, 640)
        self.result_geoms: List[Any] = []
        self.summary = ""
        self._worker: Optional[_Worker] = None
        self._summary_worker: Optional[_Worker] = None
        v = QVBoxLayout(self)

        row = QHBoxLayout()
        self.path_edit = QLineEdit(self)
        self.path_edit.setPlaceholderText("STL, OBJ, DXF, glTF/GLB, DAE or IFC file")
        browse = QPushButton("Browse...", self)
        browse.clicked.connect(lambda _c=False: self.browse())
        row.addWidget(self.path_edit, 1)
        row.addWidget(browse)
        v.addLayout(row)
        self.note = QLabel("FBX and DWG are closed formats: export the model as IFC, glTF, OBJ or STL first.", self)
        self.note.setWordWrap(True)
        v.addWidget(self.note)

        box = QGroupBox("Placement", self)
        form = QFormLayout(box)
        self.units_combo = QComboBox(self)
        self.units_combo.addItems(["Auto (file's own unit, else metres)"] + _UNITS)
        form.addRow("File units", self.units_combo)
        self.up_combo = QComboBox(self)
        self.up_combo.addItems(["Auto (glTF/COLLADA: file's, others: Z)", "Z up", "Y up"])
        form.addRow("Up axis", self.up_combo)
        self.offset = []
        offrow = QHBoxLayout()
        for axis in "XYZ":
            sp = QDoubleSpinBox(self)
            sp.setRange(-1e6, 1e6)
            sp.setDecimals(3)
            sp.setSuffix(f" m {axis}")
            offrow.addWidget(sp)
            self.offset.append(sp)
        form.addRow("Move by", offrow)
        self.surf_combo = QComboBox(self)
        self.surf_combo.setEditable(True)
        names = [s.name for s in self.api.surfaces.all()]
        self.surf_combo.addItems(["INERT"] + [n for n in names if n != "INERT"])
        form.addRow("Surface", self.surf_combo)
        self.merge_check = QCheckBox("Join all elements into one shape", self)
        form.addRow(self.merge_check)
        v.addWidget(box)

        self.ifc_box = QGroupBox("IFC contents", self)
        ifc = QVBoxLayout(self.ifc_box)
        self.ifc_status = QLabel("", self)
        ifc.addWidget(self.ifc_status)
        self.class_list = QListWidget(self)
        ifc.addWidget(self.class_list, 1)
        srow = QFormLayout()
        self.storey_combo = QComboBox(self)
        srow.addRow("Storey", self.storey_combo)
        self.spaces_check = QCheckBox("Also import room volumes (IfcSpace)", self)
        srow.addRow(self.spaces_check)
        ifc.addLayout(srow)
        v.addWidget(self.ifc_box, 1)
        self.ifc_box.setVisible(False)

        self.progress = QProgressBar(self)
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        v.addWidget(self.progress)
        self.status = QLabel("", self)
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self.buttons = QDialogButtonBox(self)
        self.import_button = self.buttons.addButton("Import", QDialogButtonBox.AcceptRole)
        self.cancel_button = self.buttons.addButton(QDialogButtonBox.Cancel)
        self.import_button.clicked.connect(lambda _c=False: self.start_import())
        self.cancel_button.clicked.connect(lambda _c=False: self.cancel())
        v.addWidget(self.buttons)

        self.path_edit.editingFinished.connect(self.path_changed)
        if path:
            self.path_edit.setText(path)
            self.path_changed()

    # -- choosing the file --------------------------------------------------------------------------------------------
    def browse(self) -> None:
        path = QFileDialog.getOpenFileName(self, "Import Geometry / BIM", "", FILE_FILTER)[0]
        if path:
            self.path_edit.setText(path)
            self.path_changed()

    def path(self) -> str:
        return self.path_edit.text().strip().strip('"')

    def path_changed(self) -> None:
        path = self.path()
        ext = Path(path).suffix.lower()
        self.ifc_box.setVisible(ext == ".ifc")
        self.class_list.clear()
        self.storey_combo.clear()
        if ext in _CLOSED:
            self.status.setText(f"{_CLOSED[ext]} is a closed format; export the model as IFC, glTF, OBJ or STL first.")
        elif ext == ".ifc" and Path(path).exists():
            self.ifc_status.setText("Reading what the IFC file contains...")
            self.import_button.setEnabled(False)
            self._summary_worker = _Worker(self.api, "summary", path, {}, self)
            self._summary_worker.done.connect(self._summary_ready)
            self._summary_worker.start()

    def _summary_ready(self, result: Any, error: str) -> None:
        self.import_button.setEnabled(True)
        if error:
            self.ifc_status.setText(error)
            return
        self.fill_ifc(result)

    def fill_ifc(self, summary: Dict[str, Any]) -> None:
        """Show an IFC's classes (all ticked) and storeys; separate from the worker so it can be tested directly."""
        classes = summary.get("classes", {})
        self.ifc_status.setText(f"{sum(classes.values())} elements in {len(classes)} classes. "
                                "Untick the classes you do not need (furniture, equipment...).")
        self.class_list.clear()
        for cls, n in classes.items():
            item = QListWidgetItem(f"{cls}  ({n})")
            item.setData(Qt.UserRole, cls)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.class_list.addItem(item)
        self.storey_combo.clear()
        self.storey_combo.addItem("All storeys", None)
        for s in summary.get("storeys", []):
            self.storey_combo.addItem(s, s)

    # -- options ------------------------------------------------------------------------------------------------------
    def options(self) -> Dict[str, Any]:
        o: Dict[str, Any] = {"surf_id": self.surf_combo.currentText().strip() or "INERT"}
        if self.units_combo.currentIndex() > 0:
            o["units"] = self.units_combo.currentText()
        if self.up_combo.currentIndex() > 0:
            o["up_axis"] = "ZY"[self.up_combo.currentIndex() - 1]
        move = [sp.value() for sp in self.offset]
        if any(move):
            o["translate"] = move
        if Path(self.path()).suffix.lower() == ".ifc":
            o.pop("units", None)                      # an IFC carries its own length unit
            if self.class_list.count():
                ticked = [self.class_list.item(i).data(Qt.UserRole) for i in range(self.class_list.count())
                          if self.class_list.item(i).checkState() == Qt.Checked]
                if len(ticked) < self.class_list.count():
                    o["types"] = ticked
            if self.storey_combo.currentData():
                o["storey"] = self.storey_combo.currentData()
            o["include_spaces"] = self.spaces_check.isChecked()
        return o

    # -- running ------------------------------------------------------------------------------------------------------
    def start_import(self) -> Optional[_Worker]:
        path = self.path()
        ext = Path(path).suffix.lower()
        if ext in _CLOSED:
            self.status.setText(f"{_CLOSED[ext]} is a closed format; export the model as IFC, glTF, OBJ or STL first.")
            return None
        if not path or not Path(path).exists():
            self.status.setText("Choose an existing file.")
            return None
        opts = self.options()
        if "types" in opts and not opts["types"]:
            self.status.setText("Tick at least one IFC class.")
            return None
        self.import_button.setEnabled(False)
        self.progress.setVisible(True)
        self.status.setText("Reading the file (it can be cancelled)...")
        self._worker = _Worker(self.api, "read", path, opts, self)
        self._worker.done.connect(self._parsed)
        self._worker.start()
        return self._worker

    def cancel(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self.status.setText("Cancelling...")
            return
        if self._summary_worker is not None and self._summary_worker.isRunning():
            self._summary_worker.cancel()
        self.reject()

    def _parsed(self, result: Any, error: str) -> None:
        self.progress.setVisible(False)
        self.import_button.setEnabled(True)
        if error == "cancelled":
            self.status.setText("Import cancelled; the model was not changed.")
            return
        if error:
            self.status.setText(f"Import failed: {error}")
            return
        self.finish(result["geoms"], result["skipped"])

    def finish(self, geoms: List[Any], skipped: List[str]) -> None:
        """Add the parsed shapes (GUI thread, one undo step) and report what happened."""
        try:
            added = self.api.geom.add_imported(geoms, Path(self.path()).name, merge=self.merge_check.isChecked(),
                                               name=Path(self.path()).stem)
        except (ValueError, KeyError) as exc:
            self.status.setText(f"Import failed: {exc}")
            return
        self.result_geoms = added if isinstance(added, list) else [added]
        tris = sum(len(g.faces) for g in self.result_geoms)
        lines = [f"Imported {len(self.result_geoms)} shape(s), {tris} triangles, from {Path(self.path()).name}."]
        if skipped:
            lines.append(f"{len(skipped)} element(s) had no usable shape and were left out, e.g. {skipped[0]}")
        self.summary = "\n".join(lines)
        self.accept()
