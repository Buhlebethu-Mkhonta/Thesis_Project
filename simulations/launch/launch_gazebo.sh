#Loading The project Environment
source "$(dirname "$0")/env.sh"

#This is the default world for testing 
WORLD=${1:-test}

echo "==============================================================="
echo "Starting Gazebo with world: $WORLD"
echo "==============================================================="


gz sim -r "$THESIS_PROJECT/simulations/worlds/${WORLD}.sdf"