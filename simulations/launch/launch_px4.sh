#!/bin/bash

# ============================================================
# Start the PX4 flight controller in simulation
# ============================================================

# ============================================================
# Load the project environment
# ============================================================
source "$(dirname "$0")/env.sh"

# ============================================================
# Choose the world and find its SDF file
# ============================================================
# Build the world-file path from the selected name so a missing world
# can be reported before entering the PX4 build directory.
WORLD=${1:-test}
WORLD_FILE="$THESIS_PROJECT/simulations/worlds/${WORLD}.sdf"

echo "==============================================================="
echo "Starting PX4 with world: $WORLD"
echo "Vehicle: gz_x500_mono_cam_down"
echo "==============================================================="

# ============================================================
# Stop if the selected world file is missing
# ============================================================
if [ ! -f "$WORLD_FILE" ]; then
  echo "ERROR: PX4 world file not found: $WORLD_FILE"
  exit 1
fi

# ============================================================
# Start PX4 and attach it to the running Gazebo world
# ============================================================
# These variables apply to this make invocation. Select the existing
# Gazebo world and the X500 model with a downward-facing monocular camera.
cd "$PX4_DIR"

PX4_GZ_STANDALONE=1 PX4_GZ_WORLD="$WORLD" make px4_sitl gz_x500_mono_cam_down
