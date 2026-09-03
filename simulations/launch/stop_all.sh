#!/bin/bash

#----------------------------------------------
# Stop all thesis simulation processes
#----------------------------------------------

echo "========================================="
echo " Stopping Thesis Simulation Stack"
echo "========================================="
echo ""

#===============================================================================================
# Stop experiment Python nodes
#===============================================================================================

echo "Stopping emergency landing controller..."

pkill -f "simulations.flight.emergency_landing" 2>/dev/null || true

echo "Stopping YOLO detector..."

pkill -f "simulations.flight.yolo_detector" 2>/dev/null || true

#===============================================================================================
# Stop Foxglove
#===============================================================================================

echo "Stopping Foxglove bridge..."

pkill -f "foxglove_bridge" 2>/dev/null || true

#===============================================================================================
# Stop QGroundControl
#===============================================================================================

echo "Stopping QGroundControl..."

pkill -f "QGroundControl" 2>/dev/null || true

#===============================================================================================
# Stop MAVROS
#===============================================================================================

echo "Stopping MAVROS..."

pkill -f "mavros_node" 2>/dev/null || true
pkill -f "mavros" 2>/dev/null || true

#===============================================================================================
# Stop Gazebo ROS bridge
#===============================================================================================

echo "Stopping Gazebo ROS bridge..."

pkill -f "ros_gz_bridge" 2>/dev/null || true
pkill -f "parameter_bridge" 2>/dev/null || true

#===============================================================================================
# Stop PX4
#===============================================================================================

echo "Stopping PX4 SITL..."

pkill -f "/build/px4_sitl_default/bin/px4" 2>/dev/null || true
pkill -f "px4_sitl_default" 2>/dev/null || true

#===============================================================================================
# Stop Gazebo
#===============================================================================================

echo "Stopping Gazebo..."

pkill -f "gz sim" 2>/dev/null || true
pkill -f "gz-sim" 2>/dev/null || true

#===============================================================================================
# Allow processes time to exit
#===============================================================================================

echo ""
echo "Waiting for processes to terminate..."

sleep 2

#===============================================================================================
# Close launcher terminal windows/tabs
#===============================================================================================

echo ""
echo "Closing simulation terminal windows..."

if command -v wmctrl >/dev/null 2>&1; then

    TERMINAL_TITLES=(
        "Gazebo"
        "PX4"
        "MAVROS"
        "Gazebo ROS Bridge"
        "QGroundControl"
        "Foxglove Bridge"
        "YOLO Detector"
        "Emergency Landing"
    )

    for TITLE in "${TERMINAL_TITLES[@]}"; do

        wmctrl -l 2>/dev/null \
        | grep -F "$TITLE" \
        | awk '{print $1}' \
        | while read -r WINDOW_ID; do

            if [ -n "$WINDOW_ID" ]; then

                echo "Closing terminal: $TITLE"

                wmctrl -ic "$WINDOW_ID" \
                2>/dev/null \
                || true

            fi

        done

    done

else

    echo "Warning: wmctrl is not installed."
    echo "Simulation processes were stopped,"
    echo "but terminal windows could not be closed."
    echo ""
    echo "Install it with:"
    echo "sudo apt install wmctrl"

fi

#===============================================================================================
# Check for remaining processes
#===============================================================================================

echo ""
echo "Checking for remaining thesis processes..."

REMAINING_PROCESSES=$(
    pgrep -af \
    "simulations.flight.yolo_detector|simulations.flight.emergency_landing|px4_sitl_default|mavros|ros_gz_bridge|parameter_bridge|foxglove_bridge|QGroundControl|gz sim" \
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

#===============================================================================================
# Restart ROS 2 daemon
#===============================================================================================

echo ""
echo "Restarting ROS 2 daemon..."

ros2 daemon stop \
    >/dev/null 2>&1 \
    || true

sleep 1

ros2 daemon start \
    >/dev/null 2>&1 \
    || true

echo "ROS 2 daemon restarted."

#===============================================================================================
# Final status
#===============================================================================================

echo ""
echo "========================================="
echo " Thesis Simsfulation Stack Stopped"
echo "========================================="
echo ""
echo "Emergency Landing  : Stopped"
echo "YOLO Detector      : Stopped"
echo "Foxglove Bridge    : Stopped"
echo "QGroundControl     : Stopped"
echo "MAVROS             : Stopped"
echo "Gazebo ROS Bridge  : Stopped"
echo "PX4 SITL           : Stopped"
echo "Gazebo             : Stopped"
echo "ROS 2 daemon       : Restarted"
echo ""
echo "========================================="