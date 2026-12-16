cmake_minimum_required(VERSION 3.8)
project(aura_robot_description)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch meshes models rviz urdf worlds
  DESTINATION share/${PROJECT_NAME}
  PATTERN "__pycache__" EXCLUDE
)
install(FILES LICENSE DESTINATION share/${PROJECT_NAME})
install(PROGRAMS scripts/aura_drive.py scripts/wait_for_gazebo.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
