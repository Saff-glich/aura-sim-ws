from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from nav2_common.launch import RewrittenYaml


def start_navigation(context):
    share = Path(get_package_share_directory('aura_navigation'))
    mapping = Path(get_package_share_directory('aura_slam'))
    nav2 = Path(get_package_share_directory('nav2_bringup'))
    reference = (mapping / 'maps' / 'navigation_reference.yaml').resolve()
    map_file = Path(LaunchConfiguration('map').perform(context)).expanduser().resolve()
    use_reference_pose = (
        LaunchConfiguration('initial_pose').perform(context) == 'auto' and map_file == reference
    )

    params = RewrittenYaml(
        source_file=str(share / 'config' / 'nav2.yaml'),
        root_key='',
        param_rewrites={
            'set_initial_pose': 'true' if use_reference_pose else 'false',
            'default_nav_to_pose_bt_xml': str(share / 'behavior_trees' / 'navigate_to_pose.xml'),
            'default_nav_through_poses_bt_xml': str(share / 'behavior_trees' / 'navigate_through_poses.xml'),
        },
        convert_types=True,
    )
    return [
        LogInfo(msg=(
            'AMCL will initialize at the reference world spawn (0, 0, yaw 0).'
            if use_reference_pose else
            'Set the robot pose with 2D Pose Estimate in RViz to activate navigation.'
        )),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(nav2 / 'launch' / 'bringup_launch.py')),
            launch_arguments={
                'map': str(map_file),
                'slam': 'False',
                'use_sim_time': 'True',
                'params_file': params,
                'use_composition': 'False',
                'autostart': 'True',
            }.items(),
        ),
    ]


def generate_launch_description():
    mapping = Path(get_package_share_directory('aura_slam'))
    return LaunchDescription([
        DeclareLaunchArgument(
            'map',
            default_value=str(mapping / 'maps' / 'navigation_reference.yaml'),
            description='Path to the occupancy map YAML',
        ),
        DeclareLaunchArgument(
            'initial_pose', default_value='auto', choices=['auto', 'manual'],
            description='Initialize AMCL at the spawn pose for the supplied reference map',
        ),
        OpaqueFunction(function=start_navigation),
    ])
