"""Tests for creation of the experiment run directory structure."""

from experimental_pipeline.run_directory import RunDirectory


def test_run_directory_structure_is_created(tmp_path):
    """Creating a run makes every required artifact subdirectory."""
    run = RunDirectory(base_directory=tmp_path, run_id="run_0001")

    run.create()

    assert run.run_directory.exists()
    assert run.frames_directory.exists()
    assert run.ground_truth_directory.exists()
    assert run.predictions_directory.exists()
    assert run.telemetry_directory.exists()
    assert run.timing_directory.exists()
