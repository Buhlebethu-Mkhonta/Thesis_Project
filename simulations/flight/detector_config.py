"""Explicit settings shared by the detector and run preparation."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DetectorConfig:
    confidence_threshold: float = 0.25
    image_size: int = 640
    device: str = "cpu"
    inference_backend: str = "ultralytics_pytorch"
