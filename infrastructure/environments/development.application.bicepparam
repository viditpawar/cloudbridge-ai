using '../application.bicep'

param appName = 'policy-assistant'
param environment = 'development'
param location = 'eastus2'
param registryName = 'crcloudbridgedev'
param identityName = 'id-policy-dev'
param managedEnvironmentName = 'cae-cb-development'
param repository = 'healthcare/policy-assistant'
// Synthetic reference for offline validation. An authorized release derives the published digest.
param imageReference = 'git-6f12b8a'
param cpu = '0.5'
param memory = '1Gi'
param minReplicas = 1
param maxReplicas = 3
param ingress = 'internal'
param tags = { owner: 'Clinical Platforms', team: 'Applied AI', 'cost-center': 'CC-1042', classification: 'internal' }
