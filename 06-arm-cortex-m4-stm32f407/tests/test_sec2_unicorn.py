"""Section 2 exercises executed instruction by instruction on Unicorn (independent of QEMU and of main.c).
Expected values are derived here from the ARM architecture rules, not copied from the firmware."""
import struct

import pytest

from cortexm import SRAM, CortexM
from elfutil import FW, disasm

ELF = FW / "sec2_lab2.elf"
OUT, SCR, ARR = SRAM + 0x1000, SRAM + 0x1100, SRAM + 0x1200
MASK = 0xFFFFFFFF
N, Z, C, V = 1 << 31, 1 << 30, 1 << 29, 1 << 28


@pytest.fixture(scope="module")
def cpu(tmp_path_factory):
    return CortexM(ELF, tmp_path_factory.mktemp("u"))


def nzcv_add(a, b):
    r = (a + b) & MASK
    f = (N if r >> 31 else 0) | (Z if r == 0 else 0) | (C if a + b > MASK else 0)
    if ((a ^ r) & (b ^ r)) >> 31:
        f |= V
    return f


def nzcv_sub(a, b):
    r = (a - b) & MASK
    f = (N if r >> 31 else 0) | (Z if r == 0 else 0) | (C if a >= b else 0)
    if ((a ^ b) & (a ^ r)) >> 31:
        f |= V
    return f


def s32(x):
    return x - (1 << 32) if x >> 31 else x


def test_loads(cpu):
    cpu.call("lab_loads", OUT)
    assert cpu.read_u32(OUT, 6) == [0x7F, 0x00FF00FF, 0xBEEF, 0xDEADBEEF, 0x12345678, 0xFFFFFFFF]


def test_literal_pool_and_movw_movt_encoding():
    d = disasm(ELF, "lab_loads")
    assert "movw" in d and "movt" in d
    assert any("ldr" in l and "[pc" in l for l in d.splitlines()), "LDR =const must become a PC-relative load"
    assert "12345678" in d.replace(" ", "")          # literal word visible in the pool


def test_endian(cpu):
    cpu.call("lab_endian", OUT, SCR)
    mem = bytes(cpu.uc.mem_read(SCR, 7))
    assert mem == bytes([0x44, 0x33, 0x22, 0x11, 0x01, 0x80, 0x80])      # little-endian layout
    assert cpu.read_u32(OUT, 7) == [0x44, 0x11, 0x3344, 0x1122, 0xFFFF8001, 0xFFFFFF80, 0x11223344]


@pytest.mark.parametrize("fn", ["lab_sum_post", "lab_sum_pre"])
@pytest.mark.parametrize("vals", [[], [7], [1, 2, 3, 4, 5], [0xFFFFFFFF, 2], list(range(100))])
def test_indexed_sums(cpu, fn, vals):
    cpu.write(ARR, struct.pack(f"<{len(vals)}I", *vals) if vals else b"")
    assert cpu.call(fn, ARR, len(vals)) == sum(vals) & MASK


def test_offset_does_not_write_back(cpu):
    cpu.write(ARR, struct.pack("<4I", 10, 20, 30, 40))
    assert cpu.call("lab_offset_third", ARR) == 30


@pytest.mark.parametrize("a,b", [(1, 1), (MASK, 1), (0x7FFFFFFF, 1), (0x80000000, 0x80000000), (0, 0), (0x12345678, 0x9ABCDEF0)])
def test_flags_add(cpu, a, b):
    assert cpu.call("lab_flags_add", a, b) & 0xF0000000 == nzcv_add(a, b)


@pytest.mark.parametrize("a,b", [(5, 3), (3, 5), (5, 5), (0x80000000, 1), (0, MASK), (0x7FFFFFFF, MASK)])
def test_flags_sub(cpu, a, b):
    assert cpu.call("lab_flags_sub", a, b) & 0xF0000000 == nzcv_sub(a, b)


@pytest.mark.parametrize("a,b", [(-5, 3), (7, -9), (-1, 1), (-2**31, 2**31 - 1), (4, 4)])
def test_signed_vs_unsigned_max(cpu, a, b):
    assert s32(cpu.call("lab_max", a, b)) == max(a, b)
    assert cpu.call("lab_umax", a, b) == max(a & MASK, b & MASK)


@pytest.mark.parametrize("x", [-42, 0, 17, -2**31 + 1])
def test_abs(cpu, x):
    assert s32(cpu.call("lab_abs", x)) == abs(x)


@pytest.mark.parametrize("x", [-1000, -1, 0, 1, 128, 255, 256, 10**6])
def test_clamp(cpu, x):
    assert cpu.call("lab_clamp_u8", x) == min(255, max(0, x))


def test_it_blocks_present():
    # objdump prints the condition LO under its synonym CC (carry clear)
    for fn, conds in [("lab_max", ("lt",)), ("lab_umax", ("lo", "cc")), ("lab_abs", ("mi",))]:
        d = disasm(ELF, fn)
        assert any(f"it\t{c}" in d for c in conds), fn


def test_subroutines(cpu):
    leaf = lambda x: (x * x + 1) & MASK  # noqa: E731
    assert cpu.call("lab_leaf", 9) == 82
    assert cpu.call("lab_nonleaf", 3) == leaf(3) + leaf(4)
    assert cpu.call("lab_nested", 3) == 2 * (leaf(3) + leaf(4))


@pytest.mark.parametrize("n", [0, 1, 5, 12])
def test_factorial_and_stack(cpu, n):
    import math
    assert cpu.call("lab_fact", n) == math.factorial(n) & MASK
    assert cpu.call("lab_stack_used", n) == 8 * max(n, 1)     # one 8-byte frame (r4, lr) per level


def test_bl_sets_lr_with_thumb_bit(cpu):
    assert cpu.call("lab_call_get_lr") == cpu.syms["lab_after_bl"] | 1


def test_leaf_uses_no_stack():
    d = disasm(ELF, "lab_leaf")
    assert "push" not in d and "bx\tlr" in d
    d2 = disasm(ELF, "lab_nonleaf")
    assert "push\t{r4, r5, lr}" in d2 and "pop\t{r4, r5, pc}" in d2
