# Fix Summary: Duplicate Validation Issue

## Problem
The validation script was incorrectly reporting **24 checks** for `nrf-client` when it should have been **16 checks**.

## Root Cause
The individual resource fields (`cpuRequest`, `cpuLimit`, `memoryRequest`, `memoryLimit`) were being validated **twice**:

1. **First validation** - by `validate_resources()` function using `get_all_leaf_paths()` which extracts ALL leaf values including these resource fields
2. **Second validation (DUPLICATE)** - by `validate_nested_structures()` function at lines 285-289

### Breakdown of Checks (Before Fix)
For nrf-client with 2 sub-services (nrf-client-nfdiscovery and nrf-client-nfmanagement):
- ✅ `validate_resources()`: 8 resource field checks (4 fields × 2 sub-services)
- ❌ `validate_nested_structures()`: 8 DUPLICATE resource field checks (4 fields × 2 sub-services)
- ✅ `validate_nested_structures()`: 8 annotation checks (4 annotations × 2 sub-services)
- **Total: 24 checks** (with 8 being duplicates)

### Expected Checks (After Fix)
- ✅ `validate_resources()`: 8 resource field checks (4 fields × 2 sub-services)
- ✅ `validate_nested_structures()`: 8 annotation checks (4 annotations × 2 sub-services)
- **Total: 16 checks** ✓

## Solution
Removed the duplicate validation loop (lines 285-289) in `validate_nested_structures()` function in `validate.py`:

```python
# REMOVED (lines 285-289):
for field in INDIVIDUAL_RESOURCE_FIELDS:
    if field in value:
        expected_val = value[field]
        actual_val = nested_data.get(field) if isinstance(nested_data, dict) else None
        _check_expected_value(report, f"{nested_path}.{field}", expected_val, actual_val)
```

Added a comment explaining why these fields are not validated here:
```python
# NOTE: INDIVIDUAL_RESOURCE_FIELDS (cpuRequest, cpuLimit, memoryRequest, memoryLimit)
# are already validated by validate_resources() via get_all_leaf_paths().
# We skip them here to avoid duplicate validation.
```

## Results

### Before Fix:
```
[OK] nrf-client: 24 checks (24 passed)
[PASSED] 225 checks passed
```

### After Fix:
```
[OK] nrf-client: 16 checks (16 passed)
[PASSED] 217 checks passed
```

## Impact
- ✅ Correctly validates nrf-client with **16 checks** (as expected)
- ✅ Eliminates **8 duplicate checks**
- ✅ Total validation checks reduced from **225** to **217**
- ✅ All checks still pass - no functionality lost
- ✅ Validation is now more accurate and efficient

## Files Modified
- `validate.py` - Removed duplicate validation in `validate_nested_structures()` function
