#!/bin/bash

#=====================================
#Start a Gazebo experiment world
#=====================================

source "$(dirname "$0")/env.sh"

WORLD=${1:-test}

echo "==============================================================="
echo "Starting Gazebo with world: $WORLD"
echo "==============================================================="

ROOT_WORLD_FILE="$THESIS_PROJECT/simulations/worlds/${WORLD}.sdf"
GENERATED_WORLD_FILE="$THESIS_PROJECT/simulations/worlds/generated/${WORLD}.sdf"

if [ -f "$GENERATED_WORLD_FILE" ]; then
    WORLD_FILE="$GENERATED_WORLD_FILE"
elif [ -f "$ROOT_WORLD_FILE" ]; then
    WORLD_FILE="$ROOT_WORLD_FILE"
else
    echo "ERROR: world file not found."
    echo "Checked:"
    echo "  $GENERATED_WORLD_FILE"
    echo "  $ROOT_WORLD_FILE"
    exit 1
fi

echo "Resolved world file:"
echo "$WORLD_FILE"
echo ""

gz sim -s -r --headless-rendering "$WORLD_FILE"
