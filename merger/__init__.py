"""
YAML Resource Merger Module

This module contains all the components for merging YAML resource files
while preserving comments and formatting.

Components:
    - constants: Configuration constants and magic values
    - file_ops: File operations and backup handling
    - block_finder: Functions for finding blocks in YAML structure
    - content_generator: Functions for generating YAML content
    - config: Configuration management
"""

# Import constants for easy access
from .constants import (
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
    INDIVIDUAL_RESOURCE_FIELDS,
    SERVICE_INDENT_SIZE,
    NESTED_INDENT_SIZE,
    DEPLOYMENT_INDENT_SIZE,
    DEEP_NESTED_INDENT_SIZE,
    RESOURCE_LIMIT_KEYS
)

# Module version
__version__ = '2.0.0'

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
    # Constants
    'NOT_FOUND',
    'DEFAULT_BASE_INDENT',
    'FILE_ENCODING',
    'COMMENT_PREFIX',
    'DEPLOYMENT_KEY',
    'ANNOTATIONS_KEY',
    'POD_ANNOTATIONS_KEY',
    'RESOURCES_KEY',
    'CUSTOM_EXTENSION_KEY',
    'SKIP_KEYS',
    'INDIVIDUAL_RESOURCE_FIELDS',
    'SERVICE_INDENT_SIZE',
    'NESTED_INDENT_SIZE',
    'DEPLOYMENT_INDENT_SIZE',
    'DEEP_NESTED_INDENT_SIZE',
    'RESOURCE_LIMIT_KEYS',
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

