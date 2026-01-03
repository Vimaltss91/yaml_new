"""
Annotation Processing Module for YAML Resource Merger.

This module handles all annotation-related operations including:
- Finding annotation blocks (PCF-style, direct, and podAnnotations)
- Inserting annotation values
- Generating annotation structures  
- Processing different annotation styles
- Processing array items with podAnnotations
"""

from typing import List, Dict, Tuple
from .constants import (
    NOT_FOUND, 
    ANNOTATIONS_KEY, 
    DEPLOYMENT_KEY, 
    POD_ANNOTATIONS_KEY,
    CUSTOM_EXTENSION_KEY,
    SERVICE_INDENT_SIZE,
    DEPLOYMENT_INDENT_SIZE
)
from .logger import get_logger

from .block_finder import find_key_block, find_insert_position, find_brace_block, find_array_item_by_name

logger = get_logger()


# ============================================================================
# ANNOTATION BLOCK FINDERS
# ============================================================================

def find_deployment_annotations(lines: List[str], start: int, end: int, service_indent: int) -> int:
    """Find deployment.customExtension.annotations block (PCF style).
    
    Args:
        lines: List of file lines
        start: Start line index
        end: End line index
        service_indent: Service indentation level
        
    Returns:
        Line index if found, NOT_FOUND otherwise
    """
    # Find deployment block first
    deploy_start, deploy_end = find_key_block(lines, start, end, DEPLOYMENT_KEY, service_indent)
    
    if deploy_start == NOT_FOUND:
        return NOT_FOUND
    
    return find_brace_block(
        lines, deploy_start, deploy_end, 
        service_indent + (2 * SERVICE_INDENT_SIZE),
        key=ANNOTATIONS_KEY
    )


def detect_annotation_style(lines: List[str], svc_start: int, svc_end: int, service_indent: int) -> Tuple[str, int]:
    """Detect if the file uses deployment.customExtension.annotations or direct annotations.
    
    Args:
        lines: List of file lines
        svc_start: Service start line index
        svc_end: Service end line index
        service_indent: Service indentation level
        
    Returns:
        Tuple of (style_name, line_index) where style is 'deployment', 'direct', or None
    """
    # Check for deployment.customExtension.annotations style
    deploy_ann = find_deployment_annotations(lines, svc_start, svc_end, service_indent)
    if deploy_ann >= 0:
        return DEPLOYMENT_KEY, deploy_ann
    
    # Check for direct annotations style
    direct_ann = find_brace_block(lines, svc_start, svc_end, service_indent, key=ANNOTATIONS_KEY)
    if direct_ann >= 0:
        return 'direct', direct_ann
    
    return None, NOT_FOUND


# ============================================================================
# ANNOTATION VALUE INSERTION
# ============================================================================

def insert_annotation_values(lines: List[str], ann_line: int, values_dict: Dict, value_indent: int = None, key_name: str = ANNOTATIONS_KEY) -> List[str]:
    """Insert new annotation values - handles both multi-line and single-line {} blocks.
    
    Args:
        lines: List of file lines
        ann_line: Line index of annotations: { line
        values_dict: Dictionary of annotations to insert
        value_indent: Indentation for annotation values (optional, auto-detected if None)
        key_name: The key name (e.g. annotations or podAnnotations)
        
    Returns:
        Modified list of lines
    """
    line = lines[ann_line]
    base_indent = len(line) - len(line.lstrip())
    
    # Auto-detect value indent if not provided (assume base + standard indent)
    if value_indent is None:
        value_indent = base_indent + SERVICE_INDENT_SIZE
        
    logger.debug(f"Inserting {len(values_dict)} items into {key_name} at line {ann_line}")
    
    # Check if it's a single-line empty block like "annotations: {}"
    if '{}' in line:
        # Replace the entire line with a proper multi-line block
        new_lines = [f"{' ' * base_indent}{key_name}: {{"]
        for key, value in values_dict.items():
            if isinstance(value, str):
                new_lines.append(f"{' ' * (base_indent + SERVICE_INDENT_SIZE)}{key}: '{value}',")
            else:
                new_lines.append(f"{' ' * (base_indent + SERVICE_INDENT_SIZE)}{key}: {value},")
        new_lines.append(f"{' ' * base_indent}}}")
        return lines[:ann_line] + new_lines + lines[ann_line + 1:]
    else:
        # Multi-line block - insert after the opening brace
        new_lines = []
        for key, value in values_dict.items():
            if isinstance(value, str):
                new_lines.append(f"{' ' * value_indent}{key}: '{value}',")
            else:
                new_lines.append(f"{' ' * value_indent}{key}: {value},")
        return lines[:ann_line + 1] + new_lines + lines[ann_line + 1:]


# ============================================================================
# ANNOTATION BLOCK GENERATION
# ============================================================================

def generate_annotations_block(annotations_dict: Dict, indent: int, use_deployment_wrapper: bool = False, key_name: str = ANNOTATIONS_KEY) -> List[str]:
    """Generate annotations block - either with deployment wrapper or direct.
    
    Args:
        annotations_dict: Dictionary of annotations
        indent: Base indentation level
        use_deployment_wrapper: If True, wrap in deployment.customExtension structure
        key_name: The key name to use (default: annotations)
        
    Returns:
        List of generated lines
    """
    lines = []
    if use_deployment_wrapper:
        lines.append(' ' * indent + f'{DEPLOYMENT_KEY}:')
        lines.append(' ' * (indent + SERVICE_INDENT_SIZE) + f'{CUSTOM_EXTENSION_KEY}:')
        lines.append(' ' * (indent + 2 * SERVICE_INDENT_SIZE) + f'{key_name}: {{')
        for key, value in annotations_dict.items():
            if isinstance(value, str):
                lines.append(f"{' ' * (indent + 3 * SERVICE_INDENT_SIZE)}{key}: '{value}',")
            else:
                lines.append(f"{' ' * (indent + 3 * SERVICE_INDENT_SIZE)}{key}: {value},")
        lines.append(' ' * (indent + 2 * SERVICE_INDENT_SIZE) + '}')
    else:
        lines.append(' ' * indent + f'{key_name}: {{')
        for key, value in annotations_dict.items():
            if isinstance(value, str):
                lines.append(f"{' ' * (indent + SERVICE_INDENT_SIZE)}{key}: '{value}',")
            else:
                lines.append(f"{' ' * (indent + SERVICE_INDENT_SIZE)}{key}: {value},")
        lines.append(' ' * indent + '}')
    return lines


# ============================================================================
# ANNOTATION PROCESSING HELPERS
# ============================================================================

def _process_generic_annotations(lines: List[str], svc_start: int, svc_end: int,
                                   annotations: Dict, service_indent: int,
                                   service_name: str,
                                   force_deployment_style: bool) -> Tuple[List[str], str]:
    """Generic handler for annotation processing (PCF or Direct).
    
    Args:
        lines: List of file lines
        svc_start, svc_end: Service block boundaries
        annotations: Dictionary of annotations
        service_indent: Service indentation level
        service_name: Name of the service
        force_deployment_style: If True, uses deployment wrapper for new blocks
        
    Returns:
        Tuple of (modified_lines, change_message)
    """
    style, ann_line = detect_annotation_style(lines, svc_start, svc_end, service_indent)
    
    # Determine label for logging
    req_style = "deployment" if force_deployment_style else "direct"
    logger.debug(f"{req_style.capitalize()} Annotation processing for {service_name}: detected_style={style}, line={ann_line}")
    
    if ann_line >= 0:
        # Existing block found - insert values
        # If detected style is deployment, add DEPLOYMENT_INDENT, otherwise SERVICE_INDENT
        value_indent = service_indent + (DEPLOYMENT_INDENT_SIZE if style == DEPLOYMENT_KEY else SERVICE_INDENT_SIZE)
        
        lines = insert_annotation_values(lines, ann_line, annotations, value_indent)
        
        msg_style = "deployment style" if style == DEPLOYMENT_KEY else "direct style"
        return lines, f"{service_name}: annotations inserted ({msg_style})"
    else:
        # No existing block - create new one
        insert_pos = find_insert_position(lines, svc_start, svc_end)
        new_lines = generate_annotations_block(annotations, service_indent, use_deployment_wrapper=force_deployment_style)
        lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
        
        msg_key = f"{DEPLOYMENT_KEY}.{ANNOTATIONS_KEY}" if force_deployment_style else "annotations"
        return lines, f"{service_name}: {msg_key} added"


def _process_pcf_annotations(lines: List[str], svc_start: int, svc_end: int, 
                            annotations: Dict, service_indent: int, 
                            service_name: str) -> Tuple[List[str], str]:
    """Handle PCF-style deployment.customExtension.annotations."""
    return _process_generic_annotations(
        lines, svc_start, svc_end, annotations, service_indent, service_name,
        force_deployment_style=True
    )


def _process_direct_annotations(lines: List[str], svc_start: int, svc_end: int,
                                annotations: Dict, service_indent: int, 
                                service_name: str) -> Tuple[List[str], str]:
    """Handle direct annotations at service level."""
    return _process_generic_annotations(
        lines, svc_start, svc_end, annotations, service_indent, service_name,
        force_deployment_style=False
    )


def _process_pod_annotations(lines: List[str], svc_start: int, svc_end: int,
                            pod_annotations: Dict, service_indent: int,
                            service_name: str) -> Tuple[List[str], str]:
    """Handle top-level podAnnotations.
    
    Args:
        lines: List of file lines
        svc_start, svc_end: Service block boundaries
        pod_annotations: Dictionary of pod annotations to insert
        service_indent: Service indentation level
        service_name: Name of the service
        
    Returns:
        Tuple of (modified_lines, change_message)
    """
    pod_ann_start, pod_ann_end = find_key_block(lines, svc_start, svc_end, POD_ANNOTATIONS_KEY, service_indent)
    
    if pod_ann_start >= 0:
        # podAnnotations exists - replace it
        lines = lines[:pod_ann_start] + generate_annotations_block(
            pod_annotations, service_indent, use_deployment_wrapper=False, key_name=POD_ANNOTATIONS_KEY
        ) + lines[pod_ann_end:]
        return lines, f"{service_name}: {POD_ANNOTATIONS_KEY} replaced"
    else:
        # podAnnotations doesn't exist - add it
        insert_pos = find_insert_position(lines, svc_start, svc_end)
        new_lines = generate_annotations_block(
            pod_annotations, service_indent, use_deployment_wrapper=False, key_name=POD_ANNOTATIONS_KEY
        )
        lines = lines[:insert_pos] + new_lines + lines[insert_pos:]
        return lines, f"{service_name}: {POD_ANNOTATIONS_KEY} added"


# ============================================================================
# ARRAY ANNOTATION PROCESSING
# ============================================================================

def process_array_pod_annotations(lines: List[str], svc_start: int, svc_end: int,
                                  array_key: str, items_config: List[Dict], 
                                  service_indent: int) -> Tuple[List[str], List[str]]:
    """Process an array of items with podAnnotations (like dbreplsvcdeployments).
    
    Args:
        lines: List of file lines
        svc_start: Service start line index
        svc_end: Service end line index
        array_key: Name of the array key
        items_config: List of item configurations
        service_indent: Service indentation level
        
    Returns:
        Tuple of (modified_lines, changes_list)
    """
    changes = []
    
    # Find the array key in values.yaml
    array_start, array_end = find_key_block(lines, svc_start, svc_end, array_key, service_indent)
    if array_start < 0:
        return lines, [f"{array_key}: NOT FOUND"]
    
    # Process each item from resources.yaml
    for item in items_config:
        if not isinstance(item, dict) or 'name' not in item:
            continue
        
        item_name = item['name']
        pod_annotations = item.get(POD_ANNOTATIONS_KEY, {})
        
        if not pod_annotations:
            continue
        
        # Find this item in values.yaml by name
        item_start, item_end, item_indent = find_array_item_by_name(
            lines, array_start, array_end, item_name, service_indent + SERVICE_INDENT_SIZE
        )
        
        if item_start < 0:
            changes.append(f"{array_key}.{item_name}: NOT FOUND")
            continue
        
        # Find podAnnotations in this item
        ann_line = find_brace_block(lines, item_start, item_end, item_indent + SERVICE_INDENT_SIZE, key=POD_ANNOTATIONS_KEY)
        
        if ann_line >= 0:
            lines = insert_annotation_values(lines, ann_line, pod_annotations, key_name=POD_ANNOTATIONS_KEY)
            changes.append(f"{array_key}.{item_name}: {POD_ANNOTATIONS_KEY} inserted")
        else:
            changes.append(f"{array_key}.{item_name}: no {POD_ANNOTATIONS_KEY} field found")
        
        # Recalculate array bounds after modification
        array_start, array_end = find_key_block(lines, svc_start, svc_end, array_key, service_indent)
    
    return lines, changes
