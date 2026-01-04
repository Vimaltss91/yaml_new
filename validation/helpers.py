"""
Helper Functions Module

Provides utility functions for file loading, value checking, and validation helpers.
"""
import yaml
import logging
from typing import Dict, Any, Tuple

# Import constants and report from module
from merger import FILE_ENCODING
from .report import ValidationReport

logger = None

def get_logger():
    """Get the logger instance."""
    global logger
    if logger is None:
        logger = logging.getLogger('yaml_merger')
    return logger


def load_yaml_file(filepath: str) -> Dict[str, Any]:
    """Load YAML file safely."""
    global logger
    if logger is None:
        logger = get_logger()
        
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


def check_expected_value(report: ValidationReport, path: str, expected_val: Any, actual_val: Any, check_type: str = 'Value') -> None:
    """Standardized value checking helper."""
    if actual_val == expected_val:
        report.add_pass(path, f"{check_type}: {actual_val}")
    elif actual_val is None:
        report.add_fail(path, f"Missing. Expected: {expected_val}")
    else:
        report.add_fail(path, f"Expected: {expected_val}, Got: {actual_val}")


def validate_annotation_item(report: ValidationReport, annotation_path: str, annotation_key: str, 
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


def validate_annotations_dict(report: ValidationReport, annotation_path: str, 
                               expected_annotations: Dict, actual_annotations: Dict) -> None:
    """
    Shared helper to validate all annotations in a dictionary.
    Used by validate_annotations, validate_nested_structures, and validate_array_podannotations.
    """
    for ann_key, expected_val in expected_annotations.items():
        actual_val = actual_annotations.get(ann_key)
        validate_annotation_item(report, annotation_path, ann_key, expected_val, actual_val)


def validate_limit_request_values(config: Dict, resources: Dict, path_prefix: str, report: ValidationReport):
    """Validate limits, requests, and target values against configuration."""
    for check_type in ['limits', 'requests']:
        if check_type in config:
            for key, expected_val in config[check_type].items():
                actual_val = resources.get(check_type, {}).get(key)
                check_expected_value(report, f"{path_prefix}.{check_type}.{key}", expected_val, actual_val)
    
    # Validate target block if present
    if 'target' in config:
        for key, expected_val in config['target'].items():
            actual_val = resources.get('target', {}).get(key)
            check_expected_value(report, f"{path_prefix}.target.{key}", expected_val, actual_val)
