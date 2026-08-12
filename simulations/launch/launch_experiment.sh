#!/bin/bash
#----------------------------------------------
#Emergency landing Simulation Launcher
#----------------------------------------------
source "$(dirname "$0")/env.sh"
WORLD=${1:-test}
SCRIPT_DIR="$(dirname "$0")"

echo "========================================="
echo " Emergency Landing Simulation Launcher"
echo "========================================="
echo "World : $WORLD"
echo ""

echo "Launching Gazebo..."
gnome-terminal --tab --title="Gazebo" \
    -- bash -c "$SCRIPT_DIR/launch_gazebo.sh $WORLD; exec bash"

if gz world -l >/dev/null 2>&1; then
    until gz world -l 2>/dev/null | grep -q "^$WORLD$"; do
        echo "Waiting for Gazebo world '$WORLD' to appear..."
        sleep 1
    done
else
    until gz topic -l >/dev/null 2>&1; do
        echo "Waiting for Gazebo to start..."
        sleep 1
    done
fi
echo "Gazebo is ready."
#===============================================================================================

echo "Launching PX4..."
gnome-terminal --tab --title="PX4" \
    -- bash -c "$SCRIPT_DIR/launch_px4.sh $WORLD; exec bash"

until pgrep -f px4 >/dev/null 2>&1; do
    echo "Waiting for PX4 to start..."
    sleep 1
done
echo "PX4 is ready."
#===============================================================================================

echo "Launching Gazebo ROS bridge..."
gnome-terminal --tab --title="Gazebo ROS Bridge" \
    -- bash -c "$SCRIPT_DIR/launch_bridge.sh $WORLD; exec bash"
echo "Gazebo ROS bridge is ready."
#===============================================================================================

echo "Launching Foxglove Bridge..."
gnome-terminal --tab --title="Foxglove Bridge" \
    -- bash -c "$SCRIPT_DIR/launch_foxglove.sh; exec bash"
echo "Foxglove Bridge is ready."
#===============================================================================================

echo "Launching QGroundControl..."
gnome-terminal --tab --title="QGroundControl" \
    -- bash -c "$SCRIPT_DIR/launch_qgc.sh; exec bash"
echo "QGroundControl is ready."
#===============================================================================================

echo "Simulation has started."