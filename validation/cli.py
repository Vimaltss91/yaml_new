"""
Validation CLI Module

Command-line interface for the validation tool.
"""
import argparse
import sys
from merger import setup_logging
from .validators import validate_merge

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='YAML Resource Validator')
    parser.add_argument('-r', '--resources', required=True, help='Path to resources.yaml')
    parser.add_argument('-v', '--values', required=True, help='Path to values.yaml')
    parser.add_argument('--verbose', action='store_true', help='Enable verbose logging')
    parser.add_argument('--quiet', action='store_true', help='Suppress info logging')
    
    args = parser.parse_args()
    
    setup_logging(verbose=args.verbose, quiet=args.quiet)
    
    success = validate_merge(args.resources, args.values, verbose=args.verbose, quiet=args.quiet)
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
