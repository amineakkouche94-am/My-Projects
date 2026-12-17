"""TT-100 two-tank transfer unit: process and field-device model (deterministic, stepped).

Dimensions describe a small training rig and are
assumptions, not data of a real plant; see docs/process.md.

    mains --XV-101--> T-101 --P-101--XV-102--> T-201 --XV-201--> consumer
              LT-101, LSL-101                   LT-201, LSHH-201

Field signals follow common practice: safety-relevant contacts are normally closed (1 = healthy), so a
broken wire reads as the unsafe value; level transmitters are 4-20 mA loops reported in microamps.
The emergency stop and the overload relay also open the pump contactor directly (hardwired chain),
independently of the PLC.
"""
from __future__ import annotations

from dataclasses import dataclass, field

DI_NAMES = ("ES_OK", "P101_RUN_FB", "P101_OL_OK", "LSL101_OK", "LSHH201_OK", "ZSO101", "ZSO102", "ZSO201")
IR_NAMES = ("LT101_RAW", "LT201_RAW", "IO_HEARTBEAT")
COIL_NAMES = ("P101_RUN", "XV101_OPEN", "XV102_OPEN", "XV201_OPEN", "HORN", "BEACON")
VALVES = ("XV101", "XV102", "XV201")

FAULTS = {
    # name: description (scenarios: tools/scenarios.py, plan: docs/verification-plan.md)
    "estop": "emergency stop pressed (chain open)",
    "pump_no_start": "contactor energised but motor does not run (no feedback, no flow)",
    "pump_overload": "thermal overload relay trips (contact opens, motor stops)",
    "pump_welded": "contactor welded: motor keeps running when de-energised",
    "valve_stuck_closed": "valve does not open (arg: valve tag)",
    "valve_stuck_open": "valve does not close (arg: valve tag)",
    "lt_wire_break": "transmitter loop open, 0 mA (arg: LT101 or LT201)",
    "lt_stuck": "transmitter output frozen at its present value (arg: LT101 or LT201)",
    "lshh_fail": "high-high switch wire broken (reads tripped)",
}


@dataclass
class PlantParams:
    t101_volume_l: float = 60.0          # ASSUMED training-rig sizes
    t201_volume_l: float = 40.0
    pump_flow_lps: float = 1.0           # P-101 at nominal head, valve fully open
    pump_min_suction_pct: float = 5.0    # below this the pump runs dry (no flow)
    pump_spin_s: float = 0.4             # contactor to run-feedback delay
    refill_flow_lps: float = 0.6         # mains through XV-101
    demand_lps: float = 0.3              # consumer draw through XV-201 (scenario input)
    valve_travel_s: float = 1.0          # full stroke time (on/off valves with limit switch)
    lsl101_pct: float = 10.0             # T-101 low-level switch point
    lshh201_pct: float = 95.0            # T-201 high-high switch point
    t101_init_pct: float = 70.0
    t201_init_pct: float = 20.0


@dataclass
class Plant:
    p: PlantParams = field(default_factory=PlantParams)

    def __post_init__(self):
        self.v1 = self.p.t101_volume_l * self.p.t101_init_pct / 100.0
        self.v2 = self.p.t201_volume_l * self.p.t201_init_pct / 100.0
        self.valve_pos = {v: 0.0 for v in VALVES}
        self.pump_on_time = 0.0          # time the contactor has been closed
        self.pump_running = False
        self.faults: dict[str, object] = {}
        self.coils = dict.fromkeys(COIL_NAMES, False)
        self.frozen_ma: dict[str, float] = {}
        # safety outcome counters (test oracles: must stay 0 in every scenario)
        self.dry_run_s = 0.0
        self.spilled_l = 0.0
        self.t = 0.0

    # ---- levels
    @property
    def lvl1(self) -> float:
        return 100.0 * self.v1 / self.p.t101_volume_l

    @property
    def lvl2(self) -> float:
        return 100.0 * self.v2 / self.p.t201_volume_l

    # ---- fault injection
    def inject(self, name: str, arg: object = True) -> None:
        if name not in FAULTS:
            raise ValueError(f"unknown fault {name}")
        if name == "lt_stuck":
            self.frozen_ma[str(arg)] = self._true_ma(str(arg))
        key = f"{name}:{arg}" if name in ("valve_stuck_closed", "valve_stuck_open", "lt_wire_break", "lt_stuck") \
            else name
        self.faults[key] = arg

    def clear(self, name: str | None = None) -> None:
        if name is None:
            self.faults.clear()
            self.frozen_ma.clear()
            return
        for k in [k for k in self.faults if k == name or k.startswith(name + ":")]:
            del self.faults[k]
            if k.startswith("lt_stuck:"):
                self.frozen_ma.pop(k.split(":", 1)[1], None)

    def has(self, name: str, arg: str | None = None) -> bool:
        return (f"{name}:{arg}" if arg else name) in self.faults

    # ---- hardwired chain
    @property
    def es_ok(self) -> bool:
        return not self.has("estop")

    @property
    def ol_ok(self) -> bool:
        return not self.has("pump_overload")

    def contactor_closed(self) -> bool:
        if self.has("pump_welded") and self.pump_running:
            return True
        return self.coils["P101_RUN"] and self.es_ok and self.ol_ok

    # ---- dynamics
    def step(self, dt: float) -> None:
        p = self.p
        self.t += dt
        for v in VALVES:
            cmd = self.coils[f"{v}_OPEN"]
            if self.has("valve_stuck_closed", v):
                target = 0.0
            elif self.has("valve_stuck_open", v):
                target = 1.0
            else:
                target = 1.0 if cmd else 0.0
            rate = dt / p.valve_travel_s
            pos = self.valve_pos[v]
            self.valve_pos[v] = min(target, pos + rate) if target > pos else max(target, pos - rate)

        if self.contactor_closed():
            self.pump_on_time += dt
        else:
            self.pump_on_time = 0.0
        self.pump_running = (self.pump_on_time >= p.pump_spin_s and not self.has("pump_no_start")) or \
            (self.has("pump_welded") and self.pump_running)

        q_pump = 0.0
        if self.pump_running:
            if self.lvl1 > p.pump_min_suction_pct:
                q_pump = p.pump_flow_lps * self.valve_pos["XV102"]
            else:
                self.dry_run_s += dt
        q_refill = p.refill_flow_lps * self.valve_pos["XV101"]
        q_out = p.demand_lps * self.valve_pos["XV201"] if self.v2 > 0.0 else 0.0

        self.v1 = max(0.0, self.v1 + (q_refill - q_pump) * dt)
        self.v2 = max(0.0, self.v2 + (q_pump - q_out) * dt)
        if self.v1 > p.t101_volume_l:
            self.spilled_l += self.v1 - p.t101_volume_l
            self.v1 = p.t101_volume_l
        if self.v2 > p.t201_volume_l:
            self.spilled_l += self.v2 - p.t201_volume_l
            self.v2 = p.t201_volume_l

    # ---- field signals
    def _true_ma(self, tag: str) -> float:
        lvl = self.lvl1 if tag == "LT101" else self.lvl2
        return 4.0 + 16.0 * lvl / 100.0

    def transmitter_ua(self, tag: str) -> int:
        if self.has("lt_wire_break", tag):
            return 0
        ma = self.frozen_ma.get(tag, self._true_ma(tag))
        return int(round(ma * 1000.0))

    def discrete_inputs(self) -> list[bool]:
        return [self.es_ok,
                self.pump_running,
                self.ol_ok,
                self.lvl1 >= self.p.lsl101_pct,
                self.lvl2 < self.p.lshh201_pct and not self.has("lshh_fail"),
                self.valve_pos["XV101"] >= 0.999,
                self.valve_pos["XV102"] >= 0.999,
                self.valve_pos["XV201"] >= 0.999]
