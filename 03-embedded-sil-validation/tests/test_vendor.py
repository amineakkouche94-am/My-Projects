"""The controller core is vendored unmodified from P2 at tag tcu-core-v1.0.0."""
import hashlib
import re
from pathlib import Path

import pytest

from sil import tcu_ffi as ffi

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"


def _sums(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        out[name.strip()] = digest
    return out


def test_vendored_files_match_recorded_hashes():
    sums = _sums(VENDOR / "SHA256SUMS")
    files = sorted(str(p.relative_to(VENDOR)) for p in (VENDOR / "tcu_core").rglob("*") if p.is_file())
    assert sorted(sums) == files, "a vendored file was added or removed"
    for name, digest in sums.items():
        assert hashlib.sha256((VENDOR / name).read_bytes()).hexdigest() == digest, name


def test_version_file_header_and_library_agree():
    version = (VENDOR / "tcu_core" / "VERSION").read_text().strip()
    header = (VENDOR / "tcu_core" / "include" / "tcu.h").read_text()
    assert re.search(rf'#define TCU_API_VERSION\s+"{re.escape(version)}"', header)
    assert ffi.api_version(ffi.lib()) == version == "1.0.0"


def test_provenance_note_names_tag_and_source():
    note = (VENDOR / "VENDORED_FROM.md").read_text()
    assert "tcu-core-v1.0.0" in note and "02-virtual-stm32-control-unit/tcu_core" in note


SOURCE = ROOT.parent / "02-virtual-stm32-control-unit" / "tcu_core"


@pytest.mark.skipif(not SOURCE.is_dir(), reason="P2 source folder not next to this project")
def test_vendored_files_match_p2_source_byte_for_byte():
    vendored = sorted(p.relative_to(VENDOR / "tcu_core") for p in (VENDOR / "tcu_core").rglob("*") if p.is_file())
    source = sorted(p.relative_to(SOURCE) for p in SOURCE.rglob("*") if p.is_file())
    assert vendored == source
    for rel in vendored:
        assert (VENDOR / "tcu_core" / rel).read_bytes() == (SOURCE / rel).read_bytes(), rel


def test_p2_reference_logs_are_unchanged():
    data = ROOT / "tests" / "data"
    for name, digest in _sums(data / "SHA256SUMS").items():
        assert hashlib.sha256((data / name).read_bytes()).hexdigest() == digest, name
