# Architecture and communication setup

```mermaid
flowchart LR
    subgraph host["one Linux host (all real processes, loopback network)"]
        subgraph plc["OpenPLC v3 runtime (core/openplc)"]
            prog["tt100.st compiled by MatIEC<br/>task Main 20 ms:<br/>Supervision (ST), Sequence (SFC), Outputs (ST)"]
            master["Modbus TCP master<br/>poll 100 ms, timeout 1 s"]
            server["Modbus TCP server :5020<br/>%MW0.. = HR 1024.."]
            inter["interactive server :43628<br/>start_modbus / quit / runtime_logs"]
        end
        subgraph rio["Remote I/O station (sim/io_station.py)"]
            slave["Modbus TCP slave :5502, unit 1<br/>8 DI, 3 IR, 6 coils"]
            wd["module watchdog 1 s<br/>heartbeat 100 ms"]
            model["process model sim/process.py<br/>+ fault injection"]
        end
        hmi["HMI server hmi/server.py<br/>Modbus client, HTTP :8080"]
        browser["browser (Chromium)<br/>hmi/static/index.html"]
        rig["test rig tools/rig.py<br/>HMI-side client + recorder"]
        cap["tcpdump on lo<br/>(evidence)"]
    end
    master -- "FC02 / FC15 / FC04" --> slave
    hmi -- "FC03 / FC06 / FC16" --> server
    rig -- "FC03 / FC06 / FC16" --> server
    browser -- "HTTP JSON" --> hmi
    slave --- wd --- model
    rig -. "inject faults, link up/down, kill runtime" .-> model
```

## Components

| Component | Implementation | Role |
|---|---|---|
| PLC runtime | OpenPLC v3, commit `b5d41356dab4aeadca0dd7ca64ba542f870b595d`, MatIEC `iec2c` ("matiec version 0.1"), built with `./install.sh docker` | executes the IEC 61131-3 program, Modbus master and server |
| PLC program | `plc/tt100.st`: 2 function blocks, 3 programs (ST, SFC, ST), 1 configuration | control, sequence, interlocks, alarms |
| Master configuration | `plc/mbconfig.cfg` (OpenPLC "slave devices" file) | remote I/O station map |
| Remote I/O station | `sim/io_station.py`, `sim/modbus_tcp.py` (asyncio, standard library) | field side: Modbus slave, watchdog, heartbeat, process model |
| HMI | `hmi/server.py` + `hmi/static/index.html` | operator screens, commands, alarm summary |
| Test rig and scenarios | `tools/rig.py`, `tools/scenarios.py`, `scripts/run_scenarios.py` | virtual commissioning, evidence |
| Evidence decoder | `tools/pcap_modbus.py` | decodes the tcpdump capture |

## Communication setup

| Link | Protocol | Endpoint | Function codes | Cycle | Failure behaviour |
|---|---|---|---|---|---|
| PLC -> remote I/O | Modbus TCP, unit 1 | 127.0.0.1:5502 | FC02 (DI 0..7), FC15 (coils 0..5), FC04 (IR 0..2) | 100 ms + transaction time | master logs the error, closes and reconnects every poll; inputs keep their last value, so the PLC watches the heartbeat (1 s) |
| HMI -> PLC | Modbus TCP | 127.0.0.1:5020 | FC03 (%MW10..25), FC06 (%MW0, %MW1, %MW20), FC16 (%MW2..3) | 250 ms (HMI), 100 ms (rig) | HMI marks data stale after 2 s; the process is not affected |
| runtime control | OpenPLC interactive protocol (text) | 127.0.0.1:43628 | `start_modbus(5020)`, `quit()`, `runtime_logs()` | on demand | - |

Two independent watchdogs cover the I/O link, one on each side: the PLC trips when the station heartbeat
freezes, and the station de-energises its outputs when the master stops writing coils. Either side alone
reaches the safe state; S07 and S08 measure both (about 1.0 s each against a 1.5 s bound).

## Security note

Modbus TCP has no authentication or encryption. Everything here listens on the loopback interface only
(the OpenPLC Modbus server binds all interfaces, so it must not run on a shared network without a
firewall). A real installation would segment the control network (zones and conduits in the sense of
IEC 62443) and keep the HMI on a separate, filtered segment. No such measures are implemented or claimed.
