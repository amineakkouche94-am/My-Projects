#!/usr/bin/env python3
"""Static check of constraints/basys3.xdc against the top-level entity and Digilent's master XDC.

Checks: (1) every bit of every top_level port is constrained exactly once;
(2) no package pin is used twice; (3) every pin/IOSTANDARD equals the Digilent
master assignment for the same port name (pwm_out is mapped to JA[0] = J1);
(4) a 10 ns clock constraint exists on clk. Exit code 0 only if all checks pass.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINE = re.compile(r"PACKAGE_PIN\s+(\w+)\s+IOSTANDARD\s+(\w+)\s*\}\s*\[get_ports\s+\{?\s*([A-Za-z0-9_]+(?:\[\d+\])?)\s*\}?\s*\]")
ALIASES = {"pwm_out": "JA[0]"}       # project port -> Digilent master port name


def parse_xdc(path: Path, commented_ok: bool) -> list[tuple[str, str, str]]:
    out = []
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if line.startswith("#"):
            if not commented_ok:
                continue
            line = line.lstrip("#").strip()
        m = LINE.search(line)
        if m:
            out.append((m.group(3), m.group(1), m.group(2)))
    return out


def top_ports(vhd: Path) -> list[str]:
    text = vhd.read_text()
    ent = re.search(r"entity\s+top_level\s+is(.*?)end\s+entity", text, re.S | re.I).group(1)
    port_block = ent[ent.lower().index("port"):]
    bits = []
    for m in re.finditer(r"(\w+)\s*:\s*(in|out)\s+(std_logic_vector\((\d+)\s+downto\s+(\d+)\)|std_logic)", port_block, re.I):
        name = m.group(1)
        if m.group(4) is None:
            bits.append(name)
        else:
            hi, lo = int(m.group(4)), int(m.group(5))
            bits += [f"{name}[{i}]" for i in range(lo, hi + 1)]
    return bits


def main() -> int:
    proj = parse_xdc(ROOT / "constraints" / "basys3.xdc", commented_ok=False)
    master = {p: (pin, std) for p, pin, std in parse_xdc(ROOT / "constraints" / "third_party" / "Basys-3-Master.xdc", commented_ok=True)}
    ports = top_ports(ROOT / "rtl" / "top_level.vhd")
    errors = []
    names = [p for p, _, _ in proj]
    for p in ports:
        if names.count(p) != 1:
            errors.append(f"port bit {p} constrained {names.count(p)} times")
    for p in names:
        if p not in ports:
            errors.append(f"constraint for unknown port {p}")
    pins = [pin for _, pin, _ in proj]
    for pin in set(pins):
        if pins.count(pin) > 1:
            errors.append(f"package pin {pin} used {pins.count(pin)} times")
    for p, pin, std in proj:
        ref = master.get(ALIASES.get(p, p))
        if ref is None:
            errors.append(f"{p}: not found in Digilent master")
        elif ref != (pin, std):
            errors.append(f"{p}: {pin}/{std} differs from Digilent master {ref[0]}/{ref[1]}")
    xdc_text = (ROOT / "constraints" / "basys3.xdc").read_text()
    if not re.search(r"create_clock\s.*-period\s+10\.0*\s.*get_ports\s+clk", xdc_text):
        errors.append("missing 10 ns create_clock on clk")
    print(f"top_level port bits: {len(ports)}; constrained: {len(proj)}; master entries: {len(master)}")
    for e in errors:
        print("ERROR", e)
    print("XDC_CHECK", "PASS" if not errors else f"FAIL ({len(errors)} errors)")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
