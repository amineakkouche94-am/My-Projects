# Design limits and next steps

| ID | Design limit | Next step |
|---|---|---|
| L-1 | The IEC 61131-3 program runs in the OpenPLC v3 runtime on a general-purpose Linux host (real-time priority, no real-time kernel). Scan rate 50 scans/s, measured from the heartbeat. | Port to the target PLC (Siemens S7-1200/1500 with TIA Portal, or a CODESYS controller); the ST and SFC code uses standard IEC 61131-3 constructs. Qualify scan time and jitter on the target. |
| L-2 | The tanks, pump, valves and their faults are the process model of `sim/process.py`: linear valves, constant pump flow, no hydraulic dynamics. | On a real unit: loop checks of every I/O point, then the same 18 acceptance scenarios with real wiring. |
| L-3 | The protective functions (E-stop chain, interlocks IL1–IL6) are implemented in the standard PLC program. | Hazard and risk analysis; implement the functions that need a safety rating in a safety PLC or safety relay (IEC 61508 / IEC 62061 / ISO 13849). |
| L-4 | Single pump contactor: a welded contactor is detected (2.07 s) but cannot be stopped by the PLC (S17). | Two contactors in series, or a drive with safe torque off, monitored by the E-stop circuit. |
| L-5 | XV-101 stuck **open** would overflow T-101 (no upstream isolation valve; IL4 cannot act on a stuck valve). | Add a second isolation valve or a mains-side shut-off on high-high level. |
| L-6 | Languages used: ST and textual SFC. The GRAFCET/SFC diagrams in `docs/` are documentation views. | Ladder (LD) and FBD versions of the interlocks in the OpenPLC Editor or TIA Portal. |
| L-7 | Modbus TCP has no authentication or encryption; the OpenPLC Modbus server binds all interfaces; everything runs on the loopback interface. | Network segmentation and access control (IEC 62443 zones and conduits); bind the PLC server to one interface. |
| L-8 | Timing figures come from one host and three complete runs, with 100 ms timeline resolution. | The acceptance bounds absorb the resolution (`docs/verification-plan.md`). |
| L-9 | The HMI has an alarm summary, interlock chips, a journal and a stale-data banner; no user management, audit trail, alarm shelving or historian. | Add them in a SCADA package (e.g. WinCC, Ignition) for a production HMI. |
| L-10 | OpenPLC accept race (F-1) is worked around in the test rig with a connection gap. | Report upstream with the reproduction script; the fix gives each server thread its own copy of the socket number. |
| L-11 | The CI integration job builds OpenPLC from the pinned commit, then runs the tests and the 18 scenarios (about 6 minutes of real time). | The unit job (lint and 33 tests) gives fast feedback on every push. |
| L-12 | Packet capture needs tcpdump with CAP_NET_RAW; the HMI screenshots need Node.js with Playwright and Chromium. | `reproduce.sh` skips them when unavailable; the scenario checks do not depend on them. |
