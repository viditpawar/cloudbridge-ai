using '../application.bicep'

param appName = 'policy-assistant'
param environment = 'staging'
param location = 'eastus2'
param registryName = 'crcloudbridgesta'
param identityName = 'id-policy-sta'
param managedEnvironmentName = 'cae-cb-staging'
param repository = 'healthcare/policy-assistant'
// Synthetic reference for offline validation. An authorized release derives the published digest.
param imageReference = 'sha256:0606060606060606060606060606060606060606060606060606060606060606'
param cpu = '0.5'
param memory = '1Gi'
param minReplicas = 1
param maxReplicas = 3
param ingress = 'internal'
param tags = { owner: 'Clinical Platforms', team: 'Applied AI', 'cost-center': 'CC-1042', classification: 'internal' }
