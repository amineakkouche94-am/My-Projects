"""ctypes mirror of tcu.h: layout, version guard, defaults and basic semantics through the real library."""
import ctypes as C

import numpy as np
import pytest

from sil import tcu_ffi as ffi


def test_every_size_and_offset_matches_the_compiled_header():
    lib = ffi.lib()
    compiled, mirrored = ffi.compiled_layout(lib), ffi.python_layout()
    assert compiled == mirrored
    assert len(compiled) == ffi.check_layout(lib) == 73


def test_layout_check_detects_a_wrong_mirror(monkeypatch):
    class BadInputs(C.Structure):          # adc_raw declared 32-bit: later offsets and the size change
        _fields_ = [("adc_raw", C.c_uint32), ("sample_fresh", C.c_bool), ("cmd", ffi.TcuCommand)]
    monkeypatch.setitem(ffi.STRUCTS, "tcu_inputs_t", BadInputs)
    with pytest.raises(ffi.LayoutError):
        ffi.check_layout(ffi.lib())


def test_version_guard_rejects_another_major(monkeypatch):
    class FakeLib:
        @staticmethod
        def tcu_api_version():
            return b"2.0.0"
    with pytest.raises(ffi.VersionError):
        ffi.check_version(FakeLib())


def test_default_config_values_and_validation():
    cfg = ffi.default_config()
    assert ffi.validate(cfg) == 0
    assert cfg.adc_full_scale == 4095 and cfg.raw_min == 100 and cfg.raw_max == 2300
    assert cfg.kp == pytest.approx(1 / 15) and cfg.ki == pytest.approx(1 / 1200)
    assert cfg.trip_c == 85.0 and cfg.noresp_samples == 600
    cfg.filter_alpha = 0.0
    assert ffi.validate(cfg) != 0
    with pytest.raises(ValueError):
        ffi.Core(cfg)


def test_adc_conversion_matches_float32_formula_for_every_code():
    core = ffi.Core()
    codes = np.arange(4096)
    expected = ((codes.astype(np.float32) * np.float32(3.3) / np.float32(4095)) - np.float32(0.5)) / np.float32(0.010)
    got = np.array([core.adc_to_celsius(int(c)) for c in codes], dtype=np.float32)
    assert np.max(np.abs(got - expected)) < 2e-4


def test_init_then_idle_then_run():
    core = ffi.Core()
    raw = 800
    states = [core.step(raw, True).state for _ in range(5)]
    assert states == [ffi.STATE_INIT] * 4 + [ffi.STATE_IDLE]
    r = core.step(raw, True, ffi.CMD_START)
    assert r.cmd_result == ffi.RES_OK and r.state == ffi.STATE_RUN and r.events & ffi.EVT_STATE_CHANGED
    assert 0.0 < r.duty <= 1.0
