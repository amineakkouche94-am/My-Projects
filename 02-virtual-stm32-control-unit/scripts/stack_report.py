#!/usr/bin/env python3
"""Stack usage: per-function frames from GCC -fstack-usage (.su files of both firmware images) and the
measured high-water mark of every QEMU run (stack painting in firmware/main_qemu.c).
Writes results/stack_usage.md. Static frames are not a worst-case call-chain bound."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tcu_log  # noqa: E402

FW = ROOT / "build" / "fw"


def frames(prefix):
    out = []
    for su in sorted(FW.glob(f"{prefix}-*.su")):
        for line in su.read_text().splitlines():
            loc, size, kind = line.rsplit("\t", 2)
            out.append((int(size), loc.rsplit(":", 1)[-1], su.name.split("-", 1)[1].replace(".su", ".c"), kind))
    return sorted(out, reverse=True)


def main():
    md = ["# Stack usage", "", "Static frames: GCC `-fstack-usage` (arm-none-eabi-gcc, -O2). Measured: high-water "
          "mark of the 2048-byte main stack after each QEMU scenario (pattern 0xA5A5A5A5 painted at start-up, "
          "includes exception frames).", ""]
    for prefix, title in (("su_qemu", "QEMU image (tcu_qemu.elf)"), ("su_f407", "STM32F407 image (tcu_f407.elf)")):
        fr = frames(prefix)
        md += [f"## {title}: 10 largest frames", "", "| Bytes | Function | File | Kind |", "|---|---|---|---|"]
        md += [f"| {s} | `{fn}` | {f} | {k} |" for s, fn, f, k in fr[:10]]
        dyn = [x for x in fr if x[3] != "static"]
        md += ["", f"Functions with non-static frames: {len(dyn)}" + (f" ({', '.join(x[1] for x in dyn)})" if dyn else ""), ""]
    md += ["## Measured high-water mark per QEMU scenario", "", "| Scenario | Used [B] | Size [B] |", "|---|---|---|"]
    for f in sorted((ROOT / "results" / "qemu").glob("*.semihost.txt")):
        s = tcu_log.parse_summary(f.read_text())
        md.append(f"| {s['scenario']} | {s['stack_used']} | {s['stack_size']} |")
    (ROOT / "results" / "stack_usage.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
