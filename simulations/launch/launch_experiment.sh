#!/bin/bash

#=====================================
#Emergency Landing Simulation Launcher
#=====================================

source "$(dirname "$0")/env.sh"

#=====================================
#Read the world and run ID and track the pose recorder
#=====================================
# Keep world identity separate from run identity so repeated runs can
# use the same world while saving measurements in distinct directories.
WORLD="${1:-}"
RUN_ID="${2:-}"

SCRIPT_DIR="$(dirname "$0")"

GAZEBO_POSE_LOGGER_PID=""


#=====================================
#Stop the tracked pose recorder and wait for it to exit
#=====================================
# An empty PID means no recorder needs cleanup. Otherwise, request a
# graceful stop, allow five checks for exit, and then force that PID to stop.
cleanup_pose_logger() {

    if [ -z "$GAZEBO_POSE_LOGGER_PID" ]; then
        return
    fi


    if kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then

        echo "Stopping Gazebo pose logger..."

        # Ask the recorder to close its CSV file before forcing it to stop.
        kill -TERM "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null


        for _ in {1..5}; do

            if ! kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then
                break
            fi

            sleep 1

        done


        if kill -0 "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null; then

            echo "Gazebo pose logger did not stop; terminating tracked process."

            kill -KILL "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null

        fi

    fi


    wait "$GAZEBO_POSE_LOGGER_PID" 2>/dev/null

    GAZEBO_POSE_LOGGER_PID=""

}


#=====================================
#Clean up the pose recorder when the launcher is interrupted
#=====================================
handle_launcher_interrupt() {

    echo ""
    echo "Experiment launcher interrupted."

    cleanup_pose_logger

    exit 130

}


#=====================================
#Register cleanup for normal exit and interrupt signals
#=====================================
# The EXIT trap also runs when an earlier startup check aborts the
# launcher, preventing the tracked pose recorder from being left behind.
trap cleanup_pose_logger EXIT
trap handle_launcher_interrupt INT TERM


#=====================================
#Experimental detector configuration
#=====================================
# This selected weights file is passed to both metadata preparation
# and the detector so the recorded model hash describes the model being run.

MODEL_PATH="models/yolo/visdrone_person_vehicle_pilot.pt"

MODEL_FILE="$THESIS_PROJECT/$MODEL_PATH"


#=====================================
#Check arguments
#=====================================
# Both identifiers are needed before any run directory or simulator
# process is created.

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


#=====================================
#Verify model exists
#=====================================

if [ ! -f "$MODEL_FILE" ]; then

    echo ""
    echo "Error: YOLO model not found:"
    echo "$MODEL_FILE"
    echo ""

    exit 1

fi


#=====================================
#Choose the output directory for this run
#=====================================
RUN_DIR="$THESIS_PROJECT/results/$RUN_ID"


#=====================================
#Extract scenario metadata from world name
#=====================================
# Split the seed suffix first. Recognize visibility names that contain
# underscores before extracting the remaining density and landing state.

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


#=====================================
#Validate scenario metadata
#=====================================
# Reject unsupported choices or a nonnumeric seed before recording
# them as the conditions of a new experiment.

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


#=====================================
#Experiment information
#=====================================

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
echo "YOLO visualization : On demand (annotated-image subscribers)"
echo ""
echo "========================================="
echo ""


#=====================================
#Prepare run directory
#=====================================
# Stop if this run ID already has an output directory, avoiding a mixture
# of new measurements and files left by an earlier execution.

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


#=====================================
#Preserve exact generated world
#=====================================
# Copy the selected SDF into the run so later ground truth uses the
# world that was launched, even if the source world is edited afterward.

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


#=====================================
#Save run metadata
#=====================================
# Prepare the settings and file checksums before launching flight.
# If preparation fails, remove the new run directory and stop startup.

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


#=====================================
#Launch Gazebo
#=====================================
# Open a terminal for the simulator and wait for world discovery.
# If world listing is unavailable, fall back to checking Gazebo topics.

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


#=====================================
#Launch PX4
#=====================================
# Start the simulated controller only after Gazebo startup, then wait
# until its process is visible before continuing.

echo "Launching PX4..."


gnome-terminal --tab --title="PX4" \
-- bash -c "$SCRIPT_DIR/launch_px4.sh '$WORLD'; exec bash"


until pgrep -f "/build/px4_sitl_default/bin/px4" >/dev/null 2>&1; do

    echo "Waiting for PX4 to start..."

    sleep 1

done


echo "PX4 process is running."

sleep 3

echo "PX4 is ready."
echo ""


#=====================================
#Launch MAVROS
#=====================================
# Wait for a connected state message, which confirms the ROS interface
# has established its link to the simulated controller.

echo "Launching MAVROS..."


gnome-terminal --tab --title="MAVROS" \
-- bash -c "$SCRIPT_DIR/launch_mavros.sh; exec bash"


until ros2 topic echo --once /mavros/state 2>/dev/null \
    | grep -q "connected: true"; do

    echo "Waiting for MAVROS to connect to PX4..."

    sleep 1

done


echo "MAVROS is connected."
echo ""


#=====================================
#Launch Gazebo ROS Bridge
#=====================================
# Wait for the exact camera topic from the selected world before
# starting consumers of its image messages.

echo "Launching Gazebo ROS bridge..."


gnome-terminal --tab --title="Gazebo ROS Bridge" \
-- bash -c "$SCRIPT_DIR/launch_bridge.sh '$WORLD'; exec bash"


CAMERA_TOPIC="/world/$WORLD/model/x500_mono_cam_down_0/link/camera_link/sensor/camera/image"


until ros2 topic list 2>/dev/null \
    | grep -q "^$CAMERA_TOPIC$"; do

    echo "Waiting for camera topic..."

    sleep 1

done


echo "Gazebo ROS bridge is ready."

echo "Camera topic available."
echo ""


#=====================================
#Launch Gazebo Pose Logger
#=====================================
# Require the simulator-truth pose topic within the configured wait
# limit, then start a background recorder and retain its PID for cleanup.

GAZEBO_POSE_TOPIC="/world/$WORLD/dynamic_pose/info"
GAZEBO_POSE_TIMEOUT_SECONDS=60
GAZEBO_POSE_WAIT_SECONDS=0


echo "Waiting for Gazebo dynamic-pose topic:"
echo "$GAZEBO_POSE_TOPIC"


until gz topic -l 2>/dev/null \
    | grep -q "^$GAZEBO_POSE_TOPIC$"; do

    if [ "$GAZEBO_POSE_WAIT_SECONDS" -ge \
        "$GAZEBO_POSE_TIMEOUT_SECONDS" ]; then

        echo "ERROR: Gazebo dynamic-pose topic was not available after " \
            "$GAZEBO_POSE_TIMEOUT_SECONDS seconds:"
        echo "$GAZEBO_POSE_TOPIC"

        exit 1

    fi


    echo "Waiting for Gazebo dynamic-pose topic..."

    sleep 1

    GAZEBO_POSE_WAIT_SECONDS=$((GAZEBO_POSE_WAIT_SECONDS + 1))

done


echo "Launching Gazebo pose logger..."


uv run python -m simulations.flight.gazebo_pose_logger \
    "$WORLD" \
    "$RUN_DIR/telemetry/gazebo_pose.csv" &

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


#=====================================
#Launch QGroundControl
#=====================================
# Open the monitoring application and give it a fixed startup period
# before the detector and emergency sequence begin.

echo "Launching QGroundControl..."


gnome-terminal --tab --title="QGroundControl" \
-- bash -c "$SCRIPT_DIR/launch_qgc.sh; exec bash"


echo "Waiting for QGroundControl startup..."


sleep 5

echo "QGroundControl startup period complete."
echo ""


#=====================================
#Launch YOLO Detector
#=====================================
# Pass the world, run directory, and selected model to the detector.
# Wait for its node and scalar output topic to appear before flight.

echo "Launching YOLO detector in experiment recording mode..."

echo "Model: $MODEL_PATH"


gnome-terminal --tab --title="YOLO Detector" \
-- bash -c "cd '$THESIS_PROJECT' && \
uv run python -m simulations.flight.yolo_detector \
'$WORLD' \
'$RUN_DIR' \
'$MODEL_PATH'; \
exec bash"


until ros2 node list 2>/dev/null \
    | grep -q "^/yolo_camera_test$"; do

    echo "Waiting for YOLO node..."

    sleep 1

done


echo "YOLO node detected."


until ros2 topic list 2>/dev/null \
    | grep -q "^/thesis/yolo/inference_time_ms$"; do

    echo "Waiting for YOLO output topics..."

    sleep 1

done


echo "YOLO output topics detected."


#=====================================
#Verify recording trigger subscription
#=====================================
# The controller's recording signal needs exactly one detector subscriber
# to open and close the intended measurement window.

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


#=====================================
#Simulation Stabilisation
#=====================================
# Allow a fixed settling period after all components have started
# before repeating the final connection checks.

echo "========================================="
echo " Simulation Stabilisation"
echo "========================================="
echo ""

echo "Allowing PX4, sensors, MAVROS and YOLO"
echo "to fully initialise."

echo ""

echo "Waiting 10 seconds..."
echo ""


sleep 10


echo "Simulation stabilisation complete."
echo ""


#=====================================
#Final pre-flight checks
#=====================================
# Recheck the node, camera input, recording subscriber, and PX4 link
# immediately before starting the flight sequence.

echo "Running final pre-flight checks..."


if ! ros2 node list 2>/dev/null \
    | grep -q "^/yolo_camera_test$"; then

    echo "Error: YOLO node disappeared."

    exit 1

fi


if ! ros2 topic list 2>/dev/null \
    | grep -q "^$CAMERA_TOPIC$"; then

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


if ! ros2 topic echo --once /mavros/state 2>/dev/null \
    | grep -q "connected: true"; then

    echo "Error: MAVROS is no longer connected to PX4."

    exit 1

fi


echo "Final pre-flight checks PASSED."
echo ""


#=====================================
#Launch Emergency Landing
#=====================================
# Start the flight controller with the run directory so it can save
# telemetry and add the verified takeoff height to the run metadata.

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


#=====================================
#Final Status
#=====================================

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

echo "YOLO visualization : On demand (annotated-image subscribers)"

echo "YOLO Detector      : Recording mode"

echo "Emergency Landing  : Running"

echo ""

echo "YOLO recording and telemetry will begin"
echo "during the emergency evaluation window."

echo ""

echo "========================================="


#=====================================
#Wait for experiment completion
#=====================================
# First allow time for the flight node to appear, then wait for it to
# leave the ROS graph. The exit trap handles pose-recorder cleanup.

EMERGENCY_NODE_TIMEOUT_SECONDS=30
EMERGENCY_NODE_WAIT_SECONDS=0


until ros2 node list 2>/dev/null \
    | grep -q "^/emergency_landing$"; do

    if [ "$EMERGENCY_NODE_WAIT_SECONDS" -ge \
        "$EMERGENCY_NODE_TIMEOUT_SECONDS" ]; then

        echo "ERROR: emergency landing controller did not start after " \
            "$EMERGENCY_NODE_TIMEOUT_SECONDS seconds."

        exit 1

    fi


    sleep 1

    EMERGENCY_NODE_WAIT_SECONDS=$((EMERGENCY_NODE_WAIT_SECONDS + 1))

done


while ros2 node list 2>/dev/null \
    | grep -q "^/emergency_landing$"; do

    sleep 1

done


echo ""
echo "Emergency landing experiment finished."
