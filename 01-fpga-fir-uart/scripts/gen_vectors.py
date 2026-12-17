#!/usr/bin/env python3
"""Generate test-vector files for the VHDL testbenches from the golden model.

Outputs (tb/vectors/):
  lut.txt          addr expected_value                      (16 lines)
  da_vectors.txt   seq_id x y_expected                      (all deterministic sequences)
  uart_two_tone.txt  byte_sent y_expected                   (first N samples of the 30+400 Hz mix)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reference_model import da_model as m          # noqa: E402
from reference_model import signals as sig         # noqa: E402

OUT = ROOT / "tb" / "vectors"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "lut.txt", "w") as f:
        for a, v in enumerate(m.lut_table()):
            f.write(f"{a} {v}\n")

    seqs = sig.all_sequences()
    n_total = 0
    with open(OUT / "da_vectors.txt", "w") as f, open(OUT / "da_vectors_index.csv", "w") as idx:
        idx.write("seq_id,name,length\n")
        for sid, (name, xs) in enumerate(seqs.items()):
            ys = m.filter_sequence(xs)
            # independent cross-check with the direct form before writing
            taps = [0] * m.K
            for x, y in zip(xs, ys):
                taps = [x] + taps[:-1]
                assert y == m.direct_output(taps), (name, x, y)
                f.write(f"{sid} {x} {y}\n")
            idx.write(f"{sid},{name},{len(xs)}\n")
            n_total += len(xs)

    xs = sig.two_tone(n=60)
    ys = m.filter_sequence(xs)
    with open(OUT / "uart_two_tone.txt", "w") as f:
        for x, y in zip(xs, ys):
            f.write(f"{m.to_offset_binary(x)} {y}\n")
    print(f"lut.txt: 16 entries; da_vectors.txt: {n_total} samples in {len(seqs)} sequences; uart_two_tone.txt: {len(xs)} samples")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
