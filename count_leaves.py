import yaml
from pathlib import Path

def get_leaves(data, prefix=[]):
    """Recursively yield (path, value) for all leaf nodes."""
    if isinstance(data, dict):
        for k, v in data.items():
            yield from get_leaves(v, prefix + [k])
    elif isinstance(data, list):
        for i, v in enumerate(data):
            yield from get_leaves(v, prefix + [i])
    else:
        yield (prefix, data)

# Load the resource file
with open('yaml/occnp_vzw_ws16_pcf_resources.yaml', 'r') as f:
    resources = yaml.safe_load(f)

# Count all leaf values
all_leaves = []
annotation_leaves = []

for service_name, config in resources.items():
    for path, value in get_leaves(config):
        full_path = [service_name] + path
        path_str = ".".join(str(p) for p in full_path)
        
        # Check if it's an annotation path
        skip_patterns = ['deployment.customExtension.annotations', 'deployment.annotations']
        if any(pattern in path_str for pattern in skip_patterns):
            annotation_leaves.append(path_str)
        else:
            all_leaves.append(path_str)

print(f"Total leaf values: {len(all_leaves) + len(annotation_leaves)}")
print(f"Non-annotation leaves: {len(all_leaves)}")
print(f"Annotation leaves (skipped): {len(annotation_leaves)}")
print(f"\nExpected pytest count: {len(all_leaves)}")

# Show breakdown by service
print("\n=== Per-Service Breakdown (Non-Annotation) ===")
service_counts = {}
for path in all_leaves:
    service = path.split('.')[0]
    service_counts[service] = service_counts.get(service, 0) + 1

for service in sorted(service_counts.keys()):
    print(f"{service}: {service_counts[service]} values")
