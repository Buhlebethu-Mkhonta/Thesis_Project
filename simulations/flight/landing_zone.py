from dataclasses import dataclass
from enum import Enum

class LandingZoneStatus(Enum):
    """
    This class describes the current status of a landing zone
    """

    UNKNOWN = "UNKNOWN"
    CLEAR = "CLEAR"
    BLOCKED = "BLOCKED"

@dataclass
class LandingZone:
    """
    Represents the predefined landing zones
    """

    name:str
    x:float
    y:float
    radius: float
    status: LandingZoneStatus = LandingZoneStatus.UNKNOWN

    def mark_clear(self):
        """Markes the landing zone clear of no obstacles are found"""
        self.status = LandingZoneStatus.CLEAR

    def mark_blocked(self):
        """Marks landing zone as blocked if obstacles are detected"""
        self.status = LandingZoneStatus.BLOCKED

    def is_safe(self):
        """Returns true if the landing zone is considered to be safe for landing"""
        return self.status == LandingZoneStatus.CLEAR

