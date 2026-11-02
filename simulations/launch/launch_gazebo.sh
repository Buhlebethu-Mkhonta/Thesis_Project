#!/bin/bash

# ============================================================
# Start a Gazebo experiment world
# ============================================================

# ============================================================
# Load the project environment
# ============================================================
source "$(dirname "$0")/env.sh"

# ============================================================
# Choose the world and locate its SDF file
# ============================================================
WORLD=${1:-test}

WORLD_FILE="$THESIS_PROJECT/simulations/worlds/${WORLD}.sdf"

echo "==============================================================="
echo "Starting Gazebo with world: $WORLD"
echo "==============================================================="

# ============================================================
# Verify that the selected world exists
# ============================================================
if [ ! -f "$WORLD_FILE" ]; then
    echo "ERROR: world file not found:"
    echo "$WORLD_FILE"
    exit 1
fi

# ============================================================
# Start Gazebo with headless rendering
# ============================================================
gz sim -s -r --headless-rendering "$WORLD_FILE"
