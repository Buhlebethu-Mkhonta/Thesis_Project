"""Tests for deterministic SDF generation and base-world preservation."""

import xml.etree.ElementTree as ET

from experimental_pipeline.scenario import (
    Scenario,
    VisualCondition,
    ObstacleDensity,
    TargetLandingStatus,
)

from experimental_pipeline.world_generator import (
    DEFAULT_BASE_WORLD,
    GENERATED_MODEL_PREFIX,
    generate_world,
)


def scenario(
    obstacle_density=ObstacleDensity.LOW,
    target_landing_status=TargetLandingStatus.CLEAR,
):
    """Build a nominal scenario with optional density and landing status."""

    return Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=obstacle_density,
        target_landing_status=target_landing_status,
    )


def generated_models(path):
    """Return only generated obstacle models from an SDF world file."""

    tree = ET.parse(path)

    world = tree.getroot().find("world")

    return [
        model
        for model in world.findall("model")
        if model.attrib["name"].startswith(
            GENERATED_MODEL_PREFIX
        )
    ]


def test_base_world_uses_primitive_ground_plane_only():
    """Base world uses one static primitive ground plane without decorative grass."""

    tree = ET.parse(DEFAULT_BASE_WORLD)

    world = tree.getroot().find("world")

    assert world is not None

    ground_plane = world.find(
        "model[@name='ground_plane']"
    )

    grass_plane = world.find(
        "model[@name='100 x 100 grass plane']"
    )

    assert ground_plane is not None
    assert grass_plane is None

    static = ground_plane.find("static")

    assert static is not None
    assert static.text.strip() == "true"

    collision_plane = ground_plane.find(
        ".//collision/geometry/plane"
    )

    visual_plane = ground_plane.find(
        ".//visual/geometry/plane"
    )

    assert collision_plane is not None
    assert visual_plane is not None

    collision_size = collision_plane.find("size")
    visual_size = visual_plane.find("size")

    assert collision_size is not None
    assert visual_size is not None

    assert collision_size.text.strip() == "100 100"
    assert visual_size.text.strip() == "100 100"


def test_low_density_world_contains_three_generated_obstacles(
    tmp_path,
):
    """Low-density worlds contain three generated obstacle models."""

    output_path = tmp_path / "low.sdf"

    generate_world(
        scenario=scenario(
            obstacle_density=ObstacleDensity.LOW
        ),
        seed=1001,
        output_path=output_path,
    )

    models = generated_models(output_path)

    assert len(models) == 3


def test_medium_density_world_contains_six_generated_obstacles(
    tmp_path,
):
    """Medium-density worlds contain six generated obstacle models."""

    output_path = tmp_path / "medium.sdf"

    generate_world(
        scenario=scenario(
            obstacle_density=ObstacleDensity.MEDIUM
        ),
        seed=1001,
        output_path=output_path,
    )

    models = generated_models(output_path)

    assert len(models) == 6


def test_high_density_world_contains_nine_generated_obstacles(
    tmp_path,
):
    """High-density worlds contain nine generated obstacle models."""

    output_path = tmp_path / "high.sdf"

    generate_world(
        scenario=scenario(
            obstacle_density=ObstacleDensity.HIGH
        ),
        seed=1001,
        output_path=output_path,
    )

    models = generated_models(output_path)

    assert len(models) == 9


def test_generated_world_contains_expected_meshes(
    tmp_path,
):
    """Generated obstacle models reference every configured primary mesh."""

    output_path = tmp_path / "meshes.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    uris = {
        uri.text
        for uri in tree.findall(".//mesh/uri")
    }

    assert "../models/vegetation/tree_03.glb" in uris
    assert "../models/human/person_01.glb" in uris
    assert "../models/vehicle/van_01.glb" in uris


def test_same_seed_generates_identical_worlds(
    tmp_path,
):
    """Equal seeds generate identical SDF content apart from output names."""

    output_a = tmp_path / "a.sdf"
    output_b = tmp_path / "b.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_a,
    )

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_b,
    )

    tree_a = ET.parse(output_a)
    tree_b = ET.parse(output_b)

    # World names intentionally follow their output filenames.
    # Normalize that field so this test compares only
    # seed-dependent world content.
    tree_a.getroot().find("world").set(
        "name",
        "generated_world"
    )

    tree_b.getroot().find("world").set(
        "name",
        "generated_world"
    )

    assert (
        ET.tostring(tree_a.getroot())
        ==
        ET.tostring(tree_b.getroot())
    )


def test_different_seeds_generate_different_worlds(
    tmp_path,
):
    """Different seeds generate different obstacle layouts and SDF files."""

    output_a = tmp_path / "a.sdf"
    output_b = tmp_path / "b.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_a,
    )

    generate_world(
        scenario=scenario(),
        seed=1002,
        output_path=output_b,
    )

    assert (
        output_a.read_text()
        != output_b.read_text()
    )


def test_generated_world_preserves_required_plugins(
    tmp_path,
):
    """Generation retains all simulator system plugins from the base world."""

    output_path = tmp_path / "plugin_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    plugin_names = {
        plugin.attrib["name"]
        for plugin in world.findall("plugin")
    }

    required_plugins = {
        "gz::sim::systems::Physics",
        "gz::sim::systems::UserCommands",
        "gz::sim::systems::SceneBroadcaster",
        "gz::sim::systems::Contact",
        "gz::sim::systems::Sensors",
        "gz::sim::systems::Imu",
        "gz::sim::systems::AirPressure",
        "gz::sim::systems::Magnetometer",
        "gz::sim::systems::NavSat",
    }

    assert required_plugins <= plugin_names


def test_generated_world_preserves_spherical_coordinates(
    tmp_path,
):
    """Generation retains the base world's global coordinate configuration."""

    output_path = tmp_path / "coordinates_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    coordinates = world.find(
        "spherical_coordinates"
    )

    assert coordinates is not None

    assert (
        coordinates.find(
            "world_frame_orientation"
        ).text
        == "ENU"
    )

    assert (
        coordinates.find("surface_model")
        is not None
    )

    assert (
        coordinates.find("latitude_deg")
        is not None
    )

    assert (
        coordinates.find("longitude_deg")
        is not None
    )

    assert (
        coordinates.find("elevation")
        is not None
    )

    assert (
        coordinates.find("heading_deg")
        is not None
    )


def test_generated_world_preserves_ground_plane(
    tmp_path,
):
    """Generated worlds retain the primitive ground plane and exclude grass."""

    output_path = tmp_path / "ground_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    model_names = {
        model.attrib["name"]
        for model in world.findall("model")
    }

    assert "ground_plane" in model_names

    assert (
        "100 x 100 grass plane"
        not in model_names
    )


def test_generated_world_preserves_sun(
    tmp_path,
):
    """Generation retains the base world's sun light."""

    output_path = tmp_path / "sun_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    sun = world.find(
        "light[@name='sun']"
    )

    assert sun is not None


def test_generated_world_preserves_physics_configuration(
    tmp_path,
):
    """Generation retains the configured physics timing values."""

    output_path = tmp_path / "physics_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    physics = world.find("physics")

    assert physics is not None

    assert (
        physics.find(
            "max_step_size"
        ).text
        == "0.001"
    )

    assert (
        physics.find(
            "real_time_factor"
        ).text
        == "1"
    )

    assert (
        physics.find(
            "real_time_update_rate"
        ).text
        == "1000"
    )


def test_generated_world_preserves_gravity(
    tmp_path,
):
    """Generation retains the base world's gravity vector."""

    output_path = tmp_path / "gravity_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    gravity = world.find("gravity")

    assert gravity is not None

    assert gravity.text.strip() == (
        "0 0 -9.8000000000000007"
    )


def test_generated_world_preserves_magnetic_field(
    tmp_path,
):
    """Generation retains the base world's magnetic-field vector."""

    output_path = tmp_path / "magnetic_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    magnetic_field = world.find(
        "magnetic_field"
    )

    assert magnetic_field is not None


def test_generated_world_preserves_atmosphere(
    tmp_path,
):
    """Generation retains the base world's atmosphere model."""

    output_path = tmp_path / "atmosphere_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    atmosphere = world.find(
        "atmosphere"
    )

    assert atmosphere is not None

    assert (
        atmosphere.attrib["type"]
        == "adiabatic"
    )


def test_generated_world_preserves_scene(
    tmp_path,
):
    """Generation retains ambient, background, and shadow scene settings."""

    output_path = tmp_path / "scene_test.sdf"

    generate_world(
        scenario=scenario(),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    scene = world.find("scene")

    assert scene is not None

    assert (
        scene.find("ambient")
        is not None
    )

    assert (
        scene.find("background")
        is not None
    )

    assert (
        scene.find("shadows")
        is not None
    )


def test_generated_world_name_matches_file_name(
    tmp_path,
):
    """The internal world name follows the generated file's stem."""

    output_path = (
        tmp_path
        / "nominal_medium_clear_seed_1001.sdf"
    )

    generate_world(
        scenario=scenario(
            obstacle_density=ObstacleDensity.MEDIUM
        ),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    assert (
        world.attrib["name"]
        == output_path.stem
    )


def test_generated_world_has_only_generated_experimental_obstacles(
    tmp_path,
):
    """Generated worlds exclude legacy hand-placed experimental obstacles."""

    output_path = (
        tmp_path
        / "clean_template_test.sdf"
    )

    generate_world(
        scenario=scenario(
            obstacle_density=ObstacleDensity.LOW
        ),
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)

    world = tree.getroot().find("world")

    model_names = {
        model.attrib["name"]
        for model in world.findall("model")
    }

    # These were the manually placed objects
    # in the old exp_test.sdf.
    assert "tree_001" not in model_names
    assert "person_001" not in model_names
    assert "van_001" not in model_names

    generated = [
        name
        for name in model_names
        if name.startswith(
            GENERATED_MODEL_PREFIX
        )
    ]

    assert len(generated) == 3