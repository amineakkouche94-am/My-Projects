"""Pure pursuit on a unicycle model: convergence, turning on the spot, stopping at the goal."""
import math

from inspection_navigation.planner import densify
from inspection_navigation.pursuit import PurePursuit, PursuitParams


def simulate(pp, x, y, yaw, dt=0.05, t_max=60.0):
    trace = []
    t = 0.0
    while t < t_max:
        v, w, done = pp.step(x, y, yaw)
        trace.append((x, y, yaw, v, w))
        if done:
            return x, y, yaw, t, trace
        x += v * math.cos(yaw) * dt
        y += v * math.sin(yaw) * dt
        yaw += w * dt
        t += dt
    return x, y, yaw, None, trace


def test_follows_an_l_shaped_path_and_stops_at_goal():
    pp = PurePursuit()
    pp.set_path(densify([(0, 0), (3, 0), (3, 2)], 0.1))
    x, y, _, t, trace = simulate(pp, 0.0, 0.0, 0.0)
    assert t is not None and math.hypot(x - 3, y - 2) < pp.p.goal_tolerance
    assert max(abs(s[3]) for s in trace) <= pp.p.v_max + 1e-9
    assert max(abs(s[4]) for s in trace) <= pp.p.w_max + 1e-9
    # cross-track error on the first leg stays small
    assert max(abs(s[1]) for s in trace if s[0] < 2.4) < 0.05


def test_turns_on_the_spot_when_the_path_is_behind():
    pp = PurePursuit(PursuitParams())
    pp.set_path(densify([(0, 0), (-2, 0)], 0.1))
    v, w, done = pp.step(0.0, 0.0, 0.0)
    assert v == 0.0 and abs(w) > 0 and not done
    x, y, _, t, _ = simulate(pp, 0.0, 0.0, 0.0)
    assert t is not None and abs(x + 2) < 0.15


def test_finishes_the_turn_before_driving_so_it_stays_on_the_path():
    """Regression for F-9 (S3 campaign v1 check run, plan 16): the robot faced -0.73 rad and its new path
    left at 126 deg. Leaving the turn at 1 rad of heading error gave an arc that took it 0.157 m off the path
    (0.14 m in Gazebo) and into a shelf corner; turning until the error is below align_threshold keeps it on."""
    a = math.radians(126.0)
    ux, uy = math.cos(a), math.sin(a)
    pp = PurePursuit()
    pp.set_path(densify([(0.0, 0.0), (1.3 * ux, 1.3 * uy)], 0.1))
    _, _, _, t, trace = simulate(pp, 0.0, 0.0, -0.73)
    assert t is not None
    cross_track = [abs(-uy * s[0] + ux * s[1]) for s in trace]
    assert max(cross_track) < 0.05
    # no forward motion while the heading error is above align_threshold
    for _x, _y, _yaw, v, _w in trace[:5]:
        assert v == 0.0


def test_a_replan_that_already_faces_the_path_does_not_stop_the_robot():
    pp = PurePursuit()
    pp.set_path(densify([(0.0, 0.0), (3.0, 0.1)], 0.1))
    v, _, _ = pp.step(0.0, 0.0, 0.05)
    assert v > 0.0
