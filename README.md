# AURA Simulation Workspace

ROS 2 Humble and Gazebo Classic simulation for AURA workshop Labs 13–20. Use Ubuntu 22.04. Start with the [basic workspace](https://github.com/Saff-glich/aura-basic-ws) if you are new to ROS 2.

## Install

```bash
git clone https://github.com/Saff-glich/aura-sim-ws.git ~/aura_sim_ws
cd ~/aura_sim_ws
bash ros2setup.sh
bash check_setup.sh
```

Colcon generates `build/`, `install/` and `log/` during setup. When you have edited the source, run `bash setup.sh` from a fresh terminal in the workspace to rebuild.

## Run

Source Humble and the AURA overlay in each terminal pane.

```bash
cd ~/aura_sim_ws
source /opt/ros/humble/setup.bash
source install/local_setup.bash
```

Run each command in its own sourced pane. Wait for **AURA is ready** before starting RViz or teleop.

```bash
ros2 launch aura_robot_description sim.launch.py world:=empty lite:=true
ros2 launch aura_robot_description rviz.launch.py
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p speed:=0.2 -p turn:=0.8
```

Use `i` to drive forward, `u` or `o` to turn while moving, `j` or `l` to steer the front wheels in place, `,` to reverse and `k` to stop.

For CPU-based YOLO in the dashboard, run `bash setup_yolo.sh` once after building.
