"""Record the Gazebo-world pose of the simulated drone."""

import argparse
import csv
import signal
import subprocess
from pathlib import Path


class PoseStreamParser:
    """Parse Gazebo Pose_V text output for one named model."""

    def __init__(self, target_name):
        """Initialize parser state."""

        self.target_name = target_name

        # Timestamp from the current Pose_V message.
        self.current_sec = None
        self.current_nanosec = None

        self.in_header = False
        self.in_stamp = False

        # Current pose block state.
        self.in_pose = False
        self.pose_depth = 0

        self.in_position = False
        self.in_orientation = False

        self.pose_name = None

        self.position = {}
        self.orientation = {}

        # Diagnostic count.
        self.missing_timestamp_count = 0


    def _reset_pose(self):
        """Reset state for a new pose block."""

        self.pose_name = None

        # Gazebo protobuf text omits fields whose value is zero.
        # Therefore omitted translation components mean 0.0.
        self.position = {
            "x": 0.0,
            "y": 0.0,
            "z": 0.0,
        }

        # Identity quaternion is the protobuf default.
        self.orientation = {
            "x": 0.0,
            "y": 0.0,
            "z": 0.0,
            "w": 1.0,
        }


    def parse_line(self, line):
        """
        Parse one line from ``gz topic -e``.

        Returns a completed target-model pose dictionary,
        or None when no usable target pose has completed.
        """

        stripped = line.strip()


        # =========================================================
        # New Pose_V message header
        # =========================================================

        if stripped == "header {":

            self.in_header = True
            self.in_stamp = False

            # Never reuse a timestamp from a previous message.
            self.current_sec = None
            self.current_nanosec = None

            return None


        # =========================================================
        # Header parsing
        # =========================================================

        if self.in_header:

            if stripped == "stamp {":

                self.in_stamp = True

                return None


            if self.in_stamp:

                if stripped.startswith("sec:"):

                    self.current_sec = int(
                        stripped.split(
                            ":",
                            1,
                        )[1].strip()
                    )

                    return None


                if stripped.startswith("nsec:"):

                    self.current_nanosec = int(
                        stripped.split(
                            ":",
                            1,
                        )[1].strip()
                    )

                    return None


                if stripped == "}":

                    self.in_stamp = False

                    return None


            if stripped == "}":

                self.in_header = False

                return None


        # =========================================================
        # Start of pose
        # =========================================================

        if (
            not self.in_pose
            and stripped == "pose {"
        ):

            self.in_pose = True
            self.pose_depth = 1

            self.in_position = False
            self.in_orientation = False

            self._reset_pose()

            return None


        if not self.in_pose:

            return None


        # =========================================================
        # Pose name
        # =========================================================

        if stripped.startswith("name:"):

            self.pose_name = (
                stripped
                .split(
                    ":",
                    1,
                )[1]
                .strip()
                .strip('"')
            )

            return None


        # =========================================================
        # Position block
        # =========================================================

        if stripped == "position {":

            self.in_position = True
            self.pose_depth += 1

            return None


        if self.in_position:

            if stripped.startswith("x:"):

                self.position["x"] = float(
                    stripped.split(
                        ":",
                        1,
                    )[1].strip()
                )

                return None


            if stripped.startswith("y:"):

                self.position["y"] = float(
                    stripped.split(
                        ":",
                        1,
                    )[1].strip()
                )

                return None


            if stripped.startswith("z:"):

                self.position["z"] = float(
                    stripped.split(
                        ":",
                        1,
                    )[1].strip()
                )

                return None


            if stripped == "}":

                self.in_position = False
                self.pose_depth -= 1

                return None


        # =========================================================
        # Orientation block
        # =========================================================

        if stripped == "orientation {":

            self.in_orientation = True
            self.pose_depth += 1

            return None


        if self.in_orientation:

            if stripped.startswith("x:"):

                self.orientation["x"] = float(
                    stripped.split(
                        ":",
                        1,
                    )[1].strip()
                )

                return None


            if stripped.startswith("y:"):

                self.orientation["y"] = float(
                    stripped.split(
                        ":",
                        1,
                    )[1].strip()
                )

                return None


            if stripped.startswith("z:"):

                self.orientation["z"] = float(
                    stripped.split(
                        ":",
                        1,
                    )[1].strip()
                )

                return None


            if stripped.startswith("w:"):

                self.orientation["w"] = float(
                    stripped.split(
                        ":",
                        1,
                    )[1].strip()
                )

                return None


            if stripped == "}":

                self.in_orientation = False
                self.pose_depth -= 1

                return None


        # =========================================================
        # Unknown nested block
        # =========================================================

        if stripped.endswith("{"):

            self.pose_depth += 1

            return None


        # =========================================================
        # Closing brace
        # =========================================================

        if stripped != "}":

            return None


        self.pose_depth -= 1


        # Still inside nested pose content.
        if self.pose_depth > 0:

            return None


        # Pose block has completed.
        self.in_pose = False


        # Ignore all entities except the target drone model.
        if self.pose_name != self.target_name:

            return None


        # =========================================================
        # Timestamp validation
        # =========================================================

        if (
            self.current_sec is None
            or self.current_nanosec is None
        ):

            self.missing_timestamp_count += 1

            # Do not invent or reuse a timestamp.
            self.current_sec = None
            self.current_nanosec = None

            return None


        record = {
            "sim_time_sec":
                self.current_sec,

            "sim_time_nanosec":
                self.current_nanosec,

            "x":
                self.position["x"],

            "y":
                self.position["y"],

            "z":
                self.position["z"],

            "qx":
                self.orientation["x"],

            "qy":
                self.orientation["y"],

            "qz":
                self.orientation["z"],

            "qw":
                self.orientation["w"],
        }


        # The target model appears once per Pose_V message.
        # Clear timestamp after consuming it so that it can
        # never leak into a later message without a header.
        self.current_sec = None
        self.current_nanosec = None


        return record


def timestamp_to_ns(sec, nanosec):
    """Convert Gazebo simulation time into integer nanoseconds."""

    return (
        int(sec) * 1_000_000_000
        + int(nanosec)
    )


def record_gazebo_pose(
    world,
    output_path,
    model_name="x500_mono_cam_down_0",
):
    """Record one Gazebo model's world pose to CSV."""

    output_path = Path(
        output_path
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    topic = (
        f"/world/{world}"
        "/dynamic_pose/info"
    )


    command = [
        "stdbuf",
        "-oL",
        "gz",
        "topic",
        "-e",
        "-t",
        topic,
    ]


    print(
        "Gazebo pose recorder"
    )

    print(
        "Topic:",
        topic,
    )

    print(
        "Model:",
        model_name,
    )

    print(
        "Output:",
        output_path,
    )


    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )


    if process.stdout is None:

        raise RuntimeError(
            "Could not open Gazebo pose stream."
        )


    parser = PoseStreamParser(
        model_name
    )


    previous_timestamp_ns = None

    record_count = 0
    duplicate_count = 0


    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.writer(
            file
        )


        writer.writerow([
            "sim_time_sec",
            "sim_time_nanosec",
            "x",
            "y",
            "z",
            "qx",
            "qy",
            "qz",
            "qw",
        ])


        try:

            for line in process.stdout:

                record = parser.parse_line(
                    line
                )


                if record is None:

                    continue


                timestamp_ns = timestamp_to_ns(
                    record["sim_time_sec"],
                    record["sim_time_nanosec"],
                )


                # ---------------------------------------------
                # Duplicate timestamp
                # ---------------------------------------------

                if (
                    previous_timestamp_ns is not None
                    and timestamp_ns
                    == previous_timestamp_ns
                ):

                    duplicate_count += 1

                    continue


                # ---------------------------------------------
                # Out-of-order timestamp
                # ---------------------------------------------

                if (
                    previous_timestamp_ns is not None
                    and timestamp_ns
                    < previous_timestamp_ns
                ):

                    raise ValueError(
                        "Gazebo pose timestamps are "
                        "not monotonically increasing: "
                        f"{timestamp_ns} occurred after "
                        f"{previous_timestamp_ns}."
                    )


                previous_timestamp_ns = (
                    timestamp_ns
                )


                writer.writerow([
                    record[
                        "sim_time_sec"
                    ],
                    record[
                        "sim_time_nanosec"
                    ],
                    record["x"],
                    record["y"],
                    record["z"],
                    record["qx"],
                    record["qy"],
                    record["qz"],
                    record["qw"],
                ])


                file.flush()

                record_count += 1


                if (
                    record_count % 100
                    == 0
                ):

                    print(
                        "Recorded Gazebo poses:",
                        record_count,
                    )


        except KeyboardInterrupt:

            print(
                "\nStopping Gazebo pose recorder..."
            )


        finally:

            if process.poll() is None:

                process.terminate()


            try:

                process.wait(
                    timeout=2
                )

            except subprocess.TimeoutExpired:

                process.kill()

                process.wait()


    print(
        "Gazebo pose recording complete."
    )

    print(
        "Records:",
        record_count,
    )

    print(
        "Duplicate timestamps skipped:",
        duplicate_count,
    )

    print(
        "Poses without timestamp skipped:",
        parser.missing_timestamp_count,
    )


def main():
    """Command-line entry point."""

    parser = argparse.ArgumentParser(
        description=(
            "Record Gazebo-world vehicle pose "
            "for thesis ground truth."
        )
    )


    parser.add_argument(
        "world",
        help="Gazebo world name.",
    )


    parser.add_argument(
        "output_path",
        help="Output CSV path.",
    )


    parser.add_argument(
        "--model-name",
        default="x500_mono_cam_down_0",
        help=(
            "Gazebo model name to record."
        ),
    )


    args = parser.parse_args()


    def handle_sigterm(_signum, _frame):
        """Run the existing clean shutdown path when launched by the shell."""

        raise KeyboardInterrupt


    signal.signal(
        signal.SIGTERM,
        handle_sigterm,
    )


    record_gazebo_pose(
        world=args.world,
        output_path=args.output_path,
        model_name=args.model_name,
    )


if __name__ == "__main__":

    main()
