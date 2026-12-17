"""Run one scenario end to end: Gazebo (headless) + robot + bridge + localiser + navigator/teleop + metrics.

    ros2 launch inspection_sim scenario.launch.py scenario:=S1_open_inspection seed:=1 output_dir:=/results/S1/run_1

The scenario YAML (share/inspection_sim/scenarios/<scenario>.yaml) selects the world variant, the start pose,
the controller (navigation mission or teleop baseline), the waypoints and any injected odometry faults.
The whole launch shuts down when the mission client (or the teleop baseline) exits.
"""
from pathlib import Path

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    EmitEvent,
    ExecuteProcess,
    OpaqueFunction,
    RegisterEventHandler,
    TimerAction,
)
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def setup(context, *args, **kwargs):
    sim_share = Path(get_package_share_directory('inspection_sim'))
    desc_share = Path(get_package_share_directory('inspection_description'))
    name = LaunchConfiguration('scenario').perform(context)
    seed = int(LaunchConfiguration('seed').perform(context))
    out = LaunchConfiguration('output_dir').perform(context)
    gui = LaunchConfiguration('gui').perform(context).lower() == 'true'
    sc = yaml.safe_load((sim_share / 'scenarios' / f'{name}.yaml').read_text())
    world = sim_share / 'worlds' / f'warehouse_{sc["world"]}.sdf'
    map_yaml = str(sim_share / 'maps' / 'warehouse.yaml')
    world_yaml = str(sim_share / 'worlds_src' / 'warehouse.yaml')
    x0, y0, yaw0 = sc['start']
    sim_time = {'use_sim_time': True}
    loc = sc.get('localizer', {})

    gz_cmd = ['gz', 'sim', '-r', '--seed', str(seed), str(world)]
    gz_cmd[2:2] = [] if gui else ['-s', '--headless-rendering']
    actions = [
        ExecuteProcess(cmd=gz_cmd, output='log', name='gz_sim'),
        Node(package='robot_state_publisher', executable='robot_state_publisher', output='log',
             parameters=[{'robot_description': ParameterValue(
                 Command(['xacro ', str(desc_share / 'urdf' / 'inspection_bot.urdf.xacro')]), value_type=str)},
                 sim_time]),
        Node(package='ros_gz_bridge', executable='parameter_bridge', output='log', name='gz_bridge',
             parameters=[{'config_file': str(sim_share / 'config' / 'bridge.yaml')}]),
        TimerAction(period=3.0, actions=[
            Node(package='ros_gz_sim', executable='create', output='log', name='spawn',
                 arguments=['-world', 'warehouse', '-topic', 'robot_description', '-name', 'inspection_bot',
                            '-x', str(x0), '-y', str(y0), '-z', '0.02', '-Y', str(yaw0)])]),
        Node(package='inspection_navigation', executable='localizer', output='log',
             parameters=[{'map_yaml': map_yaml, 'initial_x': float(x0), 'initial_y': float(y0),
                          'initial_yaw': float(yaw0), 'mode': loc.get('mode', 'mcl'),
                          'odom_scale_error': float(loc.get('odom_scale_error', 0.0)),
                          'gyro_bias': float(loc.get('gyro_bias', 0.0)), 'seed': seed}, sim_time]),
        Node(package='inspection_navigation', executable='metrics', output='log',
             parameters=[{'output_dir': out, 'world_yaml': world_yaml, 'variant': sc['world']}, sim_time]),
    ]
    if sc['controller'] == 'navigation':
        flat = [float(v) for wp in sc['waypoints'] for v in wp]
        actions.append(Node(package='inspection_navigation', executable='navigator', output='log',
                            parameters=[{'map_yaml': map_yaml, 'output_dir': out}, sim_time]))
        client = Node(package='inspection_navigation', executable='mission', output='screen',
                      parameters=[{'waypoints': flat, 'waypoint_timeout_s': float(sc['waypoint_timeout_s']),
                                   'mission_timeout_s': float(sc['mission_timeout_s']), 'output_dir': out},
                                  sim_time])
    else:
        t = sc['teleop']
        client = Node(package='inspection_navigation', executable='teleop_baseline', output='screen',
                      parameters=[{'side': float(t['side']), 'v': float(t['v']), 'w': float(t['w']),
                                   'laps': int(t['laps']), 'output_dir': out, 'initial_x': float(x0),
                                   'initial_y': float(y0), 'initial_yaw': float(yaw0)}, sim_time])
    actions += [
        TimerAction(period=8.0, actions=[client]),
        RegisterEventHandler(OnProcessExit(target_action=client,
                                           on_exit=[EmitEvent(event=Shutdown(reason='scenario finished'))])),
    ]
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('scenario', default_value='S1_open_inspection'),
        DeclareLaunchArgument('seed', default_value='1'),
        DeclareLaunchArgument('output_dir', default_value='/tmp/inspection_run'),
        DeclareLaunchArgument('gui', default_value='false', description='true: run the Gazebo GUI as well'),
        OpaqueFunction(function=setup),
    ])
