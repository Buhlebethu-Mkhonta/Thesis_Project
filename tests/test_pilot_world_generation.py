"""Tests for pilot world generation and detector taxonomy compatibility."""

import xml.etree.ElementTree as ET
from pathlib import Path

from experimental_pipeline.scenario import (
    Scenario,
    VisualCondition,
    ObstacleDensity,
    TargetLandingStatus,
)
from experimental_pipeline.world_generator import (
    GENERATED_MODEL_PREFIX,
    generate_world,
)
from ground_truth.object_extractor import ObjectExtractor


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

PILOT_ASSET_CONFIG = (
    REPOSITORY_ROOT
    / "configs"
    / "pilot_obstacle_assets.yaml"
)

PILOT_TAXONOMY_CONFIG = (
    REPOSITORY_ROOT
    / "configs"
    / "pilot_obstacle_classes.yaml"
)


def pilot_scenario():
    """Return the nominal low-density clear pilot scenario."""

    return Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )


def generated_models(world_path):
    """Return generated experimental obstacle models from an SDF file."""

    tree = ET.parse(world_path)

    world = tree.getroot().find("world")

    return [
        model
        for model in world.findall("model")
        if model.attrib["name"].startswith(GENERATED_MODEL_PREFIX)
    ]


def test_pilot_world_contains_only_person_and_vehicle_assets(tmp_path):
    """Pilot worlds must contain only detector-supported obstacle assets."""

    output_path = tmp_path / "pilot_world.sdf"

    generate_world(
        scenario=pilot_scenario(),
        seed=9001,
        output_path=output_path,
        asset_config_path=PILOT_ASSET_CONFIG,
    )

    models = generated_models(output_path)

    assert len(models) == 3

    mesh_uris = [
        model.find(
            "link/visual/geometry/mesh/uri"
        ).text
        for model in models
    ]

    assert mesh_uris == [
        "../models/human/person_01.glb",
        "../models/vehicle/van_01.glb",
        "../models/human/person_01.glb",
    ]

    assert all(
        "tree_03" not in mesh_uri
        for mesh_uri in mesh_uris
    )


def test_pilot_generated_model_names_preserve_asset_identity(tmp_path):
    """Generated model names must identify the source obstacle asset."""

    output_path = tmp_path / "pilot_world.sdf"

    generate_world(
        scenario=pilot_scenario(),
        seed=9001,
        output_path=output_path,
        asset_config_path=PILOT_ASSET_CONFIG,
    )

    models = generated_models(output_path)

    model_names = [
        model.attrib["name"]
        for model in models
    ]

    assert model_names == [
        "generated_obstacle_person_01_obstacle_001",
        "generated_obstacle_van_01_obstacle_002",
        "generated_obstacle_person_01_obstacle_003",
    ]


def test_pilot_generated_models_match_detector_taxonomy(tmp_path):
    """Every generated pilot obstacle must map to the detector class IDs."""

    output_path = tmp_path / "pilot_world.sdf"

    generate_world(
        scenario=pilot_scenario(),
        seed=9001,
        output_path=output_path,
        asset_config_path=PILOT_ASSET_CONFIG,
    )

    models = generated_models(output_path)

    extractor = ObjectExtractor(
        PILOT_TAXONOMY_CONFIG
    )

    extracted_objects = [
        extractor.extract_object(
            model.attrib["name"]
        )
        for model in models
    ]

    assert all(
        obstacle is not None
        for obstacle in extracted_objects
    )

    semantic_classes = [
        obstacle.semantic_class
        for obstacle in extracted_objects
    ]

    class_ids = [
        obstacle.class_id
        for obstacle in extracted_objects
    ]

    assert semantic_classes == [
        "person",
        "vehicle",
        "person",
    ]

    assert class_ids == [
        0,
        1,
        0,
    ]