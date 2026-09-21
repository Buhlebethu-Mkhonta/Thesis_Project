#!/bin/bash

# ============================================================
# Emergency Landing Simulation Launcher
# ============================================================

source "$(dirname "$0")/env.sh"

# ============================================================
# Read the world and run ID
# ============================================================

WORLD="${1:-}"
RUN_ID="${2:-}"

SCRIPT_DIR="$(dirname "$0")"

GAZEBO_POSE_LOGGER_PID=""

# ============================================================
# Stop tracked Gazebo pose recorder
# ============================================================

cleanup_pose_logger() {
    if [ -z "$GAZEBO_POSE_LOGGER_PID" ]; then
        return
    fi

    if kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then
        echo "Stopping Gazebo pose logger..."

        kill -TERM "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null

        for _ in {1..5}; do
            if ! kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then
                break
            fi

            sleep 1
        done

        if kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then
            echo "Gazebo pose logger did not stop; forcing termination."

            kill -KILL "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null
        fi
    fi

    wait "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null

    GAZEBO_POSE_LOGGER_PID=""
}

# ============================================================
# Launcher interrupt handling
# ============================================================

handle_launcher_interrupt() {
    echo ""
    echo "Experiment launcher interrupted."

    cleanup_pose_logger

    exit 130
}

trap cleanup_pose_logger EXIT
trap handle_launcher_interrupt INT TERM

# ============================================================
# Experimental detector configuration
# ============================================================

MODEL_PATH="models/yolo/yolo26n_final.pt"

MODEL_FILE="$THESIS_PROJECT/$MODEL_PATH"

# ============================================================
# Check arguments
# ============================================================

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

# ============================================================
# Verify model exists
# ============================================================

if [ ! -f "$MODEL_FILE" ]; then
    echo ""
    echo "Error: YOLO model not found:"
    echo "$MODEL_FILE"
    echo ""

    exit 1
fi

# ============================================================
# Run directory
# ============================================================

RUN_DIR="$THESIS_PROJECT/results/$RUN_ID"

# ============================================================
# Extract scenario metadata
# ============================================================

SEED="${WORLD##*_seed_}"

SCENARIO_ID="${WORLD%_seed_*}"

if [[ "$SCENARIO_ID" == reduced_visibility_* ]]; then
    VISUAL_CONDITION="reduced_visibility"

    REMAINDER="${SCENARIO_ID#reduced_visibility_}"

elif [[ "$SCENARIO_ID" == low_light_* ]]; then
    VISUAL_CONDITION="low_light"

    REMAINDER="${SCENARIO_ID#low_light_}"

elif [[ "$SCENARIO_ID" == nominal_* ]]; then
    VISUAL_CONDITION="nominal"

    REMAINDER="${SCENARIO_ID#nominal_}"

else
    echo "Error: unsupported visual condition in world name:"
    echo "$WORLD"

    exit 1
fi

OBSTACLE_DENSITY="${REMAINDER%%_*}"

LANDING_STATUS="${REMAINDER##*_}"

# ============================================================
# Validate scenario metadata
# ============================================================

case "$OBSTACLE_DENSITY" in

    low|medium|high)
        ;;

    *)

        echo "Error: unsupported obstacle density:"
        echo "$OBSTACLE_DENSITY"

        exit 1
        ;;
esac

case "$LANDING_STATUS" in

    clear|blocked)
        ;;

    *)

        echo "Error: unsupported landing status:"
        echo "$LANDING_STATUS"

        exit 1
        ;;
esac

if ! [[ "$SEED" =~ ^[0-9]+$ ]]; then
    echo "Error: invalid seed extracted from world name:"
    echo "$SEED"

    exit 1
fi

# ============================================================
# Experiment information
# ============================================================

echo "========================================="
echo " Emergency Landing Simulation Launcher"
echo "========================================="
echo ""
echo "World              : $WORLD"
echo "Run ID             : $RUN_ID"
echo "Run directory      : $RUN_DIR"
echo ""
echo "Scenario           : $SCENARIO_ID"
echo "Visual condition   : $VISUAL_CONDITION"
echo "Obstacle density   : $OBSTACLE_DENSITY"
echo "Landing status     : $LANDING_STATUS"
echo "Seed               : $SEED"
echo ""
echo "YOLO model         : $MODEL_PATH"
echo "YOLO visualization : On demand"
echo ""
echo "========================================="
echo ""

# ============================================================
# Prepare run directory
# ============================================================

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
echo ""

# ============================================================
# Preserve exact generated world
# ============================================================

WORLD_FILE="$THESIS_PROJECT/simulations/worlds/$WORLD.sdf"

if [ ! -f "$WORLD_FILE" ]; then
    echo "Error: world file not found:"
    echo "$WORLD_FILE"

    rm -rf "$RUN_DIR"

    exit 1
fi

cp "$WORLD_FILE" "$RUN_DIR/world/"

echo "World snapshot saved."
echo ""

# ============================================================
# Save run metadata
# ============================================================

echo "Creating run metadata..."

cd "$THESIS_PROJECT"

uv run python -m experimental_pipeline.prepare_run \
    --run-id "$RUN_ID" \
    --world "$WORLD" \
    --scenario-id "$SCENARIO_ID" \
    --seed "$SEED" \
    --visual-condition "$VISUAL_CONDITION" \
    --obstacle-density "$OBSTACLE_DENSITY" \
    --landing-status "$LANDING_STATUS" \
    --model-path "$MODEL_PATH" \
    --run-directory "$RUN_DIR"

if [ $? -ne 0 ]; then
    echo ""
    echo "Error: failed to create run metadata."

    rm -rf "$RUN_DIR"

    exit 1
fi

echo "Run metadata created."
echo ""

# ============================================================
# Launch Gazebo
# ============================================================

echo "Launching Gazebo..."

gnome-terminal --tab --title="Gazebo" -- bash -c "$SCRIPT_DIR/launch_gazebo.sh '$WORLD'"

GAZEBO_WORLD_TIMEOUT_SECONDS=60
GAZEBO_WORLD_WAIT_SECONDS=0

until gz topic -l 2>/dev/null | grep -q "^/world/$WORLD/"; do
    if [ "$GAZEBO_WORLD_WAIT_SECONDS" -ge "$GAZEBO_WORLD_TIMEOUT_SECONDS" ]; then
        echo "ERROR: Gazebo world did not expose topics after"
        echo "$GAZEBO_WORLD_TIMEOUT_SECONDS seconds:"
        echo "$WORLD"

        exit 1
    fi

    echo "Waiting for Gazebo world '$WORLD'..."

    sleep 1

    GAZEBO_WORLD_WAIT_SECONDS=$((GAZEBO_WORLD_WAIT_SECONDS + 1))
done

echo "Gazebo is ready."
echo ""

# ============================================================
# Launch PX4
# ============================================================

echo "Launching PX4..."

gnome-terminal --tab --title="PX4" -- bash -c "$SCRIPT_DIR/launch_px4.sh '$WORLD'"

until pgrep -f "/build/px4_sitl_default/bin/px4" >/dev/null 2>&1; do
    echo "Waiting for PX4 to start..."

    sleep 1
done

echo "PX4 process is running."

sleep 3

echo "PX4 is ready."
echo ""

# ============================================================
# Launch MAVROS
# ============================================================

echo "Launching MAVROS..."

gnome-terminal --tab --title="MAVROS" -- bash -c "$SCRIPT_DIR/launch_mavros.sh"

until ros2 topic echo --once /mavros/state 2>/dev/null | grep -q "connected: true"; do
    echo "Waiting for MAVROS to connect to PX4..."

    sleep 1
done

echo "MAVROS is connected."
echo ""

# ============================================================
# Launch Gazebo ROS Bridge
# ============================================================

echo "Launching Gazebo ROS bridge..."

gnome-terminal --tab --title="Gazebo ROS Bridge" -- bash -c "$SCRIPT_DIR/launch_bridge.sh '$WORLD'"

CAMERA_TOPIC="/world/$WORLD/model/x500_mono_cam_down_0/link/camera_link/sensor/camera/image"

until ros2 topic list 2>/dev/null | grep -q "^$CAMERA_TOPIC$"; do
    echo "Waiting for camera topic..."

    sleep 1
done

echo "Gazebo ROS bridge is ready."
echo "Camera topic available."
echo ""

# ============================================================
# Launch Gazebo Pose Logger
# ============================================================

GAZEBO_POSE_TOPIC="/world/$WORLD/dynamic_pose/info"

GAZEBO_POSE_TIMEOUT_SECONDS=60
GAZEBO_POSE_WAIT_SECONDS=0

echo "Waiting for Gazebo dynamic-pose topic:"
echo "$GAZEBO_POSE_TOPIC"

until gz topic -l 2>/dev/null | grep -q "^$GAZEBO_POSE_TOPIC$"; do
    if [ "$GAZEBO_POSE_WAIT_SECONDS" -ge "$GAZEBO_POSE_TIMEOUT_SECONDS" ]; then
        echo "ERROR: Gazebo dynamic-pose topic was not available after"
        echo "$GAZEBO_POSE_TIMEOUT_SECONDS seconds:"
        echo "$GAZEBO_POSE_TOPIC"

        exit 1
    fi

    echo "Waiting for Gazebo dynamic-pose topic..."

    sleep 1

    GAZEBO_POSE_WAIT_SECONDS=$((GAZEBO_POSE_WAIT_SECONDS + 1))
done

echo "Launching Gazebo pose logger..."

uv run python -m simulations.flight.gazebo_pose_logger "$WORLD" "$RUN_DIR/telemetry/gazebo_pose.csv" &

GAZEBO_POSE_LOGGER_PID=$!

sleep 1

if ! kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then
    wait "$GAZEBO_POSE_LOGGER_PID"

    GAZEBO_POSE_LOGGER_PID=""

    echo "ERROR: Gazebo pose logger failed during startup."

    exit 1
fi

echo "Gazebo pose logger is running."
echo "Gazebo pose logger PID: $GAZEBO_POSE_LOGGER_PID"
echo ""

# ============================================================
# Launch QGroundControl
# ============================================================

echo "Launching QGroundControl..."

gnome-terminal --tab --title="QGroundControl" -- bash -c "$SCRIPT_DIR/launch_qgc.sh"

echo "Waiting for QGroundControl startup..."

sleep 5

echo "QGroundControl startup period complete."
echo ""

# ============================================================
# System Stabilisation BEFORE YOLO
#
# Gazebo, PX4, MAVROS, ROS bridge,
# pose logging and QGroundControl are
# allowed to settle before YOLO performs
# its fixed warm-up measurements.
# ============================================================

echo "========================================="
echo " Pre-YOLO System Stabilisation"
echo "========================================="
echo ""

echo "Allowing Gazebo, PX4, sensors, MAVROS,"
echo "ROS bridge and QGroundControl to settle."
echo ""
echo "Waiting 10 seconds..."
echo ""

sleep 10

echo "Pre-YOLO system stabilisation complete."
echo ""

# ============================================================
# Recheck critical services before YOLO
# ============================================================

echo "Checking system readiness before YOLO warm-up..."

if ! ros2 topic list 2>/dev/null | grep -q "^$CAMERA_TOPIC$"; then
    echo "ERROR: camera topic disappeared before YOLO startup."

    exit 1
fi

if ! ros2 topic echo --once /mavros/state 2>/dev/null | grep -q "connected: true"; then
    echo "ERROR: MAVROS disconnected before YOLO startup."

    exit 1
fi

if ! kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then
    echo "ERROR: Gazebo pose logger stopped before YOLO startup."

    exit 1
fi

echo "Pre-YOLO readiness checks PASSED."
echo ""

# ============================================================
# Launch YOLO Detector
# ============================================================

echo "Launching YOLO detector in experiment recording mode..."
echo "Model: $MODEL_PATH"

gnome-terminal --tab --title="YOLO Detector" \
-- bash -c "cd '$THESIS_PROJECT' && \
uv run python -m simulations.flight.yolo_detector \
'$WORLD' \
'$RUN_DIR' \
'$MODEL_PATH'"

# ============================================================
# YOLO startup timeout
# ============================================================

YOLO_STARTUP_TIMEOUT_SECONDS=60
YOLO_WAIT_SECONDS=0

echo "Waiting for YOLO node..."

while ! ros2 node list 2>/dev/null | grep -q "^/yolo_camera_test$"; do
    if [ "$YOLO_WAIT_SECONDS" -ge "$YOLO_STARTUP_TIMEOUT_SECONDS" ]; then
        echo ""
        echo "ERROR: YOLO node did not become ready within"
        echo "$YOLO_STARTUP_TIMEOUT_SECONDS seconds."
        echo ""
        echo "Model loading or warm-up may have failed."
        echo "Check:"
        echo "$RUN_DIR/run_metadata.json"

        exit 1
    fi

    sleep 1

    YOLO_WAIT_SECONDS=$((YOLO_WAIT_SECONDS + 1))
done

echo "YOLO node detected."

# ============================================================
# Wait for YOLO output topics
# ============================================================

YOLO_WAIT_SECONDS=0

echo "Waiting for YOLO output topics..."

while ! ros2 topic list 2>/dev/null | grep -q "^/thesis/yolo/inference_time_ms$"; do
    if [ "$YOLO_WAIT_SECONDS" -ge "$YOLO_STARTUP_TIMEOUT_SECONDS" ]; then
        echo ""
        echo "ERROR: YOLO output topics were not available within"
        echo "$YOLO_STARTUP_TIMEOUT_SECONDS seconds."
        echo ""
        echo "The detector did not complete startup."
        echo "Warm-up failure is one possible cause."
        echo ""
        echo "Metadata:"
        echo "$RUN_DIR/run_metadata.json"

        exit 1
    fi

    sleep 1

    YOLO_WAIT_SECONDS=$((YOLO_WAIT_SECONDS + 1))
done

echo "YOLO output topics detected."

# ============================================================
# Verify recording trigger subscription
# ============================================================

YOLO_WAIT_SECONDS=0

while true; do
    SUBSCRIPTION_COUNT=$(
        ros2 topic info /thesis/experiment/record_active 2>/dev/null | awk '/Subscription count:/ {print $3}'
    )

    if [ "$SUBSCRIPTION_COUNT" = "1" ]; then
        break
    fi

    if [ "$YOLO_WAIT_SECONDS" -ge "$YOLO_STARTUP_TIMEOUT_SECONDS" ]; then
        echo ""
        echo "ERROR: YOLO record_active subscription was not"
        echo "confirmed within $YOLO_STARTUP_TIMEOUT_SECONDS seconds."
        echo ""
        echo "The detector is not ready for experimental recording."

        exit 1
    fi

    echo "Waiting for YOLO record_active subscription..."

    sleep 1

    YOLO_WAIT_SECONDS=$((YOLO_WAIT_SECONDS + 1))
done

echo "YOLO record_active subscription confirmed."
echo ""

# ============================================================
# Final pre-flight checks
#
# There is deliberately NO additional
# 10-second stabilisation here.
#
# The system already settled before the
# YOLO warm-up. Once warm-up passes we
# only verify that everything required
# for measurement is still available.
# ============================================================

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
    ros2 topic info /thesis/experiment/record_active 2>/dev/null | awk '/Subscription count:/ {print $3}'
)

if [ "$SUBSCRIPTION_COUNT" != "1" ]; then
    echo "Error: YOLO is not subscribed to record_active."

    exit 1
fi

if ! ros2 topic echo --once /mavros/state 2>/dev/null | grep -q "connected: true"; then
    echo "Error: MAVROS is no longer connected to PX4."

    exit 1
fi

if ! kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then
    echo "Error: Gazebo pose logger is no longer running."

    exit 1
fi

echo "Final pre-flight checks PASSED."
echo ""

# ============================================================
# Launch Emergency Landing
# ============================================================

echo "========================================="
echo " Starting Emergency Landing Experiment"
echo "========================================="
echo ""

gnome-terminal --tab --title="Emergency Landing" \
-- bash -c "cd '$THESIS_PROJECT' && \
uv run python -m simulations.flight.emergency_landing \
'$RUN_DIR'"

echo "Emergency landing controller launch requested."
echo ""

# ============================================================
# Wait for emergency controller startup
# ============================================================

EMERGENCY_NODE_TIMEOUT_SECONDS=30
EMERGENCY_NODE_WAIT_SECONDS=0

echo "Waiting for emergency landing controller..."

until ros2 node list 2>/dev/null | grep -q "^/emergency_landing$"; do
    if [ "$EMERGENCY_NODE_WAIT_SECONDS" -ge "$EMERGENCY_NODE_TIMEOUT_SECONDS" ]; then
        echo ""
        echo "ERROR: emergency landing controller did not start after"
        echo "$EMERGENCY_NODE_TIMEOUT_SECONDS seconds."

        exit 1
    fi

    sleep 1

    EMERGENCY_NODE_WAIT_SECONDS=$((EMERGENCY_NODE_WAIT_SECONDS + 1))
done

echo "Emergency landing controller detected."
echo ""

# ============================================================
# Final status
# ============================================================

echo "========================================="
echo " Experiment Started"
echo "========================================="
echo ""

echo "World              : $WORLD"
echo "Scenario           : $SCENARIO_ID"
echo "Run ID             : $RUN_ID"
echo "Seed               : $SEED"
echo "Run directory      : $RUN_DIR"
echo "YOLO model         : $MODEL_PATH"

echo ""

echo "Gazebo             : Running"
echo "PX4                : Running"
echo "MAVROS             : Connected"
echo "Gazebo ROS Bridge  : Running"
echo "Gazebo Pose Logger : Running"
echo "QGroundControl     : Running"
echo "Foxglove Bridge    : Manual use only"
echo "YOLO visualization : On demand"
echo "YOLO Detector      : Ready"
echo "Emergency Landing  : Running"

echo ""

echo "YOLO recording and telemetry will begin"
echo "during the emergency evaluation window."

echo ""

echo "========================================="

# ============================================================
# Wait for experiment completion
# ============================================================

while ros2 node list 2>/dev/null | grep -q "^/emergency_landing$"; do
    sleep 1
done

echo ""
echo "Emergency landing experiment finished."
