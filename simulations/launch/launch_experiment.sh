#!/bin/bash
#----------------------------------------------
# Emergency Landing Simulation Launcher
#----------------------------------------------

source "$(dirname "$0")/env.sh"

WORLD=${1:-test}
SCRIPT_DIR="$(dirname "$0")"

echo "========================================="
echo " Emergency Landing Simulation Launcher"
echo "========================================="
echo "World : $WORLD"
echo ""

#===============================================================================================
# Launch Gazebo
#===============================================================================================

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
# Launch PX4
#===============================================================================================

echo "Launching PX4..."

gnome-terminal --tab --title="PX4" \
-- bash -c "$SCRIPT_DIR/launch_px4.sh $WORLD; exec bash"

until pgrep -f "/build/px4_sitl_default/bin/px4" >/dev/null 2>&1; do
echo "Waiting for PX4 to start..."
sleep 1
done

echo "PX4 process is running."

# Give PX4 time to connect to Gazebo and start streaming MAVLink
sleep 3

echo "PX4 is ready."

#===============================================================================================
# Launch MAVROS
#===============================================================================================

echo "Launching MAVROS..."

gnome-terminal --tab --title="MAVROS" \
-- bash -c "$SCRIPT_DIR/launch_mavros.sh; exec bash"

# Wait for MAVROS to actually report a live FCU connection, not just for
# the topic to exist (the topic is created on node startup, before any
# heartbeat has arrived).
until ros2 topic echo --once /mavros/state 2>/dev/null | grep -q "connected: true"; do
echo "Waiting for MAVROS to connect to PX4..."
sleep 1
done

echo "MAVROS is ready."

#===============================================================================================
# Launch Gazebo ROS Bridge
#===============================================================================================

echo "Launching Gazebo ROS bridge..."

gnome-terminal --tab --title="Gazebo ROS Bridge" \
-- bash -c "$SCRIPT_DIR/launch_bridge.sh $WORLD; exec bash"

echo "Gazebo ROS bridge is ready."

#===============================================================================================
# Launch Foxglove Bridge
#===============================================================================================

echo "Launching Foxglove Bridge..."

gnome-terminal --tab --title="Foxglove Bridge" \
-- bash -c "$SCRIPT_DIR/launch_foxglove.sh; exec bash"

echo "Foxglove Bridge is ready."

#===============================================================================================
# Launch QGroundControl
#===============================================================================================

echo "Launching QGroundControl..."

gnome-terminal --tab --title="QGroundControl" \
-- bash -c "$SCRIPT_DIR/launch_qgc.sh; exec bash"

echo "QGroundControl is ready."

#===============================================================================================

echo ""
echo "========================================="
echo " Simulation has started."
echo "========================================="