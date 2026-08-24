from dataclass import dataclass

@dataclass
class FlightConfig:

    target_altitude: float = 10 #Target altitude in meters
    altitude_tolerance: float = 0.5 #Tolerance for altitude in meters

    stabilization_time: float = 5.0 #Time in seconds to stabilize at target altitude

    takeoff_timeout: float = 60.0 #Timeout in seconds for takeoff
    landing_timeout: float = 60.0 #Timeout in seconds for landing

    log_interval: float = 0.05 #Interval in seconds for logging flight data