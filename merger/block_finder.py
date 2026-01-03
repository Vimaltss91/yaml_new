"""
Block Finder module - Functions to locate blocks within YAML content.

This module provides utilities for finding:
- Service blocks
- Annotation blocks (deployment style, direct style)
- Resource blocks  
- Array items
- Key blocks
"""

from typing import List, Tuple

from .constants import NOT_FOUND, COMMENT_PREFIX, DEFAULT_BASE_INDENT
from .logger import get_logger

logger = get_logger()


def find_service_block(
    lines: List[str],
    service_name: str,
    base_indent: int = DEFAULT_BASE_INDENT
) -> Tuple[int, int]:
    """Find start and end line indices of a service block.
    
    Args:
        lines: List of file lines
        service_name: Name of the service to find
        base_indent: Base indentation level (default: 0)
        
    Returns:
        Tuple of (start_line, end_line) or (NOT_FOUND, NOT_FOUND) if not found
        
    Example:
        >>> start, end = find_service_block(lines, 'api', 0)
        >>> if start != NOT_FOUND:
        ...     service_lines = lines[start:end]
    """
    indent_str = ' ' * base_indent
    
    start = NOT_FOUND
    for i, line in enumerate(lines):
        if (line.rstrip() == f'{indent_str}{service_name}:' or 
            line.startswith(f'{indent_str}{service_name}: ')):
            start = i
            break
    
    if start == NOT_FOUND:
        logger.debug(f"Service block '{service_name}' not found")
        return NOT_FOUND, NOT_FOUND
    
    end = len(lines)
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if not line.strip():
            continue
        current_indent = len(line) - len(line.lstrip())
        if (current_indent <= base_indent and line.strip() and 
            not line.strip().startswith(COMMENT_PREFIX)):
            end = i
            break
    
    logger.debug(f"Found service '{service_name}' at lines {start}-{end}")
    return start, end


def find_key_block(
    lines: List[str],
    start: int,
    end: int,
    key: str,
    expected_indent: int
) -> Tuple[int, int]:
    """Find a key block (like 'resources:', 'deployment:', etc.) at expected indentation.
    
    Args:
        lines: List of file lines
        start: Start line to search from
        end: End line to search to
        key: Key name to find
        expected_indent: Expected indentation level
        
    Returns:
        Tuple of (start_line, end_line) or (NOT_FOUND, NOT_FOUND) if not found
    """
    key_start = NOT_FOUND
    for i in range(start, end):
        line = lines[i]
        if line.rstrip() == f"{' ' * expected_indent}{key}:":
            actual_indent = len(line) - len(line.lstrip())
            if actual_indent == expected_indent:
                key_start = i
                break
    
    if key_start == NOT_FOUND:
        return NOT_FOUND, NOT_FOUND
    
    key_end = end
    for i in range(key_start + 1, end):
        line = lines[i]
        if not line.strip():
            continue
        current_indent = len(line) - len(line.lstrip())
        if current_indent <= expected_indent and line.strip():
            key_end = i
            break
    
    return key_start, key_end


def find_brace_block(
    lines: List[str], 
    start: int, 
    end: int, 
    expected_indent: int, 
    key: str
) -> int:
    """Find 'key: {' line at the expected indent (Flow Style Mapping).
    
    Args:
        lines: List of file lines
        start: Start line index
        end: End line index
        expected_indent: Expected indentation level
        key: The key to look for
        
    Returns:
        Line index if found, NOT_FOUND otherwise
    """
    for i in range(start + 1, end):
        line = lines[i]
        if f'{key}:' in line and '{' in line:
            actual_indent = len(line) - len(line.lstrip())
            if actual_indent == expected_indent:
                return i
    return NOT_FOUND


def find_array_item_by_name(
    lines: List[str], 
    start: int, 
    end: int, 
    item_name: str, 
    base_indent: int = None
) -> Tuple[int, int, int]:
    """Find an array item with a specific name value (e.g. - name: foo).
    
    Args:
        lines: List of file lines
        start: Start line index
        end: End line index
        item_name: Name of the array item to find
        base_indent: Base indentation level (optional, strictly enforcement if provided)
        
    Returns:
        Tuple of (item_start, item_end, item_indent)
    """
    for i in range(start, end):
        line = lines[i]
        # Look for "- name: <item_name>" pattern
        if f'- name: {item_name}' in line or f"- name: '{item_name}'" in line or f'- name: "{item_name}"' in line:
            
            # Check indent if strictly required
            current_indent = len(line) - len(line.lstrip())
            if base_indent is not None and current_indent != base_indent:
                continue
                
            # Found the item, find its end
            item_start = i
            item_indent = current_indent
            item_end = end
            for j in range(i + 1, end):
                next_line = lines[j]
                if not next_line.strip():
                    continue
                next_indent = len(next_line) - len(next_line.lstrip())
                # Next item in array or end of array
                # (Same logic: if indent is same or less, it's a sibling or parent)
                if next_indent <= item_indent and next_line.strip():
                    item_end = j
                    break
            return item_start, item_end, item_indent
    return NOT_FOUND, NOT_FOUND, NOT_FOUND


def find_insert_position(lines: List[str], svc_start: int, svc_end: int) -> int:
    """Find position to insert new content within a service.
    
    Args:
        lines: List of file lines
        svc_start: Service start line
        svc_end: Service end line
        
    Returns:
        Line number where new content should be inserted
    """
    pos = svc_end
    while pos > svc_start + 1 and not lines[pos - 1].strip():
        pos -= 1
    return pos
