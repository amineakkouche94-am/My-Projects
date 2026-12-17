#!/usr/bin/env python3
"""Figures for README and report, generated only from files in results/ (no simulation here)."""
from __future__ import annotations

import csv
import gzip
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plot_style as ps  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "figures"


def trace(name: str) -> dict[str, np.ndarray]:
    with gzip.open(RES / "scenarios" / f"{name}.csv.gz", "rt") as fh:
        rows = list(csv.DictReader(fh))
    return {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}


def table(name: str) -> list[dict]:
    return list(csv.DictReader(open(RES / "sensitivity" / f"{name}.csv")))


def num(v: str) -> float:
    return float(v) if v not in ("", "nan") else math.nan


def temp_lines(ax, tr, t0=None, t1=None, sp=True):
    t = tr["t_s"]
    m = np.ones_like(t, dtype=bool)
    if t0 is not None:
        m &= t >= t0
    if t1 is not None:
        m &= t <= t1
    ax.plot(t[m], tr["block_c"][m], color=ps.SERIES[0], lw=4.0, alpha=0.45, label="block (true, model)")
    ax.plot(t[m], tr["filt_c"][m], color=ps.SERIES[1], lw=1.2, label="filtered reading (controller)")
    if sp:
        ax.plot(t[m], tr["setpoint_c"][m], color=ps.NEUTRAL, lw=1.0, ls="--", label="setpoint")
    ax.set_ylabel("Temperature [°C]")


def vline(ax, x, text, y=0.04, ha="left"):
    ax.axvline(x, color=ps.INK_SOFT, lw=0.8, ls=":")
    ax.text(x + (1 if ha == "left" else -1) * 0.006 * (ax.get_xlim()[1] - ax.get_xlim()[0]), y, text,
            transform=ax.get_xaxis_transform(), fontsize=7.5, color=ps.INK_SOFT, ha=ha)


def fig_tracking():
    tr = trace("reference_tracking")
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 5.0), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    temp_lines(a, tr)
    a.set_title("Setpoint profile 45 / 55 / 40 / 60 °C (scenario reference_tracking)")
    a.legend(loc="upper left", ncol=3)
    a.set_ylim(22, 68)
    a.axvspan(550, 800, color=ps.HIGHLIGHT_BG, zorder=0)
    a.text(675, 23.5, "F-1: slow approach from above", ha="center", fontsize=7.5, color=ps.INK_SOFT)
    t = tr["t_s"]
    b.plot(t, tr["duty_cmd"], color=ps.SERIES[0], lw=1.2, label="duty command")
    b.plot(t, tr["integral"], color=ps.SERIES[2], lw=1.6, label="PI integral term")
    b.set_ylabel("Fraction of full power")
    b.set_xlabel("Time [s]")
    b.legend(loc="upper right", ncol=2)
    b.set_ylim(-0.05, 1.12)
    ps.save(fig, OUT / "fig_tracking.png")


def fig_faults():
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 5.6))
    # (scenario, x-range, title, injection time, label heights for "injected" / "latched")
    panels = [("sensor_dropout_persistent", 195, 206, "Conversions stop at 200 s → STALE", 200.0, (0.9, 0.62)),
              ("sensor_stuck_heating", 0, 120, "Reading frozen at 2.5 s → NO_RESPONSE", 2.5, (0.9, 0.5)),
              ("heater_stuck_on", 150, 600, "Heater switch shorted at 200 s → OVERTEMP", 200.0, (0.9, 0.04)),
              ("reset_recovery", 180, 450, "Open sensor, RESET refused, repair, restart", 200.0, (None, None))]
    for ax, (name, t0, t1, title, t_inj, (y_inj, y_lat)) in zip(axes.flat, panels, strict=True):
        tr = trace(name)
        temp_lines(ax, tr, t0, t1, sp=False)
        ax.set_title(title, fontsize=8.5)
        ax.set_xlim(t0, t1)
        lat = np.flatnonzero((tr["faults_latched"] > 0) & (tr["t_s"] >= t_inj))
        if y_inj is not None:
            vline(ax, t_inj, "fault injected", y_inj)
        if lat.size and y_lat is not None:
            t_l = tr["t_s"][lat[0]]
            delay = t_l - t_inj
            text = f"latched (+{delay:.1f} s)" if y_inj is not None else f"open at {t_inj:g} s, latched +{delay:.1f} s"
            vline(ax, t_l, text, y_lat)
        ax.set_xlabel("Time [s]")
    ax = axes[1, 1]
    for t_c in (210.0, 220.0, 230.0):
        ax.axvline(t_c, color=ps.INK_SOFT, lw=0.8, ls=":")
    ax.text(0.97, 0.06, "200.0 s open, latched 200.2 s\n210 s RESET refused (REJ_ACTIVE)\n220 s repaired\n"
            "230 s RESET OK, 231 s START", transform=ax.transAxes, ha="right", va="bottom", fontsize=7,
            color=ps.INK_SOFT, linespacing=1.4)
    axes[0, 0].legend(loc="lower left", fontsize=7)
    axes[0, 0].set_ylim(43.5, 46.5)
    fig.tight_layout()
    ps.save(fig, OUT / "fig_faults.png")


def fig_stuck_regulating():
    tr = trace("sensor_stuck_regulating")
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    temp_lines(ax, tr, 200, 900)
    ax.plot(tr["t_s"], tr["ambient_c"], color=ps.SERIES[2], lw=1.2, label="ambient (model input)")
    ax.set_xlim(200, 900)
    ax.set_title("Reading frozen at 300 s while regulating, ambient −10 K at 400 s: not detected")
    vline(ax, 300, "sensor frozen", 0.5)
    vline(ax, 400, "ambient 25 → 15 °C", 0.6)
    ax.set_xlabel("Time [s]")
    ax.legend(loc="center right", fontsize=7.5)
    ps.save(fig, OUT / "fig_stuck_regulating.png")


DISPLAY = {"heat capacity C_h + C_b": r"heat capacity $C_h + C_b$", "loss resistance R_ba": r"loss resistance $R_{ba}$",
           "contact resistance R_hb": r"contact resistance $R_{hb}$",
           "sensor time constant tau_s": r"sensor time constant $\tau_s$", "supply voltage": "supply voltage"}


def fig_tornado():
    rows = table("oat")
    nom = rows[0]
    params = list(dict.fromkeys(r["parameter"] for r in rows[1:]))
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0), sharey=True)
    for ax, key, label, limit in ((axes[0], "settling_s", "Step settling ±0.5 K [s]", 120.0),
                                  (axes[1], "dist_peak_k", "Disturbance peak [K]", 2.0)):
        base = num(nom[key])
        for i, p in enumerate(params):
            lo, hi = [r for r in rows if r["parameter"] == p]
            for r, color in ((lo, ps.SERIES[0]), (hi, ps.SERIES[1])):
                v = num(r[key])
                ax.barh(i, v - base, left=base, height=0.55, color=color,
                        label=("low factor" if r is lo else "high factor") if i == 0 else None)
                ax.text(v + (1 if v >= base else -1) * 0.01 * base, i, f"×{float(r['factor']):g}", va="center",
                        ha="left" if v >= base else "right", fontsize=7, color=ps.INK_SOFT)
        ax.axvline(base, color=ps.INK, lw=0.8)
        ax.axvline(limit, color=ps.NEUTRAL, lw=1.0, ls="--")
        ax.set_xlabel(label)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(range(len(params)), [DISPLAY.get(p, p) for p in params])
    axes[0].invert_yaxis()
    axes[0].set_xlim(40, 165)
    axes[1].set_xlim(0.9, 2.2)
    axes[0].set_title("One-at-a-time variation (nominal = black line, limit = dashed)")
    axes[1].legend(loc="upper right", fontsize=7, frameon=True, framealpha=1.0, edgecolor="none")
    ps.save(fig, OUT / "fig_tornado.png")


def fig_noise():
    rows = table("noise_false_alarm")
    mv = np.array([num(r["noise_mv"]) for r in rows])
    sim = np.array([num(r["sim_mean_s"]) for r in rows])
    sem = np.array([num(r["sim_sem_s"]) for r in rows])
    grid = np.linspace(8.0, 22.0, 200)
    theory = [0.1 / math.erfc(5.0 / (2.0 * g / 10.0)) + 0.1 for g in grid]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.plot(grid, theory, color=ps.SERIES[0], lw=1.6, label="theory: 0.1 s / erfc(5 K / 2σ) + 0.1 s")
    ax.errorbar(mv, sim, yerr=sem, fmt="o", ms=6, color=ps.SERIES[1], ecolor=ps.SERIES[1], capsize=3,
                label="SIL: mean of 20 seeds ± standard error")
    ax.set_yscale("log")
    ax.set_xlabel("Sensor noise [mV RMS] (10 mV = 1 K)")
    ax.set_ylabel("Mean time to false RATE fault [s]")
    ax.set_title("Rate check (5 K per sample) under white sensor noise")
    ax.legend(loc="upper right")
    ps.save(fig, OUT / "fig_noise_alarm.png")


def fig_monte_carlo():
    rows = table("monte_carlo")
    r_ba = np.array([num(r["r_ba"]) for r in rows]) / 2.5
    st = np.array([num(r["settling_s"]) for r in rows])
    ok = np.array([r["meets_req"] == "1" for r in rows])
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    ax.scatter(r_ba[ok], st[ok], s=14, color=ps.SERIES[0], label=f"meets REQ-TCU-17 ({ok.sum()})")
    ax.scatter(r_ba[~ok], st[~ok], s=22, marker="^", color=ps.SERIES[1], label=f"does not ({(~ok).sum()})")
    ax.axhline(120.0, color=ps.NEUTRAL, lw=1.0, ls="--")
    ax.text(1.19, 122, "settling limit 120 s", ha="right", fontsize=7.5, color=ps.INK_SOFT)
    ax.set_xlabel(r"Loss resistance $R_{ba}$ / nominal")
    ax.set_ylabel("Step settling ±0.5 K [s]")
    ax.set_title(f"Monte Carlo, {len(rows)} plants ($C$, $R_{{ba}}$ ±20 %, $R_{{hb}}$ ±50 %, "
                 r"$\tau_s$ 1–6 s, supply ±10 %, sensor errors)", fontsize=8.5)
    ax.legend(loc="upper right")
    ps.save(fig, OUT / "fig_monte_carlo.png")


def main():
    ps.apply()
    OUT.mkdir(parents=True, exist_ok=True)
    for fn in (fig_tracking, fig_faults, fig_stuck_regulating, fig_tornado, fig_noise, fig_monte_carlo):
        fn()
    print("figures:", ", ".join(sorted(p.name for p in OUT.glob("*.png"))))


if __name__ == "__main__":
    main()
