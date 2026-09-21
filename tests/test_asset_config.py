"""Tests for loading and validating configured obstacle assets."""

# ============================================================
# Imports
# ============================================================
from experimental_pipeline.asset_config import load_obstacle_assets, load_asset_footprints


# ============================================================
# Test: The default configuration exposes every primary obstacle asset
# ============================================================
def test_obstacle_assets_load_from_default_config():
    """The default configuration exposes every primary obstacle asset."""
    # Read the project catalogue without a path override to exercise the
    # default lookup used by experiment preparation.
    assets = load_obstacle_assets()

    assert set(assets) == {"person_01", "van_01"}


# ============================================================
# Test: Footprint loading returns the calibrated radius for each asset
# ============================================================
def test_asset_footprints_load_from_default_config():
    """Footprint loading returns the calibrated radius for each asset."""
    # Check that the placement-only mapping retains the calibrated radii
    # associated with the configured asset IDs.
    footprints = load_asset_footprints()

    assert footprints == {"person_01": 0.43, "van_01": 3.08}


# ============================================================
# Test: Every loaded asset has the placement calibration required for worlds
# ============================================================
def test_loaded_assets_are_fully_calibrated():
    """Every loaded asset has the placement calibration required for worlds."""
    # Inspect every loaded entry so an uncalibrated asset cannot be hidden
    # by testing only one example.
    assets = load_obstacle_assets()

    for asset in assets.values():
        assert asset["footprint_radius_m"] is not None
        assert asset["z_m"] is not None
