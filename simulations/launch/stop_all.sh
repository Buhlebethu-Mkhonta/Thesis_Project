#!/bin/bash

echo "========================================="
echo " Stopping all simulation processes"
echo "========================================="

echo "Stopping PX4..."
pkill -f "/build/px4_sitl_default/bin/px4"

echo "Stopping Gazebo..."
pkill -f "gz sim"

echo "Stopping QGroundControl..."
pkill -f QGroundControl

echo "Stopping Gazebo ROS bridge..."
pkill -f ros_gz_bridge

echo "Stopping MAVROS..."
pkill -f mavros_node

echo "Stopping Foxglove bridge..."
pkill -f foxglove_bridge

sleep 2

echo ""
echo "Restarting ROS 2 daemon..."

ros2 daemon stop
ros2 daemon start

echo ""
echo "========================================="
echo " All simulation processes stopped."
echo " ROS 2 daemon restarted."
echo "========================================="