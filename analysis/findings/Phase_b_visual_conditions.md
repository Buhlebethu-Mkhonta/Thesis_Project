# Phase B: Detection Performance Across Visual Conditions

## Status

Descriptive analysis completed.

Further verification of precision conventions and class-specific
detection performance remains pending.

## 1. Objective

Evaluate how the YOLO object detector performed under three
simulated visual conditions:

- Nominal
- Reduced visibility
- Low light

The analysis addresses RQ1:

"How does obstacle-detection performance vary across nominal,
low-light and reduced-visibility conditions?"

## 2. Data and Methods

The analysis used the validated dataset:

analysis/results/formal_v3_detection_v1/run_metrics.csv

A total of 54 experimental runs were evaluated, consisting
of 18 runs per visual condition.

The analysis examined:

- Run-level precision
- Run-level recall
- Run-level F1-score
- Descriptive statistics
- Recall distributions
- Visibility × obstacle density
- Visibility × landing-zone status

Mean values were calculated from individual run-level metrics.

No formal statistical significance tests were performed.

## 3. Detection Performance by Visual Condition

| Condition | Mean Precision | Mean Recall | Mean F1 |
|-----------|---------------:|------------:|--------:|
| Nominal | 82.30% | 64.39% | 71.84% |
| Reduced visibility | 67.48% | 10.36% | 18.41% |
| Low light | 79.19% | 62.24% | 69.41% |

### 3.1 Recall Differences

Mean recall under reduced visibility was 54.03 percentage
points lower than under nominal conditions.

The difference between nominal and low-light conditions
was considerably smaller at 2.15 percentage points.

The reduced-visibility condition also showed a substantial
decrease in mean F1-score.

### 3.2 Recall Variability

| Condition | Mean | Median | SD |
|-----------|-----:|-------:|---:|
| Nominal | 64.39% | 65.38% | 11.36 pp |
| Reduced visibility | 10.36% | 9.69% | 6.85 pp |
| Low light | 62.24% | 63.19% | 9.66 pp |

The observed recall ranges for reduced visibility did not
overlap with those recorded under nominal and low-light
conditions.

## 4. Visibility and Obstacle Density

Mean recall was compared across nine combinations of visual
conditions and obstacle densities.

Each combination contained six experimental runs.

| Condition | Low | Medium | High |
|-----------|----:|-------:|-----:|
| Nominal | 66.04% | 64.74% | 62.39% |
| Reduced visibility | 11.42% | 9.92% | 9.74% |
| Low light | 61.82% | 62.78% | 62.11% |

Under nominal conditions, recall decreased by 3.65 percentage
points between low and high obstacle densities.

Under reduced visibility, the corresponding difference
was 1.68 percentage points.

Low-light recall remained relatively stable across
the three density levels.

The observed density-related differences were substantially
smaller than the differences associated with visual conditions.

## 5. Visibility and Landing-Zone Status

| Condition | Clear | Blocked |
|-----------|------:|--------:|
| Nominal | 68.62% | 60.16% |
| Reduced visibility | 9.64% | 11.08% |
| Low light | 67.59% | 56.88% |

Under nominal and low-light conditions, mean recall was higher
in clear landing-zone configurations.

Under reduced visibility, recall remained extremely low
regardless of landing-zone status.

The observed differences between clear and blocked
configurations may reflect changes in obstacle placement
and their appearance in camera images.

## 6. Interpretation

Reduced visibility was associated with substantially poorer
object-detection performance than nominal and low-light
conditions.

Recall experienced a considerably greater reduction than
precision, indicating that missed obstacle appearances
were the more pronounced detection limitation under
reduced visibility.

The visibility-related differences remained apparent
across all obstacle-density levels and both landing-zone
configurations.

The observed relationship between obstacle density and
recall was comparatively small.

## 7. Limitations

The analysis is descriptive and does not establish
statistical significance.

Each exact experimental configuration was repeated
three times.

The comparisons are specific to the evaluated YOLO model,
simulated environments and visual degradation settings.

The analysis cannot establish the physical mechanism
responsible for the detection failures.

Run-level precision calculations require verification of
the convention used when no predictions were produced.

Class-specific detection performance requires further
investigation.

Detection performance does not directly demonstrate
real-world landing safety.

## 8. Figures

Figure B1:
Recall distribution by visual condition.

Figure B2:
Mean precision, recall and F1 by visual condition.

Figure B3:
Mean recall by visual condition and obstacle density.

## 9. Reproducibility

Source notebook:
analysis/notebooks/01_overall_detection.ipynb

Input dataset:
analysis/results/formal_v3_detection_v1/run_metrics.csv

Experimental runs: 54
Visual conditions: 3
Obstacle-density levels: 3
Landing-zone statuses: 2
Repetitions per exact configuration: 3