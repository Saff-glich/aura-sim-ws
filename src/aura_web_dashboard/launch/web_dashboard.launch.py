from pathlib import Path
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, LogInfo
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = Path(get_package_share_directory('aura_web_dashboard'))
    yolo_share = Path(get_package_share_directory('aura_yolo'))
    address = '127.0.0.1'

    return LaunchDescription([
        DeclareLaunchArgument('yolo', default_value='false', choices=['true', 'false']),
        Node(
            package='rosbridge_server',
            executable='rosbridge_websocket',
            output='screen',
            parameters=[{
                'port': 9090,
                'address': address,
                'topics_pub_glob': "['/cmd_vel']",
                'topics_sub_glob': (
                    "['/odom', '/imu', '/scan', '/perception/detections', "
                    "'/perception/yolo_debug_image/compressed']"
                ),
                'services_glob': '[]',
                'actions_glob': '[]',
            }],
        ),
        Node(
            package='web_video_server',
            executable='web_video_server',
            output='screen',
            parameters=[{'port': 8080, 'address': address, 'default_qos_profile': 'sensor_data'}],
        ),
        ExecuteProcess(
            cmd=[sys.executable, '-m', 'http.server', '8000', '--bind', address],
            cwd=str(share / 'web'),
            output='screen',
        ),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(yolo_share / 'launch' / 'yolo.launch.py')),
            condition=IfCondition(LaunchConfiguration('yolo')),
        ),
        LogInfo(msg='Dashboard AURA: http://127.0.0.1:8000 dalam browser VM.'),
    ])
