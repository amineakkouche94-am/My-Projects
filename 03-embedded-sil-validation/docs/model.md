# Plant, sensor and actuator models

Parameter values keep the total heat capacity (40 J/K) and loss resistance (2.5 K/W) of the P2 model, so that results
stay comparable. The sensitivity studies vary each of them (`docs/findings.md`).

## Thermal plant (three lumped nodes)

```text
C_h dT_h/dt  = P − (T_h − T_b)/R_hb                      heater element
C_b dT_b/dt  = (T_h − T_b)/R_hb − (T_b − T_amb)/R_ba     block (the controlled object)
τ_s dT_s/dt  = T_b − T_s                                 sensor body (first-order lag)
```

| Symbol | Value | Status | Meaning |
|---|---|---|---|
| C_h | 4 J/K | ASSUMED | element, sheath and clamp |
| C_b | 36 J/K | ASSUMED | about 40 g of aluminium at 0.9 J/(g·K) |
| R_hb | 0.5 K/W | ASSUMED | contact resistance from element to block |
| R_ba | 2.5 K/W | ASSUMED (same as P2) | convection and mounting losses |
| τ_s | 3 s | ASSUMED | sensor in a drilled hole with thermal paste |
| P_nom, V_nom | 30 W at 12 V | ASSUMED | resistive element, P = P_nom (V/V_nom)² d |
| T_amb | 25 °C, with scripted steps | scenario input | |

Derived quantities (checked in `tests/test_plant.py` against closed-form expressions):
- static gain of the block: R_ba = 2.5 K/W, i.e. 75 K at full power;
- eigenvalues: dominant time constant **100.2 s**, heater–block exchange **1.8 s**, sensor **3 s**;
- linear and time-invariant: x' = A x + B P + E T_amb.

Assumptions that are **not** modelled: spatial gradients inside the block, radiation and temperature-dependent
convection, heater resistance change with temperature, sensor self-heating, transport delay, and PWM ripple. The
1 kHz PWM is averaged, which is valid because the fastest thermal mode (1.8 s) is about 1800 times slower than the
PWM period.

## Solvers and time step

| Solver | Use |
|---|---|
| exact zero-order hold: `expm` of the augmented matrix, inputs constant over the step | default, 10 ms sub-steps |
| classical RK4 | cross-check |
| forward Euler | the method used in P2, for comparison |

Inputs change only at control instants (duty) or at scripted event instants (ambient, supply, faults), which all lie
on the 10 ms grid, so the ZOH solution is exact apart from floating-point rounding. The numerical study
(`results/sensitivity/numerical_study.csv`) shows RK4 and ZOH within 1e-10 K of the 1 ms reference. Euler at 10 ms
differs by 1.3 mK, which is enough to change some ADC codes. `expm` uses scaling and squaring with a Taylor series and is
tested against eigen-decomposition results.

## Sensor and ADC

`V = 0.5 V + offset_error + 0.010 V/°C · (1 + gain_error) · T_s + n`, with n white Gaussian (seeded PCG64). Then an
ideal N-bit ADC: `code = clamp(floor(V / 3.3 V · (2^N − 1) + 0.5), 0, 2^N − 1)`. Defaults are the ideal sensor and
12 bits (0.0806 °C per code). Offset, gain error and noise are **study parameters**: the project does not claim any
accuracy figure for a real part.

Fault modes: `open` (code 0), `short` (full scale), `stuck` (last code repeated), `dropout` (no fresh conversion),
`intermittent` (k of every n conversions missing), `spike` (one sample offset by a given voltage).

When the ADC resolution changes, the harness rescales the controller's `adc_full_scale`, `raw_min` and `raw_max`
through the public configuration structure. The core itself is not changed.

## Actuator

Duty quantised to 1/1000 (TIM3 resolution in P2), clamped to [0, 1]. Power P = P_nom (V/V_nom)² · d. Fault modes:
`stuck_on` (full power whatever the command), `open` (no power), `stuck_at` (fixed duty).
