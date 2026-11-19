// Parameters for main.bicep, read from the environment so no key or address is
// committed. infra/justfile sets these from its own variables.
using 'main.bicep'

param adminPublicKey = readEnvironmentVariable('DEMO_SSH_PUBLIC_KEY')
param sshSourceCidr = readEnvironmentVariable('DEMO_SSH_SOURCE_CIDR')
param dnsLabel = readEnvironmentVariable('DEMO_DNS_LABEL')
param vmSize = readEnvironmentVariable('DEMO_VM_SIZE', 'Standard_B2s')
param ghcrUser = readEnvironmentVariable('DEMO_GHCR_USER', '')
param ghcrToken = readEnvironmentVariable('DEMO_GHCR_TOKEN', '')
