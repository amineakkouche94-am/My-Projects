"""Firmware runs on QEMU 8.2 machine netduinoplus2 (STM32F405 SoC model, Cortex-M4F). Not an STM32F407:
same core and memory map for the parts used here; GPIO and RCC are not modelled by QEMU."""
import shutil
import subprocess

import pytest

from elfutil import FW, ROOT

QEMU = shutil.which("qemu-system-arm")
pytestmark = pytest.mark.skipif(QEMU is None, reason="qemu-system-arm not installed")
BASE = [QEMU or "qemu-system-arm", "-M", "netduinoplus2", "-nographic", "-monitor", "none",
        "-semihosting-config", "enable=on,target=native", "-icount", "shift=0"]
LOGS = ROOT / "results" / "qemu"


def run(elf, serial_stdio=False, timeout=60):
    serial = ["-serial", "null", "-serial", "stdio"] if serial_stdio else ["-serial", "null"]
    p = subprocess.run(BASE + serial + ["-kernel", str(elf)], capture_output=True, text=True, timeout=timeout)
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / f"{elf.stem}.log").write_text(f"$ {' '.join(BASE[1:] + serial)} -kernel {elf.name}\n{p.stdout}{p.stderr}exit code: {p.returncode}\n")
    p.out = p.stdout + p.stderr        # semihosting text arrives on stderr, USART2 on stdout
    return p


def test_sec1_reset_to_main():
    p = run(FW / "sec1_lab1_qemu.elf")
    assert p.returncode == 0          # main computed 55 and exited through semihosting


def test_sec2_all_checks_pass():
    p = run(FW / "sec2_lab2.elf")
    assert p.returncode == 0, p.out
    assert "SEC2_RESULT PASS" in p.out and "failures 0x00000000" in p.out


def test_sec2_runner_can_fail():
    p = run(FW / "sec2_lab2_forcefail.elf")
    assert p.returncode == 1 and "FAIL forced failure" in p.out


def test_sec567_usart_systick_tim2_nvic():
    p = run(FW / "sec567_qemu.elf", serial_stdio=True)
    out = p.stdout
    assert p.returncode == 0, out
    assert "SEC567_RESULT PASS" in out
    assert "BRR=139" in out                       # 0x8B: 16 MHz / 115200, oversampling 16
    assert "TIM2_PSC=0" in out and "TIM2_ARR=15999" in out
    assert out.count("PASS ") == 7
