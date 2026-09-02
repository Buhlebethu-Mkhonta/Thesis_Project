from pathlib import Path

import pytest
import yaml


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
ASSET_CONFIG_PATH = REPOSITORY_ROOT / "configs" / "obstacle_assets.yaml"
TAXONOMY_CONFIG_PATH = (
    REPOSITORY_ROOT / "configs" / "obstacle_classes.yaml"
)

EXPECTED_ASSETS = {
    "tree_03": {
        "object_type": "tree",
        "class": "vegetation",
        "mesh": "simulations/models/vegetation/tree_03.glb",
    },
    "person_01": {
        "object_type": "person",
        "class": "human",
        "mesh": "simulations/models/human/person_01.glb",
    },
    "van_01": {
        "object_type": "van",
        "class": "vehicle",
        "mesh": "simulations/models/vehicle/van_01.glb",
    },
    "rock_01": {
        "object_type": "rock",
        "class": "terrain",
        "mesh": "simulations/models/terrain/rock_01.glb",
    },
    "pole_01": {
        "object_type": "utility_pole",
        "class": "infrastructure",
        "mesh": "simulations/models/infrastructure/pole_01.glb",
    },
}


@pytest.fixture(scope="module")
def assets():
    with ASSET_CONFIG_PATH.open(encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)["assets"]


@pytest.fixture(scope="module")
def object_types():
    with TAXONOMY_CONFIG_PATH.open(encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)["object_types"]


def test_primary_asset_configuration_is_complete(assets):
    assert set(assets) == set(EXPECTED_ASSETS)

    for asset_id, expected in EXPECTED_ASSETS.items():
        asset = assets[asset_id]

        assert asset["object_type"] == expected["object_type"]
        assert asset["class"] == expected["class"]
        assert asset["mesh"] == expected["mesh"]
        assert asset["footprint_radius_m"] is None
        assert asset["z_m"] is None


def test_primary_asset_taxonomy_is_consistent(assets, object_types):
    for asset in assets.values():
        object_type = asset["object_type"]

        assert object_type in object_types
        assert asset["class"] == object_types[object_type]
