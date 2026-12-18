# Verification plan and traceability

## Levels

| Level | Tool | What it covers | Evidence |
|---|---|---|---|
| V1 Unit (C) | `tests/unit/*.c`, `make test-unit` | core functions, supervision, FSM, protocol, plant model, scheduler; 58 tests, 7 539 checks; one property test with 200 000 random steps | `results/unit_tests.txt` |
| V2 Coverage | gcov + gcovr, `make coverage` | core + scheduler: 99.3 % lines, 100 % functions, 91.5 % branches | `results/analysis/coverage_*.txt` |
| V3 Static analysis | clang-tidy 18, cppcheck, gcc `-fanalyzer`, clang-format, strict warnings with `-Werror` on host and Arm builds | portable sources (core, app, vworld, host HAL); target HAL sources are compiled with the same warning set by arm-none-eabi-gcc | `results/analysis/lint.txt` |
| V4 Emulation | QEMU 8.2.2 `netduinoplus2`, `pytest tests` | 10 scripted scenarios on the STM32F405 model, interactive USART2 commands, ADC-model probe | `results/qemu/`, `results/pytest.txt` |
| V5 Cross-target equivalence | host vs QEMU UART bytes | 10 scenarios byte-identical | `test_host_and_qemu_streams_are_byte_identical` |
| V6 Build checks | `tests/test_build.py` | no heap/stdio, single precision only, vector table, memory budget, vendored file hashes, API version | `results/pytest.txt`, `results/build/` |

Not done: execution on silicon, analogue measurements, timing on a real Cortex-M4, HIL.

## Traceability matrix

| Requirement | Unit tests (C) | Scenario / system tests (pytest) | Evidence |
|---|---|---|---|
| REQ-TCU-01 schedule | `app.scheduler_rates`, `app.scheduler_overrun_does_not_replay` | `test_stream_format_and_timing`, `test_summary_no_overrun_no_drop` | `results/qemu/*.semihost.txt` |
| REQ-TCU-02 telemetry | `protocol.format_telemetry`, `protocol.checksum_and_frame` | `test_stream_format_and_timing`, `test_tcu_log.py` | `results/qemu/*.uart.txt` |
| REQ-TCU-03 conversion | `signal.adc_to_volts_endpoints`, `signal.celsius_transfer_function`, `signal.round_trip_within_half_lsb`, `signal.raw_window_temperatures` | n/a | `results/unit_tests.txt` |
| REQ-TCU-04 filter | `signal.ema_step_response` | n/a | same |
| REQ-TCU-05 PI + anti-windup | `pi.*` (6 tests) | `test_sensor_stuck_no_response` | same |
| REQ-TCU-06 duty limits | `fsm.random_invariants`, `fsm.warning_hysteresis_and_duty_limit` | `test_duty_limits_by_state` (10 scenarios) | same |
| REQ-TCU-07 setpoint range | `fsm.setpoint_limits` | `test_command_protocol` | `results/qemu/protocol.uart.txt` |
| REQ-TCU-08 range faults | `supervision.sensor_low_debounced`, `supervision.sensor_high_debounced`, `supervision.short_glitch_is_filtered`, `supervision.window_edges_are_valid` | `test_sensor_open_detect_reset_restart`, `test_sensor_short` | `results/qemu/sensor_open.uart.txt` |
| REQ-TCU-09 stale | `supervision.stale_after_more_than_five_periods` | `test_sensor_stale` | `results/qemu/sensor_stale.uart.txt` |
| REQ-TCU-10 over-temperature | `supervision.overtemp_and_reset_hysteresis` | `test_heater_stuck_on_overtemp` | `docs/figures/octave_heater_stuck_on.png` |
| REQ-TCU-11 rate | `supervision.rate_limit`, `supervision.rate_check_restarts_after_outage` | `test_sensor_open_detect_reset_restart` (no false RATE) | same |
| REQ-TCU-12 no response | `supervision.no_response_detected`, `supervision.no_response_not_raised_when_temperature_rises` | `test_sensor_stuck_no_response`, `test_heater_open_no_response` | `docs/figures/octave_sensor_stuck.png` |
| REQ-TCU-13 latch + reset | `supervision.reset_rules`, `supervision.fault_latches_even_after_condition_clears`, `supervision.reset_refused_when_fault_detected_in_same_step` | `test_sensor_open_detect_reset_restart`, `test_heater_stuck_on_overtemp` | same |
| REQ-TCU-14 warning | `fsm.warning_hysteresis_and_duty_limit`, `fsm.warning_entered_and_stopped` | `test_warning_and_recovery` | `results/qemu/warning_recover.uart.txt` |
| REQ-TCU-15 protocol | `protocol.parse_*`, `protocol.linebuf_*`, `app.protocol_scenario_counters` | `test_command_protocol`, `test_commands_over_emulated_usart2` | `results/qemu/interactive_transcript.txt` |
| REQ-TCU-16 events | `fsm.no_command_no_event`, `app.run_reports_fault_events` | all scenario tests | `results/qemu/` |
| REQ-TCU-17 closed loop (model) | `plant.step_matches_analytic_solution` (model check) | `test_nominal_setpoint_steps`, `test_disturbance_rejection` | `results/scenario_summary.md`, figures |
| REQ-TCU-18 portability | n/a | `test_core_includes_no_mcu_header`, `test_core_cross_compiles_alone`, `test_host_and_qemu_streams_are_byte_identical` | `results/build/tcu_core_cm4.size.txt` |
| REQ-TCU-19 resources | n/a | `test_image_has_no_heap_or_stdio`, `test_core_uses_single_precision_only`, `test_memory_budget`, `test_vector_table`, `test_summary_no_overrun_no_drop` (stack) | `results/build/`, `results/stack_usage.md` |
| REQ-TCU-20 quality | n/a | `make lint`, `make coverage` | `results/analysis/` |

## Defects found by the verification (fixed, each with a regression test)

| ID | Found by | Defect | Fix | Regression test |
|---|---|---|---|---|
| DEF-01 | `fsm.random_invariants` (property test) | A RATE fault detected in the same step as a RESET was latched and erased in the same step: state IDLE with an active fault. | RESET is refused while any condition is active in that step (`REJ_ACTIVE`). | `supervision.reset_refused_when_fault_detected_in_same_step`. It fails against the old logic (checked by building the old condition). |
| DEF-02 | scenario `sensor_open` (host and QEMU) | After a 30 s sensor outage, the first valid sample was compared with the last one before the outage. The plant had cooled 5.2 K, which raised a false RATE fault. | The rate check restarts after an invalid or missing sample. | `supervision.rate_check_restarts_after_outage`, `test_sensor_open_detect_reset_restart` (exactly one FAULT event) |

## How to run

```bash
make host fw          # builds
make test             # unit tests + pytest (QEMU scenarios); about 30 s
make coverage lint    # analysis
./scripts/collect_results.sh   # clean rebuild and regenerate every file in results/
```
