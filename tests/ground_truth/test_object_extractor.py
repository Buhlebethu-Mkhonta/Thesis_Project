"""Tests for mapping simulated model names to configured semantic classes."""

import pytest

from ground_truth.object_extractor import ObjectExtractor


@pytest.mark.parametrize("model_name, expected_type, expected_class", [("tree_001", "tree", "vegetation"), ("person_001", "person", "human"), ("van_001", "van", "vehicle"), ("rock_001", "rock", "terrain"), ("utility_pole_001", "utility_pole", "infrastructure",), ])
def test_extract_object_recognizes_primary_instance_names(model_name, expected_type, expected_class):
    """Known instance names map to their configured type and class."""
    obstacle = ObjectExtractor().extract_object(model_name)

    assert obstacle is not None
    assert obstacle.object_type == expected_type
    assert obstacle.semantic_class == expected_class


def test_extract_objects_recognizes_configured_obstacles():
    """Bulk extraction keeps recognized obstacles and ignores unknown models."""
    extractor = ObjectExtractor()
    models = [
        {"name": "tree_001", "position": [-6.96, 7.33, 0.0]},
        {"name": "human_001", "position": [-10.79, -2.14, 0.0]},
        {"name": "vehicle_001", "position": [-6.16, -7.55, 0.04]},
        {"name": "unknown_object_001", "position": [0.0, 0.0, 0.0]},
    ]

    objects = extractor.extract_objects(models)

    assert [obj.model_name for obj in objects] == [
        "tree_001",
        "human_001",
        "vehicle_001",
    ]
    assert all(obj.class_id is not None for obj in objects)
