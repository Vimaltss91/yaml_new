import yaml
from pathlib import Path

# Count what validate.py's recursive validation checks (with annotation filter)
with open('yaml/occnp_vzw_ws16_pcf_resources.yaml', 'r') as f:
    resources = yaml.safe_load(f)

def get_leaves(data, prefix=[]):
    if isinstance(data, dict):
        for k, v in data.items():
            yield from get_leaves(v, prefix + [k])
    elif isinstance(data, list):
        for i, v in enumerate(data):
            yield from get_leaves(v, prefix + [i])
    else:
        yield (prefix, data)

# Count recursive checks (what pytest does)
recursive_count = 0
for service_name, config in resources.items():
    for path, value in get_leaves(config):
        full_path = [service_name] + path
        path_str = ".".join(str(p) for p in full_path)
        recursive_count += 1

# Count recursive checks WITH annotation filter (what validate.py does)
recursive_filtered_count = 0
for service_name, config in resources.items():
    for path, value in get_leaves(config):
        full_path = [service_name] + path
        path_str = ".".join(str(p) for p in full_path)
        
        skip_patterns = ['deployment.customExtension.annotations', 'deployment.annotations', 'podAnnotations']
        if any(pattern in path_str for pattern in skip_patterns):
            continue
        recursive_filtered_count += 1

print(f"Total leaves in resource file: {recursive_count}")
print(f"Non-annotation leaves (pytest & validate.py recursive): {recursive_filtered_count}")
print(f"\nvalidate.py reports: 225 total checks")
print(f"  - Recursive validation: {recursive_filtered_count}")
print(f"  - Specialized validators: {225 - recursive_filtered_count}")
print(f"\nTo match 225, pytest needs {225 - recursive_count} more tests")
