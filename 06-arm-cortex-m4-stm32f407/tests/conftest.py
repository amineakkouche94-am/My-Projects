import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def build_firmware():
    """Build every firmware image once per test session (make is incremental)."""
    r = subprocess.run(["make", "-C", str(ROOT / "firmware"), "all"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
