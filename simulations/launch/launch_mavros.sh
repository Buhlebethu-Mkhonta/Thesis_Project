#!/bin/bash

#----------------------------------------------
# MAVROS Launcher
#----------------------------------------------

source "$(dirname "$0")/env.sh"
source /opt/ros/jazzy/setup.bash

echo "========================================="
echo " Starting MAVROS"
echo "========================================="
echo ""

ros2 run mavros mavros_node --ros-args \
  -p fcu_url:=udp://:14540@127.0.0.1:14557 \
  -p use_sim_time:=true \
  -p plugin_allowlist:="['sys_status','local_position','global_position','imu','altitude','vfr_hud','command','param']"