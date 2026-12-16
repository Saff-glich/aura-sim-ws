#!/usr/bin/env python3

"""Follow the right wall of the AURA training maze."""

from math import atan2, cos, inf, isfinite, radians, remainder, sin, tau
from statistics import median
from time import monotonic

import rclpy
from geometry_msgs.msg import Twist
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from sensor_msgs.msg import LaserScan

from obstacle_avoidance import sector_distances


RIGHT = radians(-90)
FRONT_RIGHT = radians(-55)
LEFT_OPENING = radians(65)
MAX_FOLLOW_CURVATURE = 2.4
CORNER_CURVATURE = 3.0
LEFT_CLEARANCE = 0.90
MAX_WALL_DISTANCE = 0.90


def angular_ranges(scan, bearing, half_width):
    return [
        distance for index, distance in enumerate(scan.ranges)
        if abs(remainder(scan.angle_min + index * scan.angle_increment - bearing, tau))
        <= half_width
        and (abs(distance) == inf or scan.range_min <= distance <= scan.range_max)
    ]


def right_wall(scan):
    """Estimate wall distance and heading from two short LiDAR sectors."""
    side = [value for value in angular_ranges(scan, RIGHT, radians(3)) if isfinite(value)]
    ahead = [value for value in angular_ranges(scan, FRONT_RIGHT, radians(3))
             if isfinite(value)]
    if min(len(side), len(ahead)) < 3:
        return None

    side_range, ahead_range = median(side), median(ahead)
    front_x = ahead_range * cos(FRONT_RIGHT)
    front_y = ahead_range * sin(FRONT_RIGHT)
    heading = atan2(front_y + side_range, front_x)
    distance = side_range * cos(heading)
    return (distance, heading) if distance <= MAX_WALL_DISTANCE else None


class WallFollowing(Node):
    def __init__(self):
        super().__init__('wall_following')
        startup_only = ParameterDescriptor(read_only=True)
        self.target_distance = self.declare_parameter('target_distance', 0.48, startup_only).value
        self.follow_speed = self.declare_parameter('follow_speed', 0.20, startup_only).value
        self.turn_speed = self.declare_parameter('turn_speed', 0.14, startup_only).value
        self.distance_gain = self.declare_parameter('distance_gain', 4.0, startup_only).value
        self.lookahead = self.declare_parameter('lookahead', 0.28, startup_only).value
        self.corner_distance = self.declare_parameter('corner_distance', 0.65, startup_only).value
        self.stop_distance = self.declare_parameter('stop_distance', 0.24, startup_only).value
        self.scan_timeout = self.declare_parameter('scan_timeout', 0.45, startup_only).value
        if not (
            0.25 <= self.target_distance <= 0.70
            and 0.0 < self.turn_speed <= self.follow_speed <= 0.30
            and 0.0 < self.distance_gain <= 10.0
            and 0.0 < self.lookahead <= 0.60
            and 0.20 <= self.stop_distance < self.corner_distance <= 0.80
            and 0.0 < self.scan_timeout <= 0.50
        ):
            raise ValueError('Invalid distance, speed, gain, lookahead, or scan timeout')

        self.scan = None
        self.last_scan = 0.0
        self.turning = False
        self.last_status = None
        self.velocity = self.create_publisher(Twist, '/cmd_vel', 10)
        self.scan_subscription = self.create_subscription(
            LaserScan, '/scan', self.receive_scan, qos_profile_sensor_data
        )
        self.control_timer = self.create_timer(
            0.05, self.control, clock=Clock(clock_type=ClockType.STEADY_TIME)
        )

    def receive_scan(self, scan):
        self.scan = scan
        self.last_scan = monotonic()

    def publish(self, speed, curvature, status):
        command = Twist()
        command.linear.x = speed
        command.angular.z = speed * curvature
        self.velocity.publish(command)
        if status != self.last_status:
            self.get_logger().info(status)
            self.last_status = status

    def control(self):
        if self.scan is None or monotonic() - self.last_scan > self.scan_timeout:
            self.publish(0.0, 0.0, 'Stopped: waiting for a fresh scan')
            return

        sectors = sector_distances(self.scan)
        if sectors is None:
            self.publish(0.0, 0.0, 'Stopped: unusable scan')
            return

        front = sectors[0]
        if front <= self.stop_distance:
            self.publish(0.0, 0.0, 'Stopped: front obstacle too close')
            return

        wall = right_wall(self.scan)
        if wall is None or wall[0] < 0.18:
            self.publish(0.0, 0.0, 'Stopped: right wall lost or too close')
            return
        distance, heading = wall

        if self.turning and front >= self.corner_distance + 0.15 and abs(heading) <= radians(12):
            self.turning = False

        if not self.turning and front <= self.corner_distance:
            opening = angular_ranges(self.scan, LEFT_OPENING, radians(5))
            if len(opening) < 3 or min(min(opening), self.scan.range_max) < LEFT_CLEARANCE:
                self.publish(0.0, 0.0, 'Stopped: front and left blocked')
                return
            self.turning = True

        if self.turning:
            self.publish(self.turn_speed, CORNER_CURVATURE, 'Turning left')
            return

        predicted_distance = distance - self.lookahead * sin(heading)
        error = self.target_distance - predicted_distance
        curvature = max(-MAX_FOLLOW_CURVATURE, min(MAX_FOLLOW_CURVATURE, self.distance_gain * error))
        self.publish(self.follow_speed, curvature, 'Following right wall')


def main():
    # Keep ROS active long enough to send a final zero command on Ctrl+C.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = None
    try:
        node = WallFollowing()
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
