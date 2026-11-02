"""Evaluate landing-zone safety from recorded detector outputs.

The module deliberately separates prediction from scoring:

1. ``assess_run_predictions`` reads detector predictions and vehicle pose only.
2. ``score_run_predictions`` subsequently reads the scenario label and compares
   it with the already-produced decision.

This separation prevents the clear/blocked ground truth from influencing the
predicted safe/unsafe status.
"""

# ============================================================
# Imports
# ============================================================
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from typing import Iterable

from experimental_pipeline.safety_assessment import (
    bounding_box_bottom_center,
    footprint_overlaps_landing_zone,
    load_camera_matrix,
    load_class_footprint_radii,
    pixel_to_ground,
)


# ============================================================
# Configuration paths and safety-result CSV columns
# ============================================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAMERA_CONFIG = REPOSITORY_ROOT / "configs" / "camera_config.yaml"
DEFAULT_ASSET_CONFIG = REPOSITORY_ROOT / "configs" / "obstacle_assets.yaml"

FRAME_FIELDS = (
    "run_id",
    "frame_id",
    "sim_time_sec",
    "sim_time_nanosec",
    "vehicle_altitude_m",
    "detection_count",
    "valid_projection_count",
    "invalid_projection_count",
    "unsafe_detection_count",
    "predicted_status",
)

RUN_PREDICTION_FIELDS = (
    "run_id",
    "predicted_status",
    "frame_count",
    "unsafe_frame_count",
    "detection_count",
    "valid_projection_count",
    "invalid_projection_count",
    "first_unsafe_frame_id",
    "first_unsafe_altitude_m",
)

RUN_SCORING_FIELDS = (
    "run_id",
    "visual_condition",
    "obstacle_density",
    "target_landing_status",
    "true_status",
    "predicted_status",
    "outcome",
)


# ============================================================
# Read CSV records as strings, preserving blank values for later checks
# ============================================================
def _read_csv(path: Path) -> list[dict[str, str]]:
    """Read CSV records as strings, preserving blank values for later checks."""
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


# ============================================================
# Write rows with a fixed header so downstream reports share one schema
# ============================================================
def _write_csv(path: Path, fieldnames: Iterable[str], rows: list[dict]) -> None:
    """Write rows with a fixed header so downstream reports share one schema."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# Produce frame and run decisions without reading scenario ground truth
# ============================================================
def assess_run_predictions(
    run_directory: str | Path,
    *,
    camera_matrix,
    class_footprint_radii: dict[str, float],
    landing_zone_radius_m: float,
) -> tuple[list[dict], dict]:
    """Produce frame and run decisions without reading scenario ground truth."""

    run_directory = Path(run_directory)
    run_id = run_directory.name
    alignment_path = run_directory / "ground_truth" / "alignment.csv"
    predictions_path = run_directory / "predictions" / "predictions.csv"

    alignments = _read_csv(alignment_path)
    predictions = _read_csv(predictions_path)

    if not alignments:
        raise ValueError(f"Run contains no aligned frames: {run_id}")

    # ============================================================
    # Index predictions and require an aligned pose for every frame
    # ============================================================
    predictions_by_frame: dict[int, list[dict[str, str]]] = defaultdict(list)

    for prediction in predictions:
        predictions_by_frame[int(prediction["frame_id"])].append(prediction)

    alignment_frame_ids = {int(row["frame_id"]) for row in alignments}
    orphan_prediction_frames = set(predictions_by_frame) - alignment_frame_ids

    if orphan_prediction_frames:
        raise ValueError(
            f"Predictions have no aligned vehicle pose in {run_id}: "
            f"{sorted(orphan_prediction_frames)}"
        )

    frame_rows: list[dict] = []
    total_valid = 0
    total_invalid = 0
    unsafe_frame_count = 0
    first_unsafe_frame_id: int | None = None
    first_unsafe_altitude_m: float | None = None

    # ============================================================
    # Project detections and classify each aligned frame
    # ============================================================
    for alignment in alignments:
        frame_id = int(alignment["frame_id"])
        frame_predictions = predictions_by_frame.get(frame_id, [])
        vehicle_position = (
            float(alignment["vehicle_x"]),
            float(alignment["vehicle_y"]),
            float(alignment["vehicle_z"]),
        )
        vehicle_orientation = (
            float(alignment["qx"]),
            float(alignment["qy"]),
            float(alignment["qz"]),
            float(alignment["qw"]),
        )

        valid_projection_count = 0
        invalid_projection_count = 0
        unsafe_detection_count = 0

        for prediction in frame_predictions:
            class_name = prediction["class_name"]

            if class_name not in class_footprint_radii:
                raise ValueError(
                    f"No footprint radius is configured for class {class_name!r} "
                    f"in run {run_id}."
                )

            u, v = bounding_box_bottom_center(
                float(prediction["x1"]),
                float(prediction["y1"]),
                float(prediction["x2"]),
                float(prediction["y2"]),
            )
            ground_point = pixel_to_ground(
                u,
                v,
                vehicle_position,
                vehicle_orientation,
                camera_matrix,
            )

            if ground_point is None:
                invalid_projection_count += 1
                continue

            valid_projection_count += 1

            if footprint_overlaps_landing_zone(
                ground_point,
                class_footprint_radii[class_name],
                landing_zone_radius_m,
            ):
                unsafe_detection_count += 1

        # ============================================================
        # Record frame decisions and accumulate run totals
        # ============================================================
        predicted_status = "unsafe" if unsafe_detection_count else "safe"

        if predicted_status == "unsafe":
            unsafe_frame_count += 1

            if first_unsafe_frame_id is None:
                first_unsafe_frame_id = frame_id
                first_unsafe_altitude_m = float(alignment["vehicle_z"])

        total_valid += valid_projection_count
        total_invalid += invalid_projection_count

        frame_rows.append(
            {
                "run_id": run_id,
                "frame_id": frame_id,
                "sim_time_sec": int(alignment["sim_time_sec"]),
                "sim_time_nanosec": int(alignment["sim_time_nanosec"]),
                "vehicle_altitude_m": float(alignment["vehicle_z"]),
                "detection_count": len(frame_predictions),
                "valid_projection_count": valid_projection_count,
                "invalid_projection_count": invalid_projection_count,
                "unsafe_detection_count": unsafe_detection_count,
                "predicted_status": predicted_status,
            }
        )

    # ============================================================
    # Summarize the safety decision for the complete run
    # ============================================================
    run_prediction = {
        "run_id": run_id,
        "predicted_status": "unsafe" if unsafe_frame_count else "safe",
        "frame_count": len(frame_rows),
        "unsafe_frame_count": unsafe_frame_count,
        "detection_count": len(predictions),
        "valid_projection_count": total_valid,
        "invalid_projection_count": total_invalid,
        "first_unsafe_frame_id": first_unsafe_frame_id if first_unsafe_frame_id is not None else "",
        "first_unsafe_altitude_m": (
            first_unsafe_altitude_m if first_unsafe_altitude_m is not None else ""
        ),
    }

    return frame_rows, run_prediction


# ============================================================
# Compare frozen run predictions with clear/blocked metadata labels
# ============================================================
def score_run_predictions(
    results_directory: str | Path,
    run_predictions: list[dict],
) -> list[dict]:
    """Compare frozen run predictions with clear/blocked metadata labels."""

    results_directory = Path(results_directory)
    scored_rows: list[dict] = []

    for prediction in run_predictions:
        run_id = str(prediction["run_id"])
        metadata_path = results_directory / run_id / "run_metadata.json"

        with metadata_path.open("r", encoding="utf-8") as file:
            metadata = json.load(file)

        target = metadata["target_landing_status"]

        if target == "blocked":
            true_status = "unsafe"
        elif target == "clear":
            true_status = "safe"
        else:
            raise ValueError(f"Unsupported target landing status in {run_id}: {target!r}")

        predicted_status = str(prediction["predicted_status"])

        if true_status == "unsafe" and predicted_status == "unsafe":
            outcome = "TP"
        elif true_status == "safe" and predicted_status == "safe":
            outcome = "TN"
        elif true_status == "safe" and predicted_status == "unsafe":
            outcome = "FP"
        else:
            outcome = "FN"

        scored_rows.append(
            {
                "run_id": run_id,
                "visual_condition": metadata["visual_condition"],
                "obstacle_density": metadata["obstacle_density"],
                "target_landing_status": target,
                "true_status": true_status,
                "predicted_status": predicted_status,
                "outcome": outcome,
            }
        )

    return scored_rows


# ============================================================
# Calculate run-level binary safety-classification metrics
# ============================================================
def calculate_safety_metrics(scored_rows: list[dict]) -> dict:
    """Calculate run-level binary safety-classification metrics."""

    counts = {label: 0 for label in ("TP", "TN", "FP", "FN")}

    for row in scored_rows:
        counts[row["outcome"]] += 1

    tp = counts["TP"]
    tn = counts["TN"]
    fp = counts["FP"]
    fn = counts["FN"]
    total = tp + tn + fp + fn

    unsafe_recall = tp / (tp + fn) if tp + fn else None
    safe_specificity = tn / (tn + fp) if tn + fp else None

    return {
        "runs": total,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": (tp + tn) / total if total else None,
        "unsafe_recall": unsafe_recall,
        "safe_specificity": safe_specificity,
        "balanced_accuracy": (
            (unsafe_recall + safe_specificity) / 2.0
            if unsafe_recall is not None and safe_specificity is not None
            else None
        ),
        "false_safe_rate": fn / (tp + fn) if tp + fn else None,
        "false_unsafe_rate": fp / (tn + fp) if tn + fp else None,
    }


# ============================================================
# Return the analysis code's Git commit and working-tree status
# ============================================================
def _git_state(repository_root: Path) -> dict:
    """Return the analysis code's Git commit and working-tree status."""
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repository_root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=repository_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )

    return {"commit": commit, "dirty": dirty}


# ============================================================
# Assess, score, and write outputs for a collection of formal runs
# ============================================================
def analyse_results(
    results_directory: str | Path,
    output_directory: str | Path,
    *,
    pattern: str = "formal_v3_*",
    expected_runs: int | None = 54,
    camera_config_path: str | Path = DEFAULT_CAMERA_CONFIG,
    asset_config_path: str | Path = DEFAULT_ASSET_CONFIG,
    landing_zone_radius_m: float = 3.0,
) -> dict:
    """Assess, score, and write outputs for a collection of formal runs."""

    results_directory = Path(results_directory)
    output_directory = Path(output_directory)

    if output_directory.exists() and any(output_directory.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {output_directory}")

    run_directories = sorted(
        path for path in results_directory.glob(pattern) if path.is_dir()
    )

    if expected_runs is not None and len(run_directories) != expected_runs:
        raise ValueError(
            f"Expected {expected_runs} run directories but found {len(run_directories)}."
        )

    camera_matrix = load_camera_matrix(camera_config_path)
    footprint_radii = load_class_footprint_radii(asset_config_path)
    all_frame_rows: list[dict] = []
    all_run_predictions: list[dict] = []

    # ============================================================
    # Predict safety from recorded detections and vehicle poses
    # ============================================================
    # Prediction phase: this function does not read run_metadata.json.
    for run_directory in run_directories:
        frame_rows, run_prediction = assess_run_predictions(
            run_directory,
            camera_matrix=camera_matrix,
            class_footprint_radii=footprint_radii,
            landing_zone_radius_m=landing_zone_radius_m,
        )
        all_frame_rows.extend(frame_rows)
        all_run_predictions.append(run_prediction)

    # ============================================================
    # Score completed predictions against scenario labels
    # ============================================================
    # Scoring phase: ground truth is first opened after every prediction exists.
    scored_rows = score_run_predictions(results_directory, all_run_predictions)
    metrics = calculate_safety_metrics(scored_rows)

    output_directory.mkdir(parents=True, exist_ok=True)

    # ============================================================
    # Save frame decisions, run predictions, and scoring results
    # ============================================================
    _write_csv(output_directory / "frame_decisions.csv", FRAME_FIELDS, all_frame_rows)
    _write_csv(
        output_directory / "run_predictions.csv",
        RUN_PREDICTION_FIELDS,
        all_run_predictions,
    )
    _write_csv(output_directory / "run_scoring.csv", RUN_SCORING_FIELDS, scored_rows)

    # ============================================================
    # Record evaluation settings, metrics, and provenance
    # ============================================================
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "analysis_git": _git_state(REPOSITORY_ROOT),
        "results_directory": str(results_directory),
        "run_pattern": pattern,
        "landing_zone_radius_m": float(landing_zone_radius_m),
        "camera_config_path": str(camera_config_path),
        "asset_config_path": str(asset_config_path),
        "class_footprint_radii_m": footprint_radii,
        "decision_point": "bounding_box_bottom_center",
        "frame_rule": "unsafe_if_any_projected_footprint_overlaps_landing_zone",
        "run_rule": "unsafe_if_any_frame_is_unsafe",
        "prediction_ground_truth_separation": True,
        "invalid_projection_count": sum(
            int(row["invalid_projection_count"]) for row in all_run_predictions
        ),
        "metrics": metrics,
        "note": (
            "Safety decisions are deterministic offline analysis outputs derived from "
            "recorded live detections. They did not control the PX4 landing trajectory."
        ),
    }

    with (output_directory / "summary.json").open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=2)
        file.write("\n")

    return summary


# ============================================================
# Command-line interface
# ============================================================
def main() -> None:
    """Read command-line settings and assess all selected experiment runs."""
    parser = argparse.ArgumentParser(
        description="Calculate offline landing-zone safety decisions for formal runs."
    )
    parser.add_argument("results_directory")
    parser.add_argument("output_directory")
    parser.add_argument("--pattern", default="formal_v3_*")
    parser.add_argument("--expected-runs", type=int, default=54)
    parser.add_argument("--camera-config", default=str(DEFAULT_CAMERA_CONFIG))
    parser.add_argument("--asset-config", default=str(DEFAULT_ASSET_CONFIG))
    parser.add_argument("--landing-zone-radius", type=float, default=3.0)
    args = parser.parse_args()

    summary = analyse_results(
        args.results_directory,
        args.output_directory,
        pattern=args.pattern,
        expected_runs=args.expected_runs,
        camera_config_path=args.camera_config,
        asset_config_path=args.asset_config,
        landing_zone_radius_m=args.landing_zone_radius,
    )
    metrics = summary["metrics"]
    print("SAFETY ANALYSIS COMPLETE")
    print(f"Runs: {metrics['runs']}")
    print(
        f"TP={metrics['tp']} TN={metrics['tn']} "
        f"FP={metrics['fp']} FN={metrics['fn']}"
    )
    print(f"Output: {args.output_directory}")


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
