from glob import glob
from setuptools import find_packages, setup

name = 'aura_yolo'

setup(
    name=name,
    version='0.1.0',
    packages=find_packages(),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + name]),
        (f'share/{name}', ['package.xml', 'requirements.txt']),
        (f'share/{name}/launch', glob('launch/*.launch.py')),
        (f'share/{name}/config', glob('config/*.yaml')),
        (f'share/{name}/models', ['models/best.onnx', 'models/best.engine']),
    ],
    install_requires=['setuptools'],
    maintainer='auraumpbot',
    maintainer_email='auraumpbot@todo.todo',
    description='AURA signboard detection on CPU for simulation',
    entry_points={'console_scripts': [
        'yolo_detector_node = aura_yolo.yolo_detector_node:main',
    ]},
)
