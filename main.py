#!/usr/bin/env python3
"""
YAML Resource Merger - Main Entry Point

This is the main entry point for the YAML Resource Merger tool. It provides
modes of operation:

1. Merge-only mode: Merges resources into values file
2. Merge-and-validate mode: Merges resources and then validates the results
3. Validate-only mode: Validates resources against a values file

Usage:
    # Merge only
    python main.py merge -r resources.yaml -v values.yaml
    
    # Merge and validate
    python main.py merge-validate -r resources.yaml -v values.yaml
    
    # Validate only
    python main.py validate -r resources.yaml -v values.yaml
"""

import argparse
import sys
from typing import List, Any

# Import the merger and validator modules
import yaml_resource_merger
from validation import cli as validation_cli


def _run_module_main(module: Any, argv: List[str]) -> int:
    """Helper to run a module's main function with specific argv.
    
    Args:
        module: The module object containing a main() function
        argv: List of command-line arguments to simulate
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    original_argv = sys.argv
    sys.argv = argv
    
    try:
        module.main()
        return 0
    except SystemExit as e:
        return e.code if e.code is not None else 1
    except Exception as e:
        print(f"\nError: {e}")
        return 1
    finally:
        sys.argv = original_argv


def _add_common_args(parser: argparse.ArgumentParser, include_output: bool = True) -> None:
    """Add standardized arguments to a parser.
    
    Args:
        parser: The argument parser to add arguments to
        include_output: Whether to include the output file argument
    """
    parser.add_argument(
        '-r', '--resources',
        required=True,
        help='Path to the resources YAML file'
    )
    parser.add_argument(
        '-v', '--values',
        required=True,
        help='Path to the values YAML file'
    )
    
    if include_output:
        parser.add_argument(
            '-o', '--output',
            required=False,
            help='Path to the output file (default: overwrites values file)'
        )


def merge_only(args: argparse.Namespace) -> int:
    """Run merge operation only."""
    print("=" * 70)
    print("MODE: MERGE ONLY".center(70))
    print("=" * 70)
    
    cmd = ['yaml_resource_merger.py', '-r', args.resources, '-v', args.values]
    if args.output:
        cmd.extend(['-o', args.output])
        
    return _run_module_main(yaml_resource_merger, cmd)


def validate_only(args: argparse.Namespace) -> int:
    """Run validation only."""
    print("=" * 70)
    print("MODE: VALIDATE ONLY".center(70))
    print("=" * 70)
    print()
    
    cmd = ['cli.py', '-r', args.resources, '-v', args.values]
    return _run_module_main(validation_cli, cmd)


def merge_and_validate(args: argparse.Namespace) -> int:
    """Run merge followed by validation."""
    print("=" * 70)
    print("MODE: MERGE AND VALIDATE".center(70))
    print("=" * 70)
    print()
    print("STEP 1: MERGING RESOURCES".center(70, "-"))
    print()
    
    # Step 1: Merge
    cmd_merge = ['yaml_resource_merger.py', '-r', args.resources, '-v', args.values]
    if args.output:
        cmd_merge.extend(['-o', args.output])
        
    if _run_module_main(yaml_resource_merger, cmd_merge) != 0:
        return 1
    
    print()
    print("STEP 2: VALIDATING RESULTS".center(70, "-"))
    print()
    
    # Step 2: Validate
    # Validation should run against the output file if provided, otherwise the modified values file
    validation_target = args.output if args.output else args.values
    
    cmd_val = ['cli.py', '-r', args.resources, '-v', validation_target]
    return _run_module_main(validation_cli, cmd_val)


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
  
  # Validate only
  python main.py validate -r resources.yaml -v values.yaml
        """
    )
    
    subparsers = parser.add_subparsers(
        dest='command',
        help='Command to execute',
        required=True
    )
    
    # Merge command
    merge_parser = subparsers.add_parser('merge', help='Merge resources into values file only')
    _add_common_args(merge_parser, include_output=True)
    
    # Merge-and-validate command
    merge_validate_parser = subparsers.add_parser('merge-validate', help='Merge resources and then validate')
    _add_common_args(merge_validate_parser, include_output=True)
    
    # Validate-only command
    validate_parser = subparsers.add_parser('validate', help='Validate resources against values file')
    _add_common_args(validate_parser, include_output=False)
    
    args = parser.parse_args()
    
    handlers = {
        'merge': merge_only,
        'merge-validate': merge_and_validate,
        'validate': validate_only
    }
    
    if args.command in handlers:
        sys.exit(handlers[args.command](args))
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
