"""Tests that obstacle asset metadata is complete and taxonomy-consistent."""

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
        "footprint_radius_m": 6.33,
        "z_m": 0.021,
        "roll": 1.5708,
        "pitch": 0.0,
        "yaw": 0.0,
    },
    "person_01": {
        "object_type": "person",
        "class": "human",
        "mesh": "simulations/models/human/person_01.glb",
        "footprint_radius_m": 0.43,
        "z_m": 0.001,
        "roll": 1.5708,
        "pitch": 0.0,
        "yaw": 0.0,
    },
    "van_01": {
        "object_type": "van",
        "class": "vehicle",
        "mesh": "simulations/models/vehicle/van_01.glb",
        "footprint_radius_m": 3.08,
        "z_m": 0.002,
        "roll": 1.5708,
        "pitch": 0.0,
        "yaw": 0.0,
    },
}


@pytest.fixture(scope="module")
def assets():
    """Load the obstacle asset mapping once for this test module."""
    with ASSET_CONFIG_PATH.open(encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)["assets"]


@pytest.fixture(scope="module")
def object_types():
    """Load the taxonomy's object-type mapping once for this test module."""
    with TAXONOMY_CONFIG_PATH.open(encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)["object_types"]


def test_primary_asset_configuration_is_complete(assets):
    """Primary assets exactly match their expected meshes and calibration."""
    assert set(assets) == set(EXPECTED_ASSETS)

    for asset_id, expected in EXPECTED_ASSETS.items():
        asset = assets[asset_id]

        assert asset["object_type"] == expected["object_type"]
        assert asset["class"] == expected["class"]
        assert asset["mesh"] == expected["mesh"]
        assert asset["footprint_radius_m"] == expected["footprint_radius_m"]
        assert asset["z_m"] == expected["z_m"]
        assert asset["roll"] == expected["roll"]
        assert asset["pitch"] == expected["pitch"]
        assert asset["yaw"] == expected["yaw"]


def test_primary_asset_taxonomy_is_consistent(assets, object_types):
    """Each asset's semantic class agrees with the shared taxonomy."""
    for asset in assets.values():
        object_type = asset["object_type"]

        assert object_type in object_types
        assert asset["class"] == object_types[object_type]
