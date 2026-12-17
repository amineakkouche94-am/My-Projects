"""Modbus TCP server of the I/O station: PDU semantics and interoperability with two independent clients."""
import asyncio
import shutil
import socket
import struct
import subprocess
import threading
import time

import pytest
from pymodbus.client import ModbusTcpClient

from sim.modbus_tcp import DataModel, ModbusTcpServer, process_pdu


def model():
    writes = []
    m = DataModel(coils=[False] * 6, discrete_inputs=[True, False, True, True, False, False, True, False],
                  holding=[0] * 4, input_regs=[12345, 7200, 9], on_write=lambda *a: writes.append(a))
    return m, writes


def test_read_discrete_inputs_packs_lsb_first():
    m, _ = model()
    assert process_pdu(m, bytes([2, 0, 0, 0, 8])) == bytes([2, 1, 0b01001101])


def test_read_input_registers():
    m, _ = model()
    assert process_pdu(m, struct.pack(">BHH", 4, 0, 3)) == bytes([4, 6]) + struct.pack(">3H", 12345, 7200, 9)


def test_write_multiple_coils_and_hook():
    m, writes = model()
    assert process_pdu(m, bytes([15, 0, 0, 0, 6, 1, 0b100101])) == bytes([15, 0, 0, 0, 6])
    assert m.coils == [True, False, True, False, False, True]
    assert writes == [("coils", 0, 6)]


def test_single_writes_and_holding_registers():
    m, writes = model()
    process_pdu(m, bytes([5, 0, 2, 0xFF, 0]))
    process_pdu(m, struct.pack(">BHH", 6, 1, 0xBEEF))
    assert m.coils[2] and m.holding[1] == 0xBEEF
    process_pdu(m, struct.pack(">BHHB2H", 16, 2, 2, 4, 7, 8))
    assert process_pdu(m, struct.pack(">BHH", 3, 0, 4)) == bytes([3, 8]) + struct.pack(">4H", 0, 0xBEEF, 7, 8)
    assert [w[0] for w in writes] == ["coils", "holding", "holding"]


@pytest.mark.parametrize("pdu,code", [
    (bytes([43, 0, 0]), 1),                             # unsupported function
    (struct.pack(">BHH", 4, 2, 2), 2),                  # beyond the 3 input registers
    (struct.pack(">BHH", 3, 0, 0), 3),                  # zero quantity
    (struct.pack(">BHH", 5, 0, 0x1234), 3),             # coil value must be 0x0000 or 0xFF00
    (bytes([15, 0, 0, 0, 6, 2, 0, 0]), 3),              # byte count inconsistent with quantity
])
def test_exceptions(pdu, code):
    m, writes = model()
    assert process_pdu(m, pdu) == bytes([pdu[0] | 0x80, code])
    assert m.exceptions[code] == 1 and not writes


@pytest.fixture
def server():
    m, _ = model()
    loop = asyncio.new_event_loop()
    srv = ModbusTcpServer(m, port=15502)
    ready = threading.Event()

    def run():
        asyncio.set_event_loop(loop)
        loop.run_until_complete(srv.start())
        ready.set()
        loop.run_forever()
    t = threading.Thread(target=run, daemon=True)
    t.start()
    ready.wait(5)
    yield m, srv, loop
    asyncio.run_coroutine_threadsafe(srv.stop(), loop).result(5)
    loop.call_soon_threadsafe(loop.stop)
    t.join(5)
    loop.close()


def test_pymodbus_client_interoperates(server):
    m, srv, _ = server
    c = ModbusTcpClient("127.0.0.1", port=15502)
    assert c.connect()
    assert c.read_discrete_inputs(0, count=8, device_id=1).bits[:8] == m.discrete_inputs
    assert c.read_input_registers(0, count=3, device_id=1).registers == [12345, 7200, 9]
    assert not c.write_coils(0, [True, True, False, False, True, False], device_id=1).isError()
    assert m.coils == [True, True, False, False, True, False]
    assert c.read_input_registers(5, count=1, device_id=1).isError()          # exception 02 surfaced
    c.close()


def test_wrong_unit_id_gets_gateway_exception(server):
    s = socket.create_connection(("127.0.0.1", 15502), timeout=2)
    s.sendall(struct.pack(">HHHBBHH", 7, 0, 6, 9, 4, 0, 1))
    resp = s.recv(64)
    s.close()
    assert resp == struct.pack(">HHHBBB", 7, 0, 3, 9, 0x84, 0x0B)


def test_link_down_refuses_connections(server):
    m, srv, loop = server
    asyncio.run_coroutine_threadsafe(srv.link_up(False), loop).result(5)
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", 15502), timeout=1).close()
    asyncio.run_coroutine_threadsafe(srv.link_up(True), loop).result(5)
    socket.create_connection(("127.0.0.1", 15502), timeout=1).close()


@pytest.mark.skipif(not shutil.which("mbpoll"), reason="mbpoll not installed")
def test_mbpoll_libmodbus_client_interoperates(server):
    r = subprocess.run(["mbpoll", "-m", "tcp", "-p", "15502", "-a", "1", "-t", "3", "-r", "1", "-c", "3", "-1",
                        "127.0.0.1"], capture_output=True, text=True, timeout=10)
    assert "[1]: \t12345" in r.stdout and "[3]: \t9" in r.stdout
    time.sleep(0.1)
