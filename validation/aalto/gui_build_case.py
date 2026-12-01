"""LIVE GUI build of the Aalto Woods case spruce_flaming_25 (FDS Validation Guide 3.1, Fig. 14.16).

Opens the real FireTwins desktop window and builds the whole case through the real dialogs (project settings,
simulation parameters, "Edit Meshes/Ramps/Species/Reactions/Materials/Surfaces", vents, devices), the way a user
would, with short pauses so it can be watched. Every step is photographed.

Outputs (all under validation/aalto/):
    projects/spruce_flaming_25.pyfds   the project, saved with File > Save As (geometry + all case data)
    projects/spruce_flaming_25.fds     the FDS file exported from that project
    gui_live/*.png                     one screenshot per step

    python validation/aalto/gui_build_spruce_flaming_25.py
Values are tagged as in aalto_cone.py: [G] guide, [D] derived, [A] assumption, [R] from the reference input.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from PySide6.QtCore import QTimer                                         # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QFileDialog, QMessageBox   # noqa: E402

from pyfds.api import FdsApi                                              # noqa: E402
from pyfds.core.viewport import CameraPreset                              # noqa: E402
from pyfds.gui.main_window import MainWindow                              # noqa: E402

SHOTS = HERE / "gui_live" / (sys.argv[1] if len(sys.argv) > 1 else "spruce_flaming_25")
PROJ = HERE / "projects"
SHOTS.mkdir(parents=True, exist_ok=True)
PROJ.mkdir(exist_ok=True)
for old in SHOTS.glob("*.png"):
    old.unlink()

WATCH = 1.0            # seconds to linger on each step so a person can follow it
WOOD = dict(rho=408.0, k=(3.16e-4, -0.0305), nu=0.15, A=2.12e11, E=1.91e5, dHr=112.0, dHc=13750.0, rho_c=52.5, A_c=3.75)   # Table 14.15 [G]
CASE = sys.argv[1] if len(sys.argv) > 1 else "spruce_flaming_25"
REF = json.load(open(HERE / "reference_open_choices.json"))[CASE]       # [R] choices the guide leaves open
FLUX = float(REF["flux"])
NU_AIR = 11.58455      # [R] air consumed per kg char (eq. 14.23)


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


def shot(widget, name: str) -> None:
    pump(0.3)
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


def menu_action(text: str):
    def walk(m):
        for act in m.actions():
            yield act
            if act.menu() is not None:
                yield from walk(act.menu())
    for top in win.menuBar().actions():
        for act in walk(top.menu()):
            if act.text().replace("&", "") == text:
                return act
    raise KeyError(text)


def in_dialog(open_fn, work) -> None:
    """Open a modal dialog with ``open_fn``; ``work(dlg)`` types into it; then the dialog is closed with OK."""
    def handler() -> None:
        dlg = app.activeModalWidget()
        if dlg is None:
            QTimer.singleShot(150, handler)
            return
        work(dlg)
        dlg.accept()
    QTimer.singleShot(400, handler)
    open_fn()
    pump(0.5)


def view(preset=CameraPreset.ISOMETRIC, zoom: float = 1.0) -> None:
    win._on_camera_preset(preset)
    if zoom != 1.0:
        win.viewport_widget.plotter.camera.zoom(zoom)
        win.viewport_widget.plotter.render()
    pump(0.6)


def new_object(dlg, gases=None, residue=None, residue_id=None, **values) -> None:
    """Press New in an Edit dialog, type the values into the form fields, press Apply.
    ``gases`` = [(species, yield)], ``residue``/``residue_id`` go on the material's Byproducts tab."""
    dlg.new_object()
    pump(0.25)
    if gases or residue:
        by = dlg._byproducts
        dlg.tabs.setCurrentIndex(dlg.tabs.count() - 2)
        for sp, y in gases or []:
            by.add_gas(sp, y)
            pump(0.1)
        if residue:
            by.residue_yield.setText(str(residue))
            by.residue_material.setCurrentText(residue_id or "")
    for key, val in values.items():
        dlg.field_widget(key).set_value(val)
        pump(0.05)
    pump(WATCH * 0.5)
    dlg.apply()
    pump(0.2)


def edit(attr: str, title: str, name: str, work) -> None:
    """File the dialog 'Edit <title>...' and run ``work`` in it; one screenshot of the finished dialog."""
    def go(dlg):
        work(dlg)
        pump(WATCH)
        shot(dlg, name)
    in_dialog(lambda: win._on_edit_collection(attr, title), go)
    pump(0.5)
    shot(win, name + "_window")


# ===================================================================================================
print("1 new project: name and title")
shot(win, "01_start")
def settings(dlg):
    dlg._fields["chid"].setText(CASE)
    dlg._fields["title"].setText(f"Aalto Woods - spruce, flaming cone calorimeter, {REF['flux']:g} kW/m2 (Validation Guide 3.1)")
    shot(dlg, "02_project_settings")
in_dialog(win._on_project_settings, settings)

print("2 simulation parameters: time, output, environment")
def sim(dlg):
    def put(block, name, v):
        dlg.field_widget(block, name).set_value(v)
        pump(0.1)
    put("time", "t_end", REF["t_end"])                    # [R] end time
    put("time", "dt", REF["dt"])                          # [R]
    put("time", "wall_increment", int(REF["wall_inc"]))   # [R]
    put("environment", "tmpa", REF["tmpa"])               # [R] 27 C ambient
    for k in ("dt_slcf", "dt_bndf", "dt_isof", "dt_pl3d", "dt_ctrl"):
        put("output", k, None)                            # only device/HRR data are written
    put("output", "dt_devc", 10.0)                        # [G] data every 10 s
    put("output", "dt_hrr", 10.0)
    put("output", "smoke3d", False)
    dlg.tabs.setCurrentIndex(0)
    pump(WATCH)
    shot(dlg, "03_simulation_parameters")
    dlg.apply()
in_dialog(win._on_simulation_parameters, sim)

print("3 mesh: 20 x 20 x 30 cm box, 8 x 8 x 12 cells")
def mesh(dlg):
    x0, x1, y0, y1, z0, z1 = REF["xb"]
    new_object(dlg, name="MESH", x_min=x0, x_max=x1, y_min=y0, y_max=y1, z_min=z0, z_max=z1,
               cell_count=tuple(int(v) for v in REF["ijk"]))
edit("meshes", "Edit Meshes", "04_mesh", mesh)
view(zoom=0.9)
shot(win, "05_mesh_in_viewport")

print("4 ramps: temperature dependent conductivity and specific heat")
def ramps(dlg):
    T = lambda c: c + 273.15
    r = [("wood_k", [20, 300], lambda t: WOOD["k"][0] * T(t) + WOOD["k"][1]),                       # [G]
         ("wood_cp", [30, 230, 800], lambda t: 0.0044 * T(t) - 0.414),                              # [G]
         ("char_k", [20, 900], lambda t: 8.2e-5 * T(t) + 0.091),                                    # [G]
         ("char_cp", [20, 40, 60, 80, 100, 140, 180, 220, 260, 300, 350, 400, 500, 600, 700, 800],
          lambda t: 1.43 + 0.000355 * T(t) - 7.32e4 / T(t) ** 2),                                   # [G]
         ("KC_RAMP", [20.0, 200.0, 400.0, 600.0, 800.0, 1000.0], None)]                             # [R] ceramic board
    for name, temps, f in r:
        vals = [0.04, 0.05, 0.08, 0.12, 0.18, 0.25] if f is None else [round(f(t), 6) for t in temps]
        new_object(dlg, name=name, times=[float(t) for t in temps], values=vals)
edit("ramps", "Edit Ramps", "06_ramps", ramps)

print("5 species and reaction")
def species(dlg):
    for n in ("WATER VAPOR", "CARBON DIOXIDE"):           # [R] declared in the reference
        new_object(dlg, name=n)
edit("species", "Edit Species", "07_species", species)
def reaction(dlg):
    new_object(dlg, name="WOOD_PYROLYZATE", fuel="PYROLYZATE", c=6, h=10, o=5,            # [A] composition
               heat_of_combustion=WOOD["dHc"], soot_yield=0.01, radiative_fraction=0.0)    # Table 14.17 [G], [R]
edit("reactions", "Edit Reactions", "08_reaction", reaction)

print("6 materials: moisture, spruce, char, ceramic board")
def materials(dlg):
    w = WOOD
    new_object(dlg, name="MOISTURE", density=1000.0, conductivity=0.6, specific_heat=4.2, emissivity=0.9,
               a=8.37e12, e=1.21e5, heat_of_reaction=2500.0, n_reactions=1, gases=[("WATER VAPOR", 1.0)])
    # CHAR first: SPRUCE names it as its residue, and the editor checks that it exists
    new_object(dlg, name="CHAR", density=w["rho_c"], emissivity=0.84, conductivity_ramp="char_k", specific_heat_ramp="char_cp",
               a=w["A_c"], e=27685.0, heat_of_reaction=-32000.0, n_o2=0.68, n_reactions=1,
               gases=[("PRODUCTS", round(1.0 + NU_AIR, 5)), ("AIR", -NU_AIR)], gas_diffusion_depth=1e-4)
    new_object(dlg, name="SPRUCE", density=w["rho"], emissivity=0.9, conductivity_ramp="wood_k", specific_heat_ramp="wood_cp",
               a=w["A"], e=w["E"], n_s=1.89, heat_of_reaction=w["dHr"], n_reactions=1, residue=w["nu"], residue_id="CHAR",
               gases=[("PYROLYZATE", round(1 - w["nu"], 4))])
    new_object(dlg, name="CERAMIC", density=128.0, specific_heat=1.13, conductivity_ramp="KC_RAMP")     # [R]
    dlg.select("SPRUCE")
    pump(WATCH)
edit("materials", "Edit Materials", "09_materials", materials)

print(f"7 surface SAMPLE: 20 mm wet spruce on 13 mm ceramic board, {FLUX:g} kW/m2 cone flux")
def surface(dlg):
    layers = [dict(material_id="MOISTURE", thickness=0.02, mixture_ids=["MOISTURE", "SPRUCE"], mixture_fractions=[0.09, 0.91],
                   stretch_factor=REF["stretch"][0], cell_size_factor=REF["cell"][0]),
              dict(material_id="CERAMIC", thickness=REF["thick"][1], stretch_factor=REF["stretch"][1],
                   cell_size_factor=REF["cell"][1])]
    new_object(dlg, name="SAMPLE", backing="EXPOSED", heat_transfer_coefficient=15.0, external_flux=FLUX,
               minimum_layer_thickness=1e-10, layers=layers)
edit("surfaces", "Edit Surfaces", "10_surface", surface)

print("8 open boundaries and the specimen (vents)")
def vents(dlg):
    x0, x1, y0, y1, z0, z1 = REF["xb"]
    faces = {"XMIN": (x0, x0, y0, y1, z0, z1), "XMAX": (x1, x1, y0, y1, z0, z1), "YMIN": (x0, x1, y0, y0, z0, z1),
             "YMAX": (x0, x1, y1, y1, z0, z1), "ZMAX": (x0, x1, y0, y1, z1, z1)}
    for face, b in faces.items():
        new_object(dlg, name=f"OPEN_{face}", mb=face, surface_id="OPEN", x_min=b[0], x_max=b[1], y_min=b[2], y_max=b[3],
                   z_min=b[4], z_max=b[5])
    new_object(dlg, name="SPECIMEN", surface_id="SAMPLE", x_min=-0.05, x_max=0.05, y_min=-0.05, y_max=0.05, z_min=0.0, z_max=0.0)  # [A]
edit("vents", "Edit Vents", "11_vents", vents)
view(zoom=0.9)
shot(win, "12_model_iso")
view(CameraPreset.FRONT, zoom=0.9)
shot(win, "13_model_front")
view(zoom=0.9)

print("9 devices: HRRPUA and MLRPUA")
def devices(dlg):
    box = tuple(REF["devxb"])
    new_object(dlg, name="HRRPUA", quantity="HRRPUV", xb=box, spatial_statistic="VOLUME INTEGRAL",
               conversion_factor=100.0, units="kW/m2")
    new_object(dlg, name="MLRPUA", quantity="BURNING RATE", xb=box, spatial_statistic="SURFACE INTEGRAL", surf_id="SAMPLE",
               conversion_factor=100.0, units="kg/m2/s")
edit("devices", "Edit Devices", "14_devices", devices)
shot(win, "15_model_complete")

print("10 validate")
def validate_work(dlg):
    pump(WATCH)
    shot(dlg, "16_validation")
in_dialog(win._on_validate, validate_work) if False else win._on_validate()
pump(1.0)
shot(win, "16_validation_panel")

print("11 save project (File > Save As)")
proj = PROJ / f"{CASE}.pyfds"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(proj), "FireTwins Project (*.pyfds)"))
win._on_save_as()
pump(0.8)
shot(win, "17_saved_project")
api.save(str(PROJ / f"{CASE}.fds"))
print("saved:", proj, "and the .fds export; screenshots:", len(shots), "in", SHOTS, flush=True)
pump(2.0)
app.quit()
