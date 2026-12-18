# History of the design

## First version (2025–2026)
"Design and Implementation of a FIR Filter Processor Based on Distributed Arithmetic Architecture", module
"Modélisation et Synthèse de Circuits Logiques", École Nationale Polytechnique, Département d'Électronique,
academic year 2025–2026. The design was developed in Vivado for the Basys 3 board. The behavioural simulation of
the top level is kept as [`figures/original_vivado_behavioural_sim.png`](figures/original_vivado_behavioural_sim.png)
(`sw = 0x7C00 → led = 0x001F`, `an = 1110`, `seg = 0001110`); `tb_top_level` checks the same scenario.

## 2026 version (this folder)
The VHDL was cleaned up and moved to VHDL-2008, the UART link was added, and the verification was made
self-checking: a bit-true Python model, seven testbenches, an exhaustive test of all 16,777,216 tap combinations,
fault injection, a Yosys multiplier census and a pin check against the Digilent master XDC.

## Points settled in the 2026 version
| # | Point | Resolution |
|---|---|---|
| C1 | Frequency response at 400 Hz | Computed exactly: −6.32 dB absolute, −3.28 dB relative to 30 Hz (`figures/octave_freq_response.png`) |
| C2 | Gain of the hardware | floor(ΣA·x/32) = 4 × H(z) with H normalised by 1/128, stated explicitly (DD-03) |
| C3 | Sample format | DA arithmetic in two's complement; the host sends offset binary x + 32 (DD-01) |
| C4 | FSM sample loading | one sample loaded per output, not per bit plane (DD-04) |
| C5 | Cycle count per sample | measured: 16 cycles (DD-07) |
| C6 | Sign-bit plane in the Horner form | placed on S_{B−1} (equation corrected) |
| C7 | Accumulator width | 18 bits kept; the output range [−148, 144] needs 9 bits |
| C8 | Throughput | the first version quoted 5.56 MSps (18 cycles); the measured 16 cycles give 6.25 MS/s for the core, and the UART protocol limits the system to ≤ 2,304 samples/s |

## Artefacts and how they are produced
| Artefact | Produced by |
|---|---|
| `results/sim/*.log`, `results/sim/da_rtl_outputs.csv` | `scripts/run_sim.sh` (GHDL 4.1) |
| `results/sim/mutation_check.txt` | `scripts/mutation_check.sh` |
| `results/synth/*` | `scripts/synth.sh` (Yosys 0.33 with the GHDL plugin) |
| `results/xdc_check.txt` | `scripts/check_xdc.py` |
| `docs/figures/gtkwave_*.png` | `scripts/gtkwave/capture.sh` (GTKWave on the GHDL waveform dump) |
| `docs/figures/yosys_datapath_schematic.png` | `scripts/schematic.sh` (Yosys `show` + Graphviz) |
| `docs/figures/octave_freq_response.png` | `matlab/fir_response.m` (GNU Octave 8.4) |

SHA-256 of every result file: `results/MANIFEST.md`.
