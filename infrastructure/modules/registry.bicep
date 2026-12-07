@minLength(5)
@maxLength(50)
param name string
param location string
param tags object
@allowed(['LegacyRegistryPermissions', 'AbacRepositoryPermissions'])
param mode string
param privateOnly bool = true

resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' = {
  name: name
  location: location
  tags: tags
  sku: {
    name: privateOnly ? 'Premium' : 'Basic'
  }
  properties: {
    adminUserEnabled: false
    anonymousPullEnabled: false
    publicNetworkAccess: privateOnly ? 'Disabled' : 'Enabled'
    networkRuleBypassOptions: 'None'
    roleAssignmentMode: mode
    policies: {
      azureADAuthenticationAsArmPolicy: {
        status: 'enabled'
      }
    }
  }
}

output id string = registry.id
