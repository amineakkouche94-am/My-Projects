# Verification plan and results

Golden reference: `reference_model/da_model.py` (pure Python, bit-true, cross-checked against a direct-form
convolution). All testbenches are self-checking (`TB_PASS` / `TB_FAIL`, `severity failure` on error) and run
with GHDL 4.1 (`--std=08`) through `scripts/run_sim.sh`.

| ID | Level | What is checked | Method | Result |
|---|---|---|---|---|
| V-01 | model | LUT, impulse response, DA = direct form (20,000 random + 2 × 64³ exhaustive), range, offset-binary round trip, frequency-response figures | pytest (19 tests; one more, `-m slow`, covers 64⁴) | pass |
| V-02 | unit | LUT ROM = `build_lut(COEFS)` = Python values | `tb_lut_da` | pass |
| V-03 | unit | one tap, 64 values × 8 shifts, sign extension, reset | `tb_shift_register` | pass |
| V-04 | core | 5,248 samples in 6 sequences (impulse, step, DC, ±full-scale, two-tone, 5,000 random) bit-exact; latency; primed flag; reset mid-computation | `tb_da_processor` | pass, latency 16 cycles |
| V-05 | core, exhaustive | all 64⁴ = 16,777,216 tap combinations (de Bruijn sequence B(64,4), generated in VHDL) | `tb_da_exhaustive` (`make sim-full`) | pass, 16,777,216 samples, 0 mismatches (1,785 s); the one `NUMERIC_STD.TO_INTEGER: metavalue` warning in the log is issued at 0 ms, before reset |
| V-06 | unit | UART: 256-byte loopback, frame format, 115200-baud bit time (8.68 µs), framing error | `tb_uart` | pass |
| V-07 | unit | seven-segment glyphs × anodes, PWM duty (6 values), VGA sync timing, blanking, trace row | `tb_peripherals` | pass |
| V-08 | system | report Fig. 3 scenario (sw = 0x7C00 → led = 0x001F) + 60 UART round trips | `tb_top_level` | pass |
| V-09 | test quality | 6 injected faults (sign plane, logical shift, LUT entry, zm off-by-one, UART decode, baud counter) | `scripts/mutation_check.sh` | 6/6 detected |
| V-10 | static | no `$mul`/`$div` in core or top; xc7 mapping; `check -assert` | `scripts/synth.sh` | pass |
| V-11 | static | 64 port bits ↔ 64 constraints ↔ Digilent master pins | `scripts/check_xdc.py` | pass |

Coverage argument: the DA core has no internal state other than the delay line and the accumulator; the
delay line holds exactly the last 4 samples, so the exhaustive de Bruijn test covers every reachable
input condition of the arithmetic. Control-path behaviour (reset between sequences and in the middle of a computation,
primed flag) is covered by `tb_da_processor`.
