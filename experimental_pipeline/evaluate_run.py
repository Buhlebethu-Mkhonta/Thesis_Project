"""Evaluate YOLO predictions against simulator ground truth."""

# ============================================================
# Imports
# ============================================================
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import yaml

from experimental_pipeline.run_metadata import git_state


# ============================================================
# Camera configuration and matching threshold
# ============================================================
ROOT = Path(__file__).resolve().parents[1]
CAMERA_CONFIG = ROOT / "configs" / "camera_config.yaml"
DEFAULT_IOU = 0.50


# ============================================================
# Return the configured camera width and height
# ============================================================
def load_camera_size(path=CAMERA_CONFIG):
    """Return the configured camera width and height."""
    with Path(path).open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    resolution = data["camera"]["resolution"]
    return int(resolution["width"]), int(resolution["height"])


# ============================================================
# Calculate Intersection over Union for two xyxy boxes
# ============================================================
def calculate_iou(a, b):
    """Calculate Intersection over Union for two xyxy boxes."""
    x1 = max(a["x1"], b["x1"])
    y1 = max(a["y1"], b["y1"])
    x2 = min(a["x2"], b["x2"])
    y2 = min(a["y2"], b["y2"])
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a["x2"] - a["x1"]) * max(0.0, a["y2"] - a["y1"])
    area_b = max(0.0, b["x2"] - b["x1"]) * max(0.0, b["y2"] - b["y1"])
    union = area_a + area_b - intersection

    return intersection / union if union > 0 else 0.0


# ============================================================
# Convert one normalized ground-truth box to pixel coordinates
# ============================================================
def gt_to_pixels(row, image_width, image_height):
    """Convert one normalized ground-truth box to pixel coordinates."""
    x_center = float(row["x_center"]) * image_width
    y_center = float(row["y_center"]) * image_height
    width = float(row["width"]) * image_width
    height = float(row["height"]) * image_height

    return {
        "frame_id": int(row["frame_id"]),
        "class_id": int(row["class_id"]),
        "class_name": row["class_name"],
        "model_name": row["model_name"],
        "x1": x_center - width / 2,
        "y1": y_center - height / 2,
        "x2": x_center + width / 2,
        "y2": y_center + height / 2,
    }


# ============================================================
# Load ground-truth boxes grouped by frame
# ============================================================
def load_ground_truth(path, image_width, image_height):
    """Load ground-truth boxes grouped by frame."""
    frames = defaultdict(list)

    with Path(path).open("r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            box = gt_to_pixels(row, image_width, image_height)
            frames[box["frame_id"]].append(box)

    return frames


# ============================================================
# Load YOLO predictions grouped by frame
# ============================================================
def load_predictions(path):
    """Load YOLO predictions grouped by frame."""
    frames = defaultdict(list)

    with Path(path).open("r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            prediction = {
                "frame_id": int(row["frame_id"]),
                "class_id": int(row["class_id"]),
                "class_name": row["class_name"],
                "confidence": float(row["confidence"]),
                "x1": float(row["x1"]),
                "y1": float(row["y1"]),
                "x2": float(row["x2"]),
                "y2": float(row["y2"]),
            }

            if not 0 <= prediction["confidence"] <= 1:
                raise ValueError("Prediction confidence must be between 0 and 1.")

            if prediction["x2"] <= prediction["x1"] or prediction["y2"] <= prediction["y1"]:
                raise ValueError("Prediction box has invalid dimensions.")

            frames[prediction["frame_id"]].append(prediction)

    return frames


# ============================================================
# Match predictions to ground truth
# ============================================================
def match_frame(ground_truth, predictions, iou_threshold=DEFAULT_IOU):
    """
    Match predictions to ground truth.

    Rules:
    - same class only
    - IoU must be >= threshold
    - one prediction can match only one GT box
    - one GT box can match only one prediction
    - predictions are processed from highest confidence to lowest
    """

    if not 0 < iou_threshold <= 1:
        raise ValueError("IoU threshold must be between 0 and 1.")

    # Removing matched indices prevents duplicate predictions from claiming the same object.
    unmatched_gt = set(range(len(ground_truth)))
    results = []

    # ============================================================
    # Match predictions in descending confidence order
    # ============================================================
    # Higher-confidence predictions get the first chance to claim a matching box.
    predictions = sorted(predictions, key=lambda prediction: prediction["confidence"], reverse=True)

    for prediction in predictions:
        best_gt = None
        best_iou = 0.0

        for gt_index in unmatched_gt:
            gt = ground_truth[gt_index]

            if prediction["class_id"] != gt["class_id"]:
                continue

            iou = calculate_iou(prediction, gt)

            if iou > best_iou:
                best_iou = iou
                best_gt = gt_index

        if best_gt is not None and best_iou >= iou_threshold:
            gt = ground_truth[best_gt]
            unmatched_gt.remove(best_gt)

            results.append(
                {
                    "outcome": "TP",
                    "class_id": prediction["class_id"],
                    "class_name": prediction["class_name"],
                    "confidence": prediction["confidence"],
                    "iou": best_iou,
                    "ground_truth": gt,
                }
            )

        else:
            results.append(
                {
                    "outcome": "FP",
                    "class_id": prediction["class_id"],
                    "class_name": prediction["class_name"],
                    "confidence": prediction["confidence"],
                    "iou": best_iou,
                    "ground_truth": None,
                }
            )

    for gt_index in sorted(unmatched_gt):
        gt = ground_truth[gt_index]

        results.append(
            {
                "outcome": "FN",
                "class_id": gt["class_id"],
                "class_name": gt["class_name"],
                "confidence": None,
                "iou": None,
                "ground_truth": gt,
            }
        )

    return results


# ============================================================
# Calculate detection counts and metrics; use None for undefined ratios
# ============================================================
def summarize(results):
    """Calculate detection counts and metrics; use None for undefined ratios.

    TP means a matched detection, FP an unmatched prediction, and FN an
    unmatched ground-truth object. An undefined metric must not become zero.
    """
    tp = sum(r["outcome"] == "TP" for r in results)
    fp = sum(r["outcome"] == "FP" for r in results)
    fn = sum(r["outcome"] == "FN" for r in results)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None

    if precision is None or recall is None:
        f1 = None
    elif precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)

    matched_ious = [r["iou"] for r in results if r["outcome"] == "TP"]
    mean_iou = statistics.mean(matched_ious) if matched_ious else None

    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1, "mean_tp_iou": mean_iou}


# ============================================================
# Calculate basic detector timing statistics
# ============================================================
def load_timing(path):
    """Calculate basic detector timing statistics."""
    inference_ms = []
    fps = []

    with Path(path).open("r", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            inference_ms.append(float(row["inference_time_ms"]))
            fps.append(float(row["inference_throughput_fps"]))

    if not inference_ms:
        raise ValueError("Inference timing file contains no rows.")

    return {
        "inference_time_ms": {
            "mean": statistics.mean(inference_ms),
            "median": statistics.median(inference_ms),
            "min": min(inference_ms),
            "max": max(inference_ms),
        },
        "inference_throughput_fps": {
            "mean": statistics.mean(fps),
            "median": statistics.median(fps),
            "min": min(fps),
            "max": max(fps),
        },
    }


# ============================================================
# Evaluate one completed experiment run
# ============================================================
def evaluate_run(run_directory, iou_threshold=DEFAULT_IOU, camera_config=CAMERA_CONFIG, overwrite=False):
    """Evaluate one completed experiment run."""

    run = Path(run_directory)
    gt_path = run / "ground_truth" / "annotations.csv"
    prediction_path = run / "predictions" / "predictions.csv"
    timing_path = run / "timing" / "inference.csv"
    metadata_path = run / "run_metadata.json"
    required_files = [gt_path, prediction_path, timing_path, metadata_path]

    for path in required_files:
        if not path.is_file():
            raise FileNotFoundError(f"Required file not found: {path}")

    # ============================================================
    # Evaluate the complete recorded frame set
    # ============================================================
    # Evaluate every recorded frame, including frames with no detections or annotations.
    frame_paths = sorted((run / "frames").glob("frame_*.png"))

    if not frame_paths:
        raise ValueError("No recorded frames found.")

    frame_ids = [int(path.stem.split("_")[-1]) for path in frame_paths]
    image_width, image_height = load_camera_size(camera_config)
    ground_truth = load_ground_truth(gt_path, image_width, image_height)
    predictions = load_predictions(prediction_path)
    all_results = []

    for frame_id in frame_ids:
        frame_results = match_frame(ground_truth.get(frame_id, []), predictions.get(frame_id, []), iou_threshold)

        for result in frame_results:
            result["frame_id"] = frame_id
            all_results.append(result)

    metrics = summarize(all_results)
    gt_count = sum(len(boxes) for boxes in ground_truth.values())
    prediction_count = sum(len(boxes) for boxes in predictions.values())

    # ============================================================
    # Reconcile total boxes and detection outcomes
    # ============================================================
    # Every input box must be counted once; mismatches can reveal missing frame records.
    if metrics["tp"] + metrics["fn"] != gt_count:
        raise RuntimeError("Ground-truth count check failed.")

    if metrics["tp"] + metrics["fp"] != prediction_count:
        raise RuntimeError("Prediction count check failed.")

    # ============================================================
    # Per-class metrics
    # ============================================================
    per_class = {}

    for class_id in sorted({r["class_id"] for r in all_results}):
        class_results = [r for r in all_results if r["class_id"] == class_id]
        class_metrics = summarize(class_results)
        per_class[str(class_id)] = {"class_name": class_results[0]["class_name"], **class_metrics}

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    evaluation_commit, evaluation_dirty = git_state(ROOT)

    summary = {
        "run_id": metadata.get("run_id", run.name),
        "experiment_git_commit": metadata.get("git_commit"),
        "experiment_git_dirty": metadata.get("git_dirty"),
        "evaluation_git_commit": evaluation_commit,
        "evaluation_git_dirty": evaluation_dirty,
        "iou_threshold": iou_threshold,
        "confidence_threshold": metadata.get("confidence_threshold"),
        "frames": len(frame_ids),
        "ground_truth_boxes": gt_count,
        "prediction_boxes": prediction_count,
        "tp": metrics["tp"],
        "fp": metrics["fp"],
        "fn": metrics["fn"],
        "precision": metrics["precision"],
        "recall": metrics["recall"],
        "f1": metrics["f1"],
        "mean_tp_iou": metrics["mean_tp_iou"],
        "per_class": per_class,
        "timing": load_timing(timing_path),
        "note": "These metrics use live predictions recorded at the operational confidence threshold. They are not AP or mAP.",
    }

    # ============================================================
    # Save evaluation results
    # ============================================================
    output_dir = run / "evaluation"
    output_dir.mkdir(exist_ok=True)

    matches_path = output_dir / "matches.csv"
    summary_path = output_dir / "summary.json"

    if not overwrite and (matches_path.exists() or summary_path.exists()):
        raise FileExistsError("Evaluation already exists. Use --overwrite only for development runs.")

    with matches_path.open("w", newline="", encoding="utf-8") as f:
        fields = ["frame_id", "class_id", "class_name", "outcome", "confidence", "iou", "gt_model_name"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()

        for result in all_results:
            gt = result["ground_truth"]

            writer.writerow(
                {
                    "frame_id": result["frame_id"],
                    "class_id": result["class_id"],
                    "class_name": result["class_name"],
                    "outcome": result["outcome"],
                    "confidence": "" if result["confidence"] is None else result["confidence"],
                    "iou": "" if result["iou"] is None else result["iou"],
                    "gt_model_name": "" if gt is None else gt["model_name"],
                }
            )

    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("RUN EVALUATION COMPLETED")
    print(f"Frames: {len(frame_ids)}")
    print(f"Ground-truth boxes: {gt_count}")
    print(f"Prediction boxes: {prediction_count}")
    print(f"TP: {metrics['tp']} | FP: {metrics['fp']} | FN: {metrics['fn']}")
    print(f"Precision: {metrics['precision']}")
    print(f"Recall: {metrics['recall']}")
    print(f"F1: {metrics['f1']}")
    print(f"Mean TP IoU: {metrics['mean_tp_iou']}")
    print(f"Output: {output_dir}")

    return summary


# ============================================================
# Command-line interface
# ============================================================
def main():
    """Read command-line settings and evaluate one recorded run."""
    parser = argparse.ArgumentParser(description="Evaluate one completed experiment run.")
    parser.add_argument("run_directory")
    parser.add_argument("--iou-threshold", type=float, default=DEFAULT_IOU)
    parser.add_argument("--camera-config", default=str(CAMERA_CONFIG))
    parser.add_argument("--overwrite", action="store_true")

    args = parser.parse_args()

    evaluate_run(
        args.run_directory, iou_threshold=args.iou_threshold, camera_config=args.camera_config, overwrite=args.overwrite
    )


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
