# Virtual commissioning results

Run started 2026-12-12T12:17:36. OpenPLC v3 runtime + simulated remote I/O station + HMI-side Modbus client, all real time on one host.

**18/18 scenarios passed, 136/136 checks passed.**

| Scenario | Title | Checks | Result | Duration (s) |
|---|---|---|---|---|
| S01_auto_cycle | Automatic cycle, refill, consumer, orderly stop | 17/17 | PASS | 67.3 |
| S02_manual_high_level | Manual mode, IL2 and T-201 overflow interlock IL3 | 8/8 | PASS | 17.6 |
| S03_manual_low_level | Manual mode, dry-run interlock IL1 | 5/5 | PASS | 14.4 |
| S04_auto_low_level | T-101 low level in AUTO with refill valve failed closed | 7/7 | PASS | 22.8 |
| S05_operator_commands | Conflicting and invalid operator commands | 12/12 | PASS | 7.4 |
| S06_estop | Emergency stop during transfer, latched trip, recovery | 11/11 | PASS | 15.1 |
| S07_comm_loss_io | PLC to remote I/O communication loss and return | 8/8 | PASS | 15.5 |
| S08_restart | Controller power loss and restart | 7/7 | PASS | 18.3 |
| S09_pump_no_start | Pump fails to start (no run feedback) | 6/6 | PASS | 11.4 |
| S10_pump_overload | Pump thermal overload during transfer | 7/7 | PASS | 10.9 |
| S11_xv102_stuck_closed | Transfer valve fails to open | 6/6 | PASS | 10.2 |
| S12_xv201_stuck_closed | Consumer valve fails to open (warning) | 5/5 | PASS | 10.3 |
| S13_lt201_stuck | T-201 transmitter frozen during transfer | 7/7 | PASS | 22.4 |
| S14_lt201_stuck_lshh | Frozen transmitter near the top: independent switch backup | 7/7 | PASS | 19.6 |
| S15_lt101_wire_break | T-101 transmitter loop broken | 7/7 | PASS | 10.9 |
| S16_lshh_wire_break | High-high switch wire broken | 5/5 | PASS | 9.0 |
| S17_pump_welded | Pump contactor welded (detection and its limit) | 5/5 | PASS | 11.8 |
| S18_hmi_comm_loss | HMI connection lost during transfer | 6/6 | PASS | 12.0 |

## Checks

| ID | Req. | Check | Observed | Result |
|---|---|---|---|---|
| S01_auto_cycle.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S01_auto_cycle.02 | REQ-01 | P-101 is energised only after XV-102 is confirmed open (ZSO-102) | 0 samples with pump commanded and valve not open | PASS |
| S01_auto_cycle.03 | REQ-01 | transfer stops when T-201 reaches SP_HIGH = 80 % | STOP_PUMP at 30.26 s, T-201 80.03 % | PASS |
| S01_auto_cycle.04 | REQ-01 | T-201 overshoot after the stop is below 1.5 % (pump stop latency) | peak 80.28 % | PASS |
| S01_auto_cycle.05 | REQ-02 | XV-102 closes after P-101 stopped, observable gap >= 0.8 s (1 s PLC dwell) | gap 1.00 s | PASS |
| S01_auto_cycle.06 | REQ-01 | sequence returns to IDLE only once XV-102 is fully closed | IDLE at 33.31 s, XV-102 position 0.00 | PASS |
| S01_auto_cycle.07 | REQ-03 | T-101 refill (XV-101) opens when T-101 < 40 % while running | opened at T-101 39.66 % | PASS |
| S01_auto_cycle.08 | REQ-04 | CONSUMER_ON opens XV-201 while running | result 1, open at 33.91 | PASS |
| S01_auto_cycle.09 | REQ-01 | a new cycle starts when T-201 falls to SP_LOW = 30 % (second pump start counted) | transfer at 61.13 s, starts 2 | PASS |
| S01_auto_cycle.10 | REQ-02 | STOP in TRANSFER: pump stops first, XV-102 closes >= 0.8 s later, unit ends STOPPED | result 1, STOPPED at 66.27 s, gap 1.00 s | PASS |
| S01_auto_cycle.11 | REQ-02 | XV-102 is never commanded closed while P-101 is running (no dead-heading) | 0 samples | PASS |
| S01_auto_cycle.12 | REQ-02 | after STOP the unit reports STOPPED only once XV-102 is fully closed | XV-102 position 0.00 at STOPPED | PASS |
| S01_auto_cycle.13 | REQ-03 | refill and consumer valves close when the unit is stopped | closed 0.19 s after STOP | PASS |
| S01_auto_cycle.14 | REQ-16 | HMI level values track the process within 1.0 % (includes 100 ms poll age) | max |HMI - true| = 0.28 % | PASS |
| S01_auto_cycle.15 | REQ-17 | PLC task runs at 50 scans/s (20 ms interval), from the PLC heartbeat word | 50.00 scans/s over 64.0 s | PASS |
| S01_auto_cycle.16 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S01_auto_cycle.17 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S02_manual_high_level.01 | REQ-13 | after power-up the unit is in MANUAL, STOPPED, outputs off | MODE 8, STATE 0 | PASS |
| S02_manual_high_level.02 | REQ-05 | MANUAL: operator opens XV-101 from the HMI | open at 5.73 s | PASS |
| S02_manual_high_level.03 | REQ-05 | MANUAL: P-101 alone is refused by interlock IL2 (no open path) | pump coil 0, interlocks 0x02 | PASS |
| S02_manual_high_level.04 | REQ-05 | MANUAL: XV-102 + P-101 starts the pump once the valve is open | pump running 1.57 s after the request | PASS |
| S02_manual_high_level.05 | REQ-08 | IL3 stops P-101 and closes XV-102 at the T-201 overflow limit, in MANUAL too | stopped at 14.53 s, T-201 95.27 % | PASS |
| S02_manual_high_level.06 | REQ-14 | T-201 high and high-high are raised as warnings (no trip) | T201_HIGH, T201_HIGH_HIGH | PASS |
| S02_manual_high_level.07 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S02_manual_high_level.08 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S03_manual_low_level.01 | REQ-07 | IL1 stops P-101 on T-101 low-low (LSL-101) before the pump runs dry | stopped at 10.01 s with T-101 9.82 % | PASS |
| S03_manual_low_level.02 | REQ-07 | a new manual start request is refused while IL1 is active | pump coil 0 | PASS |
| S03_manual_low_level.03 | REQ-14 | T-101 low and low-low warnings are raised | T101_LOW, T101_LOW_LOW | PASS |
| S03_manual_low_level.04 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S03_manual_low_level.05 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S04_auto_low_level.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.23 s | PASS |
| S04_auto_low_level.02 | REQ-01 | transfer ends when T-101 falls to 15 % (low-level end of transfer) | STOP_PUMP at 15.28 s, T-101 14.98 % | PASS |
| S04_auto_low_level.03 | REQ-01 | the sequence waits in IDLE while T-101 <= 20 % (no restart) | STATE 1 | PASS |
| S04_auto_low_level.04 | REQ-11 | refill valve failure gives the XV-101 discrepancy warning, not a trip | XV101_DISCREPANCY, T101_LOW | PASS |
| S04_auto_low_level.05 | REQ-14 | T-101 low warning raised | 0x0A00 | PASS |
| S04_auto_low_level.06 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S04_auto_low_level.07 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S05_operator_commands.01 | REQ-06 | START in MANUAL is refused (code 2) | 2 | PASS |
| S05_operator_commands.02 | REQ-06 | manual output request in AUTO is refused and cleared (code 5) | code 5 | PASS |
| S05_operator_commands.03 | REQ-06 | START and STOP in the same write: STOP wins (code 8), unit not running | code 8, MODE 9 | PASS |
| S05_operator_commands.04 | REQ-06 | setpoints 40/45 % refused (code 6) and restored to 30/80 % | code 6, words [300, 800] | PASS |
| S05_operator_commands.05 | REQ-06 | setpoints 2/50 % refused (code 6) and restored to 30/80 % | code 6, words [300, 800] | PASS |
| S05_operator_commands.06 | REQ-06 | setpoints 30/95 % refused (code 6) and restored to 30/80 % | code 6, words [300, 800] | PASS |
| S05_operator_commands.07 | REQ-06 | valid setpoints 25/85 % accepted (code 1) and echoed | code 1, echo 250/850 | PASS |
| S05_operator_commands.08 | REQ-06 | AUTO and MANUAL in the same write: MANUAL wins | MODE 8 | PASS |
| S05_operator_commands.09 | REQ-14 | each refused command raised an unacknowledged CMD_REJECTED alarm and the horn | UNACK 0x8000 | PASS |
| S05_operator_commands.10 | REQ-14 | ACK clears the unacknowledged flags and silences the horn | UNACK 0x0000 | PASS |
| S05_operator_commands.11 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S05_operator_commands.12 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S06_estop.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.23 s | PASS |
| S06_estop.02 | REQ-09 | E-stop removes pump power through the hardwired chain (within one 100 ms plant step) | pump stopped 0.12 s after the press | PASS |
| S06_estop.03 | REQ-09 | PLC trips on ESTOP within 0.5 s of the press | trip seen 0.15 s after the press | PASS |
| S06_estop.04 | REQ-09 | safe state: every process output de-energised, beacon on | outputs off at 10.11 s, beacon 1, pump running 0 | PASS |
| S06_estop.05 | REQ-14 | first-out is ESTOP (0), horn on until ACK | first-out 0 | PASS |
| S06_estop.06 | REQ-14 | RESET while the E-stop is still pressed is refused (code 7) | 7 | PASS |
| S06_estop.07 | REQ-06 | START with a latched trip is refused (code 3) | 3 | PASS |
| S06_estop.08 | REQ-09 | releasing the E-stop does not restart anything (trip stays latched) | STATE 9 | PASS |
| S06_estop.09 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 14.64 | PASS |
| S06_estop.10 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S06_estop.11 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S07_comm_loss_io.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S07_comm_loss_io.02 | REQ-10 | PLC detects the loss (frozen I/O heartbeat) and trips COMM within 1.5 s | 1.02 s | PASS |
| S07_comm_loss_io.03 | REQ-10 | I/O station module watchdog de-energises its outputs within 1.5 s (no master writes) | watchdog 1.15 s, pump stopped 1.15 s | PASS |
| S07_comm_loss_io.04 | REQ-10 | after the link returns, communication is healthy again but nothing restarts by itself | comm ok after 0.10 s, STATE 9 | PASS |
| S07_comm_loss_io.05 | REQ-10 | the OpenPLC Modbus master logged the failure and the reconnection | reconnect attempts logged: 41 | PASS |
| S07_comm_loss_io.06 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 14.96 | PASS |
| S07_comm_loss_io.07 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S07_comm_loss_io.08 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S08_restart.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S08_restart.02 | REQ-13 | controller power loss: station watchdog stops the pump within 1.5 s | 1.05 s | PASS |
| S08_restart.03 | REQ-13 | after restart the PLC is STOPPED in MANUAL with outputs off and comm healthy | STATE 0, MODE 8 | PASS |
| S08_restart.04 | REQ-13 | no COMM trip is latched by a normal restart (2 s start-up window) | none | PASS |
| S08_restart.05 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 17.82 s | PASS |
| S08_restart.06 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S08_restart.07 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S09_pump_no_start.01 | REQ-11 | pump without run feedback trips P101_FEEDBACK 2 s after the start command | 2.03 s after TRANSFER | PASS |
| S09_pump_no_start.02 | REQ-11 | safe state: every process output de-energised, beacon on | outputs off at 8.0 s, beacon 1, pump running 0 | PASS |
| S09_pump_no_start.03 | REQ-14 | first-out is P101_FEEDBACK (5) | 5 | PASS |
| S09_pump_no_start.04 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 10.87 | PASS |
| S09_pump_no_start.05 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S09_pump_no_start.06 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S10_pump_overload.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S10_pump_overload.02 | REQ-11 | overload relay opens the contactor (hardwired) and the PLC trips within 0.5 s | trip 0.20 s, pump off 0.15 s | PASS |
| S10_pump_overload.03 | REQ-11 | safe state: every process output de-energised, beacon on | outputs off at 7.92 s, beacon 1, pump running 0 | PASS |
| S10_pump_overload.04 | REQ-14 | RESET refused while the overload relay is still tripped (code 7) | 7 | PASS |
| S10_pump_overload.05 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 10.47 | PASS |
| S10_pump_overload.06 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S10_pump_overload.07 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S11_xv102_stuck_closed.01 | REQ-11 | XV-102 that does not open trips XV102_DISCREPANCY 3 s after the command | 3.04 s after OPEN_VALVE | PASS |
| S11_xv102_stuck_closed.02 | REQ-01 | P-101 was never energised (IL2: no confirmed open path) | pump coil never set | PASS |
| S11_xv102_stuck_closed.03 | REQ-11 | safe state: every process output de-energised, beacon on | outputs off at 7.94 s, beacon 1, pump running 0 | PASS |
| S11_xv102_stuck_closed.04 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 9.78 | PASS |
| S11_xv102_stuck_closed.05 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S11_xv102_stuck_closed.06 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S12_xv201_stuck_closed.01 | REQ-11 | consumer valve failure raises the XV201_DISCREPANCY warning | warning at 7.79 s | PASS |
| S12_xv201_stuck_closed.02 | REQ-11 | a warning does not trip the unit (still running, IDLE) | STATE 1, MODE 15 | PASS |
| S12_xv201_stuck_closed.03 | REQ-14 | the warning clears by itself once the valve works (warnings are not latched) | cleared at 9.75 s | PASS |
| S12_xv201_stuck_closed.04 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S12_xv201_stuck_closed.05 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S13_lt201_stuck.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S13_lt201_stuck.02 | REQ-12 | frozen LT-201 during transfer trips LT201_NO_RISE after the 15 s window | 15.05 s after the pump started | PASS |
| S13_lt201_stuck.03 | REQ-12 | safe state: every process output de-energised, beacon on | outputs off at 21.42 s, beacon 1, pump running 0 | PASS |
| S13_lt201_stuck.04 | REQ-08 | real T-201 level stayed below the high-high switch | 57.78 % (HMI shows frozen 20.0 %) | PASS |
| S13_lt201_stuck.05 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 22.04 | PASS |
| S13_lt201_stuck.06 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S13_lt201_stuck.07 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S14_lt201_stuck_lshh.01 | REQ-06 | setpoints 75/90 % accepted | 1 | PASS |
| S14_lt201_stuck_lshh.02 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.31 s | PASS |
| S14_lt201_stuck_lshh.03 | REQ-08 | independent LSHH-201 stops the pump through IL3 although LT-201 is frozen | LSHH at 15.58 s, pump off at 15.73 s | PASS |
| S14_lt201_stuck_lshh.04 | REQ-12 | LT-201 / LSHH disagreement trips the unit after 2 s | 1.98 s after LSHH | PASS |
| S14_lt201_stuck_lshh.05 | REQ-08 | real T-201 peak stays below 100 % (no overflow) | peak 95.28 % | PASS |
| S14_lt201_stuck_lshh.06 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S14_lt201_stuck_lshh.07 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S15_lt101_wire_break.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S15_lt101_wire_break.02 | REQ-12 | LT-101 loop break (0 mA < 3.6 mA) trips LT101_FAULT within 0.5 s | 0.11 s | PASS |
| S15_lt101_wire_break.03 | REQ-12 | safe state: every process output de-energised, beacon on | outputs off at 7.53 s, beacon 1, pump running 0 | PASS |
| S15_lt101_wire_break.04 | REQ-12 | the HMI keeps the last good T-101 value instead of a false 0 % | HMI 68.3 %, true 68.0 % | PASS |
| S15_lt101_wire_break.05 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 10.39 | PASS |
| S15_lt101_wire_break.06 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S15_lt101_wire_break.07 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S16_lshh_wire_break.01 | REQ-12 | broken LSHH wire reads as tripped (fail-safe NC contact): IL3 active at once | 0.15 s | PASS |
| S16_lshh_wire_break.02 | REQ-12 | disagreement with LT-201 (level 50 %) trips the unit after 2 s | 2.18 s | PASS |
| S16_lshh_wire_break.03 | REQ-14 | after repair: ACK, RESET and START are accepted and the unit runs again | ACK 1, RESET 1, START 1, running at 8.56 | PASS |
| S16_lshh_wire_break.04 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S16_lshh_wire_break.05 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S17_pump_welded.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S17_pump_welded.02 | REQ-11 | welded contactor (feedback without command) trips P101_FEEDBACK about 2 s after STOP | 2.08 s | PASS |
| S17_pump_welded.03 | REQ-11 | the trip closes XV-102: the still-running pump is isolated, no transfer, no overflow | XV-102 pos 0.00, pump running 1 (LIMITATION L-4) | PASS |
| S17_pump_welded.04 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S17_pump_welded.05 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
| S18_hmi_comm_loss.01 | REQ-01 | AUTO + START reach TRANSFER with P-101 running | results 1/1, transfer at 6.22 s | PASS |
| S18_hmi_comm_loss.02 | REQ-15 | losing the HMI does not disturb the running sequence (pump kept transferring) | 48 samples without HMI | PASS |
| S18_hmi_comm_loss.03 | REQ-15 | after reconnection the HMI reads live data again (PLC heartbeat advanced ~50/s) | heartbeat +267 | PASS |
| S18_hmi_comm_loss.04 | REQ-15 | commands work again after reconnection (STOP accepted) | 1 | PASS |
| S18_hmi_comm_loss.05 | REQ-07 | P-101 never ran dry (dry-run time from the process model) | 0.00 s | PASS |
| S18_hmi_comm_loss.06 | REQ-08 | no tank overflowed (spilled volume from the process model) | 0.000 L | PASS |
