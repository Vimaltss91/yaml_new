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
from merger.logger import setup_logging
from merger.exceptions import MergerError

def main():
    parser = argparse.ArgumentParser(
        description='YAML Resource Merger - Preserves ALL comments and inserts new values without replacing existing content.'
    )
    
    # Logging arguments
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose debug logging'
    )
    parser.add_argument(
        '--quiet',
        action='store_true',
        help='Suppress informational logging'
    )
    parser.add_argument(
        '--log-file',
        dest='log_file',
        help='Path to write logs to'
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
    
    # Setup logging
    logger = setup_logging(verbose=args.verbose, quiet=args.quiet, log_file=args.log_file)
    
    resources_file = args.resources_file
    values_file = args.values_file
    output_file = args.output_file if args.output_file else values_file
    
    logger.info("=" * 70)
    logger.info("YAML Resource Merger (Universal - Both Annotation Styles)".center(70))
    logger.info("=" * 70)
    
    try:
        logger.info(f"Loading {resources_file}...")
        resources = load_resources_yaml(resources_file)
            
        logger.info(f"   Found {len(resources)} service configurations")
        
        logger.info(f"Loading {values_file}...")
        try:
            with open(values_file, 'r', encoding=FILE_ENCODING) as f:
                content = f.read()
        except Exception as e:
            logger.error(f"Error loading values file: {e}")
            sys.exit(1)
            
        lines = content.split('\n')
        original_count = len(lines)
        logger.info(f"   Loaded {original_count} lines")
        
        all_changes = []
        
        logger.info("Processing services...")
        
        for service_name, service_config in resources.items():
            if service_config is None:
                logger.warning(f"   >> {service_name}: empty, skipping")
                continue
            
            # process_service handles all the complexity
            lines, changes = process_service(lines, service_name, service_config, base_indent=DEFAULT_BASE_INDENT)
            
            # Log summary for the service
            if changes:
                change_count = len(changes)
                not_found_count = sum(1 for c in changes if "NOT FOUND" in c)
                success_count = change_count - not_found_count
                
                if not_found_count > 0:
                     logger.info(f"   {service_name}: {success_count} applied, {not_found_count} not found")
                else:
                     logger.info(f"   {service_name}: {success_count} changes applied")
            
            for c in changes:
                if "NOT FOUND" in c:
                    logger.warning(f"   [WARN] {c}")
                else:
                    logger.debug(f"   [OK] {c}")
                all_changes.append(c)
        
        logger.info("Writing output...")
        content = '\n'.join(lines)
        try:
            with open(output_file, 'w', encoding=FILE_ENCODING) as f:
                f.write(content)
        except Exception as e:
            logger.error(f"Error writing output file: {e}")
            sys.exit(1)
            
        new_count = len(lines)
        logger.info(f"   Lines: {original_count} -> {new_count} ({new_count - original_count:+d})")
        
        logger.info("Validating...")
        try:
            yaml.safe_load(content)
            logger.info("   YAML is valid!")
        except yaml.YAMLError as e:
            logger.warning(f"   WARNING: YAML error: {e}")
        
        logger.info("-" * 70)
        logger.info(f"   Total changes: {len(all_changes)}")
        logger.info(f"   Output file: {output_file}")
        logger.info("Done!")
        
    except MergerError as e:
        logger.error(f"Merger failed: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
