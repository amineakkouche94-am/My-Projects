"""Localisation node: wheel + gyro odometry (TF odom -> base_footprint) and Monte Carlo localisation (map -> odom).

Odometry: translation from the wheel odometry of the Gazebo diff-drive system, heading from the integrated IMU
gyro. Optional injected faults (scenario parameters, clearly artificial): a scale error on the wheel translation
and a constant gyro bias. mode='odom' disables the map correction (dead reckoning baseline).
"""
from __future__ import annotations

import math

import numpy as np
import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped, TransformStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, LaserScan
from tf2_ros import TransformBroadcaster

from .grid import Grid
from .mcl import MclParams, MonteCarloLocalizer, odom_increment


def yaw_of(q) -> float:
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def compose(a, b):
    """Pose a composed with b (both (x, y, yaw))."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], a[2] + b[2])


def inverse(a):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (-c * a[0] - s * a[1], s * a[0] - c * a[1], -a[2])


def make_tf(stamp, parent, child, pose) -> TransformStamped:
    t = TransformStamped()
    t.header.stamp = stamp
    t.header.frame_id = parent
    t.child_frame_id = child
    t.transform.translation.x, t.transform.translation.y = float(pose[0]), float(pose[1])
    t.transform.rotation.z, t.transform.rotation.w = math.sin(pose[2] / 2), math.cos(pose[2] / 2)
    return t


class Localizer(Node):
    def __init__(self):
        super().__init__('localizer')
        p = self.declare_parameters('', [
            ('map_yaml', ''), ('initial_x', 0.0), ('initial_y', 0.0), ('initial_yaw', 0.0),
            ('mode', 'mcl'), ('heading_source', 'imu'), ('odom_scale_error', 0.0), ('gyro_bias', 0.0),
            ('seed', 0), ('particles', 400), ('sensor_x', 0.08)])
        prm = {x.name: x.value for x in p}
        self.mode = prm['mode']
        self.heading_source = prm['heading_source']
        self.scale = 1.0 + prm['odom_scale_error']
        self.gyro_bias = prm['gyro_bias']
        self.sensor_xy = (prm['sensor_x'], 0.0)
        start = (prm['initial_x'], prm['initial_y'], prm['initial_yaw'])
        self.map_to_odom = start                 # odom frame starts at the initial pose
        self.odom = (0.0, 0.0, 0.0)              # base_footprint in odom (with injected faults)
        self.last_wheel = None
        self.imu_yaw, self.last_imu_t, self.imu_ready = 0.0, None, False
        self.mcl = None
        self.last_mcl_odom = self.odom
        if self.mode == 'mcl':
            grid = Grid.from_map_yaml(prm['map_yaml'])
            self.mcl = MonteCarloLocalizer(grid, MclParams(particles=prm['particles']), seed=prm['seed'])
            self.mcl.init(*start)
        self.tf = TransformBroadcaster(self)
        self.pub_odom = self.create_publisher(Odometry, 'odometry/wheel', 10)
        self.pub_pose = self.create_publisher(PoseWithCovarianceStamped, 'localization/pose', 10)
        self.create_subscription(Odometry, 'odom', self.on_odom, 50)
        self.create_subscription(Imu, 'imu', self.on_imu, qos_profile_sensor_data)
        self.create_subscription(LaserScan, 'scan', self.on_scan, qos_profile_sensor_data)
        self.get_logger().info(f'localizer mode={self.mode} heading={self.heading_source} '
                               f'scale_error={prm["odom_scale_error"]} gyro_bias={self.gyro_bias}')

    def on_imu(self, msg: Imu) -> None:
        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if self.last_imu_t is not None and t > self.last_imu_t:
            self.imu_yaw += (msg.angular_velocity.z + self.gyro_bias) * (t - self.last_imu_t)
        self.last_imu_t = t
        self.imu_ready = True

    def on_odom(self, msg: Odometry) -> None:
        q = msg.pose.pose
        wheel = (q.position.x, q.position.y, yaw_of(q.orientation))
        if self.last_wheel is None:
            self.last_wheel, self.last_heading = wheel, self.imu_yaw
            return
        _, trans, _ = odom_increment(self.last_wheel, wheel)
        dx, dy = wheel[0] - self.last_wheel[0], wheel[1] - self.last_wheel[1]
        if dx * math.cos(self.last_wheel[2]) + dy * math.sin(self.last_wheel[2]) < 0:
            trans = -trans                      # reversing
        trans *= self.scale
        if self.heading_source == 'imu' and self.imu_ready:
            dyaw = self.imu_yaw - self.last_heading
            self.last_heading = self.imu_yaw
        else:
            dyaw = math.atan2(math.sin(wheel[2] - self.last_wheel[2]), math.cos(wheel[2] - self.last_wheel[2]))
        x, y, yaw = self.odom
        mid = yaw + dyaw / 2
        self.odom = (x + trans * math.cos(mid), y + trans * math.sin(mid), yaw + dyaw)
        self.last_wheel = wheel
        self.tf.sendTransform(make_tf(msg.header.stamp, 'odom', 'base_footprint', self.odom))
        out = Odometry()
        out.header.stamp = msg.header.stamp
        out.header.frame_id = 'odom'
        out.child_frame_id = 'base_footprint'
        out.pose.pose.position.x, out.pose.pose.position.y = self.odom[0], self.odom[1]
        q = out.pose.pose.orientation
        q.z, q.w = math.sin(self.odom[2] / 2), math.cos(self.odom[2] / 2)
        out.twist = msg.twist
        self.pub_odom.publish(out)

    def on_scan(self, msg: LaserScan) -> None:
        if self.mcl is not None:
            inc = odom_increment(self.last_mcl_odom, self.odom)
            if abs(inc[1]) >= self.mcl.p.min_trans or abs(inc[0] + inc[2]) >= self.mcl.p.min_rot:
                self.mcl.predict(*inc)
                angles = msg.angle_min + msg.angle_increment * np.arange(len(msg.ranges))
                self.mcl.update(np.asarray(msg.ranges), angles, self.sensor_xy)
                self.last_mcl_odom = self.odom
            x, y, yaw, std = self.mcl.estimate()
            self.map_to_odom = compose((x, y, yaw), inverse(self.last_mcl_odom))
        else:
            std = 0.0
        est = compose(self.map_to_odom, self.odom)
        self.tf.sendTransform(make_tf(msg.header.stamp, 'map', 'odom', self.map_to_odom))
        pose = PoseWithCovarianceStamped()
        pose.header.stamp = msg.header.stamp
        pose.header.frame_id = 'map'
        pose.pose.pose.position.x, pose.pose.pose.position.y = est[0], est[1]
        q = pose.pose.pose.orientation
        q.z, q.w = math.sin(est[2] / 2), math.cos(est[2] / 2)
        pose.pose.covariance[0] = pose.pose.covariance[7] = std * std
        self.pub_pose.publish(pose)


def main():
    rclpy.init()
    node = Localizer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
