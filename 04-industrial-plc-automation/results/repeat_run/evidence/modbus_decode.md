# Modbus TCP capture: modbus_estop.pcap

Captured with tcpdump on the loopback interface during scenario S06 (emergency stop) and decoded by tools/pcap_modbus.py. Real Modbus TCP frames between real processes.

- frames decoded: 324 over 3.9 s; unmatched responses: 0
- port 5502 (remote I/O station (slave, unit 1)): Read Discrete Inputs x39, Read Input Registers x39, Write Multiple Coils x39; exceptions 0; response time median 0.071 ms, max 0.421 ms (n=117)
- port 5020 (OpenPLC Modbus server (HMI side)): Read Holding Registers x45; exceptions 0; response time median 0.129 ms, max 2.378 ms (n=45)

E-stop first visible on the wire: `   2.048s  resp :5502 tid=  271 unit=1 Read Discrete Inputs bytes=1 bits=00111010`

First coil write with all process outputs off: `   2.149s  req  :5502 tid=  275 unit=1 Write Multiple Coils addr=0 count=6 bits=000011`

Wire-level reaction time (input frame to output frame): **101.3 ms**

## Excerpt

```
   1.955s  resp :5020 tid=  108 unit=1 Read Holding Registers values=[3, 11, 0, 0, 650, 275, 5, 95, 0, 451, 1, 1, 2, 65535, 300, 800]
   2.000s  req  :5020 tid=  109 unit=1 Read Holding Registers addr=1034 count=16
   2.000s  resp :5020 tid=  109 unit=1 Read Holding Registers values=[3, 11, 0, 0, 650, 275, 5, 95, 0, 453, 1, 1, 2, 65535, 300, 800]
   2.006s  req  :5020 tid=  110 unit=1 Read Holding Registers addr=1034 count=16
   2.006s  resp :5020 tid=  110 unit=1 Read Holding Registers values=[3, 11, 0, 0, 650, 275, 5, 95, 0, 453, 1, 1, 2, 65535, 300, 800]
   2.048s  req  :5502 tid=  271 unit=1 Read Discrete Inputs addr=0 count=8
   2.048s  resp :5502 tid=  271 unit=1 Read Discrete Inputs bytes=1 bits=00111010
   2.048s  req  :5502 tid=  272 unit=1 Write Multiple Coils addr=0 count=6 bits=101000
   2.048s  resp :5502 tid=  272 unit=1 Write Multiple Coils echo
   2.048s  req  :5502 tid=  273 unit=1 Read Input Registers addr=0 count=3
   2.048s  resp :5502 tid=  273 unit=1 Read Input Registers values=[14397, 8404, 94]
   2.056s  req  :5020 tid=  111 unit=1 Read Holding Registers addr=1034 count=16
   2.056s  resp :5020 tid=  111 unit=1 Read Holding Registers values=[9, 9, 1, 1, 650, 275, 48, 92, 16, 456, 1, 1, 3, 0, 300, 800]
   2.100s  req  :5020 tid=  112 unit=1 Read Holding Registers addr=1034 count=16
   2.100s  resp :5020 tid=  112 unit=1 Read Holding Registers values=[9, 9, 1, 1, 650, 275, 48, 92, 16, 458, 1, 1, 3, 0, 300, 800]
   2.149s  req  :5502 tid=  274 unit=1 Read Discrete Inputs addr=0 count=8
```
