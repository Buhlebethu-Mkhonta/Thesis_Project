from experimental_pipeline.asset_config import (load_obstacle_assets, load_asset_footprints)


def test_obstacle_assets_load_from_default_config():
    assets = load_obstacle_assets()

    assert set(assets) == {
        "tree_03",
        "person_01",
        "van_01",
    }


def test_asset_footprints_load_from_default_config():
    footprints = load_asset_footprints()

    assert footprints == {
        "tree_03": 6.33,
        "person_01": 0.43,
        "van_01": 3.08,
    }


def test_loaded_assets_are_fully_calibrated():
    assets = load_obstacle_assets()

    for asset in assets.values():
        assert asset["footprint_radius_m"] is not None
        assert asset["z_m"] is not None