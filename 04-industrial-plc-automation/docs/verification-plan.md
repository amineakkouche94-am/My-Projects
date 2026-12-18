# Verification plan (virtual site-acceptance test)

Everything here is a **virtual commissioning** of the PLC program against a simulated plant. The PLC side is
real software (the OpenPLC v3 runtime executing the compiled IEC 61131-3 program, real Modbus TCP); the plant,
its devices and its faults are the process model of `sim/process.py`.

## Levels

| Level | What | Where | Count |
|---|---|---|---|
| Unit | process model, Modbus PDU semantics and exceptions, I/O station watchdog/heartbeat/link, pcap decoder, HMI decoding/stale detection/HTTP API | `tests/test_*.py` (pytest) | see `results/pytest.txt` |
| Static consistency | located addresses in `tt100.st` vs the station map, the HMI map and `mbconfig.cfg`; task and program order | `tests/test_plc_program.py` | 5 tests |
| Compiler | MatIEC translates `tt100.st` (separate from the full OpenPLC build) | `tests/test_plc_program.py` (integration) | 1 test |
| Interoperability | station server answered by the pymodbus client, mbpoll (libmodbus) and the OpenPLC master (all scenarios); PLC server answered by pymodbus (all scenarios) and mbpoll | `tests/test_modbus_tcp.py`, scenarios, `scripts/mbpoll_plc_check.py` → `results/evidence/mbpoll_plc_server.txt` | - |
| Integration (virtual SAT) | 18 scenarios with the real runtime, 136 checks traced to REQ-01..17 | `scripts/run_scenarios.py` | 18 / 136 |
| Wire evidence | tcpdump capture around the E-stop, decoded | `tools/pcap_modbus.py` | 1 capture |
| Operator interface | real clicks on the HMI in Chromium, screenshots of 6 states | `scripts/hmi_screenshots.py` | 6 screens |
| Repeatability | the complete scenario set run a second time (same code), and a third time with the final code after F-8 | `results/repeat_run/`, `results/final_code_run/` | 18 / 136 each |

## Acceptance bounds for timing checks

The bounds are derived from the configured cycle times, not fitted to the measurements. Contributions: station
tick 100 ms (input update), master poll period 100 ms (+ transaction time), PLC scan 20 ms, rig observation
(one HMI-side poll, about 50 ms), timeline sample 100 ms.

| Bound | Reaction | Configured delay | Derivation | Bound |
|---|---|---|---|---|
| B-1 | E-stop / overload removes pump power | 0 (hardwired) | next plant step 0.1 s + timeline sample 0.1 s | 0.25 s |
| B-2 | XV-102 closes after pump stop (S4 dwell) | 1.0 s | dwell 1.0 s - 0.1 s (coil write quantisation) - 0.1 s (sample) | >= 0.8 s |
| B-3 | E-stop / overload / LT loop break visible as trip | 0 | tick 0.1 + poll 0.1 + scan 0.02 + observation 0.05 = 0.27 s, margin | 0.5 s |
| B-4 | I/O link lost -> PLC COMM trip | 1.0 s | 1.0 + scan 0.02 + observation 0.05, margin for the last good poll | 1.5 s |
| B-5 | I/O link lost / controller lost -> station outputs off | 1.0 s | 1.0 + tick 0.1 + sample 0.1, margin | 1.5 s |
| B-6 | pump without feedback -> trip | 2.0 s | 2.0 + one scan + observation | 1.9 to 2.6 s |
| B-7 | XV-102 not open -> trip | 3.0 s | 3.0 + one scan + observation | 2.9 to 3.6 s |
| B-8 | LT-201 no rise -> trip | 15 s | 15 + feedback poll 0.1 + observation | 14.8 to 16.0 s |
| B-9 | LSHH / LT-201 disagreement -> trip | 2.0 s | 2.0 + poll + observation | 1.8 to 2.8 s |

## Process oracles (every scenario)

Two values come from the process model, not from the PLC: `dry_run_s` (time P-101 ran with T-101 below its
suction limit) and `spilled_l` (overflow volume). Both must be exactly 0 in every scenario (REQ-07, REQ-08).

## Traceability (requirement -> scenarios)

| Requirement | Scenarios (check IDs in results/scenario_summary.md) |
|---|---|
| REQ-01 sequence | S01, S04, S08, S11, and the start checks of S06, S07, S10, S13 to S15, S17, S18 |
| REQ-02 shutdown order | S01 |
| REQ-03 refill | S01 |
| REQ-04 consumer | S01 |
| REQ-05 manual | S02 |
| REQ-06 command rules | S05, S06, S14 |
| REQ-07 dry run | S03 + oracle in all 18 |
| REQ-08 overflow | S02, S13, S14 + oracle in all 18 |
| REQ-09 E-stop | S06 |
| REQ-10 I/O comm loss | S07 |
| REQ-11 device failures | S04, S09, S10, S11, S12, S17 |
| REQ-12 sensor failures | S13, S14, S15, S16 |
| REQ-13 power loss / restart | S02, S08 |
| REQ-14 alarm handling | S02 to S16 |
| REQ-15 HMI loss | S18, HMI screens, unit tests |
| REQ-16 status accuracy | S01 |
| REQ-17 scan rate | S01 |

## Pass criteria

A scenario passes when every check passes and no exception occurred; the suite passes when all 18 pass. A
failing check is never relaxed to make it pass: the three bound changes during development (B-2, the start
counter read, the recorder timing) were corrections of the *test*, each explained in docs/findings.md (F-4)
and in the code comments, and two design defects found by failing checks were fixed in the PLC program (F-2,
F-5).

## Scope of this campaign

The campaign covers the PLC program, its communication and its reactions on the test rig. Commissioning on a
unit (loop checks of every I/O point, the hard-wired E-stop circuit, EMC, cybersecurity) follows the steps in
[limitations.md](limitations.md).
