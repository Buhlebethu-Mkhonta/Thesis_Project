#!/bin/bash
#===============================================================================
# Simulation Pipeline Validation
#===============================================================================
#
# Validates the integrity of the:
#
#   PX4 SITL
#       |
#       v
#   MAVROS
#       |
#       v
#   ROS 2
#
# and:
#
#   Gazebo Sim
#       |
#       v
#   ROS-Gazebo Bridge
#       |
#       v
#   Camera
#       |
#       v
#   ROS 2
#
# This script intentionally does NOT measure:
#   - Camera FPS
#   - MAVROS topic rate
#   - rosbag recording performance
#   - Message loss
#   - Camera/MAVROS temporal latency
#
# Those are experiment/performance measurements and should be handled
# separately from basic pipeline validation.
#
# Usage:
#
#   ./validate.sh [world]
#
# Example:
#
#   ./validate.sh mixed_rural
#
#===============================================================================

set -o pipefail

#===============================================================================
# ENVIRONMENT
#===============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -f "$SCRIPT_DIR/env.sh" ]; then
    source "$SCRIPT_DIR/env.sh"
else
    echo "[WARN] env.sh not found at $SCRIPT_DIR/env.sh"
fi

WORLD="${1:-test}"

#===============================================================================
# TOPICS
#===============================================================================

CAMERA_TOPIC="/world/$WORLD/model/x500_mono_cam_down_0/link/camera_link/sensor/camera/image"

POSE_TOPIC="/mavros/local_position/pose"

VELOCITY_TOPIC="/mavros/local_position/velocity_local"

MAVROS_STATE_TOPIC="/mavros/state"

CLOCK_TOPIC="/clock"

#===============================================================================
# VALIDATION STATUS
#===============================================================================

PASS=1
WARNINGS=0

#===============================================================================
# HELPER FUNCTIONS
#===============================================================================

pass_msg()
{
    echo "  [OK]   $1"
}

fail_msg()
{
    echo "  [FAIL] $1"
    PASS=0
}

warn_msg()
{
    echo "  [WARN] $1"
    WARNINGS=$((WARNINGS + 1))
}

info_msg()
{
    echo "  [INFO] $1"
}

#===============================================================================
# HEADER
#===============================================================================

echo "=============================================="
echo " Simulation Pipeline Validation"
echo " World: $WORLD"
echo "=============================================="
echo ""

#===============================================================================
# 1. PROCESS CHECK
#===============================================================================

echo "--- 1. Checking required processes ---"

#-------------------------------------------------------------------------------
# PX4
#-------------------------------------------------------------------------------

if pgrep -f "bin/px4" >/dev/null 2>&1; then
    pass_msg "PX4 SITL is running"
else
    fail_msg "PX4 SITL is NOT running"
fi

#-------------------------------------------------------------------------------
# Gazebo
#-------------------------------------------------------------------------------

if pgrep -f "gz sim" >/dev/null 2>&1; then
    pass_msg "Gazebo Sim is running"
else
    fail_msg "Gazebo Sim is NOT running"
fi

#-------------------------------------------------------------------------------
# MAVROS
#-------------------------------------------------------------------------------

if pgrep -f "mavros_node" >/dev/null 2>&1; then
    pass_msg "MAVROS node is running"
else
    fail_msg "MAVROS node is NOT running"
fi

#-------------------------------------------------------------------------------
# ROS-Gazebo bridge
#-------------------------------------------------------------------------------

if pgrep -f "ros_gz_bridge" >/dev/null 2>&1; then
    pass_msg "ROS-Gazebo bridge is running"
else
    fail_msg "ROS-Gazebo bridge is NOT running"
fi

echo ""

#===============================================================================
# 2. GAZEBO REAL-TIME FACTOR
#===============================================================================

echo "--- 2. Checking Gazebo real-time factor ---"

RTF_AVG=$(
    timeout 7 gz topic -e -t /stats 2>/dev/null \
    | grep "real_time_factor" \
    | awk -F': ' '
        {
            value=$2
            gsub(/[^0-9.]/, "", value)

            if (value != "") {
                sum += value
                count++
            }
        }

        END {
            if (count > 0)
                printf "%.3f", sum/count
            else
                print "0"
        }
    '
)

if [ -z "$RTF_AVG" ] || [ "$RTF_AVG" = "0" ]; then

    fail_msg "Could not read Gazebo /stats"

else

    echo "  Average RTF: $RTF_AVG"

    if awk -v r="$RTF_AVG" 'BEGIN { exit !(r < 0.70) }'; then

        warn_msg "Simulation is running below real time"

    else

        pass_msg "Gazebo real-time factor is acceptable"

    fi

fi

echo ""

#===============================================================================
# 3. CAMERA PIPELINE
#===============================================================================

echo "--- 3. Checking camera pipeline ---"

#-------------------------------------------------------------------------------
# Camera topic existence
#-------------------------------------------------------------------------------

if ros2 topic info "$CAMERA_TOPIC" >/dev/null 2>&1; then

    pass_msg "Camera topic exists"

else

    fail_msg "Camera topic does not exist"

    echo "         $CAMERA_TOPIC"

fi

#-------------------------------------------------------------------------------
# Camera publisher
#-------------------------------------------------------------------------------

CAMERA_INFO=$(ros2 topic info "$CAMERA_TOPIC" 2>/dev/null)

CAMERA_PUBLISHERS=$(echo "$CAMERA_INFO" \
    | grep "Publisher count:" \
    | awk '{print $3}')

if [ "${CAMERA_PUBLISHERS:-0}" -gt 0 ]; then

    pass_msg "Camera has an active publisher ($CAMERA_PUBLISHERS)"

else

    fail_msg "Camera topic has no active publisher"

fi

#-------------------------------------------------------------------------------
# Camera message reception
#-------------------------------------------------------------------------------

if timeout 5 ros2 topic echo --once "$CAMERA_TOPIC" >/dev/null 2>&1; then

    pass_msg "Camera messages are being received"

else

    fail_msg "No camera messages received"

fi

echo ""

#===============================================================================
# 4. MAVROS CONNECTION
#===============================================================================

echo "--- 4. Checking MAVROS connection to PX4 ---"

#-------------------------------------------------------------------------------
# MAVROS state topic
#-------------------------------------------------------------------------------

if ros2 topic info "$MAVROS_STATE_TOPIC" >/dev/null 2>&1; then

    pass_msg "/mavros/state topic exists"

else

    fail_msg "/mavros/state topic does not exist"

fi

#-------------------------------------------------------------------------------
# MAVROS connection state
#-------------------------------------------------------------------------------

MAVROS_STATE=$(
    timeout 5 ros2 topic echo --once "$MAVROS_STATE_TOPIC" 2>/dev/null
)

if echo "$MAVROS_STATE" | grep -q "connected: true"; then

    pass_msg "MAVROS is connected to PX4"

else

    fail_msg "MAVROS is not connected to PX4"

fi

#-------------------------------------------------------------------------------
# MAVROS state information
#-------------------------------------------------------------------------------

MAVROS_MODE=$(echo "$MAVROS_STATE" \
    | grep "^mode:" \
    | head -1 \
    | sed 's/^[[:space:]]*//')

MAVROS_ARMED=$(echo "$MAVROS_STATE" \
    | grep "^armed:" \
    | head -1 \
    | sed 's/^[[:space:]]*//')

if [ -n "$MAVROS_MODE" ]; then
    info_msg "$MAVROS_MODE"
fi

if [ -n "$MAVROS_ARMED" ]; then
    info_msg "$MAVROS_ARMED"
fi

echo ""

#===============================================================================
# 5. MAVROS LOCAL POSITION
#===============================================================================

echo "--- 5. Checking MAVROS local-position telemetry ---"

#-------------------------------------------------------------------------------
# Pose topic existence
#-------------------------------------------------------------------------------

if ros2 topic info "$POSE_TOPIC" >/dev/null 2>&1; then

    pass_msg "Pose topic exists"

else

    fail_msg "Pose topic does not exist"

fi

#-------------------------------------------------------------------------------
# Pose publisher
#-------------------------------------------------------------------------------

POSE_INFO=$(ros2 topic info "$POSE_TOPIC" 2>/dev/null)

POSE_PUBLISHERS=$(echo "$POSE_INFO" \
    | grep "Publisher count:" \
    | awk '{print $3}')

if [ "${POSE_PUBLISHERS:-0}" -gt 0 ]; then

    pass_msg "Pose topic has an active publisher ($POSE_PUBLISHERS)"

else

    fail_msg "Pose topic has no active publisher"

fi

#-------------------------------------------------------------------------------
# Pose message reception
#-------------------------------------------------------------------------------

POSE_MESSAGE=$(
    timeout 5 ros2 topic echo --once "$POSE_TOPIC" 2>/dev/null
)

if [ -n "$POSE_MESSAGE" ]; then

    pass_msg "MAVROS pose messages are being received"

else

    fail_msg "No MAVROS pose messages received"

fi

echo ""

#===============================================================================
# 6. MAVROS VELOCITY
#===============================================================================

echo "--- 6. Checking MAVROS velocity telemetry ---"

#-------------------------------------------------------------------------------
# Velocity topic existence
#-------------------------------------------------------------------------------

if ros2 topic info "$VELOCITY_TOPIC" >/dev/null 2>&1; then

    pass_msg "Velocity topic exists"

else

    fail_msg "Velocity topic does not exist"

fi

#-------------------------------------------------------------------------------
# Velocity publisher
#-------------------------------------------------------------------------------

VELOCITY_INFO=$(ros2 topic info "$VELOCITY_TOPIC" 2>/dev/null)

VELOCITY_PUBLISHERS=$(echo "$VELOCITY_INFO" \
    | grep "Publisher count:" \
    | awk '{print $3}')

if [ "${VELOCITY_PUBLISHERS:-0}" -gt 0 ]; then

    pass_msg "Velocity topic has an active publisher"

else

    fail_msg "Velocity topic has no active publisher"

fi

#-------------------------------------------------------------------------------
# Velocity message reception
#-------------------------------------------------------------------------------

if timeout 5 ros2 topic echo --once "$VELOCITY_TOPIC" >/dev/null 2>&1; then

    pass_msg "MAVROS velocity messages are being received"

else

    fail_msg "No MAVROS velocity messages received"

fi

echo ""

#===============================================================================
# 7. SIMULATION CLOCK
#===============================================================================

echo "--- 7. Checking simulation clock ---"

CLOCK_MESSAGE=$(
    timeout 5 ros2 topic echo --once "$CLOCK_TOPIC" 2>/dev/null
)

if [ -n "$CLOCK_MESSAGE" ]; then

    pass_msg "Simulation /clock is publishing"

    CLOCK_SEC=$(echo "$CLOCK_MESSAGE" \
        | grep "sec:" \
        | head -1 \
        | awk '{print $2}')

    if [ -n "$CLOCK_SEC" ]; then
        info_msg "Current simulation time: ${CLOCK_SEC} s"
    fi

else

    fail_msg "No /clock message received"

fi

echo ""

#===============================================================================
# 8. SIMULATION TIME CONFIGURATION
#===============================================================================

echo "--- 8. Checking MAVROS simulation-time configuration ---"

USE_SIM_TIME=$(
    ros2 param get /mavros use_sim_time 2>/dev/null \
    | grep -oP 'is:\s*\K\w+'
)

if [ "$USE_SIM_TIME" = "True" ]; then

    pass_msg "MAVROS use_sim_time = True"

else

    fail_msg "MAVROS use_sim_time is not True"

    info_msg "Reported value: '$USE_SIM_TIME'"

fi

echo ""

#===============================================================================
# 9. TIMESTAMP DOMAIN CHECK
#===============================================================================

echo "--- 9. Checking camera/MAVROS timestamp domain ---"

#-------------------------------------------------------------------------------
# Get one pose message
#-------------------------------------------------------------------------------

POSE_TIMESTAMP_DATA=$(
    timeout 5 ros2 topic echo --once "$POSE_TOPIC" 2>/dev/null
)

#-------------------------------------------------------------------------------
# Get one camera message
#-------------------------------------------------------------------------------

CAMERA_TIMESTAMP_DATA=$(
    timeout 5 ros2 topic echo --once "$CAMERA_TOPIC" 2>/dev/null
)

#-------------------------------------------------------------------------------
# Extract pose timestamp
#-------------------------------------------------------------------------------

POSE_SEC=$(
    echo "$POSE_TIMESTAMP_DATA" \
    | grep -A2 "stamp:" \
    | grep "sec:" \
    | head -1 \
    | awk '{print $2}'
)

POSE_NSEC=$(
    echo "$POSE_TIMESTAMP_DATA" \
    | grep -A3 "stamp:" \
    | grep "nanosec:" \
    | head -1 \
    | awk '{print $2}'
)

#-------------------------------------------------------------------------------
# Extract camera timestamp
#-------------------------------------------------------------------------------

CAMERA_SEC=$(
    echo "$CAMERA_TIMESTAMP_DATA" \
    | grep -A2 "stamp:" \
    | grep "sec:" \
    | head -1 \
    | awk '{print $2}'
)

CAMERA_NSEC=$(
    echo "$CAMERA_TIMESTAMP_DATA" \
    | grep -A3 "stamp:" \
    | grep "nanosec:" \
    | head -1 \
    | awk '{print $2}'
)

#-------------------------------------------------------------------------------
# Validate timestamp domain
#-------------------------------------------------------------------------------

if [ -n "$POSE_SEC" ] && [ -n "$CAMERA_SEC" ]; then

    echo "  MAVROS pose:"
    echo "    sec:     $POSE_SEC"
    echo "    nanosec: ${POSE_NSEC:-0}"

    echo "  Camera:"
    echo "    sec:     $CAMERA_SEC"
    echo "    nanosec: ${CAMERA_NSEC:-0}"

    #------------------------------------------------------------------------
    # Wall-clock Unix time is currently in the billions of seconds.
    #
    # PX4/Gazebo simulation time is expected to be much smaller.
    #------------------------------------------------------------------------

    if [ "$POSE_SEC" -gt 100000 ] || [ "$CAMERA_SEC" -gt 100000 ]; then

        fail_msg "One or more timestamps appear to use wall-clock time"

    else

        pass_msg "Both streams use simulation-time scale"

    fi

else

    fail_msg "Could not obtain timestamps from both streams"

fi

echo ""

#===============================================================================
# SUMMARY
#===============================================================================

echo "=============================================="

if [ "$PASS" -eq 1 ]; then

    echo " VALIDATION PASSED"

    if [ "$WARNINGS" -gt 0 ]; then
        echo " Warnings: $WARNINGS"
    fi

else

    echo " VALIDATION FAILED"

    echo " Review the [FAIL] lines above."

    if [ "$WARNINGS" -gt 0 ]; then
        echo " Warnings: $WARNINGS"
    fi

fi

echo "=============================================="

if [ "$PASS" -eq 1 ]; then
    exit 0
else
    exit 1
fi