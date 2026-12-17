#!/usr/bin/env python3
"""Figures for the README and the report, from the QEMU captures (what the firmware reported) and the
host simulation's truth files (what the simulated plant did; available because both runs are
byte-identical, see tests/test_scenarios.py)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))
import plot_style as ps  # noqa: E402
import tcu_log  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

OUT = ROOT / "docs" / "figures"


def truth(name):
    with open(ROOT / "results" / "host" / f"{name}.truth.csv") as f:
        rows = list(csv.DictReader(f))
    return {k: [float(r[k]) for r in rows] for k in rows[0]}


def qlog(name):
    return tcu_log.parse_stream((ROOT / "results" / "qemu" / f"{name}.uart.txt").read_text(newline=""))


def panels(title):
    fig, (a, b) = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    a.set_title(title)
    return fig, a, b


def temp_panel(ax, tr, log, setpoint=True):
    t = [v / 1000 for v in tr["t_ms"]]
    ax.plot(t, tr["temp_true_c"], color=ps.SERIES[0], lw=3.4, alpha=0.45, solid_capstyle="butt",
            label="plant temperature (model, 10 Hz)")
    tt = [r.t_ms / 1000 for r in log.telemetry]
    ax.plot(tt, [r.temp_filt_c for r in log.telemetry], color=ps.SERIES[1], lw=1.2,
            label="filtered reading (firmware telemetry, 1 Hz)")
    if setpoint:
        ax.step(tt, [r.setpoint_c for r in log.telemetry], where="post", color=ps.NEUTRAL, lw=1.2, ls="--",
                label="setpoint")
    ax.set_ylabel("Temperature [°C]")


def duty_panel(ax, tr, log, power=False):
    tt = [r.t_ms / 1000 for r in log.telemetry]
    if power:
        t = [v / 1000 for v in tr["t_ms"]]
        ax.plot(t, [p / 30.0 * 100 for p in tr["power_w"]], color=ps.SERIES[2], lw=3.4, alpha=0.55,
                solid_capstyle="butt", label="power delivered by the heater (model)")
    ax.step(tt, [r.duty_pct for r in log.telemetry], where="post", color=ps.SERIES[0], lw=1.3,
            label="commanded duty (telemetry)")
    ax.set_ylabel("Duty [%]")
    ax.set_xlabel("Time since boot [s]")
    ax.set_ylim(-5, 105)


def vline(ax, x, text, y_frac=0.04):
    ax.axvline(x, color=ps.INK_SOFT, lw=0.8, ls=":")
    ax.text(x, ax.get_ylim()[0] + y_frac * (ax.get_ylim()[1] - ax.get_ylim()[0]), " " + text, color=ps.INK_SOFT,
            fontsize=7.5, ha="left", va="bottom")


def fig_nominal():
    tr, log = truth("nominal"), qlog("nominal")
    fig, a, b = panels("Setpoint steps 25 → 45 → 55 °C, then STOP (scenario nominal)")
    temp_panel(a, tr, log)
    a.legend(loc="center right")
    vline(a, 250, "SP 55")
    vline(a, 450, "STOP")
    duty_panel(b, tr, log)
    ps.save(fig, OUT / "fig_nominal.png")


def fig_disturbance():
    tr, log = truth("disturbance"), qlog("disturbance")
    fig, a, b = panels("Ambient step 25 → 35 °C at 250 s while regulating at 45 °C (scenario disturbance)")
    temp_panel(a, tr, log)
    t = [v / 1000 for v in tr["t_ms"]]
    a.plot(t, tr["ambient_c"], color=ps.SERIES[2], lw=1.4, label="ambient (model input)")
    a.legend(loc="lower right")
    duty_panel(b, tr, log)
    ps.save(fig, OUT / "fig_disturbance.png")


def fig_heater_stuck():
    tr, log = truth("heater_stuck_on"), qlog("heater_stuck_on")
    fig, a, b = panels("Heater switch shorted at 100 s (scenario heater_stuck_on)")
    temp_panel(a, tr, log, setpoint=False)
    for y, txt in ((70, "WARNING ≥ 70 °C"), (85, "OVERTEMP trip ≥ 85 °C")):
        a.axhline(y, color=ps.NEUTRAL, lw=0.9, ls="--")
        a.text(5, y + 1, txt, color=ps.INK_SOFT, fontsize=7.5)
    fault = log.first_event("FAULT").t_ms / 1000
    warn = log.first_event("STATE", "RUN", "WARN").t_ms / 1000
    vline(a, 100, "fault injected")
    vline(a, warn, "WARN", 0.55)
    vline(a, fault, "FAULT (duty 0)", 0.3)
    a.legend(loc="lower right")
    duty_panel(b, tr, log, power=True)
    b.legend(loc="center right")
    ps.save(fig, OUT / "fig_heater_stuck_on.png")


def fig_sensor_stuck():
    tr, log = truth("sensor_stuck"), qlog("sensor_stuck")
    fig, a, b = panels("Sensor output frozen at 2.5 s, setpoint 60 °C (scenario sensor_stuck)")
    temp_panel(a, tr, log)
    fault = log.first_event("FAULT").t_ms / 1000
    vline(a, fault, "NO_RESPONSE fault", 0.5)
    a.legend(loc="upper right", bbox_to_anchor=(1.0, 0.93))
    duty_panel(b, tr, log)
    ps.save(fig, OUT / "fig_sensor_stuck.png")


def main():
    ps.apply()
    OUT.mkdir(parents=True, exist_ok=True)
    fig_nominal()
    fig_disturbance()
    fig_heater_stuck()
    fig_sensor_stuck()
    print("figures:", ", ".join(sorted(p.name for p in OUT.glob("fig_*.png"))))


if __name__ == "__main__":
    main()
