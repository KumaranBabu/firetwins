"""ATF Corridors experiments (FDS Validation Guide 3.3, results 5.2 / 7.1.1 / 8.x) built with the FireTwins API: six cases (50, 100, 240, 250, 500 kW, mixed).

Tags: [G] given in the guide, [D] derived from guide data, [R] a choice the guide leaves open (or states differently), taken from the
firemodels/fds Validation input files: reference_choices.json (stair boxes, rails, floors, door crack, thermocouple trees, probes, gauges).

Guide: two 17.0 m hallways (1.75 m wide) on two floors joined by a stairway with a landing; first floor closed (a door at the far end, closed),
second floor open at the far end below a 0.39 m soffit; walls/ceilings 1.2 cm gypsum board; floors cement board on plywood; stairs 2.5 cm pine;
natural-gas diffusion burner 0.45 m square, surface 0.37 m above the floor, centred in the corridor near the closed end, filled with gravel.

Where the reference differs from the guide text it is followed, so the generated file is the one the guide's curves came from:
gypsum 1.3 cm (guide 1.2 cm), burner 0.4 m square with its top at 0.40 m (guide 0.45 m, 0.37 m), hallway 17.0 m (guide 17.1 m).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
from pyfds.api.controller import FdsApi
from pyfds.domain.model import Material, Surface, Reaction, Ramp, Vent, Obstruction, Device, Slice, Layer
from pyfds.domain.model.hvac import HvacLeakage

CH = json.load(open(os.path.join(HERE, "reference_choices.json")))

BURNER_AREA = 0.4 * 0.4                                 # [R] 0.16 m2 burner face
# case: (ambient C, burner HRRPUA kW/m2, ramp of the burner [R]). HRRPUA = peak HRR / 0.16 m2 [D]: 48, 97, 242, 250, 485 kW and 500 kW max
RAMP_UP = [(0.0, 1.0)]
CASES = {
    "ATF_Corridors_050_kW": (20.0, 300.0, [(0.0, 0.24), (60.0, 1.0)]),
    "ATF_Corridors_100_kW": (23.0, 606.0, [(0.0, 0.12), (60.0, 1.0)]),
    "ATF_Corridors_240_kW": (25.0, 1512.5, [(0.0, 0.05), (60.0, 1.0)]),
    "ATF_Corridors_250_kW": (27.0, 1562.5, [(0.0, 0.05), (60.0, 1.0)]),
    "ATF_Corridors_500_kW": (27.0, 3031.25, [(0.0, 0.024), (60.0, 1.0)]),
    "ATF_Corridors_Mix_kW": (24.0, 3125.0, [(0.0, 0.024), (60.0, 0.097), (179.5, 0.097), (180.0, 0.194), (299.5, 0.194), (300.0, 0.484),
                                            (419.5, 0.484), (420.0, 0.097), (539.5, 0.097), (540.0, 0.97), (659.5, 0.97), (660.0, 0.097),
                                            (900.0, 0.097), (901.0, 0.0)]),     # the pulsed burner of the mixed-HRR experiment
}


def build(chid, out_dir):
    tmpa, hrrpua, ramp = CASES[chid]
    api = FdsApi(); api.new(chid=chid, title="ATF Experiments with corridors on two floors connected by a single stairwell")
    P = api.project
    for m in CH["meshes"]:                                               # [R] three meshes: corridor 1, the stairwell, corridor 2
        api.meshes.add_mesh(ijk=tuple(m["ijk"]), xb=tuple(m["xb"]), id=m["id"], color=m["color"])
    P.misc.simulation_mode = "SVLES"; P.misc.tmpa = tmpa                 # [R] ambient of the day of the experiment
    api.set_timing(t_end=900.0)                                          # [R]
    P.dump.dt_devc = 15.0; P.dump.sig_figs = 4; P.dump.sig_figs_exp = 2
    for k in ("dt_slcf", "dt_bndf", "dt_isof", "dt_pl3d", "dt_ctrl"): setattr(P.dump, k, None)
    P.dump.smoke3d = False
    # ---- natural gas burner [G]; methane, no soot [R]
    rx = api.add_entity(Reaction(name="REAC_1", fuel="METHANE", soot_yield=0.0))
    api.reactions.set_extra(rx, "FYI", "'Methane, C H_4'")
    # ---- materials [R] (conductivity W/m/K, specific heat kJ/kg/K, density kg/m3)
    def material(name, fyi, **kw):
        m = api.add_entity(Material(name=name, **kw)); api.materials.set_extra(m, "FYI", f"'{fyi}'"); return m
    material("GYPSUM", "NBSIR 88-3752", conductivity=0.17, specific_heat=1.09, density=650.0)
    material("YELLOW PINE", "Holman, 7th ed.", conductivity=0.147, specific_heat=2.8, density=640.0)
    material("CONCRETE", "NBSIR 88-3752", conductivity=1.8, specific_heat=1.04, density=2280.0)
    material("STEEL", "Drysdale, Intro to Fire Dynamics", emissivity=0.95, specific_heat=0.46, conductivity=45.8, density=7850.0)
    gyp = api.add_entity(Surface(name="GYPSUM BOARD", color="BEIGE", layers=[Layer(material_id="GYPSUM", thickness=0.013)]))   # walls and ceilings [G 1.2 cm, R 1.3 cm]
    api.surfaces.set_extra(gyp, "DEFAULT", True)
    api.add_entity(Surface(name="CONCRETE FLOOR", color="GRAY 60", layers=[Layer(material_id="CONCRETE", thickness=0.102)]))   # cement board floor [R]
    api.add_entity(Surface(name="WOOD FLOOR", color="BURLY WOOD 4", layers=[Layer(material_id="YELLOW PINE", thickness=0.015)]))   # stairs and landing [R]
    api.add_entity(Surface(name="STEEL PLATE", color="BLACK", layers=[Layer(material_id="STEEL", thickness=0.005)]))   # burner pan [R]
    api.add_entity(Surface(name="burner", color="RED", no_slip=True, heat_release_rate=hrrpua, ramp_q=("pulseprofile" if "Mix" in chid else "burner ramp")))
    api.add_entity(Ramp(name="pulseprofile" if "Mix" in chid else "burner ramp", times=[r[0] for r in ramp], values=[r[1] for r in ramp]))
    api.add_entity(Obstruction(name="BURNER", x_min=14.8, x_max=15.2, y_min=0.7, y_max=1.1, z_min=0.15, z_max=0.40,
                               surface_ids=["burner", "STEEL PLATE", "STEEL PLATE"]))                          # [R] 0.4 m x 0.4 m, top at 0.40 m
    # ---- stairs, landing, rails, floors [R]
    for ob in CH["obstructions"]:
        xb = ob["xb"]
        kw = dict(surface_ids=ob["surf_ids"]) if ob["surf_ids"] else dict(surface_id=ob["surf_id"] or "GYPSUM BOARD")      # no SURF_ID = the DEFAULT surface
        api.add_entity(Obstruction(name=f"OBST_{len(P.obstructions)}", x_min=xb[0], x_max=xb[1], y_min=xb[2], y_max=xb[3], z_min=xb[4], z_max=xb[5], **kw))
    for v in CH["vents"]:
        kw = dict(pbz=v["pbz"]) if v["pbz"] is not None else dict(x_min=v["xb"][0], x_max=v["xb"][1], y_min=v["xb"][2], y_max=v["xb"][3],
                                                                   z_min=v["xb"][4], z_max=v["xb"][5])
        api.add_entity(Vent(name=v["id"] or f"VENT_{len(P.vents)}", surface_id=v["surf_id"], color=v["color"], **kw))
    api.add_entity(HvacLeakage(name="DOOR LEAK", vent_id="DOOR CRACK", vent2_id="AMBIENT", area=0.01))   # crack under the closed door [R]
    # ---- output: thermocouple trees A-G, bi-directional probes H-K, gauges, oxygen sensors [R]
    api.add_entity(Slice(name="SLICE_T", quantity="TEMPERATURE", plane="Y", position=0.9, vector=True))
    for d in CH["devices"]:
        api.add_entity(Device(name=d["id"], quantity=d["quantity"], xyz=tuple(d["xyz"]), spec_id=d["spec_id"], ior=d["ior"],
                              orientation=tuple(d["orientation"]) if d["orientation"] else None))
    path = os.path.join(out_dir, chid + ".fds"); api.save(path); return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fds")
    os.makedirs(out, exist_ok=True)
    for c in CASES:
        print(build(c, out))
