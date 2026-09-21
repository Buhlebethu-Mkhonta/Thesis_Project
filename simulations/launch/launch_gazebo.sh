#!/bin/bash

# ============================================================
# Start a Gazebo experiment world
# ============================================================

source "$(dirname "$0")/env.sh"

WORLD=${1:-test}

WORLD_FILE="$THESIS_PROJECT/simulations/worlds/${WORLD}.sdf"

echo "==============================================================="
echo "Starting Gazebo with world: $WORLD"
echo "==============================================================="

if [ ! -f "$WORLD_FILE" ]; then
    echo "ERROR: world file not found:"
    echo "$WORLD_FILE"
    exit 1
fi

gz sim -s -r --headless-rendering "$WORLD_FILE"
