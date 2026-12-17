"""Simulated remote I/O station: process model + Modbus TCP slave, run in real time.

Register map (unit id 1), see docs/io-list.md:
    discrete inputs 0..7   ES_OK, P101_RUN_FB, P101_OL_OK, LSL101_OK, LSHH201_OK, ZSO101, ZSO102, ZSO201
    input registers 0..2   LT101_RAW (uA), LT201_RAW (uA), IO_HEARTBEAT (+1 every 100 ms)
    coils 0..5             P101_RUN, XV101_OPEN, XV102_OPEN, XV201_OPEN, HORN, BEACON

Module watchdog: if the master has not written the coils for 1.0 s, the station de-energises every output
(fail-safe), as industrial remote I/O modules do. Outputs follow the master again once writes resume.

    python3 -m sim.io_station --port 5502 --log results/demo/io.csv     (stand-alone, for the HMI demo)
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import threading
import time
from concurrent.futures import Future
from pathlib import Path

from .modbus_tcp import DataModel, ModbusTcpServer
from .process import COIL_NAMES, DI_NAMES, Plant, PlantParams

TICK_S = 0.1
SUB_STEPS = 10
WATCHDOG_S = 1.0
LOG_FIELDS = ("t_s", "lvl101_pct", "lvl201_pct", *COIL_NAMES, *DI_NAMES, "LT101_RAW", "LT201_RAW",
              "IO_HEARTBEAT", "watchdog_tripped", "link_up", "faults", "demand_lps", "dry_run_s", "spilled_l")


class IOStation:
    def __init__(self, params: PlantParams | None = None, host: str = "127.0.0.1", port: int = 5502,
                 log_path: Path | None = None):
        self.plant = Plant(params or PlantParams())
        self.model = DataModel(coils=[False] * 6, discrete_inputs=[False] * 8, holding=[0] * 8,
                               input_regs=[0] * 3, on_write=self._on_write)
        self.server = ModbusTcpServer(self.model, host, port)
        self.heartbeat = 0
        self.last_coil_write = -1e9
        self.watchdog_tripped = True
        self.events: list[tuple[float, str]] = []
        self.log_path = log_path
        self._log = None
        self._t0 = 0.0
        self._task: asyncio.Task | None = None
        self._publish()

    # ---- Modbus write hook
    def _on_write(self, table: str, addr: int, count: int) -> None:
        if table == "coils":
            self.last_coil_write = time.monotonic()

    def now(self) -> float:
        return time.monotonic() - self._t0

    def event(self, text: str) -> None:
        self.events.append((round(self.now(), 2), text))

    # ---- cyclic update
    def _publish(self) -> None:
        self.model.discrete_inputs[:] = self.plant.discrete_inputs()
        self.model.input_regs[0] = self.plant.transmitter_ua("LT101")
        self.model.input_regs[1] = self.plant.transmitter_ua("LT201")
        self.model.input_regs[2] = self.heartbeat & 0xFFFF

    def tick(self) -> None:
        stale = time.monotonic() - self.last_coil_write > WATCHDOG_S
        if stale != self.watchdog_tripped:
            self.watchdog_tripped = stale
            self.event("module watchdog: outputs de-energised" if stale else "module watchdog: master writes resumed")
        for i, name in enumerate(COIL_NAMES):
            self.plant.coils[name] = self.model.coils[i] and not self.watchdog_tripped
        for _ in range(SUB_STEPS):
            self.plant.step(TICK_S / SUB_STEPS)
        if self.server.is_up:                 # a dead station does not count
            self.heartbeat = (self.heartbeat + 1) & 0xFFFF
        self._publish()
        if self._log is not None:
            p = self.plant
            row = [f"{self.now():.2f}", f"{p.lvl1:.3f}", f"{p.lvl2:.3f}",
                   *[int(p.coils[c]) for c in COIL_NAMES], *[int(b) for b in self.model.discrete_inputs],
                   *self.model.input_regs, int(self.watchdog_tripped), int(self.server.is_up),
                   ";".join(sorted(p.faults)), f"{p.p.demand_lps:.2f}", f"{p.dry_run_s:.2f}", f"{p.spilled_l:.3f}"]
            self._log.writerow(row)

    async def run(self) -> None:
        self._t0 = time.monotonic()
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            fh = open(self.log_path, "w", newline="", encoding="utf-8")
            self._log = csv.writer(fh, lineterminator="\n")
            self._log.writerow(LOG_FIELDS)
        await self.server.start()
        self.event(f"station up on port {self.server.port}")
        nxt = time.monotonic()
        try:
            while True:
                self.tick()
                nxt += TICK_S
                await asyncio.sleep(max(0.0, nxt - time.monotonic()))
        finally:
            await self.server.stop()
            if self._log is not None:
                fh.close()

    # ---- operations used by the test harness (executed on the station's loop)
    async def set_link(self, up: bool) -> None:
        await self.server.link_up(up)
        self.event("link up" if up else "link down (station unreachable)")


class StationThread:
    """Runs an IOStation on its own asyncio loop in a background thread (tests, scenario runner)."""

    def __init__(self, **kwargs):
        self.station = IOStation(**kwargs)
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._main, daemon=True)
        self._started = threading.Event()

    def _main(self) -> None:
        asyncio.set_event_loop(self.loop)
        self._task = self.loop.create_task(self.station.run())
        self.loop.call_soon(self._started.set)
        try:
            self.loop.run_until_complete(self._task)
        except asyncio.CancelledError:
            pass
        finally:                               # finish the client handlers, then release the loop
            pending = [t for t in asyncio.all_tasks(self.loop) if not t.done()]
            for t in pending:
                t.cancel()
            self.loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            self.loop.close()

    def start(self) -> StationThread:
        self._thread.start()
        self._started.wait(5)
        time.sleep(0.2)
        return self

    def call(self, fn, *args):
        """Run fn(*args) on the station loop and return its result."""
        fut: Future = Future()

        def run():
            try:
                fut.set_result(fn(*args))
            except Exception as e:           # pragma: no cover - surfaced to the caller
                fut.set_exception(e)
        self.loop.call_soon_threadsafe(run)
        return fut.result(5)

    def inject(self, name: str, arg: object = True) -> None:
        self.call(self.station.plant.inject, name, arg)
        self.call(self.station.event, f"inject {name}" + (f" {arg}" if arg is not True else ""))

    def clear(self, name: str | None = None) -> None:
        self.call(self.station.plant.clear, name)
        self.call(self.station.event, f"clear {name or 'all faults'}")

    def set_demand(self, lps: float) -> None:
        def f():
            self.station.plant.p.demand_lps = lps
        self.call(f)

    def set_link(self, up: bool) -> None:
        asyncio.run_coroutine_threadsafe(self.station.set_link(up), self.loop).result(5)

    def snapshot(self) -> dict:
        def f():
            p = self.station.plant
            return {"t": self.station.now(), "lvl101": p.lvl1, "lvl201": p.lvl2, "coils": dict(p.coils),
                    "di": dict(zip(DI_NAMES, self.station.model.discrete_inputs, strict=True)),
                    "watchdog": self.station.watchdog_tripped, "dry_run_s": p.dry_run_s,
                    "spilled_l": p.spilled_l, "pump_running": p.pump_running, "faults": dict(p.faults),
                    "requests": dict(self.station.model.requests), "valve_pos": dict(p.valve_pos)}
        return self.call(f)

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self._task.cancel)
        self._thread.join(5)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5502)
    ap.add_argument("--log", type=Path)
    a = ap.parse_args()
    asyncio.run(IOStation(port=a.port, log_path=a.log).run())


if __name__ == "__main__":
    main()
