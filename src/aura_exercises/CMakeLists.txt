cmake_minimum_required(VERSION 3.8)
project(aura_exercises)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch models worlds
  DESTINATION share/${PROJECT_NAME}
  PATTERN "__pycache__" EXCLUDE
)
install(PROGRAMS scripts/obstacle_avoidance.py scripts/wall_following.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
