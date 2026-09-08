#=====================================
#Generate reproducible obstacle positions for experimental scenarios
#=====================================
"""Generate reproducible obstacle positions for experimental scenarios."""

#=====================================
#Imports
#=====================================
from dataclasses import dataclass
import random
import math

from experimental_pipeline.scenario import (Scenario, TargetLandingStatus)

from experimental_pipeline.asset_config import (load_asset_footprints)


#=====================================
#The asset, size, and world position of one generated obstacle
#=====================================
# Keep each sampled placement as an immutable record that can be compared
# with another run to check whether the same layout was produced.
@dataclass(frozen=True)
class ObstaclePlacement:
    """The asset, size, and world position of one generated obstacle."""

    obstacle_id: str
    asset_id: str
    footprint_radius_m: float
    x: float
    y: float


#=====================================
#Generates deterministic obstacle positions for one run
#=====================================
class ObstaclePlacementGenerator:
    """
    Generates deterministic obstacle positions for one run.

    The same seed and scenario inputs must always produce
    the same obstacle layout.
    """

    #=====================================
    #Configure deterministic placement and landing-zone constraints
    #=====================================
    def __init__(self, seed, asset_footprints=None, landing_zone_radius_m=3.0, observation_width_m=20.0, observation_height_m=20.0, clearance_margin_m=0.5):
        """Configure deterministic placement and landing-zone constraints."""
        # Use an independent random-number generator so placement is repeatable
        # for a given seed and does not affect Python's global random state.
        self.seed = seed
        self.rng = random.Random(seed)

        # Preserve the configuration order because assets are assigned by
        # cycling through this sequence in generate().
        self.asset_footprints = (
            asset_footprints
            if asset_footprints is not None
            else load_asset_footprints())
        self.asset_ids = tuple(asset_footprints.keys())

        # These dimensions define the landing zone, the surrounding area in
        # which obstacles may appear, and the required safety buffer.
        self.landing_zone_radius_m = landing_zone_radius_m
        self.observation_width_m = observation_width_m
        self.observation_height_m = observation_height_m
        self.clearance_margin_m = clearance_margin_m

    #=====================================
    #Create all obstacle placements required by scenario
    #=====================================
    def generate(self, scenario: Scenario):
        """Create all obstacle placements required by ``scenario``."""

        # Build a new list for this call. Random samples come from the generator
        # state established by the constructor.
        placements = []

        for index in range(scenario.obstacle_count):
            # Give each obstacle a stable, one-based identifier such as
            # obstacle_001, obstacle_002, and so on.
            obstacle_id = f"obstacle_{index + 1:03d}"

            # Balanced deterministic assignment:
            # person, van, person, van, ...
            asset_id = self.asset_ids[index % len(self.asset_ids)]
            footprint_radius_m = self.asset_footprints[asset_id]

            # A BLOCKED scenario is guaranteed by putting the first obstacle
            # where its circular footprint intersects the landing zone.
            if (
                index == 0
                and scenario.target_landing_status
                == TargetLandingStatus.BLOCKED
           ):
                placement = self._generate_blocking_obstacle(obstacle_id=obstacle_id, asset_id=asset_id, footprint_radius_m=footprint_radius_m)
            else:
                # Every remaining obstacle must sit fully outside the landing
                # zone, including the configured clearance margin.
                placement = self._generate_clear_position(obstacle_id=obstacle_id, asset_id=asset_id, footprint_radius_m=footprint_radius_m)

            placements.append(placement)

        return placements

    #=====================================
    #Place one obstacle so its footprint intersects the landing zone
    #=====================================
    def _generate_blocking_obstacle(self, obstacle_id, asset_id, footprint_radius_m):
        """Place one obstacle so its footprint intersects the landing zone."""
        # Pick a direction from the landing-zone center in radians.
        angle = self.rng.uniform(0.0, 2.0 * math.pi)

        # If the centers are no farther apart than the sum of the two radii,
        # the obstacle footprint overlaps (or touches) the landing zone.
        maximum_center_distance = (
            self.landing_zone_radius_m
            + footprint_radius_m
       )

        # Select a center distance that guarantees that overlap.
        radius = self.rng.uniform(0.0, maximum_center_distance)

        # Convert the sampled polar coordinate into world-space x/y values.
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)

        return ObstaclePlacement(obstacle_id=obstacle_id, asset_id=asset_id, footprint_radius_m=footprint_radius_m, x=x, y=y)

    #=====================================
    #Sample a position whose footprint clears the protected landing zone
    #=====================================
    def _generate_clear_position(self, obstacle_id, asset_id, footprint_radius_m):
        """Sample a position whose footprint clears the protected landing zone."""
        # The observation area is centered at (0, 0), so its coordinate bounds
        # extend by half of each configured dimension in both directions.
        half_width = self.observation_width_m / 2.0
        half_height = self.observation_height_m / 2.0

        # The obstacle center must be farther away than the landing-zone radius,
        # its own footprint radius, and the additional safety margin combined.
        minimum_radius = (
            self.landing_zone_radius_m
            + footprint_radius_m
            + self.clearance_margin_m
       )

        # Rejection sampling: keep drawing points from the observation area
        # until one satisfies the required distance from the landing zone.
        # There is no fixed attempt limit here. The configured observation area
        # must contain positions that satisfy the clearance rule.
        while True:
            x = self.rng.uniform(-half_width, half_width)

            y = self.rng.uniform(-half_height, half_height)

            distance_from_center = math.hypot(x, y)

            # A strict comparison ensures the requested clearance is exceeded.
            if distance_from_center > minimum_radius:
                return ObstaclePlacement(obstacle_id=obstacle_id, asset_id=asset_id, footprint_radius_m=footprint_radius_m, x=x, y=y)
