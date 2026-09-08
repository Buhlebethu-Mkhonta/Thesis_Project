#=====================================
#Shared pytest configuration for the project test suite
#=====================================
"""Shared pytest configuration for the project test suite."""

#=====================================
#Imports
#=====================================
import sys
from pathlib import Path


#=====================================
#Make project packages available to the tests
#=====================================
# Add the repository root so tests can import the project packages.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Avoid inserting the project path twice when pytest already made it
# importable through another invocation or configuration.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
