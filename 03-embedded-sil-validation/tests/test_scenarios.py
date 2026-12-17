"""Every scenario: requirement checks pass, except the listed known deviations, which must still fail."""
import pytest

from sil import harness as h
from sil import tcu_ffi as ffi
from sil.scenarios import CATALOGUE, KNOWN_DEVIATIONS

_CACHE: dict = {}


def trace(name):
    if name not in _CACHE:
        _CACHE[name] = h.run(CATALOGUE[name][0])
    return _CACHE[name]


@pytest.mark.parametrize("name", list(CATALOGUE))
def test_scenario_checks(name):
    _, ev = CATALOGUE[name]
    checks = ev(trace(name))
    assert checks, "every scenario must have checks"
    failed = {c.name for c in checks if not c.passed}
    expected = {chk for (sc, chk) in KNOWN_DEVIATIONS if sc == name}
    assert failed == expected, [c.as_row() for c in checks if not c.passed]


def test_known_deviations_refer_to_existing_checks():
    for sc, chk in KNOWN_DEVIATIONS:
        names = {c.name for c in CATALOGUE[sc][1](trace(sc))}
        assert chk in names


@pytest.mark.parametrize("name", ["sensor_open", "sensor_short", "sensor_dropout_persistent", "sensor_spike",
                                  "heater_open", "sensor_stuck_heating", "heater_stuck_on", "insufficient_power"])
def test_safe_state_after_any_latched_fault(name):
    tr = trace(name)
    t_f = tr.first_fault()
    assert t_f is not None
    after = tr["t_s"] >= t_f
    assert (tr["duty_cmd"][after] == 0.0).all()
    assert (tr["state"][after] == ffi.STATE_FAULT).all()


def test_duty_limits_hold_in_every_scenario():
    for name in CATALOGUE:
        tr = trace(name)
        d, s = tr["duty_cmd"], tr["state"]
        assert ((d >= 0.0) & (d <= 1.0)).all()
        assert (d[s == ffi.STATE_WARNING] <= 0.3 + 1e-6).all()
        assert (d[(s == ffi.STATE_INIT) | (s == ffi.STATE_IDLE) | (s == ffi.STATE_FAULT)] == 0.0).all()


def test_root_cause_of_f1_integral_held_at_old_operating_point():
    """F-1: during the cool-down the integral is frozen (correct anti-windup), so after 55 -> 40 degC it starts
    from the 55 degC operating point and must unwind slowly; the block hangs above 40 degC."""
    tr = trace("reference_tracking")
    t, integ = tr["t_s"], tr["integral"]
    before = integ[(t > 540.0) & (t < 550.0)].mean()
    during = integ[(t > 555.0) & (t < 590.0)]
    assert during.max() - during.min() < 1e-7                 # frozen while the output is clamped at 0
    assert abs(during.mean() - before) < 1e-3                 # ... at the 55 degC operating point
    assert before > 0.35 and integ[(t > 780.0) & (t < 800.0)].mean() < 0.25
