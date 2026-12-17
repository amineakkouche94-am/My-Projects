"""Scenario catalogue with acceptance checks (traceable to docs/requirements.md, SIL-REQ-xx).

Each entry is (Scenario, evaluate). ``evaluate(trace)`` returns a list of Check results. Performance checks
use the TRUE block temperature (the physical quantity the unit is meant to control), sampled at the 10 Hz
control rate. Checks marked kind="characterisation" record a known limitation: they pass when the
documented (unsafe) behaviour is reproduced, so a change in that behaviour is noticed.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from collections.abc import Callable

import numpy as np

from . import metrics as m
from . import tcu_ffi as f
from .harness import Scenario, Trace, actuator, ambient, cmd, sensor, supply
from .io_models import SensorParams


@dataclass(frozen=True)
class Check:
    req: str
    name: str
    value: float | None
    limit: str
    passed: bool
    kind: str = "requirement"

    def as_row(self) -> dict:
        v = "n/a" if self.value is None else (f"{self.value:.3f}" if isinstance(self.value, float) else str(self.value))
        return {"req": self.req, "check": self.name, "value": v, "limit": self.limit,
                "result": "PASS" if self.passed else "FAIL", "kind": self.kind}


def le(req: str, name: str, value: float | None, limit: float, kind: str = "requirement") -> Check:
    return Check(req, name, value, f"<= {limit:g}", value is not None and value <= limit, kind)


def ge(req: str, name: str, value: float | None, limit: float, kind: str = "requirement") -> Check:
    return Check(req, name, value, f">= {limit:g}", value is not None and value >= limit, kind)


def is_true(req: str, name: str, cond: bool, kind: str = "requirement") -> Check:
    return Check(req, name, 1.0 if cond else 0.0, "true", bool(cond), kind)


def window(tr: Trace, t0: float, t1: float) -> np.ndarray:
    t = tr["t_s"]
    return (t >= t0) & (t <= t1)


def cmd_results(tr: Trace) -> list[str]:
    return [text for _, text in tr.events("cmd")]


def no_fault(tr: Trace) -> bool:
    return not tr["faults_latched"].any()


def duty_zero_after(tr: Trace, t_fault: float | None) -> bool:
    if t_fault is None:
        return False
    return bool(np.all(tr["duty_cmd"][tr["t_s"] >= t_fault] == 0.0))


START = (cmd(1.0, "START"),)
NOISE_2MV = SensorParams(noise_rms_v=0.002)

# ---- evaluators ------------------------------------------------------------------------------------


def ev_step(tr: Trace) -> list[Check]:
    t, y, u = tr["t_s"], tr["block_c"], tr["duty_cmd"]
    s = m.step_metrics(t, y, u, 45.0, 1.0, tr.scenario.duration_s)
    return [le("SIL-REQ-01", "overshoot [K]", s.overshoot_k, 0.5),
            le("SIL-REQ-01", "settling +/-0.5 K [s]", s.settling_time_s, 120.0),
            le("SIL-REQ-01", "|steady-state error| [K]", abs(s.steady_error_k), 0.1),
            is_true("SIL-REQ-01", "no fault", no_fault(tr))]


TRACK_STEPS = ((1.0, 45.0), (300.0, 55.0), (550.0, 40.0), (800.0, 60.0))


def ev_tracking(tr: Trace) -> list[Check]:
    t, y = tr["t_s"], tr["block_c"]
    out = []
    bounds = [s_[0] for s_ in TRACK_STEPS[1:]] + [tr.scenario.duration_s]
    prev = 25.0
    worst_rmse, worst_ov = 0.0, 0.0
    for (t0, r), t1 in zip(TRACK_STEPS, bounds, strict=True):
        kind = "heating" if r > prev else "cooling"
        out.append(le("SIL-REQ-02", f"settling {prev:g} -> {r:g} degC ({kind}) [s]", m.settling_time(t, y, r, t0, t1),
                      120.0))
        worst_ov = max(worst_ov, m.overshoot(t, y, r, t0, t1)[0])
        worst_rmse = max(worst_rmse, m.rmse(t, y, r, t0 + 120.0, t1))
        prev = r
    out.append(le("SIL-REQ-02", "worst overshoot over 4 steps [K]", worst_ov, 0.5))
    out.append(le("SIL-REQ-02", "worst RMSE from 120 s after each step [K]", worst_rmse, 0.15))
    return out


def _disturbance(tr: Trace, t_d: float, req: str, peak_lim: float) -> list[Check]:
    t, y = tr["t_s"], tr["block_c"]
    return [le(req, "peak deviation [K]", m.peak_deviation(t, y, 45.0, t_d), peak_lim),
            le(req, "recovery to +/-0.5 K [s]", m.settling_time(t, y, 45.0, t_d), 200.0),
            is_true(req, "no fault", no_fault(tr))]


def ev_dist_ambient(tr: Trace) -> list[Check]:
    return _disturbance(tr, 300.0, "SIL-REQ-03", 2.0)


def ev_dist_supply(tr: Trace) -> list[Check]:
    return _disturbance(tr, 300.0, "SIL-REQ-04", 1.0)


def ev_saturation(tr: Trace) -> list[Check]:
    t, y, u = tr["t_s"], tr["block_c"], tr["duty_cmd"]
    s = m.step_metrics(t, y, u, 60.0, 1.1, tr.scenario.duration_s)
    sat_time = float(np.sum(u >= 0.999) * 0.1)
    return [ge("SIL-REQ-05", "time at 100 % duty [s]", sat_time, 30.0),
            le("SIL-REQ-05", "overshoot after saturation [K]", s.overshoot_k, 0.5),
            le("SIL-REQ-05", "max |integral| (anti-windup bound)", float(np.max(np.abs(tr["integral"]))), 1.0),
            le("SIL-REQ-05", "settling +/-0.5 K [s]", s.settling_time_s, 400.0),
            is_true("SIL-REQ-05", "no fault", no_fault(tr))]


def ev_insufficient_power(tr: Trace) -> list[Check]:
    t_f = tr.first_fault(f.FAULT_NO_RESPONSE)
    return [is_true("SIL-REQ-05", "NO_RESPONSE latched (setpoint unreachable)", t_f is not None),
            is_true("SIL-REQ-05", "duty 0 from the fault on", duty_zero_after(tr, t_f)),
            le("SIL-REQ-05", "max block temperature [degC]", float(tr["block_c"].max()), 85.0)]


def ev_dropout_intermittent(tr: Trace) -> list[Check]:
    y = tr["block_c"]
    w = window(tr, 200.0, 260.0)
    return [is_true("SIL-REQ-06", "no fault with 30 % samples missing", no_fault(tr)),
            le("SIL-REQ-06", "max |error| during dropout [K]", float(np.max(np.abs(y[w] - 45.0))), 0.3),
            ge("SIL-REQ-06", "missing samples", float(np.sum(tr["fresh"][w] == 0)), 150.0)]


def _latency(tr: Trace, bit: int, t_inj: float, lim: float, req: str) -> list[Check]:
    lat = m.detection_latency(tr["t_s"], tr["faults_latched"], bit, t_inj)
    t_f = tr.first_fault(bit)
    return [le(req, f"{f.FAULT_NAMES[bit]} detection latency [s]", lat, lim),
            is_true(req, "duty 0 from the latch step on", duty_zero_after(tr, t_f))]


def ev_dropout_persistent(tr: Trace) -> list[Check]:
    return _latency(tr, f.FAULT_STALE, 200.0, 0.6, "SIL-REQ-07")


def ev_open(tr: Trace) -> list[Check]:
    return _latency(tr, f.FAULT_SENSOR_LOW, 200.0, 0.3, "SIL-REQ-08")


def ev_short(tr: Trace) -> list[Check]:
    return _latency(tr, f.FAULT_SENSOR_HIGH, 200.0, 0.3, "SIL-REQ-08")


def ev_stuck_heating(tr: Trace) -> list[Check]:
    return _latency(tr, f.FAULT_NO_RESPONSE, 2.5, 61.0, "SIL-REQ-09") + [
        le("SIL-REQ-09", "max block temperature [degC]", float(tr["block_c"].max()), 85.0)]


def ev_stuck_regulating(tr: Trace) -> list[Check]:
    t, y = tr["t_s"], tr["block_c"]
    drift = float(np.max(np.abs(y[t >= 300.0] - 45.0)))
    return [is_true("SIL-REQ-10", "frozen reading during regulation NOT detected", no_fault(tr), "characterisation"),
            ge("SIL-REQ-10", "true temperature drift with ambient -10 K [K]", drift, 2.0, "characterisation")]


def ev_heater_stuck_on(tr: Trace) -> list[Check]:
    t, filt = tr["t_s"], tr["filt_c"]
    t_f = tr.first_fault(f.FAULT_OVERTEMP)
    above = np.flatnonzero(filt >= 85.0)
    lag = (t_f - float(t[above[0]])) if (t_f is not None and above.size) else None
    warn = [tx for tx in tr.events("state") if tx[1].endswith(">WARN")]
    return [is_true("SIL-REQ-11", "WARNING entered before the trip", bool(warn) and (t_f is None or warn[0][0] < t_f)),
            le("SIL-REQ-11", "trip delay after filtered T >= 85 degC [s]", lag, 0.1),
            is_true("SIL-REQ-11", "duty command 0 after the trip", duty_zero_after(tr, t_f)),
            ge("SIL-REQ-11", "true block max (hardware cut-out needed) [degC]", float(tr["block_c"].max()), 85.0,
               "characterisation")]


def ev_heater_open(tr: Trace) -> list[Check]:
    return _latency(tr, f.FAULT_NO_RESPONSE, 1.0, 61.0, "SIL-REQ-12")


def ev_spike(tr: Trace) -> list[Check]:
    return _latency(tr, f.FAULT_RATE, 200.0, 0.1, "SIL-REQ-13")


def ev_noise(tr: Trace) -> list[Check]:
    t, y = tr["t_s"], tr["block_c"]
    return [is_true("SIL-REQ-14", "no false fault in 1800 s", no_fault(tr)),
            le("SIL-REQ-14", "RMSE settled window [K]", m.rmse(t, y, 45.0, 200.0, 1800.0), 0.2),
            le("SIL-REQ-14", "duty standard deviation, settled [-]",
               float(np.std(tr["duty_cmd"][window(tr, 200.0, 1800.0)])), 0.02)]


def ev_reset(tr: Trace) -> list[Check]:
    res = cmd_results(tr)
    t, y = tr["t_s"], tr["block_c"]
    return [is_true("SIL-REQ-15", "RESET refused while open (REJ_ACTIVE)", "RESET REJ_ACTIVE" in res),
            is_true("SIL-REQ-15", "RESET accepted after repair", "RESET OK" in res),
            le("SIL-REQ-15", "re-settling after restart [s]", m.settling_time(t, y, 45.0, 231.0), 120.0),
            is_true("SIL-REQ-15", "exactly one fault event", len(tr.events("fault")) == 1)]


def ev_limits(tr: Trace) -> list[Check]:
    res = cmd_results(tr)
    expected = ["SP REJ_RANGE", "SP REJ_RANGE", "SP OK", "SP OK", "RESET REJ_STATE", "START OK", "START REJ_STATE",
                "STOP OK", "STOP OK"]
    return [is_true("SIL-REQ-16", "command results as specified", res == expected),
            is_true("SIL-REQ-16", "setpoint ends at 20.0 degC", abs(float(tr["setpoint_c"][-1]) - 20.0) < 1e-6)]


# ---- catalogue -------------------------------------------------------------------------------------
CATALOGUE: dict[str, tuple[Scenario, Callable[[Trace], list[Check]]]] = {}


def _add(sc: Scenario, ev: Callable[[Trace], list[Check]]) -> None:
    CATALOGUE[sc.name] = (sc, ev)


_add(Scenario("step_response", "START at 1 s, 25 -> 45 degC", 300.0, START, tags=("performance",)), ev_step)
_add(Scenario("reference_tracking", "setpoint profile 45 / 55 / 40 / 60 degC", 1100.0,
              START + tuple(cmd(t0, "SP", r) for t0, r in TRACK_STEPS[1:]), tags=("performance",)), ev_tracking)
_add(Scenario("disturbance_ambient", "ambient 25 -> 35 degC at 300 s", 600.0, START + (ambient(300.0, 35.0),),
              tags=("performance",)), ev_dist_ambient)
_add(Scenario("disturbance_supply", "supply 12 V -> 10.8 V (-19 % power) at 300 s", 600.0,
              START + (supply(300.0, 10.8),), tags=("performance",)), ev_dist_supply)
_add(Scenario("saturation", "supply 9.6 V, setpoint 60 degC: long saturation, then approach", 600.0,
              (supply(0.0, 9.6), cmd(1.0, "SP", 60.0), cmd(1.1, "START")), tags=("performance",)), ev_saturation)
_add(Scenario("insufficient_power", "supply 8.4 V, setpoint 65 degC is unreachable", 900.0,
              (supply(0.0, 8.4), cmd(1.0, "SP", 65.0), cmd(1.1, "START")), tags=("fault",)), ev_insufficient_power)
_add(Scenario("sensor_dropout_intermittent", "3 of every 10 conversions missing, 200-260 s", 400.0,
              START + (sensor(200.0, "intermittent", dropped=3, period=10), sensor(260.0, "normal")),
              tags=("fault",)), ev_dropout_intermittent)
_add(Scenario("sensor_dropout_persistent", "conversions stop at 200 s", 220.0,
              START + (sensor(200.0, "dropout"),), tags=("fault",)), ev_dropout_persistent)
_add(Scenario("sensor_open", "sensor wire open at 200 s", 220.0, START + (sensor(200.0, "open"),),
              tags=("fault",)), ev_open)
_add(Scenario("sensor_short", "sensor shorted to Vref at 200 s", 220.0, START + (sensor(200.0, "short"),),
              tags=("fault",)), ev_short)
_add(Scenario("sensor_stuck_heating", "reading frozen at 2.5 s while heating to 60 degC", 200.0,
              (cmd(1.0, "SP", 60.0), cmd(2.0, "START"), sensor(2.5, "stuck")), tags=("fault",)), ev_stuck_heating)
_add(Scenario("sensor_stuck_regulating", "reading frozen at 300 s at setpoint, ambient -10 K at 400 s", 900.0,
              START + (sensor(300.0, "stuck"), ambient(400.0, 15.0)), tags=("fault", "limitation")),
     ev_stuck_regulating)
_add(Scenario("heater_stuck_on", "heater switch shorted at 200 s", 600.0, START + (actuator(200.0, "stuck_on"),),
              tags=("fault",)), ev_heater_stuck_on)
_add(Scenario("heater_open", "heater element open from the start", 100.0, START + (actuator(0.0, "open"),),
              tags=("fault",)), ev_heater_open)
_add(Scenario("sensor_spike", "one sample +0.1 V (+10 K) at 200 s", 220.0, START + (sensor(200.0, "spike", volts=0.1),),
              tags=("fault",)), ev_spike)
_add(Scenario("noise_2mV", "2 mV RMS sensor noise (0.2 K), 30 min", 1800.0, START, sensor=NOISE_2MV,
              tags=("robustness",)), ev_noise)
_add(Scenario("reset_recovery", "open at 200 s, RESET refused, repair, RESET, restart", 450.0,
              START + (sensor(200.0, "open"), cmd(210.0, "RESET"), sensor(220.0, "normal"), cmd(230.0, "RESET"),
                       cmd(231.0, "START")), tags=("fault",)), ev_reset)
_add(Scenario("range_limits", "setpoint limits and commands in the wrong state", 20.0,
              (cmd(1.0, "SP", 65.01), cmd(2.0, "SP", 19.99), cmd(3.0, "SP", 65.0), cmd(4.0, "SP", 20.0),
               cmd(5.0, "RESET"), cmd(6.0, "START"), cmd(7.0, "START"), cmd(8.0, "STOP"), cmd(9.0, "STOP")),
              tags=("protocol",)), ev_limits)


# Requirement checks that are NOT met by tcu_core 1.0.0, with the finding that explains them
# (docs/findings.md). Tests assert that exactly these checks fail, so a change is noticed either way.
KNOWN_DEVIATIONS: dict[tuple[str, str], str] = {
    ("reference_tracking", "settling 55 -> 40 degC (cooling) [s]"): "F-1",
    ("reference_tracking", "settling 40 -> 60 degC (heating) [s]"): "F-1",
    ("reference_tracking", "worst RMSE from 120 s after each step [K]"): "F-1",
    ("reset_recovery", "re-settling after restart [s]"): "F-2",
}


def variant(name: str, **changes) -> tuple[Scenario, Callable[[Trace], list[Check]]]:
    sc, ev = CATALOGUE[name]
    return replace(sc, **changes), ev
