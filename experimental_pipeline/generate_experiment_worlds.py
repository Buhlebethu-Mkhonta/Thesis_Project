"""Generate the complete frozen 54-world thesis experiment matrix."""

# ============================================================
# Imports
# ============================================================
from experimental_pipeline.scenario import Scenario, VisualCondition, ObstacleDensity, TargetLandingStatus
from experimental_pipeline.world_generator import generate_world


# ============================================================
# Fixed seeds for repeatable world generation
# ============================================================
# Frozen experiment seeds
SEEDS = (1001, 1002, 1003)


# ============================================================
# Generate the complete experimental world matrix
# ============================================================
def main():
    """Write the 54 worlds covering every configured condition and seed."""
    generated = []

    # Reuse the same seeds across every condition to make scenario comparisons repeatable.
    for visual_condition in VisualCondition:
        for obstacle_density in ObstacleDensity:
            for landing_status in TargetLandingStatus:
                scenario = Scenario(
                    visual_condition=visual_condition,
                    obstacle_density=obstacle_density,
                    target_landing_status=landing_status,
                )

                for seed in SEEDS:
                    path = generate_world(scenario=scenario, seed=seed)

                    generated.append(path)
                    print(path)

    print()
    print("=" * 70)
    print(f"Generated worlds: {len(generated)}")
    print("Expected worlds: 54")
    print("=" * 70)

    # The frozen plan contains 3 visibility levels x 3 densities x 2 statuses x 3 seeds.
    if len(generated) != 54:
        raise RuntimeError(f"Expected 54 generated worlds, got {len(generated)}")


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
