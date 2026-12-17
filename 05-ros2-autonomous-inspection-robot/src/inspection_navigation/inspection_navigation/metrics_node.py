"""Metrics recorder: logs ground truth, the localiser's estimate, commands and the active plan to CSV at 10 Hz.

Ground truth comes from Gazebo's OdometryPublisher on the robot model (absolute world pose; the map frame is the
world frame because the map is generated from the same world description). The recorder never feeds anything back
to the robot: it only writes files that the offline analysis (tools/analyse_runs.py) turns into metrics.
"""
from __future__ import annotations

import csv
import math
import os

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped, Twist
from nav_msgs.msg import Odometry
from nav_msgs.msg import Path as PathMsg
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image, LaserScan

from .evaluation import clearance, front_min, image_to_rgb, world_boxes, write_png
from .localizer_node import yaw_of


def cross_track(path, x: float, y: float) -> float:
    """Distance from (x, y) to the polyline `path`."""
    best = math.inf
    for (x0, y0), (x1, y1) in zip(path[:-1], path[1:]):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L2))
        best = min(best, math.hypot(x - (x0 + t * dx), y - (y0 + t * dy)))
    return best


class MetricsRecorder(Node):
    def __init__(self):
        super().__init__('metrics')
        p = self.declare_parameters('', [('output_dir', ''), ('world_yaml', ''), ('variant', 'open'),
                                         ('rate', 10.0)])
        prm = {x.name: x.value for x in p}
        self.boxes = world_boxes(prm['world_yaml'], prm['variant'])
        os.makedirs(prm['output_dir'], exist_ok=True)
        self.f = open(os.path.join(prm['output_dir'], 'timeseries.csv'), 'w', newline='')
        self.w = csv.writer(self.f)
        self.w.writerow(['t', 'gt_x', 'gt_y', 'gt_yaw', 'est_x', 'est_y', 'est_yaw', 'est_std', 'cmd_v', 'cmd_w',
                         'gt_v', 'clearance_m', 'front_min_m', 'cross_track_m', 'plan_id'])
        self.gt = self.est = None
        self.est_std = math.nan
        self.cmd = (0.0, 0.0)
        self.gt_v = 0.0
        self.front = math.nan
        self.plan, self.plan_id = None, 0
        self.paths = []
        self.create_subscription(Odometry, 'ground_truth', self.on_gt, 20)
        self.create_subscription(PoseWithCovarianceStamped, 'localization/pose', self.on_est, 10)
        self.create_subscription(Twist, 'cmd_vel', self.on_cmd, 10)
        self.create_subscription(PathMsg, 'plan', self.on_plan, 10)
        self.create_subscription(LaserScan, 'scan', self.on_scan, qos_profile_sensor_data)
        self.create_subscription(Image, 'overhead/image', self.on_overhead, qos_profile_sensor_data)
        self.create_timer(1.0 / prm['rate'], self.tick)
        self.out_dir = prm['output_dir']
        self.overhead_first, self.overhead_last = None, None

    def on_gt(self, m: Odometry) -> None:
        q = m.pose.pose
        self.gt = (q.position.x, q.position.y, yaw_of(q.orientation))
        self.gt_v = m.twist.twist.linear.x

    def on_est(self, m: PoseWithCovarianceStamped) -> None:
        q = m.pose.pose
        self.est = (q.position.x, q.position.y, yaw_of(q.orientation))
        self.est_std = math.sqrt(max(m.pose.covariance[0], 0.0))

    def on_cmd(self, m: Twist) -> None:
        self.cmd = (m.linear.x, m.angular.z)

    def on_scan(self, m: LaserScan) -> None:
        self.front = front_min(m.ranges, m.angle_min, m.angle_increment)

    def on_overhead(self, m: Image) -> None:
        # the overhead camera is an evaluation-only view of the whole warehouse (0.5 Hz)
        if self.overhead_first is None and self.gt is not None:
            self.overhead_first = m
        self.overhead_last = m

    def on_plan(self, m: PathMsg) -> None:
        self.plan = [(p.pose.position.x, p.pose.position.y) for p in m.poses]
        self.plan_id += 1
        self.paths.append(self.plan)

    def tick(self) -> None:
        if self.gt is None:
            return
        t = self.get_clock().now().nanoseconds * 1e-9
        gx, gy, gyaw = self.gt
        est = self.est or (math.nan, math.nan, math.nan)
        ct = cross_track(self.plan, gx, gy) if self.plan and len(self.plan) > 1 else math.nan
        self.w.writerow([f'{t:.2f}', f'{gx:.4f}', f'{gy:.4f}', f'{gyaw:.4f}', f'{est[0]:.4f}', f'{est[1]:.4f}',
                         f'{est[2]:.4f}', f'{self.est_std:.4f}', f'{self.cmd[0]:.3f}', f'{self.cmd[1]:.3f}',
                         f'{self.gt_v:.3f}', f'{clearance(gx, gy, gyaw, self.boxes):.4f}', f'{self.front:.3f}',
                         f'{ct:.4f}', self.plan_id])

    def close(self) -> None:
        self.f.close()
        for tag, msg in (('start', self.overhead_first), ('end', self.overhead_last)):
            rgb = image_to_rgb(msg)
            if rgb is not None:
                write_png(os.path.join(self.out_dir, f'overhead_{tag}.png'), rgb)
        with open(os.path.join(self.out_dir, 'plans.csv'), 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['plan_id', 'x', 'y'])
            for k, path in enumerate(self.paths, start=1):
                for x, y in path:
                    w.writerow([k, f'{x:.3f}', f'{y:.3f}'])


def main():
    rclpy.init()
    node = MetricsRecorder()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.close()
        node.destroy_node()
        rclpy.try_shutdown()
