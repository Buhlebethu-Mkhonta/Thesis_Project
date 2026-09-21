#!/bin/bash

# ============================================================
# Stop all thesis simulation processes
# ============================================================

echo "========================================="
echo " Stopping Thesis Simulation Stack"
echo "========================================="
echo ""

# ============================================================
# Stop experiment Python nodes
# ============================================================

echo "Stopping emergency landing controller..."

pkill -f "simulations.flight.emergency_landing" 2>/dev/null || true

echo "Stopping YOLO detector..."

pkill -f "simulations.flight.yolo_detector" 2>/dev/null || true

echo "Stopping Gazebo pose logger..."

pkill -f "simulations.flight.gazebo_pose_logger" 2>/dev/null || true

# ============================================================
# Stop Foxglove if manually running
# ============================================================

echo "Stopping Foxglove bridge..."

pkill -f "foxglove_bridge" 2>/dev/null || true

# ============================================================
# Stop QGroundControl
# ============================================================

echo "Stopping QGroundControl..."

pkill -f "QGroundControl" 2>/dev/null || true

# ============================================================
# Stop MAVROS
# ============================================================

echo "Stopping MAVROS..."

pkill -f "mavros_node" 2>/dev/null || true

pkill -f "mavros" 2>/dev/null || true

# ============================================================
# Stop Gazebo ROS bridge
# ============================================================

echo "Stopping Gazebo ROS bridge..."

pkill -f "ros_gz_bridge" 2>/dev/null || true

pkill -f "parameter_bridge" 2>/dev/null || true

# ============================================================
# Stop PX4
# ============================================================

echo "Stopping PX4 SITL..."

pkill -f "/build/px4_sitl_default/bin/px4" 2>/dev/null || true

pkill -f "px4_sitl_default" 2>/dev/null || true

# ============================================================
# Stop Gazebo
# ============================================================

echo "Stopping Gazebo..."

pkill -f "gz sim" 2>/dev/null || true

pkill -f "gz-sim" 2>/dev/null || true

# ============================================================
# Stop launcher itself
#
# This prevents launch_experiment.sh from
# continuing to wait for components after
# stop_all.sh has intentionally killed them.
# ============================================================

echo "Stopping experiment launcher..."

pkill -f "simulations/launch/launch_experiment.sh" 2>/dev/null || true

# ============================================================
# Allow processes and terminal tabs to exit
# ============================================================

echo ""
echo "Waiting for processes to terminate..."

sleep 2

# ============================================================
# Check for remaining processes
# ============================================================

echo ""
echo "Checking for remaining thesis processes..."

REMAINING_PROCESSES=$(
    pgrep -af \
    "simulations.flight.yolo_detector|simulations.flight.emergency_landing|simulations.flight.gazebo_pose_logger|px4_sitl_default|mavros|ros_gz_bridge|parameter_bridge|foxglove_bridge|QGroundControl|gz sim|simulations/launch/launch_experiment.sh" \
    2>/dev/null \
    || true
)

if [ -n "$REMAINING_PROCESSES" ]; then
    echo ""
    echo "Warning: some related processes are still running:"
    echo ""
    echo "$REMAINING_PROCESSES"

else
    echo "No thesis simulation processes detected."
fi

# ============================================================
# Restart ROS 2 daemon
# ============================================================

echo ""
echo "Restarting ROS 2 daemon..."

ros2 daemon stop >/dev/null 2>&1 || true

sleep 1

ros2 daemon start >/dev/null 2>&1 || true

echo "ROS 2 daemon restarted."

# ============================================================
# Final status
# ============================================================

echo ""
echo "========================================="
echo " Thesis Simulation Stack Stopped"
echo "========================================="
echo ""

echo "Emergency Landing  : Stopped"
echo "YOLO Detector      : Stopped"
echo "Gazebo Pose Logger : Stopped"
echo "Foxglove Bridge    : Stopped"
echo "QGroundControl     : Stopped"
echo "MAVROS             : Stopped"
echo "Gazebo ROS Bridge  : Stopped"
echo "PX4 SITL           : Stopped"
echo "Gazebo             : Stopped"
echo "ROS 2 daemon       : Restarted"

echo ""
echo "========================================="
