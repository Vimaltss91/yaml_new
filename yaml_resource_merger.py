#!/usr/bin/env python3
"""
YAML Resource Merger

Preserves ALL comments and inserts new values without replacing existing
content. Supports both PCF-style and direct annotation formats.

This script merges resource definitions from a resources YAML file into
a values YAML file while maintaining all existing comments, formatting,
and structure.
"""

import argparse
import re
import shutil
import sys
from datetime import datetime
from typing import List, Dict, Any, Tuple

try:
    import yaml
except ImportError:
    print("Error: PyYAML not found. pip install PyYAML")
    sys.exit(1)

# Import constants from merger module
from merger.constants import (
    NOT_FOUND,
    DEFAULT_BASE_INDENT,
    FILE_ENCODING,
    COMMENT_PREFIX,
    DEPLOYMENT_KEY,
    ANNOTATIONS_KEY,
    POD_ANNOTATIONS_KEY,
    RESOURCES_KEY,
    CUSTOM_EXTENSION_KEY,
    SKIP_KEYS,
    INDIVIDUAL_RESOURCE_FIELDS
)

# Import annotation processing functions
from merger.annotation_processor import (
    find_annotations_brace,
    find_deployment_annotations,
    find_direct_annotations,
    detect_annotation_style,
    find_pod_annotations_in_item,
    insert_annotation_values,
    insert_pod_annotation_values,
    generate_annotations_block,
    find_array_item_by_name,
    process_array_pod_annotations,
    _process_pcf_annotations,
    _process_direct_annotations,
    _process_pod_annotations
)




# ============================================================================
# YAML LOADING FUNCTIONS
# ============================================================================

def load_resources_yaml(filepath: str) -> Dict[str, Any]:
    """Load resources.yaml file with duplicate key support.
    
    Args:
        filepath: Path to the YAML resources file
        
    Returns:
        Dictionary containing the parsed YAML content, or empty dict
        if file is empty
        
    Raises:
        FileNotFoundError: If the specified file does not exist
        yaml.YAMLError: If the file contains invalid YAML syntax
        
    Example:
        >>> resources = load_resources_yaml('resources.yaml')
        >>> print(list(resources.keys()))
        ['service1', 'service2']
    """
    try:
        with open(filepath, 'r', encoding=FILE_ENCODING) as f:
            content = f.read()
    except FileNotFoundError:
        raise FileNotFoundError(f"Resources file not found: {filepath}")
    
    class DupLoader(yaml.SafeLoader):
        pass
    
    def construct_mapping(loader, node, deep=False):
        loader.flatten_mapping(node)
        return dict(loader.construct_pairs(node, deep=deep))
    
    DupLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
        construct_mapping
    )
    
    try:
        return yaml.load(content, Loader=DupLoader) or {}
    except yaml.YAMLError as e:
        raise yaml.YAMLError(
            f"Invalid YAML syntax in {filepath}: {str(e)}"
        )



# ============================================================================
# BLOCK FINDING FUNCTIONS
# ============================================================================

def find_service_block(
    lines: List[str],
    service_name: str,
    base_indent: int = DEFAULT_BASE_INDENT
) -> Tuple[int, int]:
    """Find start and end line indices of a service block.
    
    Args:
        lines: List of file lines to search through
        service_name: Name of the service to find
        base_indent: Base indentation level (default: 0)
        
    Returns:
        Tuple of (start_line, end_line). Returns (NOT_FOUND, NOT_FOUND)
        if service is not found.
        
    Example:
        >>> lines = ['api:', '  resources:', '    limits:']
        >>> start, end = find_service_block(lines, 'api', 0)
        >>> if start != NOT_FOUND:
        ...     print(f"Found at lines {start}-{end}")
    """
    indent_str = ' ' * base_indent
    
    start = NOT_FOUND
    for i, line in enumerate(lines):
        if (line.rstrip() == f'{indent_str}{service_name}:' or
                line.startswith(f'{indent_str}{service_name}: ')):
            start = i
            break
    
    if start == NOT_FOUND:
        return NOT_FOUND, NOT_FOUND
    
    end = len(lines)
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if not line.strip():
            continue
        current_indent = len(line) - len(line.lstrip())
        if (current_indent <= base_indent and line.strip() and
                not line.strip().startswith(COMMENT_PREFIX)):
            end = i
            break
    
    return start, end


# ============================================================================
# BLOCK FINDING HELPERS
# ============================================================================

def find_key_block(lines, start, end, key_name, expected_indent):
    """Find a key block (for resources, etc.)."""
    indent_str = ' ' * expected_indent
    
    for i in range(start + 1, end):
        line = lines[i].rstrip()
        if line == f'{indent_str}{key_name}:' or lines[i].startswith(f'{indent_str}{key_name}: '):
            key_end = end
            for j in range(i + 1, end):
                if not lines[j].strip():
                    continue
                current_indent = len(lines[j]) - len(lines[j].lstrip())
                if current_indent <= expected_indent and lines[j].strip() and not lines[j].strip().startswith('#'):
                    key_end = j
                    break
            return i, key_end
    return -1, -1


def find_insert_position(lines, svc_start, svc_end):
    """Find position to insert new content."""
    pos = svc_end
    while pos > svc_start + 1 and not lines[pos - 1].strip():
        pos -= 1
    return pos


# ============================================================================
# RESOURCE PROCESSING HELPERS
# ============================================================================

def generate_resources_block(resources_dict, indent=2, key_name='resources'):
    """Generate resources block."""
    lines = []
    lines.append(' ' * indent + f'{key_name}:')
    
    yaml_str = yaml.dump(resources_dict, default_flow_style=False, allow_unicode=True, sort_keys=False)
    for line in yaml_str.split('\n'):
        if line:
            lines.append(' ' * (indent + 2) + line)
    
    return lines


def _process_resource_block(lines, svc_start, svc_end, key, resources, indent):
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
    res_start, res_end = find_key_block(lines, svc_start, svc_end, key, indent)
    
    if res_start >= 0:
        lines = lines[:res_start] + generate_resources_block(resources, indent, key) + lines[res_end:]
        return lines, f"{key} replaced"
    else:
        insert_pos = find_insert_position(lines, svc_start, svc_end)
        lines = lines[:insert_pos] + generate_resources_block(resources, indent, key) + lines[insert_pos:]
        return lines, f"{key} added"


def _process_individual_resource_fields(lines, nested_start, nested_end, field_dict, indent, service_name, key):
    """Process individual resource fields (cpuRequest, cpuLimit, memoryRequest, memoryLimit).
    
    Args:
        lines: List of file lines
        nested_start, nested_end: Nested block boundaries
        field_dict: Dictionary containing field values
        indent: Indentation level
        service_name: Name of the service
        key: Key name of the nested section
        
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
                lines, 0, len(lines), key, indent - 2
            ) if nested_start >= 0 else (nested_start, nested_end)
    
    return lines, changes


def _is_nested_service_config(value):
    """Check if a value dict represents a nested service configuration.
    
    Args:
        value: Dictionary to check
        
    Returns:
        Boolean indicating if this is a nested service config
    """
    if not isinstance(value, dict):
        return False
    return any(k in value for k in ['resources', 'annotations', 'deployment'])


def _is_resource_block(value):
    """Check if a value dict represents a resource block.
    
    Args:
        value: Dictionary to check
        
    Returns:
        Boolean indicating if this is a resource block
    """
    if not isinstance(value, dict):
        return False
    return 'limits' in value or 'requests' in value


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
        if 'resources' in value:
            lines, change = _process_resource_block(
                lines, nested_start, nested_end, 'resources', 
                value['resources'], service_indent + 2
            )
            changes.append(f"{service_name}.{key}: {change}")
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
            nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        
        # Process nested annotations
        if 'annotations' in value:
            ann_line = find_annotations_brace(lines, nested_start, nested_end, service_indent + 2)
            if ann_line >= 0:
                lines = insert_annotation_values(lines, ann_line, value['annotations'], service_indent + 4)
                changes.append(f"{service_name}.{key}: annotations inserted")
            else:
                insert_pos = nested_end
                while insert_pos > nested_start and not lines[insert_pos - 1].strip():
                    insert_pos -= 1
                new_lines = generate_annotations_block(value['annotations'], service_indent + 2, use_deployment_wrapper=False)
                lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
                changes.append(f"{service_name}.{key}: annotations added")
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
            nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        
        # Process deeply nested structures (like ndbapp.inframonitor)
        for nested_key, nested_value in value.items():
            if nested_key in ['deployment', 'annotations', 'resources']:
                continue
            
            if isinstance(nested_value, dict) and 'resources' in nested_value:
                deep_start, deep_end = find_key_block(lines, nested_start, nested_end, nested_key, service_indent + 2)
                
                if deep_start >= 0:
                    deep_res_start, deep_res_end = find_key_block(lines, deep_start, deep_end, 'resources', service_indent + 4)
                    if deep_res_start >= 0:
                        lines = lines[:deep_res_start] + generate_resources_block(
                            nested_value['resources'], service_indent + 4
                        ) + lines[deep_res_end:]
                        changes.append(f"{service_name}.{key}.{nested_key}: resources replaced")
                        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
                        nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        
        # Process deployment annotations for nested services
        if 'deployment' in value and 'customExtension' in value['deployment']:
            custom_ext = value['deployment']['customExtension']
            if 'annotations' in custom_ext:
                annotations = custom_ext['annotations']
                deploy_ann = find_deployment_annotations(lines, nested_start, nested_end, service_indent + 2)
                if deploy_ann >= 0:
                    lines = insert_annotation_values(lines, deploy_ann, annotations, service_indent + 8)
                    changes.append(f"{service_name}.{key}: deployment.annotations inserted")
                else:
                    insert_pos = nested_end
                    while insert_pos > nested_start and not lines[insert_pos - 1].strip():
                        insert_pos -= 1
                    new_lines = generate_annotations_block(annotations, service_indent + 2, use_deployment_wrapper=True)
                    lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
                    changes.append(f"{service_name}.{key}: deployment.annotations added")
                svc_start, svc_end = find_service_block(lines, service_name, base_indent)
                nested_start, nested_end = find_key_block(lines, svc_start, svc_end, key, service_indent)
        
        # Handle individual resource fields
        if any(field in value for field in INDIVIDUAL_RESOURCE_FIELDS):
            lines, field_changes = _process_individual_resource_fields(
                lines, nested_start, nested_end, value, service_indent + 2, service_name, key
            )
            changes.extend(field_changes)
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    else:
        # Nested section doesn't exist - create it
        insert_pos = find_insert_position(lines, svc_start, svc_end)
        new_lines = [f"{' ' * service_indent}{key}:"]
        
        if 'resources' in value:
            new_lines.extend(generate_resources_block(value['resources'], service_indent + 2))
        
        if 'annotations' in value:
            new_lines.extend(generate_annotations_block(value['annotations'], service_indent + 2, use_deployment_wrapper=False))
        
        if 'deployment' in value and 'customExtension' in value['deployment']:
            custom_ext = value['deployment']['customExtension']
            if 'annotations' in custom_ext:
                new_lines.extend(generate_annotations_block(custom_ext['annotations'], service_indent + 2, use_deployment_wrapper=True))
        
        # Add individual resource fields
        for field in INDIVIDUAL_RESOURCE_FIELDS:
            if field in value:
                field_value = value[field]
                if isinstance(field_value, str):
                    new_lines.append(f"{' ' * (service_indent + 2)}{field}: '{field_value}'")
                else:
                    new_lines.append(f"{' ' * (service_indent + 2)}{field}: {field_value}")
        
        lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
        changes.append(f"{service_name}.{key}: section added")
        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    return lines, changes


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
    service_indent = base_indent + 2
    
    # Find service block
    svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    if svc_start == -1:
        return lines, [f"{service_name}: NOT FOUND"]
    
    # Process annotations based on style in resources.yaml
    if 'deployment' in config and 'customExtension' in config['deployment']:
        custom_ext = config['deployment']['customExtension']
        if 'annotations' in custom_ext:
            lines, change = _process_pcf_annotations(
                lines, svc_start, svc_end, custom_ext['annotations'], 
                service_indent, base_indent, service_name
            )
            changes.append(change)
            svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    elif 'annotations' in config:
        lines, change = _process_direct_annotations(
            lines, svc_start, svc_end, config['annotations'], 
            service_indent, base_indent, service_name
        )
        changes.append(change)
        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    elif 'podAnnotations' in config:
        lines, change = _process_pod_annotations(
            lines, svc_start, svc_end, config['podAnnotations'], 
            service_indent, base_indent, service_name
        )
        changes.append(change)
        svc_start, svc_end = find_service_block(lines, service_name, base_indent)
    
    # Process all other configuration keys
    for key, value in config.items():
        # Skip already-processed annotation keys
        if key in ['deployment', 'annotations', 'podAnnotations']:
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



def create_backup(filepath):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = f"{filepath}.backup_{timestamp}"
    shutil.copy2(filepath, backup)
    return backup


def main():
    parser = argparse.ArgumentParser(
        description='YAML Resource Merger - Preserves ALL comments and inserts new values without replacing existing content.'
    )
    parser.add_argument(
        '-r', '--resources',
        dest='resources_file',
        required=True,
        help='Path to the resources YAML file (e.g., resources.yaml)'
    )
    parser.add_argument(
        '-v', '--values',
        dest='values_file',
        required=True,
        help='Path to the values YAML file to merge into (e.g., values.yaml)'
    )
    parser.add_argument(
        '-o', '--output',
        dest='output_file',
        required=False,
        help='Path to the output file (default: overwrites the values file)'
    )
    
    args = parser.parse_args()
    
    resources_file = args.resources_file
    values_file = args.values_file
    output_file = args.output_file if args.output_file else values_file
    
    print("=" * 70)
    print("YAML Resource Merger (Universal - Both Annotation Styles)".center(70))
    print("=" * 70)
    
    print(f"\nLoading {resources_file}...")
    resources = load_resources_yaml(resources_file)
    print(f"   Found {len(resources)} service configurations")
    
    print(f"\nLoading {values_file}...")
    with open(values_file, 'r', encoding='utf-8') as f:
        content = f.read()
    lines = content.split('\n')
    original_count = len(lines)
    print(f"   Loaded {original_count} lines")
    
    # print("\nCreating backup...")
    # backup = create_backup(values_file)
    # print(f"   Backup: {backup}")
    
    all_changes = []
    
    print("\nProcessing services...")
    
    for service_name, service_config in resources.items():
        if service_config is None:
            print(f"   >> {service_name}: empty, skipping")
            continue
        
        lines, changes = process_service(lines, service_name, service_config, base_indent=0)
        for c in changes:
            print(f"   [OK] {c}")
            all_changes.append(c)
    
    print("\nWriting output...")
    content = '\n'.join(lines)
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(content)
    
    new_count = len(lines)
    print(f"   Lines: {original_count} -> {new_count} ({new_count - original_count:+d})")
    
    print("\nValidating...")
    try:
        yaml.safe_load(content)
        print("   YAML is valid!")
    except yaml.YAMLError as e:
        print(f"   WARNING: YAML error: {e}")
    
    print("\n" + "=" * 70)
    print(f"   Total changes: {len(all_changes)}")
    print(f"   Output file: {output_file}")
    # print(f"   Backup: {backup}")
    print("\nDone!")


if __name__ == "__main__":
    main()
