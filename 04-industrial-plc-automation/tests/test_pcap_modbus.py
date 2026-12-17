"""pcap decoder on a synthetic capture with known Modbus frames."""
import struct

from tools.pcap_modbus import analyse


def frame(sport, dport, payload, seq=1):
    tcp = struct.pack(">HHIIBBHHH", sport, dport, seq, 0, 5 << 4, 0x18, 65535, 0, 0) + payload
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(tcp), 0, 0, 64, 6, 0, bytes([127, 0, 0, 1]),
                     bytes([127, 0, 0, 1])) + tcp
    return b"\x00" * 12 + b"\x08\x00" + ip


def mbap(tid, pdu):
    return struct.pack(">HHHB", tid, 0, len(pdu) + 1, 1) + pdu


def test_decodes_estop_and_coil_reaction(tmp_path):
    pkts = [
        (0.000, frame(40000, 5502, mbap(1, bytes([2, 0, 0, 0, 8])))),
        (0.001, frame(5502, 40000, mbap(1, bytes([2, 1, 0b01011101])))),          # ES_OK = 1
        (0.100, frame(40000, 5502, mbap(2, bytes([2, 0, 0, 0, 8])))),
        (0.101, frame(5502, 40000, mbap(2, bytes([2, 1, 0b01011100])))),          # ES_OK = 0
        (0.102, frame(40000, 5502, mbap(3, bytes([15, 0, 0, 0, 6, 1, 0b000101])))),  # still old outputs
        (0.103, frame(5502, 40000, mbap(3, bytes([15, 0, 0, 0, 6])))),
        (0.200, frame(40000, 5502, mbap(4, bytes([15, 0, 0, 0, 6, 1, 0b110000])))),  # horn + beacon only
        (0.201, frame(5502, 40000, mbap(4, bytes([15, 0, 0, 0, 6])))),
    ]
    data = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for t, f in pkts:
        data += struct.pack("<IIII", int(t), int(round((t % 1) * 1e6)), len(f), len(f)) + f
    p = tmp_path / "x.pcap"
    p.write_bytes(data)
    a = analyse(p)
    assert a["frames"] == 8 and a["unmatched_responses"] == 0
    assert a["by_server"]["5502"]["requests"] == {"Read Discrete Inputs": 2, "Write Multiple Coils": 2}
    assert "tid=    2" in a["estop_seen_in_frame"]
    assert "bits=000011" in a["coils_off_frame"]
    assert a["estop_to_coils_off_ms"] == 99.0
