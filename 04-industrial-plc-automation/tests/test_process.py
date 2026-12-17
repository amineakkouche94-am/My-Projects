"""Process and field-device model (sim/process.py)."""
import pytest

from sim.process import DI_NAMES, Plant, PlantParams


def run(p: Plant, seconds: float, dt: float = 0.01) -> None:
    for _ in range(round(seconds / dt)):
        p.step(dt)


def test_initial_levels_and_transmitter_scaling():
    p = Plant(PlantParams(t101_init_pct=70.0, t201_init_pct=20.0))
    assert p.lvl1 == pytest.approx(70.0) and p.lvl2 == pytest.approx(20.0)
    assert p.transmitter_ua("LT101") == 4000 + round(16000 * 0.70)      # 4-20 mA in uA
    assert p.transmitter_ua("LT201") == 7200


def test_valve_travel_time_and_limit_switch():
    p = Plant()
    p.coils["XV102_OPEN"] = True
    run(p, 0.5)
    assert 0.45 < p.valve_pos["XV102"] < 0.55
    assert not p.discrete_inputs()[DI_NAMES.index("ZSO102")]
    run(p, 0.6)
    assert p.valve_pos["XV102"] == 1.0 and p.discrete_inputs()[DI_NAMES.index("ZSO102")]


def test_pump_spin_up_delay_then_mass_balance():
    p = Plant(PlantParams(demand_lps=0.0))
    p.valve_pos["XV102"] = 1.0
    p.coils["XV102_OPEN"] = True
    p.coils["P101_RUN"] = True
    run(p, 0.3)
    assert not p.pump_running                          # 0.4 s contactor-to-feedback delay
    total0 = p.v1 + p.v2
    run(p, 10.0)
    assert p.pump_running
    assert p.v1 + p.v2 == pytest.approx(total0)        # closed system: volume conserved
    assert p.v2 - 8.0 == pytest.approx(9.9, abs=0.02)  # 10.3 s run minus 0.4 s spin-up at 1 L/s


def test_spill_oracle_counts_overflow():
    p = Plant(PlantParams(t101_init_pct=70.0, t201_init_pct=98.0, demand_lps=0.0))
    p.valve_pos["XV102"] = 1.0
    p.coils.update(P101_RUN=True, XV102_OPEN=True)
    run(p, 5.0)
    assert p.lvl2 == 100.0 and p.spilled_l == pytest.approx(5.0 - 0.4 - 0.8, abs=0.02)   # no PLC here


def test_dry_run_oracle_counts_time_below_suction_limit():
    p = Plant(PlantParams(t101_init_pct=6.0, t201_init_pct=20.0, demand_lps=0.0))
    p.valve_pos["XV102"] = 1.0
    p.coils.update(P101_RUN=True, XV102_OPEN=True)
    run(p, 5.0)
    assert p.lvl1 == pytest.approx(5.0, abs=0.02)
    assert p.dry_run_s == pytest.approx(5.0 - 0.4 - 0.6, abs=0.02)


def test_estop_and_overload_open_the_contactor_directly():
    p = Plant()
    p.coils["P101_RUN"] = True
    assert p.contactor_closed()
    p.inject("estop")
    assert not p.contactor_closed() and not p.discrete_inputs()[0]
    p.clear("estop")
    p.inject("pump_overload")
    assert not p.contactor_closed() and not p.discrete_inputs()[DI_NAMES.index("P101_OL_OK")]


def test_welded_contactor_keeps_running_without_command():
    p = Plant()
    p.coils["P101_RUN"] = True
    run(p, 1.0)
    p.inject("pump_welded")
    p.coils["P101_RUN"] = False
    p.inject("estop")
    run(p, 1.0)
    assert p.pump_running                              # neither the PLC nor the E-stop can stop it


def test_sensor_faults():
    p = Plant()
    p.inject("lt_wire_break", "LT101")
    assert p.transmitter_ua("LT101") == 0
    p.inject("lt_stuck", "LT201")
    frozen = p.transmitter_ua("LT201")
    p.v2 += 10.0
    assert p.transmitter_ua("LT201") == frozen
    p.clear("lt_stuck")
    assert p.transmitter_ua("LT201") != frozen
    p.inject("lshh_fail")
    assert not p.discrete_inputs()[DI_NAMES.index("LSHH201_OK")]   # broken NC wire reads tripped
    p.clear()
    assert p.faults == {}


def test_stuck_valves():
    p = Plant()
    p.inject("valve_stuck_closed", "XV102")
    p.coils["XV102_OPEN"] = True
    run(p, 2.0)
    assert p.valve_pos["XV102"] == 0.0
    p.clear("valve_stuck_closed")
    p.inject("valve_stuck_open", "XV101")
    run(p, 2.0)
    assert p.valve_pos["XV101"] == 1.0


def test_unknown_fault_rejected():
    with pytest.raises(ValueError):
        Plant().inject("meteor")
