"""Atmospheric dispersion correlation: stack emission plume rise (FDS Validation Guide 3.4 and Sec. 15.3, Stull's example) built with the FireTwins API.

Tags: [G] given in the guide, [D] derived from guide data, [R] a choice the guide leaves open, taken from the firemodels/fds Validation input file.

Guide (Sec. 15.3): a z_s = 75 m stack emits SO2 at 250 g/s with an exit velocity W0 = 20 m/s and a temperature DT = 180 K above ambient (T0 = 293 K)
through an orifice of radius R0 = 2 m; wind speed U = 5 m/s fixed; temperature linearly stratified with dT/dz = -4.8, -8.8 and +5.2 K/km (three cases,
expected plume heights 290, 443 and 224 m). The stack is a 4 m x 4 m solid; the grid around it is 2 m cubes, then 4 m, then 8 m; the largest
domain is 800 m high and 1600 m long. The plume height is where the SO2 concentration peaks far downwind of the stack.
Where the guide says 76 m for the stack the reference uses 75 m (the stack height z_s); the reference is followed.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
from pyfds.api.controller import FdsApi
from pyfds.domain.model import Surface, Obstruction, Vent, Device, Slice, Mult, Particle, WindProfile

# case id -> lapse rate dT/dz in K/m [G]
CASES = {"plume_rise_1": -0.0048, "plume_rise_2": -0.0088, "plume_rise_3": 0.0052}

STACK = 4.0                                              # [G] 4 m x 4 m stack
Z_STACK = 75.0                                           # [G] stack height
SO2_RATE = 0.250                                         # [G] kg/s
W0, R0, DT_EXIT = 20.0, 2.0, 180.0                       # [G] exit velocity (m/s), orifice radius (m), exit temperature excess (K)
RHO_AIR = 1.2                                            # [R] density used for the exit flow of air, kg/m3
AREA = STACK * STACK                                     # the stack top, 16 m2
MASS_FLUX_SO2 = SO2_RATE / AREA                          # [D] 0.015625 kg/m2/s
MASS_FLUX_AIR = RHO_AIR * W0 * math.pi * R0 ** 2 / AREA  # [D] 18.85 kg/m2/s: the orifice flow (pi R0^2 W0) spread over the 16 m2 top
TMPA = 20.36                                             # [R] ambient, C (T0 = 293 K = 19.85 C in the guide)
T_EXIT = 200.0                                           # [R] C, = T0 + 180 K


def build(chid, out_dir):
    api = FdsApi(); api.new(chid=chid, title="Test plume rise height in stable atmosphere")
    P = api.project
    # ---- grid [G]: 2 m cubes around the stack, 4 m, then 8 m; 800 m high, 1600 m long beyond the first 250 m. The block layout [R]
    api.meshes.add_mesh(ijk=(50, 52, 50), xb=(-50.0, 50.0, -52.0, 52.0, 0.0, 100.0), id="m1", mult_id="mesh1")
    api.add_entity(Mult(name="mesh1", dz=100.0, k_upper=1))
    api.meshes.add_mesh(ijk=(50, 52, 50), xb=(50.0, 250.0, -104.0, 104.0, 0.0, 200.0), id="m2", mult_id="mesh2")
    api.add_entity(Mult(name="mesh2", dz=200.0, k_upper=1))
    api.meshes.add_mesh(ijk=(50, 50, 50), xb=(250.0, 650.0, -200.0, 200.0, 0.0, 400.0), id="m3", mult_id="mesh3")
    api.add_entity(Mult(name="mesh3", dx=400.0, dz=400.0, i_upper=3, k_upper=1))
    api.set_timing(t_end=900.0)                                          # [R] the guide plots 400-900 s
    for k in ('dt_slcf', 'dt_bndf', 'dt_isof', 'dt_pl3d', 'dt_devc', 'dt_ctrl'): setattr(P.dump, k, None)   # [R] the reference leaves the output intervals to FDS
    P.dump.smoke3d = False
    P.misc.tmpa = TMPA
    # ---- wind 5 m/s, linear temperature stratification [G]
    api.add_entity(WindProfile(name="WIND", speed=5.0, lapse_rate=CASES[chid]))
    api.species.add_species("SULFUR DIOXIDE")
    for face in ("XMIN", "XMAX", "YMIN", "YMAX", "ZMAX"):
        api.add_entity(Vent(name=f"OPEN_{face}", surface_id="OPEN", mb=face))
    api.add_entity(Particle(name="TRACERS", massless=True, sampling_factor=1))                       # [R] smoke-like tracers for the pictures
    # ---- stack top: SO2 and hot air [G]; flows derived [D]
    api.add_entity(Surface(name="TOP", color="BLACK", tmp_front=T_EXIT, spec_id_surf=["SULFUR DIOXIDE", "AIR"],
                           mass_fluxes=[MASS_FLUX_SO2, MASS_FLUX_AIR], part_id="TRACERS"))
    h = STACK / 2
    api.add_entity(Obstruction(name="STACK", x_min=-h, x_max=h, y_min=-h, y_max=h, z_min=0.0, z_max=Z_STACK, surface_ids=["TOP", "INERT", "INERT"]))
    # ---- plume height = where the SO2 peaks far downwind [G]: z of the maximum over a 50 m x 400 m column at x = 1800 m [R]
    api.add_entity(Device(name="z_CL", quantity="MASS FRACTION", spec_id="SULFUR DIOXIDE", xb=(1800.0, 1850.0, -200.0, 200.0, 0.0, 800.0),
                          spatial_statistic="MAXLOC Z"))
    for q, extra in (("VELOCITY", dict(vector=True)), ("TEMPERATURE", {}), ("DENSITY", {}), ("MASS FRACTION", dict(spec_id="SULFUR DIOXIDE"))):
        api.add_entity(Slice(name=f"SLICE_{q}", quantity=q, plane="Y", position=0.0, **extra))
    path = os.path.join(out_dir, chid + ".fds"); api.save(path); return path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fds")
    os.makedirs(out, exist_ok=True)
    for c in CASES:
        print(build(c, out))
