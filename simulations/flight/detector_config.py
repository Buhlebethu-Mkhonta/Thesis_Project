#=====================================
#Explicit settings shared by the detector and run preparation
#=====================================
"""Explicit settings shared by the detector and run preparation."""

#=====================================
#Imports
#=====================================
from dataclasses import dataclass


#=====================================
#Shared YOLO model settings
#=====================================
# Both run preparation and the detector create this same settings record.
# Frozen fields prevent values from being reassigned on an existing record.
@dataclass(frozen=True)
class DetectorConfig:
    # Ignore detections with confidence below this value.
    confidence_threshold: float = 0.25
    # Image size passed to YOLO for inference, in pixels.
    image_size: int = 640
    # Run inference on the CPU.
    device: str = "cpu"
    # Backend name saved with each run for traceability.
    inference_backend: str = "ultralytics_pytorch"

    #Run YOLO 5 times before measuring
    warmup_count: int = 10
    # Use the last 3 warm-up times to check if YOLO has settled.
    warmup_stability_window: int = 3
    # Allowe a 20% variation between the last 3 times
    warmup_max_range_fraction: float = 0.20
    # Always use the same image for YOLO warmup
    warmup_image: str = "simulations/assets/warmup/warmup_frame.png"
