"""Inspect false positives in the selected VisDrone test-dev image.

Run from thesis project root:
  uv run --locked python external_validation/visdrone_pilot/inspect_visdrone_errors.py

Preserves the frozen evaluation settings; does not alter weights or existing runs.
"""

# ============================================================
# Imports
# ============================================================
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

# ============================================================
# Locate the project for shared evaluation imports
# ============================================================
# Make thesis package imports available when invoked by file path.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from PIL import Image, ImageDraw
from ultralytics import YOLO

from experimental_pipeline.evaluate_run import calculate_iou, match_frame, summarize

ROOT = Path(__file__).resolve().parents[2]
CASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = CASE_DIR / "evaluation"
MODEL_PATH = ROOT / "models/yolo/yolo26n_final.pt"
EXPECTED_HASH = "e390a4db0f809dc6e7d6bb2aae96ef2b662b60c15da5d6982d106338c9cb0661"
NAMES = {0: "person", 1: "vehicle"}


# ============================================================
# Inspect the frozen VisDrone validation case
# ============================================================
def main() -> None:
    """Inspect the frozen case and save false-positive evidence beside it."""

    # ============================================================
    # Locate the validation inputs and verify the frozen checkpoint
    # ============================================================
    metadata = json.loads((CASE_DIR / "metadata.json").read_text(encoding="utf-8"))
    image_path = CASE_DIR / metadata["image"]
    label_path = CASE_DIR / "labels_two_class.txt"
    for file_path in [image_path, label_path, MODEL_PATH]:
        if not file_path.is_file():
            raise FileNotFoundError(file_path)

    digest = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
    if digest != EXPECTED_HASH:
        raise RuntimeError(f"Frozen checkpoint hash mismatch: {digest}")

    with Image.open(image_path) as source:
        image = source.convert("RGB")
    width, height = image.size

    # ============================================================
    # Convert normalized labels to ground-truth pixel boxes
    # ============================================================
    ground_truth = []
    for index, line in enumerate(label_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError(f"Invalid YOLO label on line {index}: {line}")
        cls, xc, yc, w, h = map(float, parts)
        cls = int(cls)
        if cls not in NAMES:
            raise ValueError(f"Unknown class {cls} on line {index}")
        ground_truth.append({
            "class_id": cls,
            "class_name": NAMES[cls],
            "x1": (xc - w / 2) * width,
            "y1": (yc - h / 2) * height,
            "x2": (xc + w / 2) * width,
            "y2": (yc + h / 2) * height,
        })

    # ============================================================
    # Load the model and run warm-up and measured inference
    # ============================================================
    model = YOLO(str(MODEL_PATH))
    if {int(i): name for i, name in model.names.items()} != NAMES:
        raise RuntimeError(f"Unexpected class names: {model.names}")

    opts = dict(source=str(image_path), conf=0.25, imgsz=640, device="cpu", verbose=False)
    for _ in range(10):
        model.predict(**opts)
    result = model.predict(**opts)[0]

    # ============================================================
    # Convert detector outputs into prediction records
    # ============================================================
    predictions = []
    for box in result.boxes:
        cls = int(box.cls[0].item())
        x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
        predictions.append({
            "class_id": cls,
            "class_name": NAMES[cls],
            "confidence": float(box.conf[0].item()),
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
        })

    # ============================================================
    # Match predictions to ground truth and inspect false positives
    # ============================================================
    # match_frame returns one row per prediction in descending confidence order,
    # followed by unmatched ground truths (FN rows).
    sorted_predictions = sorted(predictions, key=lambda p: p["confidence"], reverse=True)
    matches = match_frame(ground_truth, predictions, iou_threshold=0.50)
    prediction_outcomes = matches[:len(predictions)]
    OUTPUT_DIR.mkdir(exist_ok=True)

    fp_rows = []
    drawing = ImageDraw.Draw(image)
    for index, (pred, outcome) in enumerate(zip(sorted_predictions, prediction_outcomes), start=1):
        if outcome["outcome"] != "FP":
            continue
        # Report the closest same-class overlap even when it misses the TP threshold.
        best_iou = 0.0
        for ground_truth_box in ground_truth:
            if ground_truth_box["class_id"] == pred["class_id"]:
                best_iou = max(best_iou, calculate_iou(pred, ground_truth_box))
        x1, y1, x2, y2 = (pred[key] for key in ("x1", "y1", "x2", "y2"))
        fp_rows.append({
            "prediction_rank": index,
            "class": pred["class_name"],
            "confidence": round(pred["confidence"], 6),
            "x1": round(x1, 1), "y1": round(y1, 1),
            "x2": round(x2, 1), "y2": round(y2, 1),
            "best_same_class_gt_iou": round(best_iou, 4),
        })
        drawing.rectangle([x1, y1, x2, y2], outline="red", width=5)
        caption = f"FP {len(fp_rows)}: {pred['class_name']} {pred['confidence']:.3f}"
        text_y = max(0, int(y1) - 19)
        drawing.text((int(x1), text_y), caption, fill="red", stroke_width=2, stroke_fill="white")

    # ============================================================
    # Save the false-positive overlay, table, and summary
    # ============================================================
    image_path_out = OUTPUT_DIR / "false_positive_overlay.jpg"
    image.save(image_path_out, quality=95)

    csv_path = OUTPUT_DIR / "false_positives.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=[
            "prediction_rank", "class", "confidence", "x1", "y1", "x2", "y2",
            "best_same_class_gt_iou",
        ])
        writer.writeheader()
        writer.writerows(fp_rows)

    metrics = summarize(matches)
    report = {
        "image": image_path.name,
        "model_sha256": digest,
        "settings": {"confidence": 0.25, "imgsz": 640, "iou": 0.50, "device": "cpu", "warmups": 10},
        "gt_count": len(ground_truth),
        "prediction_count": len(predictions),
        "overall": metrics,
        "false_positives": fp_rows,
    }
    (OUTPUT_DIR / "inspection_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report, indent=2))
    print(f"\nOverlay: {image_path_out}\nCSV: {csv_path}")
    if (len(ground_truth), len(predictions), metrics["tp"], metrics["fp"], metrics["fn"]) != (15, 17, 15, 2, 0):
        print("WARNING: This inference does not reproduce the earlier 15 GT / 17 pred / 15 TP / 2 FP / 0 FN result.")


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
