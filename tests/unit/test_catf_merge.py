"""&CATF OTHER_FILES='a','b' / is merged into one flat model by FdsParser.parse (the FDS validation suite uses it everywhere)."""
from pyfds.io.fds_parser import FdsParser


def _write(tmp_path):
    (tmp_path / "mats.txt").write_text("&MATL ID='WOOD', DENSITY=400., CONDUCTIVITY=0.1, SPECIFIC_HEAT=1.5 /\n")
    (tmp_path / "devs.txt").write_text("&DEVC ID='T1', QUANTITY='TEMPERATURE', XYZ=0.5,0.5,0.5 /\n&CATF OTHER_FILES='mats.txt' /\n")
    main = tmp_path / "case.fds"
    main.write_text("&HEAD CHID='c' /\n&MESH IJK=4,4,4, XB=0,1,0,1,0,1 /\n&TIME T_END=1 /\n"
                    "&CATF OTHER_FILES='devs.txt' /\n&TAIL /\n")
    return main


def test_catf_files_are_merged_recursively(tmp_path):
    parser = FdsParser()
    project = parser.parse(str(_write(tmp_path)))
    assert [m.id for m in project.materials] == ["WOOD"]
    assert [d.id for d in project.devices] == ["T1"]
    assert not project.raw_records and not parser.warnings


def test_catf_missing_file_warns_and_keeps_record(tmp_path):
    main = tmp_path / "case.fds"
    main.write_text("&HEAD CHID='c' /\n&CATF OTHER_FILES='nope.txt' /\n&TAIL /\n")
    parser = FdsParser()
    project = parser.parse(str(main))
    assert any("nope.txt" in w for w in parser.warnings)
    assert any("CATF" in r for r in project.raw_records)


def test_round_trip_mb_vent_and_ramp_materials(tmp_path):
    """Found by the Aalto Woods validation case: MB vents got a fake XB, ramp materials also got constants."""
    from pyfds.io.fds_writer import FdsWriter
    text = ("&HEAD CHID='c' /\n&MESH IJK=4,4,4, XB=0,1,0,2,0,3 /\n&VENT MB='ZMAX', SURF_ID='OPEN' /\n"
            "&MATL ID='W', DENSITY=400., CONDUCTIVITY_RAMP='k', SPECIFIC_HEAT_RAMP='cp' /\n"
            "&RAMP ID='k', T=20, F=0.1 /\n&RAMP ID='k', T=300, F=0.2 /\n"
            "&RAMP ID='cp', T=20, F=1 /\n&RAMP ID='cp', T=300, F=2 /\n&TAIL /\n")
    project = FdsParser().parse_string(text)
    vent = project.vents[0]
    assert vent.mb == "ZMAX" and (vent.z_min, vent.z_max) == (3.0, 3.0)
    out = FdsWriter().to_string(project)
    vent_line = [ln for ln in out.splitlines() if ln.startswith("&VENT")][0]
    assert "MB='ZMAX'" in vent_line and "XB" not in vent_line
    matl_line = [ln for ln in out.splitlines() if ln.startswith("&MATL")][0]
    assert "CONDUCTIVITY=" not in matl_line and "SPECIFIC_HEAT=" not in matl_line
    assert "CONDUCTIVITY_RAMP='k'" in matl_line
