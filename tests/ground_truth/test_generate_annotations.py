"""Integration tests for convex-hull YOLO ground-truth labels."""

# ============================================================
# Imports
# ============================================================
import pytest

from ground_truth.generate_annotations import GroundTruthGenerator


# ============================================================
# Test: Visible simulated objects produce normalized labels saved to disk
# ============================================================
def test_generate_and_save_annotations(tmp_path):
    """Visible simulated objects produce normalized labels saved to disk."""
    # Place known assets below a camera at 20 metres, project them, then
    # check class IDs, normalized coordinates, and the saved label count.
    generator = GroundTruthGenerator()
    generator.update_camera_pose([0.0, 0.0, 20.0], [0.0, 0.0, 0.0, 1.0])
    objects = [
        {
            "name": "generated_obstacle_person_01_obstacle_001",
            "asset_id": "person_01",
            "position": [0.0, 0.0, 0.001],
            "orientation_rpy": [1.5708, 0.0, 0.0],
        },
        {
            "name": "generated_obstacle_van_01_obstacle_002",
            "asset_id": "van_01",
            "position": [4.0, 0.0, 0.002],
            "orientation_rpy": [1.5708, 0.0, 0.0],
        },
    ]

    annotations = generator.generate_annotations(objects)

    assert [annotation[0] for annotation in annotations] == [0, 1]
    assert all(0.0 <= value <= 1.0 for annotation in annotations for value in annotation[1:])

    output_path = tmp_path / "annotations" / "test.txt"
    generator.save_annotations(annotations, output_path)

    assert output_path.exists()
    assert len(output_path.read_text(encoding="utf-8").splitlines()) == len(annotations)


# ============================================================
# Test: Audit bounds cannot replace or alter the configured mesh convex hull
# ============================================================
def test_measured_bbox_metadata_does_not_change_convex_hull_annotation():
    """Audit bounds cannot replace or alter the configured mesh convex hull."""

    # Add deliberately oversized audit bounds after generating a baseline
    # label; unchanged output shows those bounds do not drive projection.
    generator = GroundTruthGenerator()
    generator.update_camera_pose([0.0, 0.0, 20.0], [0.0, 0.0, 0.0, 1.0])
    object_data = {
        "name": "generated_obstacle_person_01_obstacle_001",
        "asset_id": "person_01",
        "position": [0.0, 0.0, 0.001],
        "orientation_rpy": [1.5708, 0.0, 0.0],
    }

    expected = generator.generate_annotation(object_data)
    object_data.update(
        {
            "bbox_min_m": [-100.0, -100.0, -100.0],
            "bbox_max_m": [100.0, 100.0, 100.0],
            "dimensions": [200.0, 200.0, 200.0],
        }
    )

    assert generator.generate_annotation(object_data) == expected


# ============================================================
# Test: Unreadable mesh geometry reports context even when AABB data exists
# ============================================================
def test_missing_mesh_fails_without_aabb_fallback(tmp_path):
    """Unreadable mesh geometry reports context even when AABB data exists."""

    # Point a temporary catalogue at a missing mesh while providing audit
    # bounds, then require an error that identifies the object and mesh.
    missing_mesh = tmp_path / "missing_person.glb"
    config_path = tmp_path / "assets.yaml"
    config_path.write_text(
        """assets:
  person_01:
    object_type: person
    class: person
    mesh: PLACEHOLDER
    footprint_radius_m: 0.43
    z_m: 0.001
    roll: 1.5708
    pitch: 0.0
    yaw: 0.0
""".replace("PLACEHOLDER", str(missing_mesh)),
        encoding="utf-8",
    )

    generator = GroundTruthGenerator(asset_config_path=config_path)
    generator.update_camera_pose([0.0, 0.0, 20.0], [0.0, 0.0, 0.0, 1.0])
    object_data = {
        "name": "generated_obstacle_person_01_obstacle_001",
        "asset_id": "person_01",
        "position": [0.0, 0.0, 0.001],
        "bbox_min_m": [-0.3, 0.0, -0.3],
        "bbox_max_m": [0.3, 1.6, 0.3],
        "dimensions": [0.6, 1.6, 0.6],
    }

    with pytest.raises(RuntimeError) as error:
        generator.generate_annotation(object_data)

    message = str(error.value)
    assert object_data["name"] in message
    assert object_data["asset_id"] in message
    assert str(missing_mesh) in message
    assert isinstance(error.value.__cause__, FileNotFoundError)
