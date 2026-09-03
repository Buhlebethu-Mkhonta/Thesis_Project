"""
Module records the state of the simulated drone during each experiment.
Logs are stored in CSV format.
"""

import csv


class FlightLogs:
    """Write timestamped vehicle state samples to a CSV file."""

    def __init__(self, path):
        """Create a CSV file for the drone's flight data."""

        self.file = open(
            path,
            'w',
            newline='',
            encoding='utf-8'
        )

        self.writer = csv.writer(self.file)

        self.writer.writerow([
            'sim_time_sec',
            'sim_time_nanosec',
            'x',
            'y',
            'z',
            'vx',
            'vy',
            'vz',
            'mode',
            'armed',
            'landed'
        ])

        self.last_timestamp = None

    def record(self, vehicle, force=False):
        """Save the drone's latest state if it has a new timestamp."""

        stamp = vehicle.pose.header.stamp

        timestamp = (
            stamp.sec,
            stamp.nanosec
        )

        # Do not save the same telemetry sample more than once.
        if timestamp == self.last_timestamp and not force:
            return False

        self.last_timestamp = timestamp

        self.writer.writerow([
            stamp.sec,
            stamp.nanosec,

            # Current position.
            vehicle.pose.pose.position.x,
            vehicle.pose.pose.position.y,
            vehicle.altitude,

            # Current movement speed.
            vehicle.twist.twist.linear.x,
            vehicle.twist.twist.linear.y,
            vehicle.velocity.z,

            # Current PX4 state.
            vehicle.mode,
            vehicle.is_armed,
            vehicle.is_landed
        ])

        self.file.flush()

        return True

    def close(self):
        """Close the CSV file when logging is finished."""

        self.file.close()