"""Unit tests of the golden model, the vector files and the static checks (pytest)."""
from __future__ import annotations

import itertools
import math
import random
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from reference_model import da_model as m  # noqa: E402
from reference_model import signals as sig  # noqa: E402

EXPECTED_LUT = [0, 33, 85, 118, -11, 22, 74, 107, -19, 14, 66, 99, -30, 3, 55, 88]


def test_lut_matches_listing():
    assert m.lut_table() == EXPECTED_LUT


def test_lut_rejects_bad_address():
    with pytest.raises(ValueError):
        m.lut_value(16)


@pytest.mark.parametrize("x", [m.XMIN - 1, m.XMAX + 1, 100])
def test_check_sample_range(x):
    with pytest.raises(ValueError):
        m.check_sample(x)


def test_check_sample_type():
    with pytest.raises(TypeError):
        m.check_sample(True)
    with pytest.raises(TypeError):
        m.check_sample(1.0)


def test_impulse_response():
    assert m.filter_sequence([31, 0, 0, 0, 0, 0]) == [31, 82, -11, -19, 0, 0]


def test_da_equals_direct_form_random():
    rng = random.Random(1)
    for _ in range(20000):
        taps = [rng.randint(m.XMIN, m.XMAX) for _ in range(m.K)]
        assert m.da_output(taps) == m.direct_output(taps)


def test_da_equals_direct_form_three_taps_exhaustive():
    # all 64^3 combinations of the three most recent taps, oldest tap at both extremes
    for oldest in (m.XMIN, m.XMAX):
        for a, b, c in itertools.product(range(m.XMIN, m.XMAX + 1), repeat=3):
            taps = [a, b, c, oldest]
            assert m.da_output(taps) == m.direct_output(taps)


@pytest.mark.slow
def test_da_equals_direct_form_full_exhaustive():
    for taps in itertools.product(range(m.XMIN, m.XMAX + 1), repeat=4):
        assert m.da_output(taps) == m.direct_output(taps)


def test_trace_has_b_steps():
    tr = []
    m.da_output([31, -32, 5, -1], trace=tr)
    assert [t[0] for t in tr] == ["add", "shr"] * (m.B - 1) + ["sub"]


def test_output_range_and_width():
    lo, hi = m.output_range()
    assert (lo, hi) == (-148, 144)
    assert -(1 << 8) <= lo and hi < (1 << 8)          # fits 9-bit signed, far below 18-bit accumulator


def test_offset_binary_roundtrip_all_values():
    for x in range(m.XMIN, m.XMAX + 1):
        b = m.to_offset_binary(x)
        assert 0 <= b <= 63
        assert m.from_offset_binary(b) == x


def test_frequency_response_values():
    db = lambda f: 20 * math.log10(abs(m.frequency_response(f / 1000.0)))  # noqa: E731
    assert abs(m.frequency_response(0)) == pytest.approx(88 / 128)
    assert db(0) == pytest.approx(-3.25, abs=0.01)
    assert db(400) == pytest.approx(-6.32, abs=0.01)
    assert db(400) - db(30) == pytest.approx(-3.28, abs=0.01)
    # 400 Hz is attenuated by 3.28 dB relative to 30 Hz, far from 20 dB
    assert db(30) - db(400) < 20


def test_response_not_monotonic_peak_near_190hz():
    mags = [abs(m.frequency_response(f / 1000.0)) for f in range(0, 501)]
    peak = max(range(501), key=lambda i: mags[i])
    assert 180 <= peak <= 200 and mags[peak] > mags[0]


def test_coefficients_not_symmetric():
    assert list(m.A) != list(reversed(m.A))           # -> phase is not linear


def test_signals_deterministic_and_in_range():
    s1, s2 = sig.all_sequences(), sig.all_sequences()
    assert s1 == s2
    for xs in s1.values():
        assert all(m.XMIN <= x <= m.XMAX for x in xs)


def test_vector_files_up_to_date(tmp_path):
    """Committed vector files must equal a fresh regeneration from the model."""
    import shutil
    work = tmp_path / "p"
    shutil.copytree(ROOT / "reference_model", work / "reference_model")
    shutil.copytree(ROOT / "scripts", work / "scripts")
    subprocess.run([sys.executable, str(work / "scripts" / "gen_vectors.py")], check=True, capture_output=True)
    for name in ("lut.txt", "da_vectors.txt", "uart_two_tone.txt", "da_vectors_index.csv"):
        assert (work / "tb" / "vectors" / name).read_text() == (ROOT / "tb" / "vectors" / name).read_text(), name


def test_xdc_check_passes():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_xdc.py")], capture_output=True, text=True)
    assert r.returncode == 0 and "XDC_CHECK PASS" in r.stdout


def test_xdc_parser_detects_wrong_pin(tmp_path):
    import check_xdc
    good = (ROOT / "constraints" / "basys3.xdc").read_text()
    bad = good.replace("PACKAGE_PIN W5 ", "PACKAGE_PIN W6 ", 1)
    p = tmp_path / "bad.xdc"
    p.write_text(bad)
    parsed = dict((port, pin) for port, pin, _ in check_xdc.parse_xdc(p, commented_ok=False))
    master = dict((port, pin) for port, pin, _ in check_xdc.parse_xdc(
        ROOT / "constraints" / "third_party" / "Basys-3-Master.xdc", commented_ok=True))
    assert parsed["clk"] == "W6" != master["clk"]
