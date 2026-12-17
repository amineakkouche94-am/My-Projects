import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def built_library():
    """Build build/libtcu_sil.so once per session (set SIL_SKIP_BUILD=1 to use an existing build)."""
    if os.environ.get("SIL_SKIP_BUILD") != "1":
        subprocess.run(["make", "-s", "lib"], cwd=ROOT, check=True)
    lib = ROOT / "build" / "libtcu_sil.so"
    assert lib.exists()
    return lib
