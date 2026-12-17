"""Interoperability check: read the PLC status words from the OpenPLC Modbus server with mbpoll (libmodbus).

Starts the remote I/O station and the runtime (program already built), waits until the program has published
its status, then runs mbpoll twice against TCP 5020: once for %MW10..%MW25 (holding registers 1034..1049,
0-based) and once for the heartbeat alone, 1 s apart, to show the value moving. Writes
results/evidence/mbpoll_plc_server.txt. Real Modbus TCP between real processes.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sim.io_station import StationThread  # noqa: E402
from tools.rig import STATUS_FIELDS  # noqa: E402
from tools.runtime import ACCEPT_GAP_S, Runtime, runtime_available  # noqa: E402

OUT = ROOT / "results" / "evidence" / "mbpoll_plc_server.txt"


def mbpoll(ref: int, count: int) -> str:
    cmd = ["mbpoll", "-m", "tcp", "-p", "5020", "-a", "1", "-t", "4", "-0", "-r", str(ref), "-c", str(count),
           "-1", "127.0.0.1"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False)
    time.sleep(ACCEPT_GAP_S)                # finding F-1: never two connections inside one accept poll
    return "$ " + " ".join(cmd) + "\n" + r.stdout.strip() + f"\n(exit code {r.returncode})\n"


def main() -> int:
    if not (shutil.which("mbpoll") and runtime_available()):
        print("mbpoll or the OpenPLC runtime is not available")
        return 1
    log = ROOT / "results" / "evidence" / "mbpoll_runtime.log"
    log.unlink(missing_ok=True)
    station = StationThread(port=5502).start()
    try:
        with Runtime(log):
            time.sleep(3.0)                 # first scans, communication watchdog armed
            first = mbpoll(1034, len(STATUS_FIELDS))
            time.sleep(1.0)
            second = mbpoll(1043, 1)
    finally:
        station.stop()
    names = ", ".join(f"[{1034 + i}] {n}" for i, n in enumerate(STATUS_FIELDS))
    OUT.write_text(
        "mbpoll 1.0 (libmodbus) reading the OpenPLC v3 Modbus server (HMI side, TCP 5020).\n"
        "Holding register 1024 + n is %MWn; -0 means 0-based PDU addresses.\n"
        f"Status words: {names}\n\n" + first + "\n" + second)
    print(OUT.read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
