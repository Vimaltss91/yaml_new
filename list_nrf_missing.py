"""List the exact 16 missing checks for nrf-client"""
import yaml
from validation_checks import generate_validation_checks

# Get what pytest checks
pytest_checks = generate_validation_checks('yaml/occnp_vzw_ws16_pcf_resources.yaml')
nrf_pytest = [c[0] for c in pytest_checks if c[0].startswith('nrf-client')]

print("=== PYTEST CHECKS FOR NRF-CLIENT (8 total) ===")
for i, path in enumerate(sorted(nrf_pytest), 1):
    print(f"{i}. {path}")

# Load resource file
resources = yaml.safe_load(open('yaml/occnp_vzw_ws16_pcf_resources.yaml'))
nrf_config = resources['nrf-client']

print(f"\n=== NRF-CLIENT RESOURCE STRUCTURE ===")
print(f"Keys: {list(nrf_config.keys())}")

# Count all leaf values manually
def count_leaves(data, prefix=""):
    count = 0
    paths = []
    if isinstance(data, dict):
        for k, v in data.items():
            new_prefix = f"{prefix}.{k}" if prefix else k
            c, p = count_leaves(v, new_prefix)
            count += c
            paths.extend(p)
    elif isinstance(data, list):
        for i, v in enumerate(data):
            c, p = count_leaves(v, f"{prefix}[{i}]")
            count += c
            paths.extend(p)
    else:
        count = 1
        paths = [prefix]
    return count, paths

total, all_paths = count_leaves(nrf_config, "nrf-client")
print(f"\nTotal leaf values in nrf-client: {total}")

# Filter out annotation paths (like pytest does)
non_annotation_paths = [p for p in all_paths if not any(skip in p for skip in ['deployment.customExtension.annotations', 'deployment.annotations', 'podAnnotations'])]
print(f"Non-annotation leaves: {len(non_annotation_paths)}")

print(f"\n=== ALL NON-ANNOTATION PATHS ({len(non_annotation_paths)}) ===")
for i, path in enumerate(sorted(non_annotation_paths), 1):
    in_pytest = path in nrf_pytest
    marker = " [IN PYTEST]" if in_pytest else " [MISSING FROM PYTEST]"
    print(f"{i}. {path}{marker}")

missing = [p for p in non_annotation_paths if p not in nrf_pytest]
print(f"\n=== MISSING FROM PYTEST ({len(missing)}) ===")
for i, path in enumerate(sorted(missing), 1):
    print(f"{i}. {path}")
