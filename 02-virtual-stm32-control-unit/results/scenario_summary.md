# Scenario summary (QEMU netduinoplus2 runs, simulated plant)

Source: `results/qemu/*.uart.txt` and `*.semihost.txt`, produced by `make test`; computed by `scripts/compute_metrics.py`. Latency = first FAULT event time minus the scripted injection time (control period 100 ms).

| Scenario | State sequence | First fault | t [s] | Latency [s] | True T max [degC] | Frames | Overruns | Stack [B] |
|---|---|---|---|---|---|---|---|---|
| nominal | INIT > IDLE > RUN > IDLE | none |  |  | 55.17 | 487 | 0 | 540 |
| disturbance | INIT > IDLE > RUN | none |  |  | 46.29 | 504 | 0 | 540 |
| sensor_open | INIT > IDLE > RUN > FAULT > IDLE > RUN | SENSOR_LOW | 150.2 | 0.2 | 44.97 | 311 | 0 | 540 |
| sensor_short | INIT > IDLE > RUN > FAULT | SENSOR_HIGH | 30.2 | 0.2 | 39.75 | 66 | 0 | 540 |
| sensor_stuck | INIT > IDLE > RUN > FAULT | NO_RESPONSE | 62.0 | 59.5 | 58.84 | 207 | 0 | 540 |
| sensor_stale | INIT > IDLE > RUN > FAULT | STALE | 30.5 | 0.5 | 39.83 | 66 | 0 | 540 |
| heater_stuck_on | INIT > IDLE > RUN > WARN > FAULT | OVERTEMP | 230.6 | 130.6 | 97.25 | 408 | 0 | 540 |
| heater_open | INIT > IDLE > RUN > FAULT | NO_RESPONSE | 61.0 | 59.0 | 25.75 | 206 | 0 | 540 |
| warning_recover | INIT > IDLE > RUN > WARN > RUN | none |  |  | 75.36 | 506 | 0 | 540 |
| protocol | INIT > IDLE > RUN > IDLE | none |  |  | 27.94 | 43 | 0 | 540 |

## Step and disturbance metrics (filtered temperature, 1 s telemetry resolution)

| Segment | Overshoot [K] | Rise 10-90 % [s] | Settling +/-0.5 K [s] | Final error [K] |
|---|---|---|---|---|
| 25 -> 45 degC | 0.01 | 48 | 80 | 0.00 |
| 45 -> 55 degC | 0.16 | 39 | 51 | 0.08 |

Ambient +10 K at 250 s: peak deviation 1.30 K, back within +/-0.5 K after 128 s.
