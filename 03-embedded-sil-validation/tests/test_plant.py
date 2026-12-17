"""Plant model: steady state, analytic solutions, solver convergence order, energy balance, expm."""
import math

import numpy as np
import pytest

from sil.plant import P2CompatPlant, ThermalParams, ThermalPlant, expm, system_matrices, zoh_discretise


def run_open_loop(solver: str, dt: float, t_end: float, power: float = 10.0, p: ThermalParams | None = None):
    plant = ThermalPlant(p or ThermalParams(), solver)
    for _ in range(int(round(t_end / dt))):
        plant.step(dt, power, 25.0)
    return plant


def test_steady_state_matches_static_gain():
    p = ThermalParams()
    a, b, e = system_matrices(p)
    x_ss = np.linalg.solve(a, -(b * 12.0 + e * 25.0))
    # block and sensor settle at T_amb + R_ba * P; heater runs hotter by R_hb * P
    assert x_ss[1] == pytest.approx(25.0 + 2.5 * 12.0)
    assert x_ss[2] == pytest.approx(x_ss[1])
    assert x_ss[0] == pytest.approx(x_ss[1] + 0.5 * 12.0)


def test_eigenvalues_match_closed_form():
    """Two-node part: lambda^2 + (a + b + c) lambda + a c = 0 with a = 1/(C_h R_hb), b = 1/(C_b R_hb),
    c = 1/(C_b R_ba); the sensor adds -1/tau_s. Dominant time constant ~100.2 s, fast mode ~1.8 s."""
    p = ThermalParams()
    a_ = 1 / (p.c_heater_j_per_k * p.r_heater_block_k_per_w)
    b_ = 1 / (p.c_block_j_per_k * p.r_heater_block_k_per_w)
    c_ = 1 / (p.c_block_j_per_k * p.r_block_amb_k_per_w)
    s_ = a_ + b_ + c_
    roots = sorted([(-s_ + math.sqrt(s_ * s_ - 4 * a_ * c_)) / 2, (-s_ - math.sqrt(s_ * s_ - 4 * a_ * c_)) / 2,
                    -1 / p.tau_sensor_s])
    a, _, _ = system_matrices(p)
    assert np.allclose(sorted(np.linalg.eigvals(a).real), roots, rtol=1e-12)
    assert -1 / max(roots) == pytest.approx(100.2, abs=0.05)


def test_expm_against_scalar_and_diagonalisable_cases():
    assert expm(np.array([[-0.3]]))[0, 0] == pytest.approx(math.exp(-0.3), rel=1e-14)
    m = np.array([[-2.0, 1.0], [0.0, -0.5]])
    v = np.linalg.eig(m)
    ref = (v.eigenvectors @ np.diag(np.exp(v.eigenvalues)) @ np.linalg.inv(v.eigenvectors)).real
    assert np.allclose(expm(m), ref, rtol=1e-13, atol=1e-15)
    big = np.array([[-40.0, 3.0], [1.0, -7.0]])           # needs scaling and squaring
    w = np.linalg.eig(big)
    ref = (w.eigenvectors @ np.diag(np.exp(w.eigenvalues)) @ np.linalg.inv(w.eigenvectors)).real
    assert np.allclose(expm(big), ref, rtol=1e-10, atol=1e-14)


def test_exact_solver_reproduces_single_node_analytic_solution():
    # tiny heater capacity and contact resistance and a fast sensor: block follows the first-order law
    p = ThermalParams(c_heater_j_per_k=1e-3, c_block_j_per_k=40.0, r_heater_block_k_per_w=1e-4, tau_sensor_s=1e-3)
    plant = run_open_loop("exact", 0.1, 200.0, 10.0, p)
    tau = 40.001 * 2.5
    assert plant.block_c == pytest.approx(25.0 + 25.0 * (1.0 - math.exp(-200.0 / tau)), abs=2e-3)


def test_zoh_is_independent_of_step_size():
    a = run_open_loop("exact", 0.001, 50.0)
    b = run_open_loop("exact", 0.1, 50.0)
    assert np.allclose(a.x, b.x, atol=1e-9)


@pytest.mark.parametrize("solver,order", [("euler", 1), ("rk4", 4)])
def test_convergence_order(solver, order):
    ref = np.array(run_open_loop("exact", 0.1, 20.0).x)
    errs = [np.max(np.abs(np.array(run_open_loop(solver, dt, 20.0).x) - ref)) for dt in (0.2, 0.1, 0.05)]
    observed = [math.log2(errs[i] / errs[i + 1]) for i in range(2)]
    assert all(abs(o - order) < 0.25 for o in observed), observed


def test_energy_balance_with_exact_solver():
    p = ThermalParams()
    plant = ThermalPlant(p, "exact")
    dt, power, energy_in, loss = 0.01, 20.0, 0.0, 0.0
    for _ in range(20000):
        tb0 = plant.block_c
        plant.step(dt, power, 25.0)
        energy_in += power * dt
        loss += dt * 0.5 * ((tb0 - 25.0) + (plant.block_c - 25.0)) / p.r_block_amb_k_per_w
    assert plant.stored_energy_j(25.0) == pytest.approx(energy_in - loss, rel=1e-4)


def test_invalid_solver_rejected():
    with pytest.raises(ValueError):
        ThermalPlant(ThermalParams(), "trapezoid")


def test_zoh_matrices_shapes_and_dc_gain():
    ad, bd, ed = zoh_discretise(ThermalParams(), 0.1)
    assert ad.shape == (3, 3) and bd.shape == (3,) and ed.shape == (3,)
    x = np.linalg.solve(np.eye(3) - ad, bd * 12.0 + ed * 25.0)
    assert x[1] == pytest.approx(55.0)


def test_p2_compat_plant_is_single_precision():
    plant = P2CompatPlant()
    plant.step_10ms(np.float32(1.0), np.float32(25.0))
    assert isinstance(plant.temp, np.float32)
    assert float(plant.temp) == pytest.approx(25.0 + 0.01 / 40.0 * 30.0, rel=1e-6)
    assert P2CompatPlant.celsius_to_raw(np.float32(25.0)) == 931
