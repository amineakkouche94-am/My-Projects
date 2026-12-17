# History of the design

## Original project (2025–2026)
"Design and Implementation of a FIR Filter Processor Based on Distributed Arithmetic Architecture", module
"Modélisation et Synthèse de Circuits Logiques", École Nationale Polytechnique, Département d'Électronique,
academic year 2025–2026. The design was developed in Vivado for the Basys 3 board. The project report is not
reproduced here; the one simulation screenshot it contains is kept as
[`figures/original_vivado_behavioural_sim.png`](figures/original_vivado_behavioural_sim.png) (Vivado behavioural
simulation of the top level: `sw = 0x7C00 → led = 0x001F`, `an = 1110`, `seg = 0001110`). `tb_top_level`
reproduces that scenario.

## 2026 edition (this repository)
The source files were rebuilt in 2026 from the report: five files follow listings printed in it
(`filter_pkg`, `shift_register`, `adder_acc`, `control_unit`, `uart_controller`), the others follow its
descriptions and block diagrams. The edition adds a bit-true Python model, seven self-checking testbenches, an
exhaustive test of all 16,777,216 tap combinations, fault injection, a Yosys multiplier census and a pin check.

## Points clarified during the rebuild
| # | Point | Resolution in this edition |
|---|---|---|
| C1 | Frequency response at 400 Hz | Computed exactly: −6.32 dB absolute, −3.28 dB relative to 30 Hz (`figures/fig_freq_response.png`) |
| C2 | Gain of the hardware | floor(ΣA·x/32) = 4 × H(z) with H normalised by 1/128, stated explicitly (DD-03) |
| C3 | Sample format | DA arithmetic in two's complement; the host sends offset binary x + 32 (DD-01) |
| C4 | FSM sample loading | one sample loaded per output, not per bit plane (DD-04) |
| C5 | Cycle count per sample | measured: 16 cycles (DD-07) |
| C6 | Sign-bit plane in the Horner form | placed on S_{B−1} (report equation corrected) |
| C7 | Accumulator width | 18 bits kept; the output range [−148, 144] needs 9 bits |
| C8 | Throughput | the report quoted 5.56 MSps (18 cycles); measured 16 cycles give 6.25 MS/s for the core, and the UART protocol limits the system to ≤ 2,304 samples/s |

## Artefacts and how they are produced
| Artefact | Produced by |
|---|---|
| `results/sim/*.log`, `results/sim/da_rtl_outputs.csv` | `scripts/run_sim.sh` (GHDL 4.1) |
| `results/sim/mutation_check.txt` | `scripts/mutation_check.sh` |
| `results/synth/*` | `scripts/synth.sh` (Yosys 0.33 with the GHDL plugin) |
| `results/xdc_check.txt` | `scripts/check_xdc.py` |
| `docs/figures/*.png` | `scripts/make_figures.py` from the files above |

SHA-256 of every result file: `results/MANIFEST.md`.
