
#!/usr/bin/env python3
"""
YAML Resource Validation Script

Compares resources.yaml against values.yaml and reports:
- What was successfully merged
- What is missing
- What has incorrect values
- Detailed comparison for all resources, annotations, and podAnnotations

Can be run standalone or called from main.py as part of merge-validate workflow.

Usage (Standalone):
    python validate.py -r <resources.yaml> -v <values.yaml>

Example:
    python validate.py -r occnp_vzw_ws16_pcf_resources.yaml -v occnp_custom_values_pcf.yaml
"""

import yaml
import argparse
import sys
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple
from merger import (
    ANNOTATIONS_KEY,
    DEPLOYMENT_KEY,
    POD_ANNOTATIONS_KEY,
    CUSTOM_EXTENSION_KEY,
    FILE_ENCODING,
    INDIVIDUAL_RESOURCE_FIELDS,
    RESOURCES_KEY,
    SKIP_KEYS,
    setup_logging,
    get_logger
)

logger = None  # Will be initialized in main

# ============================================================================
# VALIDATION CHECK GENERATION (formerly in validation_checks.py)
# ============================================================================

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

# ============================================================================
# VALIDATION REPORT
# ============================================================================

class ValidationReport:
    """Track validation results and generate comprehensive reports.
    
    Attributes:
        passed: List of (path, message) tuples for passing checks
        failed: List of (path, message) tuples for failing checks
        warnings: List of (path, message) tuples for warnings
        service_counts: Dict tracking counts per service
    """
    
    def __init__(self) -> None:
        """Initialize validation report with empty result lists."""
        self.passed: List[Tuple[str, str]] = []
        self.failed: List[Tuple[str, str]] = []
        self.warnings: List[Tuple[str, str]] = []
        self.service_counts: Dict[str, Dict[str, int]] = {}
    
    def add_pass(self, path: str, message: str) -> None:
        """Record a passing validation check."""
        self.passed.append((path, message))
        self._update_counts(path, 'passed')
    
    def add_fail(self, path: str, message: str) -> None:
        """Record a failing validation check."""
        self.failed.append((path, message))
        self._update_counts(path, 'failed')
    
    def add_warning(self, path: str, message: str) -> None:
        """Record a validation warning."""
        self.warnings.append((path, message))
        self._update_counts(path, 'warnings')
        
    def _update_counts(self, path: str, status: str) -> None:
        """Update service counts helper."""
        service = path.split('.')[0]
        if service not in self.service_counts:
            self.service_counts[service] = {
                'passed': 0, 'failed': 0, 'warnings': 0
            }
        self.service_counts[service][status] += 1
    
    def print_report(self) -> bool:
        """Print the validation report and return success status."""
        # logger.info("\n" + "=" * 80)
        # logger.info(" VALIDATION REPORT ".center(80, "="))
        # logger.info("=" * 80)
        
        if self.passed:
            logger.info(f"\n[PASSED] {len(self.passed)} checks passed:")
            for path, msg in self.passed:
                logger.debug(f"  [OK] {path} - {msg}")
        
        if self.warnings:
            logger.warning(f"\n[WARNINGS] {len(self.warnings)} warnings:")
            for path, msg in self.warnings:
                logger.warning(f"  [!] {path}")
                logger.warning(f"      {msg}")
        
        if self.failed:
            logger.error(f"\n[FAILED] {len(self.failed)} checks failed:")
            for path, msg in self.failed:
                logger.error(f"  [X] {path}")
                logger.error(f"      {msg}")
        
        logger.info("\n" + "=" * 80)
        logger.info(" PER-SERVICE VALIDATION COUNTS ".center(80, "="))
        logger.info("=" * 80)
        
        # Print per-service counts
        for service in sorted(self.service_counts.keys()):
            counts = self.service_counts[service]
            total = counts['passed'] + counts['failed'] + counts['warnings']
            
            # Construct log message
            msg_parts = [f"{service}: {total} checks ({counts['passed']} passed"]
            if counts['warnings'] > 0:
                msg_parts.append(f", {counts['warnings']} warnings")
            if counts['failed'] > 0:
                msg_parts.append(f", {counts['failed']} FAILED")
            msg_parts.append(")")
            
            full_msg = "".join(msg_parts)
            
            if counts['failed'] > 0:
                logger.error(f"[X] {full_msg}")
            elif counts['warnings'] > 0:
                logger.warning(f"[!] {full_msg}")
            else:
                logger.info(f"[OK] {full_msg}")
        
        summary = f" OVERALL SUMMARY: {len(self.passed)} passed, {len(self.warnings)} warnings, {len(self.failed)} failed "
        logger.info("\n" + "=" * 80)
        logger.info(summary.center(80))
        logger.info("=" * 80)
        
        return len(self.failed) == 0


def load_yaml_file(filepath: str) -> Dict[str, Any]:
    """Load YAML file safely."""
    try:
        with open(filepath, 'r', encoding=FILE_ENCODING) as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logger.error(f"File not found: {filepath}")
        raise
    except yaml.YAMLError as e:
        logger.error(f"Invalid YAML in {filepath}: {e}")
        raise


def get_nested_value(data: Dict[str, Any], path: str) -> Tuple[bool, Any]:
    """Get nested value from dict using dot notation."""
    keys = path.split('.')
    value = data
    
    for key in keys:
        if isinstance(value, dict) and key in value:
            value = value[key]
        else:
            return False, None
    
    return True, value


def _check_expected_value(report: ValidationReport, path: str, expected_val: Any, actual_val: Any, check_type: str = 'Value') -> None:
    """Standardized value checking helper."""
    if actual_val == expected_val:
        report.add_pass(path, f"{check_type}: {actual_val}")
    elif actual_val is None:
        report.add_fail(path, f"Missing. Expected: {expected_val}")
    else:
        report.add_fail(path, f"Expected: {expected_val}, Got: {actual_val}")


def _validate_annotation_item(report: ValidationReport, annotation_path: str, annotation_key: str, 
                              expected_val: Any, actual_val: Any) -> None:
    """
    Shared helper to validate a single annotation key-value pair.
    Eliminates repeated annotation validation logic (DRY principle).
    """
    full_path = f"{annotation_path}.{annotation_key}"
    if actual_val == expected_val:
        report.add_pass(full_path, f"Value: {actual_val}")
    elif actual_val is None:
        report.add_fail(full_path, f"Missing. Expected: {expected_val}")
    else:
        report.add_warning(full_path, f"Expected: {expected_val}, Got: {actual_val}")


def _validate_annotations_dict(report: ValidationReport, annotation_path: str, 
                               expected_annotations: Dict, actual_annotations: Dict) -> None:
    """
    Shared helper to validate all annotations in a dictionary.
    Used by validate_annotations, validate_nested_structures, and validate_array_podannotations.
    """
    for ann_key, expected_val in expected_annotations.items():
        actual_val = actual_annotations.get(ann_key)
        _validate_annotation_item(report, annotation_path, ann_key, expected_val, actual_val)

def _validate_limit_request_values(config: Dict, resources: Dict, path_prefix: str, report: ValidationReport):
    """Validate limits, requests, and target values against configuration."""
    for check_type in ['limits', 'requests']:
        if check_type in config:
            for key, expected_val in config[check_type].items():
                actual_val = resources.get(check_type, {}).get(key)
                _check_expected_value(report, f"{path_prefix}.{check_type}.{key}", expected_val, actual_val)
    
    # Validate target block if present
    if 'target' in config:
        for key, expected_val in config['target'].items():
            actual_val = resources.get('target', {}).get(key)
            _check_expected_value(report, f"{path_prefix}.target.{key}", expected_val, actual_val)

def validate_resource_block(service_name: str, resource_key: str, resource_config: Dict, values: Dict, report: ValidationReport):
    """Validate any resource block (resources, grrecoveryresources, InitContainersResources, etc.)."""
    res_path = f"{service_name}.{resource_key}"
    found, resources = get_nested_value(values, res_path)
    
    if found and isinstance(resources, dict):
        _validate_limit_request_values(resource_config, resources, res_path, report)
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
    _validate_annotations_dict(report, found_path, annotations, found_annotations)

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
                    _check_expected_value(report, f"{nested_path}.{field}", expected_val, actual_val)
            
            # Validate resources block if present (use constant)
            if RESOURCES_KEY in value and isinstance(value[RESOURCES_KEY], dict):
                res_path = f"{nested_path}.{RESOURCES_KEY}"
                found, resources = get_nested_value(values, res_path)
                
                if found and isinstance(resources, dict):
                    _validate_limit_request_values(value[RESOURCES_KEY], resources, res_path, report)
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
                        _validate_annotations_dict(report, ann_path, 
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
            _validate_annotations_dict(report, ann_path, 
                                      item[POD_ANNOTATIONS_KEY], values_item[POD_ANNOTATIONS_KEY])


from merger import get_logger

logger = None  # Will be initialized via setup_logging in main or get_logger in validate_merge

# ... (Previous code remains, but logger logic inside main changes)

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
    global logger
    # If logger is already configured (e.g. by main script), use it
    # Otherwise set it up (stand-alone mode)
    if not logger:
        # Check if root logger is configured
        if logging.getLogger().hasHandlers() or logging.getLogger('yaml_merger').hasHandlers():
             logger = get_logger()
        else:
             logger = setup_logging(verbose=verbose, quiet=quiet)
    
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
        
        if ANNOTATIONS_KEY in service_config:
            validate_annotations(service_name, service_config[ANNOTATIONS_KEY], values, report)
        
        if DEPLOYMENT_KEY in service_config:
            deploy = service_config[DEPLOYMENT_KEY]
            if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                validate_annotations(service_name, deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY], 
                                   values, report)
        
        if POD_ANNOTATIONS_KEY in service_config:
            validate_annotations(service_name, service_config[POD_ANNOTATIONS_KEY], 
                               values, report, ann_type=POD_ANNOTATIONS_KEY)
        
        validate_nested_structures(service_name, service_config, values, report)
        
        for key, value in service_config.items():
            if isinstance(value, list) and value and isinstance(value[0], dict) and 'name' in value[0]:
                if POD_ANNOTATIONS_KEY in value[0]:
                    validate_array_podannotations(service_name, key, value, values, report)
    
    schema_valid = validate_schema(values_file)
    
    return report.print_report() and schema_valid


def validate_schema(values_file: str, schema_file: str = 'values_schema.json') -> bool:
    """Run JSON schema validation on the values file."""
    global logger
    if not logger:
        logger = get_logger() if logging.getLogger().hasHandlers() else setup_logging(verbose=False, quiet=False)

    try:
        import jsonschema
        import json
    except ImportError:
        logger.warning("jsonschema library not installed. Skipping schema validation.")
        return True

    if not Path(schema_file).exists():
        logger.warning(f"Schema file {schema_file} not found. Skipping schema validation.")
        return True

    logger.info("-" * 80)
    logger.info(" SCHEMA VALIDATION ".center(80))
    logger.info("-" * 80)

    try:
        with open(schema_file, 'r') as f:
            schema = json.load(f)
        
        values = load_yaml_file(values_file)
        
        jsonschema.validate(instance=values, schema=schema)
        logger.info("[PASSED] Schema validation passed")
        return True
        
    except jsonschema.exceptions.ValidationError as e:
        logger.error(f"[FAILED] Schema validation failed: {e.message}")
        logger.error(f"  Path: {' -> '.join(str(p) for p in e.path)}")
        return False
    except Exception as e:
        logger.error(f"[FAILED] Error during schema validation: {e}")
        return False


def main():
    global logger
    
    parser = argparse.ArgumentParser(description='YAML Resource Validation')
    parser.add_argument('-r', '--resources', required=True, help='Resources YAML file')
    parser.add_argument('-v', '--values', required=True, help='Values YAML file')
    parser.add_argument('--verbose', action='store_true', help='Enable verbose output')
    parser.add_argument('--quiet', action='store_true', help='Suppress info output')
    
    # Check for legacy positional args if argparse fails
    if len(sys.argv) == 3 and not sys.argv[1].startswith('-'):
        sys.argv = [sys.argv[0], '-r', sys.argv[1], '-v', sys.argv[2]]
        
    args = parser.parse_args()
    
    # Stand-alone uses setup_logging
    logger = setup_logging(verbose=args.verbose, quiet=args.quiet)
    
    success = validate_merge(args.resources, args.values)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
