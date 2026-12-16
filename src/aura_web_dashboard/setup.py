from glob import glob
from setuptools import find_packages, setup

name = 'aura_web_dashboard'

setup(
    name=name,
    version='0.1.0',
    packages=find_packages(),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + name]),
        (f'share/{name}', ['package.xml']),
        (f'share/{name}/launch', glob('launch/*.launch.py')),
        (f'share/{name}/web', glob('web/*.*')),
        (f'share/{name}/web/vendor', glob('web/vendor/*.*')),
    ],
    install_requires=['setuptools'],
    maintainer='auraumpbot',
    maintainer_email='auraumpbot@todo.todo',
    description='Web teleoperation and diagnostics for AURA simulation',
    license='Apache-2.0',
)
