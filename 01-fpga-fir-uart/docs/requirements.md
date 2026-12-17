# Requirements — fpga-fir-uart

Source of each requirement: **H** = stated in the original project report, **R** = added or made precise in
the 2026 edition (see `design-decisions.md`).

| ID | Requirement | Src | Verified by |
|---|---|---|---|
| FR-01 | 4-tap FIR, integer coefficients A = [33, 85, −11, −19] (nominal scale 1/128) | H | `tb_lut_da`, `test_lut_matches_listing` |
| FR-02 | Multiplier-less distributed-arithmetic (DA) datapath: 16-entry LUT, bit-serial shift-accumulate, sign-bit plane subtracted | H | `synth.sh` multiplier census ($mul = 0) |
| FR-03 | Input: 6-bit two's-complement samples x ∈ [−32, 31] inside the FPGA | R (DD-01) | `tb_shift_register`, `tb_da_processor` |
| FR-04 | Output y[n] = floor(Σ A_k·x[n−k] / 32), bit-exact for every possible tap combination | R (DD-03) | `tb_da_exhaustive` (16,777,216 combinations) |
| FR-05 | Exactly one delay-line shift per new sample; `primed` flag after K samples | R (DD-04) | `tb_da_processor` (primed check, impulse response) |
| FR-06 | 18-bit signed accumulator/output (range actually used: [−148, 144]) | H | `test_output_range_and_width` |
| FR-07 | UART 115200 baud 8N1 at 100 MHz (divisor 868); host frame `0xAA`, sample byte (offset binary x+32); reply `0x55`, y[15:8], y[7:0] | H + R (DD-01) | `tb_uart`, `tb_top_level` |
| FR-08 | Manual mode: sw(0)=0, sample on sw(15:10), one filter step per debounced btnU press; LEDs show y[15:0] | H + R (DD-06) | `tb_top_level` part A (report Fig. 3 scenario) |
| FR-09 | Seven-segment display: y[15:0] in hexadecimal, 4-digit time multiplexing | H | `tb_peripherals` |
| FR-10 | 8-bit PWM output with duty = y/2 + 128 (for an external RC filter) | H + R | `tb_peripherals` (duty measurement) |
| FR-11 | VGA 640×480 @ 60 Hz timing (800 × 525 at 25 MHz pixel enable) with a 160-sample trace | H + R | `tb_peripherals` (sync timing, trace position) |
| NFR-01 | Single clock domain (100 MHz); no derived clocks; asynchronous inputs synchronised | R (DD-05, DD-06) | code review, `synth.sh` (`check -assert`) |
| NFR-02 | Every pin assignment matches the Digilent Basys 3 master constraints | R | `check_xdc.py` |
| NFR-03 | All verification reproducible with open-source tools only (GHDL, Yosys, Python) | R | `reproduce.sh`, CI workflow |

Out of scope of this edition: analogue quality of the PWM reconstruction filter and a coefficient re-design.
