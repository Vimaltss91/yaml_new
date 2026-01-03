import pytest
import sys
import os
from pathlib import Path

# Add parent directory to path so we can import validate.py and merger package
# This runs automatically for all tests
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

@pytest.fixture(scope="session")
def project_paths():
    """Fixture to provide paths to the actual project files.
    This centralized the configuration, removing hardcoded paths from individual tests.
    """
    base_dir = Path(__file__).parent.parent
    return {
        "resources": str(base_dir / "yaml/occnp_vzw_ws16_pcf_resources.yaml"),
        "values": str(base_dir / "yaml/occnp_custom_values_pcf.yaml"),
        "output": str(base_dir / "yaml/occnp_custom_yaml_merger-phase2.yaml"),
        "schema": str(base_dir / "values_schema.json")
    }

@pytest.fixture
def run_setup():
    """Common setup can go here"""
    pass
