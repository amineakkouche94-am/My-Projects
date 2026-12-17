"""Harness semantics: schedule, command handling, determinism and the exact replay of two P2 runs."""
import csv
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from sil import harness as h
from sil import tcu_ffi as ffi
from sil.io_models import SensorParams

DATA = Path(__file__).resolve().parent / "data"
BASE = h.Scenario("t", "test", 60.0, (h.cmd(1.0, "START"),))


def test_control_rate_and_time_base():
    tr = h.run(BASE)
    t = tr["t_s"]
    assert t[0] == pytest.approx(0.1) and t[-1] == pytest.approx(60.0)
    assert np.allclose(np.diff(t), 0.1)


def test_command_executes_at_first_control_step_at_or_after_its_time():
    tr = h.run(replace(BASE, events=(h.cmd(1.05, "START"),)))
    assert tr.events("cmd")[0] == (pytest.approx(1.1), "START OK")


def test_one_command_per_step_fifo():
    ev = (h.cmd(1.0, "SP", 50.0), h.cmd(1.0, "START"), h.cmd(1.0, "SP", 52.0))
    tr = h.run(replace(BASE, events=ev))
    assert tr.events("cmd") == [(pytest.approx(1.0), "SP OK"), (pytest.approx(1.1), "START OK"),
                                (pytest.approx(1.2), "SP OK")]
    assert tr["setpoint_c"][-1] == pytest.approx(52.0)


def test_duty_is_zero_order_hold_into_the_plant():
    tr = h.run(BASE)
    # the power recorded at step k is the one applied over (t_k, t_k+1]; at full duty the heater node
    # must heat between consecutive steps only after the first non-zero command
    k = int(np.flatnonzero(tr["duty_cmd"] > 0)[0])
    assert tr["power_w"][k] == pytest.approx(30.0 * tr["duty_eff"][k])
    assert tr["heater_c"][k] == pytest.approx(25.0, abs=1e-9)          # not yet heated at the command step
    assert tr["heater_c"][k + 1] > 25.0


def test_environment_event_takes_effect_at_its_time():
    tr = h.run(replace(BASE, events=BASE.events + (h.ambient(30.0, 35.0),)))
    t = tr["t_s"]
    assert np.all(tr["ambient_c"][t < 30.0] == 25.0) and np.all(tr["ambient_c"][t >= 30.0] == 35.0)
    assert ("inject" in {k for _, k, _ in tr.log})


def test_adc_resolution_rescales_the_core_window():
    cfg = h.make_config(replace(BASE, sensor=SensorParams(adc_bits=10)))
    assert cfg.adc_full_scale == 1023 and cfg.raw_min == 25 and cfg.raw_max == 575
    assert ffi.validate(cfg) == 0


def test_same_seed_same_trace_different_seed_different_noise():
    noisy = replace(BASE, sensor=SensorParams(noise_rms_v=0.003))
    a, b = h.run(noisy), h.run(noisy)
    c = h.run(replace(noisy, seed=2))
    assert a.digest() == b.digest()
    assert a.digest() != c.digest()
    assert not np.array_equal(a["raw"], c["raw"])


def test_trace_csv_round_trip(tmp_path):
    tr = h.run(replace(BASE, duration_s=5.0))
    p = tmp_path / "t.csv"
    tr.to_csv(p)
    rows = list(csv.DictReader(open(p)))
    assert len(rows) == 50 and set(rows[0]) == set(h.TRACE_FIELDS)
    assert float(rows[-1]["t_s"]) == pytest.approx(5.0)


def _p2_truth(name):
    return list(csv.DictReader(open(DATA / f"p2_host_{name}.truth.csv")))


@pytest.mark.parametrize("name,cmds,duration,amb", [
    ("nominal", [(1000, "START", 0.0), (250000, "SP", 55.0), (450000, "STOP", 0.0)], 480000, ()),
    ("disturbance", [(1000, "START", 0.0)], 500000, ((250000, 35.0),)),
])
def test_replays_p2_host_run_exactly(name, cmds, duration, amb):
    """Same core, P2's float32 single-node plant and schedule: every logged value identical at the printed
    precision (4 decimals for temperature, 3 for duty)."""
    rows = h.run_p2_compat(cmds, duration, amb)
    ref = _p2_truth(name)
    assert len(rows) == len(ref)
    mismatches = [(t, r["temp_true_c"], f"{temp:.4f}") for r, (t, temp, d) in zip(ref, rows, strict=True)
                  if int(r["t_ms"]) != t or f"{temp:.4f}" != r["temp_true_c"] or f"{d:.3f}" != r["duty_register"]]
    assert mismatches == []
