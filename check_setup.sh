#!/usr/bin/env bash
set -eo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

failed=0
check() {
    local label=$1
    shift
    if "$@"; then
        printf '[OK] %s\n' "$label"
    else
        printf '[GAGAL] %s\n' "$label" >&2
        failed=1
    fi
}

command_exists() {
    command -v "$1" >/dev/null
}

source /etc/os-release
check "Ubuntu 22.04" test "$ID:$VERSION_ID" = ubuntu:22.04
check "Locale UTF-8" test "$(locale charmap 2>/dev/null)" = UTF-8
for command_name in git nano terminator pkg-config colcon rosdep gzserver gzclient; do
    check "$command_name" command_exists "$command_name"
done
gazebo_version=$(pkg-config --modversion gazebo 2>/dev/null || true)
check "Gazebo Classic 11" test "${gazebo_version%%.*}" = 11

check "Persekitaran ROS 2 Humble" test -r /opt/ros/humble/setup.bash
if [[ ! -r /opt/ros/humble/setup.bash ]]; then
    exit 1
fi
source /opt/ros/humble/setup.bash

check "Workspace AURA telah dibina" test -r install/local_setup.bash
if [[ -r install/local_setup.bash ]]; then
    source install/local_setup.bash
fi

ros_packages=$(ros2 pkg list)
for package in rviz2 rviz_default_plugins gazebo_ros gazebo_plugins gazebo_ros2_control xacro robot_state_publisher \
    teleop_twist_keyboard nav2_bringup slam_toolbox aura_robot_description ackermann_gazebo_plugins \
    aura_exercises aura_slam aura_navigation aura_msgs aura_yolo aura_web_dashboard rosbridge_server web_video_server; do
    check "$package" grep -Fxq "$package" <<< "$ros_packages"
done

if grep -Fxq ackermann_gazebo_plugins <<< "$ros_packages"; then
    plugin_prefix=$(ros2 pkg prefix ackermann_gazebo_plugins)
    check "Plugin lampu isyarat NXGV" test -r "$plugin_prefix/lib/libtraffic_light_plugin.so"
fi

if grep -Fxq aura_robot_description <<< "$ros_packages"; then
    aura_share=$(ros2 pkg prefix --share aura_robot_description)
    check "Launch AURA" test -r "$aura_share/launch/sim.launch.py"
    check "Launch RViz AURA" test -r "$aura_share/launch/rviz.launch.py"
    check "World kosong AURA" test -r "$aura_share/worlds/empty.world"
    check "World NXGV" test -r "$aura_share/worlds/nxgv_circuit_v2.world"
fi

if grep -Fxq aura_exercises <<< "$ros_packages"; then
    exercises_share=$(ros2 pkg prefix --share aura_exercises)
    check "World latihan kotak" test -r "$exercises_share/worlds/obstacles.world"
    check "World labirin" test -r "$exercises_share/worlds/maze.world"
    check "Launch Bulatan UMPSA" test -r "$exercises_share/launch/umpsa.launch.py"
    check "World Bulatan UMPSA" test -r "$exercises_share/worlds/umpsa_roundabout.world"
    check "Aset jalan UMPSA" test -r "$exercises_share/models/umpsa_course/materials/textures/course.png"
fi

if grep -Fxq aura_slam <<< "$ros_packages"; then
    mapping_share=$(ros2 pkg prefix --share aura_slam)
    check "World navigasi" test -r "$mapping_share/worlds/navigation.world"
    check "Peta rujukan" test -r "$mapping_share/maps/navigation_reference.pgm"
fi

if grep -Fxq aura_navigation <<< "$ros_packages"; then
    navigation_share=$(ros2 pkg prefix --share aura_navigation)
    check "Launch Nav2" test -r "$navigation_share/launch/navigation.launch.py"
fi

if grep -Fxq aura_web_dashboard <<< "$ros_packages"; then
    dashboard_share=$(ros2 pkg prefix --share aura_web_dashboard)
    check "Halaman dashboard AURA" test -r "$dashboard_share/web/index.html"
fi

if grep -Fxq aura_yolo <<< "$ros_packages"; then
    yolo_share=$(ros2 pkg prefix --share aura_yolo)
    check "Model YOLO ONNX" test -r "$yolo_share/models/best.onnx"
    check "Model YOLO TensorRT" test -r "$yolo_share/models/best.engine"
fi

check "Dependency workspace (rosdep)" rosdep check --from-paths src --ignore-src --rosdistro humble
exit "$failed"
