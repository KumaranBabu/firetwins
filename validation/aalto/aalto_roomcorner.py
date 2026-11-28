"""Aalto Woods room-corner cases (Validation Guide 3.1 + 14.5.1): ISO 9705 test M12 and the modified room corner test, spruce lining.

Built with the FireTwins API. Tags: [G] given in the guide, [D] derived from guide data, [R] a choice the guide leaves open, taken from the
firemodels/fds Validation input files (layout, burner, mesh split, calibrated material values, output).

Layout (as in the reference): the burner corner is the origin, the 3.6 m room length runs along x, the 2.4 m width along y; the 20 cm front
wall is at x = 3.6 .. 3.8 and the domain continues 1.5 m outside it (to x = 5.3).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src")); sys.path.insert(0, HERE)
from pyfds.api.controller import FdsApi
from pyfds.domain.model import Material, Surface, Reaction, Ramp, Vent, Obstruction, Hole, Layer, Device

L, W, H, T = 3.6, 2.4, 2.4, 0.2                  # [G] room length, width, height; 20 cm front wall
DOOR_Y, DOOR_Z = (0.8, 1.6), 2.0                 # [G] 0.8 m wide, 2.0 m high, centred in the 2.4 m wide front wall
X_OUT = L + T + 1.5                              # [G] domain continues 1.5 m outside the front wall -> 5.3

# ceiling lining of the modified test: the triangular section as 10 stair-step strips (x_min, x_max, y_min, y_max) at z = 2.4   [R]
TRIANGLE = [(0.0, 0.2, 2.1, 2.3), (0.0, 0.4, 1.9, 2.1), (0.0, 0.6, 1.7, 1.9), (0.0, 0.8, 1.5, 1.7), (0.0, 1.0, 1.3, 1.5), (0.0, 1.2, 0.0, 1.3),
            (1.2, 1.4, 0.9, 1.1), (1.2, 1.6, 0.7, 0.9), (1.2, 1.8, 0.5, 0.7), (1.2, 2.0, 0.3, 0.5), (1.2, 2.2, 0.1, 0.3), (1.2, 2.4, 0.0, 0.1)]


def build(case, out_dir):
    modified = case == "modified"
    chid = "Roomcorner_" + case
    api = FdsApi(); api.new(chid=chid, title="")
    P = api.project
    # ---- meshes: 2 cm over the 0.5 m x 0.5 m burner corner for the full height [G]; 10 cm elsewhere [G]; the split and the MPI ranks [R]
    for name, ijk, xb, rank in [("Burner mesh", (25, 25, 60), (0, .5, 0, .5, 0, 1.2), 0), ("Above burner", (25, 25, 60), (0, .5, 0, .5, 1.2, 2.4), 1),
                                ("MESH2", (5, 19, 24), (0, .5, .5, 2.4, 0, 2.4), 2), ("MESH3", (48, 24, 24), (.5, X_OUT, 0, 2.4, 0, 2.4), 3)]:
        api.meshes.add_mesh(ijk=ijk, xb=xb, id=name, mpi_processor=rank)
    api.set_timing(t_end=330.0 if modified else 240.0)       # [R] ends of the two tests
    # ---- gas phase: propane burner, wood pyrolysate is also propane [R]
    api.species.add_species("WATER VAPOR")
    api.add_entity(Reaction(name="initialfire", fuel="PROPANE", soot_yield=0.01, radiative_fraction=0.0))      # [R]
    # ---- temperature dependent properties [G] formulas in kelvin (the reference's wood conductivity is a fitted pair of points [R])
    def ramp(rid, f, temps_c):
        api.add_entity(Ramp(name=rid, times=[float(t) for t in temps_c], values=[round(f(t + 273.15), 6) for t in temps_c]))
    api.add_entity(Ramp(name="wood_k", times=[20.0, 300.0], values=[0.062206, 0.150686]))
    ramp("char_k", lambda T_: 8.2e-5 * T_ + 0.091, [20, 900])
    ramp("wood_cp", lambda T_: 0.0044 * T_ - 0.414, [30, 230, 800])
    ramp("char_cp", lambda T_: 1.43 + 0.000355 * T_ - 7.32e4 / T_ ** 2, [20, 40, 60, 80, 100, 140, 180, 220, 260, 300, 350, 400, 500, 600, 700, 800])
    # ---- materials: Table 14.15 [G]; calibrated for FDS >= 6.7.8 (the guide's note on the rescaled pre-exponential factors) [R]
    api.add_entity(Material(name="MOISTURE", density=1000.0, conductivity=0.6, specific_heat=4.2, emissivity=0.9, n_reactions=1, a=8.37e12, e=1.21e5,
                            n_s=1.0, nu_gases=[1.0], spec_ids=["WATER VAPOR"], heat_of_reaction=2500.0))
    api.add_entity(Material(name="SPRUCE", density=408.0, emissivity=0.9, conductivity_ramp="wood_k", specific_heat_ramp="wood_cp", n_reactions=1,
                            heat_of_reaction=112.13179137272364, a=2.121e11, e=190.5e3, n_s=1.89, nu_gases=[0.85], spec_ids=["PROPANE"],
                            heat_of_combustion=13750.0, nu_residue=0.15, residue_id="CHAR"))
    api.add_entity(Material(name="CHAR", density=52.5, emissivity=0.8382565993593016, conductivity_ramp="char_k", specific_heat_ramp="char_cp",
                            heat_of_reaction=-32000.0, n_reactions=1, a=3.745907444886266, e=27685.49770046105, n_s=1.0, n_o2=0.68,
                            gas_diffusion_depth=1e-4, spec_ids=["PRODUCTS", "AIR"], nu_gases=[12.58455, -11.58455]))
    # lightweight concrete [G]: k = 0.1 W/m/K, alpha = 2e-7 m2/s, cp = 0.88 kJ/kg/K -> rho = k / (alpha cp) = 568.2 kg/m3 [D]
    api.add_entity(Material(name="CONCRETE", density=568.2, conductivity=0.1, specific_heat=0.88))
    # ---- surfaces: timber on 20 cm concrete [G] (10 mm, modified test 22 mm); solid-phase grid settings and exposed back [R]
    api.add_entity(Surface(name="woodenwalls", color="SANDY BROWN", backing="EXPOSED", minimum_layer_thickness=1e-10, delta_tmp_max=100.0,
                           n_layer_cells_max=500,
                           layers=[Layer(material_id="MOISTURE", thickness=0.022 if modified else 0.01, mixture_ids=["MOISTURE", "SPRUCE"],
                                         mixture_fractions=[0.09, 0.91], stretch_factor=1.2, cell_size_factor=0.5),            # [G] 9 % moisture
                                   Layer(material_id="CONCRETE", thickness=T, stretch_factor=2.0, cell_size_factor=1.0)]))
    api.add_entity(Surface(name="concretewalls", color="GRAY 80", layers=[Layer(material_id="CONCRETE", thickness=T)]))
    api.add_entity(Surface(name="burner", color="FLESH", spec_id_surf=["PROPANE"], heat_release_rate=2500.0))             # [G] 100 kW on 0.2 x 0.2 m [R]
    # ---- geometry
    def vent(surf, xb, **kw):
        api.add_entity(Vent(name=f"{surf}_{len(api.project.vents)}", surface_id=surf, x_min=xb[0], x_max=xb[1], y_min=xb[2], y_max=xb[3],
                            z_min=xb[4], z_max=xb[5], **kw))
    vent("burner", (0, .2, 0, .2, 0, 0), ior=3)
    if modified:                                  # [G] back wall, 2.4 m of the adjacent side wall and a triangular ceiling section lined
        vent("woodenwalls", (0, 0, 0, W, 0, H)); vent("woodenwalls", (0, W, 0, 0, 0, H))
        vent("concretewalls", (W, L, 0, 0, 0, H)); vent("concretewalls", (0, L, W, W, 0, H))
        for x0, x1, y0, y1 in TRIANGLE:
            vent("woodenwalls", (x0, x1, y0, y1, H, H))
        vent("concretewalls", (0, L, 0, W, H, H)); vent("concretewalls", (0, L, 0, W, 0, 0))
        front = ["concretewalls", "concretewalls", "INERT", "INERT", "INERT", "INERT"]
    else:                                         # [G] walls and ceiling lined, floor concrete
        vent("woodenwalls", (0, 0, 0, W, 0, H)); vent("woodenwalls", (0, L, 0, 0, 0, H)); vent("woodenwalls", (0, L, W, W, 0, H))
        vent("woodenwalls", (0, L, 0, W, H, H)); vent("concretewalls", (0, L, 0, W, 0, 0))
        front = ["woodenwalls", "concretewalls", "INERT", "INERT", "INERT", "INERT"]
    vent("OPEN", (X_OUT, X_OUT, 0, W, 0, H)); vent("OPEN", (L + T, X_OUT, 0, 0, 0, H)); vent("OPEN", (L + T, X_OUT, W, W, 0, H))
    vent("OPEN", (L + T, X_OUT, 0, W, H, H))
    api.add_entity(Obstruction(name="FRONT_WALL", x_min=L, x_max=L + T, y_min=0, y_max=W, z_min=0, z_max=H, surface_ids=front))
    api.add_entity(Hole(name="DOOR", x_min=L - 0.01, x_max=L + T + 0.01, y_min=DOOR_Y[0], y_max=DOOR_Y[1], z_min=0, z_max=DOOR_Z))
    # ---- output [R]: total HRR less the 100 kW burner, every 10 s
    P.dump.dt_devc = 10.0; P.dump.dt_hrr = 10.0
    for k in ("dt_slcf", "dt_bndf", "dt_isof", "dt_pl3d", "dt_ctrl"): setattr(P.dump, k, None)
    P.dump.smoke3d = False
    api.add_entity(Device(name="HRR", quantity="HRRPUV", xb=(0, X_OUT, 0, W, 0, H), spatial_statistic="VOLUME INTEGRAL", conversion_addend=-100.0, units="kW"))
    path = os.path.join(out_dir, chid + ".fds"); api.save(path); return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fds")
    for c in ("M12", "modified"):
        print(build(c, out))
