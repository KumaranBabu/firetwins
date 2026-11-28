"""Help > Apply Patch...: show the patch state and apply / remove an overlay patch (see ``pyfds_boot``)."""
from __future__ import annotations

from typing import Optional

import pyfds_boot
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout


def describe_state() -> str:
    """Plain-text summary of what is running (version, patch, why a patch is not in use)."""
    from pyfds import __version__
    base = pyfds_boot.base_info()
    lines = [f"FireTwins version: {base['version'] if base else __version__}"
             + ("" if base else "   (running from source: patches do not apply)")]
    if pyfds_boot.STATUS == "active" and pyfds_boot.ACTIVE:
        a = pyfds_boot.ACTIVE
        lines += [f"Patch in use: number {a['number']}  ({a['files']} modules, built {a.get('created', '')})",
                  f"Applied: {a.get('applied', '')}", f"SHA-256: {a['sha256']}"]
    else:
        reason = {"none": "no patch is installed", "disabled": "switched off for this start (--no-patch)",
                  "rolled-back": "the last patch stopped the program from starting and was switched off"}.get(
                      pyfds_boot.STATUS, pyfds_boot.STATUS)
        lines.append("Patch in use: none (" + reason + ")")
    pending = pyfds_boot.active_patch() if base else None
    if pending and (not pyfds_boot.ACTIVE or pending["sha256"] != pyfds_boot.ACTIVE["sha256"]):
        lines.append(f"Waiting for restart: patch {pending['number']}")
    return "\n".join(lines)


class PatchDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Apply Patch")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        self.state = QLabel()
        self.state.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.state)
        lay.addWidget(QLabel("A patch (.pyfdspatch) updates the program's own code without a new installation.\n"
                             "It is checked before use and takes effect the next time FireTwins starts."))
        row = QHBoxLayout()
        self.apply_button = QPushButton("Apply patch file...")
        self.remove_button = QPushButton("Remove patch")
        close = QPushButton("Close")
        self.apply_button.clicked.connect(self.choose_and_apply)
        self.remove_button.clicked.connect(self.remove)
        close.clicked.connect(self.accept)
        row.addWidget(self.apply_button)
        row.addWidget(self.remove_button)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        self.refresh()

    def refresh(self) -> None:
        self.state.setText(describe_state())
        can = pyfds_boot.base_info() is not None
        self.apply_button.setEnabled(can)
        self.remove_button.setEnabled(can and (pyfds_boot.patches_dir() / "active.json").exists())

    def choose_and_apply(self) -> Optional[dict]:
        path, _ = QFileDialog.getOpenFileName(self, "Choose a patch file", "", f"FireTwins patch (*{pyfds_boot.PATCH_SUFFIX})")
        return self.apply_file(path) if path else None

    def apply_file(self, path: str) -> Optional[dict]:
        try:
            info = pyfds_boot.apply_patch(path)
        except pyfds_boot.PatchError as exc:
            QMessageBox.warning(self, "Patch not applied", str(exc))
            return None
        QMessageBox.information(self, "Patch applied", f"Patch {info['number']} is ready ({info['files']} modules).\n"
                                "Restart FireTwins to start using it.")
        self.refresh()
        return info

    def remove(self) -> None:
        if QMessageBox.question(self, "Remove patch", "Go back to the original program at the next start?") == QMessageBox.Yes:
            pyfds_boot.remove_patch()
            self.refresh()
