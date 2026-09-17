#=====================================
#Build Gazebo SDF worlds from scenario settings and obstacle assets
#=====================================
"""Build Gazebo SDF worlds from scenario settings and obstacle assets."""

#=====================================
#Imports
#=====================================
from pathlib import Path
import xml.etree.ElementTree as ET

from experimental_pipeline.asset_config import load_obstacle_assets
from experimental_pipeline.obstacle_placement import ObstaclePlacementGenerator
from experimental_pipeline.visual_conditions import apply_visual_condition


#=====================================
#File paths and default values
#=====================================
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

# This prefix lets postprocessing distinguish experiment obstacles from
# other world models such as the ground plane.
GENERATED_MODEL_PREFIX = "generated_obstacle_"


#=====================================
#Create an SDF model element for one static obstacle mesh
#=====================================
def _build_model_element(obstacle_id,asset_id,asset,x,y):
    """Create an SDF model element for one static obstacle mesh."""

    #=====================================
    #Preserve obstacle asset identity in the model name
    #=====================================

    # Include both the source asset and the instance ID. Ground-truth code
    # uses the name to recover the exact mesh that was placed.
    model_name = f"{GENERATED_MODEL_PREFIX}{asset_id}_{obstacle_id}"

    model = ET.Element(
        "model",
        {
            "name":model_name
        }
    )


    #=====================================
    #Link
    #=====================================

    # An SDF link holds the visible shape and collision shape of this model.
    link = ET.SubElement(
        model,
        "link",
        {
            "name":"link"
        }
    )


    #=====================================
    #Visual geometry
    #=====================================

    visual = ET.SubElement(
        link,
        "visual",
        {
            "name":"visual"
        }
    )

    # Build the nested visual -> geometry -> mesh -> uri elements expected
    # by SDF, then fill in the mesh reference.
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

    # Express the mesh as ../models/... using its location under simulations.
    # This is the resource layout used by these experiment worlds.
    visual_uri.text = f"../{mesh_path.relative_to('simulations')}"


    #=====================================
    #Collision geometry
    #=====================================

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

    # Use the same mesh for rendering and collision checks so both describe
    # the same obstacle shape.
    collision_uri.text = visual_uri.text


    #=====================================
    #Obstacle pose
    #=====================================

    pose = ET.SubElement(
        model,
        "pose"
    )

    # SDF pose values are x, y, z, roll, pitch, yaw. The sampled x/y locate
    # the obstacle; calibrated height and rotation place its mesh on the ground.
    pose.text = (
        f"{x} "
        f"{y} "
        f"{asset['z_m']} "
        f"{asset['roll']} "
        f"{asset['pitch']} "
        f"{asset['yaw']}"
    )


    #=====================================
    #Static-object settings
    #=====================================

    static = ET.SubElement(
        model,
        "static"
    )

    # Static obstacles stay fixed instead of moving under the physics engine.
    static.text = "true"

    self_collide = ET.SubElement(
        model,
        "self_collide"
    )

    # Disable collisions between parts of this same obstacle model.
    self_collide.text = "false"

    return model


#=====================================
#Generate and save a deterministic SDF world for one scenario and seed
#=====================================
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

    #=====================================
    #Load obstacle assets
    #=====================================

    assets = load_obstacle_assets(asset_config_path)

    # Take placement radii from the same catalogue used to build the meshes,
    # so the clearance calculation describes the selected assets.
    asset_footprints = {
        asset_id:asset["footprint_radius_m"]
        for asset_id,asset in assets.items()
    }


    #=====================================
    #Generate deterministic obstacle placements
    #=====================================

    # Create a fresh random generator for this world. Reusing the same seed
    # and scenario starts from the same random state and reproduces the layout.
    generator = ObstaclePlacementGenerator(
        seed=seed,
        asset_footprints=asset_footprints
    )

    placements = generator.generate(scenario)


    #=====================================
    #Load base Gazebo world
    #=====================================

    base_world_path = (
        Path(base_world_path)
        if base_world_path is not None
        else DEFAULT_BASE_WORLD
    )

    # Load the complete template and append obstacles to its existing world.
    # This preserves its physics, sensors, lighting, and geographic settings.
    tree = ET.parse(base_world_path)

    root = tree.getroot()

    world = root.find("world")

    if world is None:
        raise ValueError(f"No <world> element found in {base_world_path}")


    #=====================================
    #Apply the selected visual condition
    #=====================================

    # Visual degradation is applied at world-generation time so the
    # scenario label and the rendered environment cannot diverge.
    apply_visual_condition(
        world,
        scenario.visual_condition
    )


    #=====================================
    #Add generated obstacle models
    #=====================================

    for placement in placements:

        # Look up this placement's mesh calibration before turning it into XML.
        asset = assets[placement.asset_id]

        model = _build_model_element(
            obstacle_id=placement.obstacle_id,
            asset_id=placement.asset_id,
            asset=asset,
            x=placement.x,
            y=placement.y
        )

        world.append(model)


    #=====================================
    #Determine output path
    #=====================================

    # The default filename includes the scenario and seed. A supplied path
    # lets callers, including tests, choose their own output location.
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


    #=====================================
    #Make Gazebo world name match file name
    #=====================================

    # Gazebo uses the internal world name in topic paths. Match the filename
    # stem so launcher arguments and world topics refer to the same world.
    world.set(
        "name",
        output_path.stem
    )


    #=====================================
    #Format and save SDF
    #=====================================

    # Indent the XML for reading, then write the complete document to disk.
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