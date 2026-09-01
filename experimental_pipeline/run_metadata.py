"""Create and save information about an experiment run.

This information includes the experiment settings, the Git commit, and the time
when the run was created. It helps identify how each experiment was run.
"""

from dataclasses import asdict, dataclass

from pathlib import Path
from datetime import datetime, timezone
import json
import subprocess

@dataclass
class RunMetadata:
    """Store the settings and identifying information for one run.

    All values can be saved in a JSON file. Names ending in ``_m`` are measured
    in metres.
    """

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
    ) -> "RunMetadata":
        """Create metadata for a new experiment run.

        Args:
            run_id: The unique name or ID for this run.
            scenario_id: The ID of the scenario being tested.
            seed: Random seed used to repeat the same test.
            world: Name or path of the simulation world.
            visual_condition: The lighting, weather, or visibility.
            obstacle_density: How crowded the area is with obstacles.
            target_landing_status: The expected state of the landing zone.
            model_path: Location of the detection model.
            confidence_threshold: Lowest model confidence to accept.
            image_size: Size of the model input image in pixels.
            device: Hardware used by the model, such as ``cpu``.
            initial_altitude_m: Starting height of the vehicle.
            evaluation_min_altitude_m: Lowest height used for evaluation.
            landing_zone_radius_m: Radius of the landing zone.
            observation_area_width_m: Width of the observed area.
            observation_area_height_m: Height of the observed area.
            camera_config_path: Location of the camera settings file.

        Returns:
            A new ``RunMetadata`` object containing all settings. The Git commit
            is set to ``"unknown"`` if it cannot be found.
        """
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

    def save(self, output_directory) -> Path:
        """Save the run information in ``run_metadata.json``.

        Missing folders are created automatically. An existing file with the same
        name is replaced.

        Args:
            output_directory: Folder where the JSON file will be saved.

        Returns:
            The path to the saved JSON file.

        Raises:
            OSError: If the folder or file cannot be created.
        """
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
    def _get_git_commit() -> str:
        """Get the ID of the current Git commit.

        Returns:
            The Git commit ID, or ``"unknown"`` if Git cannot find it.
        """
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
