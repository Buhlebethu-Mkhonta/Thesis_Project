import math

from experimental_pipeline.obstacle_placement import (
    ObstaclePlacementGenerator,
)

from experimental_pipeline.scenario import (
    ObstacleDensity,
    TargetLandingStatus,
)


def test_same_seed_produces_same_layout():
    generator_a = ObstaclePlacementGenerator(seed=1001)
    generator_b = ObstaclePlacementGenerator(seed=1001)

    placements_a = generator_a.generate(
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    placements_b = generator_b.generate(
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    assert placements_a == placements_b


def test_low_density_generates_three_obstacles():
    generator = ObstaclePlacementGenerator(seed=1001)

    placements = generator.generate(
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    assert len(placements) == 3


def test_clear_layout_has_no_obstacle_inside_landing_zone():
    landing_zone_radius = 3.0

    generator = ObstaclePlacementGenerator(
        seed=1001,
        landing_zone_radius_m=landing_zone_radius,
    )

    placements = generator.generate(
        obstacle_density=ObstacleDensity.HIGH,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    for obstacle in placements:
        distance = math.hypot(
            obstacle.x,
            obstacle.y,
        )

        assert distance > landing_zone_radius


def test_blocked_layout_has_obstacle_inside_landing_zone():
    landing_zone_radius = 3.0

    generator = ObstaclePlacementGenerator(
        seed=1001,
        landing_zone_radius_m=landing_zone_radius,
    )

    placements = generator.generate(
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.BLOCKED,
    )

    inside_zone = [
        obstacle
        for obstacle in placements
        if math.hypot(
            obstacle.x,
            obstacle.y,
        ) <= landing_zone_radius
    ]

    assert len(inside_zone) >= 1