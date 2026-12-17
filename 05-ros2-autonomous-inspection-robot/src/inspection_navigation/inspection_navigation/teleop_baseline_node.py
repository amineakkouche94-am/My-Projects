"""Teleoperation baseline: replays a fixed velocity-command script open loop (no map, no LiDAR, no feedback).

This stands in for a person driving with a keyboard teleop: the same command sequence every run, so the result
shows how far the robot ends up from where the commands "should" have taken it when nothing closes the loop.
It is a scripted replay, not a human operator. Interactive driving is possible with any Twist teleop publishing
on /cmd_vel (see README).
"""
from __future__ import annotations

import json
import math
import os

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node


def square_script(side: float, v: float, w: float, laps: int = 1):
    """(duration_s, v, w) segments for a counter-clockwise square."""
    seg = []
    for _ in range(4 * laps):
        seg.append((side / v, v, 0.0))
        seg.append((0.5, 0.0, 0.0))
        seg.append(((math.pi / 2) / w, 0.0, w))
        seg.append((0.5, 0.0, 0.0))
    return seg


def nominal_endpoint(start, script):
    """Where the script would take a perfect unicycle (exact integration of each segment)."""
    x, y, yaw = start
    for dur, v, w in script:
        if abs(w) < 1e-9:
            x, y = x + v * dur * math.cos(yaw), y + v * dur * math.sin(yaw)
        else:
            x += v / w * (math.sin(yaw + w * dur) - math.sin(yaw))
            y -= v / w * (math.cos(yaw + w * dur) - math.cos(yaw))
            yaw += w * dur
    return x, y, math.atan2(math.sin(yaw), math.cos(yaw))


class TeleopBaseline(Node):
    def __init__(self):
        super().__init__('teleop_baseline')
        p = self.declare_parameters('', [('side', 2.0), ('v', 0.3), ('w', 0.6), ('laps', 1), ('output_dir', ''),
                                         ('initial_x', 0.0), ('initial_y', 0.0), ('initial_yaw', 0.0),
                                         ('start_delay_s', 3.0)])
        self.prm = {x.name: x.value for x in p}
        self.script = square_script(self.prm['side'], self.prm['v'], self.prm['w'], self.prm['laps'])
        self.pub = self.create_publisher(Twist, 'cmd_vel', 10)
        self.gt = None
        self.create_subscription(Odometry, 'ground_truth', self.on_gt, 20)

    def on_gt(self, m: Odometry) -> None:
        q = m.pose.pose
        yaw = math.atan2(2 * (q.orientation.w * q.orientation.z), 1 - 2 * q.orientation.z ** 2)
        self.gt = (q.position.x, q.position.y, yaw)

    def now(self) -> float:
        return self.get_clock().now().nanoseconds * 1e-9

    def wait(self, seconds: float, cmd: Twist | None = None) -> None:
        end = self.now() + seconds
        while rclpy.ok() and self.now() < end:
            if cmd is not None:
                self.pub.publish(cmd)
            rclpy.spin_once(self, timeout_sec=0.05)

    def run(self) -> dict:
        while rclpy.ok() and (self.gt is None or self.now() == 0.0):
            rclpy.spin_once(self, timeout_sec=0.1)
        self.wait(self.prm['start_delay_s'])
        start_gt = self.gt
        t0 = self.now()
        for dur, v, w in self.script:
            cmd = Twist()
            cmd.linear.x, cmd.angular.z = float(v), float(w)
            self.wait(dur, cmd)
        self.pub.publish(Twist())
        self.wait(1.0, Twist())
        start = (self.prm['initial_x'], self.prm['initial_y'], self.prm['initial_yaw'])
        nominal = nominal_endpoint(start, self.script)
        end = self.gt
        return {
            'mode': 'scripted_teleop_open_loop', 'segments': len(self.script),
            'duration_s': round(self.now() - t0, 2),
            'start_ground_truth': [round(v, 4) for v in start_gt],
            'end_ground_truth': [round(v, 4) for v in end],
            'nominal_end': [round(v, 4) for v in nominal],
            'end_position_error_m': round(math.hypot(end[0] - nominal[0], end[1] - nominal[1]), 4),
            'end_heading_error_rad': round(math.atan2(math.sin(end[2] - nominal[2]), math.cos(end[2] - nominal[2])),
                                           4)}


def main():
    rclpy.init()
    node = TeleopBaseline()
    try:
        out = node.run()
    except KeyboardInterrupt:
        out = {'error': 'interrupted'}
    node.get_logger().info(f'teleop baseline result: {out}')
    if node.prm['output_dir']:
        os.makedirs(node.prm['output_dir'], exist_ok=True)
        with open(os.path.join(node.prm['output_dir'], 'mission_result.json'), 'w') as f:
            json.dump(out, f, indent=2)
    node.destroy_node()
    rclpy.try_shutdown()
