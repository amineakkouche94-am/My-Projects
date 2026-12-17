"""Sensor/ADC and actuator models, including fault modes."""
import numpy as np
import pytest

from sil.io_models import Actuator, ActuatorParams, Sensor, SensorParams


def rng(seed=1):
    return np.random.Generator(np.random.PCG64(seed))


def test_ideal_transfer_and_rounding():
    s = Sensor(SensorParams(), rng())
    assert s.convert(25.0) == round(0.75 / 3.3 * 4095)          # 930.68 -> 931
    assert s.p.lsb_c == pytest.approx(3.3 / 4095 / 0.010)
    assert s.convert(-60.0) == 0 and s.convert(400.0) == 4095     # clamped


@pytest.mark.parametrize("bits", [8, 10, 12, 14, 16])
def test_quantisation_error_is_at_most_half_lsb(bits):
    s = Sensor(SensorParams(adc_bits=bits), rng())
    temps = np.linspace(0.0, 120.0, 997)
    back = np.array([s.convert(t) for t in temps]) * s.p.vref_v / s.p.full_scale
    err_c = (back - 0.5) / 0.010 - temps
    assert np.max(np.abs(err_c)) <= 0.5 * s.p.lsb_c + 1e-9


def test_offset_and_gain_error():
    s = Sensor(SensorParams(offset_error_v=0.010, gain_error=0.02), rng())
    assert s.volts(50.0, noise=False) == pytest.approx(0.5 + 0.010 + 0.010 * 1.02 * 50.0)


def test_noise_statistics_are_seeded_and_correct():
    a = Sensor(SensorParams(noise_rms_v=0.005), rng(7))
    b = Sensor(SensorParams(noise_rms_v=0.005), rng(7))
    va = np.array([a.volts(25.0) for _ in range(40000)])
    vb = np.array([b.volts(25.0) for _ in range(40000)])
    assert np.array_equal(va, vb)
    assert np.mean(va) == pytest.approx(0.75, abs=1e-4)
    assert np.std(va) == pytest.approx(0.005, rel=0.02)


def test_fault_modes():
    s = Sensor(SensorParams(), rng())
    s.set_mode("open")
    assert s.sample(40.0) == (0, True)
    s.set_mode("short")
    assert s.sample(40.0) == (4095, True)
    s.set_mode("dropout")
    assert s.sample(40.0)[1] is False
    s.set_mode("stuck", current_temp_c=30.0)
    assert s.sample(80.0) == (s.convert(30.0, noise=False), True)
    s.set_mode("spike", volts=0.1)
    raw, _ = s.sample(40.0)
    assert raw == s.quantise(0.5 + 0.4 + 0.1) and s.mode == "normal"
    with pytest.raises(ValueError):
        s.set_mode("melted")


def test_intermittent_pattern():
    s = Sensor(SensorParams(), rng())
    s.set_mode("intermittent", dropped=3, period=10)
    fresh = [s.sample(40.0)[1] for _ in range(30)]
    assert fresh == ([False] * 3 + [True] * 7) * 3


def test_actuator_quantisation_supply_and_faults():
    a = Actuator(ActuatorParams(), 30.0, 12.0)
    assert a.apply(0.12345) == (0.123, pytest.approx(30.0 * 0.123))
    assert a.apply(1.7)[0] == 1.0 and a.apply(-0.2)[0] == 0.0
    a.supply_v = 10.8
    assert a.apply(1.0)[1] == pytest.approx(30.0 * 0.81)          # P ~ V^2
    a.set_mode("stuck_on")
    assert a.apply(0.0) == (1.0, pytest.approx(30.0 * 0.81))
    a.set_mode("open")
    assert a.apply(1.0) == (0.0, 0.0)
    a.set_mode("stuck_at", 0.4)
    assert a.apply(0.9)[0] == 0.4
