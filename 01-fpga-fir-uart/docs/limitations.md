# Design limits and next steps

## Design limits
* **Filter response.** The original coefficients A = [33, 85, −11, −19] give a gentle, non-monotonic,
  non-linear-phase response: 400 Hz is 3.28 dB below 30 Hz at fs = 1 kHz, with a peak at about 190 Hz. The
  coefficients are kept to stay faithful to the original design (DD-02).
* **Throughput.** The DA core needs 16 cycles per sample (6.25 MSps at 100 MHz); the 3-byte UART protocol limits
  the complete system to ≤ 2,304 samples/s. The host script paces samples with `time.sleep`, so the host-side
  sample rate is approximate.
* **Accumulator width.** 18 bits are kept as in the original design; the output range [−148, 144] would fit in
  9 bits.
* **Resource figures.** The LUT/FF counts come from Yosys `synth_xilinx`; Vivado's own optimisation can give
  slightly different numbers.

## Next steps
* Higher-order filter with coefficients from a proper low-pass design (for example 16 taps, Parks–McClellan),
  keeping the DA structure and the exhaustive-test approach on a reduced input width.
* Parallel DA (two bit planes per cycle) to halve the latency.
* A faster host link (higher baud rate or a FIFO with burst transfers) to lift the UART throughput limit.
