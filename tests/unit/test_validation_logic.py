import pytest
from validate import validate_merge, validate_schema

def test_missing_file_detection():
    """Verify validation handles missing files gracefully."""
    success = validate_merge("non_existent_res.yaml", "non_existent_val.yaml", quiet=True)
    assert success is False

def test_logic_mismatch(tmp_path):
    """Verify validation FAILS when values do not match resources."""
    res = tmp_path / "res_mismatch.yaml"
    res.write_text("test-service:\n  resources:\n    limits:\n      cpu: '5'\n")

    val = tmp_path / "val_mismatch.yaml"
    val.write_text("test-service:\n  resources:\n    limits:\n      cpu: '2'\n")

    success = validate_merge(str(res), str(val), verbose=False, quiet=True)
    assert success is False

def test_logic_match(tmp_path):
    """Verify validation PASSES when values match resources."""
    res = tmp_path / "res_match.yaml"
    res.write_text("test-service:\n  resources:\n    limits:\n      cpu: '5'\n")

    val = tmp_path / "val_match.yaml"
    val.write_text("test-service:\n  resources:\n    limits:\n      cpu: '5'\n")

    success = validate_merge(str(res), str(val), verbose=False, quiet=True)
    assert success is True

def test_array_validation(tmp_path):
    """Verify validation of array structures (like podAnnotations)."""
    res = tmp_path / "res_array.yaml"
    res_content = """
test-service:
  myArray:
    - name: item1
      podAnnotations:
        foo: bar
"""
    res.write_text(res_content)

    val = tmp_path / "val_array.yaml"
    val_content = """
test-service:
  myArray:
    - name: item1
      podAnnotations:
        foo: bar
"""
    val.write_text(val_content)

    success = validate_merge(str(res), str(val), verbose=False, quiet=True)
    assert success is True

def test_schema_fail_on_invalid_structure(tmp_path, project_paths):
    """Verify schema validation fails on bad data."""
    # Uses 'project_paths' fixture to get schema file path
    d = tmp_path / "invalid_values.yaml"
    d.write_text("my-service:\n  resources:\n    limits:\n      cpuRequests: 1\n") 
    
    # We use the schema path from the fixture, avoiding hardcoding
    assert validate_schema(str(d), project_paths['schema']) is False
