#!/bin/bash

echo "Stopping all simulation processes..."

pkill -f px4
pkill -f "gz sim"
pkill -f QGroundControl
pkill -f ros_gz_bridge
pkill -f MicroXRCEAgent
pkill -f foxglove_bridge

sleep 2

echo "Restarting Ros2 Daemon..."
ros2 daemon stop
ros2 daemon start

echo ""
echo "All simulation processes stopped."
