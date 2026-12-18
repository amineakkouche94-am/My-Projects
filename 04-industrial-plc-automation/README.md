# industrial-plc-automation: virtual commissioning of a two-tank transfer unit (IEC 61131-3, OpenPLC, Modbus TCP)

[![CI](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/04-industrial-plc-automation.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/04-industrial-plc-automation.yml)

A small PLC project carried from the functional specification to a recorded **virtual commissioning**. The
TT-100 unit has a feed tank, a transfer pump and a day tank. The control program is written in IEC 61131-3
**Structured Text and SFC**. It is compiled by MatIEC and runs in the **OpenPLC v3 runtime** (50 scans/s).
The runtime talks **Modbus TCP** to a simulated remote I/O station that carries the process model, and an HMI
client talks to the runtime. Eighteen test scenarios ran against the live runtime: low and high level, a frozen
transmitter, a broken wire, pump and valve failures, E-stop, conflicting operator commands, loss of
communication and a controller restart.

The program runs in the OpenPLC v3 runtime on Linux. The Modbus frames are real (captured with tcpdump); the
tanks, pump, valves and their faults are a process model with nine fault types ([process](docs/process.md)).

## Results (from `results/`, run 2026-12-07, then repeated twice)

| What | Result |
|---|---|
| Scenario campaign against the live runtime | **18/18 scenarios, 136/136 checks pass**; repeat run with the same code: 18/18, 136/136; third run with the final code (after a teardown fix in the test I/O station, F-8): 18/18, 136/136 |
| Process oracles (model truth) | dry-run time **0 s** and spilled volume **0 L** in every scenario |
| E-stop | PLC trip **0.11 s** after the press; pump power off **0.15 s** (bound 0.5 s); on the wire, input frame to "all outputs off" frame **101.9 ms** |
| Loss of PLC ↔ remote I/O link | PLC detects it in **1.01 s**; the station watchdog de-energises its outputs in **1.05 s** (bound 1.5 s); the trip stays latched |
| Controller power loss and restart | pump off **1.05 s** after the runtime is killed; after restart the unit stays stopped until the operator restarts it; transfer **7.51 s** after START |
| Device failures | overload **0.20 s**, LT-101 loop break **0.20 s**, no pump feedback **2.03 s**, XV-102 fails to open **3.03 s**, welded contactor **2.07 s**, frozen LT-201 (no level rise) **15.02 s** |
| Level control | T-201 fill stops at **80.28 %** (setpoint 80 %); overflow interlock stops at **95.27 %**; dry-run interlock at **9.82 %**; independent high-high switch catches a frozen transmitter at **95.28 %** |
| Modbus traffic during the E-stop (324 frames) | 0 exceptions, 0 unmatched responses; station response median **0.072 ms** |
| Unit and integration tests | **37 pytest tests pass** (process model, Modbus server, I/O station, pcap decoder, program consistency, MatIEC compile, HMI, three live scenarios); ruff clean |

The timeline is sampled at 10 Hz, so times are ±0.1 s. Each acceptance bound and how it was derived is in
[docs/verification-plan.md](docs/verification-plan.md). Timings in the two repeat runs differ from the first run by at most 0.1 s (one sample).

![HMI during the E-stop trip (screenshot of the live HMI)](results/hmi/hmi_03_estop_trip.png)
*The operator HMI during the E-stop trip: the trip is latched, the pump and XV-102 are off and the first-out alarm is
shown until RESET.*

| E-stop timing (100 ms samples, MATLAB/Octave) | Modbus TCP traffic of the same run (Wireshark) |
|---|---|
| ![S06 timing](docs/figures/octave_estop.png) | ![Wireshark](docs/figures/wireshark_estop.png) |

![OpenPLC runtime dashboard](docs/figures/openplc_dashboard.png)
*OpenPLC v3 running `plc/tt100.st`: the runtime log shows the link to the remote I/O station (RIO1) and the
Modbus TCP server for the HMI.*

## Findings ([details](docs/findings.md))

- **F-1. Upstream defect in the OpenPLC runtime (accept race).** `server.cpp` and `interactive_server.cpp` hand
  a stack array to `pthread_create`. When two clients connect within one 100 ms accept poll, both threads
  serve the second socket and the first client gets no answers. Reproduced on demand: without a gap, 20/20, 11/20
  and 10/20 requests answered; with a 0.35 s gap, 20/20 three times. The rig works around it with a
  connection gap; the upstream fix is to give each thread its own copy of the socket number.
- **F-2. Own design error, fixed.** The sequence returned to IDLE while XV-102 was still 90 % open, because
  "open limit switch lost" was taken to mean "closed". The close step now waits for the full stroke, and two
  checks confirm the valve position is 0.00.
- **F-5. Own design error, fixed.** ACK and the consumer commands gave the HMI no result code.
- **F-6. The OpenPLC Modbus master keeps stale inputs** when a slave is lost, with no quality bit. A
  heartbeat watchdog in the program turns that into a COMM trip.
- **F-7. Process limit.** A welded contactor is detected (2.07 s) but cannot be stopped by the PLC; a real
  design needs two contactors or safe torque off.
- **F-8. Test rig.** A connection accepted while the simulated I/O station was stopping could leave a socket open
  (found by running the tests with resource warnings as errors); fixed and checked by the third complete run.

## How it works

```text
 HMI (browser) ── HTTP ──► hmi/server.py ── Modbus TCP :5020 (FC03/FC06/FC16) ──► OpenPLC v3 runtime
                                                                                  tt100.st, task 20 ms
                                                                                        │ Modbus master, 100 ms
                                                                                        ▼ FC02 / FC04 / FC15
 test rig (tools/) ── inject faults, read model truth ──► sim/io_station.py :5502  (remote I/O + process model)
```

- **Program** (`plc/tt100.st`, 560 lines): `FB_AnalogIn` (4–20 mA with NAMUR fault limits), `FB_Discrepancy`;
  `PRG_Supervision` (communication watchdog, command handling with result codes, alarm latching and
  first-out); `PRG_Sequence` in SFC (IDLE → OPEN_VALVE → START_PUMP → TRANSFER → STOP_PUMP → CLOSE_VALVE);
  `PRG_Outputs` (interlocks IL1–IL6, manual mode, refill, consumer, safe state on trip).
- **Engineering documents:** [I/O list and tag list](docs/io-list.md), [alarm list](docs/alarms.md),
  [GRAFCET/SFC and state diagram](docs/grafcet.md),
  [communication setup](docs/architecture.md).
- **Remote I/O station** (`sim/`): a Modbus TCP server written for this project with 6 coils, 8 discrete
  inputs and 3 input registers (4–20 mA scaled), a module watchdog and a heartbeat. The process model has
  nine fault types (valve stuck open or closed, pump that does not start, overload, welded contactor, frozen
  or broken transmitter, broken switch wire, E-stop); the rig adds link loss and runtime power loss.
- **HMI** (`hmi/`): a grey mimic in the style of a high-performance HMI, with alarm summary, interlock chips,
  journal and a "PLC data stale" banner. The six screenshots in `results/hmi/` were taken by Playwright
  clicking the real buttons.
- **Scenarios** (`tools/scenarios.py`): each one starts the station, the runtime and the HMI client, injects
  faults at runtime, samples PLC status and model truth at 10 Hz, and checks the timeline against the
  requirements. Output per scenario: `timeline.csv`, `events.json`, `runtime.log`, `io_station.csv`,
  `outcome.json`.

## Reproduce

Needs Linux, Python ≥ 3.10 with pymodbus 3.16.3, pytest and Matplotlib, and the OpenPLC v3 runtime built at the
pinned commit (`tools/build_openplc.sh` clones and builds it; the install script needs root). tcpdump, Node.js
with Playwright, and XeLaTeX are optional. Without the built runtime, the 4 tests that need it (MatIEC compile
and the three live scenarios) are skipped, not failed: a fresh clone gives 33 passed, 4 skipped.

```bash
tools/build_openplc.sh
```

```bash
./reproduce.sh
```

That runs lint, the tests, the 18 scenarios (about 6 minutes, real time), the packet capture, the HMI
screenshots, the figures, the manifest and the report. One scenario:

```bash
python3 scripts/run_scenarios.py --no-build --out /tmp/tt100 S06_estop
```

## Folder map

```text
plc/        tt100.st (IEC 61131-3 ST + SFC), mbconfig.cfg (Modbus master configuration)
sim/        process model, Modbus TCP server, remote I/O station
tools/      OpenPLC build and runtime control, test rig, 18 scenarios, pcap decoder
hmi/        HMI server (Modbus client + HTTP) and page
scripts/    run_scenarios, hmi_screenshots, accept-race reproduction, figures, manifest
tests/      37 tests
results/    per-scenario logs, summary, repeat_run/, final_code_run/, HMI screenshots, pcap and decode, MANIFEST
docs/       requirements, process, I/O list, alarms, GRAFCET, architecture, findings, design decisions,
            verification plan, design limits, figures
report/     commissioning-style LaTeX report (main.pdf)
```

## Documents

[Requirements](docs/requirements.md) · [Process](docs/process.md) · [I/O list](docs/io-list.md) ·
[Alarms](docs/alarms.md) · [GRAFCET](docs/grafcet.md) · [Architecture](docs/architecture.md) ·
[Findings](docs/findings.md) · [Design decisions](docs/design-decisions.md) ·
[Verification plan](docs/verification-plan.md) · [Design limits](docs/limitations.md) ·
[Report (PDF)](report/main.pdf)

## Licence

MIT for the code and documents of this project. See [LICENSE](LICENSE). OpenPLC v3 (GPL-3.0) is **not**
included: `tools/build_openplc.sh` fetches it at commit `b5d41356dab4aeadca0dd7ca64ba542f870b595d`. The program
runs in it as user code.
