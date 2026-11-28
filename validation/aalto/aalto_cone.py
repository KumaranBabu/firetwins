"""Aalto Woods (FDS Validation Guide 3.1, 14.5.1): cone calorimeter cases built with the FireTwins API from the guide only.
Tags: [G] given in the guide, [D] derived from guide data, [A] assumption (the guide is silent)."""
import sys, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
from pyfds.api.controller import FdsApi
from pyfds.domain.model import Material, Surface, Reaction, Ramp, Vent, Device, Layer

#            wood density, wood k(T[K]) = a*T+b, char yield, A, E, dHr, dHc, char density, char A    -- Table 14.15 [G]
WOODS = {"spruce": dict(rho=408.0, k=(3.16e-4, -0.0305),  nu=0.15, A=2.12e11, E=1.91e5, dHr=112.0, dHc=13750.0, rho_c=52.5,  A_c=3.75),
         "pine":   dict(rho=493.0, k=(3.57e-4, -0.00462), nu=0.16, A=1.8e11,  E=1.85e5, dHr=140.0, dHc=13850.0, rho_c=104.0, A_c=1.79)}
#                    mode: flaming | N2 | smolder                    heat fluxes of the cases (kW/m2) -- Fig. 14.16, 14.17 titles [G]
CASES = {("spruce", "flaming"): (25, 35, 50), ("pine", "flaming"): (25, 35, 50),
         ("spruce", "N2"): (35, 50), ("pine", "N2"): (35, 50),
         ("spruce", "smolder"): (25, 35), ("pine", "smolder"): (20, 30)}
Y_O2_AIR = 0.233                                  # [A]
# [R] choices the guide leaves open, taken from the firemodels/fds Validation input files (per case: end time, solid-grid factors, ...)
OPEN = json.load(open(os.path.join(HERE, "reference_open_choices.json")))


def build(wood, mode, flux, out_dir):
    w = WOODS[wood]
    chid = f"{wood}_{mode}_{flux}"
    ref = OPEN[chid]
    api = FdsApi(); api.new(chid=chid, title=f"Aalto Woods - {wood}, {mode} cone calorimeter, {flux} kW/m2")
    P = api.project
    if mode == "flaming":      # [G] 20 cm x 20 cm x 30 cm, 1 cm grid, gas phase modelled
        # DECISION: the guide text says 1 cm (20 x 20 x 30), but the guide's own curves (Fig. 14.16) were computed with the reference input,
        # 8 x 8 x 12 (2.5 cm), and 1 cm would cost about 15x the cells. Use the reference mesh. [R]
        api.meshes.add_mesh(ijk=tuple(int(v) for v in ref["ijk"]), xb=(-0.1, 0.1, -0.1, 0.1, 0.0, 0.3), id="MESH"); half = 0.1
    else:                      # [G] 30 cm cube, 10 cm cells, "the gaseous phase was not directly modeled"
        api.meshes.add_mesh(ijk=(3, 3, 3), xb=(-0.15, 0.15, -0.15, 0.15, 0.0, 0.3), id="MESH"); half = 0.15
        P.misc.solid_phase_only = True
        if mode == "N2":
            P.misc.y_o2_infty = ref["y_o2"]        # [R] 1e-5: inert test, practically no oxygen reaches the char
    api.set_timing(t_end=ref["t_end"]); P.misc.tmpa = ref["tmpa"]          # [R] end time = length of the experiment, ambient 27 C
    P.params.dt = ref["dt"]; P.params.wall_increment = int(ref["wall_inc"])    # [R]
    def ramp(rid, f, temps_c):
        api.add_entity(Ramp(name=rid, times=[float(t) for t in temps_c], values=[round(f(t + 273.15), 6) for t in temps_c]))
    ramp("wood_k", lambda T: w["k"][0] * T + w["k"][1], [20, 300])                                  # [G]
    ramp("wood_cp", lambda T: 0.0044 * T - 0.414, [30, 230, 800])                                   # [G]
    ramp("char_k", lambda T: 8.2e-5 * T + 0.091, [20, 900])                                         # [G]
    ramp("char_cp", lambda T: 1.43 + 0.000355 * T - 7.32e4 / T ** 2, [20, 40, 60, 80, 100, 140, 180, 220, 260, 300, 350, 400, 500, 600, 700, 800])  # [G]
    api.species.add_species("WATER VAPOR"); api.species.add_species("CARBON DIOXIDE")      # [R] declared in the reference
    api.add_entity(Reaction(name="WOOD_PYROLYZATE", fuel="PYROLYZATE", c=6, h=10, o=5,             # [A] composition, soot (Table 14.17), radiative fraction
                            heat_of_combustion=w["dHc"], soot_yield=0.01, radiative_fraction=0.0))   # [R]
    nu_air = 11.58455                                # [R] air consumed per kg char (eq. 14.23, Char + 2.67 O2 -> 3.67 CO2, with the reference's O2 fraction of air)
    api.add_entity(Material(name="MOISTURE", density=1000.0, conductivity=0.6, specific_heat=4.2, emissivity=0.9,
                            a=8.37e12, e=1.21e5, heat_of_reaction=2500.0, n_reactions=1, nu_gases=[1.0], spec_ids=["WATER VAPOR"]))
    api.add_entity(Material(name=wood.upper(), density=w["rho"], emissivity=0.9, conductivity_ramp="wood_k", specific_heat_ramp="wood_cp",
                            a=w["A"], e=w["E"], n_s=1.89, heat_of_reaction=w["dHr"], n_reactions=1,
                            nu_residue=w["nu"], residue_id="CHAR", nu_gases=[round(1 - w["nu"], 4)], spec_ids=["PYROLYZATE"]))
    api.add_entity(Material(name="CHAR", density=w["rho_c"], emissivity=0.84, conductivity_ramp="char_k", specific_heat_ramp="char_cp",
                            a=w["A_c"], e=27685.0, heat_of_reaction=-32000.0, n_o2=0.68, n_reactions=1,
                            nu_gases=[round(1.0 + nu_air, 5), -nu_air], spec_ids=["PRODUCTS", "AIR"], gas_diffusion_depth=1e-4))   # [R] GAS_DIFFUSION_DEPTH
    # [R] ceramic fibre board behind the specimen (density, conductivity ramp, specific heat) - not in the guide
    api.add_entity(Material(name="CERAMIC", density=128.0, specific_heat=1.13, conductivity_ramp="KC_RAMP"))
    api.add_entity(Ramp(name="KC_RAMP", times=[20.0, 200.0, 400.0, 600.0, 800.0, 1000.0], values=[0.04, 0.05, 0.08, 0.12, 0.18, 0.25]))
    # [G] 20 mm specimen with 9 % moisture, [R] 13 mm ceramic board, exposed back, h = 15 W/m2/K, solid-grid factors, minimum layer thickness
    api.add_entity(Surface(name="SAMPLE", backing="EXPOSED", heat_transfer_coefficient=15.0, external_flux=float(flux), minimum_layer_thickness=1e-10,
                           layers=[Layer(material_id="MOISTURE", thickness=0.02, mixture_ids=["MOISTURE", wood.upper()], mixture_fractions=[0.09, 0.91],
                                         stretch_factor=ref["stretch"][0], cell_size_factor=ref["cell"][0]),
                                   Layer(material_id="CERAMIC", thickness=ref["thick"][1], stretch_factor=ref["stretch"][1], cell_size_factor=ref["cell"][1])]))
    x0, x1, z1 = -half, half, 0.3
    for face, box in {"XMIN": (x0, x0, x0, x1, 0, z1), "XMAX": (x1, x1, x0, x1, 0, z1), "YMIN": (x0, x1, x0, x0, 0, z1),
                      "YMAX": (x0, x1, x1, x1, 0, z1), "ZMAX": (x0, x1, x0, x1, z1, z1)}.items():
        api.add_entity(Vent(name=f"OPEN_{face}", mb=face, surface_id="OPEN", x_min=box[0], x_max=box[1], y_min=box[2], y_max=box[3],
                            z_min=box[4], z_max=box[5]))
    api.add_entity(Vent(name="SPECIMEN", surface_id="SAMPLE", x_min=-0.05, x_max=0.05, y_min=-0.05, y_max=0.05, z_min=0.0, z_max=0.0))   # [A] 0.1 x 0.1 m
    P.dump.dt_devc = 10.0; P.dump.dt_hrr = 10.0     # [G] data every 10 s
    for k in ("dt_slcf", "dt_bndf", "dt_isof", "dt_pl3d", "dt_ctrl"): setattr(P.dump, k, None)
    P.dump.smoke3d = False
    box = (-0.15, 0.15, -0.15, 0.15, 0.0, z1)         # [R] output volume of the reference (larger than the flaming domain)
    api.add_entity(Device(name="HRRPUA", quantity="HRRPUV", xb=box, spatial_statistic="VOLUME INTEGRAL", conversion_factor=100.0, units="kW/m2"))   # 1/0.01 m2 [D]
    api.add_entity(Device(name="MLRPUA", quantity="BURNING RATE", xb=box, spatial_statistic="SURFACE INTEGRAL", surf_id="SAMPLE",
                          conversion_factor=100.0, units="kg/m2/s"))
    path = f"{out_dir}\{chid}.fds"; api.save(path); return path


if __name__ == "__main__":
    out = sys.argv[1]
    import os; os.makedirs(out, exist_ok=True)
    for (wood, mode), fluxes in CASES.items():
        for f in fluxes:
            print(build(wood, mode, f, out))
