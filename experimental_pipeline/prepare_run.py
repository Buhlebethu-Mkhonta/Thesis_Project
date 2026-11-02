"""Prepare one experimental run and save its metadata."""

# ============================================================
# Imports
# ============================================================
import argparse
from pathlib import Path

from experimental_pipeline.run_metadata import RunMetadata
from experimental_pipeline.asset_config import load_asset_footprints
from experimental_pipeline.obstacle_placement import ObstaclePlacementGenerator
from simulations.flight.config import FlightConfig
from simulations.flight.detector_config import DetectorConfig


# ============================================================
# Command-line interface
# ============================================================
def main():
    """Create metadata for one experimental run and save it as JSON."""

    # ============================================================
    # Command-line arguments
    # ============================================================
    parser = argparse.ArgumentParser(description="Prepare metadata for one thesis run")

    parser.add_argument("--run-id", required=True)
    parser.add_argument("--world", required=True)
    parser.add_argument("--scenario-id", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--visual-condition", required=True)
    parser.add_argument("--obstacle-density", required=True)
    parser.add_argument("--landing-status", required=True)
    parser.add_argument("--model-path", required=True)
    parser.add_argument("--run-directory", required=True)

    args = parser.parse_args()

    # ============================================================
    # Load shared experiment settings
    # ============================================================
    detector = DetectorConfig()
    flight = FlightConfig()
    placement = ObstaclePlacementGenerator(seed=args.seed, asset_footprints=load_asset_footprints())

    # ============================================================
    # Create run metadata
    # ============================================================
    metadata = RunMetadata.create(
        run_id=args.run_id,
        scenario_id=args.scenario_id,
        seed=args.seed,
        world=args.world,
        visual_condition=args.visual_condition,
        obstacle_density=args.obstacle_density,
        target_landing_status=args.landing_status,
        model_path=args.model_path,
        confidence_threshold=detector.confidence_threshold,
        image_size=detector.image_size,
        device=detector.device,
        # YOLO warm-up protocol
        warmup_count=detector.warmup_count,
        warmup_stability_window=detector.warmup_stability_window,
        warmup_max_range_fraction=detector.warmup_max_range_fraction,
        warmup_image=detector.warmup_image,
        initial_altitude_m=flight.target_altitude,
        evaluation_min_altitude_m=flight.evaluation_min_altitude,
        landing_zone_radius_m=placement.landing_zone_radius_m,
        observation_area_width_m=placement.observation_width_m,
        observation_area_height_m=placement.observation_height_m,
        camera_config_path="configs/camera_config.yaml",
    )

    # ============================================================
    # Save metadata
    # ============================================================
    output_directory = Path(args.run_directory)
    metadata_path = metadata.save(output_directory)

    print(f"Run metadata saved: {metadata_path}")
    print(f"Model recorded: {args.model_path}")


# ============================================================
# Run the program
# ============================================================
if __name__ == "__main__":
    main()
