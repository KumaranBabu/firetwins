"""Draw menu actions: primitives, boolean operations, draw modes, box-footprint picking."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QMessageBox

from pyfds.gui.entity_dialogs import SchemaFormDialog

_TOOL_FOR_AGENT = {"add_obstruction": "obstruction", "add_vent": "vent", "add_hole": "hole", "add_mesh": "mesh"}

class ActionsDrawMixin:
    def _on_draw_sphere(self) -> None:
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string", "default": "Sphere"},
                "center": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3,
                           "default": [0.0, 0.0, 1.0], "description": "Center [x, y, z] (m)"},
                "radius": {"type": "number", "default": 0.5},
                "surf_id": {"type": "string", "default": "INERT"},
            },
            "required": ["center", "radius"],
        }
        dialog = SchemaFormDialog("Draw Sphere", "", schema, self)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        try:
            self.api.geom.sphere(
                values["center"], values["radius"],
                surf_id=values.get("surf_id") or "INERT",
                name=values.get("name") or "Sphere",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Could not create sphere", str(exc))
        else:
            self.explorer.refresh()

    def _on_draw_cylinder(self) -> None:
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string", "default": "Cylinder"},
                "center_base": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3,
                                 "default": [0.0, 0.0, 0.0], "description": "Base center [x, y, z] (m)"},
                "radius": {"type": "number", "default": 0.5},
                "height": {"type": "number", "default": 2.0},
                "surf_id": {"type": "string", "default": "INERT"},
            },
            "required": ["center_base", "radius", "height"],
        }
        dialog = SchemaFormDialog("Draw Cylinder", "", schema, self)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        try:
            self.api.geom.cylinder(
                values["center_base"], values["radius"], values["height"],
                surf_id=values.get("surf_id") or "INERT",
                name=values.get("name") or "Cylinder",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Could not create cylinder", str(exc))
        else:
            self.explorer.refresh()

    def _on_draw_cone(self) -> None:
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string", "default": "Cone"},
                "center_base": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3,
                                 "default": [0.0, 0.0, 0.0], "description": "Base center [x, y, z] (m)"},
                "radius": {"type": "number", "default": 0.5},
                "height": {"type": "number", "default": 2.0},
                "surf_id": {"type": "string", "default": "INERT"},
            },
            "required": ["center_base", "radius", "height"],
        }
        dialog = SchemaFormDialog("Draw Cone", "", schema, self)
        if dialog.exec() != QDialog.Accepted:
            return
        values = dialog.values()
        try:
            self.api.geom.cone(
                values["center_base"], values["radius"], values["height"],
                surf_id=values.get("surf_id") or "INERT",
                name=values.get("name") or "Cone",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Could not create cone", str(exc))
        else:
            self.explorer.refresh()

    def _on_boolean_union(self) -> None:
        self._on_boolean_op("union")

    def _on_boolean_difference(self) -> None:
        self._on_boolean_op("difference")

    def _on_boolean_intersection(self) -> None:
        self._on_boolean_op("intersection")

    def _on_boolean_op(self, op: str) -> None:
        """Shared handler for Union/Difference/Intersection — needs exactly
        2 selected Geom entities. Source Geoms are left untouched; the
        result is added as a new, independent Geom (user's choice: keep
        both, don't replace)."""
        geoms = [e for a, e in self.explorer.selected_entities() if a == "geom"]
        if len(geoms) != 2:
            QMessageBox.information(
                self, f"Boolean {op.capitalize()}",
                "Select exactly 2 Geom entities first."
            )
            return
        geom_a, geom_b = geoms
        try:
            self.api.geom.boolean(op, geom_a, geom_b, name=f"{op.capitalize()}_{geom_a.name}_{geom_b.name}")
        except (ValueError, KeyError) as exc:
            QMessageBox.critical(self, f"Could not compute {op}", str(exc))

    def _on_set_draw_mode(self, tool_name: str) -> None:
        """Start a viewport tool from the Draw menu ("add_obstruction" ... or "wall", "measure" ...)."""
        if hasattr(self.viewport_widget, "activate_tool"):
            self.viewport_widget.activate_tool(tool_name)
        else:
            self.tool_manager.activate(_TOOL_FOR_AGENT.get(tool_name, tool_name))
        self.statusBar().showMessage(f"Draw mode ({tool_name}): {self.tool_manager.current.hint}")

    def _on_cancel_draw_mode(self) -> None:
        if hasattr(self.viewport_widget, "activate_tool"):
            self.viewport_widget.activate_tool("select")
        else:
            self.tool_manager.activate("select")
        for action in self._draw_actions.values():
            action.setChecked(False)
        self._refresh_status()

    def _on_box_footprint_picked(
        self, tool_name: str, x_min: float, x_max: float, y_min: float, y_max: float
    ) -> None:
        # Viewport3D already auto-exited draw mode after the second click —
        # reflect that in the menu's checked state too.
        for action in self._draw_actions.values():
            action.setChecked(False)

        z_min, ok = QInputDialog.getDouble(self, "Height", "Z min (m):", 0.0, -1000.0, 1000.0, 2)
        if not ok:
            self._refresh_status()
            return
        z_max, ok = QInputDialog.getDouble(self, "Height", "Z max (m):", max(z_min + 3.0, 0.1), -1000.0, 1000.0, 2)
        if not ok:
            self._refresh_status()
            return

        try:
            self.dispatcher.call(tool_name, {"xb": [x_min, x_max, y_min, y_max, z_min, z_max]})
        except Exception as exc:
            QMessageBox.critical(self, "Could not create entity", str(exc))
        self._refresh_status()

    def _on_generate_from_bim(self):
        """Model > Generate Obstructions from BIM: convert imported IFC shapes to grid-aligned blocks."""
        if not self.api.geom.bim_types():
            QMessageBox.information(self, "Generate Obstructions from BIM",
                                    "There are no BIM shapes yet. Import an IFC file first (File > Import > Geometry / BIM).")
            return None
        from pyfds.gui.bim_dialog import BimDialog
        dialog = BimDialog(self.api, self)
        self._bim_dialog = dialog
        if dialog.exec() == QDialog.Accepted:
            self.explorer.refresh()
            QMessageBox.information(self, "Generate Obstructions from BIM", f"Created {len(dialog.made)} obstruction(s).")
        return dialog

    def _on_convert_to_blocks(self, name: str = "", mode: str = "") -> list:
        """Model > Convert to Blocks: turn an imported or drawn shape into grid-aligned obstructions on the first mesh
        (one undo step). Without arguments it asks which shape (or a file to import first) and whether to fill it."""
        geoms = [g.name for g in self.api.geom.all() if g.verts and g.faces]
        if not self.api.meshes.all():
            QMessageBox.information(self, "Convert to Blocks", "Add a mesh first (Model > Add Mesh): the blocks follow its grid.")
            return []
        if not name:
            choices = geoms + ["(choose a file to import...)"]
            name, ok = QInputDialog.getItem(self, "Convert to Blocks", "Shape to convert:", choices, 0, False)
            if not ok or not name:
                return []
            if name == choices[-1]:
                path, _ = QFileDialog.getOpenFileName(self, "Geometry to convert", "", "Geometry (*.stl *.obj *.dxf *.gltf *.glb *.dae)")
                if not path:
                    return []
                try:
                    imported = self.api.geom.import_file(path)
                except Exception as exc:
                    QMessageBox.critical(self, "Could not import", str(exc))
                    return []
                name = imported.name if not isinstance(imported, list) else imported[0].name
        if not mode:
            mode, ok = QInputDialog.getItem(self, "Convert to Blocks", "Fill:", ["solid", "surface (hollow shell)"], 0, False)
            if not ok:
                return []
            mode = mode.split()[0]
        try:
            made = self.api.geom.convert_to_blocks(name, mode=mode, name_prefix=name, remove_geom=False)
        except Exception as exc:
            QMessageBox.critical(self, "Could not convert", str(exc))
            return []
        self.explorer.refresh()
        QMessageBox.information(self, "Convert to Blocks",
                                f"Created {len(made)} obstruction(s) from {name}. The shape was kept: delete it when the blocks look right.")
        return made
