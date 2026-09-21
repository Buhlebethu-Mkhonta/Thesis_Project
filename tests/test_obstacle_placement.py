"""Tests for deterministic, density-aware, and geometrically valid placement."""

# ============================================================
# Imports
# ============================================================
import math

from experimental_pipeline.obstacle_placement import ObstaclePlacementGenerator

from experimental_pipeline.scenario import Scenario, VisualCondition, ObstacleDensity, TargetLandingStatus


# ============================================================
# Shared test values
# ============================================================
ASSET_FOOTPRINTS = {"person_01": 0.43, "van_01": 3.08}


# ============================================================
# Build a nominal scenario with optional density and landing status
# ============================================================
def scenario(obstacle_density=ObstacleDensity.LOW, target_landing_status=TargetLandingStatus.CLEAR):
    """Build a nominal scenario with optional density and landing status."""
    # Hold visibility constant so each placement test can choose density
    # and landing status without repeating the full scenario constructor.
    return Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=obstacle_density,
        target_landing_status=target_landing_status,
    )


# ============================================================
# Test: Omitted footprints use the loaded defaults
# ============================================================
def test_default_footprints_are_used_when_omitted(monkeypatch):
    """Loaded defaults supply both asset IDs and footprint radii."""
    monkeypatch.setattr("experimental_pipeline.obstacle_placement.load_asset_footprints", lambda: ASSET_FOOTPRINTS)
    generator = ObstaclePlacementGenerator(seed=1001)

    # Defaults and an explicit mapping must produce the same seeded layout.
    expected = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    assert generator.generate(scenario()) == expected.generate(scenario())


# ============================================================
# Test: Equal seeds and settings produce identical obstacle placements
# ============================================================
def test_same_seed_produces_same_layout():
    """Equal seeds and settings produce identical obstacle placements."""
    # Use separate generator instances to restart the random sequence.
    # Calling one instance twice would advance its random state.
    generator_a = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    generator_b = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    placements_a = generator_a.generate(scenario())
    placements_b = generator_b.generate(scenario())

    assert placements_a == placements_b


# ============================================================
# Test: Low-density scenarios contain three obstacles
# ============================================================
def test_low_density_generates_three_obstacles():
    """Low-density scenarios contain three obstacles."""
    # Use the helper's default low density and count the returned placements.
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    placements = generator.generate(scenario())

    assert len(placements) == 3


# ============================================================
# Test: Medium-density scenarios contain six obstacles
# ============================================================
def test_medium_density_generates_six_obstacles():
    """Medium-density scenarios contain six obstacles."""
    # Change only the density choice so the count checks the scenario mapping.
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.MEDIUM))

    assert len(placements) == 6


# ============================================================
# Test: High-density scenarios contain nine obstacles
# ============================================================
def test_high_density_generates_nine_obstacles():
    """High-density scenarios contain nine obstacles."""
    # Request the largest configured density and check the complete result list.
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.HIGH))

    assert len(placements) == 9


# ============================================================
# Test: Medium density completes three cycles through the configured assets
# ============================================================
def test_medium_density_uses_balanced_asset_assignment():
    """Medium density completes three cycles through the configured assets."""
    # Inspect the ordered asset IDs: six obstacles should complete three
    # cycles through the person and vehicle entries.
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.MEDIUM))
    asset_ids = [placement.asset_id for placement in placements]

    assert asset_ids == ["person_01", "van_01", "person_01", "van_01", "person_01", "van_01"]


# ============================================================
# Test: High density alternates assets, with five people and four vehicles
# ============================================================
def test_high_density_uses_balanced_asset_assignment():
    """High density alternates assets, with five people and four vehicles."""
    # Nine assignments leave one extra instance of the first configured
    # asset, while preserving the alternating order.
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.HIGH))
    asset_ids = [placement.asset_id for placement in placements]

    assert asset_ids == [
        "person_01",
        "van_01",
        "person_01",
        "van_01",
        "person_01",
        "van_01",
        "person_01",
        "van_01",
        "person_01",
    ]


# ============================================================
# Test: Clear layouts keep every full footprint beyond the safety margin
# ============================================================
def test_clear_layout_respects_obstacle_footprints():
    """Clear layouts keep every full footprint beyond the safety margin."""
    # Measure from the landing-zone centre to each obstacle centre. The
    # required distance includes both radii and the extra clearance margin.
    landing_zone_radius = 3.0
    clearance_margin = 0.5

    generator = ObstaclePlacementGenerator(
        seed=1001,
        asset_footprints=ASSET_FOOTPRINTS,
        landing_zone_radius_m=landing_zone_radius,
        clearance_margin_m=clearance_margin,
    )

    placements = generator.generate(scenario(obstacle_density=ObstacleDensity.HIGH))

    for obstacle in placements:
        distance = math.hypot(obstacle.x, obstacle.y)
        required_clearance = landing_zone_radius + obstacle.footprint_radius_m + clearance_margin

        assert distance > required_clearance


# ============================================================
# Test: Blocked layouts contain at least one footprint-zone intersection
# ============================================================
def test_blocked_layout_has_geometric_overlap_with_landing_zone():
    """Blocked layouts contain at least one footprint-zone intersection."""
    # Two circular footprints overlap or touch when the distance between
    # their centres is no greater than the sum of their radii.
    landing_zone_radius = 3.0

    generator = ObstaclePlacementGenerator(
        seed=1001, asset_footprints=ASSET_FOOTPRINTS, landing_zone_radius_m=landing_zone_radius
    )

    placements = generator.generate(scenario(target_landing_status=TargetLandingStatus.BLOCKED))

    blocking_obstacles = [
        obstacle
        for obstacle in placements
        if math.hypot(obstacle.x, obstacle.y) <= (landing_zone_radius + obstacle.footprint_radius_m)
    ]

    assert len(blocking_obstacles) >= 1

# ============================================================
# Test: Blocked layouts keep the takeoff area unobstructed
# ============================================================
def test_blocked_layout_preserves_takeoff_exclusion_area():
    """The blocking obstacle must not overlap the drone takeoff area."""

    takeoff_exclusion_radius = 0.9

    generator = ObstaclePlacementGenerator(
        seed=1001,
        asset_footprints=ASSET_FOOTPRINTS,
        landing_zone_radius_m=3.0,
        takeoff_exclusion_radius_m=takeoff_exclusion_radius,
    )

    placements = generator.generate(
        scenario(target_landing_status=TargetLandingStatus.BLOCKED)
    )

    blocking_obstacle = placements[0]

    distance = math.hypot(
        blocking_obstacle.x,
        blocking_obstacle.y,
    )

    minimum_safe_distance = (
        takeoff_exclusion_radius
        + blocking_obstacle.footprint_radius_m
    )

    assert distance >= minimum_safe_distance


# ============================================================
# Test: Placements retain their asset IDs and calibrated footprint radii
# ============================================================
def test_placement_contains_asset_and_footprint_information():
    """Placements retain their asset IDs and calibrated footprint radii."""
    # Compare every placement with the input mapping to check that the
    # selected mesh identity and its radius remain associated.
    generator = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    placements = generator.generate(scenario())

    for obstacle in placements:
        assert obstacle.asset_id in ASSET_FOOTPRINTS

        assert obstacle.footprint_radius_m == ASSET_FOOTPRINTS[obstacle.asset_id]


# ============================================================
# Test: Changing the random seed changes the generated layout
# ============================================================
def test_different_seeds_produce_different_layouts():
    """Changing the random seed changes the generated layout."""
    # Keep scenario settings equal and vary only the generators' seeds
    # before comparing the resulting placement records.
    generator_a = ObstaclePlacementGenerator(seed=1001, asset_footprints=ASSET_FOOTPRINTS)
    generator_b = ObstaclePlacementGenerator(seed=1002, asset_footprints=ASSET_FOOTPRINTS)
    placements_a = generator_a.generate(scenario())
    placements_b = generator_b.generate(scenario())

    assert placements_a != placements_b
