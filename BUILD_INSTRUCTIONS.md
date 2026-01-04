# Build and Publish Guide

## Prerequisites

1.  **Install Build Tools**:
    ```powershell
    pip install build twine
    ```

## 1. Build the Package

Run the following command from the project root (`D:\Eclipse\yaml_BACKUP`):

```powershell
python -m build
```

This will create a `dist/` directory containing:
-   `yaml-resource-merger-1.0.0.tar.gz` (Source Distribution)
-   `yaml_resource_merger-1.0.0-py3-none-any.whl` (Wheel)

## 2. Publish to Artifactory

You need your Artifactory repository URL and credentials.

### Option A: Using Command Line (One-time)

```powershell
twine upload --repository-url https://<YOUR_ARTIFACTORY_DOMAIN>/artifactory/api/pypi/<REPO_NAME> dist/* -u <USERNAME> -p <PASSWORD>
```

### Option B: Using .pypirc (Recommended)

1.  Create/Edit `%USERPROFILE%\.pypirc`:
    ```ini
    [distutils]
    index-servers = 
        local

    [local]
    repository: https://<YOUR_ARTIFACTORY_DOMAIN>/artifactory/api/pypi/<REPO_NAME>
    username: <USERNAME>
    password: <PASSWORD>
    ```

2.  Run upload:
    ```powershell
    twine upload -r local dist/*
    ```

## 3. Verify Installation

After uploading, you can install your package from Artifactory:

```powershell
pip install yaml-resource-merger --index-url https://<YOUR_ARTIFACTORY_DOMAIN>/artifactory/api/pypi/<REPO_NAME>/simple
```

Then run the tool:
```powershell
yaml-merger --help
```

## 4. Local Installation & Testing

You can install the package directly from your local build to test it.

### Install the Wheel
```powershell
pip install dist/yaml_resource_merger-1.0.0-py3-none-any.whl --force-reinstall
```

### Install in Editable Mode (For Development)
If you are developing and want changes to reflect immediately without rebuilding:
```powershell
pip install -e .
```

### Usage
Once installed, you can use the command everywhere:

```powershell
# Merge only
yaml-merger merge -r resources.yaml -v values.yaml

# Merge and Validate
yaml-merger merge-validate -r resources.yaml -v values.yaml
```

## 5. Troubleshooting

### Command 'yaml-merger' not found
If you see a "command not found" error after installation, your Python Scripts directory is not in your system PATH.

**Option A: Add to PATH (Recommended)**
Add the following path to your System Environment Variables (PATH):
`C:\Users\vimal\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.11_qbz5n2kfra8p0\LocalCache\local-packages\Python311\Scripts`

**Option B: Use Full Path**
You can run the executable directly:
```powershell
& 'C:\Users\vimal\AppData\Local\Packages\PythonSoftwareFoundation.Python.3.11_qbz5n2kfra8p0\LocalCache\local-packages\Python311\Scripts\yaml-merger.exe' --help
```

**Option C: Use Python Module**
If you are in the project root:
```powershell
python -m main merge --help
```
