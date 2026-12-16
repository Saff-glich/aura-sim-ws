cmake_minimum_required(VERSION 3.8)
project(aura_navigation)
find_package(ament_cmake REQUIRED)
install(DIRECTORY behavior_trees config launch models rviz
  DESTINATION share/${PROJECT_NAME}
  PATTERN "__pycache__" EXCLUDE
)
ament_package()
