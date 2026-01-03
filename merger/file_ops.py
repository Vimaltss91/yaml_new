"""
File Operations module - Handle all file I/O and YAML loading/saving.

This module provides utilities for:
- Loading YAML files with duplicate key support
- Saving YAML files
- Creating backups
"""

from typing import Dict, Any
import shutil
from datetime import datetime
import yaml

from .constants import FILE_ENCODING
from .logger import get_logger
from .exceptions import ResourceLoadError, BackupError, ValuesLoadError

logger = get_logger()


def load_resources_yaml(filepath: str) -> Dict[str, Any]:
    """Load resources.yaml file with duplicate key support.
    
    This function uses a custom YAML loader that handles duplicate keys
    by taking the last occurrence, which is the standard YAML behavior.
    
    Args:
        filepath: Path to the YAML resources file
        
    Returns:
        Dictionary containing the parsed YAML content. Returns empty dict
        if file is empty.
        
    Raises:
        FileNotFoundError: If the specified file does not exist
        PermissionError: If the file cannot be read due to permissions
        yaml.YAMLError: If the file contains invalid YAML syntax
        
    Example:
        >>> resources = load_resources_yaml('resources.yaml')
        >>> print(resources.keys())
        dict_keys(['service1', 'service2'])
    """

    logger.debug(f"Attempting to load resources from: {filepath}")
    
    try:
        with open(filepath, 'r', encoding=FILE_ENCODING) as f:
            content = f.read()
    except FileNotFoundError:
        msg = f"Resources file not found: {filepath}"
        logger.error(msg)
        raise ResourceLoadError(msg)
    except PermissionError:
        msg = f"Permission denied when reading file: {filepath}"
        logger.error(msg)
        raise ResourceLoadError(msg)
    except Exception as e:
        msg = f"Error reading file {filepath}: {str(e)}"
        logger.error(msg)
        raise ResourceLoadError(msg)
    
    class DupLoader(yaml.SafeLoader):
        pass
    
    def construct_mapping(loader, node, deep=False):
        loader.flatten_mapping(node)
        return dict(loader.construct_pairs(node, deep=deep))
    
    DupLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
        construct_mapping
    )
    
    try:
        data = yaml.load(content, Loader=DupLoader) or {}
        logger.debug(f"Successfully loaded {len(data)} items from {filepath}")
        return data
    except yaml.YAMLError as e:
        msg = f"Invalid YAML syntax in {filepath}: {str(e)}"
        logger.error(msg)
        raise ResourceLoadError(msg)


def create_backup(filepath: str) -> str:
    """Create a backup of the specified file.
    
    Args:
        filepath: Path to the file to backup
        
    Returns:
        Path to the backup file
        
    Raises:
        BackupError: If backup creation fails
    """
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = f"{filepath}.backup_{timestamp}"
        shutil.copy2(filepath, backup)
        logger.info(f"Created backup: {backup}")
        return backup
    except Exception as e:
        msg = f"Failed to create backup for {filepath}: {str(e)}"
        logger.error(msg)
        raise BackupError(msg)

