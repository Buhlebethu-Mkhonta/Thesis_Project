from dataclasses import dataclass
from enum import Enum

class VisualCondition(str, Enum):
    """Enum for visual conditions."""
    NOMINAL = "nominal"
    REDUCED_VISIBILITY = "reduced_visibility"
    LOW_LIGHT = "low_light"

class ObstacleDensity(str, Enum):
    """Enum for obstacle densities."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class TargetLandingStatus(str, Enum):
    """Enum for target landing statuses."""
    CLEAR = "clear"
    BLOCKED = "obstructed"

OBSTACLE_COUNTS = {
    ObstacleDensity.LOW: 3,
    ObstacleDensity.MEDIUM: 6,
    ObstacleDensity.HIGH: 9, 
}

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

    @property
    def obstacle_count(self):
        return OBSTACLE_COUNTS[self.obstacle_density]

    @property
    def scenario_id(self):
        """Returns a unique identifier for the scenario."""
        return f"{self.visual_condition.value}_{self.obstacle_density.value}_{self.target_landing_status.value}"

    