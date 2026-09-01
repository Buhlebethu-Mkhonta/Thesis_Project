"""Shared pytest configuration for the project test suite."""

import sys
from pathlib import Path


# Tests live outside the source packages. Add the repository root so imports
# such as ``ground_truth.geometry`` work regardless of pytest's import mode.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
