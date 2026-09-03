"""Tests for serializing experimental run metadata."""

import json

from experimental_pipeline.run_metadata import RunMetadata


def test_run_metadata_can_be_saved(tmp_path):
    """Run metadata is saved as JSON with its identifying settings intact."""
    metadata = RunMetadata.create(run_id="run_0001", 
                                  scenario_id="nominal_low_clear", 
                                  seed=1001, world="exp_test", 
                                  visual_condition="nominal", 
                                  obstacle_density="low", 
                                  target_landing_status="clear", 
                                  model_path="models/yolo/yolo26n.pt", 
                                  confidence_threshold=0.25, 
                                  image_size=640, 
                                  device="cpu", 
                                  initial_altitude_m=20.0, 
                                  evaluation_min_altitude_m=5.0, 
                                  landing_zone_radius_m=3.0, 
                                  observation_area_width_m=20.0, 
                                  observation_area_height_m=20.0, 
                                  camera_config_path="configs/camera_config.yaml")

    path = metadata.save(tmp_path)

    assert path.exists()
    assert path.name == "run_metadata.json"

    with path.open("r", encoding="utf-8") as file:
        saved_data = json.load(file)

    assert saved_data["run_id"] == "run_0001"
    assert saved_data["seed"] == 1001
    assert saved_data["visual_condition"] == "nominal"
    assert saved_data["obstacle_density"] == "low"
    assert saved_data["target_landing_status"] == "clear"
