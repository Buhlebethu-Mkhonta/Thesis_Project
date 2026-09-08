#=====================================
#Load and validate the obstacle assets used by generated experiment worlds
#=====================================
"""Load and validate the obstacle assets used by generated experiment worlds."""

#=====================================
#Imports
#=====================================
from pathlib import Path

import yaml


#=====================================
#File paths and default values
#=====================================
# Find the project from this file so default paths do not depend on
# which directory the command was started from.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ASSET_CONFIG_PATH = (
    REPOSITORY_ROOT / "configs" / "obstacle_assets.yaml"
)


#=====================================
#Return validated obstacle definitions from a YAML configuration file
#=====================================
def load_obstacle_assets(config_path=None):
    """Return validated obstacle definitions from a YAML configuration file.

    The default project configuration is used when config_path is omitted.
    A ValueError is raised when an asset is missing placement or calibration
    data required by the world generator.
    """
    # A caller may supply a smaller asset catalogue for a particular experiment.
    # Otherwise, use the shared catalogue in configs/.
    path = (
        Path(config_path)
        if config_path is not None
        else DEFAULT_ASSET_CONFIG_PATH
   )

    #=====================================
    #Read the obstacle definitions from YAML
    #=====================================
    with path.open("r", encoding="utf-8") as config_file:
        # Read YAML as ordinary dictionaries, lists, and values.
        data = yaml.safe_load(config_file)

    assets = data.get("assets")

    # Placement needs an asset-ID mapping with at least one usable entry.
    if not isinstance(assets, dict) or not assets:
        raise ValueError("Obstacle asset configuration is missing 'assets'.")

    #=====================================
    #Check that each obstacle has the required placement data
    #=====================================
    for asset_id, asset in assets.items():
        # Each asset needs a detector class, a mesh, a ground footprint, and a pose.
        # These fields are consumed later when positions and SDF models are built.
        required_fields = (
            "object_type",
            "class",
            "mesh",
            "footprint_radius_m",
            "z_m",
            "roll",
            "pitch",
            "yaw",
       )

        for field in required_fields:
            if field not in asset:
                raise ValueError(f"Asset '{asset_id}' is missing required field '{field}'.")

        # A present key can still contain YAML null. Reject unset calibration
        # values before placement tries to use them in distance calculations.
        if asset["footprint_radius_m"] is None:
            raise ValueError(f"Asset '{asset_id}' has no calibrated footprint radius.")

        if asset["z_m"] is None:
            raise ValueError(f"Asset '{asset_id}' has no calibrated z position.")

    return assets


#=====================================
#Return each configured asset ID and its calibrated footprint radius
#=====================================
def load_asset_footprints(config_path=None):
    """Return each configured asset ID and its calibrated footprint radius."""
    assets = load_obstacle_assets(config_path)

    # Keep only the radii needed for placement; the full mesh and pose data
    # stay in the asset catalogue for world generation.
    return {
        asset_id: asset["footprint_radius_m"]
        for asset_id, asset in assets.items()
    }
