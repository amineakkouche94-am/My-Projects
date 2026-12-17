# Design limits and next steps

- **Execution platform.** The controller C code runs on the development host (x86-64, GCC, `-ffp-contract=off`) at
  10 Hz of simulated time. Running the same scenarios with the controller on the STM32 (processor-in-the-loop, then
  hardware-in-the-loop with a real-time plant) is the next step; the scenario files and metrics are reusable as they are.
- **Plant parameters.** Heat capacities, resistances, the sensor time constant and the heater rating keep the totals of
  the P2 model (`docs/model.md`). For a real heater, identify them with a step test and rerun the campaign; the
  Monte Carlo study shows which parameters matter most (loss resistance, r = −0.77 with settling time).
- **Sensor and actuator.** Noise, offset and gain errors are study inputs. The results set two requirements for the
  front end: noise below about 6 mV RMS for the rate check, and calibration to about ±5 mV offset and ±1 % gain to keep
  the true temperature within ±1 K (uncalibrated sensor errors reach 1.9 K).
- **Unmodelled physics:** spatial gradients, radiation, temperature-dependent convection and heater resistance,
  sensor self-heating, transport delay, PWM ripple, supply ripple, EMC.
- **Timing is idealised.** No computation delay, jitter or interrupt latency; the control step uses the sample
  taken at the same instant. P2 checks the 10 ms schedule on QEMU.
- **Floating point.** The core runs in single precision on the host with FMA contraction disabled. The Cortex-M4F FPU
  is IEEE single precision too; the P2 host/QEMU byte-identical UART streams show the same behaviour on the Arm build.
- **Scenario space.** 18 scenarios, 200 Monte Carlo plants, single faults (no combined faults) and one setpoint
  profile. Combined faults are the next extension.
- **Fixes for F-1 and F-2.** Feed-forward, back-calculation anti-windup and a bumpless start are proposed in
  `docs/findings.md`. The controller under test is kept at tag `tcu-core-v1.0.0` so the findings stay reproducible;
  each fix belongs in a new core version with its own regression run.
- **Thermal runaway protection** cannot be provided by firmware alone (`heater_stuck_on`). A product adds an
  independent hardware cut-out.
