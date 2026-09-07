"""
Record the state of the simulated drone during each experiment.

Telemetry is stored in CSV format for later reconstruction of the
vehicle and camera pose.
"""

import csv


class FlightLogs:
    """Write timestamped vehicle state samples to a CSV file."""

    def __init__(self,path):
        """Create a CSV file for the drone's flight telemetry."""

        self.file = open(
            path,
            "w",
            newline="",
            encoding="utf-8"
        )

        self.writer = csv.writer(self.file)

        self.writer.writerow([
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
        ])

        self.last_timestamp = None


    def record(self,vehicle,force=False):
        """Save the latest vehicle state when its pose timestamp changes."""

        stamp = vehicle.pose.header.stamp

        timestamp = (
            stamp.sec,
            stamp.nanosec
        )

        # Avoid recording the same telemetry sample repeatedly.
        if timestamp == self.last_timestamp and not force:
            return False

        self.last_timestamp = timestamp

        position = vehicle.pose.pose.position
        orientation = vehicle.pose.pose.orientation
        velocity = vehicle.twist.twist.linear

        self.writer.writerow([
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
        ])

        self.file.flush()

        return True


    def close(self):
        """Close the telemetry CSV file."""

        self.file.close()