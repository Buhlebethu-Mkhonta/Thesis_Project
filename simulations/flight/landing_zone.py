"""Represent a candidate landing zone and its current safety assessment."""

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
        """Mark the landing zone clear when no obstacles are found."""
        self.status = LandingZoneStatus.CLEAR

    def mark_blocked(self):
        """Mark the landing zone blocked when obstacles are detected."""
        self.status = LandingZoneStatus.BLOCKED

    def is_safe(self):
        """Return whether the landing zone is currently safe for landing."""
        return self.status == LandingZoneStatus.CLEAR
