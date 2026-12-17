"""Build and drive the OpenPLC v3 runtime headlessly (no web UI).

The runtime is located through OPENPLC_DIR (default: third_party/OpenPLC_v3, created by
tools/build_openplc.sh). Build = MatIEC (iec2c) translates the IEC 61131-3 program to C, then g++ links it
with the OpenPLC core into webserver/core/openplc, exactly what the OpenPLC web UI does on "upload program".

Run = start core/openplc from the webserver directory (it reads mbconfig.cfg there and becomes a Modbus TCP
master of the remote I/O station), then send start_modbus(PORT) on its interactive server (TCP 43628) so the
HMI can reach %MW0.. through holding registers 1024.. .
"""
from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTERACTIVE_PORT = 43628
PLC_MODBUS_PORT = 5020


def openplc_dir() -> Path:
    return Path(os.environ.get("OPENPLC_DIR", ROOT / "third_party" / "OpenPLC_v3")).resolve()


def webserver_dir() -> Path:
    return openplc_dir() / "webserver"


def runtime_available() -> bool:
    return (webserver_dir() / "core" / "openplc").exists() and (webserver_dir() / "iec2c").exists()


def build(st_file: Path = ROOT / "plc" / "tt100.st", log: Path | None = None) -> str:
    """Compile the PLC program with OpenPLC's own script; returns the build log (raises on failure)."""
    ws = webserver_dir()
    shutil.copyfile(st_file, ws / "st_files" / st_file.name)
    r = subprocess.run(["./scripts/compile_program.sh", st_file.name], cwd=ws, capture_output=True, text=True,
                       timeout=600)
    out = r.stdout + r.stderr
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(out, encoding="utf-8")
    if "Compilation finished successfully!" not in out:
        raise RuntimeError("OpenPLC compilation failed:\n" + out[-3000:])
    return out


# OpenPLC's TCP servers hand a pointer to a stack array to each connection thread (server.cpp,
# interactive_server.cpp). Two connections accepted in the same 100 ms accept poll can therefore end up
# served by ONE thread, which then answers some requests twice and others never (docs/findings.md F-1).
# Every connection made here is followed by a quiet gap longer than one accept poll.
ACCEPT_GAP_S = 0.35


def _wait_port(port: int, timeout: float, host: str = "127.0.0.1") -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            with socket.create_connection((host, port), timeout=0.3):
                time.sleep(ACCEPT_GAP_S)
                return True
        except OSError:
            time.sleep(0.05)
    return False


def _port_open(port: int) -> bool:
    """Is something listening? (only used while no runtime should be up, so no accept race)"""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.2):
            return True
    except OSError:
        return False


def interactive(cmd: str, timeout: float = 3.0) -> str:
    """Send one interactive-server command (e.g. 'start_modbus(5020)') and return the reply."""
    with socket.create_connection(("127.0.0.1", INTERACTIVE_PORT), timeout=timeout) as s:
        s.sendall(cmd.encode() + b"\n")
        chunks = []
        s.settimeout(0.5)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                data = s.recv(65536)
            except TimeoutError:
                if chunks:
                    break
                continue
            if not data:
                break
            chunks.append(data)
    time.sleep(ACCEPT_GAP_S)
    return b"".join(chunks).decode(errors="replace")


class Runtime:
    """One OpenPLC runtime process. stdout/stderr go to `log_path`."""

    def __init__(self, log_path: Path, mbconfig: Path = ROOT / "plc" / "mbconfig.cfg",
                 modbus_port: int = PLC_MODBUS_PORT):
        self.log_path, self.mbconfig, self.modbus_port = log_path, mbconfig, modbus_port
        self.proc: subprocess.Popen | None = None
        self._fh = None
        self.started_at = 0.0

    def start(self) -> Runtime:
        ws = webserver_dir()
        if _port_open(INTERACTIVE_PORT):
            raise RuntimeError("another OpenPLC runtime already listens on 43628")
        shutil.copyfile(self.mbconfig, ws / "mbconfig.cfg")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.log_path, "ab")
        # line-buffered stdout so the evidence log is complete even after a SIGKILL
        cmd = (["stdbuf", "-oL", "-eL"] if shutil.which("stdbuf") else []) + ["./core/openplc"]
        self.proc = subprocess.Popen(cmd, cwd=ws, stdout=self._fh, stderr=subprocess.STDOUT,
                                     start_new_session=True)
        self.started_at = time.monotonic()
        if not _wait_port(INTERACTIVE_PORT, 10):
            self.kill()
            raise RuntimeError("OpenPLC interactive server did not come up")
        reply = interactive(f"start_modbus({self.modbus_port})")
        if "OK" not in reply or not _wait_port(self.modbus_port, 5):
            self.kill()
            raise RuntimeError(f"Modbus server did not start: {reply!r}")
        return self

    def logs(self) -> str:
        return interactive("runtime_logs()")

    def stop(self) -> None:
        """Orderly stop through the interactive server (quit())."""
        if self.proc and self.proc.poll() is None:
            try:
                interactive("quit()", timeout=2)
                self.proc.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                self.kill()
        self._close()

    def kill(self) -> None:
        """Abrupt stop (SIGKILL): models a controller power loss."""
        if self.proc and self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGKILL)
            self.proc.wait(5)
        self._close()

    def _close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None
        # the interactive and Modbus sockets must be free before a restart
        end = time.monotonic() + 5
        while time.monotonic() < end and (_port_open(INTERACTIVE_PORT) or _port_open(self.modbus_port)):
            time.sleep(0.1)

    def __enter__(self) -> Runtime:
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()


def runtime_version() -> dict:
    """Identify the runtime actually used (recorded in results/environment.json)."""
    d = openplc_dir()
    info = {"openplc_dir_name": d.name}
    try:
        info["openplc_commit"] = subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True,
                                                text=True, timeout=10).stdout.strip()
    except OSError:
        info["openplc_commit"] = "unknown"
    try:
        r = subprocess.run(["./iec2c", "-v"], cwd=webserver_dir(), capture_output=True, text=True, timeout=10)
        info["matiec"] = (r.stdout + r.stderr).strip().splitlines()[0] if (r.stdout + r.stderr).strip() else "unknown"
    except OSError:
        info["matiec"] = "unknown"
    return info
