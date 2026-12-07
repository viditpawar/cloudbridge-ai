# Azure deployment reference

The local project uses zero cloud resources. The commands below are for a separately authorized future Azure change. Creation of ACR, Container Apps, Log Analytics, private networking, Key Vault or a cloud runner can generate charges. CloudBridge operates at $0.00 using the local workflow.

## Local verification

Use the standalone Bicep CLI and Python environment to run `python -m scripts.validate_iac --bicep /path/to/bicep`. This compiles templates and parameter files locally and validates the example policy. `actionlint` validates workflow definitions. Generated app parameter JSON can be checked with `--parameters path/to/parameters.json`.

## Future prerequisites

- Approve the actual Azure cost, change scope, target tenant, region and resource group. Use separate development, staging, and production configurations and register the required resource providers through Cloud Engineering.
- Review `infrastructure/environments/*.foundation.bicepparam`. Replace placeholder names, owner and cost-center values, and synthetic subnet IDs. Approve the delegated Container Apps subnet and configure centrally managed private endpoints and DNS for the registry, its regional data endpoints, and optional Key Vault. The runner needs the registry path for publication. The Container Apps environment needs its own approved path for pulls. [ACR Private Link](https://learn.microsoft.com/azure/container-registry/container-registry-private-link)
- Use a privileged, time-bounded foundation operator for role assignment creation. The release principal requires only the resource-group deployment and Container Apps operations needed for the release, managed identity assignment over the approved identity, and read access to existing foundation resources. Grant ACR publishing separately with AcrPush in conventional mode or repository-scoped Container Registry Repository Writer in ABAC mode.
- Configure GitHub environments named `development`, `staging`, and `production`. Restrict releases to protected `main`. Configure required reviewers and prevent self-review for production. Configure a federated credential per environment scoped to `repo:viditpawar/cloudbridge-ai:environment:<environment>` with audience `api://AzureADTokenExchange`. Grant OIDC and runner access only after approval.
- Use a dedicated Linux self-hosted runner labeled `cloudbridge-azure`, with Python, Bicep, Azure CLI with Container Apps commands, Docker, Trivy, and jq. Set environment variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP`, `AZURE_REGISTRY_NAME`, `AZURE_IDENTITY_NAME`, `AZURE_MANAGED_ENVIRONMENT`, and `AZURE_ENVIRONMENT_AUTHORIZED` as GitHub environment variables. The last value must equal the environment name. Client, tenant, and subscription IDs identify the federation setup.
- If the workload needs Key Vault, configure `keyVaultSecretUri` and `vaultIdentityId` together in approved application parameters. Grant the dedicated identity Key Vault Secrets User at the approved scope. Verify vault routing and DNS before creating a revision.

[Azure OIDC federation](https://learn.microsoft.com/azure/developer/github/connect-from-azure-openid-connect) · [Key Vault references](https://learn.microsoft.com/azure/container-apps/manage-secrets)

## Separately authorized foundation

An authorized operator can compile and inspect the foundation, preview it, then create it with the approved parameter file. The placeholders below require environment-specific values.

```bash
bicep build infrastructure/foundation.bicep --outfile foundation.json
bicep build-params infrastructure/environments/development.foundation.bicepparam --outfile foundation.parameters.json
az deployment group what-if -g "$RESOURCE_GROUP" -f foundation.json -p @foundation.parameters.json
az deployment group create -g "$RESOURCE_GROUP" -f foundation.json -p @foundation.parameters.json
```

Confirm the registry permission mode, ARM token policy and role assignment against the identity principal. Allow time for propagation and verify the exact target repository before deploying the first app revision. Review inherited scopes, group membership, deny assignments, and custom role or ABAC conditions in Azure before adding an assignment. A registry login alone does not verify repository publication or pull access. [ACR managed identity authentication](https://learn.microsoft.com/azure/container-registry/container-registry-authentication-managed-identity) · [Azure RBAC propagation](https://learn.microsoft.com/azure/role-based-access-control/troubleshooting)

## Separately authorized application release

The workflow requires the repository variable `AZURE_DEPLOYMENT_ENABLED=true`, authorization for the selected environment, manual dispatch on `main`, and the explicit confirmation input. Keep the variable unset for local development. Use **what-if** to preview the reviewed app template. A **release** builds and scans the sample, publishes a tag unique to the Git commit and workflow attempt, resolves its digest, previews ARM changes, and deploys a candidate revision.

### Candidate health and traffic

- Application-level internal ingress limits HTTP requests to peers in the same Container Apps environment. A runner elsewhere in the VNet can receive a proxy 404 even when the app is healthy. An internal managed environment sets a separate network boundary. Keep the workload’s approved application ingress scope. [Application ingress and environment visibility](https://learn.microsoft.com/azure/container-apps/ingress-how-to)
- Container Apps executes the configured HTTP readiness probe against the container’s `/readyz` on port 8080. The workflow reads Azure’s management-plane revision response and requires the exact candidate and digest, the expected probe definition, an active provisioned and running revision, a positive replica count, Healthy status, and the expected traffic weight. This path avoids runner-to-app ingress. Any independent HTTP check of app-internal ingress requires a verifier in the same Container Apps environment. [Container Apps health probes](https://learn.microsoft.com/azure/container-apps/health-probes) · [Revision status fields](https://learn.microsoft.com/azure/container-apps/revisions)
- An existing release needs one healthy revision at 100% traffic and Multiple revision mode. The workflow keeps that route while waiting for the candidate at 0%, then verifies the candidate again at 100%. It rejects releases with disabled ingress or a candidate configured to scale to zero. The first release has no fallback revision and requires an approved bootstrap window.
- On failure after a deployment attempt, the workflow tries to restore 100% traffic to the previous revision. Changes to shared app configuration, including secret references and registry settings, require a separate review and recovery plan. The CI runner cannot restore those settings by switching traffic.
- Local tests validate representative revision JSON and the shell and workflow structure. Actual response shape for a zero-traffic revision, propagation timing, effective ACR access, platform health transitions, DNS, and traffic promotion or rollback require a separately authorized Azure verification. Missing health or traffic fields cause the release gate to fail closed.

For operator recovery with Multiple revision mode, activate the known healthy revision if needed, send it 100% of ingress traffic, and verify its health before deactivating a bad candidate.

```bash
az containerapp revision activate -g "$RESOURCE_GROUP" -n "$APP_NAME" --revision "$PREVIOUS_REVISION"
az containerapp ingress traffic set -g "$RESOURCE_GROUP" -n "$APP_NAME" --revision-weight "$PREVIOUS_REVISION=100"
az containerapp revision show -g "$RESOURCE_GROUP" -n "$APP_NAME" --revision "$PREVIOUS_REVISION" --query properties.healthState
```

[Azure Container Apps traffic splitting](https://learn.microsoft.com/azure/container-apps/traffic-splitting)
