import pytest
import yaml
from pathlib import Path
import sys

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from validation import generate_validation_checks

# Configuration: List of (Resources File, Output File) pairs to test
TEST_SCENARIOS = [
    {
        "resources": "yaml/occnp_vzw_ws16_pcf_resources.yaml", 
        "output": "yaml/occnp_custom_yaml_merger-phase2.yaml"
    },
    # {
    #     "resources": "yaml/occndbtier_vzw_ws16_resources.yaml", 
    #     "output": "yaml/occndbtier_custom_values-Mode-C-merge-phase2.yaml"
    # }
]

def get_resource_parameters():
    """Generate test parameters using shared validation logic."""
    test_cases = []

    for scenario in TEST_SCENARIOS:
        res_path = Path(scenario["resources"])
        out_path = Path(scenario["output"])

        if not res_path.exists():
            continue
        
        # Use shared validation check generator
        checks = generate_validation_checks(str(res_path))
        
        for path_id, full_path, expected_value, check_type in checks:
            test_cases.append((path_id, full_path, expected_value, str(out_path)))
    
    return test_cases


def get_nested_value(data, path):
    """Safely retrieve value from nested dict."""
    curr = data
    for key in path:
        if not isinstance(curr, dict) or key not in curr:
            return None
        curr = curr[key]
    return curr

@pytest.mark.parametrize("path_id, full_path, expected_value, output_file", get_resource_parameters())
def test_resource_parameter_integrity(path_id, full_path, expected_value, output_file):
    """
    Data-Driven Test: Validates a SPECIFIC parameter at a SPECIFIC path.
    ID: path_id (e.g., "service.resources.limits.cpu")
    """
    if not Path(output_file).exists():
        pytest.fail(f"Merged output file not found: {output_file}")

    with open(output_file, 'r') as f:
        merged_values = yaml.safe_load(f)

    # Use the full path list to navigate
    found_value = get_nested_value(merged_values, full_path)

    # Assert Match
    assert str(found_value) == str(expected_value), \
        f"Mismatch in {output_file} for {path_id}"

