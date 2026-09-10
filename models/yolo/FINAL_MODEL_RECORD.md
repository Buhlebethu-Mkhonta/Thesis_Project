# Final YOLO Detector Record

## Final checkpoint

File:

`models/yolo/yolo26n_final.pt`

SHA256:

`e390a4db0f809dc6e7d6bb2aae96ef2b662b60c15da5d6982d106338c9cb0661`

Classes:

- 0: person
- 1: vehicle

The `vehicle` class is an aggregated transport-obstacle class derived from
VisDrone bicycle, car, van, truck, tricycle, awning-tricycle, bus, and motor
annotations.

## Training provenance

Dataset:

`VisDrone2019-DET`, converted to the two-class
`visdrone_person_vehicle_v2` dataset.

Training run:

`final_visdrone_person_vehicle_v2_yolo26n_attempt2`

Base model:

`yolo26n.pt`

Training environment:

- Ultralytics: 8.4.138
- PyTorch: 2.11.0+cu128
- GPU: NVIDIA Tesla T4
- Image size: 640
- Batch size: 16
- Maximum epochs: 100
- Patience: 20
- Seed: 42
- Deterministic: true
- Requested optimizer: auto
- Resolved optimizer: MuSGD(lr=0.01, momentum=0.9)

The final checkpoint was selected using validation mAP50-95.

Selected epoch:

`87`

Validation metrics at selected epoch:

- mAP50: 0.56114
- mAP50-95: 0.28953

## Held-out VisDrone test-dev evaluation

The frozen checkpoint was evaluated once on the untouched VisDrone
test-dev split.

Overall:

- Precision: approximately 0.638
- Recall: approximately 0.429
- mAP50: approximately 0.457
- mAP50-95: approximately 0.237

Person:

- Precision: approximately 0.551
- Recall: approximately 0.230
- mAP50: approximately 0.247
- mAP50-95: approximately 0.0877

Vehicle:

- Precision: approximately 0.725
- Recall: approximately 0.627
- mAP50: approximately 0.667
- mAP50-95: approximately 0.386

The held-out test-dev results were not used for additional training,
hyperparameter tuning, or model selection.

## Final experiment inference configuration

- Backend: Ultralytics PyTorch
- Device: CPU
- Image size: 640
- Confidence threshold: 0.25
- Warm-up predictions: 10

## Local integration verification

The checkpoint was verified on the thesis laptop before freezing.

Checks passed:

- SHA256 identity check
- Local Ultralytics checkpoint loading
- Correct `{0: person, 1: vehicle}` class mapping
- Existing YOLOCameraTest pipeline load and warm-up
- Live Gazebo camera inference through ROS 2
- ROS inference-time publication
- ROS detection-count publication
- ROS inference-throughput publication
- Full regression suite: 190 tests passed

This checkpoint is frozen for the final thesis experiments. It must not be
retrained, replaced, or modified during the 54-run experimental campaign.
