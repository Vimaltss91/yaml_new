"""
Logging Configuration Module.

This module provides a centralized logging setup for the merger application.
It configures the root logger to output to both console and file, with 
formatting options.
"""

import logging
import sys
from typing import Optional

# Constant for the logger name to ensure consistency
LOGGER_NAME = 'yaml_merger'

def setup_logging(
    verbose: bool = False, 
    log_file: Optional[str] = None,
    quiet: bool = False
) -> logging.Logger:
    """Set up the global logger configuration.
    
    Args:
        verbose: If True, set level to DEBUG.
        log_file: Optional path to write logs to a file.
        quiet: If True, set level to WARNING (suppress INFO).
        
    Returns:
        The configured logger instance.
    """
    logger = logging.getLogger(LOGGER_NAME)
    
    # Clear existing handlers to avoid duplicates if called multiple times
    if logger.handlers:
        logger.handlers.clear()
    
    # Set log level
    if verbose:
        level = logging.DEBUG
    elif quiet:
        level = logging.WARNING
    else:
        level = logging.INFO
    
    logger.setLevel(level)
    
    # Create formatters
    # Detailed format for file
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    # Simple format for console (mimicking print but with levels)
    console_formatter = logging.Formatter('%(message)s')
    
    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File Handler (Optional)
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
        
    # Prevent propagation to root logger if it's configured elsewhere
    logger.propagate = False
        
    return logger

def get_logger() -> logging.Logger:
    """Get the configured logger instance.
    
    Returns:
        The main logger instance.
    """
    return logging.getLogger(LOGGER_NAME)
