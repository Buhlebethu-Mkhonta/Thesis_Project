"""Tests for serializing experimental run metadata."""

import json

from experimental_pipeline.run_metadata import RunMetadata


def test_run_metadata_can_be_saved(tmp_path):
    """Run metadata is saved as JSON with its identifying settings intact."""

    # Create a small temporary model file so metadata can hash real bytes
    # without loading a trained detector.
    model = tmp_path / "selected.pt"
    model.write_bytes(b"selected model bytes")

    from simulations.flight.detector_config import DetectorConfig

    detector = DetectorConfig()

    metadata = RunMetadata.create(
        run_id="run_0001",
        scenario_id="nominal_low_clear",
        seed=1001,
        world="exp_test",
        visual_condition="nominal",
        obstacle_density="low",
        target_landing_status="clear",
        model_path=str(model),
        confidence_threshold=0.25,
        image_size=640,
        device="cpu",

        warmup_count=detector.warmup_count,
        warmup_stability_window=detector.warmup_stability_window,
        warmup_max_range_fraction=detector.warmup_max_range_fraction,
        warmup_image=detector.warmup_image,

        initial_altitude_m=20.0,
        evaluation_min_altitude_m=5.0,
        landing_zone_radius_m=3.0,
        observation_area_width_m=20.0,
        observation_area_height_m=20.0,
        camera_config_path="configs/camera_config.yaml",
    )

    path = metadata.save(tmp_path)

    assert path.exists()
    assert path.name == "run_metadata.json"

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        saved_data = json.load(file)

    assert saved_data["run_id"] == "run_0001"
    assert saved_data["seed"] == 1001
    assert saved_data["visual_condition"] == "nominal"
    assert saved_data["obstacle_density"] == "low"
    assert saved_data["target_landing_status"] == "clear"


def _create(model_path):
    """Create standard run metadata for tests."""

    from simulations.flight.config import FlightConfig
    from simulations.flight.detector_config import DetectorConfig

    detector = DetectorConfig()
    flight = FlightConfig()

    return RunMetadata.create(
        run_id="test_run",
        scenario_id="nominal_low_clear",
        seed=1001,
        world="nominal_low_clear_seed_1001",
        visual_condition="nominal",
        obstacle_density="low",
        target_landing_status="clear",
        model_path=model_path,

        confidence_threshold=detector.confidence_threshold,
        image_size=detector.image_size,
        device=detector.device,

        warmup_count=detector.warmup_count,
        warmup_stability_window=detector.warmup_stability_window,
        warmup_max_range_fraction=detector.warmup_max_range_fraction,
        warmup_image=detector.warmup_image,

        initial_altitude_m=flight.target_altitude,
        evaluation_min_altitude_m=flight.evaluation_min_altitude,

        landing_zone_radius_m=3.0,
        observation_area_width_m=20.0,
        observation_area_height_m=20.0,

        camera_config_path="configs/camera_config.yaml",
    )


def test_hash_is_real_and_changes_with_contents(tmp_path):
    """SHA256 helper produces the expected fingerprint."""

    import hashlib

    from experimental_pipeline.run_metadata import sha256_file

    path = tmp_path / "bytes"

    path.write_bytes(
        b"abc"
    )

    assert sha256_file(path) == (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )

    # Include more than one streaming chunk.
    content = (
        b"changed\x00"
        * 200_000
    )

    path.write_bytes(
        content
    )

    assert (
        sha256_file(path)
        == hashlib.sha256(content).hexdigest()
    )


def test_metadata_hashes_exact_selected_files_and_records_runtime(
    tmp_path,
):
    """
    Compare saved checksums with the actual selected files and check that
    PX4 confirmation starts empty until a runtime readback is recorded.
    """

    import hashlib
    import re
    import subprocess

    from experimental_pipeline.run_metadata import (
        CONFIG_HASH_PATHS,
        REPOSITORY_ROOT,
    )

    from simulations.flight.detector_config import DetectorConfig

    model = tmp_path / "chosen.pt"

    model.write_bytes(
        b"selected weights"
    )

    data = json.loads(
        _create(
            str(model)
        ).save(
            tmp_path
        ).read_text()
    )

    assert data["model_sha256"] == hashlib.sha256(
        model.read_bytes()
    ).hexdigest()

    for field, path in CONFIG_HASH_PATHS.items():

        assert data[field] == hashlib.sha256(
            (
                REPOSITORY_ROOT
                / path
            ).read_bytes()
        ).hexdigest()

    for field in (
        "model_sha256",
        *CONFIG_HASH_PATHS,
    ):

        assert re.fullmatch(
            "[0-9a-f]{64}",
            data[field],
        )

    assert data["git_commit"] == subprocess.check_output(
        [
            "git",
            "-C",
            str(REPOSITORY_ROOT),
            "rev-parse",
            "HEAD",
        ],
        text=True,
    ).strip()

    assert type(
        data["git_dirty"]
    ) is bool

    detector = DetectorConfig()

    for field in (
        "confidence_threshold",
        "image_size",
        "device",
        "inference_backend",
    ):

        assert data[field] == getattr(
            detector,
            field,
        )

    assert (
        data["target_altitude_m"]
        == 20.0
    )

    assert (
        data[
            "confirmed_px4_takeoff_altitude_m"
        ]
        is None
    )

    model.write_bytes(
        b"different selected weights"
    )

    assert (
        _create(
            str(model)
        ).model_sha256
        != data["model_sha256"]
    )


def test_missing_selected_model_fails(tmp_path):
    """
    An absent model must fail during preparation instead of producing
    metadata that claims to identify weights that were never available.
    """

    import pytest

    with pytest.raises(
        FileNotFoundError,
        match="Selected YOLO model does not exist",
    ):

        _create(
            str(
                tmp_path
                / "missing.pt"
            )
        )


def test_git_traceability_includes_untracked_files(
    monkeypatch,
    capsys,
):
    """Git state includes both modified and untracked files."""

    from types import SimpleNamespace

    from experimental_pipeline import run_metadata

    for status in (
        "",
        " M tracked.py\n",
        "?? untracked.py\n",
    ):

        calls = []

        def run(command, **kwargs):
            calls.append(
                command
            )

            return SimpleNamespace(
                stdout=(
                    "a" * 40
                    if "rev-parse" in command
                    else status
                )
            )

        monkeypatch.setattr(
            run_metadata.subprocess,
            "run",
            run,
        )

        assert run_metadata.git_state() == (
            "a" * 40,
            bool(status),
        )

        assert calls[-1][-3:] == [
            "status",
            "--porcelain",
            "--untracked-files=all",
        ]

        assert (
            "WARNING"
            in capsys.readouterr().out
        ) == bool(status)


def test_unknown_git_state_fails(monkeypatch):
    """Unknown Git state must produce an error."""

    import pytest

    from experimental_pipeline import run_metadata

    def fail(*args, **kwargs):
        raise FileNotFoundError(
            "git missing"
        )

    monkeypatch.setattr(
        run_metadata.subprocess,
        "run",
        fail,
    )

    with pytest.raises(
        RuntimeError,
        match="Cannot determine Git state",
    ):

        run_metadata.git_state()


def test_runtime_altitude_confirmation_preserves_metadata_and_rejects_mismatch(
    tmp_path,
):
    """
    Save a baseline record, reject invalid readbacks without changing it,
    then verify that a valid readback changes only confirmation fields.
    """

    import pytest

    from experimental_pipeline.run_metadata import (
        record_confirmed_takeoff_altitude,
    )

    model = tmp_path / "model.pt"

    model.write_bytes(
        b"weights"
    )

    path = _create(
        str(model)
    ).save(
        tmp_path
    )

    before = json.loads(
        path.read_text()
    )

    for invalid in (
        3.0,
        float("nan"),
        float("inf"),
    ):

        with pytest.raises(
            ValueError,
            match="does not match",
        ):

            record_confirmed_takeoff_altitude(
                tmp_path,
                invalid,
            )

        assert json.loads(
            path.read_text()
        ) == before

    record_confirmed_takeoff_altitude(
        tmp_path,
        20.0,
    )

    after = json.loads(
        path.read_text()
    )

    assert after.pop(
        "confirmed_px4_takeoff_altitude_m"
    ) == 20.0

    assert after.pop(
        "px4_takeoff_altitude_confirmed_utc"
    )

    before.pop(
        "confirmed_px4_takeoff_altitude_m"
    )

    before.pop(
        "px4_takeoff_altitude_confirmed_utc"
    )

    assert after == before

    assert not list(
        tmp_path.glob(
            ".run_metadata-*.tmp"
        )
    )


def test_prepare_run_records_active_settings(
    tmp_path,
    monkeypatch,
):
    """prepare_run records the active experiment settings."""

    import sys

    from experimental_pipeline.prepare_run import main

    from simulations.flight.config import FlightConfig
    from simulations.flight.detector_config import DetectorConfig

    model = (
        tmp_path
        / "selected.pt"
    )

    model.write_bytes(
        b"prepare selected weights"
    )

    run = (
        tmp_path
        / "prepared"
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "prepare_run",

            "--run-id",
            "prepared",

            "--world",
            "nominal_low_clear_seed_1001",

            "--scenario-id",
            "nominal_low_clear",

            "--seed",
            "1001",

            "--visual-condition",
            "nominal",

            "--obstacle-density",
            "low",

            "--landing-status",
            "clear",

            "--model-path",
            str(model),

            "--run-directory",
            str(run),
        ],
    )

    main()

    data = json.loads(
        (
            run
            / "run_metadata.json"
        ).read_text()
    )

    flight = FlightConfig()
    detector = DetectorConfig()

    assert (
        data["target_altitude_m"]
        == flight.target_altitude
    )

    assert (
        data["evaluation_min_altitude_m"]
        == flight.evaluation_min_altitude
    )

    assert (
        data["landing_zone_radius_m"]
        == 3.0
    )

    assert (
        data["observation_area_width_m"]
        == data["observation_area_height_m"]
        == 20.0
    )

    assert (
        data["model_path"]
        == str(model)
    )

    # Confirm prepare_run also records the active warm-up protocol.
    assert (
        data["warmup_count"]
        == detector.warmup_count
    )

    assert (
        data["warmup_stability_window"]
        == detector.warmup_stability_window
    )

    assert (
        data["warmup_max_range_fraction"]
        == detector.warmup_max_range_fraction
    )

    assert (
        data["warmup_image"]
        == detector.warmup_image
    )