"""
Shared validation check generator for both validate.py and pytest.
This ensures both tools validate exactly the same set of checks.
"""
import yaml
from typing import Dict, List, Tuple, Any
from pathlib import Path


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


def extract_nested_structure_checks(service_name, config, parent_path=""):
    """
    Extract validation checks from nested structures (like nrf-client-nfmanagement in nrf-client).
    This replicates validate_nested_structures() logic.
    """
    checks = []
    
    ANNOTATIONS_KEY = 'annotations'
    DEPLOYMENT_KEY = 'deployment'
    CUSTOM_EXTENSION_KEY = 'customExtension'
    POD_ANNOTATIONS_KEY = 'podAnnotations'
    # Individual resource fields that can appear directly in nested structures
    INDIVIDUAL_RESOURCE_FIELDS = ['cpuRequest', 'cpuLimit', 'memoryRequest', 'memoryLimit']
    
    for key, value in config.items():
        # Skip these special keys at the TOP level - they're handled separately
        if key in [DEPLOYMENT_KEY, ANNOTATIONS_KEY, POD_ANNOTATIONS_KEY, 'resources'] and not parent_path:
            continue
        
        if isinstance(value, dict):
            nested_path = f"{parent_path}.{key}" if parent_path else f"{service_name}.{key}"
            
            # Extract individual resource fields (cpuRequest, cpuLimit, etc.) from this nested structure
            for field in INDIVIDUAL_RESOURCE_FIELDS:
                if field in value and not isinstance(value[field], dict):
                    field_path_str = f"{nested_path}.{field}"
                    field_full_path = [service_name] + (parent_path.split('.')[1:] if parent_path and '.' in parent_path else []) + [key, field]
                    checks.append((field_path_str, field_full_path, value[field], 'nested_resource_field'))
            
            # Extract annotations from THIS nested structure's deployment
            if DEPLOYMENT_KEY in value:
                deploy = value[DEPLOYMENT_KEY]
                if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                    for ann_key, ann_value in deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY].items():
                        ann_path_str = f"{nested_path}.{DEPLOYMENT_KEY}.{CUSTOM_EXTENSION_KEY}.{ANNOTATIONS_KEY}.{ann_key}"
                        ann_full_path = [service_name] + (parent_path.split('.')[1:] if parent_path and '.' in parent_path else []) + [key, DEPLOYMENT_KEY, CUSTOM_EXTENSION_KEY, ANNOTATIONS_KEY, ann_key]
                        checks.append((ann_path_str, ann_full_path, ann_value, 'nested_annotation'))
            
            # If this nested dict has a 'resources' block, extract its leaf values
            if 'resources' in value and isinstance(value['resources'], dict):
                for path, leaf_value in get_all_leaf_paths(value['resources']):
                    full_path = [service_name] + (parent_path.split('.')[1:] if parent_path and '.' in parent_path else []) + [key, 'resources'] + path
                    path_str = f"{nested_path}.resources.{'.'.join(str(p) for p in path)}"
                    checks.append((path_str, full_path, leaf_value, 'nested_resource'))
            
            # Recurse into this nested structure
            checks.extend(extract_nested_structure_checks(service_name, value, nested_path))
    
    return checks


def generate_validation_checks(resources_file: str) -> List[Tuple[str, List, Any, str]]:
    """
    Generate all validation checks from a resources file.
    
    Returns:
        List of tuples: (path_id, full_path, expected_value, check_type)
        where check_type is 'recursive', 'annotation', or 'nested_resource'
    """
    checks = []
    
    with open(resources_file, 'r') as f:
        resources = yaml.safe_load(f)
    
    # Constants for annotation keys
    ANNOTATIONS_KEY = 'annotations'
    DEPLOYMENT_KEY = 'deployment'
    CUSTOM_EXTENSION_KEY = 'customExtension'
    POD_ANNOTATIONS_KEY = 'podAnnotations'
    
    for service_name, service_config in resources.items():
        if service_config is None:
            continue
        
        # 1. Recursive validation (excludes annotations - they're handled separately)
        for path, value in get_all_leaf_paths(service_config):
            full_path = [service_name] + path
            path_str = '.'.join(str(p) for p in full_path)
            
            # Skip annotation paths - handled by specialized validators
            skip_patterns = ['deployment.customExtension.annotations', 'deployment.annotations', 'podAnnotations']
            if any(pattern in path_str for pattern in skip_patterns):
                continue
            
            checks.append((path_str, full_path, value, 'recursive'))
        
        # 2. Annotation validation checks
        # Top-level annotations
        if ANNOTATIONS_KEY in service_config:
            for key, value in service_config[ANNOTATIONS_KEY].items():
                path_str = f"{service_name}.{ANNOTATIONS_KEY}.{key}"
                full_path = [service_name, ANNOTATIONS_KEY, key]
                checks.append((path_str, full_path, value, 'annotation'))
        
        # Deployment annotations
        if DEPLOYMENT_KEY in service_config:
            deploy = service_config[DEPLOYMENT_KEY]
            if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                for key, value in deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY].items():
                    path_str = f"{service_name}.{DEPLOYMENT_KEY}.{CUSTOM_EXTENSION_KEY}.{ANNOTATIONS_KEY}.{key}"
                    full_path = [service_name, DEPLOYMENT_KEY, CUSTOM_EXTENSION_KEY, ANNOTATIONS_KEY, key]
                    checks.append((path_str, full_path, value, 'annotation'))
        
        # Pod annotations
        if POD_ANNOTATIONS_KEY in service_config:
            for key, value in service_config[POD_ANNOTATIONS_KEY].items():
                path_str = f"{service_name}.{POD_ANNOTATIONS_KEY}.{key}"
                full_path = [service_name, POD_ANNOTATIONS_KEY, key]
                checks.append((path_str, full_path, value, 'annotation'))
        
        # 3. Nested structure validation (like udrConnectorResources, chfConnectorResources)
        nested_checks = extract_nested_structure_checks(service_name, service_config)
        checks.extend(nested_checks)
    
    return checks


if __name__ == '__main__':
    # Test the function
    checks = generate_validation_checks('yaml/occnp_vzw_ws16_pcf_resources.yaml')
    
    recursive_checks = [c for c in checks if c[3] == 'recursive']
    annotation_checks = [c for c in checks if c[3] == 'annotation']
    nested_checks = [c for c in checks if c[3] == 'nested_resource']
    
    print(f"Total checks: {len(checks)}")
    print(f"  Recursive: {len(recursive_checks)}")
    print(f"  Annotations: {len(annotation_checks)}")
    print(f"  Nested resources: {len(nested_checks)}")
