"""Tests for mapping simulated model names to configured semantic classes."""

# ============================================================
# Imports
# ============================================================
import pytest

from ground_truth.object_extractor import ObjectExtractor


# ============================================================
# Test: Known instance names map to their configured type and class
# ============================================================
@pytest.mark.parametrize(
    "model_name, expected_type, expected_class, expected_id",
    [
        ("person_001", "person", "person", 0),
        ("human_001", "human", "person", 0),
        ("car_001", "car", "vehicle", 1),
        ("van_001", "van", "vehicle", 1),
        ("truck_001", "truck", "vehicle", 1),
        ("vehicle_001", "vehicle", "vehicle", 1),
    ],
)
def test_extract_object_recognizes_primary_instance_names(model_name, expected_type, expected_class, expected_id):
    """Known instance names map to their configured type and class."""
    # Use numbered model instances to exercise name matching and verify
    # that their classes agree with the configured detector taxonomy.
    obstacle = ObjectExtractor().extract_object(model_name)

    assert obstacle is not None
    assert obstacle.object_type == expected_type
    assert obstacle.semantic_class == expected_class
    assert obstacle.class_id == expected_id


# ============================================================
# Test: The canonical taxonomy fixes both detector IDs and all supported aliases
# ============================================================
def test_default_taxonomy_contains_only_final_experiment_classes():
    """The canonical taxonomy fixes both detector IDs and all supported aliases."""
    # Compare the canonical class IDs and aliases directly so detector
    # labels and simulator-derived labels share one class convention.
    extractor = ObjectExtractor()

    assert extractor.classes == {"person": 0, "vehicle": 1}
    assert extractor.object_types == {
        "person": "person",
        "human": "person",
        "car": "vehicle",
        "van": "vehicle",
        "truck": "vehicle",
        "vehicle": "vehicle",
    }


# ============================================================
# Test: Former generic-taxonomy objects are outside the final detector evaluation
# ============================================================
@pytest.mark.parametrize("model_name", ["tree_001", "bush_001", "house_001", "rock_001", "utility_pole_001"])
def test_extract_object_ignores_excluded_classes(model_name):
    """Former generic-taxonomy objects are outside the final detector evaluation."""
    # Former object types should produce no classified obstacle rather
    # than being assigned an unrelated supported class.
    assert ObjectExtractor().extract_object(model_name) is None


# ============================================================
# Test: Bulk extraction keeps recognized obstacles and ignores unknown models
# ============================================================
def test_extract_objects_recognizes_configured_obstacles():
    """Bulk extraction keeps recognized obstacles and ignores unknown models."""
    # Mix supported and unknown model names to check that bulk extraction
    # keeps recognized instances and skips the rest.
    extractor = ObjectExtractor()
    models = [
        {"name": "tree_001", "position": [-6.96, 7.33, 0.0]},
        {"name": "human_001", "position": [-10.79, -2.14, 0.0]},
        {"name": "vehicle_001", "position": [-6.16, -7.55, 0.04]},
        {"name": "unknown_object_001", "position": [0.0, 0.0, 0.0]},
    ]

    objects = extractor.extract_objects(models)

    assert [obj.model_name for obj in objects] == ["human_001", "vehicle_001"]
    assert [obj.class_id for obj in objects] == [0, 1]
