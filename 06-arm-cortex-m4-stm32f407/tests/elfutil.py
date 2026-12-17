"""Small helpers around the GNU binutils (no third-party ELF library needed)."""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "build" / "fw"
CROSS = "arm-none-eabi-"


def symbols(elf: Path) -> dict[str, int]:
    out = subprocess.run([CROSS + "nm", str(elf)], capture_output=True, text=True, check=True).stdout
    syms = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)
    return syms


def sections(elf: Path) -> dict[str, tuple[int, int]]:
    """name -> (address, size) from `size -A`."""
    out = subprocess.run([CROSS + "size", "-A", "-d", str(elf)], capture_output=True, text=True, check=True).stdout
    res = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0].startswith("."):
            res[parts[0]] = (int(parts[2]), int(parts[1]))
    return res


def flash_image(elf: Path, tmp: Path) -> bytes:
    """Binary image of everything loaded in flash (vector table, code, rodata, .data LMA)."""
    out = tmp / (elf.stem + ".bin")
    subprocess.run([CROSS + "objcopy", "-O", "binary", "--remove-section=.heap", "--remove-section=.stack",
                    "--remove-section=.bss", "--remove-section=.data", "--remove-section=.ccmram", str(elf), str(out)],
                   check=True)
    return out.read_bytes()


def disasm(elf: Path, symbol: str) -> str:
    out = subprocess.run([CROSS + "objdump", "-d", f"--disassemble={symbol}", str(elf)],
                         capture_output=True, text=True, check=True).stdout
    return out
