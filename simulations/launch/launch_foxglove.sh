#!/bin/bash

# ============================================================
# Start Foxglove for manual monitoring
# ============================================================

# ============================================================
# Load the ROS 2 environment
# ============================================================
source /opt/ros/jazzy/setup.bash

echo "Starting Foxglove Bridge"

# ============================================================
# Start the optional Foxglove bridge
# ============================================================
# Expose the running ROS graph to a monitoring client; this script
# starts the bridge without creating another camera-processing node.
ros2 launch foxglove_bridge foxglove_bridge_launch.xml
