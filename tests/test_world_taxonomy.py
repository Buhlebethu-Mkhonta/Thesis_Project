#=====================================
#Tests for experimental world generation and detector taxonomy compatibility
#=====================================
"""Tests for experimental world generation and detector taxonomy compatibility."""

#=====================================
#Imports
#=====================================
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


#=====================================
#Shared test values
#=====================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

ASSET_CONFIG = (
    REPOSITORY_ROOT
    / "configs"
    / "obstacle_assets.yaml"
)

TAXONOMY_CONFIG = (
    REPOSITORY_ROOT
    / "configs"
    / "obstacle_classes.yaml"
)


#=====================================
#Return the nominal low-density clear experimental scenario
#=====================================
def experiment_scenario():
    """Return the nominal low-density clear experimental scenario."""

    # Use one fixed scenario so these tests focus on mesh identity and classes.
    return Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )


#=====================================
#Return generated experimental obstacle models from an SDF file
#=====================================
def generated_models(world_path):
    """Return generated experimental obstacle models from an SDF file."""

    # Exclude the ground plane by selecting only generated obstacle names.
    tree = ET.parse(world_path)

    world = tree.getroot().find("world")

    return [
        model
        for model in world.findall("model")
        if model.attrib["name"].startswith(GENERATED_MODEL_PREFIX)
    ]


#=====================================
#Test: Experimental worlds must contain only detector-supported obstacle assets
#=====================================
def test_world_contains_only_person_and_vehicle_assets(tmp_path):
    """Experimental worlds must contain only detector-supported obstacle assets."""

    # Inspect saved visual mesh references in order to check which assets
    # were actually inserted into the world.
    output_path = tmp_path / "experiment_world.sdf"

    generate_world(
        scenario=experiment_scenario(),
        seed=9001,
        output_path=output_path,
        asset_config_path=ASSET_CONFIG,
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


#=====================================
#Test: Generated model names must identify the source obstacle asset
#=====================================
def test_generated_model_names_preserve_asset_identity(tmp_path):
    """Generated model names must identify the source obstacle asset."""

    # Expected names include the source asset ID and a unique obstacle ID,
    # which later let ground-truth code recover the correct mesh.
    output_path = tmp_path / "experiment_world.sdf"

    generate_world(
        scenario=experiment_scenario(),
        seed=9001,
        output_path=output_path,
        asset_config_path=ASSET_CONFIG,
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


#=====================================
#Test: Every generated experimental obstacle must map to the detector class IDs
#=====================================
def test_generated_models_match_detector_taxonomy(tmp_path):
    """Every generated experimental obstacle must map to the detector class IDs."""

    # Pass generated names through the real extractor, then compare both
    # semantic labels and numeric detector IDs.
    output_path = tmp_path / "experiment_world.sdf"

    generate_world(
        scenario=experiment_scenario(),
        seed=9001,
        output_path=output_path,
        asset_config_path=ASSET_CONFIG,
    )

    models = generated_models(output_path)

    extractor = ObjectExtractor(
        TAXONOMY_CONFIG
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