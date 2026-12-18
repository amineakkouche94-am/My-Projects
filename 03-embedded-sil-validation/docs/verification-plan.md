# Verification plan and traceability

## Levels

| Level | What | Where |
|---|---|---|
| L0 integrity | vendored core equals the tagged P2 sources; API version and struct layout match | `tests/test_vendor.py`, `tests/test_ffi.py` |
| L1 models | plant against closed-form eigenvalues, steady state, energy balance, solver convergence; sensor/ADC transfer, rounding, clamping, fault modes; actuator quantisation, V², fault modes | `tests/test_plant.py`, `tests/test_io_models.py` |
| L2 metrics | each metric against a signal with a known answer; detection latency for every fault bit | `tests/test_metrics.py` |
| L3 harness | event timing, ZOH, command queue, determinism (digest), **bit-exact replay of P2 host truth logs** | `tests/test_harness.py` |
| L4 closed loop | 18 scenarios, 55 checks against SIL-REQ-01…16 | `python3 -m sil run`, `tests/test_scenarios.py` |
| L5 robustness | numerical method, OAT, gain scan, ADC bits, noise vs theory, Monte Carlo | `python3 -m sil sensitivity`, `tests/test_sensitivity.py` |
| static | ruff (Python); cppcheck and `gcc -Wall -Wextra -Wpedantic -Wconversion -Werror` (C) | `make lint` → `results/lint.txt` |

91 pytest tests in total. `tests/test_scenarios.py` re-runs every scenario and asserts that the failing checks
are exactly the listed known deviations: a new failure fails the suite, and so does a known deviation that
stops failing. It also checks that the duty is 0 after every latched fault and that the duty stays within
[0, 1] in every scenario.

## Traceability (requirement → scenario → result)

| Requirement | Scenario | Checks | Result |
|---|---|---|---|
| SIL-REQ-01 | step_response | 4 | PASS |
| SIL-REQ-02 | reference_tracking | 6 | 3 PASS, 3 FAIL (F-1, known deviation) |
| SIL-REQ-03 | disturbance_ambient | 3 | PASS |
| SIL-REQ-04 | disturbance_supply | 3 | PASS |
| SIL-REQ-05 | saturation, insufficient_power | 5 + 3 | PASS |
| SIL-REQ-06 | sensor_dropout_intermittent | 3 | PASS |
| SIL-REQ-07 | sensor_dropout_persistent | 2 | PASS |
| SIL-REQ-08 | sensor_open, sensor_short | 2 + 2 | PASS |
| SIL-REQ-09 | sensor_stuck_heating | 3 | PASS |
| SIL-REQ-10 | sensor_stuck_regulating | 2 characterisation | reproduced (not detected, 8.0 K drift) |
| SIL-REQ-11 | heater_stuck_on | 3 + 1 characterisation | PASS; true block 99.0 °C reproduced |
| SIL-REQ-12 | heater_open | 2 | PASS |
| SIL-REQ-13 | sensor_spike | 2 | PASS |
| SIL-REQ-14 | noise_2mV | 3 | PASS |
| SIL-REQ-15 | reset_recovery | 4 | 3 PASS, 1 FAIL (F-2, known deviation) |
| SIL-REQ-16 | range_limits | 2 | PASS |

Totals: 52 requirement checks, 48 pass, 4 known deviations; 3 characterisation checks reproduced.
Source of truth: `results/scenario_checks.csv`.

## Pass criteria for the repository

- `make test` passes;
- `python3 -m sil all` exits 0 (no unexpected failure, every known deviation still reproduced);
- `make lint` reports no finding;
- `results/MANIFEST.json` matches the files (SHA-256);
- every number in the README and the report comes from `results/headline.json` or `report/generated_numbers.tex`.

## Covered elsewhere

Target timing and the USART2/TIM3/SysTick drivers are verified in P2 on QEMU. ADC, PWM output, interrupts and the real
sensor and heater belong to the P2 board bring-up procedure. See `docs/limitations.md`.
