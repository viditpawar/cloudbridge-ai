# Security and governance

| Area | Control |
| --- | --- |
| Authentication | The demo binds to loopback and uses synthetic configuration. The future Azure workflow uses Entra workload identity federation with a GitHub environment-bound OIDC subject. |
| Registry privileges | Give the pull identity registry-scope AcrPull in conventional mode or repository-scoped Repository Reader in ABAC mode. Keep publishing permissions separate. ACR disables admin credentials and anonymous access. |
| Application privileges | Configure the pull identity with lifecycle None so it is available to the pull mechanism without exposing its token endpoint to app code. Use a dedicated runtime identity for optional Key Vault or AI access. |
| Network | Internal ingress is the default. Staging and production require approved private network setup. Confirm routing, private endpoints, private DNS and runner reachability in the approved environment. |
| Secrets and encryption | Use TLS ingress and managed identities. Keep secrets in an approved vault with RBAC and purge protection. Review encryption and key ownership according to organizational requirements. |
| Logging and audit | Log Analytics collects Container Apps system and console logs in the future deployment. Avoid request text, credentials, sensitive identifiers, and document content in logs. The sample service suppresses query text. Demo audit data is in memory. |
| Change control | The workload team owns application settings. Central Cloud Engineering reviews privileged assignment changes and production releases. The local approval button represents that gate in simulation. |
| Cost ownership | Tag owner, team, environment, classification and cost center. Review ACR tier, log ingestion, ACA scaling, private network costs and budgets before any separately authorized cloud use. |

The sample uses fictional operational documents and contains no patient data. Real healthcare compliance requires organizational policies, applicable agreements, architecture review, controls validation, incident response procedures, data retention decisions, and operational evidence. Escalate a failed image pull with the identity principal, registry mode, exact image, revision, and non-sensitive logs to the platform owner.

For a future Azure AI Foundry-backed workload, give a dedicated identity only the project or inference permissions the app needs. Use approved private endpoints and DNS, configure monitored access to approved models, and define data retention, log redaction and operational ownership before enabling inference. Treat AI Foundry access and model charges as a separate future authorization.

[Azure Container Apps security](https://learn.microsoft.com/azure/container-apps/security) · [Azure OIDC federation](https://learn.microsoft.com/azure/developer/github/connect-from-azure-openid-connect)
