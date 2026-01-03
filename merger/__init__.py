"""
YAML Resource Merger Module

This module contains all the components for merging YAML resource files
while preserving comments and formatting.

Components:
    - constants: Configuration constants and magic values
    - file_ops: File operations and backup handling
    - block_finder: Functions for finding blocks in YAML structure
    - logger: Centralized logging configuration
    - exceptions: Custom exception classes
    - service_processor: Main service processing logic
    - resource_processor: Resource block handling
    - annotation_processor: Annotation handling
"""

# Import constants directly
from .constants import (
    DEFAULT_BASE_INDENT,
    FILE_ENCODING,
    DEPLOYMENT_KEY,
    ANNOTATIONS_KEY,
    POD_ANNOTATIONS_KEY,
    CUSTOM_EXTENSION_KEY,
    INDIVIDUAL_RESOURCE_FIELDS
)

# Module version
__version__ = '2.1.0'

# Import key functions and classes for easier access
from .file_ops import load_resources_yaml, create_backup
from .service_processor import process_service
from .logger import setup_logging, get_logger
from .exceptions import (
    MergerError, 
    ResourceLoadError, 
    ValuesLoadError, 
    BackupError
)

__all__ = [
    # Constants (Used by external scripts)
    'DEFAULT_BASE_INDENT',
    'FILE_ENCODING',
    'DEPLOYMENT_KEY',
    'ANNOTATIONS_KEY',
    'POD_ANNOTATIONS_KEY',
    'CUSTOM_EXTENSION_KEY',
    'INDIVIDUAL_RESOURCE_FIELDS',
    # File operations
    'load_resources_yaml',
    'create_backup',
    # Service processing
    'process_service',
    # Logging
    'setup_logging',
    'get_logger',
    # Exceptions
    'MergerError',
    'ResourceLoadError',
    'ValuesLoadError',
    'BackupError'
]
