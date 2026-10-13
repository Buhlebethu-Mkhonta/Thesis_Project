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

# -----------------------------------------------------------------------------
# Paths and dependencies
# -----------------------------------------------------------------------------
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
# -----------------------------------------------------------------------------
# Frozen protocol constants: changing these requires a new protocol version.
# -----------------------------------------------------------------------------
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


# -----------------------------------------------------------------------------
# Small I/O and validation helpers
# -----------------------------------------------------------------------------
def require(condition, message):
    """Fail immediately when a required quality gate is not satisfied."""
    if not condition:
        raise ValueError(message)


def read_csv(path):
    """Read a CSV and reject malformed rows rather than silently skipping them."""
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        require(reader.fieldnames is not None, f"Missing CSV header: {path}")
        rows = list(reader)
    require(all(None not in row and None not in row.values() for row in rows), f"Malformed CSV: {path}")
    return rows


def read_json(path):
    """Load a saved experiment metadata or evaluation JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path):
    """Hash file bytes in chunks, so large PNG/SDF files fit in limited RAM."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stamp(row):
    """Represent a simulator timestamp as an EXACT (seconds, nanoseconds) pair.

    Avoid floating-point rounding when checking if different files describe
    the same camera frame.
    """
    sec = int(row["sim_time_sec"])
    nanosec = int(row["sim_time_nanosec"])
    require(sec >= 0 and 0 <= nanosec < 1_000_000_000, "Invalid simulation timestamp")
    return sec, nanosec


def one_per_frame(rows, label, run_id):
    """Index per-frame records and reject repeated or invalid frame IDs.

    Alignment and inference have one row per frame. Predictions, ground truth
    and matches may have MANY rows per frame, so those files use other logic.
    """
    result = {}
    for row in rows:
        fid = int(row["frame_id"])
        require(fid > 0 and fid not in result, f"{run_id}: duplicate/invalid {label} frame {fid}")
        result[fid] = row
    return result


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


def altitude_band(z):
    """Assign each frame to exactly one of the protocol's altitude intervals.

    Lower bounds are inclusive. The 10 m and 15 m boundaries belong to the
    higher band; 20 m is included in the highest band. Values outside the
    evaluated 5–20 m range are errors, not observations to silently discard.
    """
    if 5.0 <= z < 10.0:
        return "low_5_to_10m"
    if 10.0 <= z < 15.0:
        return "medium_10_to_15m"
    if 15.0 <= z <= 20.0:
        return "high_15_to_20m"
    raise ValueError(f"Altitude {z!r} m lies outside predefined bands [5, 20]")


# -----------------------------------------------------------------------------
# Reproducibility helpers
# -----------------------------------------------------------------------------
def git_state():
    """Record analysis-time Git commit and whether local changes are present.

    An uncommitted analysis script is documented here; this is separate from
    the clean experiment Git state required for all 54 original runs.
    """
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, check=True,
                              capture_output=True, text=True).stdout.strip()
    return {"commit": git("rev-parse", "HEAD"),
            "dirty": bool(git("status", "--porcelain", "--untracked-files=all"))}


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


def write_csv_new(path, rows, columns):
    """Create a CSV only if it does not already exist ('x' mode)."""
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


# -----------------------------------------------------------------------------
# Main workflow: complete all quality gates before writing any derived files.
# -----------------------------------------------------------------------------
def main():
    """Validate the frozen input dataset and write auditable derived tables."""

    # Guard against accidental reruns overwriting a previously frozen result.
    # An existing master CSV is REQUIRED; existing finalisation outputs are not.
    require(MASTER.is_file(), f"Master data not found: {MASTER}")
    for name in NEW_OUTPUTS:
        require(not (OUTPUT / name).exists(), f"Refusing to overwrite existing output: {OUTPUT / name}")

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

    # -------------------------------------------------------------------------
    # Repeat all required checks for each of the 54 immutable run directories.
    # -------------------------------------------------------------------------
    for i, run in enumerate(runs, 1):
        rid = run.name
        for rel in INPUT_FILES:
            require((run / rel).is_file(), f"{rid}: missing {rel}")

        # Reuse the committed structural validator. This checks saved frames,
        # uniqueness, simulator pose coverage and per-frame prediction counts.
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            passed = validate_run(run)
        require(passed, f"{rid}: existing structural validator failed:\n{capture.getvalue()}")

        # Cross-check the original run metadata, the saved object-detection
        # evaluation, and the already-created master run-level CSV.
        m = read_json(run / "run_metadata.json")
        e = read_json(run / "evaluation/summary.json")
        master = by_id[rid]
        require(m["run_id"] == e["run_id"] == rid, f"{rid}: run ID mismatch")
        require(e["experiment_git_commit"] == m["git_commit"], f"{rid}: evaluator experiment commit differs")
        require(e["experiment_git_dirty"] is False and m["git_dirty"] is False,
                f"{rid}: run has dirty experiment Git state")
        require(e["iou_threshold"] == 0.5 and e["confidence_threshold"] == m["confidence_threshold"] == 0.25,
                f"{rid}: unexpected evaluation threshold")
        require(m["image_size"] == 640 and m["device"] == "cpu"
                and m["inference_backend"] == "ultralytics_pytorch", f"{rid}: operational model configuration changed")
        require(m["model_sha256"] == EXPECTED_MODEL_SHA256 and m["model_path"] == "models/yolo/yolo26n_final.pt",
                f"{rid}: unexpected frozen model identity")
        # Record configuration identities for a final across-run equality
        # check. Experimental factors change by design; these controls must not.
        model_hashes.add(m["model_sha256"])
        commits.add(m["git_commit"])
        for key in ("experiment_config_sha256", "camera_config_sha256", "taxonomy_sha256", "asset_config_sha256"):
            constant_hashes[key].add(m[key])
        require(m["visual_condition"] in EXPECTED_VISUAL and m["obstacle_density"] in EXPECTED_DENSITY
                and m["target_landing_status"] in EXPECTED_STATUS and int(m["seed"]) in EXPECTED_SEEDS,
                f"{rid}: unexpected experimental factor")
        # Derive factor values ONLY from metadata. Some filenames spell
        # 'reduced_visibility' incorrectly, so parsing names would be unsafe.
        coverage[(m["visual_condition"], m["obstacle_density"], m["target_landing_status"])].add(int(m["seed"]))
        require(type(m["warmup_passed"]) is bool, f"{rid}: warm-up result not recorded")
        warmup_counts[str(m["warmup_passed"]).lower()] += 1
        require(m["warmup_stability_fraction"] is not None,
                f"{rid}: warm-up stability fraction not recorded")

        # Refuse to continue if a master CSV row disagrees with the original
        # metadata/summary. We do not repair or replace any source measurements.
        for key, source in (("visual_condition", "visual_condition"),
                            ("obstacle_density", "obstacle_density"),
                            ("landing_status", "target_landing_status"),
                            ("seed", "seed"), ("frames", "frames"),
                            ("ground_truth_boxes", "ground_truth_boxes"),
                            ("prediction_boxes", "prediction_boxes"),
                            ("tp", "tp"), ("fp", "fp"), ("fn", "fn")):
            true = m[source] if key in ("visual_condition", "obstacle_density", "landing_status", "seed") else e[source]
            require(str(master[key]) == str(true), f"{rid}: master CSV {key} differs from source")
        for metric in ("precision", "recall", "f1", "mean_tp_iou"):
            value = master[metric]
            compatible_metric(None if value == "" else float(value), e[metric], f"{rid}: master {metric}")
        for clsid, prefix in (("0", "person"), ("1", "vehicle")):
            cls = e["per_class"].get(clsid)
            require(cls is not None and cls["class_name"] == prefix, f"{rid}: missing/wrong class {prefix}")
            for metric in ("precision", "recall"):
                value = master[f"{prefix}_{metric}"]
                compatible_metric(None if value == "" else float(value), cls[metric], f"{rid}: {prefix} {metric}")
        compatible_metric(float(master["median_inference_ms"]),
                          e["timing"]["inference_time_ms"]["median"], f"{rid}: latency")
        compatible_metric(float(master["median_inference_fps"]),
                          e["timing"]["inference_throughput_fps"]["median"], f"{rid}: fps")

        # ---------------------------------------------------------------------
        # FRAME ALIGNMENT: one inference row and one aligned vehicle pose per
        # recorded camera frame. Both must share the same simulation timestamp.
        # ---------------------------------------------------------------------
        alignment = one_per_frame(read_csv(run / "ground_truth/alignment.csv"), "alignment", rid)
        inference = one_per_frame(read_csv(run / "timing/inference.csv"), "inference", rid)
        annotations = read_csv(run / "ground_truth/annotations.csv")
        predictions = read_csv(run / "predictions/predictions.csv")
        matches = read_csv(run / "evaluation/matches.csv")
        frame_ids = set(inference)
        require(set(alignment) == frame_ids, f"{rid}: alignment/inference frame set differs")
        require(len(inference) == e["frames"], f"{rid}: inference/evaluation frame count mismatch")
        for fid in frame_ids:
            require(stamp(inference[fid]) == stamp(alignment[fid]),
                    f"{rid}: alignment/inference timestamp differs at frame {fid}")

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
                fid = int(row["frame_id"])
                require(fid in frame_ids and stamp(row) == stamp(inference[fid]),
                        f"{rid}: invalid {label} frame/time at {fid}")
                clsid = int(row["class_id"])
                require(clsid in (0, 1), f"{rid}: unsupported class ID {clsid}")
                require(row["class_name"] == ("person" if clsid == 0 else "vehicle"),
                        f"{rid}: invalid class name")
                if label == "ground truth":
                    gt_by_frame[fid] += 1
                    gt_by_class[clsid] += 1
                    gt_names[(fid, clsid, row["model_name"])] += 1
                else:
                    pred_by_frame[fid] += 1
                    pred_by_class[clsid] += 1
        # Match rows encode the frozen evaluator's TP/FP/FN decisions. Attach
        # condition and altitude metadata so later notebooks can group them,
        # but NEVER compute a new IoU match or reclassify an outcome here.
        for row in matches:
            fid = int(row["frame_id"])
            require(fid in frame_ids, f"{rid}: match references unknown frame {fid}")
            clsid = int(row["class_id"])
            outcome = row["outcome"]
            require(clsid in (0, 1) and outcome in ("TP", "FP", "FN"), f"{rid}: invalid match")
            require(row["class_name"] == ("person" if clsid == 0 else "vehicle"), f"{rid}: match class-name mismatch")
            matches_by_frame[fid][outcome] += 1
            match_by_class[clsid][outcome] += 1
            if outcome in ("TP", "FN"):
                require(bool(row["gt_model_name"]), f"{rid}: missing GT name for {outcome}")
                matched_gt_names[(fid, clsid, row["gt_model_name"])] += 1
            # A true positive must meet the experiment's IoU >= 0.50 rule.
            if outcome == "TP":
                value = float(row["iou"])
                require(0.5 <= value <= 1.0, f"{rid}: TP IoU below matching threshold")
                tp_ious.append(value)
            if outcome in ("TP", "FP"):
                conf = float(row["confidence"])
                require(0 <= conf <= 1, f"{rid}: invalid prediction confidence")
            z = float(alignment[fid]["vehicle_z"])
            # Keep one row per evaluated object outcome. Frames with zero
            # detections still appear in frame_metrics.csv below.
            enriched = {
                "run_id": rid, "frame_id": fid, "visual_condition": m["visual_condition"],
                "obstacle_density": m["obstacle_density"], "landing_status": m["target_landing_status"],
                "seed": m["seed"], "vehicle_altitude_m": z, "altitude_band": altitude_band(z),
                "class_id": clsid, "class_name": row["class_name"], "outcome": outcome,
                "confidence": row["confidence"], "iou": row["iou"],
                "gt_model_name": row["gt_model_name"]
            }
            match_rows.append(enriched)
        # ---------------------------------------------------------------------
        # PER-FRAME RECONCILIATION: TP + FN must equal ground truth count;
        # TP + FP must equal prediction count. This runs for EACH frame,
        # including valid frames where YOLO made no predictions at all.
        # ---------------------------------------------------------------------
        require(gt_names == matched_gt_names, f"{rid}: TP/FN GT model identities do not reconcile")
        for fid in sorted(frame_ids):
            c = matches_by_frame[fid]
            require(c["TP"] + c["FN"] == gt_by_frame[fid], f"{rid}: ground truth/matches disagree for frame {fid}")
            require(c["TP"] + c["FP"] == pred_by_frame[fid], f"{rid}: predictions/matches disagree for frame {fid}")
            # Timing rows measure MODEL INFERENCE only, not camera, ROS 2,
            # communications, landing control or complete end-to-end latency.
            timing = inference[fid]
            require(int(timing["detection_count"]) == pred_by_frame[fid], f"{rid}: inference count mismatch frame {fid}")
            ms = float(timing["inference_time_ms"])
            fps = float(timing["inference_throughput_fps"])
            require(math.isfinite(ms) and ms > 0 and math.isfinite(fps) and fps > 0,
                    f"{rid}: invalid frame timing")
            z = float(alignment[fid]["vehicle_z"])
            # This is a repeated frame-level observation within a run,
            # NOT an additional independent experimental repetition.
            frame_rows.append({
                "run_id": rid, "frame_id": fid, "sim_time_sec": timing["sim_time_sec"],
                "sim_time_nanosec": timing["sim_time_nanosec"],
                "visual_condition": m["visual_condition"], "obstacle_density": m["obstacle_density"],
                "landing_status": m["target_landing_status"], "seed": m["seed"],
                "vehicle_altitude_m": z, "altitude_band": altitude_band(z),
                "ground_truth_boxes": gt_by_frame[fid], "prediction_boxes": pred_by_frame[fid],
                "tp": c["TP"], "fp": c["FP"], "fn": c["FN"],
                "inference_time_ms": ms, "inference_throughput_fps": fps,
            })
        # Aggregate matches back to the source's run-level and class-level
        # summaries, then check saved median latency and throughput. A mismatch
        # invalidates the run rather than being silently "fixed" here.
        for outcome in ("TP", "FP", "FN"):
            require(sum(matches_by_frame[f][outcome] for f in frame_ids) == e[outcome.lower()],
                    f"{rid}: match count {outcome} disagrees with summary")
        require(len(annotations) == e["ground_truth_boxes"] and len(predictions) == e["prediction_boxes"],
                f"{rid}: input totals disagree with summary")
        for clsid in (0, 1):
            per_class = e["per_class"][str(clsid)]
            require(match_by_class[clsid]["TP"] == per_class["tp"]
                    and match_by_class[clsid]["FP"] == per_class["fp"]
                    and match_by_class[clsid]["FN"] == per_class["fn"],
                    f"{rid}: per-class match totals disagree")
            require(match_by_class[clsid]["TP"] + match_by_class[clsid]["FN"] == gt_by_class[clsid],
                    f"{rid}: ground truth class count mismatch")
            require(match_by_class[clsid]["TP"] + match_by_class[clsid]["FP"] == pred_by_class[clsid],
                    f"{rid}: prediction class count mismatch")
        compatible_metric(e["mean_tp_iou"], statistics.mean(tp_ious) if tp_ious else None,
                          f"{rid}: mean TP IoU")
        compatible_metric(e["timing"]["inference_time_ms"]["median"],
                          statistics.median(float(row["inference_time_ms"]) for row in inference.values()),
                          f"{rid}: median inference latency")
        compatible_metric(e["timing"]["inference_throughput_fps"]["median"],
                          statistics.median(float(row["inference_throughput_fps"]) for row in inference.values()),
                          f"{rid}: median inference throughput")

        frame_total += len(frame_ids)
        annotation_total += len(annotations)
        prediction_total += len(predictions)
        match_total += len(matches)
        # Manifest every input needed for audit/reproduction: JSON/CSV files,
        # the run's SDF world snapshot, and ALL recorded frame images.
        # SHA-256 hashes fingerprint file CONTENT, not just paths or dates.
        source_paths = [run / rel for rel in INPUT_FILES]
        source_paths.extend(sorted((run / "world").glob("*.sdf")))
        source_paths.extend(sorted((run / "frames").glob("frame_*.png")))
        for path in source_paths:
            require(path.is_file(), f"{rid}: input missing {path}")
            manifest.append({
                "run_id": rid, "relative_path": path.relative_to(ROOT).as_posix(),
                "bytes": path.stat().st_size, "sha256": sha256_file(path)
            })
        if i % 9 == 0:
            print(f"  Checked {i}/54 runs")

    # -------------------------------------------------------------------------
    # DATASET-WIDE GATES: 3 visual conditions × 3 densities × 2 zone statuses;
    # each condition must contain the 3 predefined independent run seeds.
    # -------------------------------------------------------------------------
    require(len(coverage) == 18, f"Expected 18 exact experimental conditions, found {len(coverage)}")
    require(all(seeds == EXPECTED_SEEDS for seeds in coverage.values()), "Incomplete seed coverage")
    require(len(model_hashes) == 1 and len(commits) == 1 and all(len(v) == 1 for v in constant_hashes.values()),
            "Model/configuration/git identities differ across runs")
    # The frozen protocol documents 1,551 saved evaluation frames in total.
    # Treat a different count as an integrity problem, not a new sample size.
    require(frame_total == 1551, f"Expected 1,551 frozen frames, found {frame_total}")
    require(len(frame_rows) == frame_total and len(match_rows) == match_total, "Internal derived row counts differ")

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

    # -------------------------------------------------------------------------
    # WRITE OUTPUTS: use exclusive-create mode so existing results remain
    # untouched. Files are written only after all input validations succeed.
    # Each generated CSV is also hashed and referenced by the JSON report.
    # -------------------------------------------------------------------------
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


# Execute only when called as a script, not when imported by another module.
if __name__ == "__main__":
    main()
