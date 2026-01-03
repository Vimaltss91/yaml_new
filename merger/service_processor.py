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
from .block_finder import find_service_block, find_key_block, find_insert_position, find_brace_block
from .annotation_processor import (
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

def _refresh_nested_indices(lines, service_name, key, base_indent, service_indent):
    """Helper to refresh service and nested block indices after modification."""
    svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
    return svc_start, svc_end, nested_start, nested_end

def _generate_field_line(field, value, indent):
    """Generate a formatted key-value line for a resource field."""
    val_str = f"'{value}'" if isinstance(value, str) else str(value)
    return f"{' ' * indent}{field}: {val_str}"

def _inject_or_append_annotations(lines, start, end, annotations, service_indent, insert_indent, use_deployment_wrapper):
    """Helper to inject or append annotations block."""
    if use_deployment_wrapper:
        ann_line = find_deployment_annotations(lines, start, end, service_indent)
    else:
        ann_line = find_brace_block(lines, start, end, service_indent, key=ANNOTATIONS_KEY)
    
    if ann_line >= 0:
        lines = insert_annotation_values(lines, ann_line, annotations, insert_indent)
        return lines, "inserted"
    else:
        insert_pos = find_insert_position(lines, start, end)
        new_lines = generate_annotations_block(annotations, service_indent, use_deployment_wrapper=use_deployment_wrapper)
        lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
        return lines, "added"

def _process_nested_resources(lines, nested_start, nested_end, value, service_indent):
    """Handle resources block within a nested service."""
    if RESOURCES_KEY in value:
        return _process_resource_block(
            lines, nested_start, nested_end, RESOURCES_KEY, 
            value[RESOURCES_KEY], service_indent + SERVICE_INDENT_SIZE
        )
    return lines, None

def _process_nested_annotations(lines, nested_start, nested_end, value, service_indent):
    """Handle annotations block within a nested service."""
    if ANNOTATIONS_KEY not in value:
        return lines, None

    lines, action = _inject_or_append_annotations(
        lines, nested_start, nested_end, value[ANNOTATIONS_KEY],
        service_indent + SERVICE_INDENT_SIZE,
        service_indent + NESTED_INDENT_SIZE,
        use_deployment_wrapper=False
    )
    return lines, f"annotations {action}"

def _process_deep_nested_items(lines, svc_start, svc_end, nested_start, nested_end, 
                               service_name, key, value, service_indent, base_indent):
    """Handle deeply nested structures (e.g. inframonitor)."""
    changes = []
    current_lines = lines
    
    for nested_key, nested_value in value.items():
        if nested_key in [DEPLOYMENT_KEY, ANNOTATIONS_KEY, RESOURCES_KEY] or not isinstance(nested_value, dict):
            continue
        
        if RESOURCES_KEY in nested_value:
            # Refresh indices before processing each deep item
            svc_start, svc_end, nested_start, nested_end = _refresh_nested_indices(
                current_lines, service_name, key, base_indent, service_indent
            )
            
            deep_start, deep_end = find_key_block(current_lines, nested_start, nested_end, nested_key, service_indent + SERVICE_INDENT_SIZE)
            
            if deep_start >= 0:
                deep_res_start, deep_res_end = find_key_block(current_lines, deep_start, deep_end, RESOURCES_KEY, service_indent + NESTED_INDENT_SIZE)
                if deep_res_start >= 0:
                    current_lines = current_lines[:deep_res_start] + generate_resources_block(
                        nested_value[RESOURCES_KEY], service_indent + NESTED_INDENT_SIZE
                    ) + current_lines[deep_res_end:]
                    changes.append(f"{service_name}.{key}.{nested_key}: resources replaced")

    return current_lines, changes

def _process_deployment_annotations(lines, nested_start, nested_end, value, service_indent):
    """Handle deployment.customExtension.annotations."""
    if DEPLOYMENT_KEY in value and CUSTOM_EXTENSION_KEY in value[DEPLOYMENT_KEY]:
        custom_ext = value[DEPLOYMENT_KEY][CUSTOM_EXTENSION_KEY]
        if ANNOTATIONS_KEY in custom_ext:
            lines, action = _inject_or_append_annotations(
                lines, nested_start, nested_end, custom_ext[ANNOTATIONS_KEY],
                service_indent + SERVICE_INDENT_SIZE,
                service_indent + DEEP_NESTED_INDENT_SIZE,
                use_deployment_wrapper=True
            )
            return lines, f"{DEPLOYMENT_KEY}.{ANNOTATIONS_KEY} {action}"
    return lines, None

def _process_individual_fields(lines, nested_start, nested_end, value, service_indent, service_name, key, svc_end):
    """Handle individual resource fields (cpuRequest, etc.), managing flow-style complexities."""
    if not any(field in value for field in INDIVIDUAL_RESOURCE_FIELDS):
        return lines, []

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
        # Special handling for flow-style: insert before next sibling or block end
        real_nested_end = svc_end
        for i in range(nested_start + 1, svc_end):
            line = lines[i]
            if not line.strip(): continue
            current_indent = len(line) - len(line.lstrip())
            # Found next sibling service
            if current_indent == service_indent and line.strip().endswith(':') and not line.strip().startswith('#'):
                real_nested_end = i
                break
        
        insert_pos = find_insert_position(lines, nested_start, real_nested_end)
        changes = []
        
        for field in INDIVIDUAL_RESOURCE_FIELDS:
            if field in value:
                new_line = _generate_field_line(field, value[field], service_indent + SERVICE_INDENT_SIZE)
                lines.insert(insert_pos, new_line)
                insert_pos += 1
                changes.append(f"{service_name}.{key}: {field} added")
        return lines, changes
    else:
        # Normal processing
        return _process_individual_resource_fields(
            lines, nested_start, nested_end, value, service_indent + SERVICE_INDENT_SIZE, service_name, key
        )

def _create_nested_section(lines, svc_start, svc_end, service_name, key, value, service_indent):
    """Create a new nested service section if it doesn't exist."""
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
    
    for field in INDIVIDUAL_RESOURCE_FIELDS:
        if field in value:
            new_lines.append(_generate_field_line(field, value[field], service_indent + SERVICE_INDENT_SIZE))
    
    lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
    return lines, [f"{service_name}.{key}: section added"]

def _process_nested_service_config(lines, svc_start, svc_end, service_name, key, value, service_indent, base_indent):
    """Process nested service configuration (Refactored Orchestrator)."""
    
    nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
    
    if nested_start < 0:
        return _create_nested_section(lines, svc_start, svc_end, service_name, key, value, service_indent)

    # Process existing nested section
    changes = []
    
    # 1. Resources
    if RESOURCES_KEY in value:
        lines, change = _process_nested_resources(lines, nested_start, nested_end, value, service_indent)
        if change:
            changes.append(f"{service_name}.{key}: {change}")
            svc_start, svc_end, nested_start, nested_end = _refresh_nested_indices(lines, service_name, key, base_indent, service_indent)

    # 2. Direct Annotations
    lines, change = _process_nested_annotations(lines, nested_start, nested_end, value, service_indent)
    if change:
        changes.append(f"{service_name}.{key}: {change}")
        svc_start, svc_end, nested_start, nested_end = _refresh_nested_indices(lines, service_name, key, base_indent, service_indent)

    # 3. Deep Nested Items
    lines, deep_changes = _process_deep_nested_items(lines, svc_start, svc_end, nested_start, nested_end, service_name, key, value, service_indent, base_indent)
    if deep_changes:
        changes.extend(deep_changes)
        svc_start, svc_end, nested_start, nested_end = _refresh_nested_indices(lines, service_name, key, base_indent, service_indent)

    # 4. Deployment Annotations
    lines, change = _process_deployment_annotations(lines, nested_start, nested_end, value, service_indent)
    if change:
        changes.append(f"{service_name}.{key}: {change}")
        svc_start, svc_end, nested_start, nested_end = _refresh_nested_indices(lines, service_name, key, base_indent, service_indent)

    # 5. Individual Fields
    lines, field_changes = _process_individual_fields(lines, nested_start, nested_end, value, service_indent, service_name, key, svc_end)
    if field_changes:
        changes.extend(field_changes)
        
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
                service_indent, service_name
            )
            changes.append(change)
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    elif ANNOTATIONS_KEY in config:
        lines, change = _process_direct_annotations(
            lines, svc_start, svc_end, config[ANNOTATIONS_KEY], 
            service_indent, service_name
        )
        changes.append(change)
        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    elif POD_ANNOTATIONS_KEY in config:
        lines, change = _process_pod_annotations(
            lines, svc_start, svc_end, config[POD_ANNOTATIONS_KEY], 
            service_indent, service_name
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
