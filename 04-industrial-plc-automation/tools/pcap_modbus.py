"""Decode a libpcap capture of Modbus TCP traffic (standard library only).

Used on the capture taken by tcpdump during the emergency-stop scenario: it proves that real Modbus frames
were exchanged (function codes, transaction pairing, response times) and finds the frames in which the
E-stop input changed and the PLC answered by switching the coils off.

    python3 -m tools.pcap_modbus results/evidence/modbus_estop.pcap results/evidence
"""
from __future__ import annotations

import json
import statistics
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

FC_NAMES = {1: "Read Coils", 2: "Read Discrete Inputs", 3: "Read Holding Registers", 4: "Read Input Registers",
            5: "Write Single Coil", 6: "Write Single Register", 15: "Write Multiple Coils",
            16: "Write Multiple Registers"}
SERVERS = {5502: "remote I/O station (slave, unit 1)", 5020: "OpenPLC Modbus server (HMI side)"}


def read_pcap(path: Path):
    data = path.read_bytes()
    magic = data[:4]
    if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
        endian = "<"
    elif magic in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
        endian = ">"
    else:
        raise ValueError("not a libpcap file")
    nano = magic in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
    linktype = struct.unpack(endian + "I", data[20:24])[0]
    off = 24
    while off + 16 <= len(data):
        ts_s, ts_f, incl, _orig = struct.unpack(endian + "IIII", data[off:off + 16])
        off += 16
        yield ts_s + ts_f / (1e9 if nano else 1e6), linktype, data[off:off + incl]
        off += incl


def tcp_payload(linktype: int, frame: bytes):
    if linktype == 1:                    # Ethernet
        if struct.unpack(">H", frame[12:14])[0] != 0x0800:
            return None
        ip = frame[14:]
    elif linktype == 113:                # Linux cooked v1
        ip = frame[16:]
    elif linktype == 276:                # Linux cooked v2
        ip = frame[20:]
    elif linktype == 0:                  # BSD loopback
        ip = frame[4:]
    else:
        return None
    if not ip or ip[0] >> 4 != 4 or ip[9] != 6:
        return None
    ihl = (ip[0] & 0x0F) * 4
    total = struct.unpack(">H", ip[2:4])[0]
    tcp = ip[ihl:total]
    sport, dport = struct.unpack(">HH", tcp[:4])
    doff = (tcp[12] >> 4) * 4
    return sport, dport, tcp[doff:]


def decode(path: Path) -> dict:
    buffers: dict[tuple[int, int], bytearray] = defaultdict(bytearray)
    frames = []
    t0 = None
    for ts, lt, raw in read_pcap(path):
        p = tcp_payload(lt, raw)
        if p is None:
            continue
        t0 = ts if t0 is None else t0
        sport, dport, payload = p
        if not payload:
            continue
        key = (sport, dport)
        buf = buffers[key]
        buf.extend(payload)
        while len(buf) >= 7:
            tid, pid, length, unit = struct.unpack(">HHHB", buf[:7])
            if pid != 0 or length < 2:
                buf.clear()
                break
            if len(buf) < 6 + length:
                break
            pdu = bytes(buf[7:6 + length])
            del buf[:6 + length]
            server = dport if dport in SERVERS else sport
            frames.append({"t": ts - t0, "dir": "req" if dport in SERVERS else "resp", "server": server,
                           "client_port": sport if dport in SERVERS else dport, "tid": tid, "unit": unit, "pdu": pdu})
    return {"frames": frames, "duration_s": frames[-1]["t"] - frames[0]["t"] if frames else 0.0}


def describe(f: dict) -> str:
    pdu = f["pdu"]
    fc = pdu[0]
    base = f"{f['t']:8.3f}s  {f['dir']:4s} :{f['server']} tid={f['tid']:5d} unit={f['unit']} "
    if fc & 0x80:
        return base + f"EXCEPTION fc={fc & 0x7F} code={pdu[1]}"
    name = FC_NAMES.get(fc, f"fc{fc}")
    if f["dir"] == "req":
        if fc in (1, 2, 3, 4):
            a, c = struct.unpack(">HH", pdu[1:5])
            return base + f"{name} addr={a} count={c}"
        if fc in (5, 6):
            a, v = struct.unpack(">HH", pdu[1:5])
            return base + f"{name} addr={a} value=0x{v:04X}"
        if fc == 15:
            a, c, n = struct.unpack(">HHB", pdu[1:6])
            bits = "".join(str(pdu[6 + i // 8] >> (i % 8) & 1) for i in range(c))
            return base + f"{name} addr={a} count={c} bits={bits}"
        if fc == 16:
            a, c, n = struct.unpack(">HHB", pdu[1:6])
            vals = struct.unpack(f">{c}H", pdu[6:6 + 2 * c])
            return base + f"{name} addr={a} values={list(vals)}"
    else:
        if fc in (1, 2):
            n = pdu[1]
            bits = "".join(str(pdu[2 + i // 8] >> (i % 8) & 1) for i in range(8 * n))
            return base + f"{name} bytes={n} bits={bits}"
        if fc in (3, 4):
            n = pdu[1]
            vals = struct.unpack(f">{n // 2}H", pdu[2:2 + n])
            return base + f"{name} values={list(vals)}"
        if fc in (5, 6, 15, 16):
            return base + f"{name} echo"
    return base + name


def analyse(path: Path) -> dict:
    d = decode(path)
    frames = d["frames"]
    counts = Counter((f["server"], f["dir"], f["pdu"][0]) for f in frames)
    pending = {}
    lat = defaultdict(list)
    unmatched = 0
    for f in frames:
        k = (f["server"], f["client_port"], f["tid"])
        if f["dir"] == "req":
            pending[k] = f
        elif k in pending:
            lat[f["server"]].append(1000 * (f["t"] - pending.pop(k)["t"]))
        else:
            unmatched += 1
    # E-stop: first FC02 response from the station with ES_OK (bit 0) = 0 after a 1
    es_frame = coil_frame = None
    prev = None
    for f in frames:
        if f["server"] == 5502 and f["dir"] == "resp" and f["pdu"][0] == 2:
            es = f["pdu"][2] & 1
            if prev == 1 and es == 0 and es_frame is None:
                es_frame = f
            prev = es
        if es_frame and coil_frame is None and f["server"] == 5502 and f["dir"] == "req" and f["pdu"][0] == 15 \
                and f["t"] > es_frame["t"] and not f["pdu"][6] & 0x0F:
            coil_frame = f
    out = {
        "file": path.name, "frames": len(frames), "duration_s": round(d["duration_s"], 3),
        "by_server": {str(s): {"role": SERVERS[s],
                               "requests": {FC_NAMES.get(fc, str(fc)): n for (sv, dr, fc), n in sorted(counts.items())
                                            if sv == s and dr == "req"},
                               "exceptions": sum(n for (sv, dr, fc), n in counts.items()
                                                 if sv == s and dr == "resp" and fc & 0x80),
                               "response_ms": ({"n": len(lat[s]), "median": round(statistics.median(lat[s]), 3),
                                                "max": round(max(lat[s]), 3)} if lat[s] else None)}
                      for s in SERVERS},
        "unmatched_responses": unmatched,
        "estop_seen_in_frame": describe(es_frame) if es_frame else None,
        "coils_off_frame": describe(coil_frame) if coil_frame else None,
        "estop_to_coils_off_ms": round(1000 * (coil_frame["t"] - es_frame["t"]), 1) if es_frame and coil_frame
        else None,
    }
    # a short excerpt around the E-stop for the report
    if es_frame:
        idx = frames.index(es_frame)
        out["excerpt"] = [describe(f) for f in frames[max(0, idx - 6):idx + 10]]
    else:
        out["excerpt"] = [describe(f) for f in frames[:16]]
    return out


def write_report(pcap: Path, out_dir: Path) -> dict:
    a = analyse(pcap)
    (out_dir / "modbus_decode.json").write_text(json.dumps(a, indent=1), encoding="utf-8")
    lines = [f"# Modbus TCP capture: {a['file']}", "",
             "Captured with tcpdump on the loopback interface during scenario S06 (emergency stop) and decoded "
             "by tools/pcap_modbus.py. Real Modbus TCP frames between real processes.", "",
             f"- frames decoded: {a['frames']} over {a['duration_s']} s; unmatched responses: "
             f"{a['unmatched_responses']}"]
    for s, v in a["by_server"].items():
        reqs = ", ".join(f"{k} x{n}" for k, n in v["requests"].items()) or "none"
        rt = v["response_ms"]
        lines.append(f"- port {s} ({v['role']}): {reqs}; exceptions {v['exceptions']}; response time median "
                     f"{rt['median']} ms, max {rt['max']} ms (n={rt['n']})" if rt else f"- port {s}: {reqs}")
    lines += ["", f"E-stop first visible on the wire: `{a['estop_seen_in_frame']}`", "",
              f"First coil write with all process outputs off: `{a['coils_off_frame']}`", "",
              f"Wire-level reaction time (input frame to output frame): **{a['estop_to_coils_off_ms']} ms**", "",
              "## Excerpt", "", "```", *a["excerpt"], "```", ""]
    (out_dir / "modbus_decode.md").write_text("\n".join(lines), encoding="utf-8")
    return a


if __name__ == "__main__":
    print(json.dumps(write_report(Path(sys.argv[1]), Path(sys.argv[2])), indent=1))
