#=====================================
#Define the controlled conditions that make up an experiment scenario
#=====================================
"""Define the controlled conditions that make up an experiment scenario."""

#=====================================
#Imports
#=====================================
from dataclasses import dataclass
from enum import Enum

#=====================================
#Supported lighting and visibility conditions
#=====================================
# String enums provide named choices in Python while keeping readable
# values for scenario IDs and saved metadata.
class VisualCondition(str, Enum):
    """Enum for visual conditions."""
    NOMINAL = "nominal"
    REDUCED_VISIBILITY = "reduced_visibility"
    LOW_LIGHT = "low_light"

#=====================================
#Supported obstacle density levels
#=====================================
class ObstacleDensity(str, Enum):
    """Enum for obstacle densities."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

#=====================================
#Supported landing zone states
#=====================================
class TargetLandingStatus(str, Enum):
    """Enum for target landing statuses."""
    CLEAR = "clear"
    BLOCKED = "blocked"

#=====================================
#Number of obstacles for each density level
#=====================================
# Translate the density choice into a fixed count so every run with that
# density requests the same number of obstacles.
OBSTACLE_COUNTS = {
    ObstacleDensity.LOW: 3,
    ObstacleDensity.MEDIUM: 6,
    ObstacleDensity.HIGH: 9,
}

#=====================================
#Settings that define one experiment scenario
#=====================================
# The dataclass creates the constructor and equality comparison. Freezing
# its fields prevents scenario settings from being reassigned after creation.
@dataclass(frozen=True)
class Scenario:
    """
    Defines one experimental scenario.
    It describes the controlled experimental conditions. It does
    not describe a specific execution of that scenario
    """

    visual_condition: VisualCondition
    obstacle_density: ObstacleDensity
    target_landing_status: TargetLandingStatus

    #=====================================
    #Return the number of obstacles assigned to this density level
    #=====================================
    @property
    def obstacle_count(self):
        """Return the number of obstacles assigned to this density level."""
        # This property is calculated from the density rather than stored twice.
        return OBSTACLE_COUNTS[self.obstacle_density]

    #=====================================
    #Returns a unique identifier for the scenario
    #=====================================
    @property
    def scenario_id(self):
        """Returns a unique identifier for the scenario."""
        # Join the three controlled conditions, for example nominal_low_clear.
        # The seed and run ID are added elsewhere to identify a particular execution.
        return f"{self.visual_condition.value}_{self.obstacle_density.value}_{self.target_landing_status.value}"
