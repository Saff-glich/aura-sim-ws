from math import pi
from pathlib import Path
from tempfile import NamedTemporaryFile

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
    OpaqueFunction,
    RegisterEventHandler,
    SetEnvironmentVariable,
    Shutdown,
)
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit, OnShutdown
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def start_simulation(context):
    share = Path(get_package_share_directory('aura_robot_description'))
    gazebo_share = Path(get_package_share_directory('gazebo_ros'))
    world_name = LaunchConfiguration('world').perform(context)
    workshop_worlds = {
        'empty': share / 'worlds' / 'empty.world',
        'nxgv': share / 'worlds' / 'nxgv_circuit_v2.world',
    }
    world = workshop_worlds.get(world_name)
    if world is None:
        world = Path(world_name).expanduser().resolve()
    if not world.is_file():
        raise RuntimeError(f'Gazebo world not found: {world}')

    robot_options = {'camera': LaunchConfiguration('camera').perform(context)}
    if LaunchConfiguration('lite').perform(context) == 'true':
        robot_options.update(camera_width='320', camera_height='240', camera_rate='10')
    robot = xacro.process_file(str(share / 'urdf' / 'aura_robot.xacro'), mappings=robot_options)
    robot_description = robot.toxml()
    spawn_source = ['-topic', '/robot_description']
    cleanup = []
    mesh_prefix = share.as_uri()
    if mesh_prefix != f'file://{share}':
        # RViz's resource retriever needs escaped paths. Gazebo uses package URIs.
        with NamedTemporaryFile(mode='w', suffix='.urdf', delete=False) as urdf:
            urdf.write(robot_description)
        spawn_file = Path(urdf.name)
        spawn_source = ['-file', str(spawn_file)]
        cleanup.append(RegisterEventHandler(OnShutdown(
            on_shutdown=lambda event, context: spawn_file.unlink(missing_ok=True),
        )))
        robot_description = robot_description.replace(
            'package://aura_robot_description/', f'{mesh_prefix}/',
        )

    sim_time = {'use_sim_time': True}
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(gazebo_share / 'launch' / 'gazebo.launch.py')),
        launch_arguments={
            'world': str(world),
            'gui': LaunchConfiguration('gui'),
            'server_required': 'true',
        }.items(),
    )
    state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[sim_time, {
            'robot_description': ParameterValue(robot_description, value_type=str),
        }],
    )
    wait_for_gazebo = Node(
        package='aura_robot_description',
        executable='wait_for_gazebo.py',
        output='screen',
    )
    spawn_robot = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=[
            '-entity', 'aura_robot', *spawn_source, '-timeout', '45',
            '-x', LaunchConfiguration('x'), '-y', LaunchConfiguration('y'),
            '-z', LaunchConfiguration('z'), '-Y', LaunchConfiguration('yaw'),
        ],
        output='screen',
    )
    controllers = Node(
        package='controller_manager',
        executable='spawner',
        arguments=[
            'joint_state_broadcaster',
            'front_steering_position_controller',
            'rear_wheel_velocity_controller',
            'camera_position_controller',
            '--controller-manager-timeout', '45',
            '--activate-as-group',
        ],
        output='screen',
    )
    drive = Node(
        package='aura_robot_description',
        executable='aura_drive.py',
        parameters=[sim_time],
        output='screen',
    )
    rviz = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(str(share / 'launch' / 'rviz.launch.py')),
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    def start_spawn(event, context):
        if context.is_shutdown:
            return []
        if event.returncode:
            return [Shutdown(reason='Gazebo did not start publishing /clock. See the server log above.')]
        return [spawn_robot]

    def start_controllers(event, context):
        if context.is_shutdown:
            return []
        if event.returncode:
            return [Shutdown(reason='Gazebo could not spawn AURA. See the spawn log above.')]
        return [controllers]

    def start_drive(event, context):
        if context.is_shutdown:
            return []
        if event.returncode:
            return [Shutdown(reason='AURA controllers failed to start. See the controller log above.')]
        return [drive, rviz, LogInfo(msg='AURA is ready. Send Twist commands to /cmd_vel.')]

    return [
        SetEnvironmentVariable('GAZEBO_MODEL_DATABASE_URI', ''),
        *cleanup,
        RegisterEventHandler(OnProcessExit(target_action=wait_for_gazebo, on_exit=start_spawn)),
        RegisterEventHandler(OnProcessExit(target_action=spawn_robot, on_exit=start_controllers)),
        RegisterEventHandler(OnProcessExit(target_action=controllers, on_exit=start_drive)),
        state_publisher,
        gazebo,
        wait_for_gazebo,
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'world', default_value='nxgv', description='empty, nxgv, or a path to a .world file',
        ),
        DeclareLaunchArgument('gui', default_value='true', choices=['true', 'false']),
        DeclareLaunchArgument('rviz', default_value='false', choices=['true', 'false']),
        DeclareLaunchArgument('camera', default_value='true', choices=['true', 'false']),
        DeclareLaunchArgument(
            'lite', default_value='false', choices=['true', 'false'],
            description='Use a 320x240 camera at 10 Hz for slower VMs',
        ),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.04785'),
        DeclareLaunchArgument('yaw', default_value=str(-pi / 2), description='Heading in radians'),
        OpaqueFunction(function=start_simulation),
    ])
