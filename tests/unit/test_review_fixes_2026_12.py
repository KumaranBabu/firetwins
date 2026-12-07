"""Regression tests for the defects found in the December 2026 code review (finding IDs in the test names)."""
from __future__ import annotations

import math
import zipfile

import numpy as np
import pytest

from pyfds.domain.model import FdsProject, Mesh, Ramp, Surface


# ---- writer / model / io ------------------------------------------------------------------------------------

def test_h1_quotes_are_doubled():
    from pyfds.io.fds_writer_common import _fmt
    assert _fmt("it's") == "'it''s'"
    assert _fmt(["a", "b c"]) == "'a','b c'"
    assert _fmt(".TRUE.") == ".TRUE." and _fmt(".5x") == "'.5x'"
    assert _fmt("'already quoted'") == "'already quoted'"


def test_h2_layer_is_the_domain_class():
    import pyfds
    from pyfds.domain.model import Layer
    assert pyfds.Layer is Layer


def test_h3_fds_version_round_trips():
    from pyfds.io.serializer import Serializer
    p = FdsProject()
    p.fds_version = "6.7"
    ser = Serializer()
    assert ser.load_string(ser.save_string(p)).fds_version == "6.7"
    assert ser.load_string(ser.save_string(FdsProject())).fds_version == "latest"


def test_m5_mesh_rejects_inverted_y_and_z():
    with pytest.raises(ValueError):
        Mesh(y_min=2.0, y_max=1.0)
    with pytest.raises(ValueError):
        Mesh(z_min=2.0, z_max=1.0)


def test_m6_ramp_add_point_keeps_times_increasing():
    r = Ramp(name="R", times=[0.0, 10.0], values=[0.0, 1.0])
    with pytest.raises(ValueError):
        r.add_point(5.0, 0.5)
    r.add_point(20.0, 0.0)
    assert r.times == [0.0, 10.0, 20.0]


def test_h7_set_property_rejects_bad_values_and_coerces_good_ones():
    from pyfds.api.facade import FdsApi
    api = FdsApi()
    params = api.project.params
    before = params.t_end
    with pytest.raises(ValueError):
        api.set_property(params, "t_end", "abc")
    assert params.t_end == before
    api.set_property(params, "t_end", "12")
    assert params.t_end == 12.0


def test_x9_save_is_atomic(tmp_path, monkeypatch):
    from pyfds.io import atomic
    from pyfds.io.serializer import Serializer
    target = tmp_path / "case.pyfds"
    Serializer().save(FdsProject(), str(target))
    good = target.read_bytes()

    def boom(*_a, **_k):
        raise OSError("disk full")
    monkeypatch.setattr(atomic.os, "replace", boom)
    with pytest.raises(Exception):
        atomic.write_project_zip(target, b"{}")
    assert target.read_bytes() == good                                  # the old file is untouched
    assert [p.name for p in tmp_path.iterdir()] == ["case.pyfds"]      # and no temp file is left behind
    assert zipfile.is_zipfile(target)


# ---- results / comparator -----------------------------------------------------------------------------------

def test_h8_ragged_csv_row_is_padded(tmp_path):
    from pyfds.results.reader_devc import DeviceReader
    f = tmp_path / "c_devc.csv"
    f.write_text("s,C,C\nTime,TC1,TC2\n0,1,2\n1,3\n2,5,6\n", encoding="utf-8")
    res = DeviceReader.read(str(f))
    lengths = {k: len(v.data) for k, v in res.items()}
    assert len(set(lengths.values())) == 1, lengths


def test_m23_nan_does_not_poison_the_comparison():
    from pyfds.results.comparator import SimulationComparator
    base = type("R", (), {"data": np.array([1.0, np.nan, 3.0]), "units": "K"})()
    var = type("R", (), {"data": np.array([1.0, 2.0, 3.0]), "units": "K"})()
    out = SimulationComparator._compare_channel("TC", base, var, 5.0)
    assert out.status == "ok" and math.isfinite(out.baseline_peak)


# ---- tenability ---------------------------------------------------------------------------------------------

def test_h4_negative_co_does_not_give_a_complex_number():
    from pyfds.tenability.fed import fed_co_step
    assert fed_co_step(-1.0, 1.0) == 0.0


def test_x6_x11_x12_fed_inputs():
    from pyfds.tenability.fed import calculate_fed, fed_hcn_step
    t = np.array([0.0, 60.0, 120.0])
    res = calculate_fed(t, np.array([0.0, 1000.0, 1000.0]), o2_pct=np.array([20.9] * 3))
    assert res.max_fed > 0
    assert math.isfinite(fed_hcn_step(40000.0, 1.0))
    assert calculate_fed([], []).max_fed == 0.0
    with pytest.raises(ValueError):
        calculate_fed(t, np.array([0.0, 1.0]))


def test_x1_visibility_uses_the_fds_soot_extinction():
    from pyfds.tenability.visibility import visibility_from_fds_soot
    r = visibility_from_fds_soot(1e-4)                    # 0.1 g/m3 of soot
    assert r.K_ext == pytest.approx(0.87)
    assert 9.0 < r.S_luminous < 9.5


def test_x3_layer_height_without_smoke_and_with_a_full_column():
    from pyfds.tenability.layer_height import n_percent_interface
    h = [0.5, 1.0, 1.5, 2.0, 2.5]
    none = n_percent_interface(h, [293.15] * 5, 293.15)
    assert none.z_interface == 2.5 and none.layer_depth == 0.0
    full = n_percent_interface(h, [600.0] * 5, 293.15)
    assert full.z_interface == 0.5


# ---- engineering --------------------------------------------------------------------------------------------

def test_x5_hrr_curve_has_exact_corners_and_does_not_jump_back():
    from pyfds.engineering.fire_growth import GrowthRate, generate_hrr_curve, time_to_hrr
    curve = generate_hrr_curve(GrowthRate.FAST, 200.0, 125.0, t_decay_start=80.0, dt=10.0)
    times = [t for t, _ in curve]
    assert round(time_to_hrr(200.0, GrowthRate.FAST), 2) in times        # the peak is a point of its own
    assert curve[-1] == (125.0, 0.0)                                        # no jump back to q_max after the decay
    assert all(curve[i][0] < curve[i + 1][0] for i in range(len(curve) - 1))


def test_x7_sprinkler_conduction_term_only_delays():
    from pyfds.engineering.plumes import sprinkler_rti
    gas, u = [600.0] * 80, [2.0] * 80
    t0 = sprinkler_rti(293.0, gas, u, 1.0, 50.0, c_factor=0.0).t_activation
    t1 = sprinkler_rti(293.0, gas, u, 1.0, 50.0, c_factor=1.0).t_activation
    assert t0 is not None and t1 is not None and t1 >= t0
    with pytest.raises(ValueError):
        sprinkler_rti(293.0, gas, u, 0.0, 50.0)


def test_x8_filling_time_includes_air_density():
    from pyfds.engineering.tunnel import RHO, smoke_filling_time
    q_c = 1000.0 * 0.7
    expected = RHO * 200.0 / (0.071 * q_c ** (1 / 3)) * 1.5 * (2.0 ** (-2 / 3) - 5.0 ** (-2 / 3))
    assert smoke_filling_time(1000.0, 1000.0, 200.0, 5.0, 2.0) == pytest.approx(expected)


def test_x2_spill_plume_uses_w_squared_and_opening_height():
    from pyfds.engineering.tunnel import bré_spill_plume
    q_c = 1000.0 * 0.7
    assert bré_spill_plume(1000.0, 4.0, 3.0, H=2.0).M_dot == pytest.approx(0.36 * (q_c * 16.0) ** (1 / 3) * 3.5)


def test_x10_critical_velocity_with_no_fire():
    from pyfds.engineering.tunnel import critical_velocity
    assert critical_velocity(0.0, 5.0, 50.0).v_c == 0.0
    with pytest.raises(ValueError):
        critical_velocity(1000.0, 0.0, 50.0)


# ---- execution / batch / hpc / plugins ---------------------------------------------------------------------

def test_h5_watchdog_kills_a_silent_run():
    import time
    from pyfds.execution.runner import SimulationRunner

    class Proc:
        def poll(self):
            return None
    r = SimulationRunner(fds_binary="fds")
    killed = []
    r.kill = lambda: killed.append(True)                   # type: ignore[method-assign]
    r._watch_deadline(Proc(), time.monotonic() - 1.0)      # the deadline has already passed and nothing prints
    assert killed and r.timed_out


def test_m26_second_run_while_running_is_refused():
    from pyfds.execution.runner import SimulationRunner
    r = SimulationRunner(fds_binary="fds")

    class Alive:
        def poll(self):
            return None
    r._process = Alive()                                   # type: ignore[assignment]
    with pytest.raises(RuntimeError):
        r.run("x.fds")


def test_h6_create_study_uses_the_project_not_the_solver_binary():
    from pyfds.api.facade import FdsApi
    from pyfds.api.run import BatchManager
    study = BatchManager(FdsApi()).create_study("s1")
    assert study.base_fds_file.endswith("base_case.fds")


def test_m24_indexed_override_path():
    from pyfds.execution.batch import BatchExecutor
    p = FdsProject()
    p.add_entity(Surface(name="S1"))
    ex = BatchExecutor.__new__(BatchExecutor)
    ex._set_nested(p, "surfaces[0].heat_release_rate", 500.0)
    ex._set_nested(p, "params.t_end", 9.0)
    assert p.surfaces[0].heat_release_rate == 500.0 and p.params.t_end == 9.0


def test_m21_cluster_scripts_quote_shell_words_and_reject_commands():
    from pyfds.execution.hpc_scripts import SlurmJobScript
    gen = SlurmJobScript()
    text = gen.generate("/tmp/my case/a.fds", "/tmp/out dir", modules=["gcc; rm -rf /"])
    assert "module load 'gcc; rm -rf /'" in text and "out dir'" in text
    with pytest.raises(ValueError):
        gen.generate("/tmp/a.fds", "/tmp/o", extra_directives=["rm -rf /"])


def test_c2_a_file_that_is_not_a_plugin_is_never_executed(tmp_path):
    from pyfds.plugins.loader import PluginLoader, get_registry
    marker = tmp_path / "ran.txt"
    (tmp_path / "plain.py").write_text(f"open({str(marker)!r}, 'w').write('x')\n", encoding="utf-8")
    (tmp_path / "real.py").write_text("PYFDS_PLUGIN = True\ndef register(registry):\n    pass\n", encoding="utf-8")
    loaded = PluginLoader(get_registry()).load_directory(str(tmp_path))
    assert not marker.exists()
    assert loaded == 1



def test_c2_addons_folder_needs_approval_and_a_change_revokes_it(tmp_path, monkeypatch):
    from pyfds.plugins import trust
    from pyfds.plugins.loader import PluginLoader, PluginRegistry
    monkeypatch.setenv("PYFDS_USER_DIR", str(tmp_path / "user"))
    folder = tmp_path / "addons"
    folder.mkdir()
    f = folder / "hello.py"
    src = "PYFDS_PLUGIN = True\ndef register(registry):\n    pass\n"
    f.write_text(src, encoding="utf-8")

    def load():
        return PluginLoader(PluginRegistry()).load_directory(
            str(folder), approve=lambda p: trust.is_trusted(trust.entry_of(p)))
    assert load() == 0                                                  # not approved: not executed
    assert trust.untrusted_entries(folder) == [f]
    trust.trust(f)
    assert load() == 1
    f.write_text(src + "# changed\n", encoding="utf-8")
    assert load() == 0                                                  # changed content needs a new approval


def test_m1_m3_m7_geom_isof_gvec_round_trip():
    from pyfds.io.fds_parser import FdsParser
    from pyfds.io.fds_writer import FdsWriter
    src = ("&HEAD CHID='t'/\n&MISC GVEC=1,2/\n&ISOF QUANTITY='TEMPERATURE', VALUE(1)=250., VALUE(2)=400./\n"
           "&GEOM ID='G', BINARY_FILE='a.bingeom', READ_BINARY=.TRUE./\n&TAIL/\n")
    parser = FdsParser()
    p = parser.parse_string(src)
    assert p.isofs[0].value == 250.0 and p.isofs[0].value2 == 400.0
    assert any("GVEC" in w for w in parser.warnings)
    out = FdsWriter().to_string(p)
    assert "VALUE(1)=250" in out and "VALUE(2)=400" in out and out.count("VALUE(1)") == 1
    assert "READ_BINARY=.TRUE." in out and "GVEC=1,2" in out


def test_m4_fan_pump_curve_is_written_as_a_ramp_and_read_back():
    from pyfds.domain.model import Fan
    from pyfds.io.fds_parser import FdsParser
    from pyfds.io.fds_writer import FdsWriter
    from pyfds.api import FdsApi
    api = FdsApi()
    api.project.fans.append(Fan(name="F1", duct_id="D1", volume_flow=[0.0, 5.0, 10.0], pressure=[500.0, 300.0, 0.0]))
    text = FdsWriter().to_string(api.project)
    assert "RAMP_ID='F1_CURVE'" in text and "VOLUME_FLOW(" not in text and "PRESSURE(" not in text
    assert text.count("ID='F1_CURVE'") == 4              # the fan line and three ramp rows
    back = FdsParser().parse_string(text)
    ramp = next(r for r in back.ramps if r.name == "F1_CURVE")
    assert list(ramp.times) == [0.0, 5.0, 10.0] and list(ramp.values) == [500.0, 300.0, 0.0]
