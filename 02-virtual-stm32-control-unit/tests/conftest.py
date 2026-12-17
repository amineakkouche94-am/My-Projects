"""Shared fixtures: build once, run each scenario once on the host and once in QEMU, keep the logs.

Every QEMU run is written to results/qemu/<scenario>.uart.txt (USART2 bytes) and
results/qemu/<scenario>.semihost.txt (SUMMARY line) together with the exact command line.
"""
from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import tcu_log  # noqa: E402

QEMU = shutil.which("qemu-system-arm")
FW = ROOT / "build" / "fw" / "tcu_qemu.elf"
SIM = ROOT / "build" / "host" / "tcu_sim"
RESULTS = ROOT / "results"

SCENARIOS = ["nominal", "disturbance", "sensor_open", "sensor_short", "sensor_stuck", "sensor_stale",
             "heater_stuck_on", "heater_open", "warning_recover", "protocol"]


def qemu_command(scenario: str) -> list[str]:
    return [QEMU or "qemu-system-arm", "-M", "netduinoplus2", "-nographic", "-monitor", "none",
            "-semihosting-config", f"enable=on,target=native,arg=tcu,arg={scenario}",
            "-icount", "shift=0,sleep=off", "-serial", "null", "-serial", "stdio", "-kernel", str(FW)]


@pytest.fixture(scope="session", autouse=True)
def build():
    if os.environ.get("TCU_SKIP_BUILD") != "1":
        subprocess.run(["make", "-s", "host", "fw"], cwd=ROOT, check=True)


@functools.lru_cache(maxsize=None)
def run_qemu(scenario: str):
    cmd = qemu_command(scenario)
    p = subprocess.run(cmd, capture_output=True, timeout=120, cwd=ROOT)
    out = RESULTS / "qemu"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{scenario}.uart.txt").write_bytes(p.stdout)
    shown = " ".join(c if c != str(FW) else "build/fw/tcu_qemu.elf" for c in cmd[1:])
    (out / f"{scenario}.semihost.txt").write_text(
        f"$ qemu-system-arm {shown}\n{p.stderr.decode()}exit code: {p.returncode}\n")
    return p.returncode, p.stdout.decode("ascii"), p.stderr.decode("ascii")


@functools.lru_cache(maxsize=None)
def run_host(scenario: str):
    p = subprocess.run([str(SIM), scenario], capture_output=True, timeout=60, cwd=ROOT)
    return p.returncode, p.stdout.decode("ascii"), p.stderr.decode("ascii")


requires_qemu = pytest.mark.skipif(QEMU is None, reason="qemu-system-arm not installed")


@pytest.fixture(scope="session")
def qemu_logs():
    if QEMU is None:
        pytest.skip("qemu-system-arm not installed")

    def get(scenario: str) -> tcu_log.Log:
        code, out, _ = run_qemu(scenario)
        assert code == 0
        return tcu_log.parse_stream(out)

    return get
