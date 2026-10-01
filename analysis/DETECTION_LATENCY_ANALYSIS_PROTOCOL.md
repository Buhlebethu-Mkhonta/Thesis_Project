# Formal v3 Detection and Latency Analysis Protocol

## 1. Status and purpose

Protocol version: `v1`

This protocol is frozen after completion and structural validation of the 54
formal `formal_v3` simulation runs, but before consolidated object-detection,
altitude-band, latency, and AP/mAP analysis. The run-level landing-zone safety
analysis was completed separately under the already-frozen safety protocol.

The purpose of this document is to prevent outcome-dependent analysis choices.
The analysis code may implement this protocol but must not silently change it.
Any later change requires a new protocol version, a written reason, and new
output directory names. Existing outputs must not be overwritten.

## 2. Frozen dataset

The formal dataset contains 54 runs from the fully crossed design:

- visual condition: `nominal`, `low_light`, `reduced_visibility`;
- obstacle density: `low`, `medium`, `high`;
- target landing status: `clear`, `blocked`; and
- repetition seeds: `1001`, `1002`, `1003`.

This gives 18 exact conditions with three runs per condition. Canonical factor
values must be read from `run_metadata.json`, not inferred from directory
names. This is important because six reduced-visibility/low-density directory
names contain the spelling `reduced_visibilty`; their metadata correctly stores
`reduced_visibility`. The directories must not be renamed.

All 54 runs are retained for detection and safety analysis. A failed timing
warm-up stability check is not an exclusion criterion. No run may be removed
because of poor detection results, low frame count, zero detections, or an
unexpected result.

## 3. Required quality gates

The consolidated analysis must stop with an error unless all of the following
are true:

1. Exactly 54 formal run directories are present.
2. Every run contains metadata, aligned ground truth, predictions, detection
   matches, evaluation summary, and inference timing data.
3. Every run passed the existing structural run validator.
4. Every exact experimental condition contains seeds 1001, 1002, and 1003.
5. Model checksum, experiment configuration checksum, camera checksum,
   taxonomy checksum, and asset checksum are each constant across all runs.
6. All runs record the same clean experiment Git commit.
7. Frame identifiers are unique within each run.
8. The number of aligned evaluation frames equals the number of inference
   timing rows for every run.
9. Every frame belongs to exactly one predefined altitude band.

Quality-gate failures must be reported and corrected at source. The analysis
must not silently skip affected rows or runs.

## 4. Units of analysis

The **run** is the primary independent unit for comparisons between experimental
conditions. Frames and object instances within a run are repeated observations,
not independent experimental repetitions.

Two forms of detection aggregation will be reported and clearly labelled:

- **Micro aggregation:** sum TP, FP, and FN counts before calculating metrics.
  This describes performance across all evaluated object instances.
- **Run-level aggregation:** calculate each metric separately for each run,
  then describe the distribution of run metrics. This preserves the run as the
  experimental unit and prevents longer runs from dominating comparisons.

Condition comparisons will primarily use run-level summaries. Micro metrics
will be included as complementary descriptive results.

## 5. Frozen operational detection evaluation

Primary detection metrics use the predictions recorded live during each
emergency descent with:

- model: `models/yolo/yolo26n_final.pt`;
- model SHA-256:
  `e390a4db0f809dc6e7d6bb2aae96ef2b662b60c15da5d6982d106338c9cb0661`;
- image size: 640 pixels;
- device: CPU;
- backend: Ultralytics PyTorch;
- confidence threshold: 0.25; and
- matching IoU threshold: 0.50.

The frozen `experimental_pipeline.evaluate_run` outputs are the source for TP,
FP, FN, confidence, matched IoU, and per-class outcomes. Matching must remain
class-consistent and one-to-one exactly as implemented by that committed
evaluator. The consolidated analyser must not rematch detections using a new
algorithm.

For every reporting group, calculate where defined:

- precision = TP / (TP + FP);
- recall = TP / (TP + FN);
- F1 = 2 × precision × recall / (precision + recall);
- false-negative rate = FN / (TP + FN);
- false-discovery rate = FP / (TP + FP);
- mean and median IoU of true-positive matches;
- TP, FP, FN, ground-truth-box, and prediction-box counts; and
- mean and median true-positive confidence.

If a denominator is zero, the metric is recorded as not defined rather than
being replaced with zero. Mean/median true-positive IoU and confidence are not
defined when a group has no true positives.

These operating-point metrics are not AP or mAP and must never be labelled as
such.

## 6. Predefined reporting groups

Detection results will be reported for:

1. all 54 runs combined;
2. visual condition;
3. obstacle density;
4. target landing status;
5. visual condition × obstacle density;
6. visual condition × target landing status;
7. detector class (`person`, `vehicle`);
8. visual condition × detector class; and
9. altitude band.

The three altitude bands use aligned vehicle altitude and are mutually
exclusive:

- `low_5_to_10m`: 5.0 m ≤ altitude < 10.0 m;
- `medium_10_to_15m`: 10.0 m ≤ altitude < 15.0 m; and
- `high_15_to_20m`: 15.0 m ≤ altitude ≤ 20.0 m.

Altitude is an observed within-descent grouping, not an independently
randomised experimental factor. Altitude-band differences must therefore be
described as within-run associations, not independent causal effects.

## 7. Run-level descriptive statistics

For each primary factor level, report the following across run-level metrics:

- number of runs;
- mean and sample standard deviation;
- median and interquartile range; and
- minimum and maximum.

Exact-condition cells contain only three repetitions. They will be shown as
individual run values and summarised with median and range. No p-values or
claims of statistical significance will be produced from the three-repetition
cells. Comparisons are descriptive, and conclusions must be phrased in terms of
patterns observed in this frozen simulation dataset.

## 8. Latency and throughput analysis

The timing boundary is model inference as recorded in
`timing/inference.csv`. It is not end-to-end control latency, camera latency,
network latency, or PX4 response time.

The primary latency statistic is calculated in two stages:

1. calculate the median `inference_time_ms` within each run; then
2. describe the distribution of the 54 run medians and relevant condition
   groups.

The primary throughput statistic is the median recorded
`inference_throughput_fps` within each run, followed by the same run-level
group summaries. Pooled frame-level timing distributions may be reported only
as secondary descriptive information because runs contain different numbers
of frames.

No timing rows will be removed as outliers. Report median, IQR, minimum, and
maximum so timing variability remains visible.

Only 8 of the 54 recorded warm-ups passed the predefined stability check. All
54 runs remain in the primary latency analysis. The following sensitivity
summary must also be produced:

- run-median latency for warm-up-passed runs;
- run-median latency for warm-up-failed runs; and
- counts and distributions of the recorded warm-up stability fractions.

The eight-run passed subset must not replace the complete result, because
selecting only successful warm-ups after data collection would bias the
estimate. The thesis must describe measured timing as platform-specific and
unstable. It must not claim general real-time capability if the recorded
performance does not meet the stated operational requirement.

## 9. Secondary AP/mAP evaluation

AP/mAP is a separate, secondary evaluation performed offline on the already
saved formal frames. It does not rerun Gazebo or PX4, alter the recorded live
predictions, or change the frozen safety decisions.

The offline pass will use:

- the identical model file and SHA-256 listed in Section 5;
- the 1,551 saved formal evaluation frames and their frozen ground-truth
  labels;
- image size 640;
- CPU inference with the Ultralytics PyTorch backend;
- confidence floor 0.001 for constructing precision-recall curves;
- non-maximum-suppression IoU 0.70;
- maximum 300 detections per frame;
- batch size 1; and
- no test-time augmentation.

The exact Python, PyTorch, Ultralytics, and evaluation implementation versions
must be recorded with the AP outputs. AP will be reported as:

- AP50 per class;
- mAP50 across `person` and `vehicle`;
- AP50–95 per class, averaged over IoU thresholds 0.50 to 0.95 in increments
  of 0.05; and
- mAP50–95 across the two classes.

Precision-recall curves may be produced for the complete dataset and per class.
Condition-specific AP may be reported only when the same implementation and
parameters are used. Because frames within runs are correlated, AP/mAP is
treated as a descriptive detector-quality measure rather than an independent
sample statistic.

Offline AP detections must be written to a new output directory and must never
replace `predictions/predictions.csv` in a formal run.

## 10. Landing-zone safety results

Safety results are read without modification from the archived formal v3
safety analysis. The primary unit is the run. Report:

- TP, TN, FP, and FN using `unsafe` as the positive class;
- accuracy;
- unsafe recall;
- safe specificity;
- balanced accuracy;
- false-safe rate; and
- false-unsafe rate.

Overall and predefined condition results will be reported. Error evidence is
read from the archived error report. Safety labels must not be recalculated
inside the detection analyser.

The thesis must state that emergency descent and detection occurred live, while
the binary landing-zone decision was deterministic offline post-processing and
did not control PX4.

## 11. Predefined tables and figures

The final analysis will generate, at minimum:

1. experiment coverage and quality-control table;
2. overall and per-class detection table;
3. detection metrics by visual condition;
4. detection metrics by obstacle density;
5. detection metrics by altitude band;
6. run-level precision, recall, and F1 distribution figure by visual condition;
7. recall/FNR figure by altitude band and class;
8. run-median latency and FPS distribution figure;
9. warm-up sensitivity table;
10. AP/mAP table and precision-recall curves;
11. run-level safety confusion matrix;
12. unsafe recall and safe specificity by visual condition; and
13. complete misclassification table with the five archived errors.

Figures must be generated from scripts. Values must not be manually edited in
plotting software. Captions must identify the unit of analysis and aggregation
method.

## 12. Reproducibility and output rules

The implementation must:

- use a new, empty versioned output directory;
- refuse to overwrite existing outputs;
- record the analysis Git commit and dirty state;
- record hashes of source result files read;
- save machine-readable CSV/JSON tables behind every thesis figure;
- record library and runtime versions;
- use deterministic ordering and a fixed random seed if any resampling is later
  added under a new protocol version; and
- archive final small derived outputs under `analysis/results/` in Git.

The raw 54 run directories remain immutable source evidence and must be backed
up separately because they are not stored in Git.

## 13. Interpretation boundaries

The analysis supports conclusions about this model, frozen scenario matrix,
simulation environment, camera configuration, confidence threshold, and CPU
platform. It does not establish real-world flight safety, certification,
closed-loop landing avoidance, performance on moving obstacles, terrain
suitability, or general performance on other hardware.

The designated blocker was a person in every blocked run because the placement
generator assigns the first configured asset to the blocking position. Vehicle
detection is evaluated, but vehicles were not independently tested as the
designated landing-zone blocker.

The formal scenario factors do not include rain, wind, dust, buildings, trees,
moving obstacles, or real-world flight data. These must not be presented as
evaluated factors in the thesis.

## 14. Research-question mapping

- Detection accuracy questions: operational precision, recall, F1, FNR, IoU,
  AP, and mAP.
- Environmental degradation question: comparisons across nominal, low-light,
  and reduced-visibility conditions.
- Landing-zone translation question: frozen geometric safety rule and archived
  safe/unsafe results.
- Computational-performance question: run-median inference latency and FPS,
  including warm-up sensitivity.
- Safe/unsafe classification question: run-level confusion matrix, unsafe
  recall, specificity, balanced accuracy, and error audit.

This protocol freezes the planned analysis. It does not contain or anticipate
the remaining detection or latency results.
