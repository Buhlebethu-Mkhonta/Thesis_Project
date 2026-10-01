# Offline Landing-Zone Safety Analysis Protocol

## Status and scope

This protocol is frozen before calculating safety outcomes for the 54 formal
`formal_v3` runs. The emergency descent and YOLO inference occurred live. The
binary landing-zone assessment is deterministic offline post-processing and
did not control, abort, or redirect PX4.

## Prediction inputs

The prediction phase may read only:

- `predictions/predictions.csv` recorded at confidence threshold 0.25;
- `ground_truth/alignment.csv`, restricted to vehicle pose and frame timestamp
  columns;
- `configs/camera_config.yaml`;
- `configs/obstacle_assets.yaml`; and
- the fixed landing-zone radius of 3.0 m.

The prediction phase must not read:

- ground-truth obstacle annotations;
- detection matches or detection evaluation summaries;
- generated-world obstacle positions; or
- clear/blocked scenario labels.

## Geometric decision rule

For every recorded detection:

1. Use the bottom-centre of its bounding box as the estimated ground-contact
   image point.
2. Back-project that point through the frozen pinhole camera model.
3. Apply the recorded vehicle pose and fixed camera mounting transform.
4. Intersect the resulting ray with the simulated horizontal ground plane.
5. Use the configured class footprint radius: 0.43 m for person and 3.08 m for
   vehicle.
6. Classify the detection as overlapping when its estimated footprint centre
   is no farther from the landing-zone centre than the sum of the 3.0 m
   landing-zone radius and its class footprint radius.

A frame is predicted `unsafe` when at least one valid projected detection
overlaps the landing zone. Otherwise, it is predicted `safe`. A run is
predicted `unsafe` when at least one evaluated frame is unsafe. Otherwise, it
is predicted `safe`.

An invalid ground-plane projection is recorded and excluded from the overlap
test. Counts of invalid projections are reported and must not be silently
discarded.

## Ground-truth scoring

Only after all run predictions have been produced may the scoring phase read
`target_landing_status` from `run_metadata.json`:

- `blocked` maps to true `unsafe`;
- `clear` maps to true `safe`.

The scorer reports TP, TN, FP, FN, accuracy, unsafe recall, safe specificity,
balanced accuracy, false-safe rate, and false-unsafe rate. The run is the unit
of analysis.

## Interpretation limits

The analysis evaluates whether recorded YOLO outputs support a binary
landing-zone assessment. It is not evidence of closed-loop autonomous landing
control. The designated blocker in the frozen scenarios is `person_01` because
the placement generator assigns the first configured asset to the blocking
position. Vehicle detection remains part of object-detection evaluation but is
not independently tested as the designated blocker.
