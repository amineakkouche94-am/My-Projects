"""Vendored CMSIS headers must be byte-identical to the recorded upstream files."""
import hashlib

from elfutil import ROOT


def test_vendored_hashes():
    base = ROOT / "third_party"
    for line in (base / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        assert hashlib.sha256((base / name).read_bytes()).hexdigest() == digest, name
