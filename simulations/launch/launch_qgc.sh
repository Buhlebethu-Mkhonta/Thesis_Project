#!/bin/bash

# ============================================================
# Start QGroundControl
# ============================================================

echo "========================================="
echo " Starting QGroundControl"
echo "========================================="

# ============================================================
# Find and check the QGroundControl application
# ============================================================
# Use the expected local AppImage path and report its location if the
# application has not been installed there.
QGC_APP="$HOME/Applications/QGroundControl-x86_64.AppImage"

if [ ! -f "$QGC_APP" ]; then
    echo "Error: QGroundControl not found!"
    echo "Expected location:"
    echo "$QGC_APP"
    exit 1
fi

# ============================================================
# Open QGroundControl
# ============================================================
# Quoting the executable path keeps it a single shell argument.
"$QGC_APP"
