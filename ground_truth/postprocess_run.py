#=====================================
#Generate simulator ground truth for a completed experiment run
#=====================================
"""Generate simulator ground truth for a completed experiment run."""

#=====================================
#Imports
#=====================================
import argparse
import csv
import hashlib
import json
from bisect import bisect_left
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import yaml
from scipy.spatial.transform import Rotation,Slerp

from experimental_pipeline.asset_config import load_obstacle_assets
from ground_truth.generate_annotations import GroundTruthGenerator


#=====================================
#File paths and default values
#=====================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_TAXONOMY_PATH = (
    REPOSITORY_ROOT
    / "configs"
    / "obstacle_classes.yaml"
)

DEFAULT_ASSET_CONFIG_PATH = (
    REPOSITORY_ROOT
    / "configs"
    / "obstacle_assets.yaml"
)

DEFAULT_CAMERA_CONFIG_PATH = (
    REPOSITORY_ROOT
    / "configs"
    / "camera_config.yaml"
)


#=====================================
#Convert a ROS timestamp into one integer nanosecond value
#=====================================
def timestamp_to_ns(sec,nanosec):
    """Convert a ROS timestamp into one integer nanosecond value."""

    return int(sec)*1_000_000_000+int(nanosec)


#=====================================
#Return the SHA256 checksum of one file
#=====================================
def sha256_file(path):
    """Return the SHA256 checksum of one file."""

    digest = hashlib.sha256()

    with Path(path).open("rb") as file:

        for chunk in iter(
            lambda:file.read(1024*1024),
            b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


#=====================================
#Load the image dimensions and horizontal field of view
#=====================================
def load_camera_configuration(camera_config_path):
    """Load the image dimensions and horizontal field of view."""

    camera_config_path = Path(camera_config_path)

    with camera_config_path.open(
        "r",
        encoding="utf-8"
    ) as file:
        data = yaml.safe_load(file)

    camera = data["camera"]

    return {
        "width":int(camera["resolution"]["width"]),
        "height":int(camera["resolution"]["height"]),
        "horizontal_fov_degrees":float(
            camera["field_of_view"]["horizontal_degrees"]
        ),
    }


#=====================================
#Load frame IDs and camera timestamps from inference.csv
#=====================================
def load_frame_records(run_directory):
    """Load frame IDs and camera timestamps from inference.csv."""

    timing_path = (
        Path(run_directory)
        / "timing"
        / "inference.csv"
    )

    if not timing_path.exists():
        raise FileNotFoundError(
            f"Inference timing file not found: {timing_path}"
        )

    records = []

    with timing_path.open(
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            frame_id = int(row["frame_id"])
            sec = int(row["sim_time_sec"])
            nanosec = int(row["sim_time_nanosec"])

            records.append({
                "frame_id":frame_id,
                "sim_time_sec":sec,
                "sim_time_nanosec":nanosec,
                "timestamp_ns":timestamp_to_ns(
                    sec,
                    nanosec
                ),
            })

    if not records:
        raise ValueError(
            "No frame timing records were found."
        )

    #=====================================
    #Reject duplicate frame IDs and check that their images exist
    #=====================================
    frame_ids = [
        record["frame_id"]
        for record in records
    ]

    if len(frame_ids) != len(set(frame_ids)):
        raise ValueError(
            "Duplicate frame IDs found in inference.csv."
        )

    # Sort by frame ID so label generation follows the recorded frame sequence.
    records.sort(
        key=lambda record:record["frame_id"]
    )

    frames_directory = (
        Path(run_directory)
        / "frames"
    )

    for record in records:

        frame_path = (
            frames_directory
            / f"frame_{record['frame_id']:06d}.png"
        )

        if not frame_path.exists():
            raise FileNotFoundError(
                f"Recorded frame missing: {frame_path}"
            )

    return records


#=====================================
#Load timestamped simulator-truth vehicle poses from Gazebo
#=====================================
def load_gazebo_pose(run_directory):
    """Load timestamped simulator-truth vehicle poses from Gazebo."""

    telemetry_path = (
        Path(run_directory)
        / "telemetry"
        / "gazebo_pose.csv"
    )

    if not telemetry_path.exists():
        raise FileNotFoundError(
            "Gazebo simulator pose telemetry not found: "
            f"{telemetry_path}"
        )

    required_fields = {
        "sim_time_sec",
        "sim_time_nanosec",
        "x",
        "y",
        "z",
        "qx",
        "qy",
        "qz",
        "qw",
    }

    #=====================================
    #Read pose samples using their simulator timestamps
    #=====================================
    records_by_timestamp = {}

    duplicate_count = 0

    with telemetry_path.open(
        "r",
        newline="",
        encoding="utf-8"
    ) as file:

        reader = csv.DictReader(file)

        if reader.fieldnames is None:
            raise ValueError(
                "Gazebo pose CSV has no header."
            )

        missing_fields = (
            required_fields
            - set(reader.fieldnames)
        )

        if missing_fields:
            raise ValueError(
                "Gazebo pose CSV is missing fields: "
                f"{sorted(missing_fields)}"
            )

        for row in reader:

            sec = int(
                row["sim_time_sec"]
            )

            nanosec = int(
                row["sim_time_nanosec"]
            )

            timestamp_ns = timestamp_to_ns(
                sec,
                nanosec
            )

            position = np.array([
                float(row["x"]),
                float(row["y"]),
                float(row["z"]),
            ], dtype=float)

            quaternion = np.array([
                float(row["qx"]),
                float(row["qy"]),
                float(row["qz"]),
                float(row["qw"]),
            ], dtype=float)

            record = {
                "timestamp_ns":timestamp_ns,
                "sim_time_sec":sec,
                "sim_time_nanosec":nanosec,
                "position":position,
                "quaternion":quaternion,
            }


            #=====================================
            #Duplicate simulator timestamp
            #=====================================

            if timestamp_ns in records_by_timestamp:

                previous = (
                    records_by_timestamp[
                        timestamp_ns
                    ]
                )

                # Allow repeated timestamps only when they describe the same pose;
                # conflicting poses would make a frame's ground truth ambiguous.
                same_position = np.allclose(
                    previous["position"],
                    position,
                    rtol=0.0,
                    atol=1e-9
                )

                same_orientation = np.allclose(
                    previous["quaternion"],
                    quaternion,
                    rtol=0.0,
                    atol=1e-9
                )


                # Same timestamp and same pose is harmless.
                # This can happen when MAVROS state changes
                # without publishing a new pose timestamp.
                if (
                    same_position
                    and same_orientation
                ):

                    duplicate_count += 1

                    continue


                # Same timestamp with a different pose would
                # make interpolation scientifically ambiguous.
                raise ValueError(
                    "Conflicting telemetry samples found at "
                    f"{sec}.{nanosec:09d}: "
                    "identical timestamp but different pose."
                )


            records_by_timestamp[
                timestamp_ns
            ] = record


    #=====================================
    #Sort unique poses and require enough samples to interpolate
    #=====================================
    records = sorted(
        records_by_timestamp.values(),
        key=lambda record:record["timestamp_ns"]
    )


    if len(records) < 2:
        raise ValueError(
            "At least two unique telemetry samples "
            "are required for pose interpolation."
        )


    if duplicate_count > 0:

        print(
            "Collapsed identical telemetry duplicates:",
            duplicate_count
        )


    return records

#=====================================
#Interpolate vehicle pose to exact camera-frame timestamps
#=====================================
class TelemetryInterpolator:
    """Interpolate vehicle pose to exact camera-frame timestamps."""

    #=====================================
    #Store telemetry and the maximum accepted timing separation
    #=====================================
    def __init__(self,telemetry_records,max_alignment_ms=200.0):
        """Store telemetry and the maximum accepted timing separation."""

        self.records = telemetry_records

        self.timestamps = [
            record["timestamp_ns"]
            for record in telemetry_records
        ]

        self.max_alignment_ms = float(
            max_alignment_ms
        )


    #=====================================
    #Return position and quaternion at one target timestamp
    #=====================================
    def interpolate(self,target_timestamp_ns):
        """Return position and quaternion at one target timestamp."""

        # Find the first pose timestamp at or after the frame timestamp.
        # Its neighbor on the left is the preceding pose sample.
        index = bisect_left(
            self.timestamps,
            target_timestamp_ns
        )


        #=====================================
        #Exact telemetry timestamp
        #=====================================

        if (
            index < len(self.timestamps)
            and self.timestamps[index] == target_timestamp_ns
        ):

            record = self.records[index]

            return {
                "position":record["position"].copy(),
                "quaternion":record["quaternion"].copy(),
                "nearest_sample_delta_ms":0.0,
                "method":"exact",
            }


        #=====================================
        #Target before first telemetry sample
        #=====================================

        # Before the first sample, use that sample only if it is within the
        # allowed timing gap; there is no earlier pose to interpolate from.
        if index == 0:

            record = self.records[0]

            delta_ms = (
                record["timestamp_ns"]
                - target_timestamp_ns
            )/1_000_000.0

            if delta_ms > self.max_alignment_ms:
                raise ValueError(
                    "Frame timestamp precedes telemetry coverage "
                    f"by {delta_ms:.3f} ms."
                )

            return {
                "position":record["position"].copy(),
                "quaternion":record["quaternion"].copy(),
                "nearest_sample_delta_ms":delta_ms,
                "method":"nearest_start",
            }


        #=====================================
        #Target after final telemetry sample
        #=====================================

        # Apply the same timing limit when the frame follows the final pose.
        if index == len(self.records):

            record = self.records[-1]

            delta_ms = (
                target_timestamp_ns
                - record["timestamp_ns"]
            )/1_000_000.0

            if delta_ms > self.max_alignment_ms:
                raise ValueError(
                    "Frame timestamp exceeds telemetry coverage "
                    f"by {delta_ms:.3f} ms."
                )

            return {
                "position":record["position"].copy(),
                "quaternion":record["quaternion"].copy(),
                "nearest_sample_delta_ms":delta_ms,
                "method":"nearest_end",
            }


        #=====================================
        #Interpolate between surrounding telemetry poses
        #=====================================

        previous_record = self.records[index-1]
        next_record = self.records[index]

        previous_timestamp = (
            previous_record["timestamp_ns"]
        )

        next_timestamp = (
            next_record["timestamp_ns"]
        )

        interval_ns = (
            next_timestamp
            - previous_timestamp
        )

        # Find how far the frame lies between the two pose timestamps.
        alpha = (
            target_timestamp_ns
            - previous_timestamp
        )/interval_ns

        # Move in a straight line between the two recorded positions.
        position = (
            previous_record["position"]
            +(next_record["position"]
              -previous_record["position"])*alpha
        )

        rotations = Rotation.from_quat(
            np.vstack([
                previous_record["quaternion"],
                next_record["quaternion"],
            ])
        )

        # Interpolate rotations along the shortest path between orientations.
        slerp = Slerp(
            [0.0,1.0],
            rotations
        )

        quaternion = (
            slerp([alpha])
            .as_quat()[0]
        )

        nearest_delta_ns = min(
            target_timestamp_ns-previous_timestamp,
            next_timestamp-target_timestamp_ns
        )

        nearest_delta_ms = (
            nearest_delta_ns
            /1_000_000.0
        )

        if nearest_delta_ms > self.max_alignment_ms:
            raise ValueError(
                "Nearest telemetry sample is "
                f"{nearest_delta_ms:.3f} ms from the frame, "
                f"exceeding {self.max_alignment_ms:.3f} ms."
            )

        return {
            "position":position,
            "quaternion":quaternion,
            "nearest_sample_delta_ms":nearest_delta_ms,
            "method":"interpolated",
        }


#=====================================
#Return the single world snapshot stored in a run
#=====================================
def find_world_file(run_directory):
    """Return the single world snapshot stored in a run."""

    world_directory = (
        Path(run_directory)
        / "world"
    )

    world_files = sorted(
        world_directory.glob("*.sdf")
    )

    if len(world_files) != 1:
        raise ValueError(
            "Expected exactly one SDF world snapshot in "
            f"{world_directory}, found {len(world_files)}."
        )

    return world_files[0]


#=====================================
#Load generated obstacles and their configured mesh identities
#=====================================
def load_world_obstacles(world_path,asset_config_path):
    """Load generated obstacles and their configured mesh identities."""

    assets = load_obstacle_assets(
        asset_config_path
    )

    tree = ET.parse(
        world_path
    )

    world = tree.getroot().find(
        "world"
    )

    if world is None:
        raise ValueError(
            f"No <world> element found in {world_path}"
        )

    obstacles = []

    for model in world.findall("model"):

        model_name = model.attrib.get(
            "name",
            ""
        )

        if not model_name.startswith(
            "generated_obstacle_"
        ):
            continue

        #=====================================
        #Match each generated model to its configured mesh asset
        #=====================================
        # Match the full asset prefix, including its separator, so each generated
        # instance can be linked back to exactly one configured mesh.
        matching_asset_ids = [
            asset_id
            for asset_id in assets
            if model_name.startswith(
                f"generated_obstacle_{asset_id}_"
            )
        ]

        if len(matching_asset_ids) != 1:
            raise ValueError(
                "Could not uniquely identify asset for "
                f"generated model '{model_name}'."
            )

        asset_id = matching_asset_ids[0]

        asset = assets[
            asset_id
        ]

        #=====================================
        #Read the obstacle position and rotation from the world
        #=====================================
        pose_text = model.findtext(
            "pose"
        )

        if pose_text is None:
            raise ValueError(
                f"Generated obstacle '{model_name}' has no pose."
            )

        pose = [
            float(value)
            for value in pose_text.split()
        ]

        if len(pose) != 6:
            raise ValueError(
                f"Obstacle '{model_name}' pose must contain six values."
            )

        x,y,z,roll,pitch,yaw = pose

        obstacles.append({
            "name":model_name,
            "asset_id":asset_id,
            "semantic_class":asset["class"],
            "position":[x,y,z],
            "orientation_rpy":[
                roll,
                pitch,
                yaw,
            ],
        })

    if not obstacles:
        raise ValueError(
            "No generated experimental obstacles found in world."
        )

    return obstacles


#=====================================
#Prepare the ground-truth directory without silently replacing results
#=====================================
def prepare_output_directory(run_directory,overwrite=False):
    """Prepare the ground-truth directory without silently replacing results."""

    output_directory = (
        Path(run_directory)
        / "ground_truth"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    #=====================================
    #Check for previous labels before allowing replacement
    #=====================================
    existing_outputs = list(
        output_directory.glob("frame_*.txt")
    )

    existing_outputs += [
        path
        for path in [
            output_directory/"annotations.csv",
            output_directory/"alignment.csv",
            output_directory/"ground_truth_manifest.json",
        ]
        if path.exists()
    ]

    # Require an explicit overwrite choice before replacing previous labels
    # or their audit records.
    if existing_outputs and not overwrite:
        raise FileExistsError(
            "Ground-truth outputs already exist. "
            "Use --overwrite only for development runs."
        )

    if overwrite:

        for path in existing_outputs:
            path.unlink()

    return output_directory


#=====================================
#Generate ground truth for all recorded frames in one completed run
#=====================================
def process_run(
    run_directory,
    taxonomy_path=DEFAULT_TAXONOMY_PATH,
    asset_config_path=DEFAULT_ASSET_CONFIG_PATH,
    camera_config_path=DEFAULT_CAMERA_CONFIG_PATH,
    max_alignment_ms=200.0,
    overwrite=False
):
    """Generate ground truth for all recorded frames in one completed run."""

    run_directory = Path(
        run_directory
    )

    taxonomy_path = Path(
        taxonomy_path
    )

    asset_config_path = Path(
        asset_config_path
    )

    camera_config_path = Path(
        camera_config_path
    )

    #=====================================
    #Load recorded frames and timestamped Gazebo poses
    #=====================================
    frame_records = load_frame_records(
        run_directory
    )

    telemetry_records = load_gazebo_pose(
        run_directory
    )

    interpolator = TelemetryInterpolator(
        telemetry_records,
        max_alignment_ms=max_alignment_ms
    )

    #=====================================
    #Load the saved world and camera geometry
    #=====================================
    world_path = find_world_file(
        run_directory
    )

    obstacles = load_world_obstacles(
        world_path,
        asset_config_path
    )

    camera_config = load_camera_configuration(
        camera_config_path
    )

    generator = GroundTruthGenerator(
        image_width=camera_config["width"],
        image_height=camera_config["height"],
        horizontal_fov=np.deg2rad(
            camera_config[
                "horizontal_fov_degrees"
            ]
        ),
        taxonomy_path=taxonomy_path,
        asset_config_path=asset_config_path,
    )

    #=====================================
    #Prepare label and alignment output files
    #=====================================
    output_directory = prepare_output_directory(
        run_directory,
        overwrite=overwrite
    )

    annotations_path = (
        output_directory
        / "annotations.csv"
    )

    alignment_path = (
        output_directory
        / "alignment.csv"
    )

    annotation_count = 0
    alignment_deltas = []
    # Track whether frames used exact, interpolated, or endpoint poses so
    # the manifest records how timestamp alignment was performed.
    alignment_methods = Counter()


    with annotations_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as annotations_file, alignment_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as alignment_file:

        annotations_writer = csv.writer(
            annotations_file
        )

        alignment_writer = csv.writer(
            alignment_file
        )

        annotations_writer.writerow([
            "frame_id",
            "sim_time_sec",
            "sim_time_nanosec",
            "model_name",
            "class_id",
            "class_name",
            "x_center",
            "y_center",
            "width",
            "height",
        ])

        alignment_writer.writerow([
            "frame_id",
            "sim_time_sec",
            "sim_time_nanosec",
            "vehicle_x",
            "vehicle_y",
            "vehicle_z",
            "qx",
            "qy",
            "qz",
            "qw",
            "nearest_sample_delta_ms",
            "alignment_method",
        ])


        #=====================================
        #Align the drone pose to each camera frame
        #=====================================
        # Use the image's simulator timestamp to reconstruct the camera pose for
        # that image, rather than using the time postprocessing happens to run.
        for frame in frame_records:

            interpolated_pose = interpolator.interpolate(
                frame["timestamp_ns"]
            )

            position = interpolated_pose[
                "position"
            ]

            quaternion = interpolated_pose[
                "quaternion"
            ]

            alignment_delta = interpolated_pose[
                "nearest_sample_delta_ms"
            ]

            alignment_method = interpolated_pose[
                "method"
            ]

            alignment_deltas.append(
                alignment_delta
            )

            alignment_methods[
                alignment_method
            ] += 1


            #=====================================
            #Move the camera to the aligned drone pose
            #=====================================
            generator.update_camera_pose(
                position=position,
                orientation=quaternion
            )


            frame_annotations = []


            #=====================================
            #Project visible obstacles and write their box coordinates
            #=====================================
            for obstacle in obstacles:

                annotation = generator.generate_annotation(
                    obstacle
                )

                if annotation is None:
                    continue

                class_id,x,y,width,height = annotation

                frame_annotations.append(
                    annotation
                )

                annotations_writer.writerow([
                    frame["frame_id"],
                    frame["sim_time_sec"],
                    frame["sim_time_nanosec"],
                    obstacle["name"],
                    class_id,
                    obstacle["semantic_class"],
                    x,
                    y,
                    width,
                    height,
                ])

                annotation_count += 1


            #=====================================
            #Save the YOLO label file for this frame
            #=====================================
            label_path = (
                output_directory
                / f"frame_{frame['frame_id']:06d}.txt"
            )

            # Write a file even when the annotation list is empty: an empty label
            # file records that the frame contains no recognized visible obstacles.
            generator.save_annotations(
                frame_annotations,
                label_path
            )


            alignment_writer.writerow([
                frame["frame_id"],
                frame["sim_time_sec"],
                frame["sim_time_nanosec"],
                position[0],
                position[1],
                position[2],
                quaternion[0],
                quaternion[1],
                quaternion[2],
                quaternion[3],
                alignment_delta,
                alignment_method,
            ])


    #=====================================
    #Summarize source files, checksums, and alignment quality
    #=====================================
    # Save source-file checksums and timing statistics so generated labels
    # can be traced to their geometry, calibration, and alignment quality.
    manifest = {
        "created_utc":datetime.now(
            timezone.utc
        ).isoformat(),
        "run_directory":str(
            run_directory
        ),
        "world_path":str(
            world_path
        ),
        "taxonomy_path":str(
            taxonomy_path
        ),
        "asset_config_path":str(
            asset_config_path
        ),
        "camera_config_path":str(
            camera_config_path
        ),
        "pose_source":"gazebo_dynamic_pose",
        "geometry_method":"mesh_convex_hull",
        "world_sha256":sha256_file(
            world_path
        ),
        "taxonomy_sha256":sha256_file(
            taxonomy_path
        ),
        "asset_config_sha256":sha256_file(
            asset_config_path
        ),
        "camera_config_sha256":sha256_file(
            camera_config_path
        ),
        "frame_count":len(
            frame_records
        ),
        "obstacle_count":len(
            obstacles
        ),
        "annotation_count":annotation_count,
        "max_alignment_ms":float(
            max(alignment_deltas)
        ),
        "mean_alignment_ms":float(
            np.mean(alignment_deltas)
        ),
        "alignment_methods":dict(
            alignment_methods
        ),
    }

    #=====================================
    #Save the ground-truth summary as JSON
    #=====================================
    manifest_path = (
        output_directory
        / "ground_truth_manifest.json"
    )

    manifest_path.write_text(
        json.dumps(
            manifest,
            indent=2
        ),
        encoding="utf-8"
    )


    print(
        "Ground-truth generation completed."
    )

    print(
        "Frames:",
        manifest["frame_count"]
    )

    print(
        "World obstacles:",
        manifest["obstacle_count"]
    )

    print(
        "Visible annotations:",
        manifest["annotation_count"]
    )

    print(
        "Maximum frame/telemetry separation:",
        f"{manifest['max_alignment_ms']:.3f} ms"
    )

    print(
        "Mean frame/telemetry separation:",
        f"{manifest['mean_alignment_ms']:.3f} ms"
    )

    print(
        "Alignment methods:",
        manifest["alignment_methods"]
    )

    print(
        "Output:",
        output_directory
    )

    return manifest


#=====================================
#Read command-line options and run the program
#=====================================
def main():
    """Generate post-run ground truth from the command line."""

    parser = argparse.ArgumentParser(
        description=(
            "Generate simulator ground truth "
            "for one completed experiment run."
        )
    )

    parser.add_argument(
        "run_directory"
    )

    parser.add_argument(
        "--taxonomy",
        default=str(
            DEFAULT_TAXONOMY_PATH
        )
    )

    parser.add_argument(
        "--assets",
        default=str(
            DEFAULT_ASSET_CONFIG_PATH
        )
    )

    parser.add_argument(
        "--camera-config",
        default=str(
            DEFAULT_CAMERA_CONFIG_PATH
        )
    )

    parser.add_argument(
        "--max-alignment-ms",
        type=float,
        default=200.0
    )

    parser.add_argument(
        "--overwrite",
        action="store_true"
    )

    args = parser.parse_args()

    process_run(
        run_directory=args.run_directory,
        taxonomy_path=args.taxonomy,
        asset_config_path=args.assets,
        camera_config_path=args.camera_config,
        max_alignment_ms=args.max_alignment_ms,
        overwrite=args.overwrite
    )


#=====================================
#Start the program when run directly
#=====================================
if __name__ == "__main__":
    main()
