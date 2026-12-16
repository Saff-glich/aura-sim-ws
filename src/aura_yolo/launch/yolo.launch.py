import os
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    share = Path(get_package_share_directory('aura_yolo'))
    python_paths = [str(share / 'python')]
    if os.environ.get('PYTHONPATH'):
        python_paths.append(os.environ['PYTHONPATH'])

    return LaunchDescription([
        DeclareLaunchArgument(
            'model_path',
            default_value=str(share / 'models' / 'best.onnx'),
            description='Path to a YOLO detect ONNX model for CPU inference',
        ),
        Node(
            package='aura_yolo',
            executable='yolo_detector_node',
            output='screen',
            parameters=[
                str(share / 'config' / 'yolo_params.yaml'),
                {'model_path': ParameterValue(LaunchConfiguration('model_path'), value_type=str)},
            ],
            additional_env={
                'PYTHONPATH': os.pathsep.join(python_paths),
                'PYTHONNOUSERSITE': '1',
            },
        ),
    ])
