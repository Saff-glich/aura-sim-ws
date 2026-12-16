#!/usr/bin/env python3

"""A forward-only, three-sector LiDAR exercise for AURA in Gazebo."""

from math import inf, isfinite, radians, remainder, tau
from time import monotonic

import rclpy
from geometry_msgs.msg import Twist
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import LaserScan


def sector_distances(scan):
    """Return the closest usable range in the front, left and right sectors."""
    if (not all(isfinite(value) for value in (
            scan.angle_min, scan.angle_increment, scan.range_min, scan.range_max))
            or scan.angle_increment == 0.0
            or not 0.0 <= scan.range_min < scan.range_max):
        return None

    front_limit, side_limit = radians(25), radians(80)
    front, left, right = [], [], []
    for index, distance in enumerate(scan.ranges):
        angle = remainder(scan.angle_min + index * scan.angle_increment, tau)
        if abs(angle) <= front_limit:
            sector = front
        elif front_limit < angle <= side_limit:
            sector = left
        elif -side_limit <= angle < -front_limit:
            sector = right
        else:
            continue

        if distance == inf:
            sector.append(scan.range_max)
        elif distance == -inf:
            sector.append(scan.range_min)
        elif scan.range_min <= distance <= scan.range_max:
            sector.append(distance)
        else:
            sector.append(None)

    nearest = []
    for sector in (front, left, right):
        valid = [distance for distance in sector if distance is not None]
        if not valid or len(valid) * 2 < len(sector):
            return None
        nearest.append(min(valid))
    return tuple(nearest)


class ObstacleAvoidance(Node):
    def __init__(self):
        super().__init__('obstacle_avoidance')
        startup_only = ParameterDescriptor(read_only=True)
        self.cruise_speed = self.declare_parameter('cruise_speed', 0.20, startup_only).value
        self.turn_speed = self.declare_parameter('turn_speed', 0.15, startup_only).value
        self.stop_distance = self.declare_parameter('stop_distance', 0.24, startup_only).value
        self.turn_distance = self.declare_parameter('turn_distance', 0.62, startup_only).value
        self.clear_distance = self.declare_parameter('clear_distance', 0.82, startup_only).value
        self.side_clearance = self.declare_parameter('side_clearance', 0.40, startup_only).value
        self.turn_curvature = self.declare_parameter('turn_curvature', 2.5, startup_only).value
        self.scan_timeout = self.declare_parameter('scan_timeout', 0.45, startup_only).value
        if not (
            0.0 < self.turn_speed <= self.cruise_speed <= 0.30
            and 0.20 <= self.stop_distance < self.turn_distance < self.clear_distance < inf
            and self.stop_distance <= self.side_clearance < inf
            and 0.0 < self.turn_curvature <= 4.0
            and 0.0 < self.scan_timeout <= 0.50
        ):
            raise ValueError('Invalid speed, distance, curvature or scan timeout parameters')

        self.distances = None
        self.last_scan = 0.0
        self.turn_direction = 0
        self.last_status = None
        self.velocity = self.create_publisher(Twist, '/cmd_vel', 10)
        self.scan_subscription = self.create_subscription(
            LaserScan, '/scan', self.receive_scan, qos_profile_sensor_data
        )
        self.control_timer = self.create_timer(
            0.05, self.control, clock=Clock(clock_type=ClockType.STEADY_TIME)
        )

    def receive_scan(self, scan):
        self.distances = sector_distances(scan)
        self.last_scan = monotonic()

    def publish(self, speed, yaw_rate, status):
        command = Twist()
        command.linear.x = speed
        command.angular.z = yaw_rate
        self.velocity.publish(command)
        if status != self.last_status:
            self.get_logger().info(status)
            self.last_status = status

    def control(self):
        if self.distances is None or monotonic() - self.last_scan > self.scan_timeout:
            self.turn_direction = 0
            self.publish(0.0, 0.0, 'Stopped: waiting for a fresh, usable scan')
            return

        front, left, right = self.distances
        if front <= self.stop_distance:
            self.turn_direction = 0
            self.publish(0.0, 0.0, 'Stopped: front obstacle too close')
            return

        # Keep the selected turn until the front clears a wider threshold.
        if front >= self.clear_distance:
            self.turn_direction = 0
        if self.turn_direction == 0 and front > self.turn_distance:
            self.publish(self.cruise_speed, 0.0, 'Driving straight')
            return

        if self.turn_direction == 0:
            self.turn_direction = 1 if left >= right else -1

        turn_space = left if self.turn_direction > 0 else right
        if turn_space < self.side_clearance:
            self.turn_direction = 0
            self.publish(0.0, 0.0, 'Stopped: insufficient room to turn')
            return

        side = 'left' if self.turn_direction > 0 else 'right'
        yaw_rate = self.turn_direction * self.turn_speed * self.turn_curvature
        self.publish(self.turn_speed, yaw_rate, f'Turning {side}')


def main():
    # Let Python handle Ctrl+C while ROS is still able to send a final stop.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = None
    try:
        node = ObstacleAvoidance()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.publish(0.0, 0.0, 'Stopped: node exiting')
            node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
