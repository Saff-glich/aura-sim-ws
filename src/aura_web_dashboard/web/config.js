window.NXGV_CONFIG = {
  ROSBRIDGE_PORT: 9090,
  WEB_VIDEO_PORT: 8080,
  CAMERA_TOPIC: '/camera_sensor/image_raw',
  SCAN_TOPIC: '/scan',
  IMU_TOPIC: '/imu',
  ODOM_TOPIC: '/odom',
  CMD_VEL_TOPIC: '/cmd_vel',
  DETECTIONS_TOPIC: '/perception/detections',
  YOLO_IMAGE_TOPIC: '/perception/yolo_debug_image/compressed',
  MAX_LINEAR_SPEED: 0.24,
  MAX_ANGULAR_RATE: 0.55,
  PUBLISH_RATE_HZ: 20
};
