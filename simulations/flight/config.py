from dataclasses import dataclass


# Keep the flight settings in one place.
@dataclass
class FlightConfig:

    # Height the drone should reach, in metres.
    target_altitude: float = 10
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
