"""Operator commands typed on QEMU's serial port reach the firmware through the emulated USART2
receiver (RXNE polling) and are answered on the transmit side. Timing between the bytes and the
virtual clock is not deterministic here, so only the responses are checked, not their timestamps."""
from __future__ import annotations

import os
import selectors
import subprocess
import time

import tcu_log
from conftest import ROOT, qemu_command, requires_qemu


class Session:
    def __init__(self):
        self.p = subprocess.Popen(qemu_command("interactive"), cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.sel = selectors.DefaultSelector()
        self.sel.register(self.p.stdout, selectors.EVENT_READ)
        self.buf = b""
        self.transcript: list[str] = []

    def read_until(self, predicate, timeout=20.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            while b"\r\n" in self.buf:
                line, self.buf = self.buf.split(b"\r\n", 1)
                text = line.decode("ascii")
                item = tcu_log.parse_frame(text)
                self.transcript.append(text)
                if predicate(item):
                    return item
            for _key, _ in self.sel.select(timeout=0.2):
                chunk = os.read(self.p.stdout.fileno(), 65536)
                if not chunk:
                    raise EOFError("QEMU exited")
                self.buf += chunk
        raise TimeoutError("expected frame not received")

    def send(self, line: str):
        self.p.stdin.write(line.encode("ascii") + b"\n")
        self.p.stdin.flush()

    def close(self):
        self.p.kill()
        self.p.wait(timeout=10)


def is_cmd(name, result):
    return lambda f: isinstance(f, tcu_log.Event) and f.kind == "CMD" and f.args == (name, result)


@requires_qemu
def test_commands_over_emulated_usart2():
    s = Session()
    try:
        s.read_until(lambda f: isinstance(f, tcu_log.Event) and f.kind == "STATE" and f.args == ("INIT", "IDLE"))
        s.send("START")
        s.read_until(is_cmd("START", "OK"))
        s.read_until(lambda f: isinstance(f, tcu_log.Event) and f.kind == "STATE" and f.args == ("IDLE", "RUN"))
        s.send("SP 50.5")
        s.read_until(is_cmd("SP", "OK"))
        s.send("SP 99")
        s.read_until(is_cmd("SP", "REJ_RANGE"))
        s.send("hello")
        s.read_until(is_cmd("LINE", "UNKNOWN"))
        s.send("STATUS")
        s.read_until(is_cmd("STATUS", "OK"))
        frame = s.read_until(lambda f: isinstance(f, tcu_log.Telemetry))
        assert frame.setpoint_c == 50.5 and frame.state == "RUN"
        s.send("STOP")
        s.read_until(is_cmd("STOP", "OK"))
    finally:
        s.close()
        (ROOT / "results" / "qemu").mkdir(parents=True, exist_ok=True)
        (ROOT / "results" / "qemu" / "interactive_transcript.txt").write_text(
            "Frames received while START, SP 50.5, SP 99, hello, STATUS, STOP were typed on QEMU's USART2.\n"
            "Timestamps are virtual and depend on when the host delivered the bytes (not deterministic).\n"
            + "\n".join(s.transcript) + "\n")
