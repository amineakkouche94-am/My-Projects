"""Make the package importable when the tests run outside colcon (plain pytest on the host)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
