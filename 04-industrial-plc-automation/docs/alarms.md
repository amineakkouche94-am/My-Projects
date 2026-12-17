# Alarm list, interlock matrix and cause-and-effect

All logic below is implemented in `plc/tt100.st` (PRG_Supervision for alarms, PRG_Outputs for interlocks).
Field-input alarms are suppressed while the I/O communication is lost, because the inputs are then stale;
the COMM trip covers that case.

## Alarm list (%MW12 active, %MW13 unacknowledged)

| Bit | Alarm | Class | Condition | Delay | Reaction | Verified |
|---|---|---|---|---|---|---|
| 0 | ESTOP | trip | ES_OK = 0 | none | all outputs off (pump also opened by the hardwired chain) | S06 |
| 1 | COMM | trip | IO_HEARTBEAT unchanged | 1 s (armed 2 s after start-up) | all outputs off; station watchdog also de-energises | S07 |
| 2 | LT101_FAULT | trip | LT-101 < 3.6 mA or > 21 mA | none | all outputs off; last good level kept | S15 |
| 3 | LT201_FAULT | trip | LT-201 < 3.6 mA or > 21 mA | none | all outputs off; last good level kept | unit logic as bit 2 |
| 4 | P101_OVERLOAD | trip | P101_OL_OK = 0 | none | all outputs off (contactor also opened by the relay) | S10 |
| 5 | P101_FEEDBACK | trip | command and run feedback differ | 2 s | all outputs off | S09, S17 |
| 6 | XV102_DISCREPANCY | trip | command and ZSO-102 differ | 3 s | all outputs off | S11 |
| 7 | LT201_NO_RISE | trip | in TRANSFER with pump and valve confirmed, LT-201 rose < 2 % | 15 s | all outputs off | S13 |
| 8 | LT201_LSHH_DISAGREE | trip | LSHH tripped and LT-201 < 80 % (2 s) or LSHH healthy and LT-201 > 98 % (5 s) | 2 s / 5 s | all outputs off | S14, S16 |
| 9 | XV101_DISCREPANCY | warning | command and ZSO-101 differ | 3 s | none (refill lost or not stoppable) | S04 |
| 10 | XV201_DISCREPANCY | warning | command and ZSO-201 differ | 3 s | none | S12 |
| 11 | T101_LOW | warning | LT-101 < 15 % | none | none (sequence ends transfer at 15 %) | S03, S04 |
| 12 | T101_LOW_LOW | warning | LSL-101 lost | none | IL1 stops the pump | S03 |
| 13 | T201_HIGH | warning | LT-201 > 90 % | none | none | S02 |
| 14 | T201_HIGH_HIGH | warning | LSHH-201 lost | none | IL3 stops the pump and closes XV-102 | S02, S16 |
| 15 | CMD_REJECTED | warning | an operator command was refused | one scan | horn until ACK | S05 |

Rules: a new occurrence sets the alarm unacknowledged and sounds the horn until ACK. Trips latch until RESET
**and** the cause is gone; warnings clear with their cause. RESET with any trip cause present is refused
(result 7). The first trip latched since the last successful RESET is written to %MW23 (first-out). Any trip
de-energises every process output, stops the automatic sequence (`auto_run := FALSE`) and clears the manual
requests, so a recovery always needs: repair, ACK, RESET, START.

## Interlock matrix (TRUE = output inhibited, active in AUTO **and** MANUAL)

| Interlock | Condition | P-101 | XV-101 | XV-102 | XV-201 | Purpose |
|---|---|---|---|---|---|---|
| IL1 | LSL-101 lost or LT-101 <= 8 % | X | | | | pump dry-run protection |
| IL2 | ZSO-102 = 0 | X | | | | pump needs a confirmed open path (no dead-heading) |
| IL3 | LSHH-201 lost or LT-201 >= 95 % | X | | X | | T-201 overflow protection |
| IL4 | LT-101 >= 95 % | | X | | | T-101 overflow protection |
| IL5 | ES_OK = 0 | X | X | X | X | emergency stop (in addition to the hardwired chain) |
| IL6 | LT-201 < 10 % | | | | X | do not drain T-201 |
| trip / COMM lost | any trip latched, or comm_ok = 0 | X | X | X | X | safe state |

The HMI has no bypass for any interlock. Interlocks that use a transmitter (IL1, IL3, IL4, IL6) are backed by
an independent switch for the two hazards that matter most (LSL-101 for dry running, LSHH-201 for overflow);
S14 shows the switch stopping the pump when the transmitter is frozen.

## Permissives (checked on START)

AUTO mode, no trip latched, ES_OK, comm_ok, P101_OL_OK. A missing permissive refuses START with result 4.

## Cause-and-effect summary

| Cause | P-101 | XV-101 | XV-102 | XV-201 | Horn | Beacon | Unit |
|---|---|---|---|---|---|---|---|
| E-stop pressed | off (hardwired + PLC) | off | off | off | on | on | TRIP, latched |
| I/O link lost | off (station watchdog) | off | off | off | on (after return) | on (after return) | TRIP, latched |
| Controller power loss | off (station watchdog) | off | off | off | off | off | restarts STOPPED in MANUAL |
| Overload relay | off (hardwired + PLC) | off | off | off | on | on | TRIP, latched |
| Pump no feedback / welded | off (commanded) | off | off | off | on | on | TRIP, latched |
| XV-102 discrepancy | off | off | off | off | on | on | TRIP, latched |
| LT fault / no rise / disagreement | off | off | off | off | on | on | TRIP, latched |
| T-201 >= 95 % or LSHH | off (IL3) | - | off (IL3) | - | on | - | warning, keeps running |
| T-101 low-low | off (IL1) | - | - | - | on | - | warning |
| XV-101 / XV-201 discrepancy | - | - | - | - | on | - | warning |

A welded contactor cannot be switched off by the PLC (S17): the trip closes XV-102, so the pump runs against a
closed valve until power is isolated by hand. This is limitation L-4 in [limitations.md](limitations.md).
