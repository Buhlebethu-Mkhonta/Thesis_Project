"""
Module Records the state of the simulated drone during each experiment.
Logs will be kept in CSV Format
"""

import csv
import time

class FlightLogs:

    def __init__(self,path):
        """
        Create a CSV file to log the state of the drone during flight.
        """
        self.file = open(path, 'w', newline='') #opens file for writing 

        self.writer = csv.writer(self.file) # Creates a csv Writer.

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

    def record(self,vehicle):
        """"
        Record the current state of the drone to the CSV file.
        """

        self.writer.writerow([
            time.time(),
            #Position
            vehicle.pose.pose.position.x,
            vehicle.pose.pose.position.y,
            vehicle.altitude,

            #Velocity
            vehicle.twist.twist.linear.x,
            vehicle.twist.twist.linear.y,
            vehicle.vertical_velocity,

            #PX4 state
            vehicle.mode,   
            vehicle.armed,
            vehicle.landed
        ])

        self.file.flush() #Write data to disk immediately to avoid data loss in case of crash or power loss.

    def close(self):
        """
        Close the CSV file.
        """
        self.file.close()