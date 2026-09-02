from dataclasses import dataclass
import random
import math

from experimental_pipeline.scenario import (
    ObstacleDensity,
    TargetLandingStatus,
)


@dataclass(frozen=True)
class ObstaclePlacement:
    obstacle_id: str
    x: float
    y: float


class ObstaclePlacementGenerator:
    """
    Generates deterministic obstacle positions for one run.

    The same seed and scenario inputs must always produce
    the same obstacle layout.
    """

    def __init__(
        self,
        seed,
        landing_zone_radius_m=3.0,
        observation_width_m=20.0,
        observation_height_m=20.0,
        clearance_margin_m=0.5,
    ):
        self.seed = seed
        self.rng = random.Random(seed)

        self.landing_zone_radius_m = landing_zone_radius_m
        self.observation_width_m = observation_width_m
        self.observation_height_m = observation_height_m
        self.clearance_margin_m = clearance_margin_m

    def generate(
        self,
        obstacle_density,
        target_landing_status,
    ):
        obstacle_count = self._obstacle_count(
            obstacle_density
        )

        placements = []

        if target_landing_status == TargetLandingStatus.BLOCKED:
            placements.append(
                self._generate_blocking_obstacle(
                    obstacle_id="obstacle_001"
                )
            )

        while len(placements) < obstacle_count:
            obstacle_id = (
                f"obstacle_{len(placements) + 1:03d}"
            )

            placement = self._generate_clear_position(
                obstacle_id=obstacle_id
            )

            placements.append(placement)

        return placements

    def _obstacle_count(self, density):
        counts = {
            ObstacleDensity.LOW: 3,
            ObstacleDensity.MEDIUM: 6,
            ObstacleDensity.HIGH: 9,
        }

        return counts[density]

    def _generate_blocking_obstacle(self, obstacle_id):
        angle = self.rng.uniform(
            0.0,
            2.0 * math.pi,
        )

        radius = self.rng.uniform(
            0.0,
            self.landing_zone_radius_m,
        )

        x = radius * math.cos(angle)
        y = radius * math.sin(angle)

        return ObstaclePlacement(
            obstacle_id=obstacle_id,
            x=x,
            y=y,
        )

    def _generate_clear_position(self, obstacle_id):
        half_width = self.observation_width_m / 2.0
        half_height = self.observation_height_m / 2.0

        minimum_radius = (
            self.landing_zone_radius_m
            + self.clearance_margin_m
        )

        while True:
            x = self.rng.uniform(
                -half_width,
                half_width,
            )

            y = self.rng.uniform(
                -half_height,
                half_height,
            )

            distance_from_center = math.hypot(
                x,
                y,
            )

            if distance_from_center > minimum_radius:
                return ObstaclePlacement(
                    obstacle_id=obstacle_id,
                    x=x,
                    y=y,
                )