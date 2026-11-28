"""ArupFire tunnel fire experiments (FDS Validation Guide 3.2, results 7.1.2 / Table 3.53) built with the FireTwins API.

Tags: [G] given in the guide, [D] derived from guide data, [R] a choice the guide leaves open, taken from the firemodels/fds Validation input
file (the arch profile, the HRR ramp of the experiment, the plate thermometers and the other probes: reference_choices.json).

Guide: a tunnel of 50 m2 cross-section, about 6.5 m high, 8 m wide, 300 m long; a 1 m x 2 m steel pan of heptane on water; peak heat release
rate about 5.3 MW (Table 3.53: 5344 kW, D = 1.6 m, D* = 1.8 m, D*/dx = 9); near-ceiling temperatures 2, 4, 6 and 8 m from the plume centreline.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
from pyfds.api.controller import FdsApi
from pyfds.domain.model import Material, Surface, Reaction, Ramp, Vent, Obstruction, Device, Prop, Mult, Slice, Layer

CH = json.load(open(os.path.join(HERE, "reference_choices.json")))

PAN = (49.0, 51.0, 3.8, 4.8, 0.0, 0.4)                 # [G] 2 m x 1 m pan (height 0.4 m [R]), at the centre of the tunnel length used
Q_PEAK = 5344.0                                        # [G] kW, Table 3.53
HRRPUA = Q_PEAK / 2.0                                  # [D] 2672 kW/m2 over the 2 m2 pan; the HRR ramp scales it
DX = 0.2                                               # [D] D*/dx = 9 with D* = 1.8 m  ->  dx = 0.2 m


def build(out_dir):
    api = FdsApi(); api.new(chid="Arup_Tunnel", title="Arup tunnel fire experiment")
    P = api.project
    api.set_timing(t_end=500.0)                                          # [R]
    P.misc.simulation_mode = "SVLES"                                     # [R] FDS 6.10 large-eddy mode used for the validation suite
    # ---- mesh: 120 x 45 x 35 cells of 0.2 m [D], five copies along the tunnel (x = -10 .. 110 m) [R]
    api.meshes.add_mesh(ijk=(120, 45, 35), xb=(-10.0, 14.0, -0.2, 8.8, 0.0, 7.0), id="MESH", mult_id="mesh")
    api.add_entity(Mult(name="mesh", dx=24.0, i_upper=4))
    # ---- fire: heptane pool, soot yield [R]; burner surface 2672 kW/m2 x the measured HRR curve [R]
    api.add_entity(Reaction(name="REAC_1", fuel="N-HEPTANE", soot_yield=0.015))
    api.add_entity(Material(name="STEEL", specific_heat=0.46, conductivity=45.8, density=7850.0))
    api.add_entity(Surface(name="Steel pool", color="GRAY 40", layers=[Layer(material_id="STEEL", thickness=0.012)]))      # [R] 12 mm steel pan wall
    api.add_entity(Surface(name="Burner", color="RED", tmp_front=500.0, heat_release_rate=HRRPUA, ramp_q="Burner_RAMP_Q"))
    api.add_entity(Ramp(name="Burner_RAMP_Q", times=[r[0] for r in CH["ramp"]], values=[r[1] for r in CH["ramp"]]))
    api.add_entity(Obstruction(name="POOL", x_min=PAN[0], x_max=PAN[1], y_min=PAN[2], y_max=PAN[3], z_min=PAN[4], z_max=PAN[5],
                               surface_ids=["Burner", "Steel pool", "Steel pool"]))
    # ---- tunnel: concrete, 2 m thick, arch profile as boxes along 100 m of the tunnel [R]
    api.add_entity(Material(name="CONCRETE", specific_heat=0.88, conductivity=1.0, density=2100.0))
    conc = api.add_entity(Surface(name="CONCRETE", color="GRAY 50", transparency=0.6, layers=[Layer(material_id="CONCRETE", thickness=2.0)]))
    api.surfaces.set_extra(conc, "DEFAULT", True)
    for xb in CH["profile"]:
        api.add_entity(Obstruction(name=f"TUNNEL_{len(P.obstructions)}", x_min=xb[0], x_max=xb[1], y_min=xb[2], y_max=xb[3], z_min=xb[4], z_max=xb[5],
                                   surface_id="CONCRETE"))
    # ---- open ends and sides [R]
    api.add_entity(Vent(name="END_W", surface_id="OPEN", pbx=-10.0))
    api.add_entity(Vent(name="END_E", surface_id="OPEN", pbx=110.0))
    for face in ("YMIN", "YMAX", "ZMAX"):
        api.add_entity(Vent(name=f"OPEN_{face}", surface_id="OPEN", mb=face))
    # ---- plate thermometers [R]
    api.add_entity(Surface(name="Plate Front", color="BLACK", backing="EXPOSED",
                           layers=[Layer(material_id="STEEL", thickness=0.0007), Layer(material_id="INSULATION", thickness=0.01)]))
    api.add_entity(Surface(name="Plate Back", color="PINK", backing="EXPOSED",
                           layers=[Layer(material_id="INSULATION", thickness=0.01), Layer(material_id="STEEL", thickness=0.0007)]))
    ins = api.add_entity(Material(name="INSULATION", density=208.0, conductivity_ramp="INSULATION_CONDUCTIVITY_RAMP",
                                  specific_heat_ramp="INSULATION_SPECIFIC_HEAT_RAMP"))
    api.materials.set_extra(ins, "FYI", "'Isolatek BLAZE-SHIELD DC/F - WTC FDS5 Validation'")
    api.add_entity(Ramp(name="INSULATION_CONDUCTIVITY_RAMP", times=[20.0, 377.0, 677.0], values=[0.05, 0.1, 0.2]))
    api.add_entity(Ramp(name="INSULATION_SPECIFIC_HEAT_RAMP", times=[20.0, 677.0], values=[0.8, 2.0]))
    for pl in CH["plates"]:
        xb = pl["xb"]
        api.add_entity(Obstruction(name=f"PLATE_{len(P.obstructions)}", x_min=xb[0], x_max=xb[1], y_min=xb[2], y_max=xb[3], z_min=xb[4], z_max=xb[5],
                                   surface_ids=pl["surf_ids"]))
    # ---- output: thermocouples 2 / 4 / 6 / 8 m either side of the plume centre at the ceiling [G]; the rest [R]
    P.dump.dt_hrr = 10.0; P.dump.dt_devc = 10.0; P.dump.sig_figs = 4; P.dump.sig_figs_exp = 2
    for k in ("dt_slcf", "dt_bndf", "dt_isof", "dt_pl3d", "dt_ctrl"): setattr(P.dump, k, None)
    P.dump.smoke3d = False
    api.add_entity(Prop(name="Big TC", diameter=0.003))
    for d in CH["devices"]:
        api.add_entity(Device(name=d["id"], quantity=d["quantity"], xyz=tuple(d["xyz"]), prop_id=d["prop"], ior=d["ior"]))
    api.add_entity(Slice(name="SLICE_T", quantity="TEMPERATURE", plane="Y", position=4.3, vector=True))
    path = os.path.join(out_dir, "Arup_Tunnel.fds"); api.save(path); return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fds")
    os.makedirs(out, exist_ok=True)
    print(build(out))
