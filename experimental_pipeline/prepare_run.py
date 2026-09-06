"""Prepare one experiemental run and save ist metedata"""

import argparse
from pathlib import Path

from experimental_pipeline.run_metadata import RunMetadata

def main():
    """ Creates metadata for one experimental run and saves it to a file in JSON format. """

    parser = argparse.ArgumentParser(description="Prepare metadata for one thesis run")

    parser.add_argument("--run-id", required=True)
    parser.add_argument("--world", required=True)
    parser.add_argument("--scenario-id", required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--visual-condition", required=True)
    parser.add_argument("--obstacle-density",required=True)
    parser.add_argument("--landing-status",required=True)
    parser.add_argument("--run-directory", required=True)

    args = parser.parse_args()

    metadata = RunMetadata.create(
        run_id=args.run_id,
        scenario_id=args.scenario_id,
        seed=args.seed,

        world=args.world,
        visual_condition=args.visual_condition,
        obstacle_density=args.obstacle_density,
        target_landing_status=args.landing_status,

        model_path="models/yolo/yolo26n.pt",
        confidence_threshold=0.25,
        image_size=640,
        device="cpu",

        initial_altitude_m=20.0,
        evaluation_min_altitude_m=5.0,

        landing_zone_radius_m=3.0,
        observation_area_width_m=20.0,
        observation_area_height_m=20.0,

        camera_config_path="configs/camera_config.yaml",
    )

    output_directory = Path(
        args.run_directory
    )

    metadata_path = metadata.save(output_directory)

    print(f"Run metadata saved:{metadata_path}")


if __name__ == "__main__":
    main()
    