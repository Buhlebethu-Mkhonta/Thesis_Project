# Phase A: Overall Detection Performance

## Status
Initial descriptive analysis completed.
Further run-level metric summaries are pending.

## 1. Objective

Evaluate the overall object-detection performance of the
YOLO model across the 54 simulated emergency landing runs.

## 2. Data and Methods

Dataset:
analysis/results/formal_v3_detection_v1/run_metrics.csv

Experimental runs: 54
Evaluated frames: 1,551

Metrics:
- True positives (TP)
- False positives (FP)
- False negatives (FN)
- Precision
- Recall
- F1-score

Two aggregation approaches were examined:
- Micro-aggregated detection metrics
- Mean run-level recall

## 3. Results

### 3.1 Detection Counts

| Metric | Count |
|--------|------:|
| TP | 3,433 |
| FP | 806 |
| FN | 4,408 |

### 3.2 Micro-Aggregated Performance

| Metric | Result |
|--------|-------:|
| Precision | 81.0% |
| Recall | 43.8% |
| F1-score | 56.8% |

### 3.3 Run-Level Recall

| Statistic | Result |
|-----------|-------:|
| Mean | 45.66% |
| Median | 56.87% |
| Standard deviation | 26.87 percentage points |
| Minimum | 0.00% |
| Maximum | 89.71% |

## 4. Interpretation

[Write your interpretation here.]

## 5. Limitations

[Document what these results cannot establish.]

## 6. Figures

[Add references to relevant figures when available.]

## 7. Reproducibility

Source notebook:
analysis/notebooks/01_overall_detection.ipynb

Analysis input:
analysis/results/formal_v3_detection_v1/run_metrics.csv