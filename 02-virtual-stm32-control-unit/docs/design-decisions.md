# Design decisions

| ID | Decision | Alternatives considered | Reason |
|---|---|---|---|
| DD-01 | QEMU `netduinoplus2` (STM32F405 model) as the emulated target; separate STM32F407 board image | Wokwi (no F407, needs an account token), Renode (not installed) | Only executable Cortex-M4F STM32 model available. The F405/F407 difference is stated everywhere (`docs/simulator-selection.md`). |
| DD-02 | Portable core with the plain-data interface `tcu_step(inputs) -> outputs` | Core calling the HAL directly | The same object code can be tested on the host, run in QEMU and vendored by P3 without stubs. |
| DD-03 | Plant and sensor model inside the QEMU image (`vworld`), heater power read back from TIM3 CCR1 | Plant on the host behind a serial link | Deterministic virtual time with `-icount`. The PWM register path is still exercised. A serial loop would make results depend on host timing. |
| DD-04 | Scripted operator commands delivered as UART bytes through the same receive path | Calling `tcu_step` with commands directly | The scenario tests exercise the line buffer, the parser and the queue, not only the core. |
| DD-05 | `-ffp-contract=off` on every target; single precision only; no libm in the core | Default contraction (the Arm compiler may emit `vfma`) | Host and Cortex-M4F produce bit-identical results, so a byte comparison of the UART streams is a strong portability test. `-Wdouble-promotion` keeps double out of the M4F code. |
| DD-06 | SIMC PI tuning: kp = 1/15 per K, Ti = 80 s (lambda = 20 s) | Lambda tuning with Ti = tau = 100 s and lambda = 40 s (first draft) | The first draft took 250 s to reject a +10 K ambient step (pole-zero cancellation leaves the slow plant mode in the load response). SIMC halves the recovery time (128 s) with 0.01–0.16 K overshoot on the model. The comparison script is kept in the design notes below. |
| DD-07 | Conditional-integration anti-windup, integral clamped to the output range | Back-calculation | Simple, no extra tuning parameter, easy to test. The integral never exceeds one actuator range. |
| DD-08 | Fault latching with RESET refused while any condition is present in that step | Auto-clearing faults | A heater controller should not restart without an operator decision. Refusing RESET in the detection step avoids erasing a just-detected fault (DEF-01). |
| DD-09 | NO_RESPONSE plausibility check instead of a "constant reading" stuck detector | Flag N identical samples | A noise-free model (and a well-regulated plant) legitimately produces identical samples. Saturation without temperature rise detects a stuck sensor, an open heater and missing heating capacity. Limitation: a sensor that freezes while regulation is unsaturated is not detected. |
| DD-10 | Fixed-point text formatting, no `printf` | newlib-nano `printf` | No C library is linked (smaller image, no heap). Formatting is unit-tested, including rounding and `-0.00`. |
| DD-11 | Cooperative 10 ms time-triggered loop with WFI; no RTOS | FreeRTOS | Three periodic tasks with fixed order fit a cyclic executive. Overruns are detectable and the schedule is deterministic in emulation. |
| DD-12 | Watchdog refreshed in the control path; HardFault handler forces CCR1 = 0 (F407 image) | Refresh in the SysTick ISR | An ISR refresh would keep the watchdog quiet while the control task is stuck. |
| DD-13 | One QEMU image with the scenario chosen through the semihosting command line | One image per scenario | The same binary is used for all ten scenarios and for interactive use. |

## DD-06 supporting comparison (plant model, Python re-implementation of the loop)

| Tuning | Step 25→45: overshoot / settling ±0.5 K | +10 K ambient: peak / recovery ±0.5 K |
|---|---|---|
| lambda = 40 s, Ti = 100 s | 0.01 K / 145 s | 2.19 K / 250 s |
| lambda = 30 s, Ti = 100 s | 0.01 K / 108 s | 1.78 K / 208 s |
| **lambda = 20 s, Ti = 80 s (chosen)** | **0.01 K / 79 s** | **1.30 K / 128 s** |
| lambda = 15 s, Ti = 60 s | 0.01 K / 61 s | 1.05 K / 80 s |
| lambda = 20 s, Ti = 60 s | 0.33 K / 60 s | 1.30 K / 103 s |

These come from a design-time script with the same plant, filter, quantisation and anti-windup
logic in float64. The firmware's own results on QEMU are in `results/scenario_summary.md`
(25→45: settling 80 s at 1 s telemetry resolution, consistent with this table). The more aggressive
tunings were not chosen because they rely more heavily on an assumed plant model that has not
been validated.
Reference: S. Skogestad, "Simple analytic rules for model reduction and PID controller tuning",
*Journal of Process Control* 13 (2003) 291–309.
