#!/bin/bash

echo "========================================="
echo " Starting QGroundControl"
echo "========================================="

QGC_APP="$HOME/Applications/QGroundControl-x86_64.AppImage"

if [ ! -f "$QGC_APP" ]; then
    echo "Error: QGroundControl not found!"
    echo "Expected location:"
    echo "$QGC_APP"
    exit 1
fi

"$QGC_APP"