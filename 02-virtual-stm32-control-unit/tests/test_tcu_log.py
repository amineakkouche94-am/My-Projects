"""Tests of the Python frame parser used by the scenario tests (tools/tcu_log.py)."""
from __future__ import annotations

import pytest

import tcu_log


def frame(payload: str) -> str:
    return f"${payload}*{tcu_log.checksum(payload):02X}"


def test_parse_telemetry_and_event():
    t = tcu_log.parse_frame(frame("TCU,1000,RUN,25.03,25.03,45.00,100.0,00,00"))
    assert t == tcu_log.Telemetry(1000, "RUN", 25.03, 25.03, 45.0, 100.0, 0, 0)
    e = tcu_log.parse_frame(frame("EVT,150200,FAULT,01,01"))
    assert e == tcu_log.Event(150200, "FAULT", ("01", "01"))


def test_known_checksum_from_firmware_output():
    # copied from results/qemu/nominal.uart.txt
    assert tcu_log.parse_frame("$EVT,0,BOOT,1.0.0,nominal*36").args == ("1.0.0", "nominal")


@pytest.mark.parametrize("bad", ["$TCU,1*00", "TCU,1*31", "$EVT,1,X*7", "$TCU,1,RUN*" + "ZZ", "$FOO,1*" + "00"])
def test_rejects_malformed_or_corrupted(bad):
    with pytest.raises(tcu_log.FrameError):
        tcu_log.parse_frame(bad)


def test_single_bit_error_detected():
    good = frame("TCU,2000,RUN,25.51,25.39,45.00,66.1,00,00")
    corrupted = good.replace("25.51", "25.41")  # one character changed: XOR checksum differs
    with pytest.raises(tcu_log.FrameError):
        tcu_log.parse_frame(corrupted)


def test_stream_requires_crlf_and_counts_lines():
    text = frame("EVT,0,BOOT,1.0.0,x") + "\r\n" + frame("TCU,1000,IDLE,25.03,25.03,45.00,0.0,00,00") + "\r\n"
    log = tcu_log.parse_stream(text)
    assert log.raw_lines == 2 and len(log.events) == 1 and len(log.telemetry) == 1
    with pytest.raises(tcu_log.FrameError):
        tcu_log.parse_stream(text.rstrip("\r\n"))


def test_fault_names_and_summary():
    assert tcu_log.fault_names(0x21) == ["SENSOR_LOW", "NO_RESPONSE"]
    s = tcu_log.parse_summary("noise\nSUMMARY scenario=x ticks=10 overruns=0\n")
    assert s == {"scenario": "x", "ticks": "10", "overruns": "0"}
