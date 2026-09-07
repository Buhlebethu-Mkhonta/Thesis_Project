"""Tests for calibrated pilot obstacle geometry."""

import numpy as np

from experimental_pipeline.asset_config import load_obstacle_assets


PILOT_ASSET_CONFIG = "configs/pilot_obstacle_assets.yaml"


def test_pilot_assets_contain_mesh_bounds():
    """Every pilot obstacle must contain calibrated local mesh bounds."""

    assets = load_obstacle_assets(PILOT_ASSET_CONFIG)

    for asset_id,asset in assets.items():
        assert "bbox_min_m" in asset,f"{asset_id} missing bbox_min_m"
        assert "bbox_max_m" in asset,f"{asset_id} missing bbox_max_m"
        assert "bbox_center_m" in asset,f"{asset_id} missing bbox_center_m"
        assert "dimensions_m" in asset,f"{asset_id} missing dimensions_m"


def test_pilot_asset_dimensions_match_bounds():
    """Stored centres and dimensions must be derived from the measured bounds."""

    assets = load_obstacle_assets(PILOT_ASSET_CONFIG)

    for asset_id,asset in assets.items():
        bbox_min = np.array(asset["bbox_min_m"],dtype=float)
        bbox_max = np.array(asset["bbox_max_m"],dtype=float)
        expected_center = (bbox_min+bbox_max)/2.0
        expected_dimensions = bbox_max-bbox_min

        assert np.allclose(
            asset["bbox_center_m"],
            expected_center,
            atol=1e-7
        ),f"{asset_id} bbox centre is inconsistent"

        assert np.allclose(
            asset["dimensions_m"],
            expected_dimensions,
            atol=1e-7
        ),f"{asset_id} dimensions are inconsistent"


def test_person_geometry_matches_assimp_measurement():
    """Person geometry must match the measured person mesh bounds."""

    asset = load_obstacle_assets(PILOT_ASSET_CONFIG)["person_01"]

    assert np.allclose(
        asset["bbox_min_m"],
        [-0.303425,-0.000575,-0.307056]
    )

    assert np.allclose(
        asset["bbox_max_m"],
        [0.266284,1.618089,0.300959]
    )


def test_vehicle_geometry_matches_assimp_measurement():
    """Vehicle geometry must match the measured vehicle mesh bounds."""

    asset = load_obstacle_assets(PILOT_ASSET_CONFIG)["van_01"]

    assert np.allclose(
        asset["bbox_min_m"],
        [-1.039068,-0.001629,-2.428391]
    )

    assert np.allclose(
        asset["bbox_max_m"],
        [1.038477,1.887925,2.897403]
    )