#!/usr/bin/env python3
"""Debug script to see which paths are being validated"""

import yaml

def get_all_leaf_paths(data, prefix=[]):
    """Recursively get all leaf paths and values from a nested structure."""
    if isinstance(data, dict):
        for key, value in data.items():
            yield from get_all_leaf_paths(value, prefix + [key])
    elif isinstance(data, list):
        for idx, item in enumerate(data):
            yield from get_all_leaf_paths(item, prefix + [idx])
    else:
        # Leaf value
        yield (prefix, data)

# Load resources
with open('yaml/occnp_vzw_ws16_pcf_resources.yaml', 'r') as f:
    resources = yaml.safe_load(f)

service_name = 'nrf-client'
service_config = resources[service_name]

print(f"All leaf paths for {service_name}:")
print("=" * 80)

total_paths = 0
skipped_paths = 0
validated_paths = 0

skip_patterns = ['deployment.customExtension.annotations', 'deployment.annotations', 'podAnnotations']

for path, expected_value in get_all_leaf_paths(service_config):
    total_paths += 1
    full_path = [service_name] + path
    path_str = '.'.join(str(p) for p in full_path)
    
    # Check if path should be skipped
    should_skip = any(pattern in path_str for pattern in skip_patterns)
    
    if should_skip:
        skipped_paths += 1
        print(f"[SKIP] {path_str}")
    else:
        validated_paths += 1
        print(f"[CHECK] {path_str}")

print("\n" + "=" * 80)
print(f"Total paths: {total_paths}")
print(f"Skipped (annotations): {skipped_paths}")
print(f"Validated (resources + others): {validated_paths}")
