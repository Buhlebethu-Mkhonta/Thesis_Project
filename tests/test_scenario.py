import pytest

from experimental_pipeline.scenario import (
    Scenario,
    VisualCondition,
    ObstacleDensity,
    TargetLandingStatus,
)


@pytest.mark.parametrize(
    "density, expected_count",
    [
        (ObstacleDensity.LOW, 3),
        (ObstacleDensity.MEDIUM, 6),
        (ObstacleDensity.HIGH, 9),
    ],
)
def test_obstacle_density_maps_to_correct_count(
    density,
    expected_count,
):
    scenario = Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=density,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    assert scenario.obstacle_count == expected_count


def test_scenario_id_is_generated_correctly():
    scenario = Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    assert scenario.scenario_id == "nominal_low_clear"