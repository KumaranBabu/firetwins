#!/usr/bin/env python3
"""FireTwins entry point.

Run from the repo root::

    python main.py                       # the model editor
    python main.py --results [file]      # the results viewer (what the packaged single exe uses)

A splash screen is drawn first, before the (slow) import of the pyfds package, so the user sees the program is starting.
"""
import sys


def _preload_runtime() -> None:
    """Packaged program: load the bundled Microsoft C++ runtime DLLs before Qt. Without this the first Qt import could pick an older
    copy found elsewhere on the machine and fail with "DLL load failed ... The specified procedure could not be found"."""
    if not getattr(sys, "frozen", False):
        return
    import ctypes
    import os
    base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    try:
        os.add_dll_directory(base)
    except (OSError, AttributeError):
        pass
    for name in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll"):
        path = os.path.join(base, name)
        if os.path.exists(path):
            try:
                ctypes.WinDLL(path)
            except OSError:
                pass


_preload_runtime()


def _splash(title: str):
    """Show the splash window and return it (None if Qt itself cannot start). Nothing from pyfds is imported here."""
    try:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QFont, QPainter, QPixmap, QPolygonF
        from PySide6.QtWidgets import QApplication, QSplashScreen
        app = QApplication.instance() or QApplication(sys.argv[:1])
        pm = QPixmap(520, 260)
        pm.fill(QColor(30, 36, 48))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        flame = [(0.50, 0.00), (0.66, 0.22), (0.86, 0.45), (0.95, 0.68), (0.82, 0.90), (0.50, 1.00),
                 (0.18, 0.90), (0.05, 0.68), (0.16, 0.48), (0.30, 0.58), (0.36, 0.32)]
        for (x, y, w, h), colour in (((40, 50, 110, 150), QColor(230, 70, 30)), ((62, 100, 66, 98), QColor(255, 170, 40)),
                                     ((78, 140, 34, 54), QColor(255, 235, 150))):
            p.setBrush(colour)
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([QPointF(x + fx * w, y + fy * h) for fx, fy in flame]))
        p.setPen(QColor(240, 240, 240))
        p.setFont(QFont("Segoe UI", 30, QFont.Bold))
        p.drawText(190, 120, title)
        p.setPen(QColor(160, 170, 185))
        p.setFont(QFont("Segoe UI", 11))
        p.drawText(192, 150, "Fire Dynamics Simulator workbench")
        p.end()
        splash = QSplashScreen(pm)
        splash.show()
        splash.showMessage("Loading libraries ...", Qt.AlignBottom | Qt.AlignLeft, QColor(200, 205, 215))
        app.processEvents()
        app._pyfds_splash = splash                     # the main window closes it when it is shown
        return splash
    except Exception:
        return None


def _apply_patch(path: str) -> int:
    """``FireTwins.exe --apply-patch file.pyfdspatch`` (what double-clicking a patch does): check it, store it, say so, exit."""
    import pyfds_boot
    from PySide6 import QtCore, QtGui    # noqa: F401  (load these before QtWidgets, as the splash does: QtWidgets alone failed to load in the packaged exe)
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication(sys.argv[:1])
    try:
        info = pyfds_boot.apply_patch(path)
    except pyfds_boot.PatchError as exc:
        QMessageBox.warning(None, "FireTwins patch not applied", str(exc))
        return 1
    QMessageBox.information(None, "FireTwins patch applied", f"Patch {info['number']} is ready ({info['files']} modules).\n"
                            "It is used the next time FireTwins starts.")
    return 0


def _package_app_id() -> str:
    """MSIX/Store build: the Application id of the tile that started this process ('FireTwins' or 'FireTwinsResults'); '' when not packaged.
    A manifest <Application> cannot carry command-line arguments, so the Results tile is recognised by this id instead of ``--results``."""
    import pyfds_boot
    return pyfds_boot.package_app_id()


def run() -> int:
    if len(sys.argv) > 2 and sys.argv[1] == "--apply-patch":
        return _apply_patch(sys.argv[2])
    import pyfds_boot
    args = sys.argv[1:]
    results = args[:1] == ["--results"]
    if results:
        args = args[1:]
    elif _package_app_id() == "FireTwinsResults":   # Store build: the "FireTwins Results" tile (file opens pass --results themselves)
        results = True
    if results:
        _splash("FireTwins Results")
        pyfds_boot.boot()                      # an applied patch goes in front of the packaged modules, before pyfds is imported
        from pyfds.gui.results.__main__ import main as results_main
        return results_main(args)
    _splash("FireTwins")
    pyfds_boot.boot()
    from pyfds.gui.main_window import main
    main()
    return 0


if __name__ == "__main__":
    # The import worker (pyfds.execution.isolated) starts a *spawned* child. In the packaged program that child is this same
    # exe; without freeze_support() it would open a second FireTwins window instead of running the worker.
    import multiprocessing
    multiprocessing.freeze_support()
    raise SystemExit(run())
