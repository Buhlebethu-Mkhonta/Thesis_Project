"""Define the controlled conditions that make up an experiment scenario."""

# ============================================================
# Imports
# ============================================================
from dataclasses import dataclass
from enum import Enum


# ============================================================
# Supported visual conditions
# ============================================================
# String enums provide named choices while preserving readable metadata values.
class VisualCondition(str, Enum):
    """Enum for visual conditions."""

    NOMINAL = "nominal"
    REDUCED_VISIBILITY = "reduced_visibility"
    LOW_LIGHT = "low_light"


# ============================================================
# Supported obstacle densities
# ============================================================
class ObstacleDensity(str, Enum):
    """Enum for obstacle densities."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# ============================================================
# Supported landing-zone states
# ============================================================
class TargetLandingStatus(str, Enum):
    """Enum for target landing statuses."""

    CLEAR = "clear"
    BLOCKED = "blocked"


# ============================================================
# Obstacle counts for each density level
# ============================================================
# Number of obstacles for each density level
# Translate the density choice into a fixed count so every run with that
# density requests the same number of obstacles.
OBSTACLE_COUNTS = {ObstacleDensity.LOW: 3, ObstacleDensity.MEDIUM: 6, ObstacleDensity.HIGH: 9}


# ============================================================
# Describe one experimental scenario
# ============================================================
# Frozen dataclass fields prevent a scenario from changing after creation.
@dataclass(frozen=True)
class Scenario:
    """Describe controlled conditions, shared by repeated executions of a scenario.

    A separate seed and run ID identify each execution.
    """

    visual_condition: VisualCondition
    obstacle_density: ObstacleDensity
    target_landing_status: TargetLandingStatus

    # ============================================================
    # Return the number of obstacles assigned to this density level
    # ============================================================
    @property
    def obstacle_count(self):
        """Return the number of obstacles assigned to this density level."""
        # This property is calculated from the density rather than stored twice.
        return OBSTACLE_COUNTS[self.obstacle_density]

    # ============================================================
    # Build the scenario identifier from its controlled conditions
    # ============================================================
    @property
    def scenario_id(self):
        """Returns a unique identifier for the scenario."""
        # Join the three controlled conditions, for example nominal_low_clear.
        # The seed and run ID are added elsewhere to identify a particular execution.
        return f"{self.visual_condition.value}_{self.obstacle_density.value}_{self.target_landing_status.value}"
