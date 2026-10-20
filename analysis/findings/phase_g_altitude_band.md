# Phase G: Altitude-Band Detection Analysis

## Status

- **Analytical calculations:** Completed; notebook outputs shared and reviewed.
- **Final figure:** Generated and visually reviewed.
- **Output archival check:** Pending confirmation of the notebook's `PHASE G OUTPUT VERIFICATION PASSED` message and saved file list.
- **Protocol:** `analysis/DETECTION_LATENCY_ANALYSIS_PROTOCOL.md` (v1), Sections 4, 6, 7, 11–13.

## 1. Aim and scope

Evaluate how the frozen YOLO26n detector's operational detection results vary across three predefined altitude bands during simulated emergency landing descents. The analysis examines recall, false-negative rate (FNR), precision, and F1-score for the pooled detections and for the `person` and `vehicle` classes. These are **descriptive within-descent associations**, not causal altitude effects.

The study used the 54 frozen formal simulation runs, 1,551 aligned evaluation frames, and 7,841 annotated object appearances. No simulations were rerun, no detector inference or object matching was repeated, and no detection predictions were changed.

## 2. Inputs and methods

### 2.1 Frozen input files

- `analysis/results/formal_v3_detection_v1/frame_metrics.csv`: one row per evaluated frame, including observed drone altitude, assigned altitude band, TP, FP, FN, and ground-truth counts.
- `analysis/results/formal_v3_detection_v1/detection_matches.csv`: frozen TP, FP, and FN records, each associated with a frame, an altitude band, and a detector class.
- `analysis/results/formal_v3_detection_v1/validation_report.json`: previously recorded source-dataset quality gates (status `PASS`, including altitude assignment).

The underlying operational detector used `models/yolo/yolo26n_final.pt` (SHA-256 `e390a4db0f809dc6e7d6bb2aae96ef2b662b60c15da5d6982d106338c9cb0661`), image size 640, CPU inference, operational confidence threshold 0.25, and class-consistent one-to-one detection matching at IoU 0.50.

### 2.2 Altitude bands

| Band | Frozen interval |
|---|---|
| High (`high_15_to_20m`) | 15.0 m ≤ altitude ≤ 20.0 m |
| Medium (`medium_10_to_15m`) | 10.0 m ≤ altitude < 15.0 m |
| Low (`low_5_to_10m`) | 5.0 m ≤ altitude < 10.0 m |

### 2.3 Aggregation

- **Micro:** Sum TP, FP, FN over frames in each band (and class where applicable), then calculate precision = TP/(TP+FP), recall = TP/(TP+FN), FNR = FN/(TP+FN), and F1 = 2TP/(2TP+FP+FN).
- **Run-level:** Sum TP, FP, FN within each run × altitude band (and class), calculate the metrics, and summarise the 54 run-level values using mean, sample standard deviation, median, interquartile range, and extremes. This is the primary experimental comparison, since frames within a run are correlated.
- Undefined recall/FNR when TP+FN = 0 was retained as missing rather than converted to zero. One low-altitude person run had undefined recall; its class-specific run-level mean used 53 valid runs.

No p-values or claims of an independent causal altitude effect were made.

## 3. Data consistency

The notebook reported 1,551 frame records, 8,647 frozen detection-outcome records, and 54 distinct runs. The outcome counts were TP = 3,433, FP = 806, and FN = 4,408, consistent with the earlier operational detection analysis.

| Altitude band | Frames | Runs | Annotated appearances | TP | FP | FN |
|---|---:|---:|---:|---:|---:|---:|
| High | 559 | 54 | 3,546 | 1,845 | 464 | 1,701 |
| Medium | 432 | 54 | 2,710 | 1,125 | 218 | 1,585 |
| Low | 560 | 54 | 1,585 | 463 | 124 | 1,122 |
| **Total** | **1,551** | **54 unique runs** | **7,841** | **3,433** | **806** | **4,408** |

All three bands had data from all 54 runs.

## 4. Overall detection results

### 4.1 Micro-aggregated metrics

| Altitude band | Precision (%) | Recall (%) | FNR (%) | F1 (%) |
|---|---:|---:|---:|---:|
| High | 79.90 | 52.03 | 47.97 | 63.02 |
| Medium | 83.77 | 41.51 | 58.49 | 55.51 |
| Low | 78.88 | 29.21 | 70.79 | 42.63 |

Pooled recall was 22.82 percentage points lower in the low band than the high band, and the pooled FNR was correspondingly higher. These percentages describe **object appearances**, not distinct physical obstacles or failed landings.

### 4.2 Run-level recall distributions

| Statistic | High | Medium | Low |
|---|---:|---:|---:|
| Valid runs | 54 | 54 | 54 |
| Mean recall (%) | 51.82 | 45.05 | 31.66 |
| Median recall (%) | 64.42 | 50.96 | 34.23 |
| Sample SD (percentage points) | 30.58 | 28.24 | 23.97 |
| Minimum (%) | 0.00 | 0.00 | 0.00 |
| Maximum (%) | 100.00 | 94.44 | 81.82 |
| 25th percentile (%) | 19.19 | 16.85 | 4.43 |
| 75th percentile (%) | 76.19 | 66.67 | 50.00 |
| IQR (percentage points) | 57.00 | 49.82 | 45.57 |

Mean run-level recall decreased by **20.16 percentage points** between the high and low altitude bands. Large standard deviations and IQRs demonstrate substantial between-run variability.

## 5. Class-specific results

### 5.1 Micro-aggregated class performance

| Band | Class | GT appearances | TP | FP | FN | Precision (%) | Recall (%) | FNR (%) | F1 (%) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| High | Person | 1,954 | 761 | 453 | 1,193 | 62.69 | 38.95 | 61.05 | 48.04 |
| High | Vehicle | 1,592 | 1,084 | 11 | 508 | 99.00 | 68.09 | 31.91 | 80.68 |
| Medium | Person | 1,505 | 449 | 201 | 1,056 | 69.08 | 29.83 | 70.17 | 41.67 |
| Medium | Vehicle | 1,205 | 676 | 17 | 529 | 97.55 | 56.10 | 43.90 | 71.23 |
| Low | Person | 972 | 252 | 110 | 720 | 69.61 | 25.93 | 74.07 | 37.78 |
| Low | Vehicle | 613 | 211 | 14 | 402 | 93.78 | 34.42 | 65.58 | 50.36 |

### 5.2 Mean run-level recall

| Altitude band | Person mean recall (%) | Valid person runs | Vehicle mean recall (%) | Valid vehicle runs |
|---|---:|---:|---:|---:|
| High | 38.53 | 54 | 69.65 | 54 |
| Medium | 32.60 | 54 | 62.32 | 54 |
| Low | 28.82 | 53 | 35.82 | 54 |

Person mean run-level recall was 9.71 percentage points lower at low altitude compared with high altitude; vehicle mean run-level recall was 33.83 percentage points lower. Vehicle recall remained higher in every band, although the difference narrowed near the ground.

### 5.3 Run-level variation (mean-recall summary)

| Band | Person SD (pp) | Person median (%) | Person IQR (pp) | Vehicle SD (pp) | Vehicle median (%) | Vehicle IQR (pp) |
|---|---:|---:|---:|---:|---:|---:|
| High | 27.53 | 41.88 | 40.32 | 40.60 | 100.00 | 66.67 |
| Medium | 25.22 | 33.67 | 40.62 | 39.80 | 81.38 | 82.50 |
| Low | 26.65 | 27.27 | 44.44 | 29.40 | 41.05 | 60.00 |

The wide distributions mean that the aggregate pattern did **not** occur uniformly in every descent.

## 6. Figure

**Proposed figure:** `analysis/results/formal_v3_altitude_v1/altitude_recall_fnr_by_class.png`

**Caption:** *Mean run-level recall and false-negative rate by predefined altitude band and detector class during simulated emergency landing descents. Points represent mean run-level values; error bars show the 25th–75th percentile range of run-level observations, not confidence intervals. All 54 runs are represented in every altitude band, except low-altitude person recall, which was defined for 53 runs. FNR is mathematically complementary to recall.*

**Note on figure status:** The revised error-bar figure was shown and reviewed in the notebook conversation; confirm that its final PNG and underlying CSV files have actually been archived before referencing the repository path as a completed deliverable.

## 7. Interpretation and limitations

The detector exhibited lower average recall and higher false-negative rates in the lower portions of the recorded descents. The pooled and run-level results show the same broad pattern, and vehicle recall declined more sharply than person recall. The low-altitude performance is relevant to emergency landing obstacle detection, but **a missed appearance is not equivalent to one missed unique obstacle or an unsafe landing decision**.

Altitude was **observed**, not independently randomised or controlled. Camera geometry, viewpoint, object projection, image-boundary effects, and changes in the composition of annotated appearances may co-vary with altitude. The number of ground-truth appearances also changes substantially among altitude bands, so the findings must not be described as a causal effect of altitude itself. These potential mechanisms have not been individually tested.

The two detector classes are `person` and `vehicle`; the results do not generalise to untested obstacle categories. Frames within a descent are not independent experimental repetitions, and the simulator-only results do not establish real-world emergency landing safety. The landing-zone classification was separate deterministic offline post-processing, not a closed-loop landing controller.

## 8. Conclusion

Across the frozen formal simulation dataset, mean run-level recall decreased from **51.82%** in the high altitude band to **31.66%** in the low band. At the class level, person recall decreased from **38.53%** to **28.82%**, while vehicle recall decreased from **69.65%** to **35.82%**. The findings indicate a substantial **altitude-associated** deterioration in this detector's ability to recover annotated object appearances during the descent, but they do not isolate altitude as the cause.

## 9. Reproducibility and outstanding archival confirmation

Expected analysis source notebook: `analysis/notebooks/06_altitude_band_analysis.ipynb`.

Expected versioned outputs under `analysis/results/formal_v3_altitude_v1/`:

- `altitude_recall_fnr_by_class.png`
- `altitude_micro_metrics.csv`
- `class_altitude_micro_metrics.csv`
- `run_altitude_metrics.csv`
- `run_class_altitude_metrics.csv`
- `class_altitude_summary.csv`
- `run_altitude_summary.csv`

At archival time, confirm these files exist and are nonempty; confirm the expected 162 run-band and 324 run-band-class records, one undefined run-band-class recall, and the global TP/FP/FN/GT reconciliation. Record the analysis Git commit and working-tree state, library versions, and source-input hashes as required by the frozen analysis protocol. The derived outputs must not overwrite earlier analyses.
