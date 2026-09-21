#!/bin/bash

# ============================================================
# Connect Gazebo topics to ROS 2
# ============================================================

# ============================================================
# Load the project environment
# ============================================================
source "$(dirname "$0")/env.sh"

# ============================================================
# Choose the world to bridge
# ============================================================
# Use the first argument when supplied; otherwise select the test world.
WORLD=${1:-test}

echo "Starting Gazebo ROS bridge"

# ============================================================
# Bridge simulator time, camera images, and camera information
# ============================================================
# Each bridge argument pairs a ROS message type with its Gazebo type.
# The world-specific image and calibration paths must match the camera.
ros2 run ros_gz_bridge parameter_bridge \
/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock \
/world/$WORLD/model/x500_mono_cam_down_0/link/camera_link/sensor/camera/image@sensor_msgs/msg/Image@gz.msgs.Image \
/world/$WORLD/model/x500_mono_cam_down_0/link/camera_link/sensor/camera/camera_info@sensor_msgs/msg/CameraInfo@gz.msgs.CameraInfo
