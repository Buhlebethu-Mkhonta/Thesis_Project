
#=====================================
#Start a Gazebo experiment world
#=====================================

#=====================================
#Load the project environment
#=====================================
source "$(dirname "$0")/env.sh"

#=====================================
#Choose the world to simulate
#=====================================
WORLD=${1:-test}

echo "==============================================================="
echo "Starting Gazebo with world: $WORLD"
echo "==============================================================="


#=====================================
#Start the Gazebo server with camera rendering
#=====================================
# The server runs the chosen SDF and starts simulation immediately.
# Headless rendering keeps sensor images available without the Gazebo GUI.
gz sim -s -r --headless-rendering \
"$THESIS_PROJECT/simulations/worlds/${WORLD}.sdf"