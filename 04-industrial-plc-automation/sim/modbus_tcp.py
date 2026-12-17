"""Minimal Modbus TCP server (asyncio, standard library only) for the simulated remote I/O station.

Implements the Modbus Application Protocol v1.1b3 subset a remote I/O module needs:
FC01 read coils, FC02 read discrete inputs, FC03 read holding registers, FC04 read input registers,
FC05 write single coil, FC06 write single register, FC15 write multiple coils, FC16 write multiple
registers, with exception responses 01 (illegal function), 02 (illegal data address), 03 (illegal data
value) and 0B (gateway target failed to respond, wrong unit id).

Written here because the station needs a write hook (module watchdog) and link control (communication
loss tests); interoperability is checked against three independent clients: the OpenPLC runtime's
libmodbus master, the libmodbus-based mbpoll tool and the pymodbus client (tests/test_modbus_tcp.py).
"""
from __future__ import annotations

import asyncio
import struct
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_READ_BITS = 2000
MAX_READ_REGS = 125
MAX_WRITE_BITS = 1968
MAX_WRITE_REGS = 123


@dataclass
class DataModel:
    coils: list[bool]
    discrete_inputs: list[bool]
    holding: list[int]
    input_regs: list[int]
    on_write: Callable[[str, int, int], None] | None = None   # (table, address, count)
    requests: Counter = field(default_factory=Counter)        # function code -> count
    exceptions: Counter = field(default_factory=Counter)      # exception code -> count


class ModbusError(Exception):
    def __init__(self, code: int):
        super().__init__(code)
        self.code = code


def _pack_bits(bits: list[bool]) -> bytes:
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            out[i // 8] |= 1 << (i % 8)
    return bytes(out)


def _unpack_bits(data: bytes, count: int) -> list[bool]:
    return [bool(data[i // 8] >> (i % 8) & 1) for i in range(count)]


def process_pdu(model: DataModel, pdu: bytes) -> bytes:
    """Execute one request PDU and return the response PDU (exception PDUs included)."""
    if not pdu:
        raise ModbusError(1)
    fc = pdu[0]
    model.requests[fc] += 1
    try:
        return _dispatch(model, fc, pdu)
    except ModbusError as e:
        model.exceptions[e.code] += 1
        return bytes([fc | 0x80, e.code])
    except (struct.error, IndexError):
        model.exceptions[3] += 1
        return bytes([fc | 0x80, 3])


def _check_range(table: list, addr: int, count: int, limit: int) -> None:
    if not 1 <= count <= limit:
        raise ModbusError(3)
    if addr + count > len(table):
        raise ModbusError(2)


def _dispatch(m: DataModel, fc: int, pdu: bytes) -> bytes:
    if fc in (1, 2):
        addr, count = struct.unpack(">HH", pdu[1:5])
        table = m.coils if fc == 1 else m.discrete_inputs
        _check_range(table, addr, count, MAX_READ_BITS)
        data = _pack_bits(table[addr:addr + count])
        return bytes([fc, len(data)]) + data
    if fc in (3, 4):
        addr, count = struct.unpack(">HH", pdu[1:5])
        table = m.holding if fc == 3 else m.input_regs
        _check_range(table, addr, count, MAX_READ_REGS)
        values = [v & 0xFFFF for v in table[addr:addr + count]]
        return bytes([fc, 2 * count]) + struct.pack(f">{count}H", *values)
    if fc == 5:
        addr, value = struct.unpack(">HH", pdu[1:5])
        if value not in (0x0000, 0xFF00):
            raise ModbusError(3)
        _check_range(m.coils, addr, 1, 1)
        m.coils[addr] = value == 0xFF00
        if m.on_write:
            m.on_write("coils", addr, 1)
        return pdu[:5]
    if fc == 6:
        addr, value = struct.unpack(">HH", pdu[1:5])
        _check_range(m.holding, addr, 1, 1)
        m.holding[addr] = value
        if m.on_write:
            m.on_write("holding", addr, 1)
        return pdu[:5]
    if fc == 15:
        addr, count, nbytes = struct.unpack(">HHB", pdu[1:6])
        if nbytes != (count + 7) // 8 or len(pdu) != 6 + nbytes:
            raise ModbusError(3)
        _check_range(m.coils, addr, count, MAX_WRITE_BITS)
        m.coils[addr:addr + count] = _unpack_bits(pdu[6:], count)
        if m.on_write:
            m.on_write("coils", addr, count)
        return pdu[:5]
    if fc == 16:
        addr, count, nbytes = struct.unpack(">HHB", pdu[1:6])
        if nbytes != 2 * count or len(pdu) != 6 + nbytes:
            raise ModbusError(3)
        _check_range(m.holding, addr, count, MAX_WRITE_REGS)
        m.holding[addr:addr + count] = list(struct.unpack(f">{count}H", pdu[6:6 + nbytes]))
        if m.on_write:
            m.on_write("holding", addr, count)
        return pdu[:5]
    raise ModbusError(1)


class ModbusTcpServer:
    """asyncio server; `link_up(False)` closes the listener and every connection (communication loss)."""

    def __init__(self, model: DataModel, host: str = "127.0.0.1", port: int = 5502, unit_id: int = 1):
        self.model, self.host, self.port, self.unit_id = model, host, port, unit_id
        self._server: asyncio.base_events.Server | None = None
        self._writers: set[asyncio.StreamWriter] = set()
        self.connections = 0

    async def start(self) -> None:
        if self._server is None:
            self._server = await asyncio.start_server(self._client, self.host, self.port, reuse_address=True)

    async def stop(self) -> None:
        if self._server is not None:
            for _ in range(3):                 # finish accepts already in progress (transport set up in a task)
                await asyncio.sleep(0)
            self._server.close()
            for _ in range(3):                 # ... and let their handlers register their writers
                await asyncio.sleep(0)
            writers = list(self._writers)
            for w in writers:
                w.close()
            for w in writers:                  # let the transports finish closing before the loop may stop
                try:
                    await asyncio.wait_for(w.wait_closed(), 1.0)
                except (TimeoutError, ConnectionError):
                    pass
            await self._server.wait_closed()
            self._server = None

    async def link_up(self, up: bool) -> None:
        await (self.start() if up else self.stop())

    @property
    def is_up(self) -> bool:
        return self._server is not None

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._writers.add(writer)
        self.connections += 1
        try:
            while True:
                header = await reader.readexactly(7)
                tid, pid, length, unit = struct.unpack(">HHHB", header)
                if pid != 0 or not 2 <= length <= 254:
                    break                                  # not Modbus: drop the connection
                pdu = await reader.readexactly(length - 1)
                if unit not in (self.unit_id, 0xFF):
                    resp = bytes([pdu[0] | 0x80, 0x0B])
                    self.model.exceptions[0x0B] += 1
                else:
                    resp = process_pdu(self.model, pdu)
                writer.write(struct.pack(">HHHB", tid, 0, len(resp) + 1, unit) + resp)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            self._writers.discard(writer)
            writer.close()
