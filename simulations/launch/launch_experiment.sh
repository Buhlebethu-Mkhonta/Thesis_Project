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

gnome-terminal --title="Gazebo" \
-- bash -c "$SCRIPT_DIR/launch_gazebo.sh $WORLD; exec bash"

until gz topic -l >/dev/null 2>&1; do
    echo "Waiting for Gazebo to start..."
    sleep 1
done


echo "Launching PX4..."

gnome-terminal --title="PX4" \
-- bash -c "$SCRIPT_DIR/launch_px4.sh $WORLD; exec bash"

until pgrep -f px4 >/dev/null 2>&1; do
    echo "Waiting for PX4 to start..."
    sleep 1
done


echo "Launching QGroundControl..."

gnome-terminal --title="QGroundControl" \
-- bash -c "$SCRIPT_DIR/launch_qgc.sh; exec bash"

echo ""
echo "Simulation has started."