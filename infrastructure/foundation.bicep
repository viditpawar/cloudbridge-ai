@allowed(['development', 'staging', 'production'])
param environment string
param location string = resourceGroup().location
param registryName string
param identityName string
param managedEnvironmentName string
param workspaceName string
param repository string
@allowed(['LegacyRegistryPermissions', 'AbacRepositoryPermissions'])
param registryMode string = 'AbacRepositoryPermissions'
param tags object
@description('Pre-approved delegated subnet. Required for staging and production.')
param infrastructureSubnetId string = ''
param privateRegistry bool = true
@description('Optional private Key Vault name. Networking is centrally managed.')
param keyVaultName string = ''

var resourceTags = union(tags, { environment: environment })

module registry './modules/registry.bicep' = {
  name: 'registry'
  params: {
    name: registryName
    location: location
    tags: resourceTags
    mode: registryMode
    privateOnly: privateRegistry
  }
}

resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
  tags: resourceTags
}

module pull './modules/registry-pull.bicep' = {
  name: 'authorize-workload-image-pull'
  dependsOn: [registry]
  params: {
    registryName: registryName
    principalId: pullIdentity.properties.principalId
    mode: registryMode
    repository: repository
  }
}

module compute './modules/environment.bicep' = {
  name: 'container-apps-environment'
  params: {
    name: managedEnvironmentName
    workspaceName: workspaceName
    location: location
    tags: resourceTags
    infrastructureSubnetId: infrastructureSubnetId
  }
}

module vault './modules/key-vault.bicep' = if (!empty(keyVaultName)) {
  name: 'private-key-vault'
  params: {
    name: keyVaultName
    location: location
    tags: resourceTags
  }
}

output registryResourceId string = registry.outputs.id
output identityPrincipalId string = pullIdentity.properties.principalId
