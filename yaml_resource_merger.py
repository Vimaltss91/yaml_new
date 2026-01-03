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

# Import resource processing functions
from merger.resource_processor import (
    generate_resources_block,
    _process_resource_block,
    _process_individual_resource_fields,
    _is_resource_block
)

# Import service processing functions
from merger.service_processor import process_service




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



# Service processing functions have been moved to merger/service_processor.py
# process_service is now imported from that module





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
