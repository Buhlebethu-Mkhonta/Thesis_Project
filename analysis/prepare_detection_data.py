"""Validate the 54 formal runs and build the master detection table.

Run this file directly to create a new analysis directory. Importing it only
makes the validation functions available; it does not read or write results.
"""

# ============================================================
# Imports
# ============================================================
import csv
import json
import math
from pathlib import Path

# ============================================================
# Project, source-results, and analysis-output paths
# ============================================================
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = PROJECT_ROOT / "results"
OUTPUT_DIR = PROJECT_ROOT / "analysis/results/formal_v3_detection_v1"


# ============================================================
# Load each run's metadata and evaluation, checking their run IDs
# ============================================================
def load_run_records(runs):
    """Load each run's metadata and evaluation, checking their run IDs."""
    records = []

    for run in runs:
        metadata_path = run / "run_metadata.json"
        evaluation_path = run / "evaluation" / "summary.json"

        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        evaluation = json.loads(evaluation_path.read_text(encoding="utf-8"))

        # ============================================================
        # Check that records belong to the same run
        # ============================================================
        if not (metadata["run_id"] == evaluation["run_id"] == run.name):
            raise ValueError(f"Run ID does not match: {run.name}")

        records.append({
            "metadata": metadata,
            "evaluation": evaluation,
        })

    print(f"Successfully loaded {len(records)} run records.")
    return records


# ============================================================
# Require every ground-truth and prediction box to have an outcome
# ============================================================
def validate_detection_counts(records):
    """Require every ground-truth and prediction box to have an outcome."""
    for record in records:
        evaluation = record["evaluation"]
        run_id = record["metadata"]["run_id"]

        tp = evaluation["tp"]
        fp = evaluation["fp"]
        fn = evaluation["fn"]

        ground_truth = evaluation["ground_truth_boxes"]
        predictions = evaluation["prediction_boxes"]

        if tp + fn != ground_truth:
            raise ValueError(
                f"{run_id}: Ground-truth count mismatch"
            )

        if tp + fp != predictions:
            raise ValueError(
                f"{run_id}: Prediction count mismatch"
            )

    print("Detection count validation passed for all 54 runs.")


# ============================================================
# Check saved precision, recall, and F1 without replacing undefined values
# ============================================================
def validate_recorded_metrics(records):
    """Check saved precision, recall, and F1 without replacing undefined values."""
    # Validate recorded precision, recall and F1
    for record in records:
        evaluation = record["evaluation"]
        run_id = record["metadata"]["run_id"]

        tp = evaluation["tp"]
        fp = evaluation["fp"]
        fn = evaluation["fn"]

        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None

        if precision is None or recall is None:
            f1 = None
        elif precision + recall == 0:
            f1 = 0.0
        else:
            f1 = 2 * precision * recall / (precision + recall)

        for metric, calculated in {
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }.items():
            recorded = evaluation[metric]

            if calculated is None or recorded is None:
                if calculated is not None or recorded is not None:
                    raise ValueError(
                        f"{run_id}: {metric} undefined-value mismatch"
                    )
            elif not math.isclose(
                calculated, recorded, rel_tol=1e-9, abs_tol=1e-12
            ):
                raise ValueError(
                    f"{run_id}: {metric} mismatch"
                )

    print("Precision, recall and F1 validation passed for all 54 runs.")


# ============================================================
# Require shared configuration hashes and clean experiment Git states
# ============================================================
def validate_run_configurations(records):
    """Require shared configuration hashes and clean experiment Git states."""
    config_fields = [
        "model_sha256",
        "experiment_config_sha256",
        "camera_config_sha256",
        "taxonomy_sha256",
        "asset_config_sha256",
        "git_commit",
    ]

    for field in config_fields:
        values = {
            record["metadata"][field]
            for record in records
        }

        if len(values) != 1:
            raise ValueError(
                f"Configuration mismatch in {field}: {values}"
            )

        print(f"PASS: {field} is consistent across all 54 runs")

    # ============================================================
    # Verify that all experiments used committed source code
    # ============================================================
    for record in records:
        metadata = record["metadata"]
        run_id = metadata["run_id"]

        if metadata["git_dirty"] is not False:
            raise ValueError(
                f"{run_id}: Experiment was executed with a dirty Git state"
            )

    print("Git cleanliness validation passed for all 54 runs.")


# ============================================================
# Check frame IDs and counts across inference, boxes, and matches
# ============================================================
def validate_frame_alignment(runs, records):
    """Check frame IDs and counts across inference, boxes, and matches."""
    # Index once so each run can look up its summary directly.
    evaluations_by_run = {}
    for record in records:
        run_id = record["metadata"]["run_id"]
        evaluations_by_run[run_id] = record["evaluation"]

    for run in runs:
        paths = {
            "ground_truth": run / "ground_truth" / "annotations.csv",
            "predictions": run / "predictions" / "predictions.csv",
            "inference": run / "timing" / "inference.csv",
            "matches": run / "evaluation" / "matches.csv",
        }

        tables = {}

        for name, path in paths.items():
            with path.open(newline="", encoding="utf-8") as file:
                tables[name] = list(csv.DictReader(file))

        # ============================================================
        # Inference records define the evaluated frame set
        # ============================================================
        inference_ids = [
            int(row["frame_id"])
            for row in tables["inference"]
        ]

        # Every inference frame must be unique
        if len(inference_ids) != len(set(inference_ids)):
            raise ValueError(
                f"{run.name}: Duplicate inference frame IDs"
            )

        inference_frames = set(inference_ids)

        # ============================================================
        # Other records must refer to evaluated frames
        # ============================================================
        for name in ("ground_truth", "predictions", "matches"):
            frame_ids = {
                int(row["frame_id"])
                for row in tables[name]
            }

            unknown_frames = frame_ids - inference_frames

            if unknown_frames:
                raise ValueError(
                    f"{run.name}: {name} contains unknown frames "
                    f"{sorted(unknown_frames)}"
                )

        # ============================================================
        # Check recorded frame count against evaluation summary
        # ============================================================
        evaluation = evaluations_by_run[run.name]

        if len(inference_ids) != evaluation["frames"]:
            raise ValueError(
                f"{run.name}: Frame count mismatch"
            )

    print("Frame alignment validation passed for all 54 runs.")


# ============================================================
# Build one ordered row per run, including class and timing metrics
# ============================================================
def build_master_rows(records):
    """Build one ordered row per run, including class and timing metrics."""
    rows = []

    for record in records:
        metadata = record["metadata"]
        evaluation = record["evaluation"]

        person = evaluation["per_class"]["0"]
        vehicle = evaluation["per_class"]["1"]

        rows.append({
            "run_id": metadata["run_id"],
            "visual_condition": metadata["visual_condition"],
            "obstacle_density": metadata["obstacle_density"],
            "landing_status": metadata["target_landing_status"],
            "seed": metadata["seed"],

            "frames": evaluation["frames"],
            "ground_truth_boxes": evaluation["ground_truth_boxes"],
            "prediction_boxes": evaluation["prediction_boxes"],

            "tp": evaluation["tp"],
            "fp": evaluation["fp"],
            "fn": evaluation["fn"],

            "precision": evaluation["precision"],
            "recall": evaluation["recall"],
            "f1": evaluation["f1"],
            "mean_tp_iou": evaluation["mean_tp_iou"],

            "person_precision": person["precision"],
            "person_recall": person["recall"],
            "vehicle_precision": vehicle["precision"],
            "vehicle_recall": vehicle["recall"],

            "median_inference_ms": evaluation["timing"][
                "inference_time_ms"
            ]["median"],

            "median_inference_fps": evaluation["timing"][
                "inference_throughput_fps"
            ]["median"],
        })

    # ============================================================
    # Verify the final number of records
    # ============================================================
    if len(rows) != 54:
        raise ValueError("Master dataset must contain exactly 54 runs")

    if len({row["run_id"] for row in rows}) != 54:
        raise ValueError("Duplicate run IDs in master dataset")
    return rows


# ============================================================
# Create run_metrics.csv; refuse to replace an existing output directory
# ============================================================
def write_master_csv(rows, output_directory):
    """Create run_metrics.csv; refuse to replace an existing output directory."""
    # Never silently overwrite an existing analysis
    output_directory.mkdir(parents=True, exist_ok=False)

    # ============================================================
    # Write the master CSV
    # ============================================================
    output_file = output_directory / "run_metrics.csv"

    with output_file.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Master dataset created: {output_file}")
    print(f"Total experimental runs: {len(rows)}")
    return output_file


# ============================================================
# Validate formal runs and write the master detection table
# ============================================================
def main(results_directory=RESULTS_DIR, output_directory=OUTPUT_DIR):
    """Validate all inputs before creating the master CSV in a new directory."""
    runs = sorted(
        path for path in Path(results_directory).glob("formal_v3_*")
        if path.is_dir()
    )
    if len(runs) != 54:
        raise ValueError(f"Expected 54 runs, found {len(runs)}.")
    print(f"Found {len(runs)} runs.")

    records = load_run_records(runs)
    validate_detection_counts(records)
    validate_recorded_metrics(records)
    validate_run_configurations(records)
    validate_frame_alignment(runs, records)
    rows = build_master_rows(records)
    return write_master_csv(rows, Path(output_directory))


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
