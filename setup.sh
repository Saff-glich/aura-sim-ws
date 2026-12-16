#!/usr/bin/env bash
set -eo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ ! -f /opt/ros/humble/setup.bash ]]; then
    echo "Pasang ROS 2 Humble dahulu. Rujuk README.md." >&2
    exit 1
fi

if ! command -v rosdep >/dev/null || ! command -v colcon >/dev/null; then
    echo "Pasang ros-dev-tools dahulu. Rujuk README.md." >&2
    exit 1
fi

source /opt/ros/humble/setup.bash
if ! rosdep check --from-paths src --ignore-src --rosdistro humble >/dev/null 2>&1; then
    echo "Menyediakan rosdep dan memasang dependency AURA."
    if [[ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]]; then
        sudo rosdep init
    fi
    rosdep update --rosdistro humble
    rosdep install --from-paths src --ignore-src --rosdistro humble -y
fi
echo "Membina workspace AURA dengan colcon."
colcon build --base-paths src
