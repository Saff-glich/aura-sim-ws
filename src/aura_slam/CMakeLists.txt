cmake_minimum_required(VERSION 3.8)
project(aura_slam)
find_package(ament_cmake REQUIRED)
install(DIRECTORY config launch maps rviz worlds
  DESTINATION share/${PROJECT_NAME}
  PATTERN "__pycache__" EXCLUDE
)
ament_package()
