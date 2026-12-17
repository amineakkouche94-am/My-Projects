# Requirements: Thermal Control Unit (TCU)

Scope: a heater-temperature controller for a small block heated by a PWM-driven element and
measured by an analogue temperature sensor. The plant and sensor are **models**
(`app/vworld.c`). These requirements apply to the firmware, not to any physical product.

Units: temperature in degC, time in ms (`uint32_t`, wraps after 49.7 days), duty as a fraction 0..1
(shown as % in telemetry), ADC counts as 12-bit unsigned.

| ID | Requirement | Value / range | Error behaviour | Verification |
|---|---|---|---|---|
| REQ-TCU-01 | Time-triggered schedule | tick 10 ms, control period 100 ms, telemetry period 1000 ms | missed ticks counted as overruns; a missed control step is not replayed | T: `app.scheduler_*`, `test_summary_no_overrun_no_drop`, `test_stream_format_and_timing` |
| REQ-TCU-02 | Telemetry frame every 1000 ms | NMEA-style frame, XOR checksum, 9 fields | a frame that does not fit the buffer is dropped and counted | T: `test_stream_format_and_timing`, `protocol.format_telemetry`, `test_tcu_log.py` |
| REQ-TCU-03 | ADC conversion and sensor transfer function | V = raw·3.3/4095; T = (V − 0.5 V)/(10 mV/degC); 1 LSB = 0.0806 degC | none (pure function) | T: `signal.*` |
| REQ-TCU-04 | Measurement filter | EMA, alpha = 0.3 at 10 Hz (tau about 0.28 s); first valid sample primes the filter | invalid samples do not update the filter (last value held) | T: `signal.ema_step_response`, `supervision.sensor_low_debounced` |
| REQ-TCU-05 | PI control with anti-windup | kp = 1/15 per K, ki = 1/1200 per K·s (SIMC, lambda = 20 s); conditional integration; integral kept within the output limits | saturation reported through `saturated_high` | T: `pi.*`, scenario `sensor_stuck` |
| REQ-TCU-06 | Heater command limits | 0 ≤ duty ≤ 1 in RUN; ≤ 0.3 in WARNING; exactly 0 in INIT, IDLE, FAULT | clamped | T: `fsm.random_invariants` (200 000 random steps), `test_duty_limits_by_state` |
| REQ-TCU-07 | Setpoint range | 20.0 .. 65.0 degC inclusive, default 45.0 | out of range or non-finite → `REJ_RANGE`, setpoint unchanged | T: `fsm.setpoint_limits`, `test_command_protocol` |
| REQ-TCU-08 | Sensor range faults | valid window 100 .. 2300 counts (−41.9 .. 135.3 degC); fault after 3 consecutive samples outside | SENSOR_LOW / SENSOR_HIGH → FAULT, duty 0 within the same step | T: `supervision.sensor_*`, `test_sensor_open_*`, `test_sensor_short` |
| REQ-TCU-09 | Missing samples | more than 5 consecutive periods without a fresh conversion | STALE → FAULT | T: `supervision.stale_*`, `test_sensor_stale` |
| REQ-TCU-10 | Over-temperature | filtered T ≥ 85.0 degC; condition clears below 80.0 degC | OVERTEMP → FAULT | T: `supervision.overtemp_and_reset_hysteresis`, `test_heater_stuck_on_overtemp` |
| REQ-TCU-11 | Rate plausibility | jump > 5.0 K between two consecutive valid samples; check restarts after an invalid or missing sample | RATE → FAULT | T: `supervision.rate_limit`, `supervision.rate_check_restarts_after_outage` |
| REQ-TCU-12 | Heating response | output saturated high for 600 periods (60 s) with filtered rise < 2.0 K | NO_RESPONSE → FAULT (catches stuck sensor, open heater, insufficient power) | T: `supervision.no_response_*`, `test_sensor_stuck_no_response`, `test_heater_open_no_response` |
| REQ-TCU-13 | Fault latching and reset | faults latch until RESET; RESET accepted only in FAULT and only when no fault condition is present in that step | `REJ_STATE` outside FAULT, `REJ_ACTIVE` while a condition is present | T: `supervision.reset_*`, `test_sensor_open_detect_reset_restart` |
| REQ-TCU-14 | Warning band | enter WARNING at filtered T ≥ 70.0 degC, leave below 68.0 degC | duty limited to 0.3 | T: `fsm.warning_*`, `test_warning_and_recovery` |
| REQ-TCU-15 | Command protocol | `START`, `STOP`, `RESET`, `STATUS`, `SP <d.dd>`; case-insensitive; at most 31 characters; 4-command queue; one command per control step | `LINE,UNKNOWN`, `LINE,SYNTAX`, `LINE,LENGTH`, `<cmd>,BUSY` events | T: `protocol.*`, `test_command_protocol`, `test_commands_over_emulated_usart2` |
| REQ-TCU-16 | Event reporting | state changes, newly latched faults and command results are reported in the step in which they occur | none | T: `test_stream_format_and_timing`, scenario tests |
| REQ-TCU-17 | Closed-loop performance **on the plant model** | step 25→45 degC and 45→55 degC: overshoot ≤ 0.5 K, settling within ±0.5 K in ≤ 120 s; ambient +10 K: deviation ≤ 2 K, back within ±0.5 K in ≤ 200 s | none | S: `test_nominal_setpoint_steps`, `test_disturbance_rejection` (SIMULATED) |
| REQ-TCU-18 | Portability | core uses only C11 standard headers; same sources on x86-64 and Cortex-M4F give byte-identical UART output | none | T: `test_core_includes_no_mcu_header`, `test_host_and_qemu_streams_are_byte_identical`, `test_core_cross_compiles_alone` |
| REQ-TCU-19 | Resources | no heap, no stdio, single-precision float only; flash ≤ 32 KiB, RAM ≤ 8 KiB (design budget); stack high-water < 50 % of 2 KiB | none | T/A: `test_image_has_no_heap_or_stdio`, `test_core_uses_single_precision_only`, `test_memory_budget`, `results/stack_usage.md` |
| REQ-TCU-20 | Code quality | `-Wall -Wextra -Werror -Wpedantic -Wconversion` and more; clang-tidy, cppcheck and gcc `-fanalyzer` clean; clang-format; line coverage of core + scheduler ≥ 95 % | build fails | A: `make lint`, `make coverage` (`results/analysis/`) |

Verification: T = automated test, S = simulation test on the plant model, A = analysis.
Traceability from requirement to test to evidence file: `docs/verification-plan.md`.

## Physical assumptions (not requirements)

- Plant: C = 40 J/K, R_th = 2.5 K/W, P_max = 30 W, T_amb = 25 degC (tau = 100 s, full-power rise
  75 K). These are round assumed values, not measurements.
- Sensor: nominal TMP36-style transfer function. Accuracy, self-heating, noise and lag are **not
  modelled**, and no sensor accuracy is claimed.
- No electrical, thermal-safety or EMC property of any real hardware is claimed.
