"""Evidence for docs/simulator-selection.md: QEMU 8.2's STM32F405 ADC model returns a counter that grows
by 7 on every read of the data register, independent of any input, and never sets EOC. A sensor
therefore cannot be emulated through it; the QEMU image uses the virtual world instead."""
from __future__ import annotations

import re
import subprocess

from conftest import QEMU, ROOT, RESULTS, requires_qemu


@requires_qemu
def test_qemu_adc_model_is_not_an_analogue_input():
    cmd = [QEMU, "-M", "netduinoplus2", "-nographic", "-monitor", "none", "-semihosting-config",
           "enable=on,target=native", "-icount", "shift=0,sleep=off", "-serial", "null", "-serial", "null",
           "-kernel", str(ROOT / "build" / "fw" / "probe_adc_qemu.elf")]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    (RESULTS / "qemu").mkdir(parents=True, exist_ok=True)
    (RESULTS / "qemu" / "probe_adc.txt").write_text(
        "$ qemu-system-arm " + " ".join(cmd[1:-1]) + " build/fw/probe_adc_qemu.elf\n" + p.stderr
        + f"exit code: {p.returncode}\n")
    values = [int(v) for v in re.findall(r"ADC1 conversion (\d+)", p.stderr)]
    assert p.returncode == 0 and len(values) == 8
    assert [b - a for a, b in zip(values, values[1:])] == [7] * 7
    assert p.stderr.count("EOC timeout") == 8
