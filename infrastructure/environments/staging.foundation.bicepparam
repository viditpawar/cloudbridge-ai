using '../foundation.bicep'

param environment = 'staging'
param location = 'eastus2'
param registryName = 'crcloudbridgesta'
param identityName = 'id-policy-sta'
param managedEnvironmentName = 'cae-cb-staging'
param workspaceName = 'law-cb-staging'
param repository = 'healthcare/policy-assistant'
param registryMode = 'AbacRepositoryPermissions'
param privateRegistry = true
// Illustrative resource ID. Replace with an approved existing subnet before any authorized deployment.
param infrastructureSubnetId = '/subscriptions/00000000-0000-4000-8000-000000000001/resourceGroups/rg-network-staging/providers/Microsoft.Network/virtualNetworks/vnet-staging/subnets/snet-aca'
param tags = { owner: 'Clinical Platforms', team: 'Applied AI', 'cost-center': 'CC-1042', classification: 'internal' }
