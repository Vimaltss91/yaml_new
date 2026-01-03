"""
Resource Processing Module for YAML Resource Merger.

This module handles all resource-related operations including:
- Generating resource blocks
- Processing resource blocks (resources, initSidecarResources, etc.)
- Processing individual resource fields (cpuRequest, cpuLimit, etc.)
- Identifying resource block structures
"""

import yaml
from typing import List, Dict, Tuple
from .constants import (
    INDIVIDUAL_RESOURCE_FIELDS, 
    SERVICE_INDENT_SIZE,
    RESOURCE_LIMIT_KEYS,
    RESOURCES_KEY
)
from .block_finder import find_key_block
from .logger import get_logger

logger = get_logger()


# ============================================================================
# RESOURCE BLOCK GENERATION
# ============================================================================

def generate_resources_block(resources_dict: Dict, indent: int = SERVICE_INDENT_SIZE, key_name: str = RESOURCES_KEY) -> List[str]:
    """Generate resources block.
    
    Args:
        resources_dict: Dictionary of resource values
        indent: Base indentation level
        key_name: Name of the resource key (default: 'resources')
        
    Returns:
        List of generated lines
    """
    lines = []
    lines.append(' ' * indent + f'{key_name}:')
    
    yaml_str = yaml.dump(resources_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    for line in yaml_str.split('\n'):
        if line:
            lines.append(' ' * (indent + SERVICE_INDENT_SIZE) + line)
    
    return lines


# ============================================================================
# RESOURCE BLOCK PROCESSING
# ============================================================================

def _process_resource_block(lines: List[str], svc_start: int, svc_end: int, 
                           key: str, resources: Dict, indent: int) -> Tuple[List[str], str]:
    """Process a resource block (resources, initSidecarResources, etc.).
    
    Args:
        lines: List of file lines
        svc_start, svc_end: Service block boundaries
        key: Key name (e.g., 'resources', 'initSidecarResources')
        resources: Dictionary of resource values
        indent: Indentation level
        
    Returns:
        Tuple of (modified_lines, change_message)
    """
    # Import here to avoid circular dependency
    from .block_finder import find_key_block, find_insert_position
    
    res_start, res_end = find_key_block(lines, svc_start, svc_end, key, indent)
    
    if res_start >= 0:
        lines = lines[:res_start] + generate_resources_block(resources, indent, key) + lines[res_end:]
        logger.debug(f"{key} block found and replaced at lines {res_start}-{res_end}")
        return lines, f"{key} replaced"
    else:
        insert_pos = find_insert_position(lines, svc_start, svc_end)
        lines = lines[:insert_pos] + generate_resources_block(resources, indent, key) + lines[insert_pos:]
        return lines, f"{key} added"


def _process_individual_resource_fields(lines: List[str], nested_start: int, nested_end: int,
                                       field_dict: Dict, indent: int, 
                                       service_name: str, key: str,
                                       svc_start: int = 0, svc_end: int = None) -> Tuple[List[str], List[str]]:
    """Process individual resource fields (cpuRequest, cpuLimit, memoryRequest, memoryLimit).
    
    Args:
        lines: List of file lines
        nested_start, nested_end: Nested block boundaries
        field_dict: Dictionary containing field values
        indent: Indentation level
        service_name: Name of the service
        key: Key name of the nested section
        svc_start: Service block start (unused, kept for compatibility)
        svc_end: Service block end (unused, kept for compatibility)
        
    Returns:
        Tuple of (modified_lines, change_list)
    """
    changes = []
    for field in INDIVIDUAL_RESOURCE_FIELDS:
        if field in field_dict:
            field_start, field_end = find_key_block(lines, nested_start, nested_end, field, indent)
            field_value = field_dict[field]
            
            if isinstance(field_value, str):
                new_line = f"{' ' * indent}{field}: '{field_value}'"
            else:
                new_line = f"{' ' * indent}{field}: {field_value}"
            
            if field_start >= 0:
                # Replace existing field
                lines = lines[:field_start] + [new_line] + lines[field_end:]
                changes.append(f"{service_name}.{key}: {field} replaced")
            else:
                # Add new field at the end of the nested section
                insert_pos = nested_end
                while insert_pos > nested_start and not lines[insert_pos - 1].strip():
                    insert_pos -= 1
                lines = lines[:insert_pos] + [new_line] + lines[insert_pos:]
                changes.append(f"{service_name}.{key}: {field} added")
            
            # Refresh boundaries after each modification
            nested_start, nested_end = find_key_block(
                lines, 0, len(lines), key, indent - SERVICE_INDENT_SIZE
            ) if nested_start >= 0 else (nested_start, nested_end)
    
    return lines, changes


# ============================================================================
# RESOURCE DETECTION HELPERS
# ============================================================================

def _is_resource_block(value: Dict) -> bool:
    """Check if a value dict represents a resource block.
    
    Args:
        value: Dictionary to check
        
    Returns:
        Boolean indicating if this is a resource block
    """
    if not isinstance(value, dict):
        return False
    return any(k in value for k in RESOURCE_LIMIT_KEYS)
