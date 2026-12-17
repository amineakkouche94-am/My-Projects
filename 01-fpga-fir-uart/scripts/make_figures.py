#!/usr/bin/env python3
"""Generate the verification figures of the report from real simulation outputs.

Inputs  : build/wave_da.vcd            (GHDL VCD of tb_da_processor, regenerated if missing)
          results/sim/da_rtl_outputs.csv (written by tb_da_processor)
          reference_model/ (golden model, for the frequency response)
Outputs : docs/figures/fig_wave_first_sample.png
          docs/figures/fig_freq_response.png
          docs/figures/fig_two_tone_rtl.png
          results/freq_response_table.csv
"""
from __future__ import annotations

import csv
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import plot_style as ps  # noqa: E402
from reference_model import da_model as m  # noqa: E402

ps.apply()
import matplotlib.pyplot as plt  # noqa: E402

FIG = ROOT / "docs" / "figures"
VCD = ROOT / "build" / "wave_da.vcd"
CSV = ROOT / "results" / "sim" / "da_rtl_outputs.csv"
FS = 1000.0


# --------------------------------------------------------------------------- VCD
def parse_vcd(path: Path, wanted: dict[str, str]):
    """Return {alias: [(time_ns, value_str)]} for the hierarchical names in `wanted`."""
    ids, scope, data = {}, [], {k: [] for k in wanted}
    inv = {v: k for k, v in wanted.items()}
    t = 0.0
    with open(path) as f:
        in_defs = True
        for line in f:
            tok = line.split()
            if not tok:
                continue
            if in_defs:
                if tok[0] == "$scope":
                    scope.append(tok[2])
                elif tok[0] == "$upscope":
                    scope.pop()
                elif tok[0] == "$var":
                    name = ".".join(scope + [tok[4].split("[")[0]])
                    if name in inv:
                        ids.setdefault(tok[3], []).append(inv[name])
                elif tok[0] == "$enddefinitions":
                    in_defs = False
                continue
            c = tok[0]
            if c[0] == "#":
                t = int(c[1:]) / 1e6          # fs -> ns
            elif c[0] in "01xzXZ" and len(tok) == 1:
                for a in ids.get(c[1:], []):
                    data[a].append((t, c[0]))
            elif c[0] in "bB":
                for a in ids.get(tok[1], []):
                    data[a].append((t, c[1:]))
    return data


def value_at(trace, t):
    v = None
    for tt, vv in trace:
        if tt > t:
            break
        v = vv
    return v


def to_signed(bits: str) -> int | None:
    if any(ch not in "01" for ch in bits):
        return None
    n = int(bits, 2)
    return n - (1 << len(bits)) if bits[0] == "1" and len(bits) > 1 else n


def ensure_vcd() -> None:
    if VCD.exists():
        return
    subprocess.run(["bash", "scripts/run_sim.sh", "tb_da_processor"], cwd=ROOT, check=True)
    subprocess.run(["ghdl", "-r", "--std=08", "--workdir=build", "tb_da_processor",
                    "-gG_OUT_CSV=build/wave_tmp.csv", "--vcd=build/wave_da.vcd", "--stop-time=800ns"],
                   cwd=ROOT, check=False, capture_output=True)


def fig_wave() -> None:
    ensure_vcd()
    top, dut = "tb_da_processor", "tb_da_processor.dut"
    sig = {"clk": f"{top}.clk", "start": f"{top}.start", "ready": f"{top}.ready",
           "load": f"{dut}.load", "init_s": f"{dut}.init_s", "add_en": f"{dut}.add_en",
           "shr": f"{dut}.shr", "sub_en": f"{dut}.sub_en", "zm": f"{dut}.zm", "dsp": f"{dut}.dsp",
           "done": f"{top}.done", "x_in": f"{top}.x_in", "lut_addr": f"{dut}.u_dp.lut_addr",
           "s": f"{dut}.u_dp.s", "y_out": f"{top}.y"}
    d = parse_vcd(VCD, sig)
    t_start = next(t for t, v in d["start"] if v == "1")
    t_done = next(t for t, v in d["done"] if v == "1" and t > t_start)
    t0, t1 = t_start - 20, t_done + 30
    digital = ["clk", "start", "ready", "load", "init_s", "add_en", "shr", "sub_en", "zm", "dsp", "done"]
    buses = [("x_in", "x_in (sample)"), ("lut_addr", "LUT address"), ("s", "accumulator S"), ("y_out", "y_out")]
    rows = digital + [b[0] for b in buses]
    fig, ax = plt.subplots(figsize=(7.2, 5.2))
    ax.grid(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_visible(False)
    n = len(rows)
    for i, name in enumerate(rows):
        y0 = (n - 1 - i) * 1.25
        tr = [(t, v) for t, v in d[name]]
        pts = [(t0, value_at(tr, t0))] + [(t, v) for t, v in tr if t0 < t < t1] + [(t1, None)]
        if name in digital:
            xs, ys = [], []
            for (ta, va), (tb, _) in zip(pts[:-1], pts[1:]):
                lvl = 0.8 if va == "1" else 0.0
                xs += [ta, tb]
                ys += [y0 + lvl, y0 + lvl]
            ax.plot(xs, ys, lw=1.2, color=ps.INK_SOFT if name == "clk" else ps.SERIES[0], solid_joinstyle="miter")
        else:
            for (ta, va), (tb, _) in zip(pts[:-1], pts[1:]):
                w = tb - ta
                sl = min(2.0, w / 4)
                poly_x = [ta, ta + sl, tb - sl, tb, tb - sl, ta + sl, ta]
                poly_y = [y0 + 0.4, y0 + 0.8, y0 + 0.8, y0 + 0.4, y0, y0, y0 + 0.4]
                ax.fill(poly_x, poly_y, color=ps.HIGHLIGHT_BG, ec=ps.SERIES[0], lw=0.9)
                val = to_signed(va) if va else None
                if name == "lut_addr" and va and set(va) <= {"0", "1"}:
                    val = int(va, 2)
                label = "" if val is None else str(val)
                if w > 6 and label:
                    ax.text(ta + w / 2, y0 + 0.4, label, ha="center", va="center", fontsize=6.5, color=ps.INK)
        lab = dict(buses).get(name, name)
        ax.text(t0 - 3, y0 + 0.4, lab, ha="right", va="center", fontsize=7.5, color=ps.INK)
    ax.set_yticks([])
    ax.set_xlim(t0 - 1, t1)
    ax.set_xlabel("simulation time (ns), 100 MHz clock")
    ax.set_title(f"DA core, first sample x = +31 after reset: y = 31 after {int(round((t_done - t_start) / 10))} cycles")
    ps.save(fig, FIG / "fig_wave_first_sample.png")
    print(f"wave: start {t_start} ns, done {t_done} ns")


def fig_freq() -> None:
    fs = [i * 0.5 for i in range(0, 1001)]
    mag = [20 * math.log10(abs(m.frequency_response(f / FS))) for f in fs]
    h30 = 20 * math.log10(abs(m.frequency_response(30 / FS)))
    h400 = 20 * math.log10(abs(m.frequency_response(400 / FS)))
    ipk = max(range(len(mag)), key=lambda i: mag[i])
    with open(ROOT / "results" / "freq_response_table.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["f_hz", "f_norm", "mag", "mag_db", "phase_deg"])
        for fh in (0, 30, 50, 100, 150, 190, 200, 250, 300, 350, 400, 450, 500):
            h = m.frequency_response(fh / FS)
            w.writerow([fh, fh / FS, f"{abs(h):.4f}", f"{20 * math.log10(abs(h)):.2f}",
                        f"{math.degrees(math.atan2(h.imag, h.real)):.2f}"])
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.plot(fs, mag, color=ps.SERIES[0])
    ax.plot([30, 400], [h30, h400], "o", color=ps.SERIES[0], ms=6, mec="white", mew=1.5)
    ax.plot([400], [h30 - 20], "o", mfc="white", mec=ps.SERIES[1], ms=7, mew=1.6)
    ax.annotate(f"30 Hz: {h30:.2f} dB", (30, h30), (60, h30 - 5.5), fontsize=8, color=ps.INK,
                arrowprops=dict(arrowstyle="-", color=ps.NEUTRAL, lw=0.8))
    ax.annotate(f"400 Hz: {h400:.2f} dB\n({h400 - h30:+.2f} dB vs 30 Hz)", (400, h400), (300, h400 - 9),
                fontsize=8, color=ps.INK, arrowprops=dict(arrowstyle="-", color=ps.NEUTRAL, lw=0.8))
    ax.annotate("level a 20 dB attenuation\nwould require", (400, h30 - 20),
                (130, h30 - 19.5), fontsize=8, color=ps.INK, va="center",
                arrowprops=dict(arrowstyle="-", color=ps.NEUTRAL, lw=0.8))
    ax.annotate(f"peak {mag[ipk]:.2f} dB at {fs[ipk]:.0f} Hz", (fs[ipk], mag[ipk]), (fs[ipk] + 40, mag[ipk] + 1.6),
                fontsize=8, color=ps.INK, arrowprops=dict(arrowstyle="-", color=ps.NEUTRAL, lw=0.8))
    ax.set_xlim(0, 500)
    ax.set_ylim(-26, 2.5)
    ax.set_xlabel("frequency (Hz), fs = 1 kHz")
    ax.set_ylabel("|H| (dB), H(z) = Σ A_k z^-k / 128")
    ax.set_title("Magnitude response of A = [33, 85, −11, −19] / 128")
    ps.save(fig, FIG / "fig_freq_response.png")


def fig_two_tone() -> None:
    allrows = [r for r in csv.DictReader(open(CSV)) if r["seq_id"] == "4"]
    assert len(allrows) == 200 and all(r["y_rtl"] == r["y_model"] for r in allrows)
    rows = allrows[:120]
    n = list(range(len(rows)))                      # index within the two-tone sequence
    x = [int(r["x"]) for r in rows]
    yr = [int(r["y_rtl"]) for r in rows]
    ym = [int(r["y_model"]) for r in rows]
    assert yr == ym, "RTL and model disagree - figure would be misleading"
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.6, 4.2), sharex=True, gridspec_kw={"hspace": 0.35})
    a1.plot(n, x, color=ps.NEUTRAL, lw=1.4)
    a1.set_title("Input x[n]: 20·sin(2π·30n/fs) + 8·sin(2π·400n/fs), 6-bit two's complement")
    a1.set_ylabel("x (LSB)")
    a1.set_ylim(-34, 34)
    a2.plot(n, yr, color=ps.SERIES[0], lw=1.6, label="RTL (GHDL)")
    a2.plot(n, ym, "o", color=ps.SERIES[1], ms=2.6, label="golden model")
    a2.set_title("Output y[n] = floor(Σ A_k x[n−k] / 32)", pad=16)
    a2.set_ylabel("y (LSB)")
    a2.set_xlabel("sample index n (first 120 of 200; RTL = model on all 200)")
    a2.legend(loc="lower right", bbox_to_anchor=(1.0, 1.13), ncol=2, markerscale=2.0)
    a2.set_ylim(-80, 80)
    ps.save(fig, FIG / "fig_two_tone_rtl.png")


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    fig_wave()
    fig_freq()
    fig_two_tone()
    print("figures written to", FIG.relative_to(FIG.parents[1]))
