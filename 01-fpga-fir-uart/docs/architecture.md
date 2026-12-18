# Architecture

```
            ┌──────────────────────── top_level (Basys 3, 100 MHz) ─────────────────────────┐
 RsRx ──►  uart_rx ──► uart_controller ──┐                                                │
 RsTx ◄──  uart_tx ◄──┘                  │ start/x (UART mode, sw0=1)                      │
 btnU ──►  button_cond ── pulse ─────────┤ start/x (manual mode, sw0=0; x = sw[15:10])     │
 btnC ──►  2-FF reset synchroniser ──► rst (all blocks)                                    │
                                         ▼                                                 │
                         ┌──────────── da_processor ────────────┐                          │
                         │ control_unit (7-state FSM)           │                          │
                         │   │ load/init_s/add_en/sub_en/shr/dsp│                          │
                         │   ▼                                  │                          │
                         │ datapath: shift_reg_array ─► lut_da ─► adder_acc ─► output_reg ─┼─► y (18 b)
                         │           (4 × 6-bit taps)  (16×18b)   (S ± LUT, S>>1)         │
                         └──────────────────────────────────────┘                          │
   y_hold ─► led[15:0], seven_seg (hex), pwm_output (duty = y/2+128), vga_controller (trace)│
            └─────────────────────────────────────────────────────────────────────────────┘
```

## DA core (`da_processor`)
* **shift_reg_array** — K = 4 taps of `shift_register` (W = 6). On `load` the delay line shifts by one sample
  (new sample enters tap 0). Each tap holds a parallel copy (`data_out`) and a serial copy whose LSB is
  presented as `bit_out`; `shift` advances all serial copies by one bit (arithmetic, so the sign bit repeats).
  The 4 `bit_out` signals form the LUT address (bit k = tap k). `primed` rises after K loads.
* **lut_da** — combinational ROM of 16 × 18-bit signed entries, LUT[a] = Σ_{k: a_k=1} A_k.
* **adder_acc** — accumulator S with priority rst > init_s > add_en > sub_en > shr:
  `S ← S + LUT`, `S ← S − LUT` (sign plane), `S ← S >>> 1`.
* **datapath** — bit counter (cleared by `init_s`, incremented by `shr`), `zm = (bit_cnt = B−1)`.
* **output_reg** — registers S on `dsp`, one-cycle `done`.
* **control_unit** — Idle → Fill → ChrgX → ChrgSp → (Add ↔ ShifS)×5 → Add(zm: sub) → Stop → Idle.

Algorithm (LSB first), for b = 0..B−2: S ← (S + LUT[addr_b]) >>> 1; then S ← S − LUT[addr_{B−1}].
This equals floor(Σ A_k x_k / 2^{B−1}) exactly (proof sketch in the report, exhaustive check in `tb_da_exhaustive`).

Measured latency: **16 clock cycles** from the start request to the result for every sample, as counted by `tb_da_processor` (5,248 samples); in the waveform, `done` rises 15 clock edges after the edge that samples `start`. One sample per 16 cycles = 6.25 MSamples/s for the core alone.

## UART path
`uart_rx` (mid-bit sampling, framing-error pulse) → `uart_controller` (WaitHdr, WaitData, StartDA, WaitDA,
SendAck, SendHi, SendLo, WaitTx) → `uart_tx`. The sample byte is offset binary (host sends x + 32);
the controller inverts bit 5 to obtain two's complement. 5 bytes per sample at 115200 baud limit the
end-to-end rate to ≤ 2,304 samples/s; the DA core itself is not the bottleneck.

## Peripherals
* `seven_seg`: 2^18-cycle refresh counter (≈ 381 Hz full scan), active-low segments/anodes.
* `pwm_output`: prescaler 4, 8-bit counter → f_PWM = 100 MHz / 1024 ≈ 97.7 kHz.
* `clock_div` + `vga_controller`: clock *enable* every 4 cycles (25 MHz pixel rate), 800 × 525 raster,
  160-entry circular sample buffer (mapped to distributed RAM by synthesis), trace at row 240 − y/2.

## Files
| File | Role |
|---|---|
| `filter_pkg.vhd` | constants, coefficient set and DA look-up table |
| `shift_register.vhd`, `shift_reg_array.vhd`, `lut_da.vhd`, `adder_acc.vhd`, `output_reg.vhd`, `datapath.vhd` | DA datapath |
| `control_unit.vhd`, `da_processor.vhd` | 7-state FSM and the core wrapper |
| `uart_rx.vhd`, `uart_tx.vhd`, `uart_controller.vhd` | 115200 8N1 link and the `0xAA`/`0x55` protocol |
| `button_cond.vhd` | synchroniser, debounce and single pulse per button press (DD-06) |
| `seven_seg.vhd`, `pwm_output.vhd`, `clock_div.vhd`, `vga_controller.vhd`, `top_level.vhd` | board peripherals and top level |
