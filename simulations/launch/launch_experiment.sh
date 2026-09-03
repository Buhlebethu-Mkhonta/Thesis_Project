#!/bin/bash

#----------------------------------------------
# Emergency Landing Simulation Launcher
#----------------------------------------------

source "$(dirname "$0")/env.sh"

WORLD="${1:-}"
RUN_ID="${2:-}"

SCRIPT_DIR="$(dirname "$0")"

#===============================================================================================
# Check arguments
#===============================================================================================

if [ -z "$WORLD" ] || [ -z "$RUN_ID" ]; then

    echo ""
    echo "Usage:"
    echo "./simulations/launch/launch_experiment.sh <world> <run_id>"
    echo ""
    echo "Example:"
    echo "./simulations/launch/launch_experiment.sh \\"
    echo "  nominal_low_clear_seed_1001 \\"
    echo "  run_0001"
    echo ""

    exit 1
fi

RUN_DIR="$THESIS_PROJECT/results/$RUN_ID"

echo "========================================="
echo " Emergency Landing Simulation Launcher"
echo "========================================="
echo "World   : $WORLD"
echo "Run ID  : $RUN_ID"
echo "Run dir : $RUN_DIR"
echo "========================================="
echo ""

#===============================================================================================
# Prepare run directory
#===============================================================================================

if [ -d "$RUN_DIR" ]; then

    echo "Error: run directory already exists:"
    echo "$RUN_DIR"
    echo ""
    echo "Refusing to overwrite experimental data."

    exit 1
fi

mkdir -p "$RUN_DIR/frames"
mkdir -p "$RUN_DIR/ground_truth"
mkdir -p "$RUN_DIR/predictions"
mkdir -p "$RUN_DIR/telemetry"
mkdir -p "$RUN_DIR/timing"
mkdir -p "$RUN_DIR/world"

echo "Run directory prepared."

#===============================================================================================
# Preserve exact generated world
#===============================================================================================

WORLD_FILE="$THESIS_PROJECT/simulations/worlds/$WORLD.sdf"

if [ ! -f "$WORLD_FILE" ]; then

    echo "Error: world file not found:"
    echo "$WORLD_FILE"

    exit 1
fi

cp "$WORLD_FILE" "$RUN_DIR/world/"

echo "World snapshot saved."
echo ""

#===============================================================================================
# Launch Gazebo
#===============================================================================================

echo "Launching Gazebo..."

gnome-terminal --tab --title="Gazebo" \
-- bash -c "$SCRIPT_DIR/launch_gazebo.sh '$WORLD'; exec bash"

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
echo ""

#===============================================================================================
# Launch PX4
#===============================================================================================

echo "Launching PX4..."

gnome-terminal --tab --title="PX4" \
-- bash -c "$SCRIPT_DIR/launch_px4.sh '$WORLD'; exec bash"

until pgrep -f "/build/px4_sitl_default/bin/px4" >/dev/null 2>&1; do

    echo "Waiting for PX4 to start..."

    sleep 1

done

echo "PX4 process is running."

# Give PX4 time to connect to Gazebo
# and begin MAVLink communication.
sleep 3

echo "PX4 is ready."
echo ""

#===============================================================================================
# Launch MAVROS
#===============================================================================================

echo "Launching MAVROS..."

gnome-terminal --tab --title="MAVROS" \
-- bash -c "$SCRIPT_DIR/launch_mavros.sh; exec bash"

until ros2 topic echo --once /mavros/state 2>/dev/null | grep -q "connected: true"; do

    echo "Waiting for MAVROS to connect to PX4..."

    sleep 1

done

echo "MAVROS is connected."
echo ""

#===============================================================================================
# Launch Gazebo ROS Bridge
#===============================================================================================

echo "Launching Gazebo ROS bridge..."

gnome-terminal --tab --title="Gazebo ROS Bridge" \
-- bash -c "$SCRIPT_DIR/launch_bridge.sh '$WORLD'; exec bash"

CAMERA_TOPIC="/world/$WORLD/model/x500_mono_cam_down_0/link/camera_link/sensor/camera/image"

until ros2 topic list 2>/dev/null | grep -q "^$CAMERA_TOPIC$"; do

    echo "Waiting for camera topic..."

    sleep 1

done

echo "Gazebo ROS bridge is ready."
echo "Camera topic available."
echo ""

#===============================================================================================
# Launch QGroundControl
#===============================================================================================

echo "Launching QGroundControl..."

gnome-terminal --tab --title="QGroundControl" \
-- bash -c "$SCRIPT_DIR/launch_qgc.sh; exec bash"

echo "Waiting for QGroundControl startup..."

sleep 5

echo "QGroundControl startup period complete."
echo ""

#===============================================================================================
# Launch Foxglove Bridge
#===============================================================================================

echo "Launching Foxglove Bridge..."

gnome-terminal --tab --title="Foxglove Bridge" \
-- bash -c "$SCRIPT_DIR/launch_foxglove.sh; exec bash"

echo "Waiting for Foxglove Bridge startup..."

sleep 3

echo "Foxglove Bridge is ready."
echo ""

#===============================================================================================
# Launch YOLO Detector
#===============================================================================================

echo "Launching YOLO detector in experiment recording mode..."

gnome-terminal --tab --title="YOLO Detector" \
-- bash -c "cd '$THESIS_PROJECT' && \
uv run python -m simulations.flight.yolo_detector \
'$WORLD' \
'$RUN_DIR'; \
exec bash"

# Wait for YOLO node.
until ros2 node list 2>/dev/null | grep -q "^/yolo_camera_test$"; do

    echo "Waiting for YOLO node..."

    sleep 1

done

echo "YOLO node detected."

# Wait for YOLO output topic.
until ros2 topic list 2>/dev/null | grep -q "^/thesis/yolo/annotated_image$"; do

    echo "Waiting for YOLO output topics..."

    sleep 1

done

echo "YOLO output topics detected."

# Most important startup check:
# YOLO must be subscribed to the emergency recording trigger
# before the emergency controller is allowed to start.
while true; do

    SUBSCRIPTION_COUNT=$(
        ros2 topic info \
        /thesis/experiment/record_active \
        2>/dev/null \
        | awk '/Subscription count:/ {print $3}'
    )

    if [ "$SUBSCRIPTION_COUNT" = "1" ]; then
        break
    fi

    echo "Waiting for YOLO record_active subscription..."

    sleep 1

done

echo "YOLO record_active subscription confirmed."
echo ""

#===============================================================================================
# Simulation Stabilisation
#===============================================================================================

echo "========================================="
echo " Simulation Stabilisation"
echo "========================================="
echo ""
echo "Allowing PX4, sensors, MAVROS,"
echo "QGroundControl, Foxglove and YOLO"
echo "to fully initialise."
echo ""
echo "Waiting 10 seconds..."
echo ""

sleep 10

echo "Simulation stabilisation complete."
echo ""

#===============================================================================================
# Final pre-flight checks
#===============================================================================================

echo "Running final pre-flight checks..."

if ! ros2 node list 2>/dev/null | grep -q "^/yolo_camera_test$"; then

    echo "Error: YOLO node disappeared."
    exit 1

fi

if ! ros2 topic list 2>/dev/null | grep -q "^$CAMERA_TOPIC$"; then

    echo "Error: camera topic disappeared."
    exit 1

fi

SUBSCRIPTION_COUNT=$(
    ros2 topic info \
    /thesis/experiment/record_active \
    2>/dev/null \
    | awk '/Subscription count:/ {print $3}'
)

if [ "$SUBSCRIPTION_COUNT" != "1" ]; then

    echo "Error: YOLO is not subscribed to record_active."
    exit 1

fi

if ! ros2 topic echo --once /mavros/state 2>/dev/null | grep -q "connected: true"; then

    echo "Error: MAVROS is no longer connected to PX4."
    exit 1

fi

echo "Final pre-flight checks PASSED."
echo ""

#===============================================================================================
# Launch Emergency Landing
#===============================================================================================

echo "========================================="
echo " Starting Emergency Landing Experiment"
echo "========================================="
echo ""

gnome-terminal --tab --title="Emergency Landing" \
-- bash -c "cd '$THESIS_PROJECT' && \
uv run python -m simulations.flight.emergency_landing \
'$RUN_DIR'; \
exec bash"

echo "Emergency landing controller started."
echo ""

#===============================================================================================
# Final Status
#===============================================================================================

echo "========================================="
echo " Experiment Started"
echo "========================================="
echo ""
echo "World              : $WORLD"
echo "Run ID             : $RUN_ID"
echo "Run directory      : $RUN_DIR"
echo ""
echo "Gazebo             : Running"
echo "PX4                : Running"
echo "MAVROS             : Connected"
echo "Gazebo ROS Bridge  : Running"
echo "QGroundControl     : Running"
echo "Foxglove Bridge    : Running"
echo "YOLO Detector      : Recording mode"
echo "Emergency Landing  : Running"
echo ""
echo "YOLO recording will begin automatically"
echo "when record_active=True is published."
echo ""
echo "========================================="