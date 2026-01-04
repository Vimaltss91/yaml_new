from validation_checks import generate_validation_checks

checks = generate_validation_checks('yaml/occnp_vzw_ws16_pcf_resources.yaml')
nrf_checks = [c[0] for c in checks if c[0].startswith('nrf-client')]

print(f'NRF-CLIENT pytest checks: {len(nrf_checks)}')
print('\nChecks:')  
for p in sorted(nrf_checks):
    print(f'  {p}')
