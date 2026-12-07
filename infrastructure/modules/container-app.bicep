param name string
param location string
param tags object
param environmentId string
param identityId string
param registryServer string
param image string
param cpu string
param memory string
param minReplicas int
param maxReplicas int
@allowed(['internal', 'external', 'disabled'])
param ingress string
param revisionSuffix string
param stableRevision string
param vaultIdentityId string
param keyVaultSecretUri string

var exposed = ingress != 'disabled'
var hasSecretReference = !empty(vaultIdentityId) && !empty(keyVaultSecretUri)
var pullIdentity = {
  '${identityId}': {}
}
var secretsIdentity = hasSecretReference ? {
  '${vaultIdentityId}': {}
} : {}
var keyVaultSettings = hasSecretReference ? {
  secrets: [
    { name: 'policy-setting', keyVaultUrl: keyVaultSecretUri, identity: vaultIdentityId }
  ]
} : {}
var traffic = empty(stableRevision) ? [
  { latestRevision: true, weight: 100 }
] : [
  { revisionName: stableRevision, weight: 100 }
]

resource app 'Microsoft.App/containerApps@2025-01-01' = {
  name: name
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: union(pullIdentity, secretsIdentity)
  }
  properties: {
    managedEnvironmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: union({
      activeRevisionsMode: 'Multiple'
      identitySettings: concat([
        { identity: identityId, lifecycle: 'None' }
      ], hasSecretReference ? [
        { identity: vaultIdentityId, lifecycle: 'Main' }
      ] : [])
      registries: [
        { server: registryServer, identity: identityId }
      ]
    }, exposed ? {
      ingress: {
        external: ingress == 'external'
        targetPort: 8080
        transport: 'auto'
        allowInsecure: false
        traffic: traffic
      }
    } : {}, keyVaultSettings)
    template: {
      revisionSuffix: empty(revisionSuffix) ? null : revisionSuffix
      containers: [
        {
          name: 'policy-assistant'
          image: image
          env: hasSecretReference ? [
            { name: 'POLICY_SERVICE_SETTING', secretRef: 'policy-setting' }
          ] : []
          resources: {
            cpu: json(cpu)
            memory: memory
          }
          probes: [
            { type: 'Startup', httpGet: { path: '/healthz', port: 8080 }, periodSeconds: 5, failureThreshold: 18 }
            { type: 'Liveness', httpGet: { path: '/healthz', port: 8080 }, periodSeconds: 15, failureThreshold: 3 }
            { type: 'Readiness', httpGet: { path: '/readyz', port: 8080 }, periodSeconds: 5, failureThreshold: 3 }
          ]
        }
      ]
      scale: {
        minReplicas: minReplicas
        maxReplicas: maxReplicas
      }
    }
  }
}

output appName string = app.name
