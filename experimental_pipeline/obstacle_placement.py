"""Generate reproducible obstacle positions for experimental scenarios."""

# ============================================================
# Imports
# ============================================================
from dataclasses import dataclass
import math
import random

from experimental_pipeline.asset_config import load_asset_footprints
from experimental_pipeline.scenario import Scenario, TargetLandingStatus


# ============================================================
# Store one obstacle placement
# ============================================================
@dataclass(frozen=True)
class ObstaclePlacement:
    """Store an obstacle's asset, footprint radius, and world position."""

    # Immutable records make layouts from different runs easy to compare.
    obstacle_id: str
    asset_id: str
    footprint_radius_m: float
    x: float
    y: float


# ============================================================
# Generate repeatable obstacle layouts
# ============================================================
class ObstaclePlacementGenerator:
    """Generate matching layouts from new instances with the same seed and inputs."""

    # ============================================================
    # Set the placement seed, dimensions, and obstacle footprints
    # ============================================================
    def __init__(
        self,
        seed,
        asset_footprints=None,
        landing_zone_radius_m=3.0,
        observation_width_m=20.0,
        observation_height_m=20.0,
        clearance_margin_m=0.5,
        takeoff_exclusion_radius_m=0.9,
    ):
        """Set a local random seed and placement dimensions, all in metres."""
        # A local generator keeps sampling repeatable without changing global random state.
        self.seed = seed
        self.rng = random.Random(seed)

        # Keep configuration order when cycling through obstacle assets.
        self.asset_footprints = asset_footprints if asset_footprints is not None else load_asset_footprints()
        self.asset_ids = tuple(self.asset_footprints)
        self.landing_zone_radius_m = landing_zone_radius_m
        self.observation_width_m = observation_width_m
        self.observation_height_m = observation_height_m
        self.clearance_margin_m = clearance_margin_m
        self.takeoff_exclusion_radius_m = takeoff_exclusion_radius_m

    # ============================================================
    # Generate a layout, advancing this instance's random sequence
    # ============================================================
    def generate(self, scenario: Scenario):
        """Generate a layout, advancing this instance's random sequence."""
        placements = []

        for index in range(scenario.obstacle_count):
            # Assign stable IDs and cycle evenly through the configured assets.
            obstacle_id = f"obstacle_{index + 1:03d}"
            asset_id = self.asset_ids[index % len(self.asset_ids)]
            footprint_radius_m = self.asset_footprints[asset_id]

            # Only the first obstacle blocks the zone; all others must clear it.
            if index == 0 and scenario.target_landing_status == TargetLandingStatus.BLOCKED:
                placement = self._generate_blocking_obstacle(obstacle_id, asset_id, footprint_radius_m)
            else:
                placement = self._generate_clear_position(obstacle_id, asset_id, footprint_radius_m)

            placements.append(placement)

        return placements

    # ============================================================
    # Place a landing-zone blocker without obstructing the drone takeoff area
    # ============================================================
    def _generate_blocking_obstacle(self, obstacle_id, asset_id, footprint_radius_m):
        """Place a landing-zone blocker without obstructing the drone takeoff area."""

        angle = self.rng.uniform(0.0, 2.0 * math.pi)

        minimum_center_distance = (
            self.takeoff_exclusion_radius_m + footprint_radius_m
        )

        maximum_center_distance = (
            self.landing_zone_radius_m + footprint_radius_m
        )

        radius = self.rng.uniform(
            minimum_center_distance,
            maximum_center_distance,
        )

        x = radius * math.cos(angle)
        y = radius * math.sin(angle)

        return ObstaclePlacement(
            obstacle_id,
            asset_id,
            footprint_radius_m,
            x,
            y,
        )

    # ============================================================
    # Sample until the entire obstacle footprint clears the protected zone
    # ============================================================
    def _generate_clear_position(self, obstacle_id, asset_id, footprint_radius_m):
        """Sample until the entire obstacle footprint clears the protected zone."""
        # The observation area is centered at the landing-zone origin, (0, 0).
        half_width = self.observation_width_m / 2.0
        half_height = self.observation_height_m / 2.0
        minimum_radius = self.landing_zone_radius_m + footprint_radius_m + self.clearance_margin_m

        # Retry rejected points. The configured area must contain valid positions.
        while True:
            x = self.rng.uniform(-half_width, half_width)
            y = self.rng.uniform(-half_height, half_height)

            # Strictly exceed the combined radii and safety margin.
            if math.hypot(x, y) > minimum_radius:
                return ObstaclePlacement(obstacle_id, asset_id, footprint_radius_m, x, y)
