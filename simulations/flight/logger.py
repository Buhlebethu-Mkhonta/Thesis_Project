"""
Module Records the state of the simulated drone during each experiment.
Logs will be kept in CSV Format
"""

import csv  # Used to save the flight data in a CSV file.
import time  # Used to add the current time to each record.


# Save the drone's flight data while the test is running.
class FlightLogs:

    def __init__(self, path):
        """Create a CSV file for the drone's flight data."""
        # Open a new file that we can write flight data into.
        self.file = open(path, 'w', newline='')

        # Create the tool that writes rows into the CSV file.
        self.writer = csv.writer(self.file)

        # Add labels so each column in the file is easy to understand.
        self.writer.writerow([
            'timestamp',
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

    def record(self, vehicle):
        """Save the drone's current state as one row in the CSV file."""

        # Write the latest position, movement, and PX4 state.
        self.writer.writerow([
            time.time(),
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

        # Save the row now so it is not lost if the program stops.
        self.file.flush()

    def close(self):
        """Close the CSV file when logging is finished."""
        # Release the file after we are done writing to it.
        self.file.close()
