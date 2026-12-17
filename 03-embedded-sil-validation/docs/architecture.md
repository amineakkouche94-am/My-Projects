# Architecture

```text
 ┌───────────────────────── Python (sil/) ──────────────────────────┐        ┌──── C, unchanged ────┐
 │ scenarios.py  catalogue: events + acceptance checks              │        │ vendor/tcu_core/     │
 │ harness.py    integer-ms scheduler, ZOH, event injection, trace  │ ctypes │  tcu.c  tcu_pi.c     │
 │ plant.py      3-node thermal model, Euler / RK4 / exact ZOH      │◄──────►│  tcu_signal.c        │
 │ io_models.py  sensor + N-bit ADC + faults; PWM actuator + faults │        │  tcu_protocol.c      │
 │ metrics.py    step and disturbance metrics, detection latency    │        │ shim/sil_layout.c    │
 │ sensitivity.py numerical, OAT, gains, ADC, noise, Monte Carlo     │        │  (struct layout table)│
 │ __main__.py   CLI runner, result files, exit status              │        └── build/libtcu_sil.so┘
 └──────────────────────────────────────────────────────────────────┘
```

## Controller under test

The C files in `vendor/tcu_core` are copied byte for byte from the P2 project (`02-virtual-stm32-control-unit/tcu_core`) at tag `tcu-core-v1.0.0`
(full commit in `vendor/VENDORED_FROM.md`). `vendor/SHA256SUMS` is checked by `tests/test_vendor.py`, so an edit
to the controller makes the test suite fail. The SIL build compiles them for the host with
`-std=c11 -O2 -fPIC -ffp-contract=off` into a shared library. `-ffp-contract=off` forbids fused multiply-add,
so that float results do not depend on whether the host compiler contracts expressions. The controller uses
`float` (IEEE single precision) as on the Cortex-M4F.

The only added C file, `shim/sil_layout.c`, exports `sizeof` and `offsetof` for every field of the public
structures. At load time `sil/tcu_ffi.py` compares that table (73 entries) with the ctypes declarations and checks
`TCU_API_VERSION`, so a structure change in the C header cannot be silently misread by Python.

## Timing

All times are integers in milliseconds, so event instants are exact and runs are bit-reproducible.

```text
 t = k·100 ms ── plant sub-steps of 10 ms with power held ── t = (k+1)·100 ms
      │            environment events applied at the first          │
      │            sub-step boundary at or after their time         │
      ▼                                                             ▼
  sample sensor → attach ≤ 1 queued command → tcu_step → new duty applied for the next period (ZOH)
```

This is the schedule of the P2 firmware, where the control task samples right after the tick and writes the
timer compare register. There is no added computation delay. Supply and actuator events change the delivered
power immediately, using the last duty command.

## Cross-check with P2

`run_p2_compat` replaces the three-node plant with a float32 copy of P2's single-node model (`P2CompatPlant`)
and replays the operator commands of P2's host runs. The resulting traces equal P2's recorded truth logs row by
row (4800 and 5000 rows, `tests/data/`). The same controller, timing and model therefore give the same numbers in both
projects, which validates the binding and the scheduler.

## Outputs

`python3 -m sil all` writes `results/scenarios/<name>.csv.gz` (full trace, 18 signals at 10 Hz) and
`<name>.log.txt` (injections, commands, faults, state changes), plus `scenario_checks.csv/.md`,
`scenario_summary.csv` and `scenario_stats.json`. It also writes `results/sensitivity/*.csv`. The gzip files are
written with mtime 0, so identical runs give identical bytes and SHA-256 sums.
