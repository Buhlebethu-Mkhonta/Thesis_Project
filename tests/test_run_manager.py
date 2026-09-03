"""Integration tests for preparing a complete experimental run."""

from experimental_pipeline.run_manager import RunManager
from experimental_pipeline.run_metadata import RunMetadata


def test_run_manager_prepares_complete_run(tmp_path):
    """Preparing a run creates its folders and saves its metadata file."""
    metadata = RunMetadata.create(run_id="run_0001", 
                                  scenario_id="nominal_low_clear", 
                                  seed=1001, world="exp_test", 
                                  visual_condition="nominal", 
                                  obstacle_density="low", 
                                  target_landing_status="clear", 
                                  model_path="models/yolo/yolo26n.pt", 
                                  confidence_threshold=0.25, 
                                  image_size=640, device="cpu", 
                                  initial_altitude_m=20.0, 
                                  evaluation_min_altitude_m=5.0, 
                                  landing_zone_radius_m=3.0, 
                                  observation_area_width_m=20.0, 
                                  observation_area_height_m=20.0, 
                                  camera_config_path="configs/camera_config.yaml")

    manager = RunManager(base_directory=tmp_path, metadata=metadata)

    metadata_path = manager.prepare()

    run_directory = manager.run_directory

    assert run_directory.run_directory.exists()
    assert run_directory.frames_directory.exists()
    assert run_directory.ground_truth_directory.exists()
    assert run_directory.predictions_directory.exists()
    assert run_directory.telemetry_directory.exists()
    assert run_directory.timing_directory.exists()

    assert metadata_path.exists()
    assert metadata_path.name == "run_metadata.json"
