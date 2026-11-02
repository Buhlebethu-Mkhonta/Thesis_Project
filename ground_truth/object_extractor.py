"""Classify Gazebo model instances using the configured obstacle taxonomy."""

# ============================================================
# Imports
# ============================================================
import re
from pathlib import Path

import yaml


# ============================================================
# Store a classified simulator object
# ============================================================
class GroundTruthObject:
    """A Gazebo model matched to a YOLO class."""

    # ============================================================
    # Store the model identity, class, and pose
    # ============================================================
    def __init__(self, model_name, object_type, semantic_class, class_id, position=None, orientation=None):
        """Store a model's simulation identity, class, and optional pose."""
        self.model_name = model_name
        self.object_type = object_type
        self.semantic_class = semantic_class
        self.class_id = class_id
        self.position = position
        self.orientation = orientation

    # ============================================================
    # Format the object for diagnostics
    # ============================================================
    def __repr__(self):
        """Return a concise representation useful in logs and debugging."""
        return (
            f"GroundTruthObject("
            f"model='{self.model_name}', "
            f"type='{self.object_type}', "
            f"class='{self.semantic_class}', "
            f"class_id={self.class_id}, "
            f"position={self.position})"
        )


# ============================================================
# Map Gazebo models to detector classes
# ============================================================
class ObjectExtractor:
    """Map Gazebo names such as ``person_001`` to YOLO classes."""

    # ============================================================
    # Load the detector taxonomy
    # ============================================================
    def __init__(self, taxonomy_path=None):
        """Load the default taxonomy or a caller-supplied YAML taxonomy."""

        if taxonomy_path is None:
            taxonomy_path = Path(__file__).resolve().parents[1] / "configs" / "obstacle_classes.yaml"

        self.taxonomy_path = Path(taxonomy_path)
        self.classes = {}
        self.object_types = {}

        self._load_taxonomy()

    # ============================================================
    # Load the class IDs and model-type mapping from YAML
    # ============================================================
    def _load_taxonomy(self):
        """Load the class IDs and model-type mapping from YAML."""

        if not self.taxonomy_path.exists():
            raise FileNotFoundError(f"Taxonomy file not found: {self.taxonomy_path}")

        with self.taxonomy_path.open("r", encoding="utf-8") as file:
            taxonomy = yaml.safe_load(file)

        if not taxonomy:
            raise ValueError("Taxonomy file is empty.")

        # The two mappings connect model types to semantic names, then semantic
        # names to the numeric class IDs written in YOLO labels.
        self.classes = taxonomy.get("classes", {})
        self.object_types = taxonomy.get("object_types", {})

        if not self.classes:
            raise ValueError("No 'classes' section found in taxonomy.")

        if not self.object_types:
            raise ValueError("No 'object_types' section found in taxonomy.")

    # ============================================================
    # Return the configured type, ignoring a trailing instance number
    # ============================================================
    def identify_object_type(self, model_name):
        """Return the configured type, ignoring a trailing instance number."""
        name = model_name.lower().strip()

        # Remove an optional trailing instance number, such as _001, so copies
        # of the same object type can share a detector class.
        name_without_id = re.sub(r"[_-]?\d+$", "", name)

        # Match the most specific configured type first.
        object_types = sorted(self.object_types, key=len, reverse=True)

        for object_type in object_types:
            # Accept configured types as names, prefixes, or underscore-separated
            # parts of generated names while comparing without case differences.
            normalized_type = object_type.lower()

            if (
                name_without_id == normalized_type
                or name_without_id.startswith(normalized_type + "_")
                or name_without_id.startswith(normalized_type + "-")
                or normalized_type in name_without_id.split("_")
            ):
                return object_type

        # An unrecognized model is outside the configured detector taxonomy.
        return None

    # ============================================================
    # Look up semantic classes and detector IDs
    # ============================================================
    def get_semantic_class(self, object_type):
        """Return the semantic class for an object type."""
        return self.object_types.get(object_type)

    def get_class_id(self, semantic_class):
        """Return the YOLO ID for a semantic class."""
        return self.classes.get(semantic_class)

    # ============================================================
    # Return a classified obstacle, or ``None`` for an unknown model
    # ============================================================
    def extract_object(self, model_name, position=None, orientation=None):
        """Return a classified obstacle, or ``None`` for an unknown model."""

        object_type = self.identify_object_type(model_name)

        if object_type is None:
            return None

        semantic_class = self.get_semantic_class(object_type)

        if semantic_class is None:
            return None

        class_id = self.get_class_id(semantic_class)

        if class_id is None:
            return None

        return GroundTruthObject(
            model_name=model_name,
            object_type=object_type,
            semantic_class=semantic_class,
            class_id=class_id,
            position=position,
            orientation=orientation,
        )

    # ============================================================
    # Classify all recognised models in a Gazebo model list
    # ============================================================
    def extract_objects(self, models):
        """Classify all recognised models in a Gazebo model list."""

        objects = []

        for model in models:
            model_name = model.get("name")

            if not model_name:
                continue

            obstacle = self.extract_object(
                model_name=model_name, position=model.get("position"), orientation=model.get("orientation")
            )

            if obstacle is not None:
                objects.append(obstacle)

        return objects

    # ============================================================
    # Print the loaded class mapping for quick checks
    # ============================================================
    def print_taxonomy(self):
        """Print the loaded class mapping for quick checks."""

        print("\nSemantic classes:")

        for class_name, class_id in self.classes.items():
            print(f"  {class_id}: {class_name}")

        print("\nObject types:")

        for object_type, semantic_class in self.object_types.items():
            class_id = self.classes.get(semantic_class)

            print(f"  {object_type:20s} -> {semantic_class:15s} -> {class_id}")
