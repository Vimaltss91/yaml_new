"""
Service Processing Module for YAML Resource Merger.

This module handles service-level processing operations including:
- Main service processing orchestration (process_service)
- Nested service configuration handling
- Service configuration type detection
"""

from typing import List, Dict, Tuple
from .constants import (
    INDIVIDUAL_RESOURCE_FIELDS,
    RESOURCES_KEY,
    ANNOTATIONS_KEY,
    DEPLOYMENT_KEY,
    CUSTOM_EXTENSION_KEY,
    POD_ANNOTATIONS_KEY,
    SERVICE_INDENT_SIZE,
    NESTED_INDENT_SIZE,
    DEEP_NESTED_INDENT_SIZE
)
from .block_finder import find_service_block, find_key_block, find_insert_position
from .annotation_processor import (
    find_annotations_brace,
    insert_annotation_values,
    generate_annotations_block,
    find_deployment_annotations,
    _process_pcf_annotations,
    _process_direct_annotations,
    _process_pod_annotations,
    process_array_pod_annotations
)
from .resource_processor import (
    _process_resource_block,
    _process_individual_resource_fields,
    _is_resource_block,
    generate_resources_block
)
from .logger import get_logger

logger = get_logger()


# ============================================================================
# SERVICE CONFIGURATION TYPE DETECTION
# ============================================================================

def _is_nested_service_config(value):
    """Check if a value dict represents a nested service configuration.
    
    Args:
        value: Dictionary to check
        
    Returns:
        Boolean indicating if this is a nested service config
    """
    if not isinstance(value, dict):
        return False
    return any(k in value for k in [RESOURCES_KEY, ANNOTATIONS_KEY, DEPLOYMENT_KEY])


# ============================================================================
# NESTED SERVICE CONFIGURATION PROCESSING
# ============================================================================

def _process_nested_service_config(lines, svc_start, svc_end, service_name, key, value, service_indent, base_indent):
    """Process nested service configuration (like nrf-client-nfdiscovery under nrf-client).
    
    Args:
        lines: List of file lines
        svc_start, svc_end: Service block boundaries
        service_name: Name of the parent service
        key: Name of the nested service
        value: Dictionary of nested service configuration
        service_indent: Service indentation level
        base_indent: Base indentation level
        
    Returns:
        Tuple of (modified_lines, change_list)
    """
    changes = []
    nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
    
    if nested_start >= 0:
        # Nested section exists - process its contents
        
        # Process nested resources
        if RESOURCES_KEY in value:
            lines, change = _process_resource_block(
                lines, nested_start, nested_end, RESOURCES_KEY, 
                value[RESOURCES_KEY], service_indent + SERVICE_INDENT_SIZE
            )
            changes.append(f"{service_name}.{key}: {change}")
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
            nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        
        # Process nested annotations
        if ANNOTATIONS_KEY in value:
            ann_line = find_annotations_brace(lines, nested_start, nested_end, service_indent + SERVICE_INDENT_SIZE)
            if ann_line >= 0:
                lines = insert_annotation_values(lines, ann_line, value[ANNOTATIONS_KEY], service_indent + NESTED_INDENT_SIZE)
                changes.append(f"{service_name}.{key}: annotations inserted")
            else:
                insert_pos = nested_end
                while insert_pos > nested_start and not lines[insert_pos - 1].strip():
                    insert_pos -= 1
                new_lines = generate_annotations_block(value[ANNOTATIONS_KEY], service_indent + SERVICE_INDENT_SIZE, use_deployment_wrapper=False)
                lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
                changes.append(f"{service_name}.{key}: annotations added")
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
            nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        
        # Process deeply nested structures (like ndbapp.inframonitor)
        for nested_key, nested_value in value.items():
            if nested_key in [DEPLOYMENT_KEY, ANNOTATIONS_KEY, RESOURCES_KEY]:
                continue
            
            if isinstance(nested_value, dict) and RESOURCES_KEY in nested_value:
                deep_start, deep_end = find_key_block(lines, nested_start, nested_end, nested_key, service_indent + SERVICE_INDENT_SIZE)
                
                if deep_start >= 0:
                    deep_res_start, deep_res_end = find_key_block(lines, deep_start, deep_end, RESOURCES_KEY, service_indent + NESTED_INDENT_SIZE)
                    if deep_res_start >= 0:
                        lines = lines[:deep_res_start] + generate_resources_block(
                            nested_value[RESOURCES_KEY], service_indent + NESTED_INDENT_SIZE
                        ) + lines[deep_res_end:]
                        changes.append(f"{service_name}.{key}.{nested_key}: resources replaced")
                        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
                        nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        
        # Process deployment annotations for nested services FIRST
        # This must be done before individual resource fields to avoid insertion conflicts
        if DEPLOYMENT_KEY in value and CUSTOM_EXTENSION_KEY in value[DEPLOYMENT_KEY]:
            custom_ext = value[DEPLOYMENT_KEY][CUSTOM_EXTENSION_KEY]
            if ANNOTATIONS_KEY in custom_ext:
                annotations = custom_ext[ANNOTATIONS_KEY]
                deploy_ann = find_deployment_annotations(lines, nested_start, nested_end, service_indent + SERVICE_INDENT_SIZE)
                if deploy_ann >= 0:
                    lines = insert_annotation_values(lines, deploy_ann, annotations, service_indent + DEEP_NESTED_INDENT_SIZE)
                    changes.append(f"{service_name}.{key}: {DEPLOYMENT_KEY}.{ANNOTATIONS_KEY} inserted")
                else:
                    insert_pos = nested_end
                    while insert_pos > nested_start and not lines[insert_pos - 1].strip():
                        insert_pos -= 1
                    new_lines = generate_annotations_block(annotations, service_indent + SERVICE_INDENT_SIZE, use_deployment_wrapper=True)
                    lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
                    changes.append(f"{service_name}.{key}: {DEPLOYMENT_KEY}.{ANNOTATIONS_KEY} added")
                svc_start, svc_end = find_service_block(lines, service_name, base_indent)
                nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        #Handle individual resource fields SECOND (after deployment annotations)
        if any(field in value for field in INDIVIDUAL_RESOURCE_FIELDS):
            # Check if deployment annotations are flow-style
            deployment_is_flow_style = False
            if DEPLOYMENT_KEY in value and CUSTOM_EXTENSION_KEY in value[DEPLOYMENT_KEY]:
                custom_ext = value[DEPLOYMENT_KEY][CUSTOM_EXTENSION_KEY]
                if ANNOTATIONS_KEY in custom_ext:
                    deploy_ann = find_deployment_annotations(lines, nested_start, nested_end, service_indent + SERVICE_INDENT_SIZE)
                    if deploy_ann >= 0:
                        ann_line = lines[deploy_ann].strip()
                        if ann_line.startswith(f'{ANNOTATIONS_KEY}:') and '{' in ann_line:
                            deployment_is_flow_style = True
            
            if deployment_is_flow_style:
                # Refresh boundaries to account for the newly inserted deployment annotations
                svc_start, svc_end = find_service_block(lines, service_name, base_indent)
                nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
                
                # For flow-style annotations, find the REAL end of nested service
                # by looking for the next key at the same indentation level (sibling service)
                real_nested_end = svc_end
                for i in range(nested_start + 1, svc_end):
                    line = lines[i]
                    if not line.strip():
                        continue
                    current_indent = len(line) - len(line.lstrip())
                    # If we find a line at the nested service indentation (service_indent) that's not a comment
                    # and ends with ':', it's the next sibling service
                    if current_indent == service_indent and line.strip().endswith(':') and not line.strip().startswith('#'):
                        real_nested_end = i
                        break
                
                # Now insert individual fields just before the real_nested_end
                # Skip backwards past any empty lines
                insert_pos = real_nested_end
                while insert_pos > nested_start and not lines[insert_pos - 1].strip():
                    insert_pos -= 1
                
                # Insert individual fields at this position
                for field in INDIVIDUAL_RESOURCE_FIELDS:
                    if field in value:
                        field_value = value[field]
                        if isinstance(field_value, str):
                            new_line = f"{' ' * (service_indent + SERVICE_INDENT_SIZE)}{field}: '{field_value}'"
                        else:
                            new_line = f"{' ' * (service_indent + SERVICE_INDENT_SIZE)}{field}: {field_value}"
                        lines = lines[:insert_pos] + [new_line] + lines[insert_pos:]
                        insert_pos += 1  # Adjust for the line we just inserted
                        changes.append(f"{service_name}.{key}: {field} added")
            else:
                # Normal processing for non-flow-style
                lines, field_changes = _process_individual_resource_fields(
                    lines, nested_start, nested_end, value, service_indent + SERVICE_INDENT_SIZE, service_name, key,
                    svc_start, svc_end
                )
                changes.extend(field_changes)
            
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    else:
        # Nested section doesn't exist - create it
        insert_pos = find_insert_position(lines, svc_start, svc_end)
        new_lines = [f"{' ' * service_indent}{key}:"]
        
        if RESOURCES_KEY in value:
            new_lines.extend(generate_resources_block(value[RESOURCES_KEY], service_indent + SERVICE_INDENT_SIZE))
        
        if ANNOTATIONS_KEY in value:
            new_lines.extend(generate_annotations_block(value[ANNOTATIONS_KEY], service_indent + SERVICE_INDENT_SIZE, use_deployment_wrapper=False))
        
        if DEPLOYMENT_KEY in value and CUSTOM_EXTENSION_KEY in value[DEPLOYMENT_KEY]:
            custom_ext = value[DEPLOYMENT_KEY][CUSTOM_EXTENSION_KEY]
            if ANNOTATIONS_KEY in custom_ext:
                new_lines.extend(generate_annotations_block(custom_ext[ANNOTATIONS_KEY], service_indent + SERVICE_INDENT_SIZE, use_deployment_wrapper=True))
        
        # Add individual resource fields
        for field in INDIVIDUAL_RESOURCE_FIELDS:
            if field in value:
                field_value = value[field]
                if isinstance(field_value, str):
                    new_lines.append(f"{' ' * (service_indent + SERVICE_INDENT_SIZE)}{field}: '{field_value}'")
                else:
                    new_lines.append(f"{' ' * (service_indent + SERVICE_INDENT_SIZE)}{field}: {field_value}")
        
        lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
        changes.append(f"{service_name}.{key}: section added")
        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    return lines, changes


# ============================================================================
# MAIN SERVICE PROCESSING
# ============================================================================

def process_service(lines, service_name, config, base_indent=0):
    """Process a service - orchestrates all sub-processors.
    
    Args:
        lines: List of file lines
        service_name: Name of the service to process
        config: Dictionary of service configuration
        base_indent: Base indentation level (default: 0)
        
    Returns:
        Tuple of (modified_lines, change_list)
    """
    changes = []
    service_indent = base_indent + SERVICE_INDENT_SIZE
    
    # Find service block
    svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    if svc_start == -1:
        logger.warning(f"Service '{service_name}' not found in values file")
        return lines, [f"{service_name}: NOT FOUND"]
    
    logger.debug(f"Processing service: {service_name} (lines {svc_start}-{svc_end})")
    
    # Process annotations based on style in resources.yaml
    if DEPLOYMENT_KEY in config and CUSTOM_EXTENSION_KEY in config[DEPLOYMENT_KEY]:
        custom_ext = config[DEPLOYMENT_KEY][CUSTOM_EXTENSION_KEY]
        if ANNOTATIONS_KEY in custom_ext:
            lines, change = _process_pcf_annotations(
                lines, svc_start, svc_end, custom_ext[ANNOTATIONS_KEY], 
                service_indent, base_indent, service_name
            )
            changes.append(change)
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    elif ANNOTATIONS_KEY in config:
        lines, change = _process_direct_annotations(
            lines, svc_start, svc_end, config[ANNOTATIONS_KEY], 
            service_indent, base_indent, service_name
        )
        changes.append(change)
        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    elif POD_ANNOTATIONS_KEY in config:
        lines, change = _process_pod_annotations(
            lines, svc_start, svc_end, config[POD_ANNOTATIONS_KEY], 
            service_indent, base_indent, service_name
        )
        changes.append(change)
        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    # Process all other configuration keys
    for key, value in config.items():
        # Skip already-processed annotation keys
        if key in [DEPLOYMENT_KEY, ANNOTATIONS_KEY, POD_ANNOTATIONS_KEY]:
            continue
        
        if isinstance(value, dict):
            if _is_nested_service_config(value):
                # Process nested service configuration
                lines, nested_changes = _process_nested_service_config(
                    lines, svc_start, svc_end, service_name, key, value, 
                    service_indent, base_indent
                )
                changes.extend(nested_changes)
                svc_start, svc_end = find_service_block(lines, service_name, base_indent)
            
            elif _is_resource_block(value):
                # Process resource-like blocks (resources, initSidecarResources, etc.)
                lines, change = _process_resource_block(
                    lines, svc_start, svc_end, key, value, service_indent
                )
                changes.append(f"{service_name}: {change}")
                svc_start, svc_end = find_service_block(lines, service_name, base_indent)
        
        elif isinstance(value, list):
            # Process array items with podAnnotations
            if value and isinstance(value[0], dict) and 'name' in value[0]:
                lines, arr_changes = process_array_pod_annotations(
                    lines, svc_start, svc_end, key, value, service_indent
                )
                changes.extend(arr_changes)
                svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    return lines, changes
