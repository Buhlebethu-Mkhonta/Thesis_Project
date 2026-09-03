"""Load and validate the obstacle assets used by generated experiment worlds."""

from pathlib import Path

import yaml


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ASSET_CONFIG_PATH = (
    REPOSITORY_ROOT / "configs" / "obstacle_assets.yaml"
)


def load_obstacle_assets(config_path=None):
    """Return validated obstacle definitions from a YAML configuration file.

    The default project configuration is used when config_path is omitted.
    A ValueError is raised when an asset is missing placement or calibration
    data required by the world generator.
    """
    path = (
        Path(config_path)
        if config_path is not None
        else DEFAULT_ASSET_CONFIG_PATH
   )

    with path.open("r", encoding="utf-8") as config_file:
        data = yaml.safe_load(config_file)

    assets = data.get("assets")

    if not isinstance(assets, dict) or not assets:
        raise ValueError("Obstacle asset configuration is missing 'assets'.")

    for asset_id, asset in assets.items():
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

        if asset["footprint_radius_m"] is None:
            raise ValueError(f"Asset '{asset_id}' has no calibrated footprint radius.")

        if asset["z_m"] is None:
            raise ValueError(f"Asset '{asset_id}' has no calibrated z position.")

    return assets


def load_asset_footprints(config_path=None):
    """Return each configured asset ID and its calibrated footprint radius."""
    assets = load_obstacle_assets(config_path)

    return {
        asset_id: asset["footprint_radius_m"]
        for asset_id, asset in assets.items()
    }
