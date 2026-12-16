#!/usr/bin/env python3

"""Drive AURA's simulated joints and report wheel odometry."""

from math import atan, cos, isfinite, sin, tan
from time import monotonic

import rclpy
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray
from tf2_ros import TransformBroadcaster


WHEELBASE = 0.13915
HALF_TRACK_WIDTH = 0.05
WHEEL_RADIUS = 0.03375
MAX_WHEEL_SPEED = 21.47
MAX_STEERING_ANGLE = 0.7
STATIONARY_STEERING_REFERENCE_SPEED = 0.2
MAX_CURVATURE = tan(MAX_STEERING_ANGLE) / (
    WHEELBASE + HALF_TRACK_WIDTH * tan(MAX_STEERING_ANGLE)
)
# Rear axle position in the X-forward base_footprint frame.
REAR_AXLE_X = -0.06133
REAR_AXLE_Y = 0.00125
COMMAND_TIMEOUT = 0.5


class AuraDrive(Node):
    def __init__(self):
        super().__init__('aura_drive')
        self.speed = 0.0
        self.yaw_rate = 0.0
        self.last_command = 0.0
        self.rear_x = REAR_AXLE_X
        self.rear_y = REAR_AXLE_Y
        self.heading = 0.0
        self.previous_sample = None

        self.steering = self.create_publisher(
            Float64MultiArray, '/front_steering_position_controller/commands', 10
        )
        self.drive = self.create_publisher(
            Float64MultiArray, '/rear_wheel_velocity_controller/commands', 10
        )
        self.odom = self.create_publisher(Odometry, '/odom', 10)
        self.tf = TransformBroadcaster(self)
        self.create_subscription(Twist, '/cmd_vel', self.receive_command, 10)
        self.create_subscription(JointState, '/joint_states', self.update_odometry, 10)
        self.create_timer(0.02, self.command_joints, clock=Clock(clock_type=ClockType.STEADY_TIME))

    def receive_command(self, msg):
        if isfinite(msg.linear.x) and isfinite(msg.angular.z):
            self.speed = msg.linear.x
            self.yaw_rate = msg.angular.z
            self.last_command = monotonic()

    def command_joints(self):
        if monotonic() - self.last_command > COMMAND_TIMEOUT:
            self.speed = self.yaw_rate = 0.0

        if self.speed == 0.0:
            # Teleop's j/l send a yaw command with zero forward speed.
            # Match the steering response at the workshop's default driving speed.
            curvature = self.yaw_rate / STATIONARY_STEERING_REFERENCE_SPEED
        else:
            curvature = self.yaw_rate / self.speed if abs(self.speed) > 0.001 else 0.0
        curvature = max(-MAX_CURVATURE, min(MAX_CURVATURE, curvature))
        left = atan(WHEELBASE * curvature / (1 - HALF_TRACK_WIDTH * curvature))
        right = atan(WHEELBASE * curvature / (1 + HALF_TRACK_WIDTH * curvature))
        wheel_speed = max(-MAX_WHEEL_SPEED, min(MAX_WHEEL_SPEED, self.speed / WHEEL_RADIUS))

        # The CAD joint axes are reversed and the controller lists right before left.
        self.steering.publish(Float64MultiArray(data=[-right, -left]))
        self.drive.publish(Float64MultiArray(data=[-wheel_speed]))

    def update_odometry(self, msg):
        try:
            wheel_position = msg.position[msg.name.index('rear_drive_joint')]
            left = -msg.position[msg.name.index('left_steering_joint')]
            right = -msg.position[msg.name.index('right_steering_joint')]
        except (ValueError, IndexError):
            return

        stamp = Time.from_msg(msg.header.stamp)
        previous = self.previous_sample
        if previous is None:
            self.previous_sample = stamp, wheel_position
            return
        dt = (stamp - previous[0]).nanoseconds / 1e9
        if dt == 0.0:
            return
        self.previous_sample = stamp, wheel_position
        if dt < 0.0:
            self.rear_x = REAR_AXLE_X
            self.rear_y = REAR_AXLE_Y
            self.heading = 0.0
        if dt < 0.0 or dt > 1.0:
            return

        distance = -(wheel_position - previous[1]) * WHEEL_RADIUS
        left_tan, right_tan = tan(left), tan(right)
        curvature = 0.5 * (
            left_tan / (WHEELBASE + HALF_TRACK_WIDTH * left_tan)
            + right_tan / (WHEELBASE - HALF_TRACK_WIDTH * right_tan)
        )
        turn = distance * curvature
        self.rear_x += distance * cos(self.heading + turn / 2)
        self.rear_y += distance * sin(self.heading + turn / 2)
        self.heading += turn
        self.publish_odometry(msg.header.stamp, distance / dt, turn / dt)

    def publish_odometry(self, stamp, speed, yaw_rate):
        x = self.rear_x - cos(self.heading) * REAR_AXLE_X + sin(self.heading) * REAR_AXLE_Y
        y = self.rear_y - sin(self.heading) * REAR_AXLE_X - cos(self.heading) * REAR_AXLE_Y

        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_footprint'
        odom.pose.pose.position.x = x
        odom.pose.pose.position.y = y
        odom.pose.pose.orientation.z = sin(self.heading / 2)
        odom.pose.pose.orientation.w = cos(self.heading / 2)
        odom.twist.twist.linear.x = speed + yaw_rate * REAR_AXLE_Y
        odom.twist.twist.linear.y = -yaw_rate * REAR_AXLE_X
        odom.twist.twist.angular.z = yaw_rate
        self.odom.publish(odom)

        transform = TransformStamped(header=odom.header, child_frame_id=odom.child_frame_id)
        transform.transform.translation.x = x
        transform.transform.translation.y = y
        transform.transform.rotation = odom.pose.pose.orientation
        self.tf.sendTransform(transform)


def main():
    rclpy.init()
    node = AuraDrive()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    except RuntimeError:
        if node.context.ok():
            raise
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
