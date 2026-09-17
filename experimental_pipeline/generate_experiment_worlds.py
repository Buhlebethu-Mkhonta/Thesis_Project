"""Generate the complete frozen 54-world thesis experiment matrix."""

from experimental_pipeline.scenario import (
    Scenario,
    VisualCondition,
    ObstacleDensity,
    TargetLandingStatus,
)
from experimental_pipeline.world_generator import generate_world


SEEDS = (1001, 1002, 1003)


def main():
    generated = []

    for visual_condition in VisualCondition:
        for obstacle_density in ObstacleDensity:
            for landing_status in TargetLandingStatus:

                scenario = Scenario(
                    visual_condition=visual_condition,
                    obstacle_density=obstacle_density,
                    target_landing_status=landing_status,
                )

                for seed in SEEDS:
                    path = generate_world(
                        scenario=scenario,
                        seed=seed,
                    )

                    generated.append(path)
                    print(path)

    print()
    print("=" * 70)
    print(f"Generated worlds: {len(generated)}")
    print("Expected worlds: 54")
    print("=" * 70)

    if len(generated) != 54:
        raise RuntimeError(
            f"Expected 54 generated worlds, got {len(generated)}"
        )


if __name__ == "__main__":
    main()
