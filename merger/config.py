"""
Configuration module - All constants and settings for the YAML merger.

This module centralizes all configuration values, making it easy to modify
settings in one place.
"""

from typing import List

# ============================================================================
# INDENTATION SETTINGS
# ============================================================================

DEFAULT_BASE_INDENT = 0
"""Default base indentation level for services"""

INDENT_SIZE = 2
"""Number of spaces per indentation level"""


# ============================================================================
# KEYS TO SKIP DURING PROCESSING
# ============================================================================

SKIP_KEYS: List[str] = [
    'deployment',
    'annotations', 
    'resources',
    'podAnnotations'
]
"""Keys that are handled specially and should be skipped in generic processing"""


# ============================================================================
# RESOURCE FIELD NAMES
# ============================================================================

INDIVIDUAL_RESOURCE_FIELDS: List[str] = [
    'cpuRequest',
    'cpuLimit',
    'memoryRequest',
    'memoryLimit'
]
"""Individual resource field names (used in nrf-client style configurations)"""


# ============================================================================
# BLOCK IDENTIFIERS
# ============================================================================

ANNOTATIONS_KEY = 'annotations'
"""Key name for annotations blocks"""

POD_ANNOTATIONS_KEY = 'podAnnotations'
"""Key name for pod annotations blocks"""

RESOURCES_KEY = 'resources'
"""Key name for resources blocks"""

DEPLOYMENT_KEY = 'deployment'
"""Key name for deployment blocks"""

CUSTOM_EXTENSION_KEY = 'customExtension'
"""Key name for custom extension blocks"""


# ============================================================================
# YAML STRUCTURE KEYS
# ============================================================================

LIMITS_KEY = 'limits'
"""Key name for resource limits"""

REQUESTS_KEY = 'requests'
"""Key name for resource requests"""


# ============================================================================
# FILE OPERATIONS
# ============================================================================

FILE_ENCODING = 'utf-8'
"""Default file encoding for YAML files"""

BACKUP_SUFFIX_FORMAT = '.backup_%Y%m%d_%H%M%S'
"""Format string for backup file suffixes"""


# ============================================================================
# LINE MARKERS
# ============================================================================

NOT_FOUND = -1
"""Return value when a block or line is not found"""

COMMENT_PREFIX = '#'
"""Prefix character for YAML comments"""
