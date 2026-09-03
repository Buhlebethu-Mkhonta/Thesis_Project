"""Coordinate creation and metadata initialization for an experiment run."""

import shutil
from pathlib import Path

from experimental_pipeline.run_directory import RunDirectory


class RunManager:
    """
    Coordinates creation of the directory structure
    and storage of metadata for one experimental run.
    """

    def __init__(self, base_directory, metadata):
        """Associate run metadata with its intended output directory tree."""

        self.metadata = metadata

        self.run_directory = RunDirectory(
            base_directory=base_directory,
            run_id=metadata.run_id
        )

    def prepare(self, world_path=None):
        """
        Create the run directory structure,
        save the run metadata,
        and optionally preserve the exact world file.
        """

        self.run_directory.create()

        metadata_path = self.metadata.save(
            self.run_directory.run_directory
        )

        if world_path is not None:

            world_path = Path(world_path)

            if not world_path.exists():

                raise FileNotFoundError(
                    f'World file not found: {world_path}'
                )

            shutil.copy2(
                world_path,
                self.run_directory.world_directory
                / world_path.name
            )

        return metadata_path