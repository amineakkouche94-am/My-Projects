#!/usr/bin/env python3
"""Write report/generated_numbers.tex from the result files, so the report never quotes a number by hand."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
syn = (ROOT / "results" / "synth" / "SYNTH_SUMMARY.md").read_text()
get = lambda k: int(re.search(rf"- {k}: (\d+)", syn).group(1)) if re.search(rf"- {k}: (\d+)", syn) else 0  # noqa: E731
lut = sum(get(f"LUT{i}") for i in range(1, 7))
ff = get("FDRE") + get("FDSE") + get("FDCE") + get("FDPE")
full = ROOT / "results" / "sim" / "tb_da_exhaustive_full.log"
quick = ROOT / "results" / "sim" / "tb_da_exhaustive.log"
if full.exists() and "TB_PASS" in full.read_text() and "all 16777216" in full.read_text():
    m = re.search(r"samples=(\d+) mismatches=(\d+)", full.read_text())
    exh = rf"all \num{{{m.group(1)}}} tap combinations bit-exact ({m.group(2)} mismatches)"
elif quick.exists() and "TB_PASS" in quick.read_text():
    m = re.search(r"samples=(\d+) mismatches=(\d+)", quick.read_text())
    exh = rf"quick mode: first \num{{{m.group(1)}}} windows bit-exact; full run pending"
else:
    exh = "not run"
out = [rf"\newcommand{{\XcLut}}{{{lut}}}", rf"\newcommand{{\XcFf}}{{{ff}}}",
       rf"\newcommand{{\XcCarry}}{{{get('CARRY4')}}}", rf"\newcommand{{\XcRam}}{{{get('RAM64M')}}}",
       rf"\newcommand{{\ExhaustiveResult}}{{{exh}}}"]
(ROOT / "report" / "generated_numbers.tex").write_text("\n".join(out) + "\n")
print("\n".join(out))
