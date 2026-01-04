#!/usr/bin/env python3
"""Count nrf-client validation checks by type"""

# Expected checks for nrf-client with 2 sub-services
# Each sub-service has:
# - 4 resource fields (cpuRequest, cpuLimit, memoryRequest, memoryLimit)
# - 4 annotations

print("Expected validation checks for nrf-client:")
print("=" * 60)
print("\nPer sub-service:")
print("  - Resource fields: 4 (cpuRequest, cpuLimit, memoryRequest, memoryLimit)")
print("  - Annotations: 4 (proxyCPU, proxyMemory, proxyCPULimit, proxyMemoryLimit)")
print("  - Subtotal per sub-service: 8")
print("\nTotal sub-services: 2 (nrf-client-nfdiscovery, nrf-client-nfmanagement)")
print("\nExpected total: 2 × 8 = 16 checks")
print("\nActual result from validation: 24 checks")
print("\nDiscrepancy: 24 - 16 = 8 extra checks")
print("\nHypothesis: Annotations are being validated TWICE")
print("  - Once by validate_resources() via get_all_leaf_paths()")
print("  - Once by validate_annotations() specialized function")
print("\nThis would give: 16 + (2 sub-services × 4 annotations) = 24 checks")
