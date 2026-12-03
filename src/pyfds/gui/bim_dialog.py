"""Model > Generate Obstructions from BIM: turn imported IFC shapes into grid-aligned ``&OBST`` blocks.

Pick which IFC classes to convert and the surface each one gets (walls, slabs, columns... usually differ), the storey, the
mesh whose grid the blocks follow, and whether the source shapes are removed. The dialog says how many shapes will be
converted and the cell size they will be snapped to, so a coarse mesh is noticed before the model is changed.
Everything is ``api.geom.generate_from_bim`` (one undo step).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QMessageBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)


class BimDialog(QDialog):
    def __init__(self, api: Any, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.api = api
        self.setWindowTitle("Generate Obstructions from BIM")
        self.resize(560, 520)
        self.made: List[Any] = []
        v = QVBoxLayout(self)
        counts = api.geom.bim_types()
        self.info = QLabel("", self)
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        surfaces = ["INERT"] + [s.name for s in api.surfaces.all() if s.name != "INERT"]
        self.table = QTableWidget(len(counts), 3, self)
        self.table.setHorizontalHeaderLabels(["Convert", "IFC class (shapes)", "Surface"])
        self.table.verticalHeader().setVisible(False)
        self.table.setColumnWidth(0, 70)
        self.table.setColumnWidth(1, 260)
        self._rows: Dict[str, tuple] = {}
        for r, (cls, n) in enumerate(counts.items()):
            check = QCheckBox(self.table)
            check.setChecked(True)
            check.toggled.connect(lambda _c=False: self.refresh())
            self.table.setCellWidget(r, 0, check)
            self.table.setItem(r, 1, QTableWidgetItem(f"{cls}  ({n})"))
            combo = QComboBox(self.table)
            combo.setEditable(True)
            combo.addItems(surfaces)
            self.table.setCellWidget(r, 2, combo)
            self._rows[cls] = (check, combo)
        v.addWidget(self.table, 1)
        form = QFormLayout()
        self.storey_combo = QComboBox(self)
        self.storey_combo.addItem("All storeys", None)
        for s in sorted({g.bim_storey for g in api.geom.all() if g.bim_storey}):
            self.storey_combo.addItem(s, s)
        self.storey_combo.currentIndexChanged.connect(lambda _i: self.refresh())
        form.addRow("Storey", self.storey_combo)
        self.mesh_combo = QComboBox(self)
        for m in api.meshes.all():
            self.mesh_combo.addItem(m.name, m.name)
        form.addRow("Mesh grid", self.mesh_combo)
        self.mode_combo = QComboBox(self)
        self.mode_combo.addItems(["solid", "surface"])
        form.addRow("Fill", self.mode_combo)
        self.remove_check = QCheckBox("Delete the BIM shapes after converting", self)
        self.remove_check.setChecked(True)
        form.addRow(self.remove_check)
        v.addLayout(form)
        self.note = QLabel("Doors and windows become solid blocks; cut their openings afterwards with Draw > Door / "
                           "Window, or leave their classes unticked.", self)
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        self.buttons.button(QDialogButtonBox.Ok).setText("Generate")
        self.buttons.accepted.connect(lambda: self.generate())
        self.buttons.rejected.connect(self.reject)
        v.addWidget(self.buttons)
        self.refresh()

    def chosen_types(self) -> List[str]:
        return [cls for cls, (check, _c) in self._rows.items() if check.isChecked()]

    def surface_map(self) -> Dict[str, str]:
        return {cls: (combo.currentText().strip() or "INERT") for cls, (_c, combo) in self._rows.items()}

    def _storey(self) -> Optional[str]:
        return self.storey_combo.currentData()

    def _mesh(self) -> Any:
        name = self.mesh_combo.currentData()
        return self.api.meshes.get(name) if name else None

    def refresh(self) -> int:
        """How many shapes the current choice converts, and the grid they will snap to."""
        n = len(self.api.geom.select_by_bim_type(*self.chosen_types(), storey=self._storey())) if self.chosen_types() else 0
        mesh = self._mesh()
        grid = ""
        if mesh is not None:
            try:
                i, j, k = mesh.cell_count
                cells = [(mesh.x_max - mesh.x_min) / i, (mesh.y_max - mesh.y_min) / j, (mesh.z_max - mesh.z_min) / k]
                grid = f" Blocks snap to the mesh grid: cells of {cells[0]:.3g} x {cells[1]:.3g} x {cells[2]:.3g} m."
            except (ValueError, ZeroDivisionError):
                pass
        if mesh is None:
            grid = " There is no mesh yet: add one (Model > Add Mesh) before generating."
        self.info.setText(f"{n} shape(s) will be converted.{grid}")
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(n > 0 and mesh is not None)
        return n

    def generate(self) -> List[Any]:
        smap = self.surface_map()
        try:
            self.made = self.api.geom.generate_from_bim(
                self._mesh(), types=self.chosen_types(), storey=self._storey(), surface_map=smap,
                mode=self.mode_combo.currentText(), remove_geom=self.remove_check.isChecked())
        except (ValueError, KeyError) as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return []
        self.accept()
        return self.made
