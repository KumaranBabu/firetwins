"""Gaps found while building the Aalto Woods validation case from the guide: mixed layers, N_O2, device UNITS, output defaults."""
from pyfds.domain.model import Layer, Material, Surface, Device, FdsProject
from pyfds.io.fds_parser import FdsParser
from pyfds.io.fds_writer import FdsWriter


def _line(text, tag):
    return next(ln for ln in text.splitlines() if ln.startswith(tag))


def test_mixed_layer_is_written_in_indexed_form():
    p = FdsProject(chid="t")
    p.add_entity(Surface(name="S", layers=[
        Layer(material_id="WATER", thickness=0.02, mixture_ids=["WATER", "WOOD"], mixture_fractions=[0.09, 0.91]),
        Layer(material_id="BOARD", thickness=0.013)]))
    line = _line(FdsWriter().to_string(p), "&SURF")
    assert "THICKNESS=0.02,0.013" in line
    assert "MATL_ID(1,:)='WATER','WOOD'" in line and "MATL_MASS_FRACTION(1,:)=0.09,0.91" in line and "MATL_ID(2,:)='BOARD'" in line


def test_mixed_layer_round_trips_through_the_parser():
    text = ("&HEAD CHID='t' /\n&SURF ID='S', THICKNESS(1:2)=0.02,0.013, MATL_ID(1,:)='WATER','WOOD', MATL_ID(2,1)='BOARD', "
            "MATL_MASS_FRACTION(1,:)=0.09,0.91 /\n&TAIL /\n")
    project = FdsParser().parse_string(text)
    layers = project.surfaces[0].layers
    assert [l.thickness for l in layers] == [0.02, 0.013]
    assert (layers[0].mixture_ids, layers[0].mixture_fractions) == (["WATER", "WOOD"], [0.09, 0.91])
    assert not project.surfaces[0].fds_extra
    again = FdsParser().parse_string(FdsWriter().to_string(project)).surfaces[0].layers
    assert (again[0].mixture_ids, again[0].mixture_fractions) == (["WATER", "WOOD"], [0.09, 0.91])


def test_plain_layers_still_use_matl_id_list():
    p = FdsProject(chid="t")
    p.add_entity(Surface(name="S", layers=[Layer(material_id="A", thickness=0.1), Layer(material_id="B", thickness=0.2)]))
    line = _line(FdsWriter().to_string(p), "&SURF")
    assert "MATL_ID='A','B'" in line and "MATL_ID(1" not in line


def test_n_o2_gas_diffusion_depth_and_device_units_round_trip():
    p = FdsProject(chid="t")
    p.add_entity(Material(name="CHAR", n_o2=0.68, gas_diffusion_depth=1e-4, a=3.75, e=27685.0, n_reactions=1))
    p.add_entity(Device(name="D", quantity="HRRPUV", xb=(0, 1, 0, 1, 0, 1), spatial_statistic="VOLUME INTEGRAL", units="kW/m2"))
    out = FdsWriter().to_string(p)
    assert "N_O2=0.68" in _line(out, "&MATL") and "GAS_DIFFUSION_DEPTH=" in _line(out, "&MATL") and "UNITS='kW/m2'" in _line(out, "&DEVC")
    back = FdsParser().parse_string(out)
    assert back.materials[0].n_o2 == 0.68 and back.devices[0].units == "kW/m2"


def test_imported_file_does_not_gain_output_intervals():
    out = FdsWriter().to_string(FdsParser().parse_string("&HEAD CHID='t' /\n&DUMP DT_DEVC=10. /\n&TAIL /\n"))
    dump = _line(out, "&DUMP")
    assert "DT_DEVC=10.0" in dump and "DT_SLCF" not in dump and "DT_BNDF" not in dump and "DT_ISOF" not in dump
    # a file that states them keeps them
    out2 = FdsWriter().to_string(FdsParser().parse_string("&HEAD CHID='t' /\n&DUMP DT_SLCF=2. /\n&TAIL /\n"))
    assert "DT_SLCF=2.0" in _line(out2, "&DUMP")


def test_new_project_keeps_its_own_output_defaults():
    assert "DT_SLCF=0.1" in _line(FdsWriter().to_string(FdsProject(chid="t")), "&DUMP")


def test_misc_y_o2_infty_and_solid_phase_only_round_trip():
    text = "&HEAD CHID='t' /" + chr(10) + "&MISC Y_O2_INFTY=1E-5, SOLID_PHASE_ONLY=.TRUE. /" + chr(10) + "&TAIL /" + chr(10)
    out = FdsWriter().to_string(FdsParser().parse_string(text))
    assert "Y_O2_INFTY=" in _line(out, "&MISC") and "SOLID_PHASE_ONLY=.TRUE." in _line(out, "&MISC")
    back = FdsParser().parse_string(out)
    assert back.misc.y_o2_infty == 1e-5 and back.misc.solid_phase_only


def test_solid_grid_settings_and_wall_increment_round_trip():
    nl = chr(10)
    text = (nl.join(["&HEAD CHID='t' /", "&TIME T_END=10, DT=0.5, WALL_INCREMENT=1 /",
                     "&SURF ID='S', THICKNESS(1:2)=0.02,0.013, STRETCH_FACTOR(1:2)=1.2,2.0, CELL_SIZE_FACTOR(1:2)=0.3,1.0,",
                     "  MINIMUM_LAYER_THICKNESS=1E-10, DELTA_TMP_MAX=100., N_LAYER_CELLS_MAX=500, MATL_ID(1,1)='A', MATL_ID(2,1)='B' /",
                     "&TAIL /"]) + nl)
    project = FdsParser().parse_string(text)
    surf = project.surfaces[0]
    assert project.params.wall_increment == 1 and project.params.dt == 0.5
    assert [(l.stretch_factor, l.cell_size_factor) for l in surf.layers] == [(1.2, 0.3), (2.0, 1.0)]
    assert surf.minimum_layer_thickness == 1e-10 and surf.delta_tmp_max == 100.0 and surf.n_layer_cells_max == 500
    assert not surf.fds_extra
    out = FdsWriter().to_string(project)
    assert "WALL_INCREMENT=1" in _line(out, "&TIME")
    surf_line = _line(out, "&SURF")
    assert "STRETCH_FACTOR=1.2,2.0" in surf_line and "CELL_SIZE_FACTOR=0.3,1.0" in surf_line and "N_LAYER_CELLS_MAX=500" in surf_line


def test_layers_without_grid_settings_write_none():
    p = FdsProject(chid="t")
    p.add_entity(Surface(name="S", layers=[Layer(material_id="A", thickness=0.1)]))
    line = _line(FdsWriter().to_string(p), "&SURF")
    assert "STRETCH_FACTOR" not in line and "CELL_SIZE_FACTOR" not in line and "MINIMUM_LAYER_THICKNESS" not in line


def test_device_conversion_addend_round_trips():
    p = FdsProject(chid="t")
    p.add_entity(Device(name="HRR", quantity="HRRPUV", xb=(0, 1, 0, 1, 0, 1), spatial_statistic="VOLUME INTEGRAL",
                        conversion_addend=-100.0, units="kW"))
    out = FdsWriter().to_string(p)
    assert "CONVERSION_ADDEND=-100.0" in _line(out, "&DEVC")
    assert FdsParser().parse_string(out).devices[0].conversion_addend == -100.0


def test_simulation_mode_prop_diameter_and_plane_vent_round_trip():
    nl = chr(10)
    text = nl.join(["&HEAD CHID='t' /", "&MISC SIMULATION_MODE='SVLES' /", "&MESH IJK=10,10,10, XB=-10,10,0,5,0,5 /",
                    "&PROP ID='TC', DIAMETER=0.003 /", "&VENT SURF_ID='OPEN', PBX=-10. /", "&TAIL /"]) + nl
    project = FdsParser().parse_string(text)
    assert project.misc.simulation_mode == "SVLES" and project.props[0].diameter == 0.003
    vent = project.vents[0]
    assert vent.pbx == -10.0 and (vent.x_min, vent.x_max, vent.y_max, vent.z_max) == (-10.0, -10.0, 5.0, 5.0)
    out = FdsWriter().to_string(project)
    assert "SIMULATION_MODE='SVLES'" in _line(out, "&MISC") and "DIAMETER=0.003" in _line(out, "&PROP")
    vent_line = _line(out, "&VENT")
    assert "PBX=-10.0" in vent_line and "XB" not in vent_line


def test_device_quantities_of_the_atf_corridors_case_are_in_the_catalogue():
    from pyfds.domain.quantities import get_quantity
    for name in ("THERMOCOUPLE", "RADIOMETER", "GAUGE HEAT FLUX", "BI-DIRECTIONAL PROBE"):
        q = get_quantity(name)
        assert q.valid_for_devc and not q.valid_for_slcf


def test_surface_mass_fluxes_per_species_round_trip():
    nl = chr(10)
    text = nl.join(["&HEAD CHID='t' /", "&SURF ID='TOP', TMP_FRONT=200., MASS_FLUX(1)=0.01563, SPEC_ID(1)='SULFUR DIOXIDE',",
                    "  MASS_FLUX(2)=18.85, SPEC_ID(2)='AIR' /", "&TAIL /"]) + nl
    surf = FdsParser().parse_string(text).surfaces[0]
    assert surf.mass_fluxes == [0.01563, 18.85] and surf.spec_id_surf == ["SULFUR DIOXIDE", "AIR"] and not surf.fds_extra
    out = FdsWriter().to_string(FdsParser().parse_string(text))
    line = _line(out, "&SURF")
    assert "MASS_FLUX=0.01563,18.85" in line and "SPEC_ID='SULFUR DIOXIDE','AIR'" in line
    again = FdsParser().parse_string(out).surfaces[0]
    assert again.mass_fluxes == [0.01563, 18.85]


def test_single_mass_flux_stays_a_plain_value():
    nl = chr(10)
    surf = FdsParser().parse_string(nl.join(["&HEAD CHID='t' /", "&SURF ID='S', MASS_FLUX=0.02, SPEC_ID='METHANE' /", "&TAIL /"]) + nl).surfaces[0]
    assert surf.mass_flux == 0.02 and surf.mass_fluxes is None


def test_imported_file_keeps_fds_default_device_interval():
    nl = chr(10)
    out = FdsWriter().to_string(FdsParser().parse_string(nl.join(["&HEAD CHID='t' /", "&DUMP SIG_FIGS=4 /", "&TAIL /"]) + nl))
    assert "DT_DEVC" not in _line(out, "&DUMP")
    assert "DT_DEVC=1.0" in _line(FdsWriter().to_string(FdsProject(chid="t")), "&DUMP")      # a new project keeps its own default


def test_material_editor_allows_negative_gas_yield_for_consumed_air():
    """Char oxidation consumes air: NU_SPEC = 12.58, -11.58 is valid (Validation Guide eq. 14.23)."""
    from pyfds.api import FdsApi
    from pyfds.gui.editors.model import EntityEditorModel
    api = FdsApi(); api.new(chid="t")
    m = EntityEditorModel(api, "materials")
    e = m.create("CHAR")
    m.validate(e, {"spec_ids": ["PRODUCTS", "AIR"], "nu_gases": [12.5846, -11.5846]})
    import pytest
    with pytest.raises(ValueError):
        m.validate(e, {"spec_ids": ["A"], "nu_gases": [1.5]})
