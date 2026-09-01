from pathlib import Path

class RunDirectory:
    """
    Creates and stores the standard directory structure
    for one experimental run
    """

    def __init__(self,base_directory, run_id) -> None:
        self.base_directory = Path(base_directory)
        self.run_id= run_id

        self.run_directory = self.base_directory / run_id

        self.frames_directory = self.run_directory / "frames"
        self.ground_truth_directory = self.run_directory / "ground_truth"
        self.predictions_directory = self.run_directory / "predictions"
        self.telemetry_directory = self.run_directory / "telemetry"
        self.timing_directory = self.run_directory / "timing"


    def create(self):
        directories = [
            self.run_directory,
            self.frames_directory,
            self.ground_truth_directory,
            self.predictions_directory,
            self.telemetry_directory,
            self.timing_directory,
        ]

        for directory in directories: 
            directory.mkdir( parents=True, exist_ok=True)
        return self.run_directory

