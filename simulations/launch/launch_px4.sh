#!/bin/bash

#Load Project Environment
source "$(dirname "$0")/env.sh"

#Default test world
WORLD=${1:-test}
WORLD_FILE="$THESIS_PROJECT/simulations/worlds/${WORLD}.sdf"

echo "==============================================================="
echo "Starting PX4 with world: $WORLD"
echo "Vehicle: gz_x500_mono_cam_down"
echo "==============================================================="

if [ ! -f "$WORLD_FILE" ]; then
  echo "ERROR: PX4 world file not found: $WORLD_FILE"
  exit 1
fi

cd "$PX4_DIR"

PX4_GZ_STANDALONE=1 \
PX4_GZ_WORLD="$WORLD" \
make px4_sitl gz_x500_mono_cam_down
