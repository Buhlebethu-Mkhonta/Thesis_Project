#!/bin/bash

#Load Project Environment
source "$(dirname "$0")/env.sh"

#Default test world
WORLD=${1:-test}

echo "==============================================================="
echo "Starting PX4 with world: $WORLD"
echo "Vehicle: gz_x500_vision"
echo "==============================================================="

cd "$PX4_DIR"

PX4_GZ_STANDALONE=1 \
PX4_GZ_WORLD=$WORLD \
make px4_sitl gz_x500_vision
