cmake_minimum_required(VERSION 3.8)
project(aura_msgs)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(std_msgs REQUIRED)
find_package(action_msgs REQUIRED) # ADDED: Core action dependency
find_package(rosidl_default_generators REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "action/ApproachParking.action"
  "action/SidePark.action"
  "msg/Detection.msg"
  "msg/DetectionArray.msg"
  "msg/BoxPose.msg"
  DEPENDENCIES std_msgs action_msgs # ADDED: action_msgs to dependencies
)

# ADDED: Export runtime dependencies for downstream packages
ament_export_dependencies(rosidl_default_runtime)

ament_package()
