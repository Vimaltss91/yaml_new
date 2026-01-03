# YAML Resource Merger

A professional Python tool for merging YAML resource definitions into values files while preserving all comments, formatting, and structure.

## Features

- **Comment Preservation**: Maintains ALL comments and formatting in target YAML files
- **Smart Merging**: Inserts new values without replacing existing content
- **Multiple Annotation Styles**: Supports both PCF-style (`deployment.customExtension.annotations`) and direct annotations
- **Resource Management**: Handles various resource block types (limits, requests, individual fields)
- **Nested Structures**: Processes deeply nested YAML configurations
- **Array Support**: Merges podAnnotations in array items by name matching
- **Validation**: Includes comprehensive validation script to verify merges

## Requirements

- Python 3.7 or higher
- PyYAML 6.0 or higher

## Installation

1. Clone or download this repository
2. Install dependencies:

```powershell
pip install -r requirements.txt
```

Or manually install PyYAML:

```powershell
pip install PyYAML
```

## Usage

### Quick Start (Recommended)

The easiest way to use the tool is through `main.py`:

```powershell
# Merge resources and validate in one step (recommended)
python main.py merge-validate -r resources.yaml -v values.yaml

# Merge only (without validation)
python main.py merge -r resources.yaml -v values.yaml
```

### Individual Scripts

You can also run the scripts individually:

**Merge Resources:**
```powershell
python yaml_resource_merger.py -r resources.yaml -v values.yaml
```

**Validate Results (Standalone):**
```powershell
python validate.py resources.yaml values.yaml
```

### Real-World Examples

**PCF Configuration:**
```powershell
# Merge and validate in one step
python main.py merge-validate -r occnp_vzw_ws16_pcf_resources.yaml -v occnp_custom_values_pcf.yaml

# Or use individual scripts
python yaml_resource_merger.py -r occnp_vzw_ws16_pcf_resources.yaml -v occnp_custom_values_pcf.yaml
python validate.py occnp_vzw_ws16_pcf_resources.yaml occnp_custom_values_pcf.yaml
```

**DB Tier Configuration:**
```powershell
python main.py merge-validate -r occndbtier_vzw_ws16_resources.yaml -v occndbtier_custom_values-Model-C.yaml
```

This will:
1. Load resource definitions from the resources file
2. Create a timestamped backup of the values file
3. Merge resources, annotations, and other configurations
4. Preserve all existing comments and formatting
5. Validate the output YAML is syntactically correct

### Validation

After merging, validate the results:

```powershell
python validate.py resources.yaml values.yaml
```

This will:
- Compare expected values from resources.yaml against merged values.yaml
- Report what was successfully merged
- Identify missing or incorrect values
- Provide per-service validation counts

## Supported YAML Structures

### Resource Blocks

```yaml
service-name:
  resources:
    limits:
      cpu: 2
      memory: 2Gi
    requests:
      cpu: 1
      memory: 1Gi
```

### Annotations (Direct Style)

```yaml
service-name:
  annotations: {
    sidecar.istio.io/inject: 'true',
    prometheus.io/scrape: 'true',
  }
```

### Annotations (PCF Style)

```yaml
service-name:
  deployment:
    customExtension:
      annotations: {
        sidecar.istio.io/inject: 'true',
      }
```

### Individual Resource Fields

```yaml
service-name:
  nested-service:
    cpuRequest: 4
    cpuLimit: 4
    memoryRequest: '4Gi'
    memoryLimit: '4Gi'
```

### Array Items with podAnnotations

```yaml
service-name:
  dbreplsvcdeployments:
    - name: item1
      podAnnotations: {
        annotation-key: 'value',
      }
```

## Project Structure

```
yaml_BACKUP/
├── yaml_resource_merger.py       # Main merger script
├── comprehensive_validate.py     # Validation script
├── requirements.txt              # Python dependencies
├── README.md                     # This file
├── .gitignore                    # Git ignore patterns
└── merger/                       # Merger package
    ├── __init__.py              # Package initialization
    ├── config.py                # Configuration constants
    ├── file_ops.py              # File I/O operations
    ├── content_generator.py     # YAML content generation
    └── block_finder.py          # YAML block finding utilities
```

## How It Works

1. **Load Resources**: Reads resource definitions with duplicate key support
2. **Parse Values**: Loads target values file line-by-line to preserve formatting
3. **Create Backup**: Creates timestamped backup before modifications
4. **Process Services**: For each service in resources:
   - Detects annotation style (deployment vs. direct)
   - Finds or creates appropriate blocks
   - Inserts values while preserving comments
   - Handles nested structures recursively
5. **Validate**: Checks output YAML is syntactically valid
6. **Save**: Writes merged content back to values file

## Backup Files

Each run creates a timestamped backup:
```
values.yaml.backup_20251224_160000
```

Backups are automatically excluded from git (via `.gitignore`).

## Best Practices

1. **Always Review**: Check the diff between backup and new file
2. **Use Validation**: Run comprehensive_validate.py to verify merges
3. **Version Control**: Commit before running for easy rollback
4. **Test First**: Try on a copy of your values file first

## Troubleshooting

### "Service not found" errors
- Ensure service names match exactly between resources and values files
- Check indentation levels are consistent

### YAML syntax errors
- Review the backup file to identify what changed
- Check for proper quote handling in string values
- Verify brace matching in annotation blocks

### Missing annotations
- Verify annotation style matches your values file
- Check if annotations are at the correct nesting level

## Contributing

When contributing code, please follow:
- PEP 8 style guide
- Type hints for all functions
- Comprehensive docstrings
- Unit tests for new features

## License

Internal tool - All rights reserved

## Support

For issues or questions, contact the development team.
