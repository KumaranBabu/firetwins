"""LIVE GUI session for the user manual: open the Aalto project, add contour output (slices), run FDS from the GUI,
then explore the results in the 3D Results window (contours, time bar, colour bar, plots against the experiment).

    python validation/aalto/gui_run_and_results.py

Needs projects/spruce_flaming_25.pyfds (made by gui_build_spruce_flaming_25.py). Writes
    projects/spruce_flaming_25_contours.pyfds   same case + slice output, shorter (T_END 200 s)
    runs/contours/                              FDS output of that run
    gui_manual/*.png                            screenshots for the manual
Optional: FULL_RUN = folder with the finished full 2000 s run, used for the plots against the experiment."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QFileDialog, QInputDialog, QMessageBox

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from pyfds.api import FdsApi                                     # noqa: E402
from pyfds.core.viewport import CameraPreset                     # noqa: E402
from pyfds.gui.main_window import MainWindow                     # noqa: E402
from pyfds.gui.run.model import RunSetup                         # noqa: E402

SHOTS = HERE / "gui_manual"
PROJ = HERE / "projects"
RUN = HERE / "runs" / "contours"
FULL_RUN = HERE / "runs" / "spruce_flaming_25"
EXP = HERE.parents[0] / "reference" / "Aalto_Woods" / "exp" / "spruce_flaming_25kW.csv"
SHOTS.mkdir(exist_ok=True)
RESULTS_ONLY = "--results-only" in sys.argv       # redo only part C (keeps the editor/run screenshots and the finished run)
if not RESULTS_ONLY:
    for old in SHOTS.glob("*.png"):
        old.unlink()


def _die(exc_type, exc, tb) -> None:
    import os
    import traceback
    traceback.print_exception(exc_type, exc, tb)
    sys.stdout.flush()
    os._exit(1)


sys.excepthook = _die
app = QApplication.instance() or QApplication([])
api = FdsApi()
win = MainWindow(api)
win.resize(1500, 920)
win.show()
shots: list = []


def pump(seconds: float = 0.3) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def shot(widget, name: str, settle: float = 0.4) -> None:
    pump(settle)
    widget.grab().save(str(SHOTS / f"{name}.png"))
    shots.append(name)
    print("  screenshot", name, flush=True)


def _watchdog() -> None:
    m = app.activeModalWidget()
    if isinstance(m, QMessageBox):
        print("  !! message box:", m.text(), flush=True)
        shot(m, f"message_{len(shots):02d}")
        m.accept()


wd = QTimer()
wd.timeout.connect(_watchdog)
wd.start(1500)


def set_field(dlg, name, value) -> None:
    w = dlg._fields[name]
    if isinstance(w, QCheckBox):
        w.setChecked(bool(value))
    elif isinstance(w, QComboBox):
        w.setCurrentText(str(value))
    else:
        w.setText(str(value))


def drive(open_fn, fill, name: str, accept: bool = True) -> None:
    def handler() -> None:
        dlg = app.activeModalWidget()
        if dlg is None:
            QTimer.singleShot(150, handler)
            return
        if fill:
            fill(dlg)
        pump(0.8)
        shot(dlg, name)
        dlg.accept() if accept else dlg.reject()
    QTimer.singleShot(400, handler)
    open_fn()
    pump(0.5)


def fields(**vals):
    return lambda dlg: [set_field(dlg, k, v) for k, v in vals.items()]


def menu_popup(window, title: str, name: str) -> None:
    for top in window.menuBar().actions():
        if top.text().replace("&", "") == title:
            m = top.menu()
            m.popup(window.mapToGlobal(window.menuBar().actionGeometry(top).bottomLeft()))
            pump(0.5)
            shot(m, name)
            m.hide()
            return
    raise KeyError(title)


def view(preset=CameraPreset.ISOMETRIC, zoom=1.0) -> None:
    win._on_camera_preset(preset)
    if zoom != 1.0:
        win.viewport_widget.plotter.camera.zoom(zoom)
        win.viewport_widget.plotter.render()
    pump(0.6)


if not RESULTS_ONLY:
    # ====================================================================================== A. the editor
    print("A1 open the project (File > Open)")
    menu_popup(win, "File", "a01_file_menu")
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(PROJ / "spruce_flaming_25.pyfds"), "FireTwins (*.pyfds)"))
    win._on_open()
    pump(1.0)
    view(zoom=0.9)
    shot(win, "a02_project_open")

    print("A2 simulation parameters: shorter run, slice output every 2 s")
    def sim(dlg):
        dlg.field_widget("time", "t_end").set_value(200.0)
        dlg.field_widget("output", "dt_slcf").set_value(2.0)
        dlg.tabs.setCurrentIndex(dlg.block_names().index("output"))
        pump(0.6)
        dlg.apply()
    drive(win._on_simulation_parameters, sim, "a03_sim_params_output", accept=False)

    print("A3 project name")
    drive(win._on_project_settings, fields(chid="spruce_flaming_25_contours",
                                           title="Aalto Woods - spruce flaming 25 kW/m2, with contour (slice) output"),
          "a04_project_settings")

    print("A4 slices (contour planes) through the middle of the specimen")
    drive(lambda: win._on_add_entity("add_slice"), fields(quantity="TEMPERATURE", plane="Y", position=0.0, name="SLICE_T_Y0"),
          "a05_add_slice_temperature")
    drive(lambda: win._on_add_entity("add_slice"), fields(quantity="HRRPUV", plane="Y", position=0.0, name="SLICE_HRRPUV_Y0"),
          "_s2")
    drive(lambda: win._on_add_entity("add_slice"), fields(quantity="TEMPERATURE", plane="Z", position=0.04, name="SLICE_T_Z4CM"),
          "_s3")
    for n in ("_s2", "_s3"):
        (SHOTS / f"{n}.png").unlink(missing_ok=True)
    shot(win, "a06_model_with_slices")

    print("A5 validate and save")
    win._on_validate()
    pump(1.0)
    shot(win, "a07_validation")
    dst = PROJ / "spruce_flaming_25_contours.pyfds"
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(dst), "FireTwins Project (*.pyfds)"))
    win._on_save_as()
    pump(0.6)
    shot(win, "a08_saved")

    # ====================================================================================== B. the run
    print("B1 Run Simulation dialog")
    import shutil                                                    # noqa: E402
    shutil.rmtree(RUN, ignore_errors=True)
    RUN.mkdir(parents=True, exist_ok=True)
    drive(win._on_run_dialog, None, "b01_run_dialog", accept=False)

    print("B2 run FDS from the GUI and follow it in the Run Monitor")
    win._on_run_dialog(setup=RunSetup(mode="local", output_dir=str(RUN)))
    pump(1.0)
    monitor = win.run_panel
    assert monitor is not None, "the run monitor did not open"
    marks = [0.15, 0.5, 0.85]
    t0 = time.monotonic()
    while time.monotonic() - t0 < 2400:
        pump(0.5)
        frac = monitor.bar.value() / 1000.0
        if marks and frac >= marks[0]:
            shot(win, f"b02_run_monitor_{int(marks[0] * 100)}pct")
            marks.pop(0)
        if monitor.state in ("done", "failed"):
            break
    pump(2.0)
    print("  run state:", monitor.state)
    shot(win, "b03_run_finished")
    assert monitor.state == "done", "FDS did not finish"


# ====================================================================================== C. the results window
print("C1 open the 3D Results window")
menu_popup(win, "Results", "c01_results_menu") if not RESULTS_ONLY else None
from pyfds.gui.results.window import ResultsWindow     # the viewer is its own program (FireTwins Results); the editor launches it
rw = ResultsWindow(FdsApi())
rw.show()
rw.resize(1400, 880)
pump(1.0)
smv = RUN / "spruce_flaming_25_contours.smv"
rw.open_results(str(smv))
pump(2.0)
shot(rw, "c02_results_loaded")
v = rw.viewer


def fit() -> None:
    """Zoom the 3D view to the model (the little box would otherwise sit small in a big viewport)."""
    import numpy as np
    pl = rw.view.plotter
    pl.reset_camera()
    cam = pl.camera
    d = np.array([0.0, 0.0, 0.13]) - np.array(cam.focal_point)      # centre on the middle of the 0.2 x 0.2 x 0.3 m box
    cam.focal_point = tuple(np.array(cam.focal_point) + d)
    cam.position = tuple(np.array(cam.position) + d)
    cam.zoom(2.6)
    pl.render()
    pump(0.5)



def leaves(node, out):
    for c in node.children:
        (out.append(c) if not c.children else leaves(c, out))
    return out


all_leaves = leaves(v.tree, [])
print("  nodes:", [n.id for n in all_leaves][:30])
slices = [n for n in all_leaves if n.kind.startswith("slice")]
temp_y = next(n for n in slices if "SLICE_T_Y0" in n.id)
hrr_y = next(n for n in slices if "SLICE_HRRPUV_Y0" in n.id)
temp_z = next(n for n in slices if "SLICE_T_Z4CM" in n.id)

print("C2 temperature contour on the mid plane, through time")
geo = next((n.id for n in all_leaves if n.kind == "geometry"), None)
if geo:
    v.activate(geo)
v.activate(temp_y.id)
rw.sync(True)
pb = v.playback
rw.slider.setValue(0)
pump(1.0)
fit()
shot(rw, "c03_temperature_slice_start")
rw.slider.setValue(pb.n_frames // 2)
pump(1.0)
fit()
shot(rw, "c04_temperature_slice_mid")
rw.slider.setValue(pb.n_frames - 1)
pump(1.0)
fit()
shot(rw, "c05_temperature_slice_end")
peak = max(range(pb.n_frames), key=lambda i: 0)       # placeholder: end frame is where the flame is established

print("C3 heat release contour and the horizontal plane")
v.deactivate(temp_y.id)
v.activate(hrr_y.id)
rw.sync(True)
rw.slider.setValue(int(pb.n_frames * 0.7))
pump(1.0)
fit()
shot(rw, "c06_hrrpuv_slice")
v.activate(temp_z.id)
rw.sync(True)
pump(0.8)
fit()
shot(rw, "c07_two_slices")

print("C4 colour bar dialog")
QInputDialog.getItem = staticmethod(lambda *a, **k: ("TEMPERATURE", True))
drive(rw.colorbar_prefs, None, "c08_colorbar_dialog")
drive(rw.rendering_prefs, None, "c09_rendering_dialog")

print("C5 views")
for name in ("front", "top", "isometric"):
    v.standard_view(name)
    rw._camera_changed()
    pump(0.8)
    fit()
    shot(rw, f"c10_view_{name}")

print("C6 plots: devices of the run, and the experiment")
def load_csv(p):
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(p), "CSV (*.csv)"))
    rw.load_csv()
    pump(0.5)
src_run = FULL_RUN if (FULL_RUN / "spruce_flaming_25_devc.csv").exists() else RUN
dev_csv = src_run / ("spruce_flaming_25_devc.csv" if src_run == FULL_RUN else "spruce_flaming_25_contours_devc.csv")
load_csv(dev_csv)
load_csv(EXP)
shot(rw, "c11_csv_loaded")
rw.time_plot()
pump(1.0)
plot = rw._plot
names = [plot.list.item(i).text() for i in range(plot.list.count())]
print("  series:", names)
from PySide6.QtCore import Qt                                  # noqa: E402
for i in range(plot.list.count()):
    if "HRRPUA" in plot.list.item(i).text():
        plot.list.item(i).setCheckState(Qt.Checked)
pump(1.2)
shot(plot, "c12_plot_hrrpua_vs_experiment")
for i in range(plot.list.count()):
    plot.list.item(i).setCheckState(Qt.Checked if "MLRPUA" in plot.list.item(i).text() else Qt.Unchecked)
pump(1.2)
shot(plot, "c13_plot_mlrpua")
plot.close()

print("C7 screenshot and movie dialogs")
from pyfds.gui.results.dialogs import MovieDialog, ScreenshotDialog   # noqa: E402
v.deactivate(temp_z.id)
v.activate(temp_y.id)
rw.sync(True)
drive(lambda: ScreenshotDialog(v, rw, (rw.view.width(), rw.view.height())).exec(), None, "c14_screenshot_dialog", accept=False)
drive(lambda: MovieDialog(v, rw, (1280, 720)).exec(), None, "c15_movie_dialog", accept=False)

print("C8 save the visualization")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(PROJ / "spruce_flaming_25_contours.pyfdsv"), "viz (*.pyfdsv)"))
rw.save_as()
pump(0.8)
shot(rw, "c16_saved_visualization")
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Discard)
rw.close()
print("done:", len(shots), "screenshots in", SHOTS, flush=True)
win.close()
app.quit()
