"""Coordinate creation and metadata initialization for an experiment run."""

from experimental_pipeline.run_directory import RunDirectory


class RunManager:
    """
    Coordinates creation of the directory structure
    and storage of metadata for one experimental run.
    """

    def __init__(self, base_directory, metadata):
        """Associate run metadata with its intended output directory tree."""
        self.metadata = metadata

        self.run_directory = RunDirectory(base_directory=base_directory, run_id=metadata.run_id)

    def prepare(self):
        """
        Create the run directory structure
        and save the run metadata.
        """

        self.run_directory.create()

        metadata_path = self.metadata.save(self.run_directory.run_directory)

        return metadata_path
