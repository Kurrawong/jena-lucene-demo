// One small Azure VM that serves the read-only example of the Kurrawong/jena fork:
// Ubuntu 24.04, Docker, and the stack in compose/ (the fork's demo image, sqlib
// read-only, Caddy with a Let's Encrypt certificate for the Azure DNS name).
//
// cloud-init.yaml installs Docker, writes compose/compose.yaml and compose/Caddyfile
// to /opt/jena-lucene-demo/compose, and starts the stack. Both files are embedded
// here at build time, so the VM needs no access to this private repository.
// cloud-init runs on first boot only: to change the stack on a running VM, use
// `just push` in infra/justfile.
//
// Deploy and tear down: infra/justfile.

@description('Azure region, as a short name such as australiaeast. Defaults to the resource group\'s region.')
param location string = resourceGroup().location

@description('Name prefix for the resources.')
param name string = 'jena-demo'

// Measured locally on 2026-11-18, idle after start: Fuseki 284 MiB, sqlib 230 MiB,
// Caddy 12 MiB. Fuseki's heap is capped at 768 MiB (FUSEKI_JAVA_OPTS). Under load the
// three probably need about 2 GB with the OS and Docker; that figure is a guess, not
// a measurement. Standard_B2s has 4 GiB; Standard_B1ms (2 GiB) is likely too tight.
@description('VM size. Standard_B2s: 2 vCPU, 4 GiB.')
param vmSize string = 'Standard_B2s'

@description('Admin user name.')
param adminUsername string = 'azureuser'

@description('SSH public key for the admin user, such as the contents of ~/.ssh/id_ed25519.pub.')
param adminPublicKey string

@description('Source address range allowed to connect by SSH, in CIDR form, such as 203.0.113.7/32.')
param sshSourceCidr string

@description('DNS label for the public IP. The site is https://<label>.<location>.cloudapp.azure.com. Must be unique in the region.')
@minLength(3)
@maxLength(63)
param dnsLabel string

@description('GitHub user name for pulling ghcr.io/recalcitrantsupplant/sqlib, which does not pull anonymously (checked 2026-11-18). Empty when the package is public.')
param ghcrUser string = ''

@description('GitHub token with read:packages for ghcrUser. Written to /root/.docker/config.json on the VM. Empty when the package is public.')
@secure()
param ghcrToken string = ''

var fqdn = '${dnsLabel}.${location}.cloudapp.azure.com'

var dockerConfig = empty(ghcrToken)
  ? '{}'
  : string({
      auths: { 'ghcr.io': { auth: base64('${ghcrUser}:${ghcrToken}') } }
    })

var cloudInit = replace(
  replace(
    replace(
      replace(
        replace(loadTextContent('cloud-init.yaml'), '__COMPOSE_B64__', loadFileAsBase64('../compose/compose.yaml')),
        '__CADDYFILE_B64__',
        loadFileAsBase64('../compose/Caddyfile')
      ),
      '__FQDN__',
      fqdn
    ),
    '__ADMIN_USER__',
    adminUsername
  ),
  '__DOCKER_CONFIG_B64__',
  base64(dockerConfig)
)

resource nsg 'Microsoft.Network/networkSecurityGroups@2024-05-01' = {
  name: '${name}-nsg'
  location: location
  properties: {
    securityRules: [
      {
        name: 'http'
        properties: {
          priority: 100
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: 'Internet'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '80'
        }
      }
      {
        name: 'https'
        properties: {
          priority: 110
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: 'Internet'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '443'
        }
      }
      {
        name: 'ssh'
        properties: {
          priority: 120
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: sshSourceCidr
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '22'
        }
      }
    ]
  }
}

resource vnet 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: '${name}-vnet'
  location: location
  properties: {
    addressSpace: { addressPrefixes: ['10.43.0.0/24'] }
    subnets: [
      {
        name: 'default'
        properties: {
          addressPrefix: '10.43.0.0/26'
          networkSecurityGroup: { id: nsg.id }
        }
      }
    ]
  }
}

resource pip 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: '${name}-ip'
  location: location
  sku: { name: 'Standard' }
  properties: {
    publicIPAllocationMethod: 'Static'
    dnsSettings: { domainNameLabel: dnsLabel }
  }
}

resource nic 'Microsoft.Network/networkInterfaces@2024-05-01' = {
  name: '${name}-nic'
  location: location
  properties: {
    ipConfigurations: [
      {
        name: 'ipconfig'
        properties: {
          subnet: { id: vnet.properties.subnets[0].id }
          publicIPAddress: { id: pip.id }
          privateIPAllocationMethod: 'Dynamic'
        }
      }
    ]
  }
}

resource vm 'Microsoft.Compute/virtualMachines@2024-07-01' = {
  name: '${name}-vm'
  location: location
  properties: {
    hardwareProfile: { vmSize: vmSize }
    osProfile: {
      computerName: '${name}-vm'
      adminUsername: adminUsername
      customData: base64(cloudInit)
      linuxConfiguration: {
        disablePasswordAuthentication: true
        ssh: {
          publicKeys: [
            { path: '/home/${adminUsername}/.ssh/authorized_keys', keyData: adminPublicKey }
          ]
        }
      }
    }
    storageProfile: {
      imageReference: {
        publisher: 'Canonical'
        offer: 'ubuntu-24_04-lts'
        sku: 'server'
        version: 'latest'
      }
      osDisk: {
        createOption: 'FromImage'
        diskSizeGB: 32
        managedDisk: { storageAccountType: 'StandardSSD_LRS' }
        deleteOption: 'Delete'
      }
    }
    networkProfile: {
      networkInterfaces: [{ id: nic.id, properties: { deleteOption: 'Delete' } }]
    }
    securityProfile: {
      securityType: 'TrustedLaunch'
      uefiSettings: { secureBootEnabled: true, vTpmEnabled: true }
    }
  }
}

output fqdn string = pip.properties.dnsSettings.fqdn
output url string = 'https://${pip.properties.dnsSettings.fqdn}/demo'
output ssh string = 'ssh ${adminUsername}@${pip.properties.dnsSettings.fqdn}'
