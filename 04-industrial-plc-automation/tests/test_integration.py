"""Short scenarios against the real OpenPLC runtime (the full set: scripts/run_scenarios.py)."""
import pytest

from tools.runtime import runtime_available
from tools.scenarios import SCENARIOS, run_scenario

pytestmark = [pytest.mark.integration,
              pytest.mark.skipif(not runtime_available(), reason="OpenPLC runtime not built")]
QUICK = ("S05_operator_commands", "S09_pump_no_start", "S15_lt101_wire_break")


@pytest.mark.parametrize("name", QUICK)
def test_scenario(name, tmp_path):
    _, title, fn, params = next(s for s in SCENARIOS if s[0] == name)
    o = run_scenario(name, title, fn, params, tmp_path)
    failed = [f"{c.cid} {c.text}: {c.observed}" for c in o.checks if not c.passed]
    assert not o.error, o.error
    assert o.checks and not failed, failed
