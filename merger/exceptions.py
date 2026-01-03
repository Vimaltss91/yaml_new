"""
Custom Exceptions for YAML Merger.

This module defines specific exception types for the application to allow
for more granular error handling and reporting.
"""

class MergerError(Exception):
    """Base exception class for all merger-related errors."""
    pass

class ResourceLoadError(MergerError):
    """Raised when the resources YAML file cannot be loaded or parsed."""
    pass

class ValuesLoadError(MergerError):
    """Raised when the values YAML file cannot be loaded or parsed."""
    pass

class ProcessingError(MergerError):
    """Raised when an error occurs during the processing of a service."""
    pass

class ValidationError(MergerError):
    """Raised when validation of the output fails."""
    pass

class BackupError(MergerError):
    """Raised when file backup creation fails."""
    pass
