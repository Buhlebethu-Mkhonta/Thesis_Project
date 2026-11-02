"""Explicit settings shared by the detector and run preparation."""

# ============================================================
# Imports
# ============================================================
from dataclasses import dataclass


# ============================================================
# Shared detector settings
# ============================================================
# Preparation and runtime share this immutable settings record.
@dataclass(frozen=True)
class DetectorConfig:
    """Frozen inference and warm-up settings shared by preparation and runtime."""
    # ============================================================
    # Inference threshold, input size, and execution backend
    # ============================================================
    # Ignore detections with confidence below this value.
    confidence_threshold: float = 0.25
    # Image size passed to YOLO for inference, in pixels.
    image_size: int = 640
    # Run inference on the CPU.
    device: str = "cpu"
    # Backend name saved with each run for traceability.
    inference_backend: str = "ultralytics_pytorch"

    # ============================================================
    # Warm-up input and diagnostic stability settings
    # ============================================================
    # Run ten predictions before collecting experimental measurements.
    warmup_count: int = 10
    # Use the last 3 warm-up times to check if YOLO has settled.
    warmup_stability_window: int = 3
    # Diagnostic limit: (maximum - minimum) / median for the last three times.
    warmup_max_range_fraction: float = 0.20
    # Use the same input image for every run's warm-up.
    warmup_image: str = "simulations/assets/warmup/warmup_frame.png"
