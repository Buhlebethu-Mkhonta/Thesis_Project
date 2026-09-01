from ground_truth.object_extractor import ObjectExtractor


def test_extract_objects_recognizes_configured_obstacles():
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
