"""Thermal plant models for the SIL harness.

ThermalPlant: three-state lumped model (heater element, block, sensor body). Every parameter value is an
ASSUMPTION chosen to keep the total heat capacity (40 J/K) and the loss resistance (2.5 K/W) of the P2 model,
so that results stay comparable; see docs/model.md. The model is linear and time-invariant:

    C_h dT_h/dt = P - (T_h - T_b) / R_hb
    C_b dT_b/dt = (T_h - T_b) / R_hb - (T_b - T_amb) / R_ba
    tau_s dT_s/dt = T_b - T_s

with x = [T_h, T_b, T_s], inputs P (heater power, W) and T_amb (degC). Three solvers are provided:
forward Euler, classical RK4, and the exact zero-order-hold discretisation (matrix exponential), which is
exact when P and T_amb are constant over the step, as they are between two control instants.

P2CompatPlant: the single-node model of the P2 firmware (app/vworld.c) evaluated in IEEE single precision
in the same operation order, used to cross-check the harness against the P2 host run.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

SOLVERS = ("euler", "rk4", "exact")


@dataclass(frozen=True)
class ThermalParams:
    c_heater_j_per_k: float = 4.0         # ASSUMED: element, sheath and clamp
    c_block_j_per_k: float = 36.0         # ASSUMED: about 40 g of aluminium (0.9 J/(g K))
    r_heater_block_k_per_w: float = 0.5   # ASSUMED: contact resistance element -> block
    r_block_amb_k_per_w: float = 2.5      # ASSUMED: convection + mounting losses (same as P2)
    tau_sensor_s: float = 3.0             # ASSUMED: sensor body in a drilled hole with paste
    p_nominal_w: float = 30.0             # ASSUMED: element rating at the nominal supply
    v_nominal: float = 12.0               # ASSUMED: nominal supply voltage
    t_init_c: float = 25.0

    def scaled(self, **factors: float) -> ThermalParams:
        """Copy with fields multiplied by the given factors, e.g. scaled(r_block_amb_k_per_w=1.2)."""
        return replace(self, **{k: getattr(self, k) * v for k, v in factors.items()})

    @property
    def c_total(self) -> float:
        return self.c_heater_j_per_k + self.c_block_j_per_k

    @property
    def static_gain_k_per_w(self) -> float:
        return self.r_block_amb_k_per_w


def system_matrices(p: ThermalParams) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Continuous-time A (3x3), B (power, 3) and E (ambient, 3)."""
    ch, cb, rhb, rba, ts = (p.c_heater_j_per_k, p.c_block_j_per_k, p.r_heater_block_k_per_w,
                            p.r_block_amb_k_per_w, p.tau_sensor_s)
    a = np.array([
        [-1.0 / (ch * rhb), 1.0 / (ch * rhb), 0.0],
        [1.0 / (cb * rhb), -1.0 / (cb * rhb) - 1.0 / (cb * rba), 0.0],
        [0.0, 1.0 / ts, -1.0 / ts],
    ])
    b = np.array([1.0 / ch, 0.0, 0.0])
    e = np.array([0.0, 1.0 / (cb * rba), 0.0])
    return a, b, e


def expm(m: np.ndarray) -> np.ndarray:
    """Matrix exponential by scaling and squaring with a Taylor series (adequate for small, well-scaled
    matrices such as these; tested against the scalar exponential and against SciPy when available)."""
    norm = float(np.max(np.sum(np.abs(m), axis=1)))
    s = max(0, int(np.ceil(np.log2(norm / 0.5)))) if norm > 0.5 else 0
    a = m / (2.0 ** s)
    result = np.eye(m.shape[0])
    term = np.eye(m.shape[0])
    for k in range(1, 30):
        term = term @ a / k
        result = result + term
        if float(np.max(np.abs(term))) < 1e-18:
            break
    for _ in range(s):
        result = result @ result
    return result


def zoh_discretise(p: ThermalParams, dt: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact discretisation with inputs held constant over dt: x+ = Ad x + Bd P + Ed T_amb."""
    a, b, e = system_matrices(p)
    n = a.shape[0]
    aug = np.zeros((n + 2, n + 2))
    aug[:n, :n] = a
    aug[:n, n] = b
    aug[:n, n + 1] = e
    phi = expm(aug * dt)
    return phi[:n, :n], phi[:n, n], phi[:n, n + 1]


class ThermalPlant:
    """Three-state plant. step() advances by dt with constant power and ambient."""

    def __init__(self, params: ThermalParams, solver: str = "exact"):
        if solver not in SOLVERS:
            raise ValueError(f"solver must be one of {SOLVERS}")
        self.p = params
        self.solver = solver
        a, b, e = system_matrices(params)
        self._a = a.tolist()
        self._b = b.tolist()
        self._e = e.tolist()
        self._zoh: dict[float, tuple[list[list[float]], list[float], list[float]]] = {}
        t0 = params.t_init_c
        self.x = [t0, t0, t0]

    # plain-float arithmetic: about 10x faster than small numpy operations in a Python loop
    def _deriv(self, x: list[float], power: float, amb: float) -> list[float]:
        a, b, e = self._a, self._b, self._e
        return [a[i][0] * x[0] + a[i][1] * x[1] + a[i][2] * x[2] + b[i] * power + e[i] * amb for i in range(3)]

    def step(self, dt: float, power_w: float, ambient_c: float) -> None:
        x = self.x
        if self.solver == "euler":
            d = self._deriv(x, power_w, ambient_c)
            self.x = [x[i] + dt * d[i] for i in range(3)]
        elif self.solver == "rk4":
            k1 = self._deriv(x, power_w, ambient_c)
            k2 = self._deriv([x[i] + 0.5 * dt * k1[i] for i in range(3)], power_w, ambient_c)
            k3 = self._deriv([x[i] + 0.5 * dt * k2[i] for i in range(3)], power_w, ambient_c)
            k4 = self._deriv([x[i] + dt * k3[i] for i in range(3)], power_w, ambient_c)
            self.x = [x[i] + dt / 6.0 * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]) for i in range(3)]
        else:
            if dt not in self._zoh:
                ad, bd, ed = zoh_discretise(self.p, dt)
                self._zoh[dt] = (ad.tolist(), bd.tolist(), ed.tolist())
            ad_, bd_, ed_ = self._zoh[dt]
            self.x = [ad_[i][0] * x[0] + ad_[i][1] * x[1] + ad_[i][2] * x[2] + bd_[i] * power_w + ed_[i] * ambient_c
                      for i in range(3)]

    @property
    def heater_c(self) -> float:
        return self.x[0]

    @property
    def block_c(self) -> float:
        return self.x[1]

    @property
    def sensor_c(self) -> float:
        return self.x[2]

    def stored_energy_j(self, ref_c: float) -> float:
        """Heat stored relative to ref_c (the sensor body is treated as massless)."""
        return self.p.c_heater_j_per_k * (self.x[0] - ref_c) + self.p.c_block_j_per_k * (self.x[1] - ref_c)


class P2CompatPlant:
    """Single-node model of P2's vworld, evaluated in float32 in the same order as the C code."""

    def __init__(self, c_j_per_k: float = 40.0, r_k_per_w: float = 2.5, p_max_w: float = 30.0, t0: float = 25.0):
        self.c = np.float32(c_j_per_k)
        self.r = np.float32(r_k_per_w)
        self.p_max = np.float32(p_max_w)
        self.temp = np.float32(t0)

    def step_10ms(self, duty_f32: np.float32, ambient: np.float32) -> None:
        dt_s = np.float32(10) / np.float32(1000)
        power = duty_f32 * self.p_max
        loss = (self.temp - ambient) / self.r
        self.temp = np.float32(self.temp + dt_s / self.c * (power - loss))

    @staticmethod
    def celsius_to_raw(temp_c: np.float32) -> int:
        volts = np.float32(0.5) + np.float32(0.010) * temp_c
        counts = volts / np.float32(3.3) * np.float32(4095)
        if not counts > 0:
            return 0
        if counts >= np.float32(4095):
            return 4095
        return int(np.float32(counts + np.float32(0.5)))
