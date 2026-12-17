"""Parser for the Thermal Control Unit UART stream (host simulation and QEMU USART2 output).

Frame format (see tcu_core/include/tcu_protocol.h):  $<payload>*<XX>\\r\\n, XX = XOR of payload bytes.
    TCU,<t_ms>,<state>,<T_raw>,<T_filt>,<SP>,<duty %>,<latched hex>,<active hex>
    EVT,<t_ms>,<kind>,<arg1>[,<arg2>]
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FRAME_RE = re.compile(r"^\$([^*$]*)\*([0-9A-F]{2})$")

FAULT_BITS = {
    0x01: "SENSOR_LOW",
    0x02: "SENSOR_HIGH",
    0x04: "STALE",
    0x08: "OVERTEMP",
    0x10: "RATE",
    0x20: "NO_RESPONSE",
}


class FrameError(ValueError):
    """A line that is not a well-formed frame or has a wrong checksum."""


def checksum(payload: str) -> int:
    x = 0
    for ch in payload.encode("ascii"):
        x ^= ch
    return x


@dataclass(frozen=True)
class Telemetry:
    t_ms: int
    state: str
    temp_raw_c: float
    temp_filt_c: float
    setpoint_c: float
    duty_pct: float
    latched: int
    active: int


@dataclass(frozen=True)
class Event:
    t_ms: int
    kind: str
    args: tuple[str, ...]


@dataclass
class Log:
    telemetry: list[Telemetry] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    raw_lines: int = 0

    def events_of(self, kind: str) -> list[Event]:
        return [e for e in self.events if e.kind == kind]

    def first_event(self, kind: str, *args: str) -> Event | None:
        for e in self.events:
            if e.kind == kind and e.args[: len(args)] == args:
                return e
        return None

    def state_sequence(self) -> list[str]:
        seq = ["INIT"]
        for e in self.events_of("STATE"):
            seq.append(e.args[1])
        return seq

    def telemetry_between(self, t0_ms: int, t1_ms: int) -> list[Telemetry]:
        return [r for r in self.telemetry if t0_ms <= r.t_ms <= t1_ms]


def parse_frame(line: str) -> Telemetry | Event:
    m = FRAME_RE.match(line)
    if not m:
        raise FrameError(f"not a frame: {line!r}")
    payload, cs = m.group(1), int(m.group(2), 16)
    if checksum(payload) != cs:
        raise FrameError(f"checksum mismatch ({checksum(payload):02X} != {cs:02X}): {line!r}")
    fields = payload.split(",")
    if fields[0] == "TCU":
        if len(fields) != 9:
            raise FrameError(f"TCU frame with {len(fields)} fields: {line!r}")
        return Telemetry(int(fields[1]), fields[2], float(fields[3]), float(fields[4]), float(fields[5]),
                         float(fields[6]), int(fields[7], 16), int(fields[8], 16))
    if fields[0] == "EVT":
        if len(fields) < 4:
            raise FrameError(f"EVT frame with {len(fields)} fields: {line!r}")
        return Event(int(fields[1]), fields[2], tuple(fields[3:]))
    raise FrameError(f"unknown frame type {fields[0]!r}")


def parse_stream(text: str) -> Log:
    """Parse a whole UART capture. Every line must be a valid frame terminated by CR LF."""
    log = Log()
    if text and not text.endswith("\r\n"):
        raise FrameError("stream does not end with CR LF")
    for line in text.split("\r\n")[:-1] if text else []:
        log.raw_lines += 1
        item = parse_frame(line)
        if isinstance(item, Telemetry):
            log.telemetry.append(item)
        else:
            log.events.append(item)
    return log


def fault_names(mask: int) -> list[str]:
    return [name for bit, name in FAULT_BITS.items() if mask & bit]


def parse_summary(stderr: str) -> dict[str, str]:
    """Key=value pairs of the QEMU image's semihosting SUMMARY line."""
    for line in stderr.splitlines():
        if line.startswith("SUMMARY "):
            return dict(item.split("=", 1) for item in line.split()[1:])
    raise ValueError("no SUMMARY line")
