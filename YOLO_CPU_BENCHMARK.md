# YOLO CPU benchmark results

Date: 8 September 2026

**Recommendation: KEEP PYTORCH.** ONNX Runtime reduced median latency by **4.64%**, below the required 15% improvement. No material prediction differences were found.

This was a small engineering benchmark on the AMD Ryzen 5 3500U laptop with 16 GB RAM, using CPU inference only. The simulation pipeline and thesis experiment design were not changed.

## Model and images

Model: `models/yolo/visdrone_person_vehicle_pilot.pt`

The same three images were used for both backends:

- `results/phaseA_live_smoke_003/frames/frame_000001.png` — early frame
- `results/phaseA_live_smoke_003/frames/frame_000015.png` — middle frame
- `results/phaseA_live_smoke_003/frames/frame_000030.png` — late frame

## Environment and settings

| Item | Value |
|---|---|
| PyTorch | 2.14.0+cpu |
| Ultralytics | 8.4.138 |
| ONNX Runtime | 1.29.0 |
| ONNX | 1.22.0, installed temporarily |
| Execution provider | CPUExecutionProvider only |
| Image size | 640 |
| Confidence threshold | 0.25 |
| Batch size | 1 |
| Device | CPU |
| Thread settings | Library defaults; no tuning |

Both backends used the Ultralytics prediction interface and identical preprocessed tensor shapes of `1 × 3 × 480 × 640`. ONNX was exported from a temporary copy of the model using dynamic shapes, opset 18, no simplification, and no FP16 or quantization.

## Measurement protocol

- Pass 1: PyTorch, then ONNX; 15 predictions per image per backend.
- Pass 2: ONNX, then PyTorch; another 15 predictions per image per backend.
- Each backend block ran in a fresh process with 10 excluded warm-up predictions using frame 000001: 20 warm-ups per backend overall.
- Each backend had 30 measured predictions per image, totaling 90 measured predictions.
- Images were loaded into memory before timing.
- Timing covered only the complete `list(model.predict(...))` call. Model loading, disk image loading, export, file writing, and visualization were excluded.

## Latency results

Statistics pool the 90 measured predictions for each backend. IQR is the 75th percentile minus the 25th percentile.

| Metric | PyTorch CPU | ONNX Runtime CPU |
|---|---:|---:|
| Measured predictions | 90 | 90 |
| Median latency | 94.80 ms | 90.40 ms |
| Mean latency | 98.90 ms | 91.81 ms |
| IQR | 14.30 ms | 14.39 ms |
| 95th percentile latency | 126.94 ms | 109.43 ms |
| Median equivalent throughput | 10.55 predictions/s | 11.06 predictions/s |

Equivalent throughput is `1000 / median latency in milliseconds`.

ONNX latency improvement, calculated using unrounded medians:

`(PyTorch median - ONNX median) / PyTorch median × 100 = 4.64%`

## Correctness comparison

Every measured output was compared against the first PyTorch output for its image, matching detections by class and bounding-box coordinates independently of output order.

| Frame | PyTorch detection count | ONNX detection count | Detected classes in both |
|---|---:|---:|---|
| 000001 | 1 | 1 | ID 1: vehicle |
| 000015 | 2 | 2 | ID 1: vehicle |
| 000030 | 0 | 0 | None |

- Maximum absolute confidence difference: **0.00000143**.
- Maximum bounding-box coordinate difference: **0.0000305 pixels**.
- No missing or additional detections, changed classes, or substantially shifted boxes were observed.
- Sanity-check tolerances were 0.01 absolute confidence and 2 pixels per box coordinate.

These checks cover only the selected three frames; no person detections occurred in this sample.

## Decision

The predefined rule requires both no material prediction differences and at least a 15% reduction in overall median latency. Correctness passed, but the measured improvement was only 4.64%. **Keep the current PyTorch backend.** ONNX was not integrated into the simulation pipeline.

## Temporary files and repository status

Temporary artifacts were retained in `/tmp/thesis-yolo-cpu-benchmark/`:

- `benchmark.py`
- `visdrone_person_vehicle_pilot.pt` and `visdrone_person_vehicle_pilot.onnx`
- `export.log` and `benchmark.log`
- `block_1_pytorch.json`, `block_2_onnx.json`, `block_3_onnx.json`, and `block_4_pytorch.json`
- `report.json` with full-precision results and prediction details
- `deps/` containing temporary ONNX 1.22.0 and ml_dtypes 0.6.0 installations
- `runtime-memory.ses`, a runtime-generated file moved out of the repository

Additional temporary directories: `/tmp/thesis-benchmark-uv-cache/` and `/tmp/Ultralytics/`. Files under `/tmp` may be removed by the system.

Immediately after the benchmark, `git status --short` produced no output: the repository was clean. This Markdown report was added afterward at the user's request. No project dependencies, simulation code, or experiment matrix were changed. Nothing was committed or pushed.
