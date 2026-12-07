@minLength(2)
@maxLength(31)
param appName string
@allowed(['development', 'staging', 'production'])
param environment string
param location string = resourceGroup().location
param registryName string
param identityName string
param managedEnvironmentName string
param repository string
param imageReference string
param cpu string
param memory string
@minValue(0)
@maxValue(10)
param minReplicas int
@minValue(1)
@maxValue(30)
param maxReplicas int
@allowed(['internal', 'external', 'disabled'])
param ingress string
param revisionSuffix string = ''
param stableRevision string = ''
param tags object
@description('Optional distinct, pre-authorized runtime identity resource ID for a Key Vault secret reference.')
param vaultIdentityId string = ''
@description('Optional Azure Key Vault secret URI. Supply a URI only.')
param keyVaultSecretUri string = ''

var digest = startsWith(imageReference, 'sha256:') && length(imageReference) == 71
resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: registryName
}

resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: identityName
}

resource managedEnvironment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: managedEnvironmentName
}

var registryServer = registry.properties.loginServer
var delimiter = digest ? '@' : ':'

module app './modules/container-app.bicep' = {
  name: 'container-app'
  params: {
    name: appName
    location: location
    tags: union(tags, { environment: environment })
    environmentId: managedEnvironment.id
    identityId: pullIdentity.id
    registryServer: registryServer
    image: '${registryServer}/${repository}${delimiter}${imageReference}'
    cpu: cpu
    memory: memory
    minReplicas: minReplicas
    maxReplicas: maxReplicas
    ingress: ingress
    revisionSuffix: revisionSuffix
    stableRevision: stableRevision
    vaultIdentityId: vaultIdentityId
    keyVaultSecretUri: keyVaultSecretUri
  }
}

output appName string = app.outputs.appName
