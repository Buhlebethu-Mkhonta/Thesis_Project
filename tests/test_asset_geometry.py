"""Tests for independently measured experimental asset geometry metadata."""

# ============================================================
# Imports
# ============================================================
import numpy as np

from experimental_pipeline.asset_config import load_obstacle_assets


# ============================================================
# Shared test values
# ============================================================
ASSET_CONFIG = "configs/obstacle_assets.yaml"


# ============================================================
# Test: Every asset retains measured bounds for validation and audit only
# ============================================================
def test_assets_contain_mesh_bounds():
    """Every asset retains measured bounds for validation and audit only."""

    # These fields retain independent mesh measurements for later audit;
    # the projection code loads actual mesh hulls for its labels.
    assets = load_obstacle_assets(ASSET_CONFIG)

    for asset_id, asset in assets.items():
        assert "bbox_min_m" in asset, f"{asset_id} missing bbox_min_m"
        assert "bbox_max_m" in asset, f"{asset_id} missing bbox_max_m"
        assert "bbox_center_m" in asset, f"{asset_id} missing bbox_center_m"
        assert "dimensions_m" in asset, f"{asset_id} missing dimensions_m"


# ============================================================
# Test: Audit metadata centres and dimensions must match the measured bounds
# ============================================================
def test_asset_dimensions_match_bounds():
    """Audit metadata centres and dimensions must match the measured bounds."""

    # Recompute each centre as the midpoint of its bounds and each size as
    # maximum minus minimum, allowing only small floating-point differences.
    assets = load_obstacle_assets(ASSET_CONFIG)

    for asset_id, asset in assets.items():
        bbox_min = np.array(asset["bbox_min_m"], dtype=float)
        bbox_max = np.array(asset["bbox_max_m"], dtype=float)
        expected_center = (bbox_min + bbox_max) / 2.0
        expected_dimensions = bbox_max - bbox_min

        assert np.allclose(asset["bbox_center_m"], expected_center, atol=1e-7), (
            f"{asset_id} bbox centre is inconsistent"
        )

        assert np.allclose(asset["dimensions_m"], expected_dimensions, atol=1e-7), (
            f"{asset_id} dimensions are inconsistent"
        )


# ============================================================
# Test: Person geometry must match the measured person mesh bounds
# ============================================================
def test_person_geometry_matches_assimp_measurement():
    """Person geometry must match the measured person mesh bounds."""

    # The fixed expected coordinates are a reference for the measured mesh,
    # so accidental edits to its YAML bounds become visible.
    asset = load_obstacle_assets(ASSET_CONFIG)["person_01"]

    assert np.allclose(asset["bbox_min_m"], [-0.303425, -0.000575, -0.307056])

    assert np.allclose(asset["bbox_max_m"], [0.266284, 1.618089, 0.300959])


# ============================================================
# Test: Vehicle geometry must match the measured vehicle mesh bounds
# ============================================================
def test_vehicle_geometry_matches_assimp_measurement():
    """Vehicle geometry must match the measured vehicle mesh bounds."""

    # Use the vehicle's independently measured extrema as the expected
    # values, rather than deriving expectations from the same YAML fields.
    asset = load_obstacle_assets(ASSET_CONFIG)["van_01"]

    assert np.allclose(asset["bbox_min_m"], [-1.039068, -0.001629, -2.428391])

    assert np.allclose(asset["bbox_max_m"], [1.038477, 1.887925, 2.897403])
