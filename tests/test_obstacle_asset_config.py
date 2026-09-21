"""Tests that obstacle asset metadata is complete and taxonomy-consistent."""

# ============================================================
# Imports
# ============================================================
from pathlib import Path

import pytest
import yaml


# ============================================================
# Shared test values
# ============================================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
ASSET_CONFIG_PATH = REPOSITORY_ROOT / "configs" / "obstacle_assets.yaml"
TAXONOMY_CONFIG_PATH = REPOSITORY_ROOT / "configs" / "obstacle_classes.yaml"

EXPECTED_ASSETS = {
    "person_01": {
        "object_type": "person",
        "class": "person",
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


# ============================================================
# Load the obstacle asset mapping once for this test module
# ============================================================
@pytest.fixture(scope="module")
def assets():
    """Load the obstacle asset mapping once for this test module."""
    # A module-scoped fixture loads this shared mapping once for these tests.
    with ASSET_CONFIG_PATH.open(encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)["assets"]


# ============================================================
# Load the taxonomy's object-type mapping once for this test module
# ============================================================
@pytest.fixture(scope="module")
def object_types():
    """Load the taxonomy's object-type mapping once for this test module."""
    # Load the taxonomy separately so the tests can compare the asset class
    # with the class assigned by the object-type mapping.
    with TAXONOMY_CONFIG_PATH.open(encoding="utf-8") as config_file:
        return yaml.safe_load(config_file)["object_types"]


# ============================================================
# Test: Primary assets exactly match their expected meshes and calibration
# ============================================================
def test_primary_asset_configuration_is_complete(assets):
    """Primary assets exactly match their expected meshes and calibration."""
    # Compare the catalogue with the expected primary asset definitions,
    # including mesh identity and placement calibration.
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


# ============================================================
# Test: Each asset's semantic class agrees with the shared taxonomy
# ============================================================
def test_primary_asset_taxonomy_is_consistent(assets, object_types):
    """Each asset's semantic class agrees with the shared taxonomy."""
    # Cross-check two configuration sources: the asset's class must agree
    # with the taxonomy entry for its object type.
    for asset in assets.values():
        object_type = asset["object_type"]

        assert object_type in object_types
        assert asset["class"] == object_types[object_type]
