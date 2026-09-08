#=====================================
#Visualize simulator ground truth and YOLO predictions for one experiment run
#=====================================
"""Visualize simulator ground truth and YOLO predictions for one experiment run."""

#=====================================
#Imports
#=====================================
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import cv2


#=====================================
#Data loading
#=====================================


def load_ground_truth(run_directory):
    """Load normalized simulator ground-truth boxes by frame."""

    annotations_path = (
        Path(run_directory)
        / "ground_truth"
        / "annotations.csv"
    )

    if not annotations_path.exists():
        raise FileNotFoundError(
            f"Ground-truth annotations not found: "
            f"{annotations_path}"
        )

    # Group all obstacle boxes by frame ID; each frame can contain many boxes.
    ground_truth = defaultdict(list)

    with annotations_path.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            frame_id = int(
                row["frame_id"]
            )

            ground_truth[frame_id].append({
                "model_name":row["model_name"],
                "class_id":int(
                    row["class_id"]
                ),
                "class_name":row["class_name"],
                "x_center":float(
                    row["x_center"]
                ),
                "y_center":float(
                    row["y_center"]
                ),
                "width":float(
                    row["width"]
                ),
                "height":float(
                    row["height"]
                ),
            })

    return ground_truth


#=====================================
#Load detector predictions by frame
#=====================================
def load_predictions(run_directory):
    """Load detector predictions by frame."""

    predictions_path = (
        Path(run_directory)
        / "predictions"
        / "predictions.csv"
    )

    if not predictions_path.exists():
        raise FileNotFoundError(
            f"Prediction file not found: "
            f"{predictions_path}"
        )

    # Keep prediction boxes in pixel coordinates as recorded by the detector.
    predictions = defaultdict(list)

    with predictions_path.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)

        for row in reader:

            frame_id = int(
                row["frame_id"]
            )

            predictions[frame_id].append({
                "class_id":int(
                    row["class_id"]
                ),
                "class_name":row["class_name"],
                "confidence":float(
                    row["confidence"]
                ),
                "x1":float(
                    row["x1"]
                ),
                "y1":float(
                    row["y1"]
                ),
                "x2":float(
                    row["x2"]
                ),
                "y2":float(
                    row["y2"]
                ),
            })

    return predictions


#=====================================
#Bounding-box conversion
#=====================================


def normalized_yolo_to_xyxy(
    annotation,
    image_width,
    image_height,
):
    """Convert normalized YOLO coordinates to pixel coordinates."""

    # Ground-truth coordinates are fractions of the image size. Multiply
    # by width or height before drawing them in pixel coordinates.
    x_center = (
        annotation["x_center"]
        * image_width
    )

    y_center = (
        annotation["y_center"]
        * image_height
    )

    box_width = (
        annotation["width"]
        * image_width
    )

    box_height = (
        annotation["height"]
        * image_height
    )

    #=====================================
    #Convert box centres and sizes to corner coordinates
    #=====================================
    x1 = (
        x_center
        - box_width / 2.0
    )

    y1 = (
        y_center
        - box_height / 2.0
    )

    x2 = (
        x_center
        + box_width / 2.0
    )

    y2 = (
        y_center
        + box_height / 2.0
    )

    return (
        int(round(x1)),
        int(round(y1)),
        int(round(x2)),
        int(round(y2)),
    )


#=====================================
#Clamp one bounding box to the image boundaries
#=====================================
def clamp_box(
    x1,
    y1,
    x2,
    y2,
    image_width,
    image_height,
):
    """Clamp one bounding box to the image boundaries."""

    x1 = max(
        0,
        min(
            image_width - 1,
            x1,
        ),
    )

    y1 = max(
        0,
        min(
            image_height - 1,
            y1,
        ),
    )

    x2 = max(
        0,
        min(
            image_width - 1,
            x2,
        ),
    )

    y2 = max(
        0,
        min(
            image_height - 1,
            y2,
        ),
    )

    return (
        x1,
        y1,
        x2,
        y2,
    )


#=====================================
#Drawing
#=====================================


def draw_label(
    image,
    text,
    x,
    y,
    color,
):
    """Draw a readable label above a bounding box."""

    font = cv2.FONT_HERSHEY_SIMPLEX

    font_scale = 0.45

    thickness = 1

    #=====================================
    #Measure the label and keep its background inside the image
    #=====================================
    text_size, baseline = (
        cv2.getTextSize(
            text,
            font,
            font_scale,
            thickness,
        )
    )

    text_width = (
        text_size[0]
    )

    text_height = (
        text_size[1]
    )

    # Clamp the label background to the image edges so labels near a border
    # do not request a rectangle outside the image.
    label_y1 = max(
        0,
        y - text_height - baseline - 4,
    )

    label_y2 = min(
        image.shape[0] - 1,
        y,
    )

    label_x2 = min(
        image.shape[1] - 1,
        x + text_width + 6,
    )

    cv2.rectangle(
        image,
        (x, label_y1),
        (label_x2, label_y2),
        color,
        -1,
    )

    cv2.putText(
        image,
        text,
        (
            x + 3,
            max(
                text_height + 1,
                y - baseline - 2,
            ),
        ),
        font,
        font_scale,
        (255, 255, 255),
        thickness,
        cv2.LINE_AA,
    )


#=====================================
#Draw simulator ground-truth boxes
#=====================================
def draw_ground_truth(
    image,
    annotations,
):
    """Draw simulator ground-truth boxes."""

    image_height, image_width = (
        image.shape[:2]
    )

    # Green
    color = (
        0,
        255,
        0,
    )

    for annotation in annotations:

        x1, y1, x2, y2 = (
            normalized_yolo_to_xyxy(
                annotation,
                image_width,
                image_height,
            )
        )

        x1, y1, x2, y2 = clamp_box(
            x1,
            y1,
            x2,
            y2,
            image_width,
            image_height,
        )

        cv2.rectangle(
            image,
            (x1, y1),
            (x2, y2),
            color,
            2,
        )

        label = (
            f"GT {annotation['class_name']}"
        )

        draw_label(
            image,
            label,
            x1,
            y1,
            color,
        )


#=====================================
#Draw YOLO prediction boxes
#=====================================
def draw_predictions(
    image,
    predictions,
):
    """Draw YOLO prediction boxes."""

    image_height, image_width = (
        image.shape[:2]
    )

    # Red
    # OpenCV colour tuples use blue, green, red channel order.
    color = (
        0,
        0,
        255,
    )

    for prediction in predictions:

        x1 = int(
            round(
                prediction["x1"]
            )
        )

        y1 = int(
            round(
                prediction["y1"]
            )
        )

        x2 = int(
            round(
                prediction["x2"]
            )
        )

        y2 = int(
            round(
                prediction["y2"]
            )
        )

        x1, y1, x2, y2 = clamp_box(
            x1,
            y1,
            x2,
            y2,
            image_width,
            image_height,
        )

        cv2.rectangle(
            image,
            (x1, y1),
            (x2, y2),
            color,
            2,
        )

        label = (
            f"PRED "
            f"{prediction['class_name']} "
            f"{prediction['confidence']:.2f}"
        )

        draw_label(
            image,
            label,
            x1,
            y1,
            color,
        )


#=====================================
#Run visualization
#=====================================


def visualize_run(
    run_directory,
    frame_ids=None,
):
    """Create overlay images for selected or all recorded frames."""

    run_directory = Path(
        run_directory
    )

    frames_directory = (
        run_directory
        / "frames"
    )

    output_directory = (
        run_directory
        / "visual_validation"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    #=====================================
    #Load ground truth and detector predictions for comparison
    #=====================================
    ground_truth = load_ground_truth(
        run_directory
    )

    predictions = load_predictions(
        run_directory
    )

    frame_paths = sorted(
        frames_directory.glob(
            "frame_*.png"
        )
    )

    if not frame_paths:
        raise FileNotFoundError(
            f"No recorded frames found in "
            f"{frames_directory}"
        )

    #=====================================
    #Choose all frames or validate the requested frame IDs
    #=====================================
    available_frame_ids = {
        int(
            path.stem.split("_")[-1]
        )
        for path in frame_paths
    }

    if frame_ids is None:

        selected_frame_ids = sorted(
            available_frame_ids
        )

    else:

        selected_frame_ids = [
            int(frame_id)
            for frame_id in frame_ids
        ]

        # Check requested IDs against the images on disk before starting to draw.
        missing = (
            set(selected_frame_ids)
            - available_frame_ids
        )

        if missing:
            raise ValueError(
                "Requested frame IDs do not exist: "
                f"{sorted(missing)}"
            )


    #=====================================
    #Draw both sets of boxes on each selected frame
    #=====================================
    for frame_id in selected_frame_ids:

        frame_path = (
            frames_directory
            / f"frame_{frame_id:06d}.png"
        )

        image = cv2.imread(
            str(frame_path)
        )

        if image is None:
            raise ValueError(
                f"Could not read frame: "
                f"{frame_path}"
            )

        # A missing frame entry means there are no boxes of that kind to draw.
        frame_ground_truth = (
            ground_truth.get(
                frame_id,
                [],
            )
        )

        frame_predictions = (
            predictions.get(
                frame_id,
                [],
            )
        )

        draw_ground_truth(
            image,
            frame_ground_truth,
        )

        draw_predictions(
            image,
            frame_predictions,
        )

        #=====================================
        #Add the frame number and object counts
        #=====================================
        summary = (
            f"Frame {frame_id} | "
            f"GT: {len(frame_ground_truth)} | "
            f"Pred: {len(frame_predictions)}"
        )

        cv2.putText(
            image,
            summary,
            (10, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        # Save a separate overlay image so the original recorded frame remains
        # available for measurement and later review.
        output_path = (
            output_directory
            / f"overlay_{frame_id:06d}.png"
        )

        #=====================================
        #Save the overlay image and check that writing succeeded
        #=====================================
        success = cv2.imwrite(
            str(output_path),
            image,
        )

        if not success:
            raise IOError(
                f"Could not save visualization: "
                f"{output_path}"
            )

        print(
            f"Frame {frame_id}: "
            f"GT={len(frame_ground_truth)}, "
            f"Pred={len(frame_predictions)} "
            f"-> {output_path}"
        )


#=====================================
#Read command-line options and run the program
#=====================================
def main():
    """Command-line entry point."""

    parser = argparse.ArgumentParser(
        description=(
            "Overlay simulator ground truth and "
            "YOLO predictions on recorded frames."
        )
    )

    parser.add_argument(
        "run_directory",
        help=(
            "Completed experiment run directory."
        ),
    )

    parser.add_argument(
        "--frames",
        nargs="+",
        type=int,
        default=None,
        help=(
            "Optional frame IDs to visualize. "
            "If omitted, all frames are processed."
        ),
    )

    args = parser.parse_args()

    visualize_run(
        run_directory=args.run_directory,
        frame_ids=args.frames,
    )


#=====================================
#Start the program when run directly
#=====================================
if __name__ == "__main__":
    main()