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

from .config import NOT_FOUND, COMMENT_PREFIX, DEFAULT_BASE_INDENT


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


def find_annotations_brace(
    lines: List[str],
    start: int,
    end: int,
    expected_indent: int
) -> int:
    """Find annotations: { line at the expected indent.
    
    Args:
        lines: List of file lines
        start: Start line to search from
        end: End line to search to
        expected_indent: Expected indentation level
        
    Returns:
        Line number if found, NOT_FOUND otherwise
    """
    for i in range(start, end):
        line = lines[i]
        if 'annotations:' in line and '{' in line:
            actual_indent = len(line) - len(line.lstrip())
            if actual_indent == expected_indent:
                return i
    return NOT_FOUND


def find_deployment_annotations(
    lines: List[str],
    start: int,
    end: int,
    service_indent: int
) -> int:
    """Find deployment.customExtension.annotations block (PCF style).
    
    Args:
        lines: List of file lines
        start: Start line to search from
        end: End line to search to
        service_indent: Service-level indentation
        
    Returns:
        Line number if found, NOT_FOUND otherwise
    """
    deploy_indent = service_indent
    for i in range(start, end):
        if lines[i].rstrip() == f"{' ' * deploy_indent}deployment:":
            # Found deployment, now find annotations within it
            for j in range(i + 1, end):
                line = lines[j]
                if 'annotations:' in line and '{' in line:
                    return j
                # Stop if we hit something at deployment's indent
                if line.strip() and len(line) - len(line.lstrip()) <= deploy_indent:
                    if not line.strip().startswith(COMMENT_PREFIX):
                        break
            break
    return NOT_FOUND


def find_direct_annotations(
    lines: List[str],
    start: int,
    end: int,
    service_indent: int
) -> int:
    """Find direct annotations: { block at service level.
    
    Args:
        lines: List of file lines
        start: Start line to search from
        end: End line to search to
        service_indent: Service-level indentation
        
    Returns:
        Line number if found, NOT_FOUND otherwise
    """
    for i in range(start + 1, end):
        line = lines[i]
        if 'annotations:' in line and '{' in line:
            actual_indent = len(line) - len(line.lstrip())
            if actual_indent == service_indent:
                return i
    return NOT_FOUND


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


def detect_annotation_style(
    lines: List[str],
    svc_start: int,
    svc_end: int,
    service_indent: int
) -> Tuple[str, int]:
    """Detect if the file uses deployment.customExtension.annotations or direct annotations.
    
    Args:
        lines: List of file lines
        svc_start: Service start line
        svc_end: Service end line
        service_indent: Service indentation level
        
    Returns:
        Tuple of (style_name, line_number) where style is 'deployment', 'direct', or None
    """
    # Check for deployment.customExtension.annotations style
    deploy_ann = find_deployment_annotations(lines, svc_start, svc_end, service_indent)
    if deploy_ann >= 0:
        return 'deployment', deploy_ann
    
    # Check for direct annotations style
    direct_ann = find_direct_annotations(lines, svc_start, svc_end, service_indent)
    if direct_ann >= 0:
        return 'direct', direct_ann
    
    return None, NOT_FOUND


def find_array_item_by_name(
    lines: List[str],
    start: int,
    end: int,
    item_name: str,
    base_indent: int
) -> Tuple[int, int, int]:
    """Find an array item with a specific name value.
    
    Args:
        lines: List of file lines
        start: Start line to search from
        end: End line to search to
        item_name: Name of the item to find
        base_indent: Base indentation level
        
    Returns:
        Tuple of (item_start, item_end, item_indent) or (NOT_FOUND, NOT_FOUND, NOT_FOUND)
    """
    for i in range(start, end):
        line = lines[i]
        # Look for "- name: <item_name>" pattern
        if (f'- name: {item_name}' in line or 
            f"- name: '{item_name}'" in line or 
            f'- name: "{item_name}"' in line):
            # Found the item, find its end
            item_start = i
            item_indent = len(line) - len(line.lstrip())
            item_end = end
            for j in range(i + 1, end):
                next_line = lines[j]
                if not next_line.strip():
                    continue
                next_indent = len(next_line) - len(next_line.lstrip())
                # Next item in array or end of array
                if next_indent <= item_indent and next_line.strip():
                    item_end = j
                    break
            return item_start, item_end, item_indent
    return NOT_FOUND, NOT_FOUND, NOT_FOUND


def find_pod_annotations_in_item(lines: List[str], item_start: int, item_end: int) -> int:
    """Find podAnnotations: { or podAnnotations: {} within an array item.
    
    Args:
        lines: List of file lines
        item_start: Item start line
        item_end: Item end line
        
    Returns:
        Line number if found, NOT_FOUND otherwise
    """
    for i in range(item_start, item_end):
        line = lines[i]
        if 'podAnnotations:' in line and '{' in line:
            return i
    return NOT_FOUND
