"""Bit-true reference model of the distributed-arithmetic (DA) FIR filter.

Pure Python (standard library only) so the golden model never depends on a
third-party numeric package. The model mirrors the hardware algorithm step by
step and is checked against an independent direct-form convolution.

Filter (original coefficients, as stated on the project report (ENP)):
    A = [33, 85, -11, -19]      (integer coefficients, nominal scale 1/128)
    K = 4 taps, B = 6 input bits (two's complement, -32..31)

Hardware output:  y[n] = floor( sum_k A_k * x[n-k] / 2**(B-1) )   (i.e. >> 5)
"""
from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field
from typing import Iterable, List, Sequence

A: tuple[int, ...] = (33, 85, -11, -19)
K: int = len(A)
B: int = 6
ACC_WIDTH: int = 18
XMIN, XMAX = -(1 << (B - 1)), (1 << (B - 1)) - 1


def lut_value(address: int, coeffs: Sequence[int] = A) -> int:
    """DA LUT entry: sum of the coefficients whose address bit is 1 (bit k = tap k)."""
    if not 0 <= address < (1 << len(coeffs)):
        raise ValueError(f"address {address} out of range")
    return sum(c for k, c in enumerate(coeffs) if (address >> k) & 1)


def lut_table(coeffs: Sequence[int] = A) -> List[int]:
    return [lut_value(a, coeffs) for a in range(1 << len(coeffs))]


def check_sample(x: int) -> int:
    if not isinstance(x, int) or isinstance(x, bool):
        raise TypeError("samples must be int")
    if not XMIN <= x <= XMAX:
        raise ValueError(f"sample {x} outside two's-complement {B}-bit range [{XMIN}, {XMAX}]")
    return x


def bit_plane_address(taps: Sequence[int], b: int) -> int:
    """4-bit LUT address formed from bit b of every tap (two's complement)."""
    return sum(((taps[k] >> b) & 1) << k for k in range(len(taps)))


def da_output(taps: Sequence[int], coeffs: Sequence[int] = A, trace: list | None = None) -> int:
    """One output sample computed exactly like the RTL: LSB-first shift-accumulate.

    For b = 0..B-2:   S <- (S + LUT[addr_b]) >> 1   (arithmetic shift = floor)
    For b = B-1:      S <- S - LUT[addr_{B-1}]       (sign-bit plane)
    """
    s = 0
    for b in range(B - 1):
        addr = bit_plane_address(taps, b)
        s = s + lut_value(addr, coeffs)
        if trace is not None:
            trace.append(("add", b, addr, s))
        s >>= 1
        if trace is not None:
            trace.append(("shr", b, addr, s))
    addr = bit_plane_address(taps, B - 1)
    s = s - lut_value(addr, coeffs)
    if trace is not None:
        trace.append(("sub", B - 1, addr, s))
    return s


def direct_output(taps: Sequence[int], coeffs: Sequence[int] = A) -> int:
    """Independent reference: direct-form MAC followed by floor division by 2**(B-1)."""
    return sum(c * x for c, x in zip(coeffs, taps)) >> (B - 1)


@dataclass
class DAFilter:
    """Streaming filter with a K-deep delay line initialised to zero (reset state)."""

    coeffs: Sequence[int] = A
    taps: List[int] = field(default_factory=lambda: [0] * K)

    def reset(self) -> None:
        self.taps = [0] * len(self.coeffs)

    def push(self, x: int) -> int:
        check_sample(x)
        self.taps = [x] + self.taps[:-1]
        return da_output(self.taps, self.coeffs)


def filter_sequence(xs: Iterable[int], coeffs: Sequence[int] = A) -> List[int]:
    f = DAFilter(coeffs)
    return [f.push(x) for x in xs]


def frequency_response(f_norm: float, coeffs: Sequence[int] = A, scale: float = 128.0) -> complex:
    """H(e^{j 2 pi f}) of sum(c_k z^-k)/scale; f_norm in cycles/sample."""
    return sum(c * cmath.exp(-2j * math.pi * f_norm * k) for k, c in enumerate(coeffs)) / scale


def to_offset_binary(x: int) -> int:
    """Host-side UART coding used by the original script: byte = x + 32 (0..63)."""
    return check_sample(x) + (1 << (B - 1))


def from_offset_binary(byte: int) -> int:
    """FPGA-side decoding: invert bit 5 of the 6-bit field -> two's complement."""
    v = (byte & 0x3F) ^ 0x20
    return v - 64 if v & 0x20 else v


def output_range(coeffs: Sequence[int] = A) -> tuple[int, int]:
    lo = sum(c * (XMIN if c > 0 else XMAX) for c in coeffs) >> (B - 1)
    hi = sum(c * (XMAX if c > 0 else XMIN) for c in coeffs) >> (B - 1)
    return lo, hi
