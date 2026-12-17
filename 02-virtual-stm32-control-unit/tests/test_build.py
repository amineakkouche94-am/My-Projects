"""Build-level checks: unit tests, portability of the core, image contents, vendored files."""
from __future__ import annotations

import hashlib
import re
import shutil
import struct
import subprocess

import pytest

from conftest import ROOT

FW = ROOT / "build" / "fw"
NM = shutil.which("arm-none-eabi-nm")
OBJDUMP = shutil.which("arm-none-eabi-objdump")
needs_arm = pytest.mark.skipif(NM is None, reason="Arm GNU toolchain not installed")


def test_c_unit_tests_pass():
    p = subprocess.run([str(ROOT / "build" / "host" / "unit_tests")], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout
    m = re.search(r"TOTAL tests=(\d+) failed=0 checks=(\d+) failed_checks=0", p.stdout)
    assert m and int(m.group(1)) >= 50


def test_core_includes_no_mcu_header():
    """REQ-TCU-18: tcu_core only includes the C standard headers and its own headers."""
    allowed = {"<stdbool.h>", "<stddef.h>", "<stdint.h>", "<math.h>", '"tcu.h"', '"tcu_protocol.h"'}
    for f in sorted((ROOT / "tcu_core").rglob("*.[ch]")):
        includes = set(re.findall(r'^#include\s+([<"][^>"]+[>"])', f.read_text(), re.M))
        assert includes <= allowed, (f.name, includes - allowed)


@needs_arm
def test_core_cross_compiles_alone():
    """The core archive is built for Cortex-M4F with only tcu_core/include on the include path."""
    assert (FW / "tcu_core_cm4.a").exists()
    text = (FW / "tcu_core_cm4.size.txt").read_text()
    assert "(TOTALS)" in text


@needs_arm
def test_core_uses_single_precision_only():
    """No double-precision instruction or soft-double helper call in the core (Cortex-M4F has a
    single-precision FPU only; -Wdouble-promotion guards the sources)."""
    dis = subprocess.run([OBJDUMP, "-d", str(FW / "tcu_core_cm4.a")], capture_output=True, text=True).stdout
    assert ".f64" not in dis
    assert "__aeabi_d" not in dis
    assert "vadd.f32" in dis or "vmul.f32" in dis


@needs_arm
@pytest.mark.parametrize("image", ["tcu_qemu.elf", "tcu_f407.elf"])
def test_image_has_no_heap_or_stdio(image):
    syms = subprocess.run([NM, str(FW / image)], capture_output=True, text=True).stdout
    names = {line.split()[-1] for line in syms.splitlines() if line.strip()}
    for forbidden in ("malloc", "free", "printf", "sprintf", "snprintf", "_sbrk", "fabsf", "expf"):
        assert forbidden not in names
    assert "tcu_step" in names
    assert any(n.startswith("app_tick") for n in names)  # may be inlined into app_run (.part clone kept)


@needs_arm
def test_board_image_has_no_virtual_world():
    syms = subprocess.run([NM, str(FW / "tcu_f407.elf")], capture_output=True, text=True).stdout
    assert "vworld" not in syms
    assert "HardFault_Handler" in syms
    qemu_syms = subprocess.run([NM, str(FW / "tcu_qemu.elf")], capture_output=True, text=True).stdout
    assert "vworld_advance" in qemu_syms


@needs_arm
@pytest.mark.parametrize("image", ["tcu_qemu.elf", "tcu_f407.elf"])
def test_vector_table(image):
    """Word 0 = initial SP inside SRAM, word 1 = Reset_Handler address with the Thumb bit set."""
    data = subprocess.run([shutil.which("arm-none-eabi-objcopy"), "-O", "binary", "-j", ".isr_vector",
                           str(FW / image), "/dev/stdout"], capture_output=True).stdout
    sp, reset = struct.unpack_from("<II", data)
    assert 0x20000000 < sp <= 0x20020000 and sp % 8 == 0
    assert reset & 1 == 1 and 0x08000000 <= reset < 0x08100000


@needs_arm
@pytest.mark.parametrize("image,flash_max,ram_max", [("tcu_qemu.elf", 32768, 8192), ("tcu_f407.elf", 16384, 8192)])
def test_memory_budget(image, flash_max, ram_max):
    """Design budget, not a hardware limit: flash and RAM well inside the 1 MB / 128 KB parts."""
    line = (FW / image.replace(".elf", ".size.txt")).read_text().splitlines()[1].split()
    text, data, bss = (int(v) for v in line[:3])
    assert text + data <= flash_max
    assert data + bss <= ram_max


def test_vendored_files_unchanged():
    tp = ROOT / "third_party"
    for line in (tp / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        assert hashlib.sha256((tp / name.strip()).read_bytes()).hexdigest() == digest, name


def test_api_version_consistent():
    hdr = (ROOT / "tcu_core" / "include" / "tcu.h").read_text()
    major, minor, patch = (re.search(rf"#define TCU_API_VERSION_{k}\s+(\d+)", hdr).group(1)
                           for k in ("MAJOR", "MINOR", "PATCH"))
    assert re.search(r'#define TCU_API_VERSION\s+"(\d+\.\d+\.\d+)"', hdr).group(1) == f"{major}.{minor}.{patch}"
    assert (ROOT / "tcu_core" / "VERSION").read_text().strip() == f"{major}.{minor}.{patch}"
