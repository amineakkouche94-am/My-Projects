#!/usr/bin/env python3
"""Publishes what RViz needs to show a mission next to the live topics.

/map        nav_msgs/OccupancyGrid   the known map (maps/warehouse.yaml), transient local
/waypoints  MarkerArray              numbered waypoint markers of the scenario, transient local
/trail      nav_msgs/Path            the localiser's pose history (/localization/pose)

Usage (inside the container, workspace sourced): python3 scene_publisher.py <scenario name>
"""
import sys
from pathlib import Path

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from nav_msgs.msg import OccupancyGrid
from nav_msgs.msg import Path as PathMsg
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from visualization_msgs.msg import Marker, MarkerArray


def read_pgm(path):
    data = Path(path).read_bytes()
    fields, pos = [], 0
    while len(fields) < 4:                       # magic, width, height, maxval (comments skipped)
        while data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b'#':
            pos = data.index(b'\n', pos) + 1
            continue
        end = pos
        while not data[end:end + 1].isspace():
            end += 1
        fields.append(data[pos:end])
        pos = end
    w, h = int(fields[1]), int(fields[2])
    return w, h, data[pos + 1:pos + 1 + w * h]


class ScenePublisher(Node):
    def __init__(self, scenario):
        super().__init__('scene_publisher')
        share = Path(get_package_share_directory('inspection_sim'))
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.map_pub = self.create_publisher(OccupancyGrid, '/map', latched)
        self.wp_pub = self.create_publisher(MarkerArray, '/waypoints', latched)
        self.trail_pub = self.create_publisher(PathMsg, '/trail', 10)
        self.trail = PathMsg()
        self.trail.header.frame_id = 'map'
        self.create_subscription(PoseWithCovarianceStamped, '/localization/pose', self.on_pose, 10)

        meta = yaml.safe_load((share / 'maps' / 'warehouse.yaml').read_text())
        w, h, px = read_pgm(share / 'maps' / meta['image'])
        grid = OccupancyGrid()
        grid.header.frame_id = 'map'
        grid.info.resolution = float(meta['resolution'])
        grid.info.width, grid.info.height = w, h
        grid.info.origin.position.x, grid.info.origin.position.y = meta['origin'][0], meta['origin'][1]
        cells = []
        for row in range(h - 1, -1, -1):          # PGM rows run top-down, the grid bottom-up
            for v in px[row * w:(row + 1) * w]:
                occ = (255 - v) / 255.0
                cells.append(100 if occ > meta['occupied_thresh'] else 0 if occ < meta['free_thresh'] else -1)
        grid.data = cells
        self.map_pub.publish(grid)

        sc = yaml.safe_load((share / 'scenarios' / f'{scenario}.yaml').read_text())
        markers = MarkerArray()
        for k, (x, y) in enumerate(sc.get('waypoints', []), start=1):
            for kind, dx, z in ((Marker.CYLINDER, 0.0, 0.02), (Marker.TEXT_VIEW_FACING, 0.42, 0.45)):
                m = Marker()
                m.header.frame_id = 'map'
                m.ns, m.id, m.type = ('wp', 'label')[kind == Marker.TEXT_VIEW_FACING], k, kind
                m.pose.position.x, m.pose.position.y, m.pose.position.z = float(x) + dx, float(y) + dx, z
                m.pose.orientation.w = 1.0
                if kind == Marker.CYLINDER:
                    m.scale.x = m.scale.y = 0.30
                    m.scale.z = 0.04
                    m.color.r, m.color.g, m.color.b, m.color.a = 0.95, 0.55, 0.10, 0.9
                else:
                    m.text = f'WP{k}'
                    m.scale.z = 0.34
                    m.color.r, m.color.g, m.color.b, m.color.a = 0.1, 0.1, 0.1, 1.0
                markers.markers.append(m)
        self.wp_pub.publish(markers)
        self.get_logger().info(f'map {w}x{h} and {len(markers.markers) // 2} waypoints published')

    def on_pose(self, msg):
        p = PoseStamped()
        p.header = msg.header
        p.pose = msg.pose.pose
        self.trail.poses.append(p)
        self.trail.header.stamp = msg.header.stamp
        self.trail_pub.publish(self.trail)


def main():
    rclpy.init()
    rclpy.spin(ScenePublisher(sys.argv[1] if len(sys.argv) > 1 else 'S2_blocked_aisle'))


if __name__ == '__main__':
    main()
