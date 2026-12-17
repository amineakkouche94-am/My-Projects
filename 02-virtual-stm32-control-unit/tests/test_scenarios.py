"""Scenario tests on the QEMU image (STM32F405 model): requirement checks from the USART2 stream.

Plant, sensor and faults are simulated (app/vworld.c). The checks verify the firmware's behaviour
against the requirements in docs/requirements.md; they say nothing about a physical heater.
"""
from __future__ import annotations

import pytest

import tcu_log
from conftest import SCENARIOS, requires_qemu, run_host, run_qemu

DURATION_MS = {"nominal": 480000, "disturbance": 500000, "sensor_open": 300000, "sensor_short": 60000,
               "sensor_stuck": 200000, "sensor_stale": 60000, "heater_stuck_on": 400000, "heater_open": 200000,
               "warning_recover": 500000, "protocol": 20000}


def settle_time_s(rows, setpoint, t0_ms, band=0.5):
    """Time after t0 from which the filtered temperature stays within +/- band of the setpoint."""
    outside = [r.t_ms for r in rows if abs(r.temp_filt_c - setpoint) > band]
    return (max(outside) - t0_ms) / 1000.0 if outside else 0.0


# ---------------------------------------------------------------- stream-level requirements
@requires_qemu
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_stream_format_and_timing(qemu_logs, scenario):
    """REQ-TCU-01/02/16: every line is a valid checksummed frame; telemetry every 1000 ms; control-step
    events on the 100 ms grid; receive-side events on the 10 ms tick grid."""
    log = qemu_logs(scenario)
    periodic = sorted({r.t_ms for r in log.telemetry})
    assert periodic == list(range(1000, DURATION_MS[scenario] + 1, 1000))
    assert log.events[0] == tcu_log.Event(0, "BOOT", ("1.0.0", scenario))
    for e in log.events[1:]:
        if e.kind == "CMD" and (e.args[0] == "LINE" or e.args[1] == "BUSY"):
            assert e.t_ms % 10 == 0
        else:
            assert e.t_ms % 100 == 0, e


@requires_qemu
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_duty_limits_by_state(qemu_logs, scenario):
    """REQ-TCU-06: duty in [0, 100] %, 0 outside RUN/WARN, at most 30 % in WARN."""
    for r in qemu_logs(scenario).telemetry:
        assert 0.0 <= r.duty_pct <= 100.0
        if r.state not in ("RUN", "WARN"):
            assert r.duty_pct == 0.0, r
        if r.state == "WARN":
            assert r.duty_pct <= 30.0, r
        assert (r.state == "FAULT") == (r.latched != 0), r
        assert r.active & ~r.latched == 0


@requires_qemu
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_summary_no_overrun_no_drop(scenario):
    """REQ-TCU-01/19: no missed tick, no dropped frame, no UART overrun; stack high-water mark recorded."""
    code, _, err = run_qemu(scenario)
    assert code == 0
    s = tcu_log.parse_summary(err)
    assert s["scenario"] == scenario
    assert s["overruns"] == "0" and s["dropped"] == "0" and s["uart_overruns"] == "0"
    assert int(s["ticks"]) == DURATION_MS[scenario] // 10
    assert int(s["steps"]) == DURATION_MS[scenario] // 100
    assert int(s["stack_used"]) < int(s["stack_size"]) // 2


# ---------------------------------------------------------------- portability
@requires_qemu
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_host_and_qemu_streams_are_byte_identical(scenario):
    """REQ-TCU-18: the same C sources compiled for x86-64 (host HAL) and Cortex-M4F (QEMU HAL) produce
    the same UART bytes for the same scenario (IEEE-754 single precision, no FMA contraction)."""
    q_code, q_out, _ = run_qemu(scenario)
    h_code, h_out, _ = run_host(scenario)
    assert q_code == 0 and h_code == 0
    assert q_out == h_out


# ---------------------------------------------------------------- closed loop (simulated plant)
@requires_qemu
def test_nominal_setpoint_steps(qemu_logs):
    """REQ-TCU-17: step 25 -> 45 degC and 45 -> 55 degC: overshoot <= 0.5 K, within +/-0.5 K in <= 120 s."""
    log = qemu_logs("nominal")
    assert log.state_sequence() == ["INIT", "IDLE", "RUN", "IDLE"]
    assert all(r.latched == 0 for r in log.telemetry)
    for sp, t0, t1 in [(45.0, 1000, 250000), (55.0, 250000, 450000)]:
        rows = log.telemetry_between(t0, t1)
        assert max(r.temp_filt_c for r in rows) - sp <= 0.5
        assert settle_time_s(rows, sp, t0) <= 120.0
        assert abs(rows[-1].temp_filt_c - sp) <= 0.1  # quantisation-limited steady state (1 LSB = 0.08 K)
    assert log.first_event("CMD", "STOP", "OK").t_ms == 450000
    assert log.telemetry[-1].state == "IDLE" and log.telemetry[-1].duty_pct == 0.0


@requires_qemu
def test_disturbance_rejection(qemu_logs):
    """REQ-TCU-17: ambient +10 K at 250 s: deviation <= 2 K, back within +/-0.5 K in <= 200 s."""
    log = qemu_logs("disturbance")
    rows = log.telemetry_between(250000, 500000)
    assert max(abs(r.temp_filt_c - 45.0) for r in rows) <= 2.0
    assert settle_time_s(rows, 45.0, 250000) <= 200.0
    assert all(r.latched == 0 for r in log.telemetry)


# ---------------------------------------------------------------- fault detection
@requires_qemu
def test_sensor_open_detect_reset_restart(qemu_logs):
    """REQ-TCU-08/13: open sensor at 150.0 s -> SENSOR_LOW on the 3rd sample (150.2 s), heater off;
    RESET refused while open, accepted after repair, restart possible; no false RATE fault."""
    log = qemu_logs("sensor_open")
    fault = log.first_event("FAULT")
    assert fault == tcu_log.Event(150200, "FAULT", ("01", "01"))
    assert fault.t_ms - 150000 <= 300
    assert all(r.duty_pct == 0.0 for r in log.telemetry_between(151000, 199000))
    assert log.first_event("CMD", "RESET").args == ("RESET", "REJ_ACTIVE")
    assert log.first_event("CMD", "RESET", "OK").t_ms == 190000
    assert log.state_sequence() == ["INIT", "IDLE", "RUN", "FAULT", "IDLE", "RUN"]
    assert len(log.events_of("FAULT")) == 1


@requires_qemu
def test_sensor_short(qemu_logs):
    """REQ-TCU-08: sensor shorted to Vref at 30.0 s -> SENSOR_HIGH at 30.2 s."""
    log = qemu_logs("sensor_short")
    assert log.events_of("FAULT") == [tcu_log.Event(30200, "FAULT", ("02", "02"))]
    assert all(r.duty_pct == 0.0 for r in log.telemetry_between(31000, 60000))


@requires_qemu
def test_sensor_stale(qemu_logs):
    """REQ-TCU-09: conversions stop at 30.0 s -> STALE when the 6th sample is missing (30.5 s)."""
    log = qemu_logs("sensor_stale")
    assert log.events_of("FAULT") == [tcu_log.Event(30500, "FAULT", ("04", "04"))]


@requires_qemu
def test_sensor_stuck_no_response(qemu_logs):
    """REQ-TCU-12: reading frozen at ambient, output saturated from START (2.0 s): NO_RESPONSE after
    the 600-period window, i.e. at 62.0 s; heater off afterwards."""
    log = qemu_logs("sensor_stuck")
    assert log.events_of("FAULT") == [tcu_log.Event(62000, "FAULT", ("20", "20"))]
    assert all(r.duty_pct == 0.0 for r in log.telemetry_between(63000, 200000))


@requires_qemu
def test_heater_open_no_response(qemu_logs):
    """REQ-TCU-12: element open from 2 s: the reading stays at ambient, NO_RESPONSE at 61.0 s."""
    log = qemu_logs("heater_open")
    assert log.events_of("FAULT") == [tcu_log.Event(61000, "FAULT", ("20", "20"))]


@requires_qemu
def test_heater_stuck_on_overtemp(qemu_logs):
    """REQ-TCU-10/13/14: shorted heater switch: WARNING at 70 degC, OVERTEMP fault at 85 degC, commanded
    duty 0, RESET refused while hot. The plant keeps heating (true maximum above 85 degC): only an
    independent hardware cut-out can remove power in this failure (documented limitation)."""
    log = qemu_logs("heater_stuck_on")
    warn = log.first_event("STATE", "RUN", "WARN")
    fault = log.first_event("FAULT")
    assert warn is not None and fault is not None and warn.t_ms < fault.t_ms
    assert fault.args == ("08", "08")
    before = [r for r in log.telemetry if r.t_ms < fault.t_ms][-1]
    assert before.temp_filt_c < 85.0
    after = [r for r in log.telemetry if r.t_ms > fault.t_ms]
    assert all(r.duty_pct == 0.0 and r.state == "FAULT" for r in after)
    assert max(r.temp_filt_c for r in after) > 85.0
    assert log.first_event("CMD", "RESET").args == ("RESET", "REJ_ACTIVE")
    s = tcu_log.parse_summary(run_qemu("heater_stuck_on")[2])
    assert int(s["temp_max_cC"]) > 8500


@requires_qemu
def test_warning_and_recovery(qemu_logs):
    """REQ-TCU-14: external heat: RUN -> WARN at >= 70 degC, back to RUN below 68 degC, no fault."""
    log = qemu_logs("warning_recover")
    assert log.state_sequence() == ["INIT", "IDLE", "RUN", "WARN", "RUN"]
    assert not log.events_of("FAULT")
    warn_rows = [r for r in log.telemetry if r.state == "WARN"]
    assert warn_rows and all(r.temp_filt_c >= 68.0 for r in warn_rows)
    assert int(tcu_log.parse_summary(run_qemu("warning_recover")[2])["temp_max_cC"]) < 8500


@requires_qemu
def test_command_protocol(qemu_logs):
    """REQ-TCU-07/15: acknowledgements and rejections for every malformed, out-of-range, wrong-state,
    over-long and queued command, in order."""
    log = qemu_logs("protocol")
    got = [(e.t_ms, e.args) for e in log.events_of("CMD")]
    assert got == [
        (1000, ("STATUS", "OK")), (2000, ("LINE", "UNKNOWN")), (3000, ("LINE", "SYNTAX")),
        (4000, ("SP", "REJ_RANGE")), (5000, ("SP", "REJ_RANGE")), (6000, ("LINE", "SYNTAX")),
        (7000, ("RESET", "REJ_STATE")), (8000, ("START", "OK")), (9000, ("START", "REJ_STATE")),
        (10000, ("SP", "OK")), (11000, ("LINE", "LENGTH")), (12000, ("STOP", "OK")), (13000, ("STOP", "OK")),
        (14000, ("SP", "BUSY")), (14000, ("SP", "OK")), (14100, ("SP", "OK")), (14200, ("SP", "OK")),
        (14300, ("SP", "OK")),
    ]
    status_frames = [r for r in log.telemetry if r.t_ms == 1000]
    assert len(status_frames) == 2  # one for STATUS, one periodic
    assert [r.setpoint_c for r in log.telemetry if r.t_ms in (11000, 20000)] == [52.25, 33.0]
