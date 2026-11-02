"""Create a thesis figure from an actual recorded frame and its simulator ground truth.

Place this script in the Thesis_Project repository root and run it there.
It reuses the project's existing ground_truth.visualize_run functions.
It does not use YOLO predictions or recompute ground truth.
"""

# ============================================================
# Imports
# ============================================================
import argparse
import hashlib
import json
from pathlib import Path

import cv2

from ground_truth.visualize_run import draw_ground_truth, load_ground_truth


# ============================================================
# Return a content checksum for the figure's source-data record
# ============================================================
def sha256_file(path: Path) -> str:
    """Return a content checksum for the figure's source-data record."""
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


# ============================================================
# Command-line interface
# ============================================================
def main() -> None:
    """Select a recorded frame, draw its ground truth, and save provenance."""

    # ============================================================
    # Read the run, frame, and output arguments
    # ============================================================
    parser = argparse.ArgumentParser(
        description="Overlay recorded simulator ground-truth boxes on a camera frame."
    )
    parser.add_argument("run", type=Path, help="Path to one completed formal_v3 run")
    parser.add_argument(
        "--frame", type=int, default=None,
        help="Exact frame ID. By default, use the recorded frame with most GT boxes.",
    )
    parser.add_argument(
        "--output", type=Path,
        default=Path("analysis/figures/figure_4_6_ground_truth.png"),
        help="Output PNG path (original frames are never modified).",
    )
    args = parser.parse_args()

    run = args.run.resolve()
    frames_dir = run / "frames"
    annotations_path = run / "ground_truth" / "annotations.csv"

    if not run.is_dir():
        parser.error(f"Run directory not found: {run}")
    if not annotations_path.is_file():
        parser.error(f"Ground-truth annotations missing: {annotations_path}")

    # ============================================================
    # Find saved frames and select one with ground-truth annotations
    # ============================================================
    recorded_frames = {
        int(path.stem.rsplit("_", 1)[-1]): path
        for path in frames_dir.glob("frame_*.png")
    }
    if not recorded_frames:
        parser.error(f"No recorded camera frames found in {frames_dir}")

    # Read the CSV created for this run by the existing ground-truth pipeline.
    gt_by_frame = load_ground_truth(run)

    if args.frame is None:
        # Choose an actual recorded frame with the largest number of GT boxes.
        # Ties are broken by the smaller frame ID, making selection deterministic.
        candidates = [fid for fid in recorded_frames if gt_by_frame.get(fid)]
        if not candidates:
            parser.error("No recorded frame has a corresponding GT annotation.")
        frame_id = min(candidates)
        for candidate_id in sorted(candidates):
            if len(gt_by_frame[candidate_id]) > len(gt_by_frame[frame_id]):
                frame_id = candidate_id
    else:
        frame_id = args.frame
        if frame_id not in recorded_frames:
            parser.error(f"Frame {frame_id} not found in {frames_dir}")
        if not gt_by_frame.get(frame_id):
            parser.error(f"Frame {frame_id} has no GT boxes; choose another frame.")

    # ============================================================
    # Draw ground-truth boxes and save the figure
    # ============================================================
    frame_path = recorded_frames[frame_id]
    image = cv2.imread(str(frame_path), cv2.IMREAD_COLOR)
    if image is None:
        parser.error(f"OpenCV could not read {frame_path}")

    # Crucial: ground truth only. Do NOT call draw_predictions().
    boxes = gt_by_frame[frame_id]
    draw_ground_truth(image, boxes)

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output), image):
        raise OSError(f"Failed to save image: {output}")

    # ============================================================
    # Save source-file checksums and figure provenance
    # ============================================================
    # Keep auditable provenance next to the figure, but outside the image itself.
    provenance = {
        "figure": "Figure 4.6",
        "run_id": run.name,
        "frame_id": frame_id,
        "source_frame": str(frame_path),
        "source_frame_sha256": sha256_file(frame_path),
        "source_annotations": str(annotations_path),
        "source_annotations_sha256": sha256_file(annotations_path),
        "ground_truth_box_count": len(boxes),
        "class_names": sorted({box["class_name"] for box in boxes}),
        "overlay": "simulator-derived ground truth only; no YOLO predictions",
        "output_png": str(output),
    }
    provenance_path = output.with_suffix(".json")
    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")

    print(f"Run:       {run.name}")
    print(f"Frame:     {frame_id:06d}")
    print(f"GT boxes:  {len(boxes)}")
    print(f"Figure:    {output}")
    print(f"Provenance:{provenance_path}")


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
