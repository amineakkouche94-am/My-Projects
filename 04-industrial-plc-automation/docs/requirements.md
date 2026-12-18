# Requirements: TT-100 two-tank transfer unit

These requirements describe the TT-100 unit, a small two-tank training rig whose process model is in `sim/`.
They are written the way a functional specification for a PLC project is written, so that every one of them can
be tested. The protective functions run in the standard PLC program; functions that need a safety rating
(IEC 61508 / IEC 61511 / ISO 13849) belong in a safety PLC or safety relay (limitation L-3).

Process summary: mains water refills the feed tank T-101 through XV-101; pump P-101 transfers water through
XV-102 into the day tank T-201; a consumer draws from T-201 through XV-201. See [process.md](process.md).

## Functional requirements

| ID | Requirement | Verified by |
|---|---|---|
| REQ-01 | In AUTO with the unit running, when T-201 <= SP_LOW and T-101 > 20 %, the sequence opens XV-102, starts P-101 only once the open limit switch ZSO-102 confirms the valve is open, and ends the transfer when T-201 >= SP_HIGH or T-101 <= 15 %. The sequence returns to IDLE only once XV-102 is closed. | S01, S04, S11 |
| REQ-02 | Orderly shutdown: P-101 is stopped first; XV-102 is commanded closed only after the pump run feedback is lost and at least 1 s after the stop command. XV-102 is never closed while P-101 runs. The unit reports STOPPED only once XV-102 is closed. | S01 |
| REQ-03 | While the unit runs in AUTO, XV-101 refills T-101 with hysteresis: open below 40 %, closed at 80 % or when the unit stops. | S01 |
| REQ-04 | XV-201 (consumer) is open only while the unit runs in AUTO, the consumer is enabled from the HMI and T-201 >= 10 %. | S01, S12 |
| REQ-05 | In MANUAL the operator commands each output individually from the HMI; every interlock stays active. | S02, S03 |
| REQ-06 | Operator command rules, each answered with a result code on the HMI: START only in AUTO, without a latched trip and with permissives (E-stop healthy, I/O communication healthy, overload relay healthy); STOP has priority over START in the same write; MANUAL has priority over AUTO; manual output requests are refused in AUTO; setpoints outside 5 % <= SP_LOW, SP_HIGH <= 90 %, SP_HIGH - SP_LOW >= 10 % are refused and the previous values restored. | S05, S06, S14 |

## Protective functions (standard PLC program)

| ID | Requirement | Verified by |
|---|---|---|
| REQ-07 | Dry-run protection: P-101 never runs with T-101 at or below 8 % or with the low-level switch LSL-101 lost (interlock IL1, every mode). Test oracle: the process model's dry-run time stays 0. | all scenarios (oracle), S03, S04 |
| REQ-08 | Overflow protection: P-101 and XV-102 are inhibited when T-201 >= 95 % or the independent high-high switch LSHH-201 is lost (IL3); XV-101 is inhibited when T-101 >= 95 % (IL4). Test oracle: the spilled volume stays 0. | all scenarios (oracle), S02, S14 |
| REQ-09 | Emergency stop: the E-stop removes pump power through a hardwired chain independent of the PLC; the PLC trips, de-energises every output within 0.5 s of the press and does not restart when the E-stop is released (RESET with the cause cleared, then START). | S06 |
| REQ-10 | Loss of PLC to remote-I/O communication is detected by the PLC within 1.5 s (frozen I/O heartbeat) and the remote I/O station de-energises its outputs within 1.5 s (module watchdog). The COMM trip stays latched when the link returns. | S07 |
| REQ-11 | Device failures: no pump run feedback 2 s after the start command, run feedback without command (welded contactor), the overload relay and XV-102 not reaching its position within 3 s trip the unit; XV-101 / XV-201 discrepancies are warnings. | S04, S09, S10, S11, S12, S17 |
| REQ-12 | Sensor failures: a transmitter outside 3.6 to 21 mA (NAMUR NE 43 limits) trips the unit and the last good value is kept on the HMI; LT-201 that does not rise by 2 % within 15 s of transfer trips the unit; disagreement between LT-201 and LSHH-201 (switch tripped with LT-201 < 80 % for 2 s, or switch healthy with LT-201 > 98 % for 5 s) trips the unit. | S13, S14, S15, S16 |
| REQ-13 | Controller power loss: the remote I/O station de-energises its outputs within 1.5 s; after the controller restarts it is in MANUAL, STOPPED, outputs off, and nothing restarts without an operator command (principle of IEC 60204-1 clause 7.5). | S02, S08 |

## Alarm handling and operator interface

| ID | Requirement | Verified by |
|---|---|---|
| REQ-14 | Every new alarm is unacknowledged until ACK and drives the horn; trips latch until RESET with the cause gone, warnings follow their cause; RESET with a trip cause still present is refused; the first trip since the last reset is recorded (first-out). | S02 to S16 |
| REQ-15 | Loss of the HMI connection does not disturb the process; the HMI marks its data stale within 2 s (PLC heartbeat word not changing, or a failed poll) and works again after reconnection. The HMI performs no protective function. | S18, HMI screens, tests/test_hmi.py |
| REQ-16 | The HMI status words show the process within 1 % for levels (including the age of the last I/O poll). | S01 |
| REQ-17 | The PLC task runs every 20 ms (50 scans per second), observed from the PLC heartbeat word. | S01 |

Traceability from each requirement to the 136 checks: [verification-plan.md](verification-plan.md) and
`results/scenario_summary.md`.
