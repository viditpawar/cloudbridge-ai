param registryName string
param principalId string
@allowed(['LegacyRegistryPermissions', 'AbacRepositoryPermissions'])
param mode string
@minLength(1)
param repository string

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: registryName
}

var abac = mode == 'AbacRepositoryPermissions'
var roleId = abac ? 'b93aa761-3e63-49ed-ac28-beffa264f7ac' : '7f951dda-4ed3-4680-a7ca-43fe172d538d'
var repositoryCondition = '''
(
  (
    !(ActionMatches{'Microsoft.ContainerRegistry/registries/repositories/content/read'})
    AND !(ActionMatches{'Microsoft.ContainerRegistry/registries/repositories/metadata/read'})
  )
  OR
  (
    @Request[Microsoft.ContainerRegistry/registries/repositories:name] StringEqualsIgnoreCase '{repositoryName}'
  )
)
'''

resource pull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, principalId, roleId, abac ? repository : '')
  scope: registry
  properties: union({
    principalId: principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roleId)
  }, abac ? {
    conditionVersion: '2.0'
    condition: replace(repositoryCondition, '{repositoryName}', repository)
  } : {})
}
