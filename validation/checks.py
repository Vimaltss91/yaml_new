"""
Validation Checks Module

Generates validation checks from resources YAML configuration.
"""
import yaml
from typing import List, Tuple, Any, Dict
from merger import (
    ANNOTATIONS_KEY,
    DEPLOYMENT_KEY,
    POD_ANNOTATIONS_KEY,
    CUSTOM_EXTENSION_KEY,
    INDIVIDUAL_RESOURCE_FIELDS,
    RESOURCES_KEY,
    SKIP_KEYS,
    FILE_ENCODING
)

def _build_nested_path_components(service_name: str, parent_path: str, key: str) -> Tuple[str, List]:
    """
    Helper function to build nested path components consistently.
    Follows DRY principle by centralizing path-building logic.
    
    Args:
        service_name: Top-level service name
        parent_path: Parent path string (may be empty)
        key: Current key to append
    
    Returns:
        Tuple of (nested_path_str, path_components_list)
    """
    nested_path = f"{parent_path}.{key}" if parent_path else f"{service_name}.{key}"
    path_components = [service_name]
    if parent_path and '.' in parent_path:
        path_components.extend(parent_path.split('.')[1:])
    path_components.append(key)
    return nested_path, path_components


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
    
    # Skip keys that are handled separately at the top level
    skip_keys = list(SKIP_KEYS)  # Use constants
    
    for key, value in config.items():
        # Skip special keys at the TOP level only
        if key in skip_keys and not parent_path:
            continue
        
        if isinstance(value, dict):
            nested_path, path_base = _build_nested_path_components(service_name, parent_path, key)
            
            # Extract individual resource fields (cpuRequest, cpuLimit, etc.) from this nested structure
            for field in INDIVIDUAL_RESOURCE_FIELDS:
                if field in value and not isinstance(value[field], dict):
                    field_path_str = f"{nested_path}.{field}"
                    field_full_path = path_base + [field]  # Use pre-built path components (DRY)
                    checks.append((field_path_str, field_full_path, value[field], 'nested_resource_field'))
            
            # Extract annotations from THIS nested structure's deployment
            if DEPLOYMENT_KEY in value:
                deploy = value[DEPLOYMENT_KEY]
                if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                    for ann_key, ann_value in deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY].items():
                        ann_path_str = f"{nested_path}.{DEPLOYMENT_KEY}.{CUSTOM_EXTENSION_KEY}.{ANNOTATIONS_KEY}.{ann_key}"
                        ann_full_path = path_base + [DEPLOYMENT_KEY, CUSTOM_EXTENSION_KEY, ANNOTATIONS_KEY, ann_key]  # Use pre-built path (DRY)
                        checks.append((ann_path_str, ann_full_path, ann_value, 'nested_annotation'))
            
            # If this nested dict has a resources block, extract its leaf values
            if RESOURCES_KEY in value and isinstance(value[RESOURCES_KEY], dict):  # Use constant
                for path, leaf_value in get_all_leaf_paths(value[RESOURCES_KEY]):
                    full_path = path_base + [RESOURCES_KEY] + path  # Use pre-built path (DRY)
                    path_str = f"{nested_path}.{RESOURCES_KEY}.{'.'.join(str(p) for p in path)}"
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
    
    with open(resources_file, 'r', encoding=FILE_ENCODING) as f:
        resources = yaml.safe_load(f)
    
    for service_name, service_config in resources.items():
        if service_config is None:
            continue
        
        # 1. Recursive validation (excludes annotations - they're handled separately)
        for path, value in get_all_leaf_paths(service_config):
            full_path = [service_name] + path
            path_str = '.'.join(str(p) for p in full_path)
            
            # Skip annotation paths - handled by specialized validators
            # Build skip patterns from constants
            skip_patterns = [
                f"{DEPLOYMENT_KEY}.{CUSTOM_EXTENSION_KEY}.{ANNOTATIONS_KEY}",
                f"{DEPLOYMENT_KEY}.{ANNOTATIONS_KEY}",
                POD_ANNOTATIONS_KEY
            ]
            if any(pattern in path_str for pattern in skip_patterns):
                continue
            
            # Skip individual resource fields in nested structures (like nrf-client.nrf-client-nfdiscovery.cpuRequest)
            # These are already handled by extract_nested_structure_checks()
            # This prevents duplicate test generation
            if len(path) >= 2 and path[-1] in INDIVIDUAL_RESOURCE_FIELDS:
                # Check if this is a nested structure (not a top-level service resource)
                # By checking if the parent isn't RESOURCES_KEY
                if len(path) >= 2 and path[-2] != RESOURCES_KEY:  # Use constant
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
