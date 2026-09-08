"""Record active run settings and content/Git identities for reproducibility."""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

from simulations.flight.detector_config import DetectorConfig


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CONFIG_HASH_PATHS = {
    "taxonomy_sha256": "configs/obstacle_classes.yaml",
    "asset_config_sha256": "configs/obstacle_assets.yaml",
    "camera_config_sha256": "configs/camera_config.yaml",
    "experiment_config_sha256": "configs/experiment_config.yaml",
}


def sha256_file(path):
    """Hash the exact file bytes, streaming large model files in chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_state(repository_root=REPOSITORY_ROOT):
    """Require a known HEAD and include tracked and untracked changes."""
    def git(*args):
        try:
            return subprocess.run(
                ["git", "-C", str(repository_root), *args],
                capture_output=True, text=True, check=True,
            ).stdout.strip()
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError("Cannot determine Git state for run metadata") from exc

    commit = git("rev-parse", "HEAD")
    dirty = bool(git("status", "--porcelain", "--untracked-files=all"))
    if dirty:
        print("WARNING: Git working tree is dirty (including untracked files). "
              "Recording git_dirty=true; final experiments should use a clean tree.")
    return commit, dirty


@dataclass
class RunMetadata:
    """Settings used by a run, with confirmation populated only at runtime."""

    run_id: str
    scenario_id: str
    seed: int
    world: str
    visual_condition: str
    obstacle_density: str
    target_landing_status: str
    landing_status: str
    model_path: str
    model_sha256: str
    confidence_threshold: float
    image_size: int
    device: str
    inference_backend: str
    initial_altitude_m: float
    target_altitude_m: float
    evaluation_min_altitude_m: float
    landing_zone_radius_m: float
    observation_area_width_m: float
    observation_area_height_m: float
    camera_config_path: str
    taxonomy_sha256: str
    asset_config_sha256: str
    camera_config_sha256: str
    experiment_config_sha256: str
    git_commit: str
    git_dirty: bool
    created_utc: str
    confirmed_px4_takeoff_altitude_m: float | None = None
    px4_takeoff_altitude_confirmed_utc: str | None = None

    @classmethod
    def create(
        cls, run_id, scenario_id, seed, world, visual_condition,
        obstacle_density, target_landing_status, model_path,
        confidence_threshold, image_size, device, initial_altitude_m,
        evaluation_min_altitude_m, landing_zone_radius_m,
        observation_area_width_m, observation_area_height_m,
        camera_config_path, *, repository_root=REPOSITORY_ROOT,
    ):
        """Resolve relative files against the project, failing on missing inputs."""
        root = Path(repository_root)
        selected_model = root / model_path
        if not selected_model.is_file():
            raise FileNotFoundError(f"Selected YOLO model does not exist: {selected_model}")
        model_hash = sha256_file(selected_model)
        hashes = {
            field: sha256_file(root / path)
            for field, path in CONFIG_HASH_PATHS.items()
        }
        # Hash the camera file actually selected by this caller.
        hashes["camera_config_sha256"] = sha256_file(root / camera_config_path)
        commit, dirty = git_state(root)
        return cls(
            run_id=run_id, scenario_id=scenario_id, seed=seed, world=world,
            visual_condition=visual_condition, obstacle_density=obstacle_density,
            target_landing_status=target_landing_status,
            landing_status=target_landing_status,
            model_path=str(model_path), model_sha256=model_hash,
            confidence_threshold=confidence_threshold, image_size=image_size,
            device=device, inference_backend=DetectorConfig().inference_backend,
            initial_altitude_m=float(initial_altitude_m),
            target_altitude_m=float(initial_altitude_m),
            evaluation_min_altitude_m=evaluation_min_altitude_m,
            landing_zone_radius_m=landing_zone_radius_m,
            observation_area_width_m=observation_area_width_m,
            observation_area_height_m=observation_area_height_m,
            camera_config_path=str(camera_config_path),
            git_commit=commit, git_dirty=dirty,
            created_utc=datetime.now(timezone.utc).isoformat(), **hashes,
        )

    def save(self, output_directory):
        output_directory = Path(output_directory)
        output_directory.mkdir(parents=True, exist_ok=True)
        path = output_directory / "run_metadata.json"
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        return path


def record_confirmed_takeoff_altitude(run_directory, confirmed_altitude):
    """Atomically append an actual PX4 readback before permitting arming."""
    path = Path(run_directory) / "run_metadata.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    intended = data["target_altitude_m"]
    if not math.isfinite(confirmed_altitude) or not math.isclose(
        confirmed_altitude, intended, rel_tol=0, abs_tol=1e-3
    ):
        raise ValueError(
            f"PX4 MIS_TAKEOFF_ALT {confirmed_altitude} does not match metadata target {intended}"
        )
    data["confirmed_px4_takeoff_altitude_m"] = float(confirmed_altitude)
    data["px4_takeoff_altitude_confirmed_utc"] = datetime.now(timezone.utc).isoformat()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=".run_metadata-", suffix=".tmp", delete=False,
        ) as file:
            temporary = Path(file.name)
            json.dump(data, file, indent=2, allow_nan=False)
            file.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
