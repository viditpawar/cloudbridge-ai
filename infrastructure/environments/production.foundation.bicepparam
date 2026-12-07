using '../foundation.bicep'

param environment = 'production'
param location = 'eastus2'
param registryName = 'crcloudbridgepro'
param identityName = 'id-policy-pro'
param managedEnvironmentName = 'cae-cb-production'
param workspaceName = 'law-cb-production'
param repository = 'healthcare/policy-assistant'
param registryMode = 'AbacRepositoryPermissions'
param privateRegistry = true
// Illustrative resource ID. Replace with an approved existing subnet before any authorized deployment.
param infrastructureSubnetId = '/subscriptions/00000000-0000-4000-8000-000000000001/resourceGroups/rg-network-production/providers/Microsoft.Network/virtualNetworks/vnet-production/subnets/snet-aca'
param tags = { owner: 'Clinical Platforms', team: 'Applied AI', 'cost-center': 'CC-1042', classification: 'internal' }
