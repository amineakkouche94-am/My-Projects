"""Deterministic test-signal generators shared by the vector generator and the plots."""
from __future__ import annotations

import math
import random
from typing import Dict, List

from .da_model import XMAX, XMIN

FS_HZ = 1000.0  # sample rate assumed by the original host script


def quantise(v: float) -> int:
    return max(XMIN, min(XMAX, int(round(v))))


def impulse(n: int = 12, amp: int = 31) -> List[int]:
    return [amp] + [0] * (n - 1)


def step(n: int = 12, amp: int = 31) -> List[int]:
    return [amp] * n


def dc(n: int = 8, level: int = -32) -> List[int]:
    return [level] * n


def boundary(n: int = 16) -> List[int]:
    return [XMAX if i % 2 == 0 else XMIN for i in range(n)]


def two_tone(n: int = 200, a1: float = 20.0, f1: float = 30.0, a2: float = 8.0, f2: float = 400.0) -> List[int]:
    """30 Hz + 400 Hz mixture of the original script (amplitudes 20 and 8, fs = 1 kHz)."""
    return [quantise(a1 * math.sin(2 * math.pi * f1 * i / FS_HZ) + a2 * math.sin(2 * math.pi * f2 * i / FS_HZ)) for i in range(n)]


def sine(n: int, f_hz: float, amp: float = 31.0) -> List[int]:
    return [quantise(amp * math.sin(2 * math.pi * f_hz * i / FS_HZ)) for i in range(n)]


def uniform_random(n: int = 5000, seed: int = 2027) -> List[int]:
    rng = random.Random(seed)
    return [rng.randint(XMIN, XMAX) for _ in range(n)]


def all_sequences() -> Dict[str, List[int]]:
    return {
        "impulse": impulse(),
        "step": step(),
        "dc_neg": dc(),
        "boundary": boundary(),
        "two_tone": two_tone(),
        "random": uniform_random(),
    }
