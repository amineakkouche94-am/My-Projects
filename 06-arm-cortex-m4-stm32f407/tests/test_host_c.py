"""Compile and run the host unit tests of periph_calc with sanitizers."""
import subprocess

from elfutil import ROOT


def test_host_unit_tests(tmp_path):
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O1", "-g", "-fsanitize=address,undefined",
                    "-I", str(ROOT / "host/src"), str(ROOT / "host/src/periph_calc.c"),
                    str(ROOT / "host/tests/test_periph_calc.c"), "-o", str(exe)], check=True)
    p = subprocess.run([str(exe)], capture_output=True, text=True)
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "host_tests.txt").write_text(p.stdout)
    assert p.returncode == 0 and "HOST_RESULT PASS" in p.stdout
