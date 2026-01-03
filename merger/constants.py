"""
Constants and configuration for YAML Resource Merger.

This module contains all constants used throughout the merger application
to ensure consistency and ease of configuration.
"""

# ============================================================================
# SEARCH RESULT CONSTANTS
# ============================================================================

NOT_FOUND = -1
"""Return value when a block or line is not found"""

# ============================================================================
# INDENTATION CONSTANTS
# ============================================================================

DEFAULT_BASE_INDENT = 0
"""Default base indentation level for services"""

SERVICE_INDENT_SIZE = 2
"""Indentation added for service-level content"""

NESTED_INDENT_SIZE = 4
"""Indentation for nested structures"""

DEPLOYMENT_INDENT_SIZE = 6
"""Indentation for deployment.customExtension content"""

DEEP_NESTED_INDENT_SIZE = 8
"""Indentation for deeply nested structures"""

# ============================================================================
# FILE SETTINGS
# ============================================================================

FILE_ENCODING = 'utf-8'
"""Default file encoding for YAML files"""

COMMENT_PREFIX = '#'
"""Prefix character for YAML comments"""

# ============================================================================
# YAML STRUCTURE KEYS
# ============================================================================

DEPLOYMENT_KEY = 'deployment'
"""Key for deployment configuration"""

ANNOTATIONS_KEY = 'annotations'
"""Key for annotations"""

POD_ANNOTATIONS_KEY = 'podAnnotations'
"""Key for pod annotations"""

RESOURCES_KEY = 'resources'
"""Key for resources"""

CUSTOM_EXTENSION_KEY = 'customExtension'
"""Key for custom extensions in deployment"""

SKIP_KEYS = [DEPLOYMENT_KEY, ANNOTATIONS_KEY, RESOURCES_KEY, 
             POD_ANNOTATIONS_KEY]
"""Keys that are handled specially during processing"""

# ============================================================================
# RESOURCE FIELD NAMES
# ============================================================================

INDIVIDUAL_RESOURCE_FIELDS = [
    'cpuRequest', 'cpuLimit', 'memoryRequest', 'memoryLimit'
]
"""Individual resource field names (nrf-client style configurations)"""

RESOURCE_LIMIT_KEYS = ['limits', 'requests']
"""Keys that indicate a resource block structure"""
