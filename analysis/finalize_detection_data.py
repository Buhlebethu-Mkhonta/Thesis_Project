"""Complete preparation and validation of the frozen 54-run thesis dataset.

Run from the Thesis-Project repository root:
    uv run python analysis/finalize_detection_data.py

This script does NOT run YOLO, recalculate object matches, or interpret results.
Instead, it reads the original, frozen experimental evidence and checks that:
  * all runs and experimental conditions are represented;
  * frame IDs and simulation timestamps agree across source files;
  * saved TP/FP/FN outcomes reconcile with ground truth and predictions; and
  * every evaluated frame belongs to one of the predefined altitude bands.

After EVERY run passes, it adds these files alongside the existing master CSV:
  - frame_metrics.csv: one row per recorded evaluation frame;
  - detection_matches.csv: saved detection outcomes annotated with run/altitude;
  - input_manifest.csv: source file sizes and SHA-256 checksums;
  - validation_report.json: coverage, validation gates and reproducibility data.

Source run directories are read-only. Existing derived files are never
silently overwritten. See DETECTION_LATENCY_ANALYSIS_PROTOCOL.md for the
frozen scientific rules governing this stage.
"""

# ============================================================
# Imports
# ============================================================
from __future__ import annotations

import contextlib
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
from importlib import metadata as package_metadata
import io
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys

# ============================================================
# Paths and dependencies
# ============================================================
# Resolve paths relative to this script, not the current terminal directory.
# Adding ROOT to sys.path lets us reuse the existing, committed run validator
# without copying or changing its checks.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experimental_pipeline.validate_run import validate_run  # noqa: E402

# Original experiment results are inputs; the analysis directory holds outputs.
RESULTS = ROOT / "results"
OUTPUT = ROOT / "analysis/results/formal_v3_detection_v1"
MASTER = OUTPUT / "run_metrics.csv"
# Frozen protocol constants: changing these requires a new protocol version.
# This checksum identifies the exact trained model used for all formal runs.
EXPECTED_MODEL_SHA256 = "e390a4db0f809dc6e7d6bb2aae96ef2b662b60c15da5d6982d106338c9cb0661"
EXPECTED_SEEDS = {1001, 1002, 1003}
EXPECTED_VISUAL = {"nominal", "low_light", "reduced_visibility"}
EXPECTED_DENSITY = {"low", "medium", "high"}
EXPECTED_STATUS = {"clear", "blocked"}
# Only the four NEW files below are created by this script. The master CSV
# was generated previously by prepare_detection_data.py.
NEW_OUTPUTS = ["frame_metrics.csv", "detection_matches.csv", "input_manifest.csv", "validation_report.json"]
# Enumerate required source evidence. The per-run frame images and world SDF
# snapshots are added to the manifest separately later in the script.
INPUT_FILES = [
    "run_metadata.json",
    "ground_truth/annotations.csv",
    "ground_truth/alignment.csv",
    "ground_truth/ground_truth_manifest.json",
    "predictions/predictions.csv",
    "timing/inference.csv",
    "evaluation/matches.csv",
    "evaluation/summary.json",
    "telemetry/gazebo_pose.csv",
    "telemetry/flight.csv",
]


# ============================================================
# Fail immediately when a required quality gate is not satisfied
# ============================================================
def require(condition, message):
    """Fail immediately when a required quality gate is not satisfied."""
    if not condition:
        raise ValueError(message)


# ============================================================
# Read a CSV and reject malformed rows rather than silently skipping them
# ============================================================
def read_csv(path):
    """Read a CSV and reject malformed rows rather than silently skipping them."""
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        require(reader.fieldnames is not None, f"Missing CSV header: {path}")
        rows = list(reader)
    require(all(None not in row and None not in row.values() for row in rows), f"Malformed CSV: {path}")
    return rows


# ============================================================
# Load a saved experiment metadata or evaluation JSON file
# ============================================================
def read_json(path):
    """Load a saved experiment metadata or evaluation JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


# ============================================================
# Hash file bytes in chunks, so large PNG/SDF files fit in limited RAM
# ============================================================
def sha256_file(path):
    """Hash file bytes in chunks, so large PNG/SDF files fit in limited RAM."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


# ============================================================
# Represent a simulator timestamp as an EXACT (seconds, nanoseconds) pair
# ============================================================
def stamp(row):
    """Represent a simulator timestamp as an EXACT (seconds, nanoseconds) pair.

    Avoid floating-point rounding when checking if different files describe
    the same camera frame.
    """
    sec = int(row["sim_time_sec"])
    nanosec = int(row["sim_time_nanosec"])
    require(sec >= 0 and 0 <= nanosec < 1_000_000_000, "Invalid simulation timestamp")
    return sec, nanosec


# ============================================================
# Index per-frame records and reject repeated or invalid frame IDs
# ============================================================
def one_per_frame(rows, label, run_id):
    """Index per-frame records and reject repeated or invalid frame IDs.

    Alignment and inference have one row per frame. Predictions, ground truth
    and matches may have MANY rows per frame, so those files use other logic.
    """
    result = {}
    for row in rows:
        frame_id = int(row["frame_id"])
        require(frame_id > 0 and frame_id not in result, f"{run_id}: duplicate/invalid {label} frame {frame_id}")
        result[frame_id] = row
    return result


# ============================================================
# Check saved metrics to a small numerical tolerance
# ============================================================
def compatible_metric(recorded, calculated, label):
    """Check saved metrics to a small numerical tolerance.

    An undefined metric (None / blank CSV cell) must stay undefined. For
    example, precision has no denominator when YOLO predicts no objects.
    Neither value is coerced to zero to make the check pass.
    """
    if recorded is None or calculated is None:
        require(recorded is None and calculated is None, f"Metric mismatch: {label}")
    else:
        require(math.isclose(float(recorded), float(calculated), rel_tol=1e-9, abs_tol=1e-10),
                f"Metric mismatch: {label}: {recorded} vs {calculated}")


# ============================================================
# Assign each frame to exactly one of the protocol's altitude intervals
# ============================================================
def altitude_band(altitude_m):
    """Assign each frame to exactly one of the protocol's altitude intervals.

    Lower bounds are inclusive. The 10 m and 15 m boundaries belong to the
    higher band; 20 m is included in the highest band. Values outside the
    evaluated 5–20 m range are errors, not observations to silently discard.
    """
    if 5.0 <= altitude_m < 10.0:
        return "low_5_to_10m"
    if 10.0 <= altitude_m < 15.0:
        return "medium_10_to_15m"
    if 15.0 <= altitude_m <= 20.0:
        return "high_15_to_20m"
    raise ValueError(f"Altitude {altitude_m!r} m lies outside predefined bands [5, 20]")


# ============================================================
# Record analysis-time Git commit and whether local changes are present
# ============================================================
def git_state():
    """Record analysis-time Git commit and whether local changes are present.

    An uncommitted analysis script is documented here; this is separate from
    the clean experiment Git state required for all 54 original runs.
    """
    def git(*args):
        """Run a Git query in the project and return its stripped output."""
        return subprocess.run(["git", *args], cwd=ROOT, check=True,
                              capture_output=True, text=True).stdout.strip()
    return {"commit": git("rev-parse", "HEAD"),
            "dirty": bool(git("status", "--porcelain", "--untracked-files=all"))}


# ============================================================
# Capture Python, OS and relevant installed package versions
# ============================================================
def versions():
    """Capture Python, OS and relevant installed package versions."""
    names = ("numpy", "scipy", "pandas", "torch", "ultralytics", "onnxruntime")
    packages = {}
    for name in names:
        try:
            packages[name] = package_metadata.version(name)
        except package_metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": sys.version, "platform": platform.platform(), "packages": packages}


# ============================================================
# Create a CSV only if it does not already exist ('x' mode)
# ============================================================
def write_csv_new(path, rows, columns):
    """Create a CSV only if it does not already exist ('x' mode)."""
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# Check the master row against original metadata and saved metrics
# ============================================================
def validate_master_row(master, metadata, evaluation, run_id):
    """Check the master row against original metadata and saved metrics."""
    # Refuse to continue if a master CSV row disagrees with the original
    # metadata/summary. We do not repair or replace any source measurements.
    source_fields = (
        ("visual_condition", "visual_condition"),
        ("obstacle_density", "obstacle_density"),
        ("landing_status", "target_landing_status"),
        ("seed", "seed"),
        ("frames", "frames"),
        ("ground_truth_boxes", "ground_truth_boxes"),
        ("prediction_boxes", "prediction_boxes"),
        ("tp", "tp"),
        ("fp", "fp"),
        ("fn", "fn"),
    )
    for key, source in source_fields:
        if key in ("visual_condition", "obstacle_density", "landing_status", "seed"):
            source_value = metadata[source]
        else:
            source_value = evaluation[source]
        require(str(master[key]) == str(source_value), f"{run_id}: master CSV {key} differs from source")
    for metric in ("precision", "recall", "f1", "mean_tp_iou"):
        value = master[metric]
        compatible_metric(None if value == "" else float(value), evaluation[metric], f"{run_id}: master {metric}")
    for class_id, prefix in (("0", "person"), ("1", "vehicle")):
        class_metrics = evaluation["per_class"].get(class_id)
        require(class_metrics is not None and class_metrics["class_name"] == prefix, f"{run_id}: missing/wrong class {prefix}")
        for metric in ("precision", "recall"):
            value = master[f"{prefix}_{metric}"]
            compatible_metric(None if value == "" else float(value), class_metrics[metric], f"{run_id}: {prefix} {metric}")
    compatible_metric(float(master["median_inference_ms"]),
                      evaluation["timing"]["inference_time_ms"]["median"], f"{run_id}: latency")
    compatible_metric(float(master["median_inference_fps"]),
                      evaluation["timing"]["inference_throughput_fps"]["median"], f"{run_id}: fps")


# ============================================================
# Validate frame-level evidence and return derived rows plus source counts
# ============================================================
def prepare_frame_tables(run, metadata, evaluation):
    """Validate frame-level evidence and return derived rows plus source counts.

    Saved TP/FP/FN outcomes are checked and copied, never recomputed. This
    function reads source files but does not write any output.
    """
    run_id = run.name
    frame_rows = []
    match_rows = []

    # ============================================================
    # Load frame records and verify timestamp alignment
    # ============================================================
    # FRAME ALIGNMENT: one inference row and one aligned vehicle pose per
    # recorded camera frame. Both must share the same simulation timestamp.
    alignment = one_per_frame(read_csv(run / "ground_truth/alignment.csv"), "alignment", run_id)
    inference = one_per_frame(read_csv(run / "timing/inference.csv"), "inference", run_id)
    annotations = read_csv(run / "ground_truth/annotations.csv")
    predictions = read_csv(run / "predictions/predictions.csv")
    matches = read_csv(run / "evaluation/matches.csv")
    frame_ids = set(inference)
    require(set(alignment) == frame_ids, f"{run_id}: alignment/inference frame set differs")
    require(len(inference) == evaluation["frames"], f"{run_id}: inference/evaluation frame count mismatch")
    for frame_id in frame_ids:
        require(stamp(inference[frame_id]) == stamp(alignment[frame_id]),
                f"{run_id}: alignment/inference timestamp differs at frame {frame_id}")

    # ============================================================
    # Count recorded ground-truth and prediction boxes
    # ============================================================
    # Prepare independent counts from raw GT/prediction files and from
    # the SAVED evaluator matches. Comparing them catches omissions without
    # rerunning the detection matching algorithm or changing its rules.
    gt_by_frame, pred_by_frame, matches_by_frame = Counter(), Counter(), defaultdict(Counter)
    gt_by_class, pred_by_class, match_by_class = Counter(), Counter(), defaultdict(Counter)
    # Preserve instance identity: each GT object occurrence must appear
    # once in the evaluator as either TP or FN (not both, not twice).
    gt_names, matched_gt_names = Counter(), Counter()
    tp_ious = []
    # GT and prediction files may contain multiple objects for the same
    # frame. Confirm that each object belongs to a valid frame and that
    # its timestamp matches that frame's inference timestamp exactly.
    for label, rows in (("ground truth", annotations), ("prediction", predictions)):
        for row in rows:
            frame_id = int(row["frame_id"])
            require(frame_id in frame_ids and stamp(row) == stamp(inference[frame_id]),
                    f"{run_id}: invalid {label} frame/time at {frame_id}")
            class_id = int(row["class_id"])
            require(class_id in (0, 1), f"{run_id}: unsupported class ID {class_id}")
            require(row["class_name"] == ("person" if class_id == 0 else "vehicle"),
                    f"{run_id}: invalid class name")
            if label == "ground truth":
                gt_by_frame[frame_id] += 1
                gt_by_class[class_id] += 1
                gt_names[(frame_id, class_id, row["model_name"])] += 1
            else:
                pred_by_frame[frame_id] += 1
                pred_by_class[class_id] += 1

    # ============================================================
    # Validate saved matches and attach condition metadata
    # ============================================================
    # Match rows encode the frozen evaluator's TP/FP/FN decisions. Attach
    # condition and altitude metadata so later notebooks can group them,
    # but NEVER compute a new IoU match or reclassify an outcome here.
    for row in matches:
        frame_id = int(row["frame_id"])
        require(frame_id in frame_ids, f"{run_id}: match references unknown frame {frame_id}")
        class_id = int(row["class_id"])
        outcome = row["outcome"]
        require(class_id in (0, 1) and outcome in ("TP", "FP", "FN"), f"{run_id}: invalid match")
        require(row["class_name"] == ("person" if class_id == 0 else "vehicle"), f"{run_id}: match class-name mismatch")
        matches_by_frame[frame_id][outcome] += 1
        match_by_class[class_id][outcome] += 1
        if outcome in ("TP", "FN"):
            require(bool(row["gt_model_name"]), f"{run_id}: missing GT name for {outcome}")
            matched_gt_names[(frame_id, class_id, row["gt_model_name"])] += 1
        # A true positive must meet the experiment's IoU >= 0.50 rule.
        if outcome == "TP":
            value = float(row["iou"])
            require(0.5 <= value <= 1.0, f"{run_id}: TP IoU below matching threshold")
            tp_ious.append(value)
        if outcome in ("TP", "FP"):
            confidence = float(row["confidence"])
            require(0 <= confidence <= 1, f"{run_id}: invalid prediction confidence")
        altitude_m = float(alignment[frame_id]["vehicle_z"])
        # Keep one row per evaluated object outcome. Frames with zero
        # detections still appear in frame_metrics.csv below.
        enriched = {
            "run_id": run_id, "frame_id": frame_id, "visual_condition": metadata["visual_condition"],
            "obstacle_density": metadata["obstacle_density"], "landing_status": metadata["target_landing_status"],
            "seed": metadata["seed"], "vehicle_altitude_m": altitude_m, "altitude_band": altitude_band(altitude_m),
            "class_id": class_id, "class_name": row["class_name"], "outcome": outcome,
            "confidence": row["confidence"], "iou": row["iou"],
            "gt_model_name": row["gt_model_name"]
        }
        match_rows.append(enriched)

    # ============================================================
    # Reconcile per-frame counts and timing measurements
    # ============================================================
    # PER-FRAME RECONCILIATION: TP + FN must equal ground truth count;
    # TP + FP must equal prediction count. This runs for EACH frame,
    # including valid frames where YOLO made no predictions at all.
    require(gt_names == matched_gt_names, f"{run_id}: TP/FN GT model identities do not reconcile")
    for frame_id in sorted(frame_ids):
        counts = matches_by_frame[frame_id]
        require(counts["TP"] + counts["FN"] == gt_by_frame[frame_id], f"{run_id}: ground truth/matches disagree for frame {frame_id}")
        require(counts["TP"] + counts["FP"] == pred_by_frame[frame_id], f"{run_id}: predictions/matches disagree for frame {frame_id}")
        # Timing rows measure MODEL INFERENCE only, not camera, ROS 2,
        # communications, landing control or complete end-to-end latency.
        timing = inference[frame_id]
        require(int(timing["detection_count"]) == pred_by_frame[frame_id], f"{run_id}: inference count mismatch frame {frame_id}")
        ms = float(timing["inference_time_ms"])
        fps = float(timing["inference_throughput_fps"])
        require(math.isfinite(ms) and ms > 0 and math.isfinite(fps) and fps > 0,
                f"{run_id}: invalid frame timing")
        altitude_m = float(alignment[frame_id]["vehicle_z"])
        # This is a repeated frame-level observation within a run,
        # NOT an additional independent experimental repetition.
        frame_rows.append({
            "run_id": run_id, "frame_id": frame_id, "sim_time_sec": timing["sim_time_sec"],
            "sim_time_nanosec": timing["sim_time_nanosec"],
            "visual_condition": metadata["visual_condition"], "obstacle_density": metadata["obstacle_density"],
            "landing_status": metadata["target_landing_status"], "seed": metadata["seed"],
            "vehicle_altitude_m": altitude_m, "altitude_band": altitude_band(altitude_m),
            "ground_truth_boxes": gt_by_frame[frame_id], "prediction_boxes": pred_by_frame[frame_id],
            "tp": counts["TP"], "fp": counts["FP"], "fn": counts["FN"],
            "inference_time_ms": ms, "inference_throughput_fps": fps,
        })

    # ============================================================
    # Check run-level and class-level totals against saved summaries
    # ============================================================
    # Aggregate matches back to the source's run-level and class-level
    # summaries, then check saved median latency and throughput. A mismatch
    # invalidates the run rather than being silently "fixed" here.
    for outcome in ("TP", "FP", "FN"):
        require(sum(matches_by_frame[f][outcome] for f in frame_ids) == evaluation[outcome.lower()],
                f"{run_id}: match count {outcome} disagrees with summary")
    require(len(annotations) == evaluation["ground_truth_boxes"] and len(predictions) == evaluation["prediction_boxes"],
            f"{run_id}: input totals disagree with summary")
    for class_id in (0, 1):
        per_class = evaluation["per_class"][str(class_id)]
        require(match_by_class[class_id]["TP"] == per_class["tp"]
                and match_by_class[class_id]["FP"] == per_class["fp"]
                and match_by_class[class_id]["FN"] == per_class["fn"],
                f"{run_id}: per-class match totals disagree")
        require(match_by_class[class_id]["TP"] + match_by_class[class_id]["FN"] == gt_by_class[class_id],
                f"{run_id}: ground truth class count mismatch")
        require(match_by_class[class_id]["TP"] + match_by_class[class_id]["FP"] == pred_by_class[class_id],
                f"{run_id}: prediction class count mismatch")
    compatible_metric(evaluation["mean_tp_iou"], statistics.mean(tp_ious) if tp_ious else None,
                      f"{run_id}: mean TP IoU")
    compatible_metric(evaluation["timing"]["inference_time_ms"]["median"],
                      statistics.median(float(row["inference_time_ms"]) for row in inference.values()),
                      f"{run_id}: median inference latency")
    compatible_metric(evaluation["timing"]["inference_throughput_fps"]["median"],
                      statistics.median(float(row["inference_throughput_fps"]) for row in inference.values()),
                      f"{run_id}: median inference throughput")
    return {
        "frame_rows": frame_rows,
        "match_rows": match_rows,
        "frame_count": len(frame_ids),
        "annotation_count": len(annotations),
        "prediction_count": len(predictions),
        "match_count": len(matches),
    }


# ============================================================
# Validate the frozen dataset and finalize analysis tables
# ============================================================
def main():
    """Validate the frozen input dataset and write auditable derived tables."""

    # ============================================================
    # Check required inputs and protect existing outputs
    # ============================================================
    # Guard against accidental reruns overwriting a previously frozen result.
    # An existing master CSV is REQUIRED; existing finalisation outputs are not.
    require(MASTER.is_file(), f"Master data not found: {MASTER}")
    for name in NEW_OUTPUTS:
        require(not (OUTPUT / name).exists(), f"Refusing to overwrite existing output: {OUTPUT / name}")

    # ============================================================
    # Find the 54 formal runs and match them to the master table
    # ============================================================
    # Restrict discovery to directories: the results/ folder can also contain
    # audit text files whose names start with the same 'formal_v3_' prefix.
    runs = sorted(p for p in RESULTS.glob("formal_v3_*") if p.is_dir())
    require(len(runs) == 54, f"Expected 54 formal run directories, found {len(runs)}")
    master_rows = read_csv(MASTER)
    require(len(master_rows) == 54, f"Expected 54 master rows, found {len(master_rows)}")
    # Map the existing 54-row master dataset by run ID, ensuring that it
    # describes precisely the same run directories we are about to inspect.
    by_id = {row["run_id"]: row for row in master_rows}
    require(len(by_id) == 54, "Duplicate run IDs in master CSV")
    require(set(by_id) == {r.name for r in runs}, "Master CSV run IDs do not match formal directories")

    # Accumulate derived records in memory. Nothing is written until ALL
    # experiments have passed the quality gates below.
    frame_rows, match_rows, manifest = [], [], []
    coverage = defaultdict(set)
    model_hashes, commits = set(), set()
    constant_hashes = defaultdict(set)
    warmup_counts = Counter()
    frame_total, annotation_total, prediction_total, match_total = 0, 0, 0, 0
    print("Checking frozen input data (including the existing structural validator)...")

    # ============================================================
    # Validate every run and collect derived records
    # ============================================================
    # Repeat all required checks for each of the 54 immutable run directories.
    for run_number, run in enumerate(runs, 1):
        run_id = run.name
        for relative_path in INPUT_FILES:
            require((run / relative_path).is_file(), f"{run_id}: missing {relative_path}")

        # Reuse the committed structural validator. This checks saved frames,
        # uniqueness, simulator pose coverage and per-frame prediction counts.
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            passed = validate_run(run)
        require(passed, f"{run_id}: existing structural validator failed:\n{capture.getvalue()}")

        # Cross-check the original run metadata, the saved object-detection
        # evaluation, and the already-created master run-level CSV.
        metadata = read_json(run / "run_metadata.json")
        evaluation = read_json(run / "evaluation/summary.json")
        master = by_id[run_id]
        require(metadata["run_id"] == evaluation["run_id"] == run_id, f"{run_id}: run ID mismatch")
        require(evaluation["experiment_git_commit"] == metadata["git_commit"], f"{run_id}: evaluator experiment commit differs")
        require(evaluation["experiment_git_dirty"] is False and metadata["git_dirty"] is False,
                f"{run_id}: run has dirty experiment Git state")
        require(evaluation["iou_threshold"] == 0.5 and evaluation["confidence_threshold"] == metadata["confidence_threshold"] == 0.25,
                f"{run_id}: unexpected evaluation threshold")
        require(metadata["image_size"] == 640 and metadata["device"] == "cpu"
                and metadata["inference_backend"] == "ultralytics_pytorch", f"{run_id}: operational model configuration changed")
        require(metadata["model_sha256"] == EXPECTED_MODEL_SHA256 and metadata["model_path"] == "models/yolo/yolo26n_final.pt",
                f"{run_id}: unexpected frozen model identity")
        # Record configuration identities for a final across-run equality
        # check. Experimental factors change by design; these controls must not.
        model_hashes.add(metadata["model_sha256"])
        commits.add(metadata["git_commit"])
        for key in ("experiment_config_sha256", "camera_config_sha256", "taxonomy_sha256", "asset_config_sha256"):
            constant_hashes[key].add(metadata[key])
        require(metadata["visual_condition"] in EXPECTED_VISUAL and metadata["obstacle_density"] in EXPECTED_DENSITY
                and metadata["target_landing_status"] in EXPECTED_STATUS and int(metadata["seed"]) in EXPECTED_SEEDS,
                f"{run_id}: unexpected experimental factor")
        # Derive factor values ONLY from metadata. Some filenames spell
        # 'reduced_visibility' incorrectly, so parsing names would be unsafe.
        condition = (
            metadata["visual_condition"],
            metadata["obstacle_density"],
            metadata["target_landing_status"],
        )
        coverage[condition].add(int(metadata["seed"]))
        require(type(metadata["warmup_passed"]) is bool, f"{run_id}: warm-up result not recorded")
        warmup_counts[str(metadata["warmup_passed"]).lower()] += 1
        require(metadata["warmup_stability_fraction"] is not None,
                f"{run_id}: warm-up stability fraction not recorded")

        validate_master_row(master, metadata, evaluation, run_id)

        tables = prepare_frame_tables(run, metadata, evaluation)
        frame_rows.extend(tables["frame_rows"])
        match_rows.extend(tables["match_rows"])
        frame_total += tables["frame_count"]
        annotation_total += tables["annotation_count"]
        prediction_total += tables["prediction_count"]
        match_total += tables["match_count"]
        # Manifest every input needed for audit/reproduction: JSON/CSV files,
        # the run's SDF world snapshot, and ALL recorded frame images.
        # SHA-256 hashes fingerprint file CONTENT, not just paths or dates.
        source_paths = [run / relative_path for relative_path in INPUT_FILES]
        source_paths.extend(sorted((run / "world").glob("*.sdf")))
        source_paths.extend(sorted((run / "frames").glob("frame_*.png")))
        for path in source_paths:
            require(path.is_file(), f"{run_id}: input missing {path}")
            manifest.append({
                "run_id": run_id, "relative_path": path.relative_to(ROOT).as_posix(),
                "bytes": path.stat().st_size, "sha256": sha256_file(path)
            })
        if run_number % 9 == 0:
            print(f"  Checked {run_number}/54 runs")

    # ============================================================
    # Verify experimental coverage and shared configuration
    # ============================================================
    # DATASET-WIDE GATES: 3 visual conditions × 3 densities × 2 zone statuses;
    # each condition must contain the 3 predefined independent run seeds.
    require(len(coverage) == 18, f"Expected 18 exact experimental conditions, found {len(coverage)}")
    require(all(seeds == EXPECTED_SEEDS for seeds in coverage.values()), "Incomplete seed coverage")
    require(len(model_hashes) == 1 and len(commits) == 1 and all(len(v) == 1 for v in constant_hashes.values()),
            "Model/configuration/git identities differ across runs")
    # The frozen protocol documents 1,551 saved evaluation frames in total.
    # Treat a different count as an integrity problem, not a new sample size.
    require(frame_total == 1551, f"Expected 1,551 frozen frames, found {frame_total}")
    require(len(frame_rows) == frame_total and len(match_rows) == match_total, "Internal derived row counts differ")

    # ============================================================
    # Build the validation and provenance report
    # ============================================================
    # Generate a machine-readable audit report. It distinguishes the original
    # experiment Git commit from the analysis commit/working-tree status.
    # Warm-up failures are reported, NOT used to exclude any of the 54 runs.
    report = {
        "status": "PASS", "protocol": "analysis/DETECTION_LATENCY_ANALYSIS_PROTOCOL.md (v1)",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "analysis_git": git_state(), "environment": versions(),
        "script_sha256": sha256_file(Path(__file__)),
        "master_sha256": sha256_file(MASTER),
        "experiment_git_commit": next(iter(commits)),
        "model_sha256": next(iter(model_hashes)),
        "configuration_checksums": {k: next(iter(v)) for k, v in sorted(constant_hashes.items())},
        "run_count": len(runs), "condition_count": len(coverage),
        "seeds_per_condition": sorted(EXPECTED_SEEDS),
        "evaluated_frames": frame_total, "ground_truth_boxes": annotation_total,
        "prediction_boxes": prediction_total, "match_rows": match_total,
        "warmup_passed_runs": warmup_counts["true"],
        "warmup_failed_runs": warmup_counts["false"],
        "manifest_files": len(manifest),
        "quality_gates": {
            "existing_structural_validator": "PASS (54/54)",
            "experimental_condition_coverage": "PASS (18 conditions, 3 seeds each)",
            "metadata_and_evaluation_consistency": "PASS",
            "frame_and_timestamp_alignment": "PASS",
            "match_and_input_count_reconciliation": "PASS",
            "altitude_band_assignment": "PASS",
            "source_file_hashes": "PASS",
        },
        "notes": [
            "Undefined metrics remain empty in run_metrics.csv and are not replaced with zero.",
            "Source matching results are retained; no detection rematching performed.",
            "Run is the independent experimental unit; frames are repeated measurements.",
            "Only data preparation is complete. Descriptive analyses, AP/mAP and figures are separate protocol stages.",
            "Analysis Git dirty=true is recorded as provenance, not a failed experiment gate.",
        ],
    }
    # Sort the manifest for reproducible file ordering. Run and frame rows
    # are already deterministic because directories and frame IDs are sorted.
    frame_columns = list(frame_rows[0])
    match_columns = list(match_rows[0])
    manifest.sort(key=lambda row: row["relative_path"])

    # ============================================================
    # Write derived tables and the validation report
    # ============================================================
    # WRITE OUTPUTS: use exclusive-create mode so existing results remain
    # untouched. Files are written only after all input validations succeed.
    # Each generated CSV is also hashed and referenced by the JSON report.
    # No output files are created until all 54 runs have passed all checks.
    write_csv_new(OUTPUT / "frame_metrics.csv", frame_rows, frame_columns)
    write_csv_new(OUTPUT / "detection_matches.csv", match_rows, match_columns)
    write_csv_new(OUTPUT / "input_manifest.csv", manifest, list(manifest[0]))
    report["derived_output_sha256"] = {
        name: sha256_file(OUTPUT / name)
        for name in ("frame_metrics.csv", "detection_matches.csv", "input_manifest.csv")
    }
    with (OUTPUT / "validation_report.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")
    print("DATA PREPARATION VALIDATION PASSED")
    print(f"Runs: {len(runs)} | Conditions: {len(coverage)} | Frames: {frame_total}")
    print(f"Saved 4 finalisation files to: {OUTPUT}")
    print(f"Analysis working tree dirty: {report['analysis_git']['dirty']}")


# ============================================================
# Run the program
# ============================================================
# Execute only when called as a script, not when imported by another module.
if __name__ == "__main__":
    main()
