"""Build user_manual_aalto.docx: the Aalto Woods spruce / flaming / 25 kW/m2 case from start to finish in FireTwins.
Screenshots come from gui_live/ (case set-up), gui_manual/ (contour output, run, results) and compare/ (verification).
    python validation/aalto/make_user_manual.py
"""
import csv
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
LIVE, MAN, CMP = HERE / "gui_live", HERE / "gui_manual", HERE / "compare"
doc = Document()
for s in doc.sections:
    s.left_margin = s.right_margin = Cm(2.0)
    s.top_margin = s.bottom_margin = Cm(2.0)
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(10.5)
fig_no = [0]


def H(text, lvl=1):
    return doc.add_heading(text, level=lvl)


def P(text="", bold=False, italic=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    return p


def B(items, style="List Bullet"):
    for t in items:
        doc.add_paragraph(t, style=style)


def N(items):
    B(items, "List Number")


def T(rows, header=None, widths=None):
    t = doc.add_table(rows=0, cols=len(rows[0]) if rows else len(header))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    if header:
        cells = t.add_row().cells
        for c, h in zip(cells, header):
            c.text = ""
            c.paragraphs[0].add_run(h).bold = True
    for r in rows:
        cells = t.add_row().cells
        for c, v in zip(cells, r):
            c.text = str(v)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9)
    if widths:
        for row in t.rows:
            for c, w in zip(row.cells, widths):
                c.width = Cm(w)
    doc.add_paragraph()


def F(path, caption, width=16.0):
    path = Path(path)
    if not path.exists():
        P(f"[missing figure: {path.name}]", italic=True)
        return
    fig_no[0] += 1
    doc.add_picture(str(path), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    c = doc.add_paragraph(f"Figure {fig_no[0]}. {caption}")
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.runs[0].italic = True
    c.runs[0].font.size = Pt(9)


def NOTE(text):
    p = doc.add_paragraph()
    r = p.add_run("Note: ")
    r.bold = True
    p.add_run(text)


# ------------------------------------------------------------------------------------------------ title
t = doc.add_heading("FireTwins User Manual", 0)
P("Aalto Woods: cone calorimeter, spruce, flaming, 25 kW/m2", bold=True)
P("From an empty project to results and plots, step by step. Case taken from the FDS Validation Guide, Section 3.1 "
  "(Aalto Woods, Section 14.5.1 / 14.8.1, Figure 14.16).")
P("Everything in this manual was done in the real FireTwins window; the screenshots are taken from that session. "
  "The project files are in validation/aalto/projects/.")

H("Contents", 1)
B(["1. The case in a nutshell", "2. Files and programs you need", "3. Part A - Build the case (project settings to devices)",
   "4. Part B - Add contour (slice) output", "5. Part C - Run the simulation", "6. Part D - Results: contours, time bar, plots",
   "7. Part E - Check the model against the original reference", "8. Tips and troubleshooting", "9. Appendix - all values"])

# ------------------------------------------------------------------------------------------------ 1
H("1. The case in a nutshell", 1)
P("A cone calorimeter test heats a small wood specimen from above with a radiant cone heater and measures how fast it "
  "burns. Aalto University tested spruce and pine at several heat fluxes. The Validation Guide uses the tests to check "
  "FDS's wood pyrolysis model. This manual rebuilds one of them: spruce, with flames above the specimen (gas phase "
  "modelled), at a cone heat flux of 25 kW/m2.")
T([["Specimen", "Spruce, 20 mm thick, 9 % moisture, burning on its top face (0.1 m x 0.1 m)"],
   ["Backing", "13 mm ceramic fibre board, back face exposed to the room (h = 15 W/m2/K)"],
   ["Heating", "25 kW/m2 external flux (the cone heater)"],
   ["Domain", "0.2 m x 0.2 m x 0.3 m, open on all sides and the top, 8 x 8 x 12 cells (2.5 cm)"],
   ["Chemistry", "Wood -> 15 % char + 85 % pyrolysis gas; moisture evaporates; char oxidises; gas burns as C6H10O5"],
   ["Outputs", "HRRPUA (heat release rate per unit area) and MLRPUA (mass loss rate per unit area) every 10 s"],
   ["Run time", "2000 s of simulated time (the experiment lasts about 33 minutes)"]],
  widths=[3.5, 13])
P("Values in the build script are tagged: [G] given in the guide, [D] derived from guide data, [A] an assumption where "
  "the guide is silent, [R] taken from the reference input file of the firemodels/fds Validation folder (for choices "
  "the guide leaves open, such as grid factors and the ceramic board properties).", italic=True)

# ------------------------------------------------------------------------------------------------ 2
H("2. Files and programs you need", 1)
B(["FireTwins (the model editor) and FireTwins Results (the 3D viewer, started from the editor's Results menu).",
   "FDS 6.10.1 (found automatically in the fds_smv folder or the usual install folders).",
   "Project files made in this manual: projects/spruce_flaming_25.pyfds (the validation case) and "
   "projects/spruce_flaming_25_contours.pyfds (same case plus contour output, shorter).",
   "The experiment: reference/Aalto_Woods/exp/spruce_flaming_25kW.csv (time, HRRPUA)."])

# ------------------------------------------------------------------------------------------------ 3
H("3. Part A - Build the case", 1)
P("Every step uses a normal FireTwins dialog. Fields marked in the tables are what to type.")
F(LIVE / "01_start.png", "FireTwins after File > New: an empty project. The Project Explorer (left) lists every kind of object.")

H("A1. Project name", 2)
P("File > Project Settings. Type the CHID (it becomes the name of every output file) and a title.")
T([["CHID", "spruce_flaming_25"], ["Title", "Aalto Woods - spruce, flaming cone calorimeter, 25 kW/m2 (Validation Guide 3.1)"]])
F(LIVE / "02_project_settings.png", "Project Settings dialog.", 11)

H("A2. Simulation parameters", 2)
P("Model > Simulation Parameters. Three tabs matter here.")
T([["Time", "End time T_END = 2000 s; initial time step DT = 0.5 s; wall increment = 1 [R]"],
   ["Environment", "Ambient temperature 27 degC [R]"],
   ["Output", "Device interval 10 s and HRR interval 10 s [G]; every other interval (slices, boundary files, isosurfaces, "
              "Plot3D, controls) left empty; 3D smoke off. Only device and HRR data are written."]],
  widths=[3, 13.5])
F(LIVE / "03_simulation_parameters.png", "Simulation Parameters dialog (Output tab).", 12)
NOTE("The validation case writes only the two device curves, so that 2000 s of simulation produces small files. "
     "Part B adds contour output to a copy of the case.")

H("A3. The computational mesh", 2)
P("Model > Edit Meshes > New. A single mesh covers the burning region: x and y from -0.1 to 0.1 m, z from 0 to 0.3 m, "
  "8 x 8 x 12 cells. The specimen sits on the floor at the centre.")
T([["Name", "MESH"], ["X min / max", "-0.1 / 0.1 m"], ["Y min / max", "-0.1 / 0.1 m"], ["Z min / max", "0 / 0.3 m"],
   ["Cells (I, J, K)", "8, 8, 12  (2.5 cm cubes)"]])
F(LIVE / "04_mesh.png", "Edit Meshes dialog with the new mesh.", 14)
F(LIVE / "05_mesh_in_viewport.png", "The mesh as drawn in the 3D view.", 14)
NOTE("The guide text asks for 1 cm cells (20 x 20 x 30). The guide's own result curves were computed with the reference "
     "input, which uses 2.5 cm cells (about 15 times fewer cells), so this case follows the reference.")

H("A4. Ramps: temperature-dependent properties", 2)
P("Model > Edit Ramps. Wood and char conductivity and specific heat change with temperature, so each is a ramp "
  "(x = temperature in degC, y = property). Values are from guide Table 14.15.")
T([["wood_k", "20, 300 degC", "k = a T + b with T in K; spruce a = 3.16e-4, b = -0.0305 W/m/K"],
   ["wood_cp", "30, 230, 800 degC", "cp = 0.0044 T - 0.414 kJ/kg/K"],
   ["char_k", "20, 900 degC", "k = 8.2e-5 T + 0.091 W/m/K"],
   ["char_cp", "16 points 20-800 degC", "cp = 1.43 + 0.000355 T - 7.32e4 / T^2"],
   ["KC_RAMP", "20-1000 degC", "ceramic board conductivity 0.04 to 0.25 W/m/K [R]"]],
  header=["Ramp", "Temperatures", "Meaning"], widths=[2.5, 4, 10])
F(LIVE / "06_ramps.png", "Edit Ramps dialog: the list of ramps (left) and the temperature / value table.", 14)

H("A5. Species and the combustion reaction", 2)
P("Model > Edit Species: add WATER VAPOR and CARBON DIOXIDE (water from drying, CO2 for the output). Model > Edit "
  "Reactions: the pyrolysis gas burns as a single fuel.")
T([["Reaction name", "WOOD_PYROLYZATE"], ["Fuel", "PYROLYZATE"], ["Formula", "C6 H10 O5 [A]"],
   ["Heat of combustion", "13750 kJ/kg (spruce) [G]"], ["Soot yield", "0.01 [G]"], ["Radiative fraction", "0"]])
F(LIVE / "07_species.png", "Edit Species.", 13)
F(LIVE / "08_reaction.png", "Edit Reactions with the FDS record preview at the bottom.", 14)

H("A6. Materials", 2)
P("Model > Edit Materials. Four materials describe the specimen. The Pyrolysis tab holds the reaction constants; the "
  "Byproducts tab says what a material turns into.")
T([["MOISTURE", "Water in the wood: density 1000, k 0.6, cp 4.2, emissivity 0.9; evaporates (A 8.37e12, E 1.21e5, "
                "H 2500 kJ/kg) into WATER VAPOR"],
   ["CHAR", "Residue of wood: density 52.5, emissivity 0.84, k and cp ramps; oxidises (A 3.75, E 27685, "
            "H -32000 kJ/kg, O2 order 0.68); byproducts PRODUCTS +12.5846 and AIR -11.5846 (air is consumed); "
            "gas diffusion depth 1e-4 m"],
   ["SPRUCE", "Density 408; k and cp ramps; emissivity 0.9; A 2.12e11, E 1.91e5, H 112 kJ/kg, order 1.89; "
              "byproducts 0.85 PYROLYZATE gas + 0.15 residue CHAR"],
   ["CERAMIC", "Ceramic fibre board: density 128, cp 1.13, k from KC_RAMP"]],
  header=["Material", "Main data"], widths=[2.8, 13.7])
F(LIVE / "09_materials.png", "Edit Materials, SPRUCE selected (Pyrolysis tab).", 14)
NOTE("Create CHAR before SPRUCE: SPRUCE names CHAR as its residue and the editor checks that it exists. A negative "
     "byproduct yield (AIR -11.58) is valid: it is a gas the reaction consumes.")

H("A7. The surface of the specimen", 2)
P("Model > Edit Surfaces > New. SAMPLE is a layered surface: 20 mm of wet wood (a mixture of MOISTURE 9 % and SPRUCE "
  "91 %) on 13 mm of ceramic board, with the cone heat flux on top.")
T([["Name", "SAMPLE"], ["Backing", "EXPOSED (back face open to the room)"], ["Heat transfer coefficient", "15 W/m2/K"],
   ["External flux", "25 kW/m2"], ["Layer 1", "MOISTURE / SPRUCE mixture 0.09 / 0.91, 20 mm, stretch 1.2 [R], cell size factor 0.3 [R]"],
   ["Layer 2", "CERAMIC, 13 mm, stretch 2.0 [R], cell size factor 1.0 [R]"], ["Minimum layer thickness", "1e-10 m"]])
F(LIVE / "10_surface.png", "Edit Surfaces: the layer table.", 14)

H("A8. Open boundaries and the specimen", 2)
P("Model > Edit Vents. Five open vents on the side and top faces of the mesh let air in and out; the SPECIMEN vent "
  "puts the SAMPLE surface on the floor in a 0.1 m x 0.1 m square.")
T([["OPEN_XMIN / XMAX / YMIN / YMAX / ZMAX", "MB = the face; surface OPEN"],
   ["SPECIMEN", "surface SAMPLE; x, y from -0.05 to 0.05 m at z = 0"]])
F(LIVE / "11_vents.png", "Edit Vents.", 14)
F(LIVE / "12_model_iso.png", "The model so far: the mesh box and the specimen on its floor (isometric view).", 14)
F(LIVE / "13_model_front.png", "Front view.", 14)

H("A9. Output devices", 2)
P("Model > Edit Devices. Two volume/surface integrals are written as the measured quantities. Both use a conversion "
  "factor of 100 (= 1 / 0.01 m2) to turn totals over the 0.1 m x 0.1 m specimen into per-area values.")
T([["HRRPUA", "quantity HRRPUV, VOLUME INTEGRAL over the box -0.15..0.15, -0.15..0.15, 0..0.3 m, factor 100, kW/m2"],
   ["MLRPUA", "quantity BURNING RATE, SURFACE INTEGRAL on surface SAMPLE, same box, factor 100, kg/m2/s"]],
  widths=[2.8, 13.7])
F(LIVE / "14_devices.png", "Edit Devices.", 14)
F(LIVE / "15_model_complete.png", "The complete model in the main window.")

H("A10. Check and save", 2)
P("Model > Validate Project runs the model checks. This case produces a single warning: PYROLYZATE is not declared "
  "as a species. That is expected, because FDS creates the fuel species from the reaction. Then File > Save As and "
  "choose a .pyfds file: the project file holds the whole case, including the 3D view settings. File > Export as FDS writes "
  "the plain .fds input.")
F(LIVE / "16_validation_panel.png", "Validation panel after Model > Validate Project.")
F(LIVE / "17_saved_project.png", "The saved project (CHID and title in the status bar).")

# ------------------------------------------------------------------------------------------------ 4
H("4. Part B - Add contour (slice) output", 1)
P("The validation case writes no field data. To look at flames and temperature contours, a copy of the case is "
  "extended with slices (2D planes of a quantity written at regular intervals).")
N(["File > Open the validation project (spruce_flaming_25.pyfds).",
   "Model > Simulation Parameters: End time 200 s (the flame is established long before) and, on the Output tab, "
   "Slice interval 2 s.",
   "File > Project Settings: new CHID spruce_flaming_25_contours.",
   "Output > Add Slice, three times: TEMPERATURE on the Y = 0 plane (SLICE_T_Y0), HRRPUV on the Y = 0 plane "
   "(SLICE_HRRPUV_Y0), and TEMPERATURE on the horizontal plane Z = 0.04 m (SLICE_T_Z4CM).",
   "Validate, then File > Save As spruce_flaming_25_contours.pyfds."])
F(MAN / "a01_file_menu.png", "File menu: Open.", 10)
F(MAN / "a02_project_open.png", "The validation project opened again.")
F(MAN / "a03_sim_params_output.png", "Simulation Parameters, Output tab: slice interval 2 s.", 12)
F(MAN / "a04_project_settings.png", "New CHID for the contour copy.", 11)
F(MAN / "a05_add_slice_temperature.png", "Adding a slice: quantity, plane and position.", 11)
F(MAN / "a06_model_with_slices.png", "The model with the three slices in the Project Explorer.")
F(MAN / "a07_validation.png", "Validation before saving.")
F(MAN / "a08_saved.png", "Saved contour project.")

# ------------------------------------------------------------------------------------------------ 5
H("5. Part C - Run the simulation", 1)
P("Analysis > Run Simulation (or the Run Simulation button on the toolbar) opens the Run dialog. Pick a folder for the "
  "input and results (Browse), leave the FDS version on 'as configured' or press Locate FDS, and press Run. The dialog first "
  "summarises the model (here 1 mesh, 768 cells, 25 mm cells, 0 errors, 1 warning) and can check the model before starting. "
  "For this small single-mesh case one process on this computer is enough.")
F(MAN / "b01_run_dialog.png", "Run Simulation dialog.", 10)
P("The Run Monitor tab opens at the bottom of the window. It shows a progress bar (simulated time against the end "
  "time), the heat release rate graph as it develops, the live FDS log (time step, CFL, divergence), and the buttons "
  "Pause, Stop and Open Results Viewer.")
F(MAN / "b02_run_monitor_15pct.png", "Run Monitor at about 15 % of the run (the specimen has not ignited yet: heat release is still zero).")
F(MAN / "b02_run_monitor_50pct.png", "Run Monitor at about 50 %.", 14)
F(MAN / "b02_run_monitor_85pct.png", "Run Monitor at about 85 %.", 14)
F(MAN / "b03_run_finished.png", "Finished: state done, with the output folder named.")
P("Files written by FDS (in the run folder, named after the CHID):", bold=True)
T([["*.fds", "the input written from the project"], ["*.smv", "Smokeview index: lists all result files; this is what the viewer opens"],
   ["*_devc.csv", "device data: HRRPUA and MLRPUA against time"], ["*_hrr.csv", "total heat release rate summary"],
   ["*.sf", "slice data (one file per slice and mesh)"], ["*.out", "the FDS log"],
   ["*_steps.csv, *_cpu.csv", "time-step and CPU statistics"]], widths=[3.5, 13])

# ------------------------------------------------------------------------------------------------ 6
H("6. Part D - Results: contours, time bar, plots", 1)
P("Results > Open FireTwins Results starts the viewer (Results > View Results of Last Run opens the last run directly). It is a "
  "separate program so a run can be examined while the editor stays free. In the viewer, File > Open Results (.smv)... "
  "loads the run.")
F(MAN / "c01_results_menu.png", "Results menu of the editor.", 10)
F(MAN / "c02_results_loaded.png", "FireTwins Results with the run loaded. The Navigation View on the left lists geometry, "
  "devices, saved views and the FDS Results (2D slices).")

H("D1. Contours on a slice", 2)
P("In the Navigation View open FDS Results > 2D Slices and double-click a slice (or tick it) to show its contour. The "
  "colour bar on the right gives the scale; the clock at the bottom right shows the time of the frame.")
F(MAN / "c03_temperature_slice_start.png", "Temperature on the Y = 0 plane at the first frame: cold, nothing has ignited.")
F(MAN / "c04_temperature_slice_mid.png", "Mid run: the flame plume rising from the specimen.")
F(MAN / "c05_temperature_slice_end.png", "End of the contour run (200 s): an established flame, about 260 degC at the core.")
P("The heat release contour (HRRPUV) shows where combustion happens, as a thin flame sheet above the specimen. A second, "
  "horizontal slice shows the plume cross-section; several slices can be shown together.")
F(MAN / "c06_hrrpuv_slice.png", "Heat release rate per unit volume on the Y = 0 plane.")
F(MAN / "c07_two_slices.png", "A vertical and a horizontal temperature slice together.")

H("D2. Time bar", 2)
B(["Drag the slider, or use the first / previous / next / last buttons, to move through the frames.",
   "Play runs the animation; the x1 box and the divide / multiply buttons change the speed; Loop repeats it.",
   "The status bar shows the active layers and the current time."])

H("D3. Colour bar and rendering", 2)
P("Preferences > Colorbar changes the range, the colour map and the number of labels for a quantity. Preferences > "
  "Rendering sets the image quality and the style of surfaces.")
F(MAN / "c08_colorbar_dialog.png", "Colour bar settings.", 12)
F(MAN / "c09_rendering_dialog.png", "Rendering settings.", 12)

H("D4. Views", 2)
P("The View menu and the toolbar give standard views (Top, Front, Side, Reset Camera), perspective or orthogonal "
  "projection, a section box, dimensions and labels. View > New View saves the current camera by name and it can be "
  "restored from Views in the Navigation View.")
F(MAN / "c10_view_front.png", "Front view of the temperature slice.", 14)
F(MAN / "c10_view_top.png", "Top view with the horizontal slice.", 14)
F(MAN / "c10_view_isometric.png", "Isometric view.", 14)

H("D5. Plots of device data", 2)
P("File > Load CSV File loads device data. Load the run's *_devc.csv and the experiment file "
  "spruce_flaming_25kW.csv. Tools > Time History Plot opens a plot window listing every column; tick the series to draw. "
  "The dashed vertical line is the time of the current frame in the 3D view.")
F(MAN / "c11_csv_loaded.png", "After loading the device file and the experiment file.")
F(MAN / "c12_plot_hrrpua_vs_experiment.png", "HRRPUA: FDS (blue) against the measurement (orange).", 14)
F(MAN / "c13_plot_mlrpua.png", "MLRPUA, the mass loss rate per unit area, from the FDS device.", 14)

H("D6. Pictures, movies and saving the view", 2)
P("File > Save Screenshot saves still images of chosen times; File > Movie renders an animation "
  "of the whole run or a time range. File > Save As stores the whole visualization (loaded files, active layers, "
  "colour bars, views) as a .pyfdsv file that can be re-opened.")
F(MAN / "c14_screenshot_dialog.png", "Screenshot dialog.", 12)
F(MAN / "c15_movie_dialog.png", "Movie dialog.", 12)
F(MAN / "c16_saved_visualization.png", "Visualization saved.")

# ------------------------------------------------------------------------------------------------ 7
H("7. Part E - Check the model against the original reference", 1)
P("Three independent checks were made on the case that was built in the GUI.")
H("E1. Input file against the reference input", 2)
P("The .fds written by FireTwins from the saved project was compared, namelist by namelist, with the Validation file "
  "firemodels/fds Validation/Aalto_Woods/FDS_Input_Files/spruce_flaming_25.fds (after merging its common include files). "
  "Result: 0 real differences. 28 differences are benign (default values that FireTwins writes and the reference leaves out, "
  "ordering and number formatting).")
H("E2. FDS accepts the file", 2)
P("FDS 6.10.1 ran the case from the GUI-written file for the full 2000 s without errors.")
H("E3. Results against the experiment and the Validation Guide figure", 2)
P("The HRRPUA of the run is plotted against the experiment and against the guide's Figure 14.16 panel "
  "'spruce; flaming; 25 kW'. The guide's figure was computed with an earlier FDS (6.9.1); the dotted line is the same "
  "reference input run with FDS 6.10.1 on this computer.")
F(CMP / "compare_spruce_flaming_25.png", "HRRPUA of the GUI-built case, the reference input run and the experiment, "
  "next to the Validation Guide figure.", 17)
stats = CMP / "stats.txt"
if stats.exists():
    P(stats.read_text().strip(), italic=True)
P("As in the guide, FDS reproduces the shape (an initial peak, a plateau, a late char-oxidation hump) but "
  "under-predicts the initial peak and the plateau for spruce at 25 kW/m2. That is a known result of the model, not an "
  "error in the set-up.")

# ------------------------------------------------------------------------------------------------ 8
H("8. Tips and troubleshooting", 1)
B(["Use File > Save As often; .pyfds keeps everything, .fds only the FDS input.",
   "Model > Validate Project before every run. Errors must be fixed, warnings read.",
   "If a material is refused with 'residue material does not exist', create the residue material first.",
   "If a ramp or material is not offered in a drop-down list, close and reopen the dialog; lists are read when it opens.",
   "A run that stops at once: open the .out file in the run folder (the Run Monitor shows it). The most common cause "
   "is an input FDS does not accept (an unknown quantity or a missing surface).",
   "No slices in the viewer: check that the Slice interval on the Output tab is not empty, and that the .sf files "
   "are in the run folder.",
   "A flaming run at 1 cm cells takes about 15 times longer than this one; start with the 2.5 cm mesh."])

# ------------------------------------------------------------------------------------------------ 9
H("9. Appendix - all values", 1)
P("Sources: [G] guide Table 14.15 / 14.17 and text; [D] derived; [A] assumption; [R] reference input. "
  "The generator scripts validation/aalto/aalto_cone.py (API) and gui_build_spruce_flaming_25.py (GUI) hold every "
  "value with its tag.")
T([["Wood density / char density", "408 / 52.5 kg/m3 [G]"], ["Wood k", "3.16e-4 T - 0.0305 W/m/K [G]"],
   ["Wood cp", "0.0044 T - 0.414 kJ/kg/K [G]"], ["Char k, cp", "8.2e-5 T + 0.091; 1.43 + 3.55e-4 T - 7.32e4/T^2 [G]"],
   ["Wood pyrolysis", "A 2.12e11 1/s, E 1.91e5 kJ/kmol, n 1.89, H 112 kJ/kg, char yield 0.15 [G]"],
   ["Char oxidation", "A 3.75, E 27685, H -32000 kJ/kg, n_O2 0.68; air 11.58 kg per kg char [G]/[R]"],
   ["Moisture", "9 %, A 8.37e12, E 1.21e5, H 2500 kJ/kg [G]"],
   ["Gas combustion", "C6H10O5, 13750 kJ/kg, soot 0.01, radiative fraction 0"],
   ["Mesh", "8 x 8 x 12 cells, 0.2 x 0.2 x 0.3 m [R]"], ["T_END, DT", "2000 s, 0.5 s [R]"], ["Ambient", "27 degC [R]"],
   ["Output interval", "10 s [G]"]], header=["Item", "Value"], widths=[5, 11.5])

out = HERE / "user_manual_aalto.docx"
doc.save(out)
print(out, "figures:", fig_no[0])
