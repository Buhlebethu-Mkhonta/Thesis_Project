# ============================================================
# Set up the thesis simulation environment
# ============================================================

# ============================================================
# Project and PX4 paths
# ============================================================
# Export these paths so child launchers can find the project resources
# and the separate PX4 source/build directory.
export THESIS_PROJECT=$HOME/Thesis-Project
export PX4_DIR=$HOME/PX4-Autopilot

# ============================================================
# Load ROS 2 commands and libraries
# ============================================================
# Source the setup script in this shell so later ros2 commands inherit
# the required search paths and environment variables.
source /opt/ros/jazzy/setup.bash

# ============================================================
# Tell Gazebo where to find worlds and models
# ============================================================
# The colon-separated resource list includes this project and PX4 models,
# then retains any resource locations already configured by the user.
export GZ_SIM_RESOURCE_PATH=\
$THESIS_PROJECT/simulations/worlds:\
$THESIS_PROJECT/simulations/models:\
$PX4_DIR/Tools/simulation/gz/models:\
$GZ_SIM_RESOURCE_PATH
