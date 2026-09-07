"""Build Gazebo SDF worlds from scenario settings and obstacle assets."""

from pathlib import Path
import xml.etree.ElementTree as ET

from experimental_pipeline.asset_config import load_obstacle_assets
from experimental_pipeline.obstacle_placement import ObstaclePlacementGenerator


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_BASE_WORLD = (
    REPOSITORY_ROOT
    / "simulations"
    / "worlds"
    / "base_experiment.sdf"
)

DEFAULT_OUTPUT_DIRECTORY = (
    REPOSITORY_ROOT
    / "simulations"
    / "worlds"
    / "generated"
)

GENERATED_MODEL_PREFIX = "generated_obstacle_"


def _build_model_element(obstacle_id,asset_id,asset,x,y):
    """Create an SDF model element for one static obstacle mesh."""

    # -----------------------------------------------------
    # Preserve obstacle asset identity in the model name
    # -----------------------------------------------------

    model_name = f"{GENERATED_MODEL_PREFIX}{asset_id}_{obstacle_id}"

    model = ET.Element(
        "model",
        {
            "name":model_name
        }
    )


    # -----------------------------------------------------
    # Link
    # -----------------------------------------------------

    link = ET.SubElement(
        model,
        "link",
        {
            "name":"link"
        }
    )


    # -----------------------------------------------------
    # Visual geometry
    # -----------------------------------------------------

    visual = ET.SubElement(
        link,
        "visual",
        {
            "name":"visual"
        }
    )

    visual_geometry = ET.SubElement(
        visual,
        "geometry"
    )

    visual_mesh = ET.SubElement(
        visual_geometry,
        "mesh"
    )

    visual_uri = ET.SubElement(
        visual_mesh,
        "uri"
    )

    mesh_path = Path(asset["mesh"])

    visual_uri.text = f"../{mesh_path.relative_to('simulations')}"


    # -----------------------------------------------------
    # Collision geometry
    # -----------------------------------------------------

    collision = ET.SubElement(
        link,
        "collision",
        {
            "name":"collision"
        }
    )

    collision_geometry = ET.SubElement(
        collision,
        "geometry"
    )

    collision_mesh = ET.SubElement(
        collision_geometry,
        "mesh"
    )

    collision_uri = ET.SubElement(
        collision_mesh,
        "uri"
    )

    collision_uri.text = visual_uri.text


    # -----------------------------------------------------
    # Obstacle pose
    # -----------------------------------------------------

    pose = ET.SubElement(
        model,
        "pose"
    )

    pose.text = (
        f"{x} "
        f"{y} "
        f"{asset['z_m']} "
        f"{asset['roll']} "
        f"{asset['pitch']} "
        f"{asset['yaw']}"
    )


    # -----------------------------------------------------
    # Static-object settings
    # -----------------------------------------------------

    static = ET.SubElement(
        model,
        "static"
    )

    static.text = "true"

    self_collide = ET.SubElement(
        model,
        "self_collide"
    )

    self_collide.text = "false"

    return model


def generate_world(
    scenario,
    seed,
    output_path=None,
    base_world_path=None,
    asset_config_path=None
):
    """Generate and save a deterministic SDF world for one scenario and seed.

    The base-world environment and plugins are preserved while generated
    obstacle models are appended.

    A custom obstacle asset configuration may be supplied when an experiment
    uses a restricted detector taxonomy.
    """

    # -----------------------------------------------------
    # Load obstacle assets
    # -----------------------------------------------------

    assets = load_obstacle_assets(asset_config_path)

    asset_footprints = {
        asset_id:asset["footprint_radius_m"]
        for asset_id,asset in assets.items()
    }


    # -----------------------------------------------------
    # Generate deterministic obstacle placements
    # -----------------------------------------------------

    generator = ObstaclePlacementGenerator(
        seed=seed,
        asset_footprints=asset_footprints
    )

    placements = generator.generate(scenario)


    # -----------------------------------------------------
    # Load base Gazebo world
    # -----------------------------------------------------

    base_world_path = (
        Path(base_world_path)
        if base_world_path is not None
        else DEFAULT_BASE_WORLD
    )

    tree = ET.parse(base_world_path)

    root = tree.getroot()

    world = root.find("world")

    if world is None:
        raise ValueError(f"No <world> element found in {base_world_path}")


    # -----------------------------------------------------
    # Add generated obstacle models
    # -----------------------------------------------------

    for placement in placements:

        asset = assets[placement.asset_id]

        model = _build_model_element(
            obstacle_id=placement.obstacle_id,
            asset_id=placement.asset_id,
            asset=asset,
            x=placement.x,
            y=placement.y
        )

        world.append(model)


    # -----------------------------------------------------
    # Determine output path
    # -----------------------------------------------------

    if output_path is None:

        DEFAULT_OUTPUT_DIRECTORY.mkdir(
            parents=True,
            exist_ok=True
        )

        output_path = (
            DEFAULT_OUTPUT_DIRECTORY
            / f"{scenario.scenario_id}_seed_{seed}.sdf"
        )

    else:

        output_path = Path(output_path)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )


    # -----------------------------------------------------
    # Make Gazebo world name match file name
    # -----------------------------------------------------

    world.set(
        "name",
        output_path.stem
    )


    # -----------------------------------------------------
    # Format and save SDF
    # -----------------------------------------------------

    ET.indent(
        tree,
        space="  "
    )

    tree.write(
        output_path,
        encoding="utf-8",
        xml_declaration=True
    )

    return output_path