"""Figures for the README and the report, drawn from the scenario evidence in results/scenarios/."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import matplotlib.pyplot as plt  # noqa: E402
import plot_style as ps  # noqa: E402

SC = ROOT / "results" / "scenarios"
FIG = ROOT / "docs" / "figures"
STATE_LABELS = {0: "STOPPED", 1: "IDLE", 2: "OPEN VALVE", 3: "TRANSFER", 4: "STOP PUMP", 5: "CLOSE VALVE", 9: "TRIP"}
STATE_ORDER = [0, 1, 2, 3, 4, 5, 9]


def load(name: str) -> tuple[list[dict], dict]:
    with open(SC / name / "timeline.csv", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh)]
    for r in rows:
        for k, v in r.items():
            if v in ("True", "False"):
                r[k] = v == "True"
            else:
                try:
                    r[k] = float(v)
                except ValueError:
                    r[k] = None if v == "" else v
    ev = json.loads((SC / name / "events.json").read_text())
    return rows, ev


def mark_time(ev: dict, text: str) -> float | None:
    for t, e in ev["rig"] + ev["io_station"]:
        if text in e:
            return t
    return None


def gantt(ax, rows, signals, t0=0.0):
    """On/off signals as horizontal bars, one row per signal (single neutral-dark fill)."""
    for i, (_label, key) in enumerate(signals):
        start = None
        for r in rows:
            on = bool(r[key]) if r[key] is not None else False
            if on and start is None:
                start = r["t"]
            if not on and start is not None:
                ax.broken_barh([(start - t0, r["t"] - start)], (i - 0.32, 0.64), color=ps.SERIES[0])
                start = None
        if start is not None:
            ax.broken_barh([(start - t0, rows[-1]["t"] - start)], (i - 0.32, 0.64), color=ps.SERIES[0])
    ax.set_yticks(range(len(signals)), [s[0] for s in signals])
    ax.set_ylim(-0.6, len(signals) - 0.4)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)


def state_step(ax, rows, t0=0.0):
    pts = [(r["t"] - t0, STATE_ORDER.index(int(r["STATE"]))) for r in rows if r["STATE"] is not None]
    ax.step([p[0] for p in pts], [p[1] for p in pts], where="post", color=ps.INK, lw=1.6)
    ax.set_yticks(range(len(STATE_ORDER)), [STATE_LABELS[s] for s in STATE_ORDER])
    ax.set_ylim(-0.5, len(STATE_ORDER) - 0.5)


def fig_auto_cycle():
    rows, ev = load("S01_auto_cycle")
    fig, axs = plt.subplots(3, 1, figsize=(7.4, 6.6), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.6, 1.4]})
    ax = axs[0]
    ax.plot([r["t"] for r in rows], [r["lvl101_true"] for r in rows], label="T-101 (feed)", color=ps.SERIES[0])
    ax.plot([r["t"] for r in rows], [r["lvl201_true"] for r in rows], label="T-201 (day tank)", color=ps.SERIES[1])
    for y, txt in ((80, "T-201 stop 80 %"), (30, "T-201 start 30 %"), (40, "T-101 refill on 40 %")):
        ax.axhline(y, color=ps.NEUTRAL, lw=0.9, ls="--")
        ax.text(rows[-1]["t"], y + 1.2, txt, ha="right", fontsize=7.5, color=ps.INK_SOFT)
    ax.set_ylabel("level (%)")
    ax.set_ylim(0, 100)
    ax.set_title("S01 automatic cycle: two fills, refill, consumer draw, orderly STOP")
    ax.legend(loc="upper left", ncols=2)
    state_step(axs[1], rows)
    axs[1].set_title("PLC sequence step (from %MW10)")
    gantt(axs[2], rows, [("P-101 running", "pump_running"), ("XV-102 cmd", "coil_XV102_OPEN"),
                         ("XV-101 cmd", "coil_XV101_OPEN"), ("XV-201 cmd", "coil_XV201_OPEN")])
    axs[2].set_title("Field outputs at the remote I/O station")
    axs[2].set_xlabel("time since the I/O station started (s)")
    ps.save(fig, FIG / "fig_auto_cycle.png")


def fig_estop():
    rows, ev = load("S06_estop")
    t0 = mark_time(ev, "E-stop pressed")
    win = [r for r in rows if t0 - 1.0 <= r["t"] <= t0 + 3.0]
    fig, axs = plt.subplots(2, 1, figsize=(7.4, 3.8), sharex=True, gridspec_kw={"height_ratios": [1.0, 1.6]})
    state_step(axs[0], win, t0)
    axs[0].set_yticks([STATE_ORDER.index(3), STATE_ORDER.index(9)], ["TRANSFER", "TRIP"])
    axs[0].set_ylim(STATE_ORDER.index(3) - 0.6, STATE_ORDER.index(9) + 0.6)
    axs[0].set_title("S06 emergency stop during transfer (t = 0: E-stop pressed at the plant)")
    for r in win:
        r["estop_pressed"] = not (int(r["INPUTS"]) & 1) if r["INPUTS"] is not None else None
    gantt(axs[1], win, [("E-stop seen by PLC", "estop_pressed"), ("P-101 running", "pump_running"),
                        ("P-101 cmd", "coil_P101_RUN"), ("XV-102 cmd", "coil_XV102_OPEN"),
                        ("beacon", "coil_BEACON")], t0)
    for ax in axs:
        ax.axvline(0, color=ps.SERIES[1], lw=1.2)
    axs[1].set_xlabel("time relative to the E-stop press (s), 100 ms samples")
    ps.save(fig, FIG / "fig_estop.png")


def fig_comm_loss():
    rows, ev = load("S07_comm_loss_io")
    t_down, t_up = mark_time(ev, "link down"), mark_time(ev, "link restored")
    win = [r for r in rows if t_down - 2 <= r["t"] <= t_up + 4]
    for r in win:
        r["comm_ok"] = bool(int(r["MODE"]) & 8) if r["MODE"] is not None else None
        r["link"] = t_down > r["t"] or r["t"] >= t_up
        r["trip"] = int(r["STATE"]) == 9 if r["STATE"] is not None else None
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    gantt(ax, win, [("I/O link up", "link"), ("PLC comm_ok", "comm_ok"), ("station watchdog", "watchdog"),
                    ("P-101 running", "pump_running"), ("PLC trip latched", "trip")], t_down)
    ax.axvline(0, color=ps.SERIES[1], lw=1.2)
    ax.axvline(t_up - t_down, color=ps.SERIES[2], lw=1.2)
    ax.set_title("S07 remote I/O link lost at t = 0, restored at t = %.1f s" % (t_up - t_down))
    ax.set_xlabel("time relative to the link loss (s); the trip stays latched until RESET")
    ps.save(fig, FIG / "fig_comm_loss.png")


def fig_lshh_backup():
    rows, ev = load("S14_lt201_stuck_lshh")
    t_inj = mark_time(ev, "inject lt_stuck")
    win = [r for r in rows if r["t"] >= t_inj - 3]
    fig, axs = plt.subplots(2, 1, figsize=(7.4, 4.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]})
    ax = axs[0]
    ax.plot([r["t"] - t_inj for r in win], [r["lvl201_true"] for r in win], label="T-201 true level (model)",
            color=ps.SERIES[1])
    ax.plot([r["t"] - t_inj for r in win if r["LVL201"] is not None],
            [r["LVL201"] / 10 for r in win if r["LVL201"] is not None], label="LT-201 as seen by the PLC (frozen)",
            color=ps.SERIES[0])
    ax.axhline(95, color=ps.NEUTRAL, ls="--", lw=0.9)
    ax.text(win[-1]["t"] - t_inj, 96.2, "LSHH-201 switch point 95 %", ha="right", fontsize=7.5, color=ps.INK_SOFT)
    ax.set_ylim(60, 102)
    ax.set_ylabel("level (%)")
    ax.legend(loc="lower right")
    ax.set_title("S14 frozen transmitter near the top: the independent switch stops the pump")
    for r in win:
        r["trip"] = int(r["STATE"]) == 9 if r["STATE"] is not None else None
    gantt(axs[1], win, [("P-101 running", "pump_running"), ("PLC trip latched", "trip")], t_inj)
    axs[1].set_xlabel("time since LT-201 froze (s)")
    ps.save(fig, FIG / "fig_lshh_backup.png")


def fig_latency():
    summ = json.loads((ROOT / "results" / "scenario_summary.json").read_text())
    m = {o["name"]: o["measurements"] for o in summ["outcomes"]}
    items = [  # label, measured, configured delay, acceptance bound (docs/verification-plan.md)
        ("E-stop: pump power removed", m["S06_estop"]["estop_to_pump_off_s"], 0.0, 0.25),
        ("E-stop: PLC trip visible", m["S06_estop"]["estop_to_plc_trip_s"], 0.0, 0.5),
        ("overload: PLC trip visible", m["S10_pump_overload"]["overload_detect_s"], 0.0, 0.5),
        ("LT-101 loop break: trip", m["S15_lt101_wire_break"]["lt_fault_detect_s"], 0.0, 0.5),
        ("I/O link lost: PLC COMM trip", m["S07_comm_loss_io"]["comm_loss_detect_s"], 1.0, 1.5),
        ("I/O link lost: station watchdog", m["S07_comm_loss_io"]["station_watchdog_s"], 1.0, 1.5),
        ("PLC power loss: pump stopped", m["S08_restart"]["powerloss_to_pump_off_s"], 1.0, 1.5),
        ("pump no feedback: trip", m["S09_pump_no_start"]["pump_feedback_detect_s"], 2.0, 2.6),
        ("XV-102 not open: trip", m["S11_xv102_stuck_closed"]["xv102_detect_s"], 3.0, 3.6),
    ]
    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    ys = range(len(items))
    ax.barh(ys, [i[1] for i in items], height=0.55, color=ps.SERIES[0], label="measured")
    ax.scatter([i[2] for i in items], ys, marker="|", s=260, color=ps.INK, label="configured timer", zorder=3)
    ax.scatter([i[3] for i in items], ys, marker="d", s=36, color=ps.SERIES[1], label="acceptance bound", zorder=3)
    for y, i in zip(ys, items, strict=True):
        ax.text(max(i[1], i[3]) + 0.08, y, f"{i[1]:.2f} s", va="center", fontsize=7.5, color=ps.INK)
    ax.set_yticks(list(ys), [i[0] for i in items])
    ax.set_xlim(0, 4.0)
    ax.invert_yaxis()
    ax.set_xlabel("time from the fault at the plant to the reaction (s)")
    ax.set_title("Detection and reaction times measured in the scenarios (one run each)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.17), ncols=3)
    ax.grid(axis="y", visible=False)
    ps.save(fig, FIG / "fig_latency.png")


def main() -> int:
    ps.apply()
    FIG.mkdir(parents=True, exist_ok=True)
    fig_auto_cycle()
    fig_estop()
    fig_comm_loss()
    fig_lshh_backup()
    fig_latency()
    print("figures written to", FIG)
    return 0


if __name__ == "__main__":
    sys.exit(main())
