#!/bin/bash

# ============================================================
# MAVROS Launcher
# ============================================================

# ============================================================
# Load the project and ROS 2 environments
# ============================================================
source "$(dirname "$0")/env.sh"
source /opt/ros/jazzy/setup.bash

echo "========================================="
echo " Starting MAVROS"
echo "========================================="
echo ""

# ============================================================
# Connect MAVROS to PX4 with the required plugins
# ============================================================
# The UDP URL configures the simulated flight-controller link. Use
# simulation time and enable the listed telemetry, command, and parameter plugins.
ros2 run mavros mavros_node --ros-args \
  -p fcu_url:=udp://:14540@127.0.0.1:14557 \
  -p use_sim_time:=true \
  -p plugin_allowlist:="['sys_status','local_position','global_position','imu','altitude','vfr_hud','command','param']"
