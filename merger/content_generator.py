"""
Content Generator module - Generate YAML content blocks.

This module provides utilities for generating:
- Resource blocks (limits/requests)
- Annotation blocks (deployment style / direct style)
- Individual field additions
"""

from typing import List, Dict, Any
import yaml

from .config import RESOURCES_KEY


def generate_resources_block(
    resources_dict: Dict[str, Any],
    indent: int = 2,
    key_name: str = RESOURCES_KEY
) -> List[str]:
    """Generate lines for a resources block.
    
    Args:
        resources_dict: Dictionary containing limits and requests
        indent: Indentation level (must be >= 0)
        key_name: Name of the resource block (default: 'resources')
        
    Returns:
        List of generated lines with proper YAML formatting
        
    Raises:
        ValueError: If indent is negative or resources_dict is invalid
        
    Example:
        >>> resources = {'limits': {'cpu': 2, 'memory': '2Gi'}}
        >>> lines = generate_resources_block(resources, indent=2)
        >>> print(lines[0])
        '  resources:'
    """
    if indent < 0:
        raise ValueError(f"Indent must be non-negative, got: {indent}")
    
    if not isinstance(resources_dict, dict):
        raise ValueError(
            f"resources_dict must be a dictionary, got: "
            f"{type(resources_dict)}"
        )
    
    lines = []
    lines.append(' ' * indent + f'{key_name}:')
    
    yaml_str = yaml.dump(
        resources_dict,
        default_flow_style=False,
        allow_unicode=True,
        sort_keys=False
    )
    for line in yaml_str.split('\n'):
        if line:
            lines.append(' ' * (indent + 2) + line)
    
    return lines



def generate_annotations_block(
    annotations_dict: Dict[str, Any],
    indent: int,
    use_deployment_wrapper: bool = False
) -> List[str]:
    """Generate annotations block - deployment wrapper or direct style.
    
    Args:
        annotations_dict: Dictionary of annotation key-value pairs
        indent: Base indentation level (must be >= 0)
        use_deployment_wrapper: If True, wrap in deployment.customExtension
        
    Returns:
        List of generated lines with proper YAML formatting
        
    Raises:
        ValueError: If indent is negative or annotations_dict is invalid
        
    Example:
        >>> annotations = {'sidecar.istio.io/inject': 'true'}
        >>> lines = generate_annotations_block(
        ...     annotations, 2, use_deployment_wrapper=True
        ... )
    """
    if indent < 0:
        raise ValueError(f"Indent must be non-negative, got: {indent}")
    
    if not isinstance(annotations_dict, dict):
        raise ValueError(
            f"annotations_dict must be a dictionary, got: "
            f"{type(annotations_dict)}"
        )
    
    lines = []
    if use_deployment_wrapper:
        lines.append(' ' * indent + 'deployment:')
        lines.append(' ' * (indent + 2) + 'customExtension:')
        lines.append(' ' * (indent + 4) + 'annotations: {')
        for key, value in annotations_dict.items():
            if isinstance(value, str):
                lines.append(
                    f"{' ' * (indent + 6)}{key}: '{value}',"
                )
            else:
                lines.append(f"{' ' * (indent + 6)}{key}: {value},")
        lines.append(' ' * (indent + 4) + '}')
    else:
        lines.append(' ' * indent + 'annotations: {')
        for key, value in annotations_dict.items():
            if isinstance(value, str):
                lines.append(
                    f"{' ' * (indent + 2)}{key}: '{value}',"
                )
            else:
                lines.append(f"{' ' * (indent + 2)}{key}: {value},")
        lines.append(' ' * indent + '}')
    return lines



def insert_annotation_values(
    lines: List[str],
    ann_line: int,
    values_dict: Dict[str, Any],
    value_indent: int
) -> List[str]:
    """Insert new annotation values - handles both multi-line and single-line {} blocks.
    
    Args:
        lines: List of file lines
        ann_line: Line number where annotations block starts
        values_dict: Dictionary of annotation key-value pairs
        value_indent: Indentation for values
        
    Returns:
        Modified list of lines
        
    Example:
        >>> lines = ['  annotations: {}']
        >>> new_vals = {'key': 'value'}
        >>> lines = insert_annotation_values(lines, 0, new_vals, 4)
    """
    line = lines[ann_line]
    base_indent = len(line) - len(line.lstrip())
    
    # Check if it's a single-line empty block like "annotations: {}"
    if '{}' in line:
        # Replace the entire line with a proper multi-line block
        new_lines = [f"{' ' * base_indent}annotations: {{"]
        for key, value in values_dict.items():
            if isinstance(value, str):
                new_lines.append(f"{' ' * (base_indent + 2)}{key}: '{value}',")
            else:
                new_lines.append(f"{' ' * (base_indent + 2)}{key}: {value},")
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


def insert_pod_annotation_values(
    lines: List[str],
    ann_line: int,
    values_dict: Dict[str, Any]
) -> List[str]:
    """Insert podAnnotations values - handles single-line {} blocks.
    
    Args:
        lines: List of file lines
        ann_line: Line number where podAnnotations block starts
        values_dict: Dictionary of annotation key-value pairs
        
    Returns:
        Modified list of lines
        
    Example:
        >>> lines = ['  podAnnotations: {}']
        >>> new_vals = {'key': 'value'}
        >>> lines = insert_pod_annotation_values(lines, 0, new_vals)
    """
    line = lines[ann_line]
    base_indent = len(line) - len(line.lstrip())
    
    # Check if it's a single-line empty block like "podAnnotations: {}"
    if '{}' in line:
        new_lines = [f"{' ' * base_indent}podAnnotations: {{"]
        for key, value in values_dict.items():
            if isinstance(value, str):
                new_lines.append(f"{' ' * (base_indent + 2)}{key}: '{value}',")
            else:
                new_lines.append(f"{' ' * (base_indent + 2)}{key}: {value},")
        new_lines.append(f"{' ' * base_indent}}}")
        return lines[:ann_line] + new_lines + lines[ann_line + 1:]
    else:
        # Multi-line block - insert after the opening brace
        new_lines = []
        for key, value in values_dict.items():
            if isinstance(value, str):
                new_lines.append(f"{' ' * (base_indent + 2)}{key}: '{value}',")
            else:
                new_lines.append(f"{' ' * (base_indent + 2)}{key}: {value},")
        return lines[:ann_line + 1] + new_lines + lines[ann_line + 1:]


def generate_individual_field(field_name: str, value: Any, indent: int) -> List[str]:
    """Generate a single field line (for cpuRequest, cpuLimit, etc.).
    
    Args:
        field_name: Name of the field
        value: Value for the field
        indent: Indentation level
        
    Returns:
        List containing single line
        
    Example:
        >>> line = generate_individual_field('cpuRequest', 4, 2)
        >>> print(line[0])
        '  cpuRequest: 4'
    """
    if isinstance(value, str):
        return [f"{' ' * indent}{field_name}: '{value}'"]
    else:
        return [f"{' ' * indent}{field_name}: {value}"]
