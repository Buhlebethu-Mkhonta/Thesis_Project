# Thesis Project Environment

# Project paths
export THESIS_PROJECT=$HOME/Thesis-Project
export PX4_DIR=$HOME/PX4-Autopilot

#ROS 2 Environment 
source /opt/ros/jazzy/setup.bash

# Gazebo resources
export GZ_SIM_RESOURCE_PATH=\
$THESIS_PROJECT/simulations/worlds:\
$THESIS_PROJECT/simulations/models:\
$PX4_DIR/Tools/simulation/gz/models:\
$GZ_SIM_RESOURCE_PATH