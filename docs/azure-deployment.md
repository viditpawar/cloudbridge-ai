# Azure deployment reference

The local project uses zero cloud resources. The commands below are for a separately authorized future Azure change. Creation of ACR, Container Apps, Log Analytics, private networking, Key Vault or a cloud runner can generate charges. CloudBridge operates at $0.00 using the local workflow.

## Local verification

Use the standalone Bicep CLI and Python environment to run `python -m scripts.validate_iac --bicep /path/to/bicep`. This compiles templates and parameter files locally and validates the example policy. `actionlint` validates workflow definitions. Generated app parameter JSON can be checked with `--parameters path/to/parameters.json`.

## Future prerequisites

- Approve the actual Azure cost, change scope, target tenant, region and resource group. Use separate development, staging, and production configurations and register the required resource providers through Cloud Engineering.
- Review `infrastructure/environments/*.foundation.bicepparam`. Replace placeholder names, owner and cost-center values, and synthetic subnet IDs. Approve the delegated Container Apps subnet and configure the centrally owned Private Link endpoints and DNS for private registries and optional Key Vault. Ensure the deployment runner and runtime can resolve and reach the private registry and revision endpoints.
- Use a privileged, time-bounded foundation operator for role assignment creation. The release principal requires only the resource-group deployment and Container Apps operations needed for the release, managed identity assignment over the approved identity, and read access to existing foundation resources. Grant ACR publishing separately with AcrPush in conventional mode or repository-scoped Container Registry Repository Writer in ABAC mode.
- Configure GitHub environments named `development`, `staging`, and `production`. Restrict releases to protected `main`. Configure required reviewers and prevent self-review for production. Configure a federated credential per environment scoped to `repo:viditpawar/cloudbridge-ai:environment:<environment>` with audience `api://AzureADTokenExchange`. Grant OIDC and runner access only after approval.
- Use a dedicated Linux self-hosted runner labeled `cloudbridge-azure`, with Python, Bicep, Azure CLI with Container Apps commands, Docker, Trivy, jq and curl. Set environment variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP`, `AZURE_REGISTRY_NAME`, `AZURE_IDENTITY_NAME`, `AZURE_MANAGED_ENVIRONMENT`, and `AZURE_ENVIRONMENT_AUTHORIZED` as GitHub environment variables. The last value must equal the environment name. Client, tenant, and subscription IDs identify the federation setup.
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

Confirm the registry permission mode, ARM token policy and the role assignment against the identity principal. A successful ARM deployment is distinct from authorization propagation. Verify ACR authorization over the actual target repository before deploying the first app revision. [ACR managed identity authentication](https://learn.microsoft.com/azure/container-registry/container-registry-authentication-managed-identity)

## Separately authorized application release

The workflow requires the repository variable `AZURE_DEPLOYMENT_ENABLED=true`, authorization for the selected environment, manual dispatch on `main`, and the explicit confirmation input. Keep the variable unset for ordinary local development. Use **what-if** to preview the reviewed app template. A **release** builds and scans the sample workload, publishes a Git-commit tag, resolves its digest, previews ARM changes, and deploys a candidate revision. For an existing release it holds ingress traffic on the healthy revision until the candidate reports healthy and serves its readiness endpoint. An authorized first rollout has no previous revision to protect. Use a reviewed deployment window for bootstrap.

For operator recovery with Multiple revision mode, activate the known healthy revision if needed, send it 100% of ingress traffic, and verify its health before deactivating a bad candidate. Preserve the change evidence and review changes to shared app configuration separately.

```bash
az containerapp revision activate -g "$RESOURCE_GROUP" -n "$APP_NAME" --revision "$PREVIOUS_REVISION"
az containerapp ingress traffic set -g "$RESOURCE_GROUP" -n "$APP_NAME" --revision-weight "$PREVIOUS_REVISION=100"
az containerapp revision show -g "$RESOURCE_GROUP" -n "$APP_NAME" --revision "$PREVIOUS_REVISION" --query properties.healthState
```

[Azure Container Apps traffic splitting](https://learn.microsoft.com/azure/container-apps/traffic-splitting)
