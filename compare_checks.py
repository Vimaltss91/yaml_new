"""
Script to identify the exact difference between validate.py checks and pytest checks.
"""
import yaml
import sys
from pathlib import Path

# Import the shared validation module
from validation_checks import generate_validation_checks

# Get pytest's check list
pytest_checks = generate_validation_checks('yaml/occnp_vzw_ws16_pcf_resources.yaml')
pytest_paths = set(check[0] for check in pytest_checks)

print(f"Pytest checks: {len(pytest_checks)}")
print(f"Unique pytest paths: {len(pytest_paths)}")

# Now manually extract what validate.py checks
# Based on the per-service counts from validate.py output:
validate_counts_per_service = {
    'alternate-route': 13,
    'am-service': 9,
    'appinfo': 9,
    'audit-service': 9,
    'binding': 9,
    'bulwark': 9,
    'cm-service': 9,
    'config-server': 9,
    'diam-connector': 9,
    'diam-gateway': 9,
    'egress-gateway': 17,
    'global': 6,
    'ingress-gateway': 17,
    'nrf-client': 24,
    'perf-info': 9,
    'policyds': 9,
    'pre-service': 9,
    'queryservice': 9,
    'sm-service': 9,
    'ue-service': 9,
    'user-service': 13
}

validate_total = sum(validate_counts_per_service.values())
print(f"\nvalidate.py total: {validate_total}")
print(f"Difference: {validate_total - len(pytest_checks)}")

# Count pytest checks per service
resources = yaml.safe_load(open('yaml/occnp_vzw_ws16_pcf_resources.yaml'))
pytest_per_service = {}
for check in pytest_checks:
    service = check[0].split('.')[0]
    pytest_per_service[service] = pytest_per_service.get(service, 0) + 1

print("\n=== Per-Service Comparison ===")
print(f"{'Service':<25} {'validate.py':<12} {'pytest':<12} {'Diff':<12}")
print("-" * 65)

total_diff = 0
missing_services = []
for service in sorted(validate_counts_per_service.keys()):
    v_count = validate_counts_per_service[service]
    p_count = pytest_per_service.get(service, 0)
    diff = v_count - p_count
    total_diff += diff
    marker = "MISSING" if diff > 0 else ""
    print(f"{service:<25} {v_count:<12} {p_count:<12} {diff:<12} {marker}")
    if diff > 0:
        missing_services.append((service, diff))

print("-" * 65)
print(f"{'TOTAL':<25} {validate_total:<12} {len(pytest_checks):<12} {total_diff:<12}")

print(f"\n=== SUMMARY: {len(missing_services)} Services with Missing Checks ===")
for service, diff in missing_services:
    print(f"{service}: {diff} checks missing")
