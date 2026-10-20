# Phase H: Final Experimental Condition Comparisons

## Status

The predefined landing-status and visual-condition × landing-status comparisons have been computed using the 54-run frozen operational detection dataset. The user reported that the micro-aggregation validation passed. **Verification that all Phase H derived files have been successfully archived remains unconfirmed in this conversation.** This document is a descriptive findings record, not evidence of an archive audit.

## 1. Purpose and data

This analysis completes descriptive detection comparisons for (1) target landing-zone status (`clear` versus `blocked`) and (2) visual condition × landing-zone status. It reuses `analysis/results/formal_v3_detection_v1/run_metrics.csv`, with 54 unique runs, evenly allocated between blocked (27) and clear (27). Each combination of the three visual conditions and two landing-zone statuses contains nine runs.

The underlying operational object-detection results use the frozen YOLO26n model, confidence threshold 0.25, and one-to-one class-consistent matching at IoU 0.50. No model inference, training, additional simulation, or rematching was performed for Phase H.

Two aggregations are reported: **mean run-level** values, giving equal weight to each run, and **micro-aggregated** values, summing true positives (TP), false positives (FP), and false negatives (FN) before computing metrics. Run-level descriptive comparisons are primary. Results are descriptive: no inferential significance tests or independent causal claims are made.

## 2. Experimental coverage and validation

| Visual condition | Blocked runs | Clear runs |
|---|---:|---:|
| Nominal | 9 | 9 |
| Low light | 9 | 9 |
| Reduced visibility | 9 | 9 |
| **Total** | **27** | **27** |

The grouped counts reconcile to **TP = 3,433; FP = 806; FN = 4,408; ground-truth appearances = 7,841**. These are repeated object appearances in camera frames, not unique obstacles. The user's notebook reported `PHASE H GROUP VALIDATION PASSED` and `PHASE H MICRO-AGGREGATION VALIDATION PASSED`.

## 3. Detection performance by landing-zone status

### 3.1 Mean run-level metrics

| Metric | Blocked | Clear | Clear − blocked (percentage points) |
|---|---:|---:|---:|
| Precision | 72.50% | 80.63% | +8.13 |
| Recall | 42.70% | 48.62% | +5.92 |
| F1 | 49.42% | 58.51% | +9.09 |

The run-level recall distribution was broad: blocked mean 42.70%, SD 24.09 pp, median 51.61%, IQR 46.93 pp; clear mean 48.62%, SD 29.55 pp, median 63.01%, IQR 54.41 pp. These distributions indicate considerable variation between experimental runs.

### 3.2 Micro-aggregated metrics

| Landing-zone status | Runs | Ground-truth appearances | Predictions | TP | FP | FN | Precision | Recall | FNR | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Blocked | 27 | 4,246 | 2,343 | 1,768 | 575 | 2,478 | 75.46% | 41.64% | 58.36% | 53.67% |
| Clear | 27 | 3,595 | 1,896 | 1,665 | 231 | 1,930 | 87.82% | 46.31% | 53.69% | 60.64% |

Both aggregation approaches show higher precision, recall, and F1 in clear configurations. Micro and run-level percentages differ because micro aggregation weights runs according to their numbers of annotated appearances and predictions.

## 4. Visual condition × landing-zone status

### 4.1 Mean run-level recall

| Visual condition | Blocked (9 runs) | Clear (9 runs) | Clear − blocked (pp) |
|---|---:|---:|---:|
| Nominal | 60.16% | 68.62% | +8.46 |
| Low light | 56.88% | 67.59% | +10.71 |
| Reduced visibility | 11.08% | 9.64% | −1.44 |

### 4.2 Micro-aggregated detection outcomes and metrics

| Visual condition | Status | GT | TP | FP | FN | Micro precision | Micro recall | Micro FNR | Micro F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Nominal | Blocked | 1,147 | 698 | 188 | 449 | 78.78% | 60.85% | 39.15% | 68.67% |
| Nominal | Clear | 993 | 667 | 64 | 326 | 91.24% | 67.17% | 32.83% | 77.38% |
| Low light | Blocked | 1,597 | 928 | 308 | 669 | 75.08% | 58.11% | 41.89% | 65.51% |
| Low light | Clear | 1,321 | 880 | 114 | 441 | 88.53% | 66.62% | 33.38% | 76.03% |
| Reduced visibility | Blocked | 1,502 | 142 | 79 | 1,360 | 64.25% | 9.45% | 90.55% | 16.48% |
| Reduced visibility | Clear | 1,281 | 118 | 53 | 1,163 | 69.01% | 9.21% | 90.79% | 16.25% |

Clear configurations had higher recall in nominal and low-light scenes. Under reduced visibility both clear and blocked configurations had very low recall, and the small direction reversal is not strong evidence of a meaningful status effect. Visual-condition differences are much larger than the marginal difference between clear and blocked groups.

## 5. Interpretation boundaries

- **Detector outcomes, not safety decisions:** The above recall, precision, and F1 scores measure object detection. They do not measure whether a safe/unsafe landing-zone decision was correct. The separate archived safety analysis addresses that question.
- **Status changes scene composition:** `clear` means that the protected landing zone is unobstructed; it does not mean that the camera frame contains no obstacles. The blocked configuration includes a designated person obstacle. Consequently, status comparisons do not isolate a simple causal intervention on detector accuracy.
- **Runs are the experimental unit:** Frames and annotated appearances within a run are correlated. The balanced groups do not justify treating object appearances as independent replications.
- **Descriptive evidence only:** No p-values or general population claims are warranted from the frozen scenario matrix and limited repetition structure.
- **Simulated setting:** Findings apply to the evaluated model, obstacle taxonomy, camera, simulator, conditions, and operational confidence setting. They do not establish real-world flight safety.

## 6. Conclusion

The 54-run operational evaluation produced better average detection performance in clear landing-zone configurations than in blocked configurations. This pattern appeared under nominal and low-light conditions but not under reduced visibility, where recall fell below approximately 11% in both configurations. These findings reinforce the earlier evidence that visual degradation was the dominant observed performance limitation. They do not establish that the landing-zone status independently caused the detection differences, nor do they evaluate closed-loop landing safety.

## 7. Reproducibility and remaining checks

The Phase H notebook is `analysis/notebooks/07_final_condition_comparisons.ipynb`. Intended archive directory: `analysis/results/formal_v3_final_conditions_v1/`, with the run-level and micro-aggregated CSV tables and `analysis_metadata.json`. **Check that `PHASE H OUTPUT VERIFICATION PASSED` is displayed in the notebook and that the outputs are present before marking the archive complete.** Preserve the frozen source file and hash; do not overwrite earlier versions. The visual condition × obstacle density comparison was documented separately in the Phase C obstacle-density findings and should be referenced rather than recomputed here.
