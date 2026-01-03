"""
YAML Resource Merger Package

A professional package for merging YAML resource definitions into values
files while preserving comments, formatting, and structure.

This package provides modular components for:
- Loading YAML files with duplicate key support (file_ops)
- Finding blocks within YAML structures (block_finder)
- Generating YAML content (content_generator)
- Configuration constants (config)

Example:
    >>> from merger.file_ops import load_resources_yaml
    >>> from merger.content_generator import generate_resources_block
    >>> resources = load_resources_yaml('resources.yaml')
"""

__version__ = "2.0.0"
__author__ = "YAML Merger Team"

# Import key functions for easier access
from .file_ops import load_resources_yaml
from .content_generator import (
    generate_resources_block,
    generate_annotations_block,
    insert_annotation_values,
    insert_pod_annotation_values,
    generate_individual_field
)
from .block_finder import (
    find_service_block,
    find_key_block,
    find_annotations_brace,
    find_deployment_annotations,
    find_direct_annotations,
    detect_annotation_style,
    find_array_item_by_name,
    find_pod_annotations_in_item,
    find_insert_position
)

__all__ = [
    # File operations
    'load_resources_yaml',
    # Content generation
    'generate_resources_block',
    'generate_annotations_block',
    'insert_annotation_values',
    'insert_pod_annotation_values',
    'generate_individual_field',
    # Block finding
    'find_service_block',
    'find_key_block',
    'find_annotations_brace',
    'find_deployment_annotations',
    'find_direct_annotations',
    'detect_annotation_style',
    'find_array_item_by_name',
    'find_pod_annotations_in_item',
    'find_insert_position',
]

