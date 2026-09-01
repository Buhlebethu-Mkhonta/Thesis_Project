from dataclasses import dataclass, asdict

from pathlib import Path
from datetime import datetime, timezone
import json
import subprocess

@dataclass
class RunMetadata:
    run_id: str
    scenario_id: str
    seed: int

    world: str
    visual_condition: str
    obstacle_density: str
    target_landing_status: str

    model_path: str
    confidence_threshold: float
    image_size: int
    device: str

    initial_altitude_m: float
    evaluation_min_altitude_m: float

    landing_zone_radius_m: float
    observation_area_width_m: float
    observation_area_height_m: float

    camera_config_path: str

    git_commit: str
    created_utc: str

    @classmethod
    def create(
        cls,
        run_id,
        scenario_id,
        seed,
        world,
        visual_condition,
        obstacle_density,
        target_landing_status,
        model_path,
        confidence_threshold,
        image_size,
        device,
        initial_altitude_m,
        evaluation_min_altitude_m,
        landing_zone_radius_m,
        observation_area_width_m,
        observation_area_height_m,
        camera_config_path,
    ):
        return cls(
            run_id=run_id,
            scenario_id=scenario_id,
            seed=seed,
            world=world,
            visual_condition=visual_condition,
            obstacle_density=obstacle_density,
            target_landing_status=target_landing_status,
            model_path=model_path,
            confidence_threshold=confidence_threshold,
            image_size=image_size,
            device=device,
            initial_altitude_m=initial_altitude_m,
            evaluation_min_altitude_m=evaluation_min_altitude_m,
            landing_zone_radius_m=landing_zone_radius_m,
            observation_area_width_m=observation_area_width_m,
            observation_area_height_m=observation_area_height_m,
            camera_config_path=camera_config_path,
            git_commit=cls._get_git_commit(),
            created_utc=datetime.now(timezone.utc).isoformat(),
        )

    def save(self,output_directory):
        output_directory = Path(output_directory)
        output_directory.mkdir(parents=True, exist_ok=True)

        metadata_path = output_directory / "run_metadata.json"

        with metadata_path.open("w", encoding="utf-8") as file:
            json.dump( 
                asdict(self),
                file,
                indent=2,
            )
        return metadata_path

    @staticmethod
    def _get_git_commit():
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip()
        
        except (subprocess.SubprocessError, FileNotFoundError):
            return "unknown"




