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
    python validate.py <resources.yaml> <values.yaml>

Example:
    python validate.py occnp_vzw_ws16_pcf_resources.yaml occnp_custom_values_pcf.yaml
"""

import yaml
from pathlib import Path
from typing import Dict, Any, List, Tuple
from merger.constants import (
    ANNOTATIONS_KEY,
    DEPLOYMENT_KEY,
    POD_ANNOTATIONS_KEY,
    CUSTOM_EXTENSION_KEY,
    FILE_ENCODING,
    INDIVIDUAL_RESOURCE_FIELDS
)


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
        """Record a passing validation check.
        
        Args:
            path: Dot-notation path to the validated item
            message: Description of the validation result
        """
        self.passed.append((path, message))
        # Track service count
        service = path.split('.')[0]
        if service not in self.service_counts:
            self.service_counts[service] = {
                'passed': 0, 'failed': 0, 'warnings': 0
            }
        self.service_counts[service]['passed'] += 1
    
    def add_fail(self, path: str, message: str) -> None:
        """Record a failing validation check.
        
        Args:
            path: Dot-notation path to the validated item
            message: Description of the validation failure
        """
        self.failed.append((path, message))
        # Track service count
        service = path.split('.')[0]
        if service not in self.service_counts:
            self.service_counts[service] = {
                'passed': 0, 'failed': 0, 'warnings': 0
            }
        self.service_counts[service]['failed'] += 1
    
    def add_warning(self, path: str, message: str) -> None:
        """Record a validation warning.
        
        Args:
            path: Dot-notation path to the validated item
            message: Description of the warning
        """
        self.warnings.append((path, message))
        # Track service count
        service = path.split('.')[0]
        if service not in self.service_counts:
            self.service_counts[service] = {
                'passed': 0, 'failed': 0, 'warnings': 0
            }
        self.service_counts[service]['warnings'] += 1
    
    def print_report(self) -> bool:
        """Print the validation report and return success status.
        
        Returns:
            True if all validations passed (no failures), False otherwise
        """
        print("\n" + "=" * 80)
        print(" VALIDATION REPORT ".center(80, "="))
        print("=" * 80)
        
        if self.passed:
            print(f"\n[PASSED] {len(self.passed)} checks passed:")
            for path, msg in self.passed:
                print(f"  [OK] {path}")
                if msg:
                    print(f"       {msg}")
        
        if self.warnings:
            print(f"\n[WARNINGS] {len(self.warnings)} warnings:")
            for path, msg in self.warnings:
                print(f"  [!] {path}")
                print(f"      {msg}")
        
        if self.failed:
            print(f"\n[FAILED] {len(self.failed)} checks failed:")
            for path, msg in self.failed:
                print(f"  [X] {path}")
                print(f"      {msg}")
        
        print("\n" + "=" * 80)
        print(" PER-SERVICE VALIDATION COUNTS ".center(80, "="))
        print("=" * 80)
        
        # Print per-service counts
        for service in sorted(self.service_counts.keys()):
            counts = self.service_counts[service]
            total = counts['passed'] + counts['failed'] + counts['warnings']
            status = "OK" if counts['failed'] == 0 else "FAILED"
            symbol = "[OK]" if counts['failed'] == 0 else "[X]"
            
            print(f"{symbol} {service}: {total} checks ({counts['passed']} passed", end="")
            if counts['warnings'] > 0:
                print(f", {counts['warnings']} warnings", end="")
            if counts['failed'] > 0:
                print(f", {counts['failed']} FAILED", end="")
            print(")")
        
        print("\n" + "=" * 80)
        print(f" OVERALL SUMMARY: {len(self.passed)} passed, {len(self.warnings)} warnings, {len(self.failed)} failed ".center(80))
        print("=" * 80)
        
        return len(self.failed) == 0


def load_yaml_file(filepath: str) -> Dict[str, Any]:
    """Load YAML file safely.
    
    Args:
        filepath: Path to the YAML file
        
    Returns:
        Dictionary containing parsed YAML content
        
    Raises:
        FileNotFoundError: If file doesn't exist
        yaml.YAMLError: If YAML is invalid
    """
    try:
        with open(filepath, 'r', encoding=FILE_ENCODING) as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"File not found: {filepath}")
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Invalid YAML in {filepath}: {e}")


def get_nested_value(
    data: Dict[str, Any],
    path: str
) -> Tuple[bool, Any]:
    """Get nested value from dict using dot notation.
    
    Args:
        data: Dictionary to search in
        path: Dot-separated path (e.g., 'service.resources.limits')
        
    Returns:
        Tuple of (found, value). found is True if path exists,
        value is the retrieved value or None if not found.
        
    Example:
        >>> data = {'api': {'resources': {'limits': {'cpu': 2}}}}
        >>> found, value = get_nested_value(data, 'api.resources.limits.cpu')
        >>> print(f"Found: {found}, Value: {value}")
        Found: True, Value: 2
    """
    keys = path.split('.')
    value = data
    
    for key in keys:
        if isinstance(value, dict) and key in value:
            value = value[key]
        else:
            return False, None
    
    return True, value


def validate_resource_block(service_name: str, resource_key: str, resource_config: Dict, values: Dict, report: ValidationReport):
    """Validate any resource block (resources, grrecoveryresources, InitContainersResources, etc.)."""
    res_path = f"{service_name}.{resource_key}"
    found, resources = get_nested_value(values, res_path)
    
    if found and isinstance(resources, dict):
        # Validate limits and requests
        if 'limits' in resource_config:
            for key, expected_val in resource_config['limits'].items():
                actual_val = resources.get('limits', {}).get(key)
                if actual_val == expected_val:
                    report.add_pass(f"{res_path}.limits.{key}", f"Value: {actual_val}")
                else:
                    report.add_fail(f"{res_path}.limits.{key}", 
                                  f"Expected: {expected_val}, Got: {actual_val}")
        
        if 'requests' in resource_config:
            for key, expected_val in resource_config['requests'].items():
                actual_val = resources.get('requests', {}).get(key)
                if actual_val == expected_val:
                    report.add_pass(f"{res_path}.requests.{key}", f"Value: {actual_val}")
                else:
                    report.add_fail(f"{res_path}.requests.{key}",
                                  f"Expected: {expected_val}, Got: {actual_val}")
    else:
        report.add_fail(res_path, f"{resource_key} block not found or invalid")


def validate_resources(service_name: str, resource_config: Dict, values: Dict, report: ValidationReport):
    """Validate all resource blocks in a service."""
    # Check if service exists
    found, service_data = get_nested_value(values, service_name)
    if not found:
        report.add_fail(f"{service_name}", "Service not found in values.yaml")
        return
    
    # Check ALL resource-like blocks at this level (anything with limits/requests structure)
    for key, value in resource_config.items():
        if isinstance(value, dict):
            # Check if this is a resource block (has limits or requests)
            if 'limits' in value or 'requests' in value:
                validate_resource_block(service_name, key, value, values, report)
            # Check for individual resource fields (cpuRequest, cpuLimit, memoryRequest, memoryLimit)
            elif any(k in value for k in INDIVIDUAL_RESOURCE_FIELDS):
                # This is a nested service with individual resource fields (nrf-client style)
                # These will be handled by validate_nested_structures
                pass


def validate_annotations(service_name: str, annotations: Dict, values: Dict, report: ValidationReport, ann_type="annotations"):
    """Validate annotations."""
    # Try multiple possible locations for annotations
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
    
    # Validate each annotation
    for key, expected_val in annotations.items():
        actual_val = found_annotations.get(key)
        if actual_val == expected_val:
            report.add_pass(f"{found_path}.{key}", f"Value: {actual_val}")
        elif actual_val is None:
            report.add_fail(f"{found_path}.{key}", f"Missing annotation. Expected: {expected_val}")
        else:
            report.add_warning(f"{found_path}.{key}", 
                             f"Expected: {expected_val}, Got: {actual_val}")


def validate_nested_structures(service_name: str, config: Dict, values: Dict, report: ValidationReport, parent_path=""):
    """Recursively validate nested structures."""
    for key, value in config.items():
        if key in [DEPLOYMENT_KEY, ANNOTATIONS_KEY, POD_ANNOTATIONS_KEY, 'resources']:
            continue
        
        if isinstance(value, dict):
            nested_path = f"{parent_path}.{key}" if parent_path else f"{service_name}.{key}"
            
            # Check if this nested structure exists
            found, nested_data = get_nested_value(values, nested_path)
            if not found:
                report.add_fail(nested_path, "Nested structure not found")
                continue
            
            # Check for individual resource fields (cpuRequest, cpuLimit, etc.)
            individual_fields = INDIVIDUAL_RESOURCE_FIELDS
            for field in individual_fields:
                if field in value:
                    expected_val = value[field]
                    actual_val = nested_data.get(field) if isinstance(nested_data, dict) else None
                    if actual_val == expected_val:
                        report.add_pass(f"{nested_path}.{field}", f"Value: {actual_val}")
                    elif actual_val is None:
                        report.add_fail(f"{nested_path}.{field}", f"Missing. Expected: {expected_val}")
                    else:
                        report.add_fail(f"{nested_path}.{field}", f"Expected: {expected_val}, Got: {actual_val}")
            
            # Check nested resources block
            if 'resources' in value and isinstance(value['resources'], dict):
                res_path = f"{nested_path}.resources"
                found, resources = get_nested_value(values, res_path)
                
                if found and isinstance(resources, dict):
                    res_config = value['resources']
                    
                    if 'limits' in res_config:
                        for rkey, expected_val in res_config['limits'].items():
                            actual_val = resources.get('limits', {}).get(rkey)
                            if actual_val == expected_val:
                                report.add_pass(f"{res_path}.limits.{rkey}", f"Value: {actual_val}")
                            else:
                                report.add_fail(f"{res_path}.limits.{rkey}",
                                              f"Expected: {expected_val}, Got: {actual_val}")
                    
                    if 'requests' in res_config:
                        for rkey, expected_val in res_config['requests'].items():
                            actual_val = resources.get('requests', {}).get(rkey)
                            if actual_val == expected_val:
                                report.add_pass(f"{res_path}.requests.{rkey}", f"Value: {actual_val}")
                            else:
                                report.add_fail(f"{res_path}.requests.{rkey}",
                                              f"Expected: {expected_val}, Got: {actual_val}")
                else:
                    report.add_fail(res_path, "Resources block not found in nested structure")
            
            # Check nested annotations
            if ANNOTATIONS_KEY in value:
                validate_annotations(nested_path.split('.')[0], value[ANNOTATIONS_KEY], 
                                   values, report, f"{'.'.join(nested_path.split('.')[1:])}.{ANNOTATIONS_KEY}")
            
            # Check deployment annotations in nested structures
            if DEPLOYMENT_KEY in value:
                deploy = value[DEPLOYMENT_KEY]
                if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                    # Validate nested deployment annotations
                    ann_path = f"{nested_path}.{DEPLOYMENT_KEY}.{CUSTOM_EXTENSION_KEY}.{ANNOTATIONS_KEY}"
                    found_ann, ann_data = get_nested_value(values, ann_path)
                    if found_ann and isinstance(ann_data, dict):
                        for ann_key, expected_val in deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY].items():
                            actual_val = ann_data.get(ann_key)
                            if actual_val == expected_val:
                                report.add_pass(f"{ann_path}.{ann_key}", f"Value: {actual_val}")
                            elif actual_val is None:
                                report.add_fail(f"{ann_path}.{ann_key}", f"Missing. Expected: {expected_val}")
                            else:
                                report.add_warning(f"{ann_path}.{ann_key}", f"Expected: {expected_val}, Got: {actual_val}")
            
            # Recurse deeper
            validate_nested_structures(service_name, value, values, report, nested_path)


def validate_array_podannotations(service_name: str, array_key: str, items: List, values: Dict, report: ValidationReport):
    """Validate array items with podAnnotations."""
    array_path = f"{service_name}.{array_key}"
    found, array_data = get_nested_value(values, array_path)
    
    if not found or not isinstance(array_data, list):
        report.add_fail(array_path, "Array not found in values.yaml")
        return
    
    # Create a map of items by name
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
        
        # Check podAnnotations
        if POD_ANNOTATIONS_KEY in item:
            if POD_ANNOTATIONS_KEY not in values_item:
                report.add_fail(f"{item_path}.{POD_ANNOTATIONS_KEY}", f"{POD_ANNOTATIONS_KEY} block missing")
                continue
            
            for ann_key, expected_val in item[POD_ANNOTATIONS_KEY].items():
                actual_val = values_item[POD_ANNOTATIONS_KEY].get(ann_key)
                if actual_val == expected_val:
                    report.add_pass(f"{item_path}.{POD_ANNOTATIONS_KEY}.{ann_key}", f"Value: {actual_val}")
                elif actual_val is None:
                    report.add_fail(f"{item_path}.{POD_ANNOTATIONS_KEY}.{ann_key}", 
                                  f"Missing. Expected: {expected_val}")
                else:
                    report.add_warning(f"{item_path}.{POD_ANNOTATIONS_KEY}.{ann_key}",
                                     f"Expected: {expected_val}, Got: {actual_val}")


def main():
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python validate.py <resources.yaml> <values.yaml>")
        print("\nExample:")
        print("  python validate.py occndbtier_vzw_ws16_resources.yaml occndbtier_custom_values-Model-C.yaml")
        sys.exit(1)
    
    resources_file = sys.argv[1]
    values_file = sys.argv[2]
    
    print("=" * 80)
    print(" YAML RESOURCE VALIDATION ".center(80))
    print("=" * 80)
    print(f"\nResources: {resources_file}")
    print(f"Values:    {values_file}")
    
    # Load files
    print("\nLoading files...")
    try:
        resources = load_yaml_file(resources_file)
        values = load_yaml_file(values_file)
    except Exception as e:
        print(f"ERROR loading files: {e}")
        sys.exit(1)
    
    print(f"  Found {len(resources)} services in resources.yaml")
    
    report = ValidationReport()
    
    # Validate each service
    print("\nValidating services...")
    for service_name, service_config in resources.items():
        # Initialize service in counts (even if it has no validatable content)
        if service_name not in report.service_counts:
            report.service_counts[service_name] = {'passed': 0, 'failed': 0, 'warnings': 0}
        
        if service_config is None:
            report.add_warning(service_name, "Service config is empty, skipping")
            continue
        
        print(f"  Checking {service_name}...")
        
        # Always validate resources (this will check for ANY resource-like blocks)
        validate_resources(service_name, service_config, values, report)
        
        # Validate annotations
        if ANNOTATIONS_KEY in service_config:
            validate_annotations(service_name, service_config[ANNOTATIONS_KEY], values, report)
        
        # Validate deployment annotations
        if DEPLOYMENT_KEY in service_config:
            deploy = service_config[DEPLOYMENT_KEY]
            if CUSTOM_EXTENSION_KEY in deploy and ANNOTATIONS_KEY in deploy[CUSTOM_EXTENSION_KEY]:
                validate_annotations(service_name, deploy[CUSTOM_EXTENSION_KEY][ANNOTATIONS_KEY], 
                                   values, report)
        
        # Validate podAnnotations
        if POD_ANNOTATIONS_KEY in service_config:
            validate_annotations(service_name, service_config[POD_ANNOTATIONS_KEY], 
                               values, report, ann_type=POD_ANNOTATIONS_KEY)
        
        # Validate nested structures (like ndbapp.inframonitor)
        validate_nested_structures(service_name, service_config, values, report)
        
        # Validate array items with podAnnotations
        for key, value in service_config.items():
            if isinstance(value, list) and value and isinstance(value[0], dict) and 'name' in value[0]:
                if POD_ANNOTATIONS_KEY in value[0]:
                    validate_array_podannotations(service_name, key, value, values, report)
    
    # Print report
    success = report.print_report()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
