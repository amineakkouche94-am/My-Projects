# Metric definitions

Implemented in `sil/metrics.py`, tested in `tests/test_metrics.py` against signals with known answers (first-order
and second-order step responses, sines, constants, non-uniform sampling). Performance metrics are computed on the
**true block temperature** T_b at the 10 Hz control rate, because that is the physical quantity the unit should
control. Crossing instants are linearly interpolated between samples.

For a step at t0 from y0 = y(t0) towards reference r, with step size d = r − y0, over the segment [t0, t1]:

| Metric | Definition | Unit | Test |
|---|---|---|---|
| overshoot | max(0, max sign(d)·(y − r)); percent: 100·overshoot/abs(d) | K, % | second-order: exp(−ζπ/√(1−ζ²)) |
| rise time | t(y crosses y0 + 0.9d) − t(y crosses y0 + 0.1d), first crossings | s | first-order: τ ln 9 |
| settling time | from t0 until abs(y − r) ≤ band for every later sample of the segment, using the interpolated entry instant; *None* if the last sample is outside the band | s | first-order: τ ln(abs(d)/band) |
| steady-state error | mean(r − y) over the last 30 s of the segment | K | first-order → 0 |
| RMSE | sqrt((1/T) ∫ (r − y)² dt), trapezoidal; r may vary with time | K | sine: A/√2 |
| IAE | ∫ abs(r − y) dt | K·s | sine: 2A/π · T |
| control effort | ∫ u dt (u = duty 0…1); energy ∫ P dt | s; J | constant input |
| total variation | Σ abs(u_k − u_(k−1)) | – | step input |
| peak deviation | max abs(y − r) after a disturbance | K | rectangular pulse |
| recovery time | settling time measured from the disturbance instant | s | as settling |
| detection latency | t(first sample with the expected fault bit latched, at or after injection) − t_injection | s | every fault bit (regression test for a bug found during development) |

Band: ±0.5 K unless stated. Latency resolution: one control period (0.1 s).
