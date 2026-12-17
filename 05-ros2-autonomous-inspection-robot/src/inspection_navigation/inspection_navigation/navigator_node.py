"""Navigator: RunMission action server (waypoints), A* planning, pure pursuit, LiDAR obstacle handling.

Per waypoint: plan on the static map plus the obstacles seen so far; track the path at 20 Hz; obstacles that
the LiDAR sees in free map cells (seen in at least `hits_to_mark` scans) are added to the planner, and the path
is replanned if they come within the inflation radius of the path ahead. An emergency stop halts forward motion
when a return in the front sector is closer than `stop_distance`. A waypoint that cannot be planned to, or is not
reached in time, is reported unreachable and the mission goes on to the next one. At every reached waypoint the
robot stops for `dwell_s` and stores a front-camera image (the "inspection").
"""
from __future__ import annotations

import faulthandler
import math
import os
import threading
import time

import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Path as PathMsg
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import Image, LaserScan
from tf2_ros import Buffer, TransformListener

from inspection_interfaces.action import RunMission

from .evaluation import front_min, image_to_rgb, scan_points, write_png
from .grid import Grid
from .localizer_node import yaw_of
from .planner import Planner, densify, path_length
from .pursuit import PurePursuit, PursuitParams

DEBUG_STALLS = bool(os.environ.get('NAV_DEBUG_STALLS'))


class Navigator(Node):
    def __init__(self):
        super().__init__('navigator')
        p = self.declare_parameters('', [
            ('map_yaml', ''), ('output_dir', ''), ('robot_radius', 0.27), ('control_rate', 20.0),
            ('stop_distance', 0.30), ('obstacle_range', 2.5), ('mark_threshold', 2.5), ('hit_decay', 0.7),
            ('dwell_s', 1.0), ('reobserve_s', 2.0), ('map_margin', 0.25),
            ('v_max', 0.35), ('lookahead', 0.45)])
        prm = {x.name: x.value for x in p}
        self.prm = prm
        self.grid = Grid.from_map_yaml(prm['map_yaml'])
        self.planner = Planner(self.grid, robot_radius=prm['robot_radius'])
        self.static_clear = self.planner.clearance().copy()
        self.hits = np.zeros(self.grid.occ.shape, dtype=np.float32)   # decaying evidence per cell
        self.pursuit = PurePursuit(PursuitParams(v_max=prm['v_max'], lookahead=prm['lookahead']))
        self.out_dir = prm['output_dir']
        self.cb = ReentrantCallbackGroup()
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self, spin_thread=True)
        self.pub_cmd = self.create_publisher(Twist, 'cmd_vel', 10)
        self.pub_path = self.create_publisher(PathMsg, 'plan', 1)
        self.create_subscription(LaserScan, 'scan', self.on_scan, qos_profile_sensor_data, callback_group=self.cb)
        self.create_subscription(Image, 'camera/image', self.on_image, qos_profile_sensor_data,
                                 callback_group=self.cb)
        self.lock = threading.Lock()
        self.scan = None
        self.image = None
        self.new_obstacles = 0
        self.cmd_w = 0.0
        self.server = ActionServer(self, RunMission, 'run_mission', self.execute,
                                   goal_callback=lambda _: GoalResponse.ACCEPT,
                                   cancel_callback=lambda _: CancelResponse.ACCEPT, callback_group=self.cb)

    # ---- inputs
    def pose(self, stamp=None, timeout: float = 0.0):
        """Robot pose in the map from TF: the latest one, or the one at `stamp` (waiting up to `timeout`)."""
        try:
            t = self.tf_buffer.lookup_transform('map', 'base_footprint', Time() if stamp is None else stamp,
                                                timeout=Duration(seconds=timeout))
        except Exception:
            return None
        tr = t.transform
        return tr.translation.x, tr.translation.y, yaw_of(tr.rotation)

    def on_image(self, msg: Image) -> None:
        self.image = msg

    def on_scan(self, msg: LaserScan) -> None:
        with self.lock:
            self.scan = msg
        if abs(self.cmd_w) > 0.6:
            return                                   # turning on the spot: pose/scan timing errors are largest
        # the pose at the time of the scan (not the latest one): a 0.1 s mismatch while turning would smear
        # wall returns into free space and create phantom obstacles
        pose = self.pose(Time.from_msg(msg.header.stamp), timeout=0.15)
        if pose is None:
            return
        xs, ys, r, _ = scan_points(msg.ranges, msg.angle_min, msg.angle_increment, pose)
        near = r < self.prm['obstacle_range']
        i, j = self.grid.world_to_cell(xs[near], ys[near])
        ok = self.grid.in_bounds(i, j)
        i, j = i[ok], j[ok]
        # ignore returns within map_margin of a mapped wall or shelf: they are the mapped object itself, seen with
        # pose and range error (finding F-8: with 0.15 m, most phantom marks sat 0.1-0.2 m from mapped shelves)
        free = self.static_clear[j, i] > self.prm['map_margin']
        i, j = i[free], j[free]
        with self.lock:
            # evidence decays every scan, so a cell is marked only if it is hit in several consecutive scans
            # (a real obstacle); isolated returns from pose or timing errors fade away
            self.hits *= self.prm['hit_decay']
            np.add.at(self.hits, (j, i), 1.0)
            mark = self.hits[j, i] >= self.prm['mark_threshold']
            if mark.any():
                self.new_obstacles += self.planner.add_obstacles(i[mark], j[mark])

    # ---- helpers
    def stop(self) -> None:
        self.cmd_w = 0.0
        self.pub_cmd.publish(Twist())

    def now_s(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def sleep_sim(self, seconds: float) -> None:
        end = self.now_s() + seconds
        while rclpy.ok() and self.now_s() < end:
            time.sleep(0.01)

    def publish_path(self, pts) -> None:
        msg = PathMsg()
        msg.header.frame_id = 'map'
        msg.header.stamp = self.get_clock().now().to_msg()
        for x, y in pts:
            ps = PoseStamped()
            ps.header = msg.header
            ps.pose.position.x, ps.pose.position.y = x, y
            msg.poses.append(ps)
        self.pub_path.publish(msg)

    def path_blocked(self) -> bool:
        """New obstacles within the inflation radius of the next 3 m of the current path?"""
        if not self.pursuit.path:
            return False
        ahead = self.pursuit.path[self.pursuit.idx:self.pursuit.idx + 30]
        xs, ys = zip(*ahead)
        i, j = self.grid.world_to_cell(np.array(xs), np.array(ys))
        with self.lock:
            clear = self.planner.clearance()
        return bool(np.any(clear[j, i] < self.planner.inflation))

    def plan_with_recovery(self, start, goal):
        """Plan; if no path exists, clear the LiDAR obstacle layer, re-observe while standing still and plan again.

        Returns (points or None, recovered: bool). Obstacles that really exist are seen again during the
        re-observation and block the goal a second time; marks left by transient errors do not come back.
        """
        with self.lock:
            pts = self.planner.plan(start, goal)
        if pts is not None:
            return pts, False
        self.stop()
        with self.lock:
            self.planner.reset_dynamic()
            self.hits[:] = 0
        self.sleep_sim(self.prm['reobserve_s'])
        pose = self.pose() or (*start, 0.0)
        with self.lock:
            return self.planner.plan(pose[:2], goal), True

    def save_obstacles(self) -> None:
        if not self.out_dir:
            return
        j, i = np.nonzero(self.planner.dynamic & ~self.grid.occ)
        xs, ys = self.grid.cell_to_world(i, j)
        with open(os.path.join(self.out_dir, 'obstacles_seen.csv'), 'w') as f:
            f.write('x,y\n' + ''.join(f'{x:.3f},{y:.3f}\n' for x, y in zip(xs.tolist(), ys.tolist())))

    def save_inspection(self, k: int) -> str:
        rgb = image_to_rgb(self.image)
        if rgb is None or not self.out_dir:
            return ''
        path = os.path.join(self.out_dir, f'inspection_wp{k + 1}.png')
        write_png(path, rgb)
        return path

    # ---- action
    def execute(self, goal_handle):
        req = goal_handle.request
        rate = 1.0 / self.prm['control_rate']
        result = RunMission.Result()
        replans = estops = recoveries = 0
        traveled, last_xy = 0.0, None
        t_start = self.now_s()
        unreachable = []
        feedback = RunMission.Feedback()
        with self.lock:
            self.planner.reset_dynamic()
            self.hits[:] = 0
        for k, wp in enumerate(req.waypoints):
            goal = (wp.x, wp.y)
            pose = self.pose()
            while pose is None and rclpy.ok():
                time.sleep(0.05)
                pose = self.pose()
            pts, rec = self.plan_with_recovery(pose[:2], goal)
            recoveries += rec
            if pts is None:
                self.get_logger().warn(f'waypoint {k + 1} {goal}: no path, skipped')
                unreachable.append(k)
                continue
            self.pursuit.set_path(densify(pts, 0.1))
            self.publish_path(pts)
            self.get_logger().info(f'waypoint {k + 1} {goal}: path {path_length(pts):.2f} m')
            t_wp = self.now_s()
            in_estop = False
            reached = False
            t_prev = time.monotonic()
            while rclpy.ok():
                if goal_handle.is_cancel_requested:
                    self.stop()
                    goal_handle.canceled()
                    result.message = 'canceled'
                    return result
                if self.now_s() - t_wp > req.waypoint_timeout_s:
                    self.get_logger().warn(f'waypoint {k + 1}: timeout')
                    break
                t_iter = time.monotonic()
                if DEBUG_STALLS:      # dump every thread's stack if this loop stops cycling for 1.5 s
                    faulthandler.dump_traceback_later(1.5, exit=False)
                if t_iter - t_prev > 0.3:
                    self.get_logger().warn(f'control loop overrun: {t_iter - t_prev:.2f} s wall since last cycle')
                t_prev = t_iter
                pose = self.pose()
                if pose is None:
                    time.sleep(rate)
                    continue
                if last_xy is not None:
                    traveled += math.hypot(pose[0] - last_xy[0], pose[1] - last_xy[1])
                last_xy = pose[:2]
                with self.lock:
                    new, self.new_obstacles = self.new_obstacles, 0
                    scan = self.scan
                if new and self.path_blocked():
                    pts, rec = self.plan_with_recovery(pose[:2], goal)
                    recoveries += rec
                    replans += 1
                    if pts is None:
                        self.get_logger().warn(f'waypoint {k + 1}: blocked, no alternative path')
                        break
                    self.get_logger().info(f'replan {replans}: new obstacles, path {path_length(pts):.2f} m')
                    self.pursuit.set_path(densify(pts, 0.1))
                    self.publish_path(pts)
                v, w, done = self.pursuit.step(*pose)
                if done:
                    reached = True
                    break
                front = front_min(scan.ranges, scan.angle_min, scan.angle_increment) if scan else math.inf
                if v > 0.0 and front < self.prm['stop_distance']:
                    if not in_estop:
                        estops += 1
                        self.get_logger().warn(f'emergency stop: obstacle {front:.2f} m ahead')
                    in_estop = True
                    v = 0.0
                else:
                    in_estop = False
                cmd = Twist()
                cmd.linear.x, cmd.angular.z = float(v), float(w)
                self.cmd_w = float(w)
                self.pub_cmd.publish(cmd)
                feedback.current_waypoint = k + 1
                feedback.distance_remaining_m = float(self.pursuit.remaining(pose[0], pose[1]))
                feedback.replans = replans
                goal_handle.publish_feedback(feedback)
                time.sleep(max(0.0, rate - (time.monotonic() - t_iter)))   # hold the loop period
            self.stop()
            if reached:
                result.reached += 1
                self.sleep_sim(self.prm['dwell_s'])
                img = self.save_inspection(k)
                self.get_logger().info(f'waypoint {k + 1} reached; inspection image {os.path.basename(img) or "none"}')
            else:
                unreachable.append(k)
        self.stop()
        self.save_obstacles()
        self.get_logger().info(f'mission done: {recoveries} obstacle-layer recoveries')
        result.unreachable = unreachable
        result.success = not unreachable
        result.duration_s = float(self.now_s() - t_start)
        result.path_length_m = float(traveled)
        result.replans, result.emergency_stops = replans, estops
        result.message = 'all waypoints reached' if result.success else f'unreachable: {[u + 1 for u in unreachable]}'
        goal_handle.succeed()
        return result


def main():
    rclpy.init()
    node = Navigator()
    ex = MultiThreadedExecutor(num_threads=4)
    ex.add_node(node)
    try:
        ex.spin()
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

