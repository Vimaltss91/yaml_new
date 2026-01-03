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
import sys
import yaml

# Import from merger package
from merger.constants import FILE_ENCODING, DEFAULT_BASE_INDENT
from merger.file_ops import load_resources_yaml
from merger.service_processor import process_service

def main():
    parser = argparse.ArgumentParser(
        description='YAML Resource Merger - Preserves ALL comments and inserts new values without replacing existing content.'
    )
    # ... (args parsing unchanged) ...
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
    try:
        resources = load_resources_yaml(resources_file)
    except Exception as e:
        print(f"Error loading resources: {e}")
        sys.exit(1)
        
    print(f"   Found {len(resources)} service configurations")
    
    print(f"\nLoading {values_file}...")
    try:
        with open(values_file, 'r', encoding=FILE_ENCODING) as f:
            content = f.read()
    except Exception as e:
        print(f"Error loading values file: {e}")
        sys.exit(1)
        
    lines = content.split('\n')
    original_count = len(lines)
    print(f"   Loaded {original_count} lines")
    
    # Optional: Create backup
    # from merger.file_ops import create_backup
    # print("\nCreating backup...")
    # backup = create_backup(values_file)
    # print(f"   Backup: {backup}")
    
    all_changes = []
    
    print("\nProcessing services...")
    
    for service_name, service_config in resources.items():
        if service_config is None:
            print(f"   >> {service_name}: empty, skipping")
            continue
        
        # process_service handles all the complexity
        lines, changes = process_service(lines, service_name, service_config, base_indent=DEFAULT_BASE_INDENT)
        for c in changes:
            print(f"   [OK] {c}")
            all_changes.append(c)
    
    print("\nWriting output...")
    content = '\n'.join(lines)
    try:
        with open(output_file, 'w', encoding=FILE_ENCODING) as f:
            f.write(content)
    except Exception as e:
        print(f"Error writing output file: {e}")
        sys.exit(1)
    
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
    print("\nDone!")


if __name__ == "__main__":
    main()
