# Phase C: Obstacle Density Analysis

## Status

Primary descriptive analysis completed.

Remaining verification:
- Confirm precision handling for runs with no predictions.
- Finalise publication-quality figures.
- Complete reproducibility review.

---

## 1. Research Question

**RQ2: How does obstacle density influence YOLO's detection performance during simulated emergency landing descents?**

### Objective

Evaluate how YOLO's object-detection performance varies across
low, medium and high obstacle-density conditions.

The analysis focuses on precision, recall and F1-score, with
particular attention to missed obstacle detections.

---

## 2. Data and Methodology

### 2.1 Dataset

The analysis uses the validated experimental dataset:

`analysis/results/formal_v3_detection_v1/run_metrics.csv`

A total of 54 simulated emergency landing runs were evaluated.

The experimental design included:

- 3 visual conditions: nominal, low light and reduced visibility.
- 3 obstacle-density levels: low, medium and high.
- 2 landing-zone configurations: clear and blocked.
- 3 repetitions per exact experimental configuration.

Each obstacle-density level therefore contained 18 runs.

### 2.2 Evaluation Metrics

The following detection metrics were examined:

- Precision
- Recall
- F1-score
- True positives (TP)
- False positives (FP)
- False negatives (FN)

Detection metrics were evaluated using the fixed experimental
confidence threshold of 0.25 and matching IoU threshold of 0.50.

Two aggregation approaches were used:

**Mean run-level metrics:**

Performance metrics were calculated separately for each
experimental run and then averaged within each density level.

Each run contributed equally to the mean.

**Micro-aggregated metrics:**

TP, FP and FN counts were pooled across runs within each
density level before calculating precision and recall.

This approach weights runs according to their numbers of
recorded detections and annotated obstacle appearances.

Run-level comparisons were prioritised, following the
predefined analysis protocol.

### 2.3 Statistical Analysis

Descriptive statistics included:

- Mean
- Median
- Sample standard deviation
- Minimum
- Maximum
- 25th percentile
- 75th percentile
- Interquartile range (IQR)

No formal statistical significance tests were performed.

---

## 3. Overall Detection Performance by Obstacle Density

### 3.1 Mean Run-Level Performance

| Obstacle Density | Mean Precision (%) | Mean Recall (%) | Mean F1 (%) |
|------------------|-------------------:|----------------:|------------:|
| Low              | 72.02 | 46.43 | 54.28 |
| Medium           | 77.53 | 45.81 | 53.93 |
| High             | 79.68 | 44.74 | 53.45 |

### 3.2 Changes from Low to High Density

| Metric | Change (Percentage Points) |
|--------|---------------------------:|
| Mean precision | +7.66 |
| Mean recall | -1.69 |
| Mean F1-score | -0.83 |

### Findings

Mean run-level precision increased as obstacle density increased.

However, mean recall decreased only slightly, from 46.43%
under low-density conditions to 44.74% under high-density
conditions.

Mean F1-score also remained relatively stable.

### Interpretation

Increasing obstacle density was associated with higher
precision but did not produce a corresponding improvement
in recall or F1-score.

These results do not demonstrate that YOLO became more
effective at detecting obstacles in high-density environments.

The increased precision requires consideration of the
underlying detection counts and the number of annotated
obstacle appearances.

---

## 4. Detection Counts and Micro-Aggregated Performance

### 4.1 Detection Counts

| Density | Ground-Truth Boxes | TP | FP | FN |
|---------|-------------------:|---:|---:|---:|
| Low     | 1,032 | 505 | 198 | 527 |
| Medium  | 2,582 | 1,155 | 244 | 1,427 |
| High    | 4,227 | 1,773 | 364 | 2,454 |

Ground-truth boxes represent annotated object appearances
across evaluated camera frames, not unique physical obstacles.

For each density level:

TP + FN = Ground-truth boxes

### 4.2 Micro-Aggregated Performance

| Density | Micro Precision (%) | Micro Recall (%) |
|---------|--------------------:|-----------------:|
| Low     | 71.83 | 48.93 |
| Medium  | 82.56 | 44.73 |
| High    | 82.97 | 41.94 |

### Findings

Micro-aggregated precision increased from 71.83% to
82.97% between low- and high-density conditions.

This represents an increase of approximately
11.13 percentage points.

Micro-aggregated recall decreased from 48.93% to
41.94%, representing a reduction of approximately
6.99 percentage points.

The absolute numbers of true positives and false negatives
both increased as obstacle density increased.

### Interpretation

Higher-density scenarios contained more annotated obstacle
appearances and produced more correctly matched detections.

However, the detector also missed more obstacle appearances.

Although more objects were detected in absolute terms,
this did not indicate improved detection coverage.

The difference between mean run-level recall and
micro-aggregated recall reflects the different weighting
methods used in the two calculations.

Micro-aggregated recall gives greater weight to runs
containing more annotated obstacle appearances.

The run-level results remain the primary basis for
experimental-condition comparisons.

---

## 5. Recall Variability Across Obstacle Densities

### 5.1 Descriptive Statistics

| Statistic | Low | Medium | High |
|-----------|----:|-------:|-----:|
| Mean recall (%) | 46.43 | 45.81 | 44.74 |
| Median recall (%) | 53.36 | 59.49 | 54.27 |
| Standard deviation (pp) | 28.93 | 26.56 | 26.59 |
| Minimum recall (%) | 0.00 | 0.00 | 2.22 |
| Maximum recall (%) | 89.71 | 71.43 | 72.79 |
| 25th percentile (%) | 19.36 | 13.42 | 16.06 |
| 75th percentile (%) | 67.24 | 66.04 | 65.49 |
| IQR (pp) | 47.88 | 52.62 | 49.43 |

*pp = percentage points.*

### Findings

All three obstacle-density levels exhibited substantial
variation in run-level recall.

The standard deviations ranged from 26.56 to
28.93 percentage points.

The interquartile ranges were:

- Low density: 47.88 percentage points.
- Medium density: 52.62 percentage points.
- High density: 49.43 percentage points.

The minimum recall was 0% under both low- and
medium-density conditions.

The maximum recall was 89.71% under low-density
conditions.

### Interpretation

Although mean recall remained relatively stable across
density levels, individual experimental runs produced
substantially different results.

The wide interquartile ranges indicate considerable
variation among the middle 50% of observations.

However, these distributions combine runs from different
visual conditions.

Consequently, the observed variability cannot be attributed
to obstacle density alone.

---

## 6. Recall Distribution Analysis

A boxplot was created to compare run-level recall
distributions across low, medium and high obstacle densities.

Individual experimental runs were displayed as points
over the boxplots.

### Findings

The recall distributions overlapped substantially
across all three density levels.

Each density level contained both low-recall and
higher-recall observations.

No density level consistently produced higher recall
than the others.

### Interpretation

The substantial overlap indicates that obstacle density
alone does not clearly distinguish the observed recall
distributions.

The separation between low- and high-recall observations
is consistent with the visibility-related differences
previously identified in Phase B.

The boxplots are descriptive and do not establish
the independent effect of obstacle density.

---

## 7. Interaction Between Visual Conditions and Obstacle Density

Mean recall was compared across nine combinations of
visual conditions and obstacle-density levels.

Each combination contained six runs, spanning both
landing-zone configurations.

### 7.1 Mean Run-Level Recall

| Visual Condition | Low (%) | Medium (%) | High (%) |
|------------------|--------:|-----------:|---------:|
| Nominal | 66.04 | 64.74 | 62.39 |
| Reduced visibility | 11.42 | 9.92 | 9.74 |
| Low light | 61.82 | 62.78 | 62.11 |

### 7.2 Low-to-High Density Changes

| Visual Condition | Change (pp) |
|------------------|------------:|
| Nominal | -3.65 |
| Reduced visibility | -1.68 |
| Low light | +0.29 |

### Findings

Under nominal conditions, recall decreased slightly
as obstacle density increased.

Under reduced visibility, recall remained extremely
low across all density levels.

Under low-light conditions, recall remained
relatively stable.

The largest observed low-to-high density difference
within a visual condition was 3.65 percentage points.

By comparison, overall mean recall under reduced
visibility was 54.03 percentage points lower than
under nominal conditions.

### Interpretation

Visual conditions were associated with substantially
larger differences in detection recall than obstacle density.

The interaction plot showed relatively small changes
in recall across density levels within each visual condition.

However, the descriptive results do not establish that
a visibility-density interaction is absent.

---

## 8. Answer to Research Question 2

**RQ2: How does obstacle density influence YOLO's detection
performance during simulated emergency landing descents?**

Across the evaluated simulation scenarios, increasing obstacle
density was associated with higher mean run-level precision,
while mean recall and F1-score remained relatively stable.

Mean precision increased from 72.02% under low-density
conditions to 79.68% under high-density conditions.

Mean recall decreased slightly from 46.43% to 44.74%,
while mean F1-score decreased from 54.28% to 53.45%.

Micro-aggregated recall showed a larger decrease,
from 48.93% to 41.94%, demonstrating that the
aggregation method influences the observed pattern.

The substantial overlap in recall distributions and
the relatively small differences within individual
visual conditions suggest that obstacle density was
not associated with changes in run-level recall as
large as those observed across visual conditions.

These findings do not establish that obstacle density
has no effect on detection performance.

---

## 9. Methodological Limitations

### 9.1 Limited Repetitions

Each exact experimental configuration was repeated
only three times.

This limits the precision with which variability
within individual configurations can be estimated.

### 9.2 Combined Experimental Conditions

Overall density comparisons combine nominal,
low-light and reduced-visibility conditions.

Differences between visual conditions contribute
to the variation observed within density groups.

### 9.3 Obstacle Composition and Placement

Increasing obstacle density changes the number
of available obstacle appearances.

Depending on scenario configuration, obstacle
placement, apparent size, overlap and object-class
composition may also differ.

The current analysis does not isolate the
contribution of each of these characteristics.

### 9.4 Aggregation Methods

Mean run-level metrics and micro-aggregated
metrics weight observations differently.

Both approaches were reported, but the run-level
results were prioritised for comparing experimental
conditions.

### 9.5 Simulation-Specific Findings

The results apply to the evaluated YOLO model,
simulated environments and experimental settings.

They cannot be generalised directly to real-world
emergency landing performance.

### 9.6 Statistical Inference

The analysis is descriptive.

No statistical significance tests were performed,
and the findings do not establish that observed
differences are statistically significant.

### 9.7 Precision Reporting Convention

The treatment of runs with no predictions must
be verified against the frozen evaluator's
precision definition before final reporting.

---

## 10. Figures

### Figure C1: Recall Distribution by Obstacle Density

Boxplot displaying run-level recall across
low, medium and high obstacle-density conditions,
including individual experimental observations.

**Source:** Phase C Jupyter notebook.

### Figure C2: Visibility and Obstacle Density Interaction

Line graph displaying mean run-level recall
across three density levels under nominal,
reduced-visibility and low-light conditions.

**Source:** Phase B interaction analysis.

The final exported figures and captions will
be added during the reporting phase.

---

## 11. Reproducibility

### Input Dataset

`analysis/results/formal_v3_detection_v1/run_metrics.csv`

### Supporting Data

`analysis/results/formal_v3_detection_v1/detection_matches.csv`

`analysis/results/formal_v3_detection_v1/frame_metrics.csv`

### Analysis Notebook

`analysis/notebooks/02_obstacle_density.ipynb`

### Data Preparation

`analysis/prepare_detection_data.py`

`analysis/finalize_detection_data.py`

### Experimental Design

- Total experimental runs: 54.
- Obstacle-density levels: 3.
- Runs per density level: 18.
- Repetitions per exact configuration: 3.
- Evaluated camera frames: 1,551.

The original experimental runs were not modified
during this analysis.

---

## 12. Final Status

**Primary descriptive analysis: Complete**

**Research question status: Provisionally answered**

Remaining tasks:

- Verify the precision convention for runs without predictions.
- Finalise figures and captions.
- Complete the final reproducibility review.
- Integrate the findings into the thesis Results and Discussion chapters.