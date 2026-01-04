"""
Validation Logic Module

Contains the core validation logic for resources, annotations, and nested structures.
"""
from typing import Dict, Any, List
from merger import (
    ANNOTATIONS_KEY,
    DEPLOYMENT_KEY,
    POD_ANNOTATIONS_KEY,
    CUSTOM_EXTENSION_KEY,
    INDIVIDUAL_RESOURCE_FIELDS,
    RESOURCES_KEY,
    SKIP_KEYS
)
from .report import ValidationReport, get_logger
from .helpers import (
    get_nested_value,
    check_expected_value,
    validate_annotations_dict,
    validate_limit_request_values,
    load_yaml_file
)
from .checks import get_all_leaf_paths

logger = None

def validate_resource_block(service_name: str, resource_key: str, resource_config: Dict, values: Dict, report: ValidationReport):
    """Validate any resource block (resources, grrecoveryresources, InitContainersResources, etc.)."""
    res_path = f"{service_name}.{resource_key}"
    found, resources = get_nested_value(values, res_path)
    
    if found and isinstance(resources, dict):
        validate_limit_request_values(resource_config, resources, res_path, report)
    else:
        report.add_fail(res_path, f"{resource_key} block not found or invalid")

def validate_resources(service_name: str, resource_config: Dict, values: Dict, report: ValidationReport):
    """Validate all resource blocks in a service."""
    found, service_data = get_nested_value(values, service_name)
    if not found:
        report.add_fail(f"{service_name}", "Service not found in values.yaml")
        return
    
    for key, value in resource_config.items():
        if isinstance(value, dict):
            if 'limits' in value or 'requests' in value or 'target' in value:
                validate_resource_block(service_name, key, value, values, report)

def validate_annotations(service_name: str, annotations: Dict, values: Dict, report: ValidationReport, ann_type="annotations"):
    """Validate annotations."""
    possible_paths = [
        f"{service_name}.{ann_type}",
        f"{service_name}.{DEPLOYMENT_KEY}.{CUSTOM_EXTENSION_KEY}.{ANNOTATIONS_KEY}",
        f"{service_name}.pod.{ANNOTATIONS_KEY}"
    ]
    
    found_annotations = None
    found_path = None
    
    for check_path in possible_paths:
        found, ann_data = get_nested_value(values, check_path)
        if found and isinstance(ann_data, dict):
            found_annotations = ann_data
            found_path = check_path
            break
    
    if not found_annotations:
        report.add_fail(f"{service_name}.{ann_type}", f"{ann_type.capitalize()} block not found")
        return
    
    # Use shared helper function (DRY)
    validate_annotations_dict(report, found_path, annotations, found_annotations)

def validate_nested_structures(service_name: str, config: Dict, values: Dict, report: ValidationReport, parent_path=""):
    """Recursively validate nested structures."""
    # Use constant for skip keys (DRY)
    skip_keys = list(SKIP_KEYS)
    
    for key, value in config.items():
        if key in skip_keys:
            continue
        
        if isinstance(value, dict):
            nested_path = f"{parent_path}.{key}" if parent_path else f"{service_name}.{key}"
            
            found, nested_data = get_nested_value(values, nested_path)
            if not found:
                report.add_fail(nested_path, "Nested structure not found")
                continue
            
            for field in INDIVIDUAL_RESOURCE_FIELDS:
                if field in value:
                    expected_val = value[field]
                    actual_val = nested_data.get(field) if isinstance(nested_data, dict) else None
                    check_expected_value(report, f"{nested_path}.{field}", expected_val, actual_val)
            
            # Validate resources block if present (use constant)
            if RESOURCES_KEY in value and isinstance(value[RESOURCES_KEY], dict):
                res_path = f"{nested_path}.{RESOURCES_KEY}"
                found, resources = get_nested_value(values, res_path)
                
                if found and isinstance(resources, dict):
                    validate_limit_request_values(value[RESOURCES_KEY], resources, res_path, report)
                else:
                    report.add_fail(res_path, "Resources block not found in nested structure")
            
            if ANNOTATIONS_KEY in value:
                validate_annotations(nested_path.split('.')[0], value[ANNOTATIONS_KEY], 
                                   values, report, f"{'.'.join(nested_path.split('.')[1:])}.{ANNOTATIONS_KEY}")
            
            # Validate deployment annotations (use shared helper - DRY)
            if DEPLOYMENT_KEY in value:
                deploy = value[DEPLOYMENT_KEY]
                if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                    ann_path = f"{nested_path}.{DEPLOYMENT_KEY}.{CUSTOM_EXTENSION_KEY}.{ANNOTATIONS_KEY}"
                    found_ann, ann_data = get_nested_value(values, ann_path)
                    if found_ann and isinstance(ann_data, dict):
                        validate_annotations_dict(report, ann_path, 
                                                  deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY], ann_data)
            
            validate_nested_structures(service_name, value, values, report, nested_path)


def validate_array_podannotations(service_name: str, array_key: str, items: List, values: Dict, report: ValidationReport):
    """Validate array items with podAnnotations."""
    array_path = f"{service_name}.{array_key}"
    found, array_data = get_nested_value(values, array_path)
    
    if not found or not isinstance(array_data, list):
        report.add_fail(array_path, "Array not found in values.yaml")
        return
    
    values_items = {item.get('name'): item for item in array_data if isinstance(item, dict) and 'name' in item}
    
    for item in items:
        if not isinstance(item, dict) or 'name' not in item:
            continue
        
        item_name = item['name']
        item_path = f"{array_path}[{item_name}]"
        
        if item_name not in values_items:
            report.add_fail(item_path, "Item not found in values.yaml")
            continue
        
        values_item = values_items[item_name]
        
        if POD_ANNOTATIONS_KEY in item:
            if POD_ANNOTATIONS_KEY not in values_item:
                report.add_fail(f"{item_path}.{POD_ANNOTATIONS_KEY}", f"{POD_ANNOTATIONS_KEY} block missing")
                continue
            
            # Use shared helper function (DRY)
            ann_path = f"{item_path}.{POD_ANNOTATIONS_KEY}"
            validate_annotations_dict(report, ann_path, 
                                      item[POD_ANNOTATIONS_KEY], values_item[POD_ANNOTATIONS_KEY])


def validate_merge(resources_file: str, values_file: str, verbose: bool = False, quiet: bool = False) -> bool:
    """Run validation logic programmatically.
    
    Args:
        resources_file: Path to resources YAML
        values_file: Path to values YAML
        verbose: Enable detailed logging
        quiet: Suppress info logging
        
    Returns:
        True if validation passed, False otherwise
    """
    logger = get_logger()
    
    logger.info("=" * 80)
    logger.info(" YAML RESOURCE VALIDATION ".center(80))
    logger.info("=" * 80)
    logger.info(f"Resources: {resources_file}")
    logger.info(f"Values:    {values_file}")
    
    try:
        resources = load_yaml_file(resources_file)
        values = load_yaml_file(values_file)
    except Exception:
        # Error already logged by load_yaml_file
        return False
    
    logger.info(f"  Found {len(resources)} services in resources.yaml")
    
    report = ValidationReport()
    
    logger.info("Validating services...")
    for service_name, service_config in resources.items():
        if service_name not in report.service_counts:
            report.service_counts[service_name] = {'passed': 0, 'failed': 0, 'warnings': 0}
        
        if service_config is None:
            report.add_warning(service_name, "Service config is empty, skipping")
            continue
        
        logger.debug(f"  Checking {service_name}...")
        
        validate_resources(service_name, service_config, values, report)
        
        # Additional specialized validation for annotations that get restructured during merge
        if ANNOTATIONS_KEY in service_config:
            validate_annotations(service_name, service_config[ANNOTATIONS_KEY], values, report)
        
        if DEPLOYMENT_KEY in service_config:
            deploy = service_config[DEPLOYMENT_KEY]
            if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                validate_annotations(service_name, deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY], values, report, "deployment annotations")
        
        if POD_ANNOTATIONS_KEY in service_config:
             validate_annotations(service_name, service_config[POD_ANNOTATIONS_KEY], values, report, POD_ANNOTATIONS_KEY)
             
        # Validate array items with podAnnotations (e.g. ephemeral-storage)
        for key, value in service_config.items():
            if isinstance(value, list):
                validate_array_podannotations(service_name, key, value, values, report)

        validate_nested_structures(service_name, service_config, values, report)
        
    return report.print_report()


def validate_schema(values_file: str, schema_file: str = 'values_schema.json') -> bool:
    """Run JSON schema validation on the values file."""
    logger = get_logger()

    try:
        import jsonschema
        import json
    except ImportError:
        logger.error("jsonschema is required for schema validation but not installed")
        return False

    logger.info("-" * 40)
    logger.info(f"Schema Validation: {schema_file}")
    
    try:
        # Load values (YAML is compatible with JSON)
        values = load_yaml_file(values_file)
        
        # Load schema
        with open(schema_file, 'r', encoding='utf-8') as f:
            schema = json.load(f)
            
        jsonschema.validate(instance=values, schema=schema)
        
        logger.info("[OK] Schema validation passed")
        return True
        
    except FileNotFoundError as e:
        logger.error(f"Schema validation skipped: {e}")
        return False
    except jsonschema.exceptions.ValidationError as e:
        logger.error(f"[X] Schema validation failed: {e.message}")
        path = " -> ".join(str(p) for p in e.path)
        logger.error(f"    Path: {path}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error during schema validation: {e}")
        return False
