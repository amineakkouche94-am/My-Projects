#!/usr/bin/env python3
"""Write results/freq_response_table.csv from the golden model (exact complex response)."""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reference_model import da_model as m  # noqa: E402

FS = 1000.0
with open(ROOT / "results" / "freq_response_table.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["f_hz", "f_norm", "mag", "mag_db", "phase_deg"])
    for fh in (0, 30, 50, 100, 150, 190, 200, 250, 300, 350, 400, 450, 500):
        h = m.frequency_response(fh / FS)
        w.writerow([fh, fh / FS, f"{abs(h):.4f}", f"{20 * math.log10(abs(h)):.2f}",
                    f"{math.degrees(math.atan2(h.imag, h.real)):.2f}"])
print("results/freq_response_table.csv written")
