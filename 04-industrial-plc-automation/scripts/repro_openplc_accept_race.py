"""Reproduce finding F-1: two TCP connections accepted in the same OpenPLC accept poll share one thread.

Starts the runtime (no I/O station needed), then opens a probe connection and, without the quiet gap the
test rig normally keeps, a client connection; sends 20 FC03 requests on the client connection and counts the
answered ones. Repeats the same with a 0.35 s gap. Output: results/evidence/accept_race_repro.txt.
"""
from __future__ import annotations

import socket
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.runtime import Runtime  # noqa: E402


def trial(gap_s: float) -> tuple[int, int]:
    probe = socket.create_connection(("127.0.0.1", 5020))
    probe.close()
    time.sleep(gap_s)
    s = socket.create_connection(("127.0.0.1", 5020))
    s.settimeout(0.5)
    ok = 0
    for tid in range(1, 21):
        s.sendall(struct.pack(">HHHBBHH", tid, 0, 6, 1, 3, 1034, 4))
        try:
            resp = s.recv(256)
            ok += len(resp) >= 9 and struct.unpack(">H", resp[:2])[0] == tid
        except TimeoutError:
            pass
    s.close()
    time.sleep(0.5)
    return ok, 20


def main() -> int:
    out = ROOT / "results" / "evidence" / "accept_race_repro.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = ["OpenPLC v3 accept race (finding F-1): answered requests out of 20 on the second connection", ""]
    rt = Runtime(ROOT / "results" / "evidence" / "accept_race_runtime.log").start()
    try:
        for gap in (0.0, 0.0, 0.0, 0.35, 0.35, 0.35):
            ok, n = trial(gap)
            lines.append(f"gap {gap:.2f} s between probe and client connection: {ok}/{n} answered")
    finally:
        rt.stop()
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
