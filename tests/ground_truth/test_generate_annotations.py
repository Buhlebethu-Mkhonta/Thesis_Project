"""Integration tests for generating and saving YOLO ground-truth labels."""

from ground_truth.generate_annotations import GroundTruthGenerator


def test_generate_and_save_annotations(tmp_path):
    """Visible simulated objects produce normalized labels saved to disk."""
    generator = GroundTruthGenerator()
    generator.update_camera_pose([-0.032033, -0.002058, 19.965100], [-0.0014079822, -0.0025484024, 0.1162504017, 0.9932156701])
    objects = [
        {
            "name": "tree_001",
            "position": [-6.96, 7.33, 2.0],
            "dimensions": [1.5, 1.5, 4.0],
        },
        {
            "name": "human_001",
            "position": [-10.79, -2.14, 0.9],
            "dimensions": [0.6, 0.6, 1.8],
        },
        {
            "name": "vehicle_001",
            "position": [-6.16, -7.55, 0.04],
            "dimensions": [2.0, 4.5, 1.8],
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
