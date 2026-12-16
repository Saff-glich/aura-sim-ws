from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    exercises = Path(get_package_share_directory('aura_exercises'))
    description = Path(get_package_share_directory('aura_robot_description'))

    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', choices=['true', 'false']),
        DeclareLaunchArgument('lite', default_value='false', choices=['true', 'false']),
        DeclareLaunchArgument('rviz', default_value='false', choices=['true', 'false']),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(description / 'launch' / 'sim.launch.py')),
            launch_arguments={
                'world': str(exercises / 'worlds' / 'obstacles.world'),
                'x': '0.0',
                'y': '0.0',
                'yaw': '0.0',
                'gui': LaunchConfiguration('gui'),
                'lite': LaunchConfiguration('lite'),
                'rviz': LaunchConfiguration('rviz'),
            }.items(),
        ),
    ])
