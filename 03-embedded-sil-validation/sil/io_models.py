"""Sensor/ADC and heater-actuator models, including fault modes.

Sensor: TMP36-type transfer function V = offset + slope * T_sensor, plus optional offset error, gain error
and white Gaussian voltage noise, followed by an ideal N-bit ADC (round to nearest, clamp to [0, 2^N - 1]).
The non-ideal values are STUDY PARAMETERS, not properties claimed for a particular part.

Actuator: duty quantised to the PWM resolution, power P = P_nom * (V / V_nom)^2 * duty (resistive element;
thermal time constants are seconds, the PWM period 1 ms, so the average-power model is used).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SENSOR_MODES = ("normal", "open", "short", "stuck", "dropout", "intermittent", "spike")
ACTUATOR_MODES = ("normal", "stuck_on", "open", "stuck_at")


@dataclass(frozen=True)
class SensorParams:
    offset_v: float = 0.5
    slope_v_per_c: float = 0.010
    offset_error_v: float = 0.0
    gain_error: float = 0.0          # relative, e.g. 0.02 = +2 %
    noise_rms_v: float = 0.0
    adc_bits: int = 12
    vref_v: float = 3.3

    @property
    def full_scale(self) -> int:
        return (1 << self.adc_bits) - 1

    @property
    def lsb_c(self) -> float:
        return self.vref_v / self.full_scale / self.slope_v_per_c


class Sensor:
    """Sensor + ADC. sample(T) returns (raw, fresh). Fault modes are set by the scenario."""

    def __init__(self, params: SensorParams, rng: np.random.Generator):
        self.p = params
        self.rng = rng
        self.mode = "normal"
        self._stuck_raw = 0
        self._drop_pattern: tuple[int, int] = (0, 1)   # (dropped, period) for "intermittent"
        self._count = 0
        self._spike_v = 0.0

    def set_mode(self, mode: str, current_temp_c: float = 0.0, **kw: float) -> None:
        if mode not in SENSOR_MODES:
            raise ValueError(mode)
        if mode == "stuck":
            self._stuck_raw = self.convert(current_temp_c, noise=False)
        if mode == "intermittent":
            self._drop_pattern = (int(kw["dropped"]), int(kw["period"]))
            self._count = 0
        if mode == "spike":
            self._spike_v = float(kw["volts"])
        self.mode = mode

    def volts(self, temp_c: float, noise: bool = True) -> float:
        p = self.p
        v = p.offset_v + p.offset_error_v + p.slope_v_per_c * (1.0 + p.gain_error) * temp_c
        if noise and p.noise_rms_v > 0.0:
            v += float(self.rng.normal(0.0, p.noise_rms_v))
        return v

    def quantise(self, volts: float) -> int:
        fs = self.p.full_scale
        code = int(np.floor(volts / self.p.vref_v * fs + 0.5))
        return min(max(code, 0), fs)

    def convert(self, temp_c: float, noise: bool = True) -> int:
        return self.quantise(self.volts(temp_c, noise))

    def sample(self, temp_c: float) -> tuple[int, bool]:
        m = self.mode
        if m == "open":
            return 0, True
        if m == "short":
            return self.p.full_scale, True
        if m == "stuck":
            return self._stuck_raw, True
        if m == "dropout":
            return 0, False
        if m == "intermittent":
            dropped, period = self._drop_pattern
            k = self._count % period
            self._count += 1
            if k < dropped:
                return 0, False
            return self.convert(temp_c), True
        if m == "spike":           # one sample offset by spike volts, then back to normal
            self.mode = "normal"
            return self.quantise(self.volts(temp_c) + self._spike_v), True
        return self.convert(temp_c), True


@dataclass(frozen=True)
class ActuatorParams:
    pwm_steps: int = 1000


class Actuator:
    def __init__(self, params: ActuatorParams, p_nominal_w: float, v_nominal: float):
        self.p = params
        self.p_nominal_w = p_nominal_w
        self.v_nominal = v_nominal
        self.supply_v = v_nominal
        self.mode = "normal"
        self.stuck_duty = 0.0

    def set_mode(self, mode: str, duty: float = 0.0) -> None:
        if mode not in ACTUATOR_MODES:
            raise ValueError(mode)
        self.mode = mode
        self.stuck_duty = duty

    def quantise(self, duty: float) -> float:
        d = min(max(duty, 0.0), 1.0)
        return int(d * self.p.pwm_steps + 0.5) / self.p.pwm_steps

    def apply(self, duty_cmd: float) -> tuple[float, float]:
        """Return (effective duty, heater power in W) for the commanded duty."""
        if self.mode == "stuck_on":
            d = 1.0
        elif self.mode == "open":
            d = 0.0
        elif self.mode == "stuck_at":
            d = self.stuck_duty
        else:
            d = self.quantise(duty_cmd)
        power = self.p_nominal_w * (self.supply_v / self.v_nominal) ** 2 * d
        if self.mode == "open":
            power = 0.0
        return d, power
