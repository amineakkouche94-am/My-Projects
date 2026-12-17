# Modbus TCP capture: modbus_estop.pcap

Captured with tcpdump on the loopback interface during scenario S06 (emergency stop) and decoded by tools/pcap_modbus.py. Real Modbus TCP frames between real processes.

- frames decoded: 252 over 2.95 s; unmatched responses: 0
- port 5502 (remote I/O station (slave, unit 1)): Read Discrete Inputs x30, Read Input Registers x30, Write Multiple Coils x30; exceptions 0; response time median 0.126 ms, max 1.59 ms (n=90)
- port 5020 (OpenPLC Modbus server (HMI side)): Read Holding Registers x36; exceptions 0; response time median 0.106 ms, max 0.246 ms (n=36)

E-stop first visible on the wire: `   1.520s  resp :5502 tid=  277 unit=1 Read Discrete Inputs bytes=1 bits=00111010`

First coil write with all process outputs off: `   1.621s  req  :5502 tid=  281 unit=1 Write Multiple Coils addr=0 count=6 bits=000011`

Wire-level reaction time (input frame to output frame): **101.3 ms**

## Excerpt

```
   1.432s  resp :5020 tid=  110 unit=1 Read Holding Registers values=[3, 11, 0, 0, 648, 278, 5, 95, 0, 462, 1, 1, 3, 65535, 300, 800]
   1.450s  req  :5020 tid=  111 unit=1 Read Holding Registers addr=1034 count=16
   1.450s  resp :5020 tid=  111 unit=1 Read Holding Registers values=[3, 11, 0, 0, 646, 280, 5, 95, 0, 463, 1, 1, 3, 65535, 300, 800]
   1.483s  req  :5020 tid=  112 unit=1 Read Holding Registers addr=1034 count=16
   1.483s  resp :5020 tid=  112 unit=1 Read Holding Registers values=[3, 11, 0, 0, 646, 280, 5, 95, 0, 465, 1, 1, 3, 65535, 300, 800]
   1.519s  req  :5502 tid=  277 unit=1 Read Discrete Inputs addr=0 count=8
   1.520s  resp :5502 tid=  277 unit=1 Read Discrete Inputs bytes=1 bits=00111010
   1.520s  req  :5502 tid=  278 unit=1 Write Multiple Coils addr=0 count=6 bits=101000
   1.520s  resp :5502 tid=  278 unit=1 Write Multiple Coils echo
   1.520s  req  :5502 tid=  279 unit=1 Read Input Registers addr=0 count=3
   1.520s  resp :5502 tid=  279 unit=1 Read Input Registers values=[14344, 8484, 96]
   1.534s  req  :5020 tid=  113 unit=1 Read Holding Registers addr=1034 count=16
   1.534s  resp :5020 tid=  113 unit=1 Read Holding Registers values=[3, 11, 0, 0, 646, 280, 5, 95, 0, 467, 1, 1, 3, 65535, 300, 800]
   1.550s  req  :5020 tid=  114 unit=1 Read Holding Registers addr=1034 count=16
   1.550s  resp :5020 tid=  114 unit=1 Read Holding Registers values=[9, 9, 1, 1, 646, 280, 48, 92, 16, 468, 1, 1, 3, 0, 300, 800]
   1.584s  req  :5020 tid=  115 unit=1 Read Holding Registers addr=1034 count=16
```
