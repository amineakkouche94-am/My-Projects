"""Unicorn-based Cortex-M4 executor used to call firmware functions directly (architecture-level tests).

Unicorn emulates the Thumb-2 instruction set of the Cortex-M4 (UC_MODE_MCLASS); it does not model the
STM32 peripherals, the NVIC or exceptions. Peripheral accesses can be redirected to Python models."""
from __future__ import annotations

from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn import arm_const as A

from elfutil import flash_image, symbols

FLASH, SRAM, PERIPH = 0x08000000, 0x20000000, 0x40000000
RET = 0x08000000 + 0x000FFF00          # return address inside mapped flash, never executed


class CortexM:
    def __init__(self, elf: Path, tmp: Path, periph_model=None):
        self.syms = symbols(elf)
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        try:
            self.uc.ctl_set_cpu_model(A.UC_CPU_ARM_CORTEX_M4)
        except Exception:      # older Unicorn: default M-class model
            pass
        self.uc.mem_map(FLASH, 1024 * 1024)
        self.uc.mem_map(SRAM, 128 * 1024)
        self.uc.mem_write(FLASH, flash_image(elf, tmp))
        if periph_model is not None:
            self.uc.mem_map(PERIPH, 0x20000000)
            self.uc.hook_add(UC_HOOK_MEM_WRITE, periph_model.on_write, begin=PERIPH, end=PERIPH + 0x1FFFFFFF)
            self.uc.hook_add(UC_HOOK_MEM_READ, periph_model.on_read, begin=PERIPH, end=PERIPH + 0x1FFFFFFF)
        self.sp_top = SRAM + 128 * 1024

    def call(self, name: str, *args: int, count: int = 2_000_000) -> int:
        regs = [A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3]
        for r, v in zip(regs, args):
            self.uc.reg_write(r, v & 0xFFFFFFFF)
        self.uc.reg_write(A.UC_ARM_REG_SP, self.sp_top)
        self.uc.reg_write(A.UC_ARM_REG_LR, RET | 1)
        self.uc.emu_start(self.syms[name] | 1, RET, count=count)
        assert self.uc.reg_read(A.UC_ARM_REG_PC) == RET, f"{name} did not return"
        assert self.uc.reg_read(A.UC_ARM_REG_SP) == self.sp_top, f"{name} did not restore SP"
        return self.uc.reg_read(A.UC_ARM_REG_R0)

    def read_u32(self, addr: int, n: int = 1) -> list[int]:
        data = self.uc.mem_read(addr, 4 * n)
        return [int.from_bytes(data[4 * i:4 * i + 4], "little") for i in range(n)]

    def write(self, addr: int, data: bytes) -> None:
        self.uc.mem_write(addr, data)
