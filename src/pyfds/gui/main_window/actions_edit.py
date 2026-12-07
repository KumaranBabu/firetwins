"""Edit menu actions and the Project Explorer context menu: clipboard, delete, group, find, rename."""
from __future__ import annotations

import uuid
from typing import Any, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QDialog, QInputDialog, QMenu, QMessageBox

from pyfds.gui.entity_dialogs import SchemaFormDialog
from pyfds.gui.property_schema import apply_edits, apply_multi_edits, build_edit_schema, build_multi_edit_schema

from .shared import (
    _ENTITY_COLLECTIONS,
)
from .selection import (
    _next_group_name,
)


class ActionsEditMixin:
    def _on_cut(self) -> None:
        selected = self.explorer.selected()
        if selected is None:
            return
        self._on_copy()
        if self._clipboard_entity is not None:
            self._on_delete_selected()

    def _on_copy(self) -> None:
        selected = self.explorer.selected()
        if selected is None:
            return
        attr, entity = selected
        if attr in ("scenarios", "floors"):
            QMessageBox.information(self, "Not supported", f"{attr.title()} cannot be copied.")
            return
        self._clipboard_entity = entity.model_copy(deep=True)
        self._paste_action.setEnabled(True)

    def _on_paste(self) -> None:
        if self._clipboard_entity is None:
            return
        new_entity = self._clipboard_entity.model_copy(deep=True)
        new_entity._uid = str(uuid.uuid4())
        if hasattr(new_entity, "name"):
            new_entity.name = f"{new_entity.name}_copy"
        try:
            self.api.add_entity(new_entity)
        except Exception as exc:
            QMessageBox.critical(self, "Could not paste", str(exc))
        else:
            self.explorer.refresh()

    def _on_duplicate(self) -> None:
        selected = self.explorer.selected()
        if selected is None:
            return
        attr, entity = selected
        if attr in ("scenarios", "floors"):
            QMessageBox.information(self, "Not supported", f"{attr.title()} cannot be duplicated.")
            return
        self._clipboard_entity = entity.model_copy(deep=True)
        self._paste_action.setEnabled(True)
        self._on_paste()

    def _attr_for_entity(self, entity: Any) -> Optional[str]:
        """Which api.<attr> collection *entity* lives in — needed to feed
        entities resolved outside the tree (e.g. GroupManager.members())
        back into explorer.select_entities(), which matches by (attr, id)
        pairs the same way the tree itself stores them."""
        for _, attr in _ENTITY_COLLECTIONS:
            try:
                collection = getattr(self.api, attr).all()
            except Exception:
                continue
            if any(e is entity for e in collection):
                return attr
        return None

    def _on_group_selected(self) -> None:
        pairs = self.explorer.selected_entities()
        if not pairs:
            QMessageBox.information(self, "Group Objects", "Nothing selected.")
            return
        existing = {g.name for g in self.api.groups.all()}
        name, ok = QInputDialog.getText(
            self, "Group Objects", "Group name:", text=_next_group_name(existing)
        )
        if not ok or not name:
            return
        if self.api.groups.get(name) is None:
            self.api.groups.create(name)
        for _, entity in pairs:
            self.api.groups.assign(entity, name)
        # Membership is a plain dict mutation, not a Command (same as
        # FloorManager.assign()) — it fires no COMMAND_EXECUTED event, so
        # the tree needs an explicit refresh.
        self.explorer.refresh()
        self.statusBar().showMessage(f"Grouped {len(pairs)} object(s) as {name!r}.")

    def _on_ungroup_selected(self) -> None:
        pairs = self.explorer.selected_entities()
        if not pairs:
            QMessageBox.information(self, "Ungroup Objects", "Nothing selected.")
            return
        count = 0
        for attr, entity in pairs:
            if attr == "groups":
                # A Group row itself was selected — ungroup (and remove)
                # the whole group rather than treating the Group object
                # itself as something to unassign.
                for member in self.api.groups.members(entity.name):
                    self.api.groups.unassign(member)
                    count += 1
                self.api.groups.delete_group(entity.name)
            elif self.api.groups.group_of(entity) is not None:
                self.api.groups.unassign(entity)
                count += 1
        self.explorer.refresh()
        self.statusBar().showMessage(f"Ungrouped {count} object(s).")

    def _on_select_group_members(self, group_name: str) -> None:
        pairs = []
        for member in self.api.groups.members(group_name):
            attr = self._attr_for_entity(member)
            if attr is not None:
                pairs.append((attr, member))
        if not pairs:
            QMessageBox.information(self, "Empty group", f"Group {group_name!r} has no members.")
            return
        self.explorer.select_entities(pairs)

    def _on_delete_selected(self) -> None:
        selected = self.explorer.selected()
        if selected is None:
            return
        attr, entity = selected
        name = getattr(entity, "name", repr(entity))
        if QMessageBox.question(self, "Delete", f"Remove {name!r}?") != QMessageBox.Yes:
            return
        replacement = None
        uses = self.api.dependencies.dependents(entity)
        if uses:
            others = [e.name for e in getattr(self.api, attr).all() if e is not entity and getattr(e, "name", None)]
            if others:
                keep = "(leave them as they are)"
                choice, ok = QInputDialog.getItem(
                    self, "Delete", f"{len(uses)} use(s) of {name!r} by other objects. Point them at:",
                    [keep] + others, 0, False)
                if not ok:
                    return
                replacement = None if choice == keep else choice
        try:
            if replacement is None:
                getattr(self.api, attr).remove(entity)
            else:
                self.api.dependencies.delete(entity, replacement)
        except Exception as exc:
            QMessageBox.critical(self, "Could not remove entity", str(exc))

    def _on_edit_properties(self) -> None:
        selected = self.explorer.selected()
        if selected is None:
            return
        many = [e for _attr, e in self.explorer.selected_entities()]
        if len(many) > 1:
            self._edit_several(many)
            return
        _attr, entity = selected
        schema = build_edit_schema(entity)
        dialog = SchemaFormDialog(f"Edit {entity.name}", "", schema, self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            apply_edits(self.api, entity, dialog.values())
        except Exception as exc:
            QMessageBox.critical(self, "Could not update properties", str(exc))

    def _edit_several(self, entities) -> None:
        """Edit the objects selected together (all of one type) with one form: only the fields changed are applied."""
        if len({type(e) for e in entities}) > 1:
            QMessageBox.information(self, "Edit Properties", "Select objects of one type to edit them together.")
            return
        dialog = SchemaFormDialog(f"Edit {len(entities)} {type(entities[0]).__name__} objects",
                                  "Only the fields you change are applied to all of them.",
                                  build_multi_edit_schema(entities), self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            n = apply_multi_edits(self.api, entities, dialog.values())
        except Exception as exc:
            QMessageBox.critical(self, "Could not update properties", str(exc))
            return
        self.statusBar().showMessage(f"Edited {len(entities)} objects ({n} change(s)).", 6000)

    def _on_find(self) -> None:
        text, ok = QInputDialog.getText(
            self, "Find", "Search for (name / ID, tag or type; or name:, tag:, type: in front):")
        if not ok or not text:
            return
        rows = self.explorer.find_matches(text)
        if not rows:
            QMessageBox.information(self, "Find", f"No object found matching {text!r}.")
            return
        self.explorer.select_entities([row.data(0, Qt.UserRole) for row in rows])
        self.statusBar().showMessage(f"Find: {len(rows)} object(s) selected for {text!r}", 6000)

    def _on_rename_entity(self, entity: Any) -> None:
        """Rename (with a name template when asked) the selected objects, or just *entity* when it is not part of the selection."""
        from pyfds.gui.rename_dialog import RenameDialog
        selected = [e for _a, e in self.explorer.selected_entities()]
        entities = selected if any(e is entity for e in selected) else [entity]
        RenameDialog(self.api, entities, self).exec()

    def _on_toggle_enabled(self, entity: Any) -> None:
        try:
            self.api.set_property(entity, "enabled", not entity.enabled)
        except Exception as exc:
            QMessageBox.critical(self, "Could not change enabled state", str(exc))

    def _build_entity_context_menu(self, attr: str, entity: Any) -> QMenu:
        """Pure construction, no ``.exec()`` — kept separate so tests can
        inspect the menu's actions without ever risking a real modal popup.

        Scenario/Floor/Group rows get their own branch: all three are plain
        dataclasses stored internally in dicts keyed by name (not FdsEntity
        subclasses living in plain lists), so the generic Rename/Disable
        path — which assumes a bare ``setattr`` is always safe — would
        desync the dict key from the renamed object. Delete is still safe
        (whole-entry removal, not a rename) and reuses the same
        ``_on_delete_selected`` as every other entity type via the
        ``remove(entity)`` aliases on ``ScenarioManager``/``FloorManager``/
        ``GroupManager``."""
        menu = QMenu(self)
        if attr == "scenarios":
            menu.addAction("&Apply", lambda: self._on_apply_scenario(entity.name))
            menu.addAction("&Clone...", lambda: self._on_clone_scenario(entity.name))
            menu.addAction("&Set Override...", lambda: self._on_set_scenario_override(entity))
            menu.addSeparator()
            menu.addAction("&Delete", self._on_delete_selected)
            return menu
        if attr == "floors":
            menu.addAction("&Properties...", self._on_edit_properties)
            menu.addSeparator()
            menu.addAction("&Delete", self._on_delete_selected)
            return menu
        if attr == "groups":
            menu.addAction("&Select Members", lambda: self._on_select_group_members(entity.name))
            menu.addSeparator()
            menu.addAction("&Delete", self._on_delete_selected)
            return menu
        menu.addAction("&Properties...", self._on_edit_properties)
        from pyfds.gui.actions import EDITABLE
        if attr in EDITABLE:
            menu.addAction("Open in &Editor...", lambda: self._on_open_in_editor(attr, entity))
        menu.addAction("Re&name...", lambda: self._on_rename_entity(entity))
        if attr == "reactions":
            menu.addAction("Set as &Active Reaction", lambda: self.api.reactions.set_active(entity))
        toggle_label = "&Disable Object" if entity.enabled else "&Enable Object"
        menu.addAction(toggle_label, lambda: self._on_toggle_enabled(entity))
        menu.addSeparator()
        menu.addSeparator()
        menu.addAction("Copy &FDS Records", self._on_copy_fds_records)
        menu.addAction("Select &Referencing Objects", lambda: self._on_select_referencing(entity))
        menu.addAction("&Hide", self._on_hide_selected)
        menu.addAction("Show &Only Selection", self._on_isolate_selected)
        menu.addSeparator()
        menu.addAction("&Delete", self._on_delete_selected)
        return menu

    def _on_explorer_context_menu(self) -> None:
        selected = self.explorer.selected()
        if selected is None:
            return
        attr, entity = selected
        menu = self._build_entity_context_menu(attr, entity)
        menu.exec(QCursor.pos())
        menu.deleteLater()                     # the window is its parent: without this every right-click leaks a menu
