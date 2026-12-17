"""Mission client: sends the scenario's waypoint list to the RunMission action and stores the result as JSON.

The node exits when the result arrives (or on timeout); the scenario launch file shuts the whole simulation down
when this process ends.
"""
from __future__ import annotations

import json
import os
import time

import rclpy
from geometry_msgs.msg import Point
from rclpy.action import ActionClient
from rclpy.node import Node

from inspection_interfaces.action import RunMission


class MissionClient(Node):
    def __init__(self):
        super().__init__('mission')
        p = self.declare_parameters('', [
            ('waypoints', [0.0]), ('waypoint_timeout_s', 90.0), ('mission_timeout_s', 600.0),
            ('output_dir', ''), ('start_delay_s', 3.0)])
        self.prm = {x.name: x.value for x in p}
        flat = list(self.prm['waypoints'])
        self.waypoints = [(flat[k], flat[k + 1]) for k in range(0, len(flat) - 1, 2)]
        self.client = ActionClient(self, RunMission, 'run_mission')
        self.feedback_log = []

    def on_feedback(self, msg) -> None:
        fb = msg.feedback
        self.feedback_log.append((round(time.monotonic(), 2), fb.current_waypoint,
                                  round(fb.distance_remaining_m, 2), fb.replans))

    def run(self) -> dict:
        if not self.client.wait_for_server(timeout_sec=60.0):
            return {'error': 'action server run_mission not available'}
        # give the localiser and the LiDAR obstacle layer a moment of sim time
        t0 = self.get_clock().now().nanoseconds
        while rclpy.ok() and (self.get_clock().now().nanoseconds - t0) * 1e-9 < self.prm['start_delay_s']:
            rclpy.spin_once(self, timeout_sec=0.1)
        goal = RunMission.Goal()
        goal.waypoints = [Point(x=float(x), y=float(y)) for x, y in self.waypoints]
        goal.waypoint_timeout_s = float(self.prm['waypoint_timeout_s'])
        self.get_logger().info(f'sending mission with {len(goal.waypoints)} waypoints')
        fut = self.client.send_goal_async(goal, feedback_callback=self.on_feedback)
        rclpy.spin_until_future_complete(self, fut, timeout_sec=30.0)
        handle = fut.result()
        if handle is None or not handle.accepted:
            return {'error': 'goal rejected'}
        res_fut = handle.get_result_async()
        rclpy.spin_until_future_complete(self, res_fut, timeout_sec=self.prm['mission_timeout_s'])
        if not res_fut.done():
            handle.cancel_goal_async()
            return {'error': 'mission timeout'}
        r = res_fut.result().result
        return {
            'success': bool(r.success), 'reached': int(r.reached), 'waypoints': len(self.waypoints),
            'unreachable_waypoints': [int(u) + 1 for u in r.unreachable], 'duration_s': round(r.duration_s, 2),
            'path_length_m': round(r.path_length_m, 3), 'replans': int(r.replans),
            'emergency_stops': int(r.emergency_stops), 'message': r.message,
            'feedback_messages': len(self.feedback_log)}


def main():
    rclpy.init()
    node = MissionClient()
    try:
        out = node.run()
    except KeyboardInterrupt:
        out = {'error': 'interrupted'}
    node.get_logger().info(f'mission result: {out}')
    if node.prm['output_dir']:
        os.makedirs(node.prm['output_dir'], exist_ok=True)
        with open(os.path.join(node.prm['output_dir'], 'mission_result.json'), 'w') as f:
            json.dump(out, f, indent=2)
    node.destroy_node()
    rclpy.try_shutdown()
