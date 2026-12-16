from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = Path(get_package_share_directory('aura_slam'))

    return LaunchDescription([
        DeclareLaunchArgument(
            'map',
            default_value=str(share / 'maps' / 'navigation_reference.yaml'),
            description='Absolute path to the map YAML file',
        ),
        Node(
            package='nav2_map_server',
            executable='map_server',
            name='map_server',
            parameters=[{'yaml_filename': LaunchConfiguration('map')}],
            output='screen',
        ),
        Node(
            package='nav2_lifecycle_manager',
            executable='lifecycle_manager',
            name='mapping_preview_lifecycle_manager',
            parameters=[{'autostart': True, 'node_names': ['map_server']}],
            output='screen',
        ),
    ])
