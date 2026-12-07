using '../foundation.bicep'

param environment = 'development'
param location = 'eastus2'
param registryName = 'crcloudbridgedev'
param identityName = 'id-policy-dev'
param managedEnvironmentName = 'cae-cb-development'
param workspaceName = 'law-cb-development'
param repository = 'healthcare/policy-assistant'
param registryMode = 'LegacyRegistryPermissions'
param privateRegistry = false
// Illustrative resource ID. Replace with an approved existing subnet before any authorized deployment.
param infrastructureSubnetId = ''
param tags = { owner: 'Clinical Platforms', team: 'Applied AI', 'cost-center': 'CC-1042', classification: 'internal' }
