"""Closed-loop software-in-the-loop runner: vendored C controller + Python plant, sensor and actuator.

Timing (all times are integer milliseconds, so event instants are exact):
  * the plant is advanced in sub-steps of ``plant_dt_ms`` with the heater power held since the last control step;
  * environment events (ambient, supply, sensor and actuator faults) take effect at the first sub-step boundary
    at or after their time;
  * every ``control period`` (100 ms) the sensor is sampled, at most one queued operator command is attached,
    ``tcu_step`` is called, and the new duty is applied to the actuator for the next period (zero-order hold,
    no extra computation delay).
This matches the P2 firmware schedule, where the control task samples right after the tick and writes CCR1.
"""
from __future__ import annotations

import hashlib
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from . import tcu_ffi as ffi
from .io_models import Actuator, ActuatorParams, Sensor, SensorParams
from .plant import P2CompatPlant, ThermalParams, ThermalPlant

TRACE_FIELDS = ("t_s", "heater_c", "block_c", "sensor_c", "raw", "fresh", "meas_c", "filt_c", "setpoint_c",
                "duty_cmd", "duty_eff", "power_w", "state", "faults_latched", "faults_active", "ambient_c",
                "supply_v", "integral")


@dataclass(frozen=True)
class Event:
    t_ms: int
    kind: str            # cmd | ambient | supply | sensor | actuator
    arg: object = None
    value: float = 0.0
    extra: tuple = ()


def cmd(t_s: float, name: str, value: float = 0.0) -> Event:
    return Event(int(round(t_s * 1000)), "cmd", name, value)


def ambient(t_s: float, celsius: float) -> Event:
    return Event(int(round(t_s * 1000)), "ambient", None, celsius)


def supply(t_s: float, volts: float) -> Event:
    return Event(int(round(t_s * 1000)), "supply", None, volts)


def sensor(t_s: float, mode: str, **kw: float) -> Event:
    return Event(int(round(t_s * 1000)), "sensor", mode, 0.0, tuple(sorted(kw.items())))


def actuator(t_s: float, mode: str, duty: float = 0.0) -> Event:
    return Event(int(round(t_s * 1000)), "actuator", mode, duty)


@dataclass(frozen=True)
class Scenario:
    name: str
    summary: str
    duration_s: float
    events: tuple[Event, ...]
    thermal: ThermalParams = ThermalParams()
    sensor: SensorParams = SensorParams()
    actuator: ActuatorParams = ActuatorParams()
    ambient_c: float = 25.0
    seed: int = 1
    plant_dt_ms: int = 10
    solver: str = "exact"
    core_overrides: tuple[tuple[str, float], ...] = ()
    tags: tuple[str, ...] = ()


@dataclass
class Trace:
    scenario: Scenario
    data: dict[str, np.ndarray]
    log: list[tuple[float, str, str]] = field(default_factory=list)   # (t_s, kind, text)

    def __getitem__(self, key: str) -> np.ndarray:
        return self.data[key]

    def first_fault(self, bit: int | None = None) -> float | None:
        latched = self.data["faults_latched"]
        mask = latched & bit if bit is not None else latched
        idx = np.flatnonzero(mask)
        return float(self.data["t_s"][idx[0]]) if idx.size else None

    def events(self, kind: str) -> list[tuple[float, str]]:
        return [(t, text) for t, k, text in self.log if k == kind]

    def digest(self) -> str:
        h = hashlib.sha256()
        for name in TRACE_FIELDS:
            h.update(np.ascontiguousarray(self.data[name]).tobytes())
        h.update(repr(self.log).encode())
        return h.hexdigest()

    def to_csv(self, path) -> None:
        cols = [self.data[k] for k in TRACE_FIELDS]
        with open(path, "w", encoding="utf-8") as f:
            f.write(",".join(TRACE_FIELDS) + "\n")
            for row in zip(*cols, strict=True):
                f.write(",".join(_fmt(v) for v in row) + "\n")


def _fmt(v) -> str:
    if isinstance(v, (float, np.floating)):
        return f"{float(v):.5f}"
    return str(int(v))


def make_config(sc: Scenario) -> ffi.TcuConfig:
    """Default controller configuration, adapted to the scenario's ADC resolution, plus explicit overrides."""
    cfg = ffi.default_config()
    s = sc.sensor
    if s.full_scale != cfg.adc_full_scale:
        ratio = s.full_scale / cfg.adc_full_scale
        cfg.raw_min = int(round(cfg.raw_min * ratio))
        cfg.raw_max = int(round(cfg.raw_max * ratio))
        cfg.adc_full_scale = s.full_scale
    for name, value in sc.core_overrides:
        setattr(cfg, name, value)
    return cfg


def run(sc: Scenario) -> Trace:
    core = ffi.Core(make_config(sc))
    period_ms = int(round(core.cfg.control_period_s * 1000))
    if period_ms % sc.plant_dt_ms:
        raise ValueError("control period must be a multiple of the plant step")
    rng = np.random.Generator(np.random.PCG64(sc.seed))
    plant = ThermalPlant(sc.thermal, sc.solver)
    sens = Sensor(sc.sensor, rng)
    act = Actuator(sc.actuator, sc.thermal.p_nominal_w, sc.thermal.v_nominal)
    amb = sc.ambient_c
    env = sorted((e for e in sc.events if e.kind != "cmd"), key=lambda e: e.t_ms)
    cmds = sorted((e for e in sc.events if e.kind == "cmd"), key=lambda e: e.t_ms)
    queue: deque[Event] = deque()
    n_steps = int(round(sc.duration_s * 1000)) // period_ms
    rec = {k: np.zeros(n_steps) for k in TRACE_FIELDS}
    log: list[tuple[float, str, str]] = []
    duty_eff, power, last_cmd = 0.0, 0.0, 0.0
    t_ms, ie, ic = 0, 0, 0
    dt_s = sc.plant_dt_ms / 1000.0
    for k in range(n_steps):
        # ---- plant over one control period, power held (ZOH)
        for _ in range(period_ms // sc.plant_dt_ms):
            plant.step(dt_s, power, amb)
            t_ms += sc.plant_dt_ms
            while ie < len(env) and env[ie].t_ms <= t_ms:
                e = env[ie]
                ie += 1
                if e.kind == "ambient":
                    amb = e.value
                elif e.kind == "supply":
                    act.supply_v = e.value
                elif e.kind == "sensor":
                    sens.set_mode(str(e.arg), plant.sensor_c, **dict(e.extra))
                elif e.kind == "actuator":
                    act.set_mode(str(e.arg), e.value)
                log.append((t_ms / 1000.0, "inject", f"{e.kind}:{e.arg if e.arg is not None else e.value}"))
                if e.kind in ("supply", "actuator"):      # power changes at once, duty command unchanged
                    duty_eff, power = act.apply(last_cmd)
        # ---- control step
        while ic < len(cmds) and cmds[ic].t_ms <= t_ms:
            queue.append(cmds[ic])
            ic += 1
        raw, fresh = sens.sample(plant.sensor_c)
        c_type, c_val, c_name = ffi.CMD_NONE, 0.0, ""
        if queue:
            c = queue.popleft()
            c_name = str(c.arg)
            c_type, c_val = ffi.CMD_NAMES[c_name], c.value
        out = core.step(raw, fresh, c_type, c_val)
        last_cmd = out.duty
        duty_eff, power = act.apply(out.duty)
        t_s = t_ms / 1000.0
        if out.events & ffi.EVT_COMMAND:
            log.append((t_s, "cmd", f"{c_name} {ffi.RESULT_NAMES[out.cmd_result]}"))
        if out.events & ffi.EVT_FAULT_LATCHED:
            log.append((t_s, "fault", ",".join(ffi.fault_names(out.faults_new))))
        if out.events & ffi.EVT_STATE_CHANGED:
            log.append((t_s, "state", f"{ffi.STATE_NAMES[out.prev_state]}>{ffi.STATE_NAMES[out.state]}"))
        row = (t_s, plant.heater_c, plant.block_c, plant.sensor_c, raw, fresh, out.temp_raw_c, out.temp_filt_c,
               out.setpoint_c, out.duty, duty_eff, power, out.state, out.faults_latched, out.faults_active, amb,
               act.supply_v, core.integral)
        for name, v in zip(TRACE_FIELDS, row, strict=True):
            rec[name][k] = v
    for name in ("raw", "fresh", "state", "faults_latched", "faults_active"):
        rec[name] = rec[name].astype(np.int64)
    return Trace(sc, rec, log)


# ---- P2 cross-check ------------------------------------------------------------------------------
def run_p2_compat(commands: list[tuple[int, str, float]], duration_ms: int,
                  ambient_steps: tuple[tuple[int, float], ...] = ()) -> list[tuple[int, float, float]]:
    """Replay the P2 host schedule (10 ms ticks, float32 single-node plant, CCR quantisation) with the same core.

    Returns (t_ms, plant temperature, duty applied over the last tick) at every control tick, the same
    quantities as P2's --truth log."""
    core = ffi.Core()
    plant = P2CompatPlant()
    ccr = 0
    pending = deque(sorted(commands))
    queue: deque[tuple[int, str, float]] = deque()
    rows = []
    amb = np.float32(25.0)
    for tick in range(1, duration_ms // 10 + 1):
        applied = ccr
        plant.step_10ms(np.float32(ccr) / np.float32(1000), amb)
        t_ms = tick * 10
        for t_amb, value in ambient_steps:      # P2 applies scripted events after the advance
            if t_amb == t_ms:
                amb = np.float32(value)
        while pending and pending[0][0] <= t_ms:
            queue.append(pending.popleft())
        if tick % 10 == 0:
            c_type, c_val = ffi.CMD_NONE, 0.0
            if queue:
                _, name, c_val = queue.popleft()
                c_type = ffi.CMD_NAMES[name]
            out = core.step(P2CompatPlant.celsius_to_raw(plant.temp), True, c_type, c_val)
            d = np.float32(min(max(out.duty, 0.0), 1.0))
            ccr = int(np.float32(d * np.float32(1000) + np.float32(0.5)))
            rows.append((t_ms, float(plant.temp), applied / 1000.0))
    return rows
