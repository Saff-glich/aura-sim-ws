from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = Path(get_package_share_directory('aura_exercises'))

    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=str(share / 'config' / 'wall_following.yaml'),
            description='YAML file for the wall_following node',
        ),
        Node(
            package='aura_exercises',
            executable='wall_following.py',
            output='screen',
            parameters=[LaunchConfiguration('params_file')],
        ),
    ])
