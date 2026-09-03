"""Expose semantic classes and YOLO IDs from an obstacle taxonomy file."""

from pathlib import Path

import yaml

class ObstacleTaxonomy:
    """
    Maps simulated object types to sementic classes
    """

    def __init__(self,config_path):
        """Load class IDs and object-type mappings from ``config_path``."""
        config_path = Path(config_path)

        with config_path.open("r", encoding="utf-8") as file:
            self.config = yaml.safe_load(file)

        self.classes = self.config["classes"]
        self.object_types = self.config["object_types"]

    def get_class_id(self,object_type):
        """
        Returns the YOLO class ID for the object type

        """
        semantic_class = self.object_types.get(object_type)

        if semantic_class is None:
            raise ValueError(f"Unknown object type: {object_type}")

        return self.classes[semantic_class]

    def get_semantic_class(self, object_type):
        """
        Returns the semantic class name
        """
        semantic_class = self.object_types.get(object_type)

        if semantic_class is None:
            raise ValueError(f"Unknown object type:{object_type}")

        return semantic_class

    def get_class_name(self, class_id):
        """
        Return the semantic class for a YOLO ID
        """

        for class_name, value in self.classes.items():
            if value == class_id:
                return class_name

        raise ValueError(f"Unknown class ID: {class_id}")


    def get_all_classes(self):
        """
        Return all semantic classes and their YOLO IDs.
        """

        return self.classes.copy()

    def get_all_object_types(self):
        """
        Return all supported object types and their semantic classes.
        """

        return self.object_types.copy()
