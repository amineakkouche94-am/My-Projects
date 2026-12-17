# Design decisions

Each decision settles a point that the original project report left open or stated in two ways
(`C1`–`C8`, see [`history.md`](history.md)). Every decision is covered by a test.

| ID | Decision | Alternatives considered | Why | Evidence |
|---|---|---|---|---|
| DD-01 | Samples are **two's complement inside the FPGA**; the UART byte stays **offset binary** (x + 32) as in the original host script, and the controller inverts bit 5 | Treat samples as unsigned 0–63 (report §1); change the host script | The DA algorithm subtracts the sign-bit plane, which is only correct for two's complement (C3). Keeping the original byte format keeps the protocol unchanged | `test_offset_binary_roundtrip_all_values`, `tb_top_level` (60 round trips), mutant M5 |
| DD-02 | Keep the **original coefficients** A = [33, 85, −11, −19] | Redesign a proper low-pass | Keeps the design faithful to the original project; the exact response is documented (non-monotonic, peak −0.58 dB at ≈190 Hz; 400 Hz −3.28 dB below 30 Hz) (C1) | `fig_freq_response.png`, `test_frequency_response_values` |
| DD-03 | Output = floor(Σ A_k x_k / 32) (5 arithmetic shifts), i.e. **4 × H(z)** with H normalised by 1/128 | Add two more shifts to match 1/128 | Matches the original reference script and impulse response [31, 82, −11, −19]; keeps 2 extra bits of resolution (C2). The gain is stated explicitly | `tb_da_exhaustive`, `test_impulse_response` |
| DD-04 | **One delay-line shift per sample** (Fill lasts one cycle); `primed` flag after K samples | Literal reading of the FSM table: K load cycles per sample | The literal reading would load four copies of the same sample and break the documented impulse response (85 instead of 31) (C4) | `tb_da_processor` (impulse, primed) |
| DD-05 | VGA pixel timing from a **clock enable** (`clock_div` → `pix_ce`), single 100 MHz clock domain | Divided clock driving flip-flops | Avoids a derived clock on general routing and the associated clock-domain crossing; standard FPGA practice | `tb_peripherals` (800 × 525 timing), `synth.sh` (`BUFG` = 1) |
| DD-06 | Add **`button_cond`** (2-FF synchroniser, debounce, one-cycle pulse) and a 2-FF **reset synchroniser** | Use raw button | "One computation per press" requires a clean single pulse; asynchronous inputs must be synchronised | `tb_top_level` part A (exactly one step per press) |
| DD-07 | Measure, not assume, the cycle count: **16 cycles start → done** | Quote 14–18 from the report | The report gives two different counts (C5) | `tb_da_processor` (min = max = 16) |
| DD-08 | Open-source synthesis with **Yosys** (multiplier census, `synth_xilinx` mapping) as a repeatable resource check | Vendor tool only | Runs in CI on every push; the multiplier census proves the datapath has no multiplier | `results/synth/SYNTH_SUMMARY.md` |
