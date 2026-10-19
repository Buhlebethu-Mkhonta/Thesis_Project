# Phase E: Computational Performance Analysis

**Research question:** RQ3 — How does the YOLO-based obstacle detection system perform computationally under the evaluated simulated emergency landing conditions?

**Status:** Primary descriptive analysis and warm-up sensitivity analysis complete. Final figure export and protocol compliance checks remain (Section 11).

## 1. Objective and scope

Evaluate the computational performance of the **frozen YOLO detector running on the CPU** during the completed PX4 SITL/Gazebo Sim experimental runs. The emphasis is on measured prediction-call latency, the corresponding inference-only throughput, variability between runs, and associations with the three simulated visual conditions. A predefined warm-up sensitivity analysis examines whether runs passing a diagnostic timing-stability check differed from those failing it.

This phase **does not** evaluate end-to-end camera-to-control delay, achieved camera processing rate, real-time landing safety, or the individual CPU demands of PX4, Gazebo and ROS 2. No additional runs, new inference backends, or optimisation experiments were performed.

## 2. Data sources and measurement definitions

The frozen experimental dataset comprises **54 simulation runs** and **1,551 evaluated frames**:

- `analysis/results/formal_v3_detection_v1/run_metrics.csv` — run-level median inference latency and median derived inference FPS, alongside scenario factors.
- `analysis/results/formal_v3_detection_v1/frame_metrics.csv` — recorded timing for each evaluated frame.
- `results/<run_id>/run_metadata.json` — warm-up pass/fail outcome and stability fraction for each original run.
- `analysis/DETECTION_LATENCY_ANALYSIS_PROTOCOL.md` — predefined primary analysis unit, timing summaries and warm-up sensitivity requirements.
- `simulations/flight/yolo_detector.py` — detector implementation and timing boundary.

The detector measures elapsed wall-clock time around the **complete Ultralytics `model.predict()` call** using a high-resolution timer. The measurement therefore represents *prediction-call latency*, not just a neural-network forward pass and not the entire perception/control pipeline.

The recorded `inference_throughput_fps` is computed as the reciprocal of inference time in seconds:

\[
\mathrm{inference\text{-}only\ FPS}=\frac{1000}{\mathrm{inference\ latency\ (ms)}}.
\]

A direct frame-level calculation reproduced the recorded FPS with a maximum absolute discrepancy of **8.88 × 10⁻¹⁶ FPS** (floating-point rounding). Thus, FPS is a **derived expression of the latency measurement**, *not* an independently measured camera frame rate or achieved end-to-end throughput.

**Unit of analysis:** The **run** is the primary experimental unit. The main latency summary describes the distribution of the **54 within-run median prediction times**. Frame-level descriptive statistics are secondary; the 1,551 frames are repeated observations nested within runs.

## 3. Timing data validation

| Quality check | Result |
|---|---:|
| Completed experimental runs | 54 |
| Evaluated frame timing rows | 1,551 |
| Missing run-level latency/FPS values | 0 |
| Missing frame-level latency/FPS values | 0 |
| Non-positive run-level latency/FPS values | 0 |
| Non-positive frame-level latency/FPS values | 0 |

All recorded timing values were included. No runs or frames were excluded as outliers.

## 4. Overall CPU prediction-call performance

### 4.1 Primary: distribution of run-level medians (n = 54)

| Statistic | Median latency per run (ms) | Median derived FPS per run |
|---|---:|---:|
| Mean | 1,253.17 | 0.94 |
| Sample standard deviation | 493.15 | 0.38 |
| Minimum | 494.01 | 0.50 |
| 25th percentile | 808.91 | 0.56 |
| Median | 1,009.46 | 0.99 |
| 75th percentile | 1,791.91 | 1.24 |
| Maximum | 1,980.47 | 2.03 |

The **mean of run-median latencies** was **1,253.17 ms** (SD **493.15 ms**). The **median of run medians** was **1,009.46 ms**. Accordingly, the typical recorded prediction call in the integrated experimental setting took approximately one second, although run-level medians varied widely.

The reported mean of run-median FPS values (**0.94 FPS**) is **not** expected to equal `1000 / 1,253.17 ms`, because averaging reciprocals and taking the reciprocal of an average are different calculations.

### 4.2 Secondary: pooled frame-level observations (n = 1,551)

| Statistic | Frame prediction-call latency (ms) | Derived frame FPS |
|---|---:|---:|
| Mean | 1,087.56 | 1.22 |
| Standard deviation | 537.23 | 0.72 |
| Minimum | 188.83 | 0.38 |
| 25th percentile | 712.70 | 0.63 |
| Median | 942.07 | 1.06 |
| 75th percentile | 1,576.38 | 1.40 |
| Maximum | 2,662.71 | 5.30 |

The pooled frame-level median was **942.07 ms**, and individual measured prediction calls ranged from **188.83 ms to 2,662.71 ms**. These pooled figures give more weight to runs with more evaluated frames; they must not replace the primary run-level comparisons.

## 5. Inference latency by visual condition

Each condition included **18 runs**. Statistics below are based on the **median inference latency of each run**.

| Visual condition | Runs | Mean (ms) | Median (ms) | SD (ms) | Minimum (ms) | Maximum (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Nominal | 18 | 1,538.27 | 1,787.59 | 474.10 | 656.19 | 1,980.47 |
| Low light | 18 | 889.51 | 857.46 | 264.85 | 494.01 | 1,690.67 |
| Reduced visibility | 18 | 1,331.73 | 1,466.91 | 480.29 | 748.96 | 1,912.62 |

**Descriptive differences in mean run-median latency:**

- Nominal minus low light: **648.76 ms**.
- Reduced visibility minus low light: **442.22 ms**.
- Nominal minus reduced visibility: **206.54 ms**.

Low-light runs generally recorded lower latency and less between-run spread. Nominal and reduced-visibility runs had overlapping latency ranges, although nominal runs had higher mean and median latencies.

These are **associations within the recorded experiments**, not evidence that reducing or increasing image brightness directly changes the detector's execution speed. CPU scheduling, competing simulator workloads, thermal behaviour and experiment execution conditions were not independently isolated; causal mechanisms remain untested. No statistical-significance claims are made.

## 6. Run-level visualisation

**Figure E1 — Median CPU prediction-call latency for each of the 54 experimental runs, coloured by visual condition.** Each point represents one run. The horizontal axis is **dataset index grouped by visual condition**, *not verified chronological execution order*. Connecting the points with a temporal trend line would therefore be misleading.

The scatter plot shows broad differences among runs within the same condition, as well as generally lower latency among low-light runs. It complements the grouped numerical table rather than replacing it.

**Figure provenance:** `analysis/notebooks/04_computational_performance.ipynb` (plot created during interactive analysis). **Final exported figure path: to be added when saved.**

## 7. Warm-up implementation and stability audit

The detector executed fixed warm-up predictions **before** collecting experimental predictions. These warm-up calls were **not included** in `timing/inference.csv` or the formal frame-level timing analysis. The diagnostic stability statistic compared variation among the last configured warm-up prediction times against a frozen threshold of **0.20**. A failed diagnostic did not terminate an experiment or justify excluding its results.

The first attempt to join warm-up metadata accidentally used an absolute path to the *same* run for every record, yielding 54 apparent failures and identical fractions. That **analysis-loading error was corrected** by reading `results/<run_id>/run_metadata.json` for each run and validating its `run_id`. The corrected results reconcile with the archived dataset: **8 passed and 46 failed**.

### 7.1 Stability fractions

| Statistic | Failed check | Passed check |
|---|---:|---:|
| Runs | 46 | 8 |
| Mean stability fraction | 0.698 | 0.105 |
| Median stability fraction | 0.664 | 0.098 |
| SD | 0.316 | 0.061 |
| Minimum | 0.228 | 0.021 |
| Maximum | 1.478 | 0.186 |

Only **8/54 runs (14.81%)** satisfied the warm-up stability threshold. **46/54 (85.19%)** exceeded it. This demonstrates that the defined pre-recording stability criterion was frequently unmet; it does *not* imply that 46 runs failed their experiment validation.

### 7.2 Sensitivity: experimental latency grouped by warm-up result

| Statistic | Failed check | Passed check |
|---|---:|---:|
| Runs | 46 | 8 |
| Mean run-median latency (ms) | 1,181.31 | 1,666.38 |
| Median run-median latency (ms) | 941.34 | 1,802.42 |
| SD (ms) | 477.76 | 380.71 |
| Minimum (ms) | 494.01 | 797.93 |
| Maximum (ms) | 1,980.47 | 1,955.85 |

The warm-up-passed subset had **485.07 ms higher mean run-median latency** than the failed subset (1,666.38 − 1,181.31 ms). This result is not inherently contradictory: **stability measures variation, whereas latency measures elapsed time**. A consistently slow predictor can pass a stability check, while a faster but variable predictor can fail.

The comparison is **diagnostic only**. The groups are unequal (8 versus 46), were not assigned experimentally and may contain different scenario compositions or operating conditions. No causal effect of warm-up status can be inferred. Crucially, the eight passing runs **do not replace** the full 54-run primary results; selecting only those runs would violate the frozen protocol and risk selection bias.

## 8. Interpretation of the standalone benchmark discrepancy

Earlier standalone engineering measurements sometimes reported CPU prediction times around **80–120 ms after warm-up**, whereas the formal integrated simulations produced run-median latencies around **one second**. These timings were obtained under different execution or measurement conditions and must **not** be presented as directly equivalent benchmarks. Concurrent simulator processes, measurement boundaries or other system conditions may contribute, but the formal study did not isolate their contributions. The thesis should **report the discrepancy as a limitation without asserting a cause**.

## 9. Provisional answer to RQ3

> During the 54 integrated CPU-only simulation experiments, YOLO prediction-call latency was relatively high and variable. The mean of run-level median latencies was **1,253.17 ms** (SD **493.15 ms**), and the median of those run medians was **1,009.46 ms**. Low-light runs exhibited lower recorded latency than nominal and reduced-visibility runs, but the design does not establish that visual conditions caused the difference. Inference FPS was derived mathematically from recorded prediction time and is not an independently measured end-to-end throughput. Only **8 of 54** warm-ups met the predefined stability check; all runs remained in the primary analysis. These results indicate substantial computational limitations in the evaluated integrated CPU-only configuration, without establishing the system's end-to-end real-time safety capability.

## 10. Methodological limitations

1. **Measurement boundary:** The timed `model.predict()` call is not camera acquisition, ROS transport, perception-to-decision latency or PX4 response time.
2. **Hardware and workload specificity:** Results describe the evaluated CPU-only laptop and integrated software stack, not a general YOLO hardware benchmark.
3. **Uncontrolled execution influences:** CPU load, background tasks, thermal effects and run chronology were not isolated. Visual-condition differences must not be interpreted causally.
4. **Repeated frame observations:** Frame observations from the same run are correlated; run-level summaries remain primary.
5. **Derived throughput:** FPS is the reciprocal of prediction-call duration; it does not establish sustained camera or pipeline processing rate.
6. **Warm-up diagnostics:** The 8/46 split demonstrates frequent failure of the *defined stability criterion*, not invalid experiments. Passed and failed groups are not experimentally comparable samples.
7. **No demonstrated real-time threshold:** No independently validated end-to-end response budget or landing safety criterion was assessed. Claims of real-time emergency landing suitability are therefore not supported.
8. **Limited inference:** Statistics are descriptive; no significance tests or population-wide performance estimates are claimed.

## 11. Reproducibility and remaining reporting tasks

**Analysis notebook:** `analysis/notebooks/04_computational_performance.ipynb`.

**Source data and code:** See Section 2. Preserve the original 54 run directories unmodified. The warm-up join must read each run's own metadata and verify the identifier; do not hardcode a specific run's absolute file path.

**Final reporting checks (no additional experiments required):**

- [x] Verify all 54 run metrics and 1,551 frame timing rows are present and positive.
- [x] Verify recorded FPS equals `1000 / inference_time_ms` to floating-point precision.
- [x] Compute run-level latency and FPS distributions and frame-level supporting summaries.
- [x] Compare run-median latency across visual conditions.
- [x] Produce a 54-run latency scatter plot in the notebook (dataset order, not chronology).
- [x] Recover correct warm-up metadata and calculate sensitivity tables (8 passed, 46 failed).
- [ ] **Save Figure E1 to a tracked output path** and add its final filename here.
- [ ] **Meet the frozen protocol's figure requirement for both run-median latency and FPS distributions** (for example, a compact two-panel figure; the FPS panel is explicitly labelled as derived and must not be interpreted independently).
- [ ] Export underlying figure data and record the analysis Git commit, dependency versions and input hashes in the final reproducibility manifest, as required by the frozen protocol.

**Conclusion:** RQ3's descriptive numerical analyses are complete. Outstanding tasks concern presentation and reproducibility, not additional measurements.
