#=====================================
#Tests for deterministic SDF generation and base-world preservation
#=====================================
"""Tests for deterministic SDF generation and base-world preservation."""

#=====================================
#Imports
#=====================================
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


#=====================================
#Build a nominal scenario with optional density and landing status
#=====================================
def scenario(
    obstacle_density=ObstacleDensity.LOW,
    target_landing_status=TargetLandingStatus.CLEAR,
):
    """Build a nominal scenario with optional density and landing status."""

    # Keep visibility fixed while individual tests vary density or landing status.
    return Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=obstacle_density,
        target_landing_status=target_landing_status,
    )


#=====================================
#Return only generated obstacle models from an SDF world file
#=====================================
def generated_models(path):
    """Return only generated obstacle models from an SDF world file."""

    # Filter by the generated prefix so the ground plane is not counted
    # as an experimental obstacle.
    tree = ET.parse(path)

    world = tree.getroot().find("world")

    return [
        model
        for model in world.findall("model")
        if model.attrib["name"].startswith(
            GENERATED_MODEL_PREFIX
        )
    ]


#=====================================
#Test: Base world uses one static primitive ground plane without decorative grass
#=====================================
def test_base_world_uses_primitive_ground_plane_only():
    """Base world uses one static primitive ground plane without decorative grass."""

    # Inspect both collision and visual geometry: the ground must support
    # physics and render as the same 100-by-100-metre primitive plane.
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


#=====================================
#Test: Low-density worlds contain three generated obstacle models
#=====================================
def test_low_density_world_contains_three_generated_obstacles(
    tmp_path,
):
    """Low-density worlds contain three generated obstacle models."""

    # Write into pytest's temporary directory, then count generated models
    # in the saved XML rather than checking an in-memory placement list.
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


#=====================================
#Test: Medium-density worlds contain six generated obstacle models
#=====================================
def test_medium_density_world_contains_six_generated_obstacles(
    tmp_path,
):
    """Medium-density worlds contain six generated obstacle models."""

    # Choose medium density explicitly and inspect the resulting SDF to
    # check that all six placements become saved models.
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


#=====================================
#Test: High-density worlds contain nine generated obstacle models
#=====================================
def test_high_density_world_contains_nine_generated_obstacles(
    tmp_path,
):
    """High-density worlds contain nine generated obstacle models."""

    # The high-density request should survive the full path from scenario
    # settings through placement to nine saved obstacle elements.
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


#=====================================
#Test: Generated obstacle models reference every configured primary mesh
#=====================================
def test_generated_world_contains_expected_meshes(
    tmp_path,
):
    """Generated obstacle models reference every configured primary mesh."""

    # Collect mesh URIs as a set so repeated instances do not hide whether
    # both configured asset meshes are referenced.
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

    assert uris == {
        "../models/human/person_01.glb",
        "../models/vehicle/van_01.glb",
    }


#=====================================
#Test: Equal seeds generate identical SDF content apart from output names
#=====================================
def test_same_seed_generates_identical_worlds(
    tmp_path,
):
    """Equal seeds generate identical SDF content apart from output names."""

    # Generate two files from fresh generators with equal inputs. Their
    # internal world names are normalized below before comparing the XML.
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
    # Output filenames intentionally differ, so remove that expected name
    # difference before comparing the rest of the document.
    tree_a.getroot().find("world").set(
        "name",
        "generated_world"
    )

    tree_b.getroot().find("world").set(
        "name",
        "generated_world"
    )

    # Compare the full normalized XML, covering poses, meshes, and retained
    # world settings rather than only the number of obstacles.
    assert (
        ET.tostring(tree_a.getroot())
        ==
        ET.tostring(tree_b.getroot())
    )


#=====================================
#Test: Different seeds generate different obstacle layouts and SDF files
#=====================================
def test_different_seeds_generate_different_worlds(
    tmp_path,
):
    """Different seeds generate different obstacle layouts and SDF files."""

    # Generate two outputs using different seeds and compare their saved text.
    # Their filenames, and therefore internal world names, also differ here.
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


#=====================================
#Test: Generation retains all simulator system plugins from the base world
#=====================================
def test_generated_world_preserves_required_plugins(
    tmp_path,
):
    """Generation retains all simulator system plugins from the base world."""

    # Plugin names are collected as a set; the subset assertion allows extra
    # plugins while requiring every system used by the experiment.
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


#=====================================
#Test: Generation retains the base world's global coordinate configuration
#=====================================
def test_generated_world_preserves_spherical_coordinates(
    tmp_path,
):
    """Generation retains the base world's global coordinate configuration."""

    # Check the geographic reference fields that connect the local simulated
    # world to its global location, including the ENU axis convention.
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


#=====================================
#Test: Generated worlds retain the primitive ground plane and exclude grass
#=====================================
def test_generated_world_preserves_ground_plane(
    tmp_path,
):
    """Generated worlds retain the primitive ground plane and exclude grass."""

    # Adding obstacles must retain the template ground model without
    # reintroducing the old decorative grass model.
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


#=====================================
#Test: Generation retains the base world's sun light
#=====================================
def test_generated_world_preserves_sun(
    tmp_path,
):
    """Generation retains the base world's sun light."""

    # Look up the named sun element after generation to detect accidental
    # loss of the template's light source.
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


#=====================================
#Test: Generation retains the configured physics timing values
#=====================================
def test_generated_world_preserves_physics_configuration(
    tmp_path,
):
    """Generation retains the configured physics timing values."""

    # Compare the saved time-step and real-time settings with the template
    # values so obstacle generation cannot silently alter simulation timing.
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


#=====================================
#Test: Generation retains the base world's gravity vector
#=====================================
def test_generated_world_preserves_gravity(
    tmp_path,
):
    """Generation retains the base world's gravity vector."""

    # Compare all three gravity components as saved in the template.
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


#=====================================
#Test: Generation retains the base world's magnetic-field vector
#=====================================
def test_generated_world_preserves_magnetic_field(
    tmp_path,
):
    """Generation retains the base world's magnetic-field vector."""

    # Require the magnetic-field element used by the simulated environment
    # to remain present after obstacles are added.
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


#=====================================
#Test: Generation retains the base world's atmosphere model
#=====================================
def test_generated_world_preserves_atmosphere(
    tmp_path,
):
    """Generation retains the base world's atmosphere model."""

    # Check both the atmosphere element and its configured model type.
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


#=====================================
#Test: Generation retains ambient, background, and shadow scene settings
#=====================================
def test_generated_world_preserves_scene(
    tmp_path,
):
    """Generation retains ambient, background, and shadow scene settings."""

    # Require the scene's ambient light, background, and shadow fields
    # to remain in the generated world.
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


#=====================================
#Test: The internal world name follows the generated file's stem
#=====================================
def test_generated_world_name_matches_file_name(
    tmp_path,
):
    """The internal world name follows the generated file's stem."""

    # Use a descriptive output filename and compare its stem with the XML
    # world name that Gazebo uses when constructing topic paths.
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


#=====================================
#Test: Generated worlds exclude legacy hand-placed experimental obstacles
#=====================================
def test_generated_world_has_only_generated_experimental_obstacles(
    tmp_path,
):
    """Generated worlds exclude legacy hand-placed experimental obstacles."""

    # Check that legacy hand-placed names are absent, then count only models
    # with the current generated prefix.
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


#=====================================
#Test: Nominal condition preserves standard lighting and adds no fog
#=====================================
def test_nominal_visual_condition_preserves_standard_environment(
    tmp_path,
):
    """Nominal worlds keep the base lighting and contain no fog emitters."""

    output_path = tmp_path / "nominal_test.sdf"

    nominal_scenario = Scenario(
        visual_condition=VisualCondition.NOMINAL,
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    generate_world(
        scenario=nominal_scenario,
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)
    world = tree.getroot().find("world")

    scene = world.find("scene")
    sun = world.find("light[@name='sun']")

    assert scene.find("ambient").text.strip() == (
        "0.400000006 0.400000006 0.400000006 1"
    )

    assert scene.find("background").text.strip() == (
        "0.699999988 0.699999988 0.699999988 1"
    )

    assert sun.find("intensity").text.strip() == "1"

    fog_includes = [
        include
        for include in world.findall("include")
        if include.find("uri") is not None
        and include.find("uri").text == "model://thesis_fog_grid"
    ]

    assert fog_includes == []


#=====================================
#Test: Low-light condition applies frozen lighting values
#=====================================
def test_low_light_visual_condition_applies_frozen_settings(
    tmp_path,
):
    """Low-light worlds use the frozen ambient, background, and sun values."""

    output_path = tmp_path / "low_light_test.sdf"

    low_light_scenario = Scenario(
        visual_condition=VisualCondition.LOW_LIGHT,
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    generate_world(
        scenario=low_light_scenario,
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)
    world = tree.getroot().find("world")

    scene = world.find("scene")
    sun = world.find("light[@name='sun']")

    assert scene.find("ambient").text.strip() == (
        "0.08 0.08 0.08 1"
    )

    assert scene.find("background").text.strip() == (
        "0.12 0.12 0.12 1"
    )

    assert sun.find("intensity").text.strip() == "0.25"


#=====================================
#Test: Reduced visibility adds exactly four frozen fog emitters
#=====================================
def test_reduced_visibility_adds_four_fog_emitters(
    tmp_path,
):
    """Reduced-visibility worlds contain the four fixed fog sources."""

    output_path = tmp_path / "fog_test.sdf"

    fog_scenario = Scenario(
        visual_condition=VisualCondition.REDUCED_VISIBILITY,
        obstacle_density=ObstacleDensity.LOW,
        target_landing_status=TargetLandingStatus.CLEAR,
    )

    generate_world(
        scenario=fog_scenario,
        seed=1001,
        output_path=output_path,
    )

    tree = ET.parse(output_path)
    world = tree.getroot().find("world")

    fog_includes = [
        include
        for include in world.findall("include")
        if include.find("uri") is not None
        and include.find("uri").text == "model://thesis_fog_grid"
    ]

    assert len(fog_includes) == 4

    actual = {
        (
            include.find("name").text,
            include.find("pose").text.strip(),
        )
        for include in fog_includes
    }

    expected = {
        ("thesis_fog_nw", "-5 5 0 0 0 0"),
        ("thesis_fog_ne", "5 5 0 0 0 0"),
        ("thesis_fog_sw", "-5 -5 0 0 0 0"),
        ("thesis_fog_se", "5 -5 0 0 0 0"),
    }

    assert actual == expected

    particle_plugins = [
        plugin
        for plugin in world.findall("plugin")
        if plugin.attrib.get("name")
        == "gz::sim::systems::ParticleEmitter"
    ]

    assert len(particle_plugins) == 1


#=====================================
#Test: Visual condition does not change obstacle placement
#=====================================
def test_visual_condition_does_not_change_obstacle_layout(
    tmp_path,
):
    """Equal seed, density, and landing status give equal obstacle layouts."""

    signatures = []

    for visual_condition in (
        VisualCondition.NOMINAL,
        VisualCondition.REDUCED_VISIBILITY,
        VisualCondition.LOW_LIGHT,
    ):
        scenario_under_test = Scenario(
            visual_condition=visual_condition,
            obstacle_density=ObstacleDensity.HIGH,
            target_landing_status=TargetLandingStatus.BLOCKED,
        )

        output_path = (
            tmp_path
            / f"{visual_condition.value}.sdf"
        )

        generate_world(
            scenario=scenario_under_test,
            seed=1001,
            output_path=output_path,
        )

        tree = ET.parse(output_path)
        world = tree.getroot().find("world")

        obstacle_signature = [
            (
                model.attrib["name"],
                model.find("pose").text.strip(),
            )
            for model in world.findall("model")
            if model.attrib["name"].startswith(
                GENERATED_MODEL_PREFIX
            )
        ]

        signatures.append(obstacle_signature)

    assert signatures[0] == signatures[1]
    assert signatures[0] == signatures[2]
