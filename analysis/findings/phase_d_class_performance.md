# Phase D: Class-Specific Detection Performance

**Thesis:** Simulation-Based Evaluation of Vision-Based Obstacle Detection for Emergency Landings for Autonomous Delivery Drones  
**Analysis status:** Supporting descriptive analysis completed; final figure export and reproducibility check pending.  
**Role in thesis:** Supports the detection-performance research questions, especially the visual-condition analysis (RQ1). **This is not a separate research question or an additional experiment.**

## 1. Objective and scope

Determine whether the frozen YOLO detector identified **person** and **vehicle** obstacles with similar reliability, and whether the reduction in recall under simulated reduced-visibility conditions affected the classes differently.

The scope is deliberately limited to:

1. Overall class-specific detection counts, micro-aggregated precision and recall.
2. Mean run-level recall by visual condition.
3. One grouped bar chart of recall by class and visual condition.

No further class-specific density experiments, model training, or causal analysis are proposed.

## 2. Data and methodology

**Experimental data:** 54 validated formal simulation runs containing 1,551 evaluated camera frames. The design includes three visual conditions (`nominal`, `low_light`, `reduced_visibility`), three obstacle-density levels, two landing-zone statuses, and three seeds per exact condition. Each visual-condition group contains **18 runs**.

**Detector and operational evaluation:** The frozen CPU-based YOLO detector (`models/yolo/yolo26n_final.pt`) was evaluated using predictions recorded during simulation, at the operational confidence threshold of **0.25** and one-to-one, class-consistent ground-truth matching at **IoU ≥ 0.50**. These are *operating-point* metrics, **not AP or mAP**.

**Primary inputs:**

- `analysis/results/formal_v3_detection_v1/run_metrics.csv`
- `analysis/results/formal_v3_detection_v1/detection_matches.csv`

**Analysis notebook:** `analysis/notebooks/03_class_performance.ipynb`

Two complementary methods were used:

- **Micro aggregation:** Add TP, FP, and FN across all evaluated runs for each class, then calculate precision as TP/(TP+FP) and recall as TP/(TP+FN). This describes the proportion of recorded *object appearances* detected, giving more weight to runs with more appearances.
- **Run-level aggregation:** Calculate recall within each experimental run and average those values across the 18 runs for each visual condition. Each run contributes equally. Run-level comparisons are the preferred basis for contrasting experimental conditions.

Object appearances are annotations across frames; they are **not counts of unique physical people or vehicles**. Analysis is descriptive. Frames and detections within a run are not treated as independent experimental repetitions.

## 3. Overall class-specific detection results

### Table D1. Pooled detection outcomes and micro-aggregated metrics

| Class | TP | FP | FN | Annotated appearances (TP + FN) | Micro precision | Micro recall |
|---|---:|---:|---:|---:|---:|---:|
| Person | 1,462 | 764 | 2,969 | 4,431 | 65.68% | 32.99% |
| Vehicle | 1,971 | 42 | 1,439 | 3,410 | 97.91% | 57.80% |
| **Total counts** | **3,433** | **806** | **4,408** | **7,841** | — | — |

**Observed results.** Vehicle recall exceeded person recall by **24.81 percentage points** (57.80% versus 32.99%). Vehicle precision was also higher (97.91% versus 65.68%). Person detections generated 764 false-positive records, compared with 42 for vehicle detections.

**Interpretation.** In the pooled evaluated appearances, the detector identified a larger share of vehicles than people. High vehicle precision must not be confused with comprehensive vehicle detection: vehicle recall was only 57.80%, indicating that **42.20% of annotated vehicle appearances were missed**. For person appearances, **67.01% were missed**. These percentages describe the frozen simulation dataset, not a probability of detecting a unique object or a real-world safety guarantee.

### Undefined precision: verified treatment

Run-level precision was undefined in **seven class/run entries across six runs**: **two person-precision entries** and **five vehicle-precision entries**. All six affected runs occurred under `reduced_visibility`. Inspection of the corresponding match records confirmed that, for each undefined class/run precision entry, **TP = 0, FP = 0, and FN > 0**. Therefore, the detector produced no predictions for that class even though annotated appearances were present.

Undefined precision is retained as `NaN`, **not imputed as zero**. Any average of per-run precision must disclose the valid denominator (**52 person-run values; 49 vehicle-run values**). The micro-aggregated precision values in Table D1 remain defined because the pooled TP+FP denominators are positive. Recall in the affected runs was correctly **0%**, since annotated appearances were present but undetected.

## 4. Detection recall by visual condition

### Table D2. Mean run-level recall by visual condition (18 runs per condition)

| Visual condition | Person recall | Vehicle recall | Vehicle − person gap |
|---|---:|---:|---:|
| Nominal | 50.57% | 83.83% | 33.26 pp |
| Low light | 45.73% | 85.94% | 40.21 pp |
| Reduced visibility | 8.81% | 12.05% | 3.24 pp |

*Values are means of run-specific recall, not micro-aggregated class recall. Differences are calculated from the reported rounded means; pp = percentage points.*

Relative to nominal conditions:

- **Person recall** declined by **41.76 percentage points** (50.57% to 8.81%).
- **Vehicle recall** declined by **71.78 percentage points** (83.83% to 12.05%).

**Observed results.** Person recall was lower than vehicle recall in all three visual conditions. Under nominal and low-light conditions, vehicles had a substantial recall advantage. Under reduced visibility, both classes had very low recall and the gap narrowed to 3.24 percentage points. The larger *absolute* drop was in vehicle recall because its nominal baseline was much higher.

Low-light vehicle recall (85.94%) slightly exceeded its nominal value (83.83%), but that descriptive difference **does not demonstrate that low light improves vehicle detection**.

**Interpretation.** Reduced visibility was associated with severe degradation of both classes. The overall visibility-related recall reduction documented in Phase B is therefore **not limited to one obstacle class**. The results are relevant to emergency landing perception because missing annotated person appearances is a particularly important limitation. However, detection of an object and a correct landing-zone safety decision are distinct outcomes and must not be equated.

## 5. Figure

**Figure D1 — Mean run-level person and vehicle recall across visual conditions.** Grouped bar chart with `nominal`, `low_light` and `reduced_visibility` on the horizontal axis, mean run-level recall (%) on the vertical axis, and separate series for `person` and `vehicle`. Each condition mean represents **18 runs**.

**Source:** `analysis/notebooks/03_class_performance.ipynb`. Export the notebook-generated figure to a reproducible file during final reporting; do not manually edit plotted values.

**Suggested caption:** *Mean run-level recall of the person and vehicle detector classes across simulated visual conditions (18 experimental runs per condition). Recall is calculated separately for each run before averaging. The figure presents descriptive differences and does not establish statistical significance.*

## 6. Methodological limitations

1. **Class composition:** People and vehicles occurred with different frequencies (4,431 versus 3,410 annotated appearances). Micro aggregation weights individual appearances, whereas run-level averages weight runs equally. The two are complementary, not interchangeable.
2. **Uncontrolled class characteristics:** Class appearance, apparent size, geometry, placement, occlusion and viewpoint may differ. This analysis does not isolate which characteristics explain the class-recall gap.
3. **Repeated observations:** The same simulated object can be annotated in multiple frames. Pooled appearances are not independent objects, and the analysis does not support formal independence-based significance claims.
4. **Limited repetitions:** Each exact scenario has only three seeds. No inferential claim that class differences are statistically significant is made.
5. **Undefined precision:** Seven run/class precision values are undefined due to zero predictions; replacing them with zero would depart from the frozen evaluation definition.
6. **Operational and simulation boundaries:** These results concern the frozen model, camera, confidence/IoU thresholds and simulated scenarios. They do not establish performance on real-world flight imagery or safe closed-loop emergency landing.
7. **Landing-zone asymmetry:** Under the frozen scenario generator, the designated landing-zone blocker was a **person** in blocked runs. The experiment did not separately test vehicles as designated blockers; vehicle-detection results should not be presented as evidence of vehicle-blocked landing-zone decision performance.

## 7. Consolidated conclusion

**Person and vehicle obstacle detection did not exhibit comparable recall in the evaluated dataset.** Pooled vehicle recall was **57.80%**, compared with **32.99%** for person appearances, a difference of **24.81 percentage points**. The class gap was evident under nominal and low-light conditions, but reduced visibility was associated with severe recall losses for **both** classes: mean run-level recall fell to **8.81% for people** and **12.05% for vehicles**. These findings add class-level detail to the main visual-condition analysis without extending the thesis scope or establishing the cause of class differences.

## 8. Reproducibility and remaining checks

**Analysis sources:** `run_metrics.csv` for per-run class recall and condition grouping; `detection_matches.csv` for class TP/FP/FN and the audit of undefined precision.

**Arithmetic checks:** Overall counts reconcile with the validated detection analysis: TP=3,433, FP=806, FN=4,408, ground-truth appearances=7,841. All 54 runs are retained. No missing precision values were converted to zero.

**Before final thesis submission:**

- Export Figure D1 from code and record the figure output path.
- Confirm that the notebook produces Tables D1–D2 from the frozen CSVs without manual adjustment.
- Record final notebook/code version and analysis provenance alongside the main reproducibility manifest.

**Status:** Phase D's **planned supplementary analysis is complete**; these are figure/provenance finalisation tasks, not grounds for expanding the experiment.
