"""Create the folders used to store one experiment run."""

from pathlib import Path


class RunDirectory:
    """Store the folder paths for one experiment run.

    Creating this object does not create any folders. Call ``create()`` to make
    the folders on the computer.

    Attributes:
        run_directory: The main folder for the run.
        frames_directory: Folder for camera images.
        ground_truth_directory: Folder for the correct reference data.
        predictions_directory: Folder for model results.
        telemetry_directory: Folder for vehicle or simulator data.
        timing_directory: Folder for speed and timing results.
    """

    def __init__(self, base_directory, run_id: str) -> None:
        """Set up the folder paths for a run.

        Args:
            base_directory: The folder that will contain all experiment runs.
            run_id: The unique folder name for this run.
        """
        self.base_directory = Path(base_directory)
        self.run_id = run_id

        self.run_directory = self.base_directory / run_id

        self.frames_directory = self.run_directory / "frames"
        self.ground_truth_directory = self.run_directory / "ground_truth"
        self.predictions_directory = self.run_directory / "predictions"
        self.telemetry_directory = self.run_directory / "telemetry"
        self.timing_directory = self.run_directory / "timing"
        self.world_directory = self.run_directory / "world"


    def create(self) -> Path:
        """Create all folders needed for the run.

        It is safe to call this method more than once. Existing folders and files
        are not deleted.

        Returns:
            The path to the main run folder.

        Raises:
            OSError: If a folder cannot be created.
        """
        directories = [
            self.run_directory,
            self.frames_directory,
            self.ground_truth_directory,
            self.predictions_directory,
            self.telemetry_directory,
            self.timing_directory,
            self.world_directory,
        ]

        for directory in directories:
            # Also create any missing parent folders. Keep existing folders.
            directory.mkdir(parents=True, exist_ok=True)
        return self.run_directory
