"""
Record the state of the simulated drone during each experiment.

Telemetry is stored in CSV format for later reconstruction of the
vehicle and camera pose.
"""

# ============================================================
# Imports
# ============================================================
import csv


# ============================================================
# Record flight telemetry to CSV
# ============================================================
class FlightLogs:
    """Write timestamped vehicle state samples to a CSV file."""

    # ============================================================
    # Open the telemetry CSV and write its column names
    # ============================================================
    def __init__(self, path):
        """Create a CSV file for the drone's flight telemetry."""

        self.file = open(path, "w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.file)

        # Column order here must match the order of values written by record().
        self.writer.writerow(
            [
                "sim_time_sec",
                "sim_time_nanosec",
                "x",
                "y",
                "z",
                "qx",
                "qy",
                "qz",
                "qw",
                "vx",
                "vy",
                "vz",
                "mode",
                "armed",
                "landed",
            ]
        )

        self.last_timestamp = None

    # ============================================================
    # Save the latest vehicle state when its pose timestamp changes
    # ============================================================
    def record(self, vehicle, force=False):
        """Save the latest vehicle state when its pose timestamp changes."""

        # Use the pose message's simulator timestamp as the row identity.
        # Other fields contain their most recently received MAVROS values.
        stamp = vehicle.pose.header.stamp
        timestamp = (stamp.sec, stamp.nanosec)

        # Avoid recording the same telemetry sample repeatedly.
        # The force option lets important flight transitions write a row even
        # when no new pose timestamp has arrived.
        if timestamp == self.last_timestamp and not force:
            return False

        self.last_timestamp = timestamp
        position = vehicle.pose.pose.position
        orientation = vehicle.pose.pose.orientation
        velocity = vehicle.twist.twist.linear

        self.writer.writerow(
            [
                stamp.sec,
                stamp.nanosec,
                # Vehicle position in the MAVROS local frame.
                position.x,
                position.y,
                position.z,
                # Vehicle orientation quaternion in ROS order: x, y, z, w.
                orientation.x,
                orientation.y,
                orientation.z,
                orientation.w,
                # Vehicle linear velocity.
                velocity.x,
                velocity.y,
                velocity.z,
                # PX4/MAVROS state.
                vehicle.mode,
                vehicle.is_armed,
                vehicle.is_landed,
            ]
        )

        # Push buffered rows to the file during flight instead of waiting until
        # normal shutdown to write them.
        self.file.flush()

        return True

    # ============================================================
    # Close the telemetry CSV file
    # ============================================================
    def close(self):
        """Close the telemetry CSV file."""

        self.file.close()
