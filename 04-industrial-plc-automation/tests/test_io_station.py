"""Remote I/O station: heartbeat, module watchdog and link control, over real Modbus TCP."""
import time

from pymodbus.client import ModbusTcpClient

from sim.io_station import StationThread


def test_heartbeat_watchdog_and_link():
    st = StationThread(port=15503).start()
    try:
        c = ModbusTcpClient("127.0.0.1", port=15503)
        assert c.connect()
        hb1 = c.read_input_registers(2, count=1, device_id=1).registers[0]
        time.sleep(0.55)
        hb2 = c.read_input_registers(2, count=1, device_id=1).registers[0]
        assert 4 <= (hb2 - hb1) % 65536 <= 7                         # +1 per 100 ms

        # outputs follow the master only while it keeps writing (module watchdog 1 s)
        for _ in range(5):
            c.write_coils(0, [False, True, False, False, False, False], device_id=1)
            time.sleep(0.1)
        assert st.snapshot()["coils"]["XV101_OPEN"] and not st.snapshot()["watchdog"]
        time.sleep(1.4)                                                 # master silent
        snap = st.snapshot()
        assert snap["watchdog"] and not snap["coils"]["XV101_OPEN"]
        assert c.read_coils(0, count=6, device_id=1).bits[1]           # the register keeps the request
        c.close()

        st.set_link(False)
        c2 = ModbusTcpClient("127.0.0.1", port=15503, retries=0, timeout=0.5)
        assert not c2.connect()
        st.set_link(True)
        assert c2.connect()
        c2.close()
        events = [e for _, e in st.station.events]
        assert "module watchdog: outputs de-energised" in events and "link down (station unreachable)" in events
    finally:
        st.stop()
