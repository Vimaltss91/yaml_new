#!/usr/bin/env python3
"""
YAML Resource Merger - Main Entry Point

This is the main entry point for the YAML Resource Merger tool. It provides
two modes of operation:

1. Merge-only mode: Merges resources into values file
2. Merge-and-validate mode: Merges resources and then validates the results

Usage:
    # Merge only
    python main.py merge -r resources.yaml -v values.yaml
    
    # Merge and validate
    python main.py merge-validate -r resources.yaml -v values.yaml
    
    # Validate only (standalone)
    python validate.py resources.yaml values.yaml
"""

import argparse
import sys
from typing import List

# Import the merger and validator modules
import yaml_resource_merger
from validation import cli as validation_cli


def merge_only(args: argparse.Namespace) -> int:
    """Run merge operation only.
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    print("=" * 70)
    print("MODE: MERGE ONLY".center(70))
    print("=" * 70)
    
    # Override sys.argv for the merger script
    sys.argv = [
        'yaml_resource_merger.py',
        '-r', args.resources,
        '-v', args.values
    ]
    
    try:
        yaml_resource_merger.main()
        return 0
    except Exception as e:
        print(f"\nError during merge: {e}")
        return 1


def merge_and_validate(args: argparse.Namespace) -> int:
    """Run merge followed by validation.
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    print("=" * 70)
    print("MODE: MERGE AND VALIDATE".center(70))
    print("=" * 70)
    print()
    
    # Step 1: Merge
    print("STEP 1: MERGING RESOURCES".center(70, "-"))
    print()
    
    sys.argv = [
        'yaml_resource_merger.py',
        '-r', args.resources,
        '-v', args.values
    ]
    
    try:
        yaml_resource_merger.main()
    except Exception as e:
        print(f"\nError during merge: {e}")
        return 1
    
    print()
    print("STEP 2: VALIDATING RESULTS".center(70, "-"))
    print()
    
    # Step 2: Validate
    sys.argv = [
        'cli.py',
        '-r', args.resources,
        '-v', args.values
    ]
    
    try:
        validation_cli.main()
        return 0
    except SystemExit as e:
        # validation_cli.main() calls sys.exit, catch it and return the code
        return e.code if e.code is not None else 1
    except Exception as e:
        print(f"\nError during validation: {e}")
        return 1


def main() -> None:
    """Main entry point for the application."""
    parser = argparse.ArgumentParser(
        description='YAML Resource Merger - Merge and validate YAML resources',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Merge only
  python main.py merge -r resources.yaml -v values.yaml
  
  # Merge and validate in one step
  python main.py merge-validate -r resources.yaml -v values.yaml
  
  # Validate only (use validate.py directly)
  python validate.py resources.yaml values.yaml
        """
    )
    
    subparsers = parser.add_subparsers(
        dest='command',
        help='Command to execute',
        required=True
    )
    
    # Merge-only command
    merge_parser = subparsers.add_parser(
        'merge',
        help='Merge resources into values file only'
    )
    merge_parser.add_argument(
        '-r', '--resources',
        required=True,
        help='Path to the resources YAML file'
    )
    merge_parser.add_argument(
        '-v', '--values',
        required=True,
        help='Path to the values YAML file to merge into'
    )
    
    # Merge-and-validate command
    merge_validate_parser = subparsers.add_parser(
        'merge-validate',
        help='Merge resources and then validate the results'
    )
    merge_validate_parser.add_argument(
        '-r', '--resources',
        required=True,
        help='Path to the resources YAML file'
    )
    merge_validate_parser.add_argument(
        '-v', '--values',
        required=True,
        help='Path to the values YAML file to merge into'
    )
    
    args = parser.parse_args()
    
    # Execute the appropriate command
    if args.command == 'merge':
        exit_code = merge_only(args)
    elif args.command == 'merge-validate':
        exit_code = merge_and_validate(args)
    else:
        parser.print_help()
        exit_code = 1
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
