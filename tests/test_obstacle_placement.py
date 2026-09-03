"""Tests for deterministic, density-aware, and geometrically valid placement."""

import math

from experimental_pipeline.obstacle_placement import (ObstaclePlacementGenerator)

from experimental_pipeline.scenario import (Scenario, VisualCondition, ObstacleDensity, TargetLandingStatus)


ASSET_FOOTPRINTS = {
    "tree_03": 6.33,
    "person_01": 0.43,
    "van_01": 3.08,
}


def scenario(obstacle_density=ObstacleDensity.LOW, target_landing_status=TargetLandingStatus.CLEAR):
    """Build a nominal scenario with optional density and landing status."""
    return Scenario(visual_condition=VisualCondition.NOMINAL, obstacle_density=obstacle_density, target_landing_status=target_landing_status)


def test_same_seed_produces_same_layout():
    """Equal seeds and settings produce identical obstacle placements."""
    generator_a = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    generator_b = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    placements_a = generator_a.generate(scenario())
    placements_b = generator_b.generate(scenario())

    assert placements_a == placements_b


def test_low_density_generates_three_obstacles():
    """Low-density scenarios contain three obstacles."""
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    placements = generator.generate(scenario())

    assert len(placements) == 3


def test_medium_density_generates_six_obstacles():
    """Medium-density scenarios contain six obstacles."""
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.MEDIUM))

    assert len(placements) == 6


def test_high_density_generates_nine_obstacles():
    """High-density scenarios contain nine obstacles."""
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.HIGH))

    assert len(placements) == 9


def test_medium_density_uses_balanced_asset_assignment():
    """Medium density completes two cycles through the configured assets."""
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.MEDIUM))

    asset_ids = [
        placement.asset_id
        for placement in placements
    ]

    assert asset_ids == [
        "tree_03",
        "person_01",
        "van_01",
        "tree_03",
        "person_01",
        "van_01",
    ]


def test_high_density_uses_balanced_asset_assignment():
    """High density completes three cycles through the configured assets."""
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.HIGH))

    asset_ids = [
        placement.asset_id
        for placement in placements
    ]

    assert asset_ids == [
        "tree_03",
        "person_01",
        "van_01",
        "tree_03",
        "person_01",
        "van_01",
        "tree_03",
        "person_01",
        "van_01",
    ]


def test_clear_layout_respects_obstacle_footprints():
    """Clear layouts keep every full footprint beyond the safety margin."""
    landing_zone_radius = 3.0
    clearance_margin = 0.5

    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS, landing_zone_radius_m=landing_zone_radius, clearance_margin_m=clearance_margin)

    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.HIGH))

    for obstacle in placements:
        distance = math.hypot(obstacle.x, obstacle.y)

        required_clearance = (
            landing_zone_radius
            + obstacle.footprint_radius_m
            + clearance_margin
       )

        assert distance > required_clearance


def test_blocked_layout_has_geometric_overlap_with_landing_zone():
    """Blocked layouts contain at least one footprint-zone intersection."""
    landing_zone_radius = 3.0

    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS, landing_zone_radius_m=landing_zone_radius)

    placements = generator.generate(scenario(target_landing_status=TargetLandingStatus.BLOCKED))

    blocking_obstacles = [
        obstacle
        for obstacle in placements
        if math.hypot(obstacle.x, obstacle.y)
        <= (
            landing_zone_radius
            + obstacle.footprint_radius_m
       )
    ]

    assert len(blocking_obstacles) >= 1


def test_placement_contains_asset_and_footprint_information():
    """Placements retain their asset IDs and calibrated footprint radii."""
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    placements = generator.generate(scenario())

    for obstacle in placements:
        assert obstacle.asset_id in ASSET_FOOTPRINTS

        assert (obstacle.footprint_radius_m == ASSET_FOOTPRINTS[obstacle.asset_id])


def test_different_seeds_produce_different_layouts():
    """Changing the random seed changes the generated layout."""
    generator_a = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)

    generator_b = ObstaclePlacementGenerator(seed=1002, asset_footprints=ASSET_FOOTPRINTS)

    placements_a = generator_a.generate(scenario())
    placements_b = generator_b.generate(scenario())

    assert placements_a != placements_b
