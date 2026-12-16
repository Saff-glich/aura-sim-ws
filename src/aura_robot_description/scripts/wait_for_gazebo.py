#!/usr/bin/env python3

"""Wait for the first Gazebo physics update before spawning AURA."""

from time import monotonic

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rosgraph_msgs.msg import Clock


def main():
    rclpy.init()
    node = Node('aura_wait_for_gazebo')
    clock_received = False

    def receive_clock(message):
        nonlocal clock_received
        clock_received = message.clock.sec != 0 or message.clock.nanosec != 0

    node.create_subscription(Clock, '/clock', receive_clock, qos_profile_sensor_data)
    node.get_logger().info('Waiting for Gazebo physics on /clock before spawning AURA.')
    deadline = monotonic() + 90.0

    try:
        while rclpy.ok() and not clock_received and monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.2)
        return 0 if clock_received else 1
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
