import pytest
from pathlib import Path
from validation import validate_merge, validate_schema

def test_imports():
    """Verify strictly that modules can be imported."""
    try:
        import merger
        import validation
    except ImportError as e:
        pytest.fail(f"Failed to import required modules: {e}")

def test_schema_exist(project_paths):
    """Verify values_schema.json exists."""
    assert Path(project_paths['schema']).exists(), "Values schema file is missing"

def test_validate_schema_pass(project_paths):
    """Verify that the valid output file passes schema validation."""
    if not Path(project_paths['output']).exists():
        pytest.skip(f"Output file {project_paths['output']} not found. Run merger first.")
    
    assert validate_schema(project_paths['output'], project_paths['schema']) is True

def test_validate_merge_logic_pass(project_paths):
    """Verify that the full validation logic passes on valid inputs."""
    if not Path(project_paths['output']).exists():
        pytest.skip(f"Output file {project_paths['output']} not found. Run merger first.")

    # Note: validate_merge expects (resources, values)
    success = validate_merge(
        project_paths['resources'], 
        project_paths['output'], 
        verbose=False, 
        quiet=True
    )
    assert success is True
