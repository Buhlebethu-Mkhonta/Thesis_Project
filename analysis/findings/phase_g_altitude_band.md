# Phase G: Detection by altitude band

**Main finding:** Mean run-level recall fell from **51.82% at high altitude** to
**31.66% at low altitude**, a difference of **20.16 percentage points**.
Both classes followed this pattern, with a larger decline for vehicles.

**Verification:** On 20 October 2026, the rebuilt
[altitude notebook](../notebooks/06_altitude_band_analysis.ipynb) ran successfully
and reproduced all six archived CSV tables within floating-point rounding.
It also confirmed that the saved figure exists and is nonempty.

## Data and method

The analysis uses **54 formal simulation runs**, **1,551 evaluated frames**, and
**7,841 annotated object appearances**. An appearance is one annotated object
in one frame; the same physical object can appear in several frames.

Inputs are the frozen `frame_metrics.csv`, `detection_matches.csv`, and passing
validation report in [formal_v3_detection_v1](../results/formal_v3_detection_v1/).
The analysis follows the [frozen protocol](../DETECTION_LATENCY_ANALYSIS_PROTOCOL.md),
using the existing detection outcomes without rerunning inference or matching.
Operational detection used YOLO26n on CPU, image size 640, confidence 0.25, and
class-consistent one-to-one matching at IoU 0.50.

| Band | Altitude | Frames | Annotated appearances | TP | FP | FN |
|---|---|---:|---:|---:|---:|---:|
| High | 15 ≤ altitude ≤ 20 m | 559 | 3,546 | 1,845 | 464 | 1,701 |
| Medium | 10 ≤ altitude < 15 m | 432 | 2,710 | 1,125 | 218 | 1,585 |
| Low | 5 ≤ altitude < 10 m | 560 | 1,585 | 463 | 124 | 1,122 |
| **Total** | | **1,551** | **7,841** | **3,433** | **806** | **4,408** |

TP means correct detections, FP false detections, and FN missed appearances.
Recall is TP/(TP+FN); false-negative rate (FNR) is FN/(TP+FN), or 1 − recall.
Precision is TP/(TP+FP), and F1 is 2TP/(2TP+FP+FN).

**Run-level summaries are the main comparison:** calculate scores within each
run and band, then summarize across runs. **Pooled scores** combine counts
before calculating a score, giving more weight to runs with more appearances.
Undefined scores remain missing.

## Results

| Band | Mean run recall (%) | Median run recall (%) | Recall SD (pp) | Pooled recall (%) | Pooled FNR (%) | Pooled precision (%) | Pooled F1 (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| High | 51.82 | 64.42 | 30.58 | 52.03 | 47.97 | 79.90 | 63.02 |
| Medium | 45.05 | 50.96 | 28.24 | 41.51 | 58.49 | 83.77 | 55.51 |
| Low | 31.66 | 34.23 | 23.97 | 29.21 | 70.79 | 78.88 | 42.63 |

All bands include all 54 runs. Pooled recall fell by **22.82 percentage points**
from high to low altitude. The large standard deviations show that performance
varied substantially between runs.

| Band | Person mean run recall (%) | Valid person runs | Vehicle mean run recall (%) | Valid vehicle runs | Person pooled recall (%) | Vehicle pooled recall (%) |
|---|---:|---:|---:|---:|---:|---:|
| High | 38.53 | 54 | 69.65 | 54 | 38.95 | 68.09 |
| Medium | 32.60 | 54 | 62.32 | 54 | 29.83 | 56.10 |
| Low | 28.82 | 53 | 35.82 | 54 | 25.93 | 34.42 |

From high to low altitude, mean run-level recall fell by **9.71 percentage
points for people** and **33.83 points for vehicles**. Vehicles had higher
recall in every band, but the difference narrowed near the ground.
One low-altitude person group had no ground-truth appearances, so its recall
was undefined and the mean used 53 runs.

## Figure and detailed tables

![Mean run-level recall and FNR by altitude band and class](../results/formal_v3_altitude_v1/altitude_recall_fnr_by_class.png)

Points show means; bars show the 25th–75th percentile range across runs, not
confidence intervals. FNR is the complement of recall.

The archived tables retain the full counts, precision, recall, FNR, F1, and
available distribution statistics:

- [Pooled altitude metrics](../results/formal_v3_altitude_v1/altitude_micro_metrics.csv)
- [Pooled class metrics](../results/formal_v3_altitude_v1/class_altitude_micro_metrics.csv)
- [Run × altitude metrics — 162 rows](../results/formal_v3_altitude_v1/run_altitude_metrics.csv)
- [Run × altitude × class metrics — 324 rows](../results/formal_v3_altitude_v1/run_class_altitude_metrics.csv)
- [Run-level recall summary](../results/formal_v3_altitude_v1/run_altitude_summary.csv)
- [Class recall summary](../results/formal_v3_altitude_v1/class_altitude_summary.csv)

## What the results mean

Lower altitude was associated with lower average recall in this dataset.
Altitude was observed during descent, not independently randomized. Viewpoint,
camera geometry, image boundaries, and the mix of visible objects also change
during descent; their individual contributions were not tested.

Frames within a run are related observations, and the trend did not occur
uniformly in every run. These descriptive results do not establish statistical
significance or isolate altitude as the cause. A missed appearance is not a
unique missed obstacle or an unsafe landing decision. The findings apply to
the two tested classes and this simulation setup; the separate offline
landing-zone classifier did not control the aircraft.
