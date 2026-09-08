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
    """Create a SHA256 fingerprint for the exact contents of a file."""

    digest = hashlib.sha256()

    with Path(path).open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def git_state(repository_root=REPOSITORY_ROOT):
    """Record the exact Git commit and whether local files have changed."""

    def git(*args):
        try:
            return subprocess.run(
                [
                    "git",
                    "-C",
                    str(repository_root),
                    *args,
                ],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()

        except (
            OSError,
            subprocess.SubprocessError,
        ) as exc:
            raise RuntimeError(
                "Cannot determine Git state for run metadata"
            ) from exc

    commit = git(
        "rev-parse",
        "HEAD",
    )

    dirty = bool(
        git(
            "status",
            "--porcelain",
            "--untracked-files=all",
        )
    )

    if dirty:
        print(
            "WARNING: Git working tree is dirty "
            "(including untracked files). "
            "Recording git_dirty=true; "
            "final experiments should use a clean tree."
        )

    return commit, dirty


@dataclass
class RunMetadata:
    """Settings used by one experimental run."""

    # -----------------------------------------------------
    # Run identity
    # -----------------------------------------------------

    run_id: str
    scenario_id: str
    seed: int
    world: str

    # -----------------------------------------------------
    # Experimental condition
    # -----------------------------------------------------

    visual_condition: str
    obstacle_density: str
    target_landing_status: str
    landing_status: str

    # -----------------------------------------------------
    # YOLO model configuration
    # -----------------------------------------------------

    model_path: str
    model_sha256: str

    confidence_threshold: float
    image_size: int
    device: str
    inference_backend: str

    # -----------------------------------------------------
    # YOLO warm-up protocol
    # -----------------------------------------------------

    warmup_count: int
    warmup_stability_window: int
    warmup_max_range_fraction: float
    warmup_image: str
    warmup_input_sha256: str

    # -----------------------------------------------------
    # Flight configuration
    # -----------------------------------------------------

    initial_altitude_m: float
    target_altitude_m: float
    evaluation_min_altitude_m: float

    # -----------------------------------------------------
    # Experiment geometry
    # -----------------------------------------------------

    landing_zone_radius_m: float
    observation_area_width_m: float
    observation_area_height_m: float

    # -----------------------------------------------------
    # Configuration identity
    # -----------------------------------------------------

    camera_config_path: str

    taxonomy_sha256: str
    asset_config_sha256: str
    camera_config_sha256: str
    experiment_config_sha256: str

    # -----------------------------------------------------
    # Git / reproducibility information
    # -----------------------------------------------------

    git_commit: str
    git_dirty: bool
    created_utc: str

    # -----------------------------------------------------
    # Runtime warm-up results
    #
    # These begin empty because prepare_run creates the
    # metadata before the detector performs its warm-up.
    # -----------------------------------------------------

    warmup_latencies_ms: list[float] | None = None
    warmup_stability_fraction: float | None = None
    warmup_passed: bool | None = None

    # -----------------------------------------------------
    # Runtime PX4 confirmation
    # -----------------------------------------------------

    confirmed_px4_takeoff_altitude_m: float | None = None
    px4_takeoff_altitude_confirmed_utc: str | None = None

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
        warmup_count,
        warmup_stability_window,
        warmup_max_range_fraction,
        warmup_image,
        initial_altitude_m,
        evaluation_min_altitude_m,
        landing_zone_radius_m,
        observation_area_width_m,
        observation_area_height_m,
        camera_config_path,
        *,
        repository_root=REPOSITORY_ROOT,
    ):
        """Create metadata for one planned experimental run."""

        root = Path(repository_root)

        # -------------------------------------------------
        # Verify and fingerprint selected YOLO model
        # -------------------------------------------------

        selected_model = (
            root
            / model_path
        )

        if not selected_model.is_file():
            raise FileNotFoundError(
                "Selected YOLO model does not exist: "
                f"{selected_model}"
            )

        model_hash = sha256_file(
            selected_model
        )

        # -------------------------------------------------
        # Fingerprint configuration files
        # -------------------------------------------------

        hashes = {
            field: sha256_file(
                root / path
            )
            for field, path in CONFIG_HASH_PATHS.items()
        }

        # Hash the camera configuration actually selected
        # by this run.

        hashes["camera_config_sha256"] = sha256_file(
            root / camera_config_path
        )

        # -------------------------------------------------
        # Verify and fingerprint warm-up image
        # -------------------------------------------------

        warmup_image_path = (
            root
            / warmup_image
        )

        if not warmup_image_path.is_file():
            raise FileNotFoundError(
                "YOLO warm-up image does not exist: "
                f"{warmup_image_path}"
            )

        warmup_image_hash = sha256_file(
            warmup_image_path
        )

        # -------------------------------------------------
        # Record Git state
        # -------------------------------------------------

        commit, dirty = git_state(
            root
        )

        # -------------------------------------------------
        # Create metadata object
        # -------------------------------------------------

        return cls(
            run_id=run_id,
            scenario_id=scenario_id,
            seed=seed,
            world=world,

            visual_condition=visual_condition,
            obstacle_density=obstacle_density,

            target_landing_status=target_landing_status,
            landing_status=target_landing_status,

            model_path=str(model_path),
            model_sha256=model_hash,

            confidence_threshold=confidence_threshold,
            image_size=image_size,
            device=device,

            inference_backend=(
                DetectorConfig().inference_backend
            ),

            warmup_count=warmup_count,

            warmup_stability_window=(
                warmup_stability_window
            ),

            warmup_max_range_fraction=(
                warmup_max_range_fraction
            ),

            warmup_image=str(
                warmup_image
            ),

            warmup_input_sha256=(
                warmup_image_hash
            ),

            initial_altitude_m=float(
                initial_altitude_m
            ),

            target_altitude_m=float(
                initial_altitude_m
            ),

            evaluation_min_altitude_m=float(
                evaluation_min_altitude_m
            ),

            landing_zone_radius_m=float(
                landing_zone_radius_m
            ),

            observation_area_width_m=float(
                observation_area_width_m
            ),

            observation_area_height_m=float(
                observation_area_height_m
            ),

            camera_config_path=str(
                camera_config_path
            ),

            git_commit=commit,
            git_dirty=dirty,

            created_utc=(
                datetime.now(
                    timezone.utc
                ).isoformat()
            ),

            **hashes,
        )

    def save(self, output_directory):
        """Save run metadata as JSON."""

        output_directory = Path(
            output_directory
        )

        output_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        path = (
            output_directory
            / "run_metadata.json"
        )

        path.write_text(
            json.dumps(
                asdict(self),
                indent=2,
                allow_nan=False,
            )
            + "\n",
            encoding="utf-8",
        )

        return path


def record_confirmed_takeoff_altitude(
    run_directory,
    confirmed_altitude,
):
    """Record the PX4 takeoff altitude actually confirmed at runtime."""

    path = (
        Path(run_directory)
        / "run_metadata.json"
    )

    data = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    intended = data[
        "target_altitude_m"
    ]

    if (
        not math.isfinite(
            confirmed_altitude
        )
        or not math.isclose(
            confirmed_altitude,
            intended,
            rel_tol=0,
            abs_tol=1e-3,
        )
    ):
        raise ValueError(
            "PX4 MIS_TAKEOFF_ALT "
            f"{confirmed_altitude} "
            "does not match metadata target "
            f"{intended}"
        )

    data[
        "confirmed_px4_takeoff_altitude_m"
    ] = float(
        confirmed_altitude
    )

    data[
        "px4_takeoff_altitude_confirmed_utc"
    ] = (
        datetime.now(
            timezone.utc
        ).isoformat()
    )

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".run_metadata-",
            suffix=".tmp",
            delete=False,
        ) as file:
            temporary = Path(
                file.name
            )

            json.dump(
                data,
                file,
                indent=2,
                allow_nan=False,
            )

            file.write("\n")

        temporary.replace(
            path
        )

    finally:
        if temporary is not None:
            temporary.unlink(
                missing_ok=True
            )


def record_warmup_result(
    run_directory,
    latencies_ms,
    stability_fraction,
    passed,
):
    """Record the YOLO warm-up result for one experimental run."""

    path = (
        Path(run_directory)
        / "run_metadata.json"
    )

    data = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    expected_count = data[
        "warmup_count"
    ]

    if len(latencies_ms) != expected_count:
        raise ValueError(
            "Warm-up result count does not match "
            f"expected count of {expected_count}"
        )

    # Reject invalid timing values rather than writing
    # corrupted experimental metadata.

    converted_latencies = [
        float(value)
        for value in latencies_ms
    ]

    if not all(
        math.isfinite(value) and value >= 0
        for value in converted_latencies
    ):
        raise ValueError(
            "Warm-up latencies must be finite, "
            "non-negative values"
        )

    stability_fraction = float(
        stability_fraction
    )

    if (
        not math.isfinite(stability_fraction)
        or stability_fraction < 0
    ):
        raise ValueError(
            "Warm-up stability fraction must be "
            "a finite, non-negative value"
        )

    data[
        "warmup_latencies_ms"
    ] = converted_latencies

    data[
        "warmup_stability_fraction"
    ] = stability_fraction

    data[
        "warmup_passed"
    ] = bool(
        passed
    )

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".run_metadata-",
            suffix=".tmp",
            delete=False,
        ) as file:
            temporary = Path(
                file.name
            )

            json.dump(
                data,
                file,
                indent=2,
                allow_nan=False,
            )

            file.write("\n")

        temporary.replace(
            path
        )

    finally:
        if temporary is not None:
            temporary.unlink(
                missing_ok=True
            )