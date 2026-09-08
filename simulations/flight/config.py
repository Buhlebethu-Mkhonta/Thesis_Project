#=====================================
#Central configuration values for the emergency-landing flight sequence
#=====================================
"""Central configuration values for the emergency-landing flight sequence."""

#=====================================
#Imports
#=====================================
from dataclasses import dataclass


#=====================================
#Flight height, timing, and recording settings
#=====================================
@dataclass
class FlightConfig:
    """Collect target, timeout, stabilization, and logging flight settings."""

    #=====================================
    #Takeoff height and allowed height error
    #=====================================
    # Height the drone should reach, in metres.
    target_altitude: float = 20
    # How close the drone must be to the target height, in metres.
    # Takeoff succeeds when the measured height is within this distance
    # of the target; exact floating-point equality is not required.
    altitude_tolerance: float = 0.5

    #=====================================
    #Hover duration and flight time limits
    #=====================================
    # Time the drone must stay steady at the target height.
    # This is a fixed waiting period after reaching the target height.
    # The controller continues processing incoming ROS messages during it.
    stabilization_time: float = 5.0

    # Longest time allowed for takeoff.
    takeoff_timeout: float = 60.0

    # Longest time allowed for landing.
    landing_timeout: float = 60.0

    #=====================================
    #Flight telemetry recording interval
    #=====================================
    # Time between saved flight records.
    # This setting is currently not read by FlightLogs or the controller.
    # Actual saved rows are controlled by pose timestamps and controller calls.
    log_interval: float = 0.05

    #=====================================
    #Minimum height for detector evaluation
    #=====================================
    # Stop detector evaluation below this height, in metres.
    evaluation_min_altitude: float = 5.0
