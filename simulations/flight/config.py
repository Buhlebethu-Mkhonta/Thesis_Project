"""Central configuration values for the emergency-landing flight sequence."""

# ============================================================
# Imports
# ============================================================
from dataclasses import dataclass


# ============================================================
# Flight heights, timeouts, and logging settings
# ============================================================
@dataclass
class FlightConfig:
    """Collect target, timeout, stabilization, and logging flight settings."""

    # Height the drone should reach, in metres.
    target_altitude: float = 20

    # How close the drone must be to the target height, in metres.
    altitude_tolerance: float = 0.5

    # Time the drone must stay steady at the target height.
    stabilization_time: float = 5.0

    # Longest time allowed for takeoff.
    takeoff_timeout: float = 60.0

    # Longest time allowed for landing.
    landing_timeout: float = 60.0

    # Time between saved flight records.
    log_interval: float = 0.05

    # Lowest altitude used for detector evaluation
    evaluation_min_altitude: float = 5.0
