"""Apply the experiment's visual conditions to Gazebo SDF worlds."""

# ============================================================
# Imports
# ============================================================
import xml.etree.ElementTree as ET

from experimental_pipeline.scenario import VisualCondition


# ============================================================
# Frozen low-light configuration
# ============================================================
# Frozen low-light configuration
LOW_LIGHT_AMBIENT = "0.08 0.08 0.08 1"
LOW_LIGHT_BACKGROUND = "0.12 0.12 0.12 1"
LOW_LIGHT_SUN_INTENSITY = "0.25"


# ============================================================
# Frozen reduced-visibility configuration
# ============================================================
FOG_MODEL_URI = "model://thesis_fog_grid"
FOG_POSITIONS = (("nw", -5.0, 5.0), ("ne", 5.0, 5.0), ("sw", -5.0, -5.0), ("se", 5.0, -5.0))


# ============================================================
# Return a required XML element or fail clearly
# ============================================================
def _require_element(parent, path, description):
    """Return a required XML element or fail clearly."""
    element = parent.find(path)

    if element is None:
        raise ValueError(f"Required {description} element was not found: {path}")

    return element


# ============================================================
# Apply the frozen low-light illumination settings
# ============================================================
def _apply_low_light(world):
    """Apply the frozen low-light illumination settings."""

    scene = _require_element(world, "scene", "scene")
    ambient = _require_element(scene, "ambient", "scene ambient")
    background = _require_element(scene, "background", "scene background")
    sun = _require_element(world, "light[@name='sun']", "sun light")
    intensity = _require_element(sun, "intensity", "sun intensity")
    ambient.text = LOW_LIGHT_AMBIENT
    background.text = LOW_LIGHT_BACKGROUND
    intensity.text = LOW_LIGHT_SUN_INTENSITY


# ============================================================
# Add the frozen four-emitter fog configuration
# ============================================================
def _apply_reduced_visibility(world):
    """Add the frozen four-emitter fog configuration."""

    plugin = ET.Element(
        "plugin", {"filename": "gz-sim-particle-emitter-system", "name": "gz::sim::systems::ParticleEmitter"}
    )

    world.append(plugin)

    for label, x, y in FOG_POSITIONS:
        include = ET.Element("include")
        uri = ET.SubElement(include, "uri")
        uri.text = FOG_MODEL_URI
        name = ET.SubElement(include, "name")
        name.text = f"thesis_fog_{label}"
        pose = ET.SubElement(include, "pose")
        pose.text = f"{x:g} {y:g} 0 0 0 0"

        world.append(include)


# ============================================================
# Apply the selected experiment visual condition
# ============================================================
def apply_visual_condition(world, visual_condition):
    """Apply the selected experiment visual condition."""

    if visual_condition == VisualCondition.NOMINAL:
        return

    if visual_condition == VisualCondition.REDUCED_VISIBILITY:
        _apply_reduced_visibility(world)
        return

    if visual_condition == VisualCondition.LOW_LIGHT:
        _apply_low_light(world)
        return

    raise ValueError(f"Unsupported visual condition: {visual_condition}")
