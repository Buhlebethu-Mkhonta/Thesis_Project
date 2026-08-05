#!/bin/bash

echo "Stopping all simulation processes..."

pkill -f px4
pkill -f gz
pkill -f QGroundControl

echo "All simulation processes stopped."