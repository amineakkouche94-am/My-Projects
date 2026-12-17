# SIL requirements

These are the acceptance criteria that the SIL campaign checks against the **unchanged** P2 controller core
(`vendor/tcu_core`, tag `tcu-core-v1.0.0`). Where a P2 requirement exists, the limit is taken from it. The
remaining limits are engineering targets written for this project, chosen before the campaign ran (labelled
"P3 target"). They are not customer requirements.

All performance criteria are evaluated on the **true block temperature** of the simulated plant (not on the
controller's own reading), at the 10 Hz control rate, with the metric definitions in `docs/metrics.md`.

"Check kind": a *requirement* check must pass. A *characterisation* check records a known, documented weakness:
it passes while the weakness is still reproduced, so a silent change in behaviour is noticed.

| ID | Requirement | Limit | Source | Scenario(s) |
|---|---|---|---|---|
| SIL-REQ-01 | Step 25 → 45 °C from START | overshoot ≤ 0.5 K; settling ±0.5 K ≤ 120 s; abs(steady-state error) ≤ 0.1 K; no fault | REQ-TCU-17 (overshoot, settling), P3 target (error) | step_response |
| SIL-REQ-02 | Setpoint profile 45 / 55 / 40 / 60 °C, heating and cooling steps | each settling ≤ 120 s; worst overshoot ≤ 0.5 K; worst RMSE (from 120 s after each step) ≤ 0.15 K | REQ-TCU-17 extended to cooling and larger steps (P3 target) | reference_tracking |
| SIL-REQ-03 | Ambient step +10 K while regulating | peak deviation ≤ 2 K; back within ±0.5 K in ≤ 200 s; no fault | REQ-TCU-17 | disturbance_ambient |
| SIL-REQ-04 | Supply step 12 → 10.8 V (−19 % power) | peak deviation ≤ 1 K; recovery ≤ 200 s; no fault | P3 target | disturbance_supply |
| SIL-REQ-05 | Actuator saturation and unreachable setpoint | saturation ≥ 30 s at 100 % then overshoot ≤ 0.5 K, abs(integral) ≤ 1, settling ≤ 400 s, no fault; unreachable setpoint → NO_RESPONSE latched, duty 0, block ≤ 85 °C | REQ-TCU-05, REQ-TCU-12 | saturation, insufficient_power |
| SIL-REQ-06 | Ride through intermittent sample loss (3 of 10 missing for 60 s) | no fault; abs(error) ≤ 0.3 K | REQ-TCU-09 (no STALE below 6 consecutive misses) | sensor_dropout_intermittent |
| SIL-REQ-07 | Persistent sample loss | STALE latched ≤ 0.6 s after the last fresh sample; duty 0 from the latch step | REQ-TCU-09 | sensor_dropout_persistent |
| SIL-REQ-08 | Open or shorted sensor | SENSOR_LOW / SENSOR_HIGH latched ≤ 0.3 s; duty 0 | REQ-TCU-08 (3-sample debounce) | sensor_open, sensor_short |
| SIL-REQ-09 | Reading frozen while heating | NO_RESPONSE ≤ 61 s; duty 0; block ≤ 85 °C | REQ-TCU-12 | sensor_stuck_heating |
| SIL-REQ-10 | Reading frozen while regulating | *characterisation*: not detected; true drift ≥ 2 K after ambient −10 K | documented limit of REQ-TCU-12 | sensor_stuck_regulating |
| SIL-REQ-11 | Heater switch stuck on | WARNING before the trip; trip within one period of filtered T ≥ 85 °C; duty command 0 after; *characterisation*: true block exceeds 85 °C (firmware cannot remove power) | REQ-TCU-10, REQ-TCU-14 | heater_stuck_on |
| SIL-REQ-12 | Heater open | NO_RESPONSE ≤ 61 s; duty 0 | REQ-TCU-12 | heater_open |
| SIL-REQ-13 | Single implausible jump (+10 K) | RATE latched in the same period; duty 0 | REQ-TCU-11 | sensor_spike |
| SIL-REQ-14 | 2 mV RMS sensor noise for 30 min | no false fault; RMSE ≤ 0.2 K; duty standard deviation ≤ 0.02 | P3 target | noise_2mV |
| SIL-REQ-15 | Fault, refused reset, repair, reset, restart | RESET refused while the cause is active; accepted after repair; one fault event; re-settling ≤ 120 s | REQ-TCU-13, REQ-TCU-17 | reset_recovery |
| SIL-REQ-16 | Command and setpoint range limits | every command result as specified (REJ_RANGE, REJ_STATE, OK …); setpoint clamped at 20.0 °C | REQ-TCU-07, REQ-TCU-15 | range_limits |

Robustness criterion used by the Monte Carlo study (not a pass/fail gate of the campaign): the REQ-TCU-17 limits
(SIL-REQ-01 overshoot and settling, SIL-REQ-03 peak and recovery), measured around the temperature at which the
sensor reads the setpoint, so that calibration error is assessed separately (`docs/findings.md`).

Results: `results/scenario_checks.md`. Four requirement checks fail and are listed as known deviations with an
analysis (F-1, F-2 in `docs/findings.md`). The runner exits with status 1 if any other check fails, or if a known
deviation stops reproducing.
