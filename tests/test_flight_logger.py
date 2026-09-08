#=====================================
#Tests for experiment flight telemetry recording
#=====================================
"""Tests for experiment flight telemetry recording."""

#=====================================
#Imports
#=====================================
import csv
from types import SimpleNamespace

from simulations.flight.logger import FlightLogs


#=====================================
#Create a minimal fake vehicle containing recorded telemetry fields
#=====================================
def make_vehicle():
    """Create a minimal fake vehicle containing recorded telemetry fields."""

    # SimpleNamespace provides the same nested attributes that the logger
    # reads from ROS messages, without starting ROS or a simulator.
    stamp = SimpleNamespace(
        sec=123,
        nanosec=456789
    )

    position = SimpleNamespace(
        x=1.25,
        y=-2.50,
        z=19.75
    )

    orientation = SimpleNamespace(
        x=0.10,
        y=0.20,
        z=0.30,
        w=0.90
    )

    pose = SimpleNamespace(
        header=SimpleNamespace(
            stamp=stamp
        ),
        pose=SimpleNamespace(
            position=position,
            orientation=orientation
        )
    )

    linear_velocity = SimpleNamespace(
        x=0.40,
        y=-0.50,
        z=-1.20
    )

    twist = SimpleNamespace(
        twist=SimpleNamespace(
            linear=linear_velocity
        )
    )

    return SimpleNamespace(
        pose=pose,
        twist=twist,
        mode="AUTO.LAND",
        is_armed=True,
        is_landed=False
    )


#=====================================
#Test: Telemetry must contain position, quaternion, velocity and flight state
#=====================================
def test_flight_logger_records_pose_orientation_and_velocity(tmp_path):
    """Telemetry must contain position, quaternion, velocity and flight state."""

    # Write one known vehicle state, reopen the CSV, and compare the header
    # and values so column ordering and serialization are both checked.
    output_path = tmp_path / "flight.csv"

    logger = FlightLogs(output_path)

    vehicle = make_vehicle()

    recorded = logger.record(vehicle)

    logger.close()

    assert recorded is True

    with output_path.open(
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        reader = csv.DictReader(file)

        rows = list(reader)


    assert reader.fieldnames == [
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

    assert len(rows) == 1

    row = rows[0]

    assert row["sim_time_sec"] == "123"
    assert row["sim_time_nanosec"] == "456789"

    assert float(row["x"]) == 1.25
    assert float(row["y"]) == -2.50
    assert float(row["z"]) == 19.75

    assert float(row["qx"]) == 0.10
    assert float(row["qy"]) == 0.20
    assert float(row["qz"]) == 0.30
    assert float(row["qw"]) == 0.90

    assert float(row["vx"]) == 0.40
    assert float(row["vy"]) == -0.50
    assert float(row["vz"]) == -1.20

    assert row["mode"] == "AUTO.LAND"
    assert row["armed"] == "True"
    assert row["landed"] == "False"


#=====================================
#Test: The same vehicle pose timestamp must not be recorded twice
#=====================================
def test_flight_logger_ignores_duplicate_timestamp(tmp_path):
    """The same vehicle pose timestamp must not be recorded twice."""

    # Record the exact same pose twice and inspect the file to check that
    # the second call returns False without adding another row.
    output_path = tmp_path / "flight.csv"

    logger = FlightLogs(output_path)

    vehicle = make_vehicle()

    first_record = logger.record(vehicle)
    second_record = logger.record(vehicle)

    logger.close()

    assert first_record is True
    assert second_record is False

    with output_path.open(
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        rows = list(
            csv.DictReader(file)
        )

    assert len(rows) == 1