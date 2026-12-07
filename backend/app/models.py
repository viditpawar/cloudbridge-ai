from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Environment(StrEnum):
    development = "development"
    staging = "staging"
    production = "production"


class Source(StrEnum):
    simulated = "simulated"
    configuration = "configuration-derived"
    azure = "azure-verified"


class Status(StrEnum):
    passed = "Passed"
    failed = "Failed"
    warning = "Warning"
    unknown = "Unknown"
    na = "Not applicable"


RegistryMode = Literal["RBAC", "RBAC + ABAC"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$", max_length=31)]
RegistryName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{5,50}\.azurecr\.io$")]


class Request(Model):
    app_name: Slug
    display_name: Text
    team: Text
    environment: Environment
    region: Literal["eastus2", "centralus", "westus3"]
    registry: RegistryName
    repository: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    reference: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    identity: Slug
    cpu: float = Field(gt=0, le=4)
    memory_gib: float = Field(gt=0, le=8)
    min_replicas: int = Field(ge=0, le=10)
    max_replicas: int = Field(ge=1, le=30)
    ingress: Literal["internal", "external", "disabled"]
    classification: Literal["public", "internal", "restricted"]
    owner: Text
    cost_center: Annotated[str, StringConstraints(max_length=40)] = ""
    monitoring_required: bool = True
    ai_dependency: Literal["none", "Azure AI Foundry"] = "none"

    @model_validator(mode="after")
    def replica_order(self):
        if self.min_replicas > self.max_replicas:
            raise ValueError("Maximum replicas must be at least the minimum")
        return self


class Identity(Model):
    resource_id: str
    principal_id: str


class RoleAssignment(Model):
    principal_id: str
    scope: str
    role: str
    repository: str | None = None
    condition_supported: bool = True
    propagated: bool | None = None


class ObservedTarget(Model):
    app_name: Slug | None = None
    environment: Environment | None = None
    region: Literal["eastus2", "centralus", "westus3"] | None = None
    ingress: Literal["internal", "external", "disabled"] | None = None
    repository: str | None = None
    reference: str | None = None


class RegistryDiagnostics(Model):
    manifests: dict[str, list[str]] | None = None
    path: Literal["public", "private"] | None = None
    firewall_allows_pull: bool | None = None
    private_endpoint_connected: bool | None = None
    private_endpoint_reachable: bool | None = None
    login_dns_resolves: bool | None = None
    data_dns_resolves: bool | None = None


class FederationEvidence(Model):
    issuer: str | None = None
    subject: str | None = None
    audience: str | None = None


class ResourceEvidence(Model):
    source: Source
    description: str
    registry_id: str | None = None
    registry_login: RegistryName | None = None
    registry_mode: RegistryMode | None = None
    arm_tokens: bool | None = None
    identity: Identity | None = None
    identity_inventory_complete: bool = False
    attached_identities: list[str] | None = None
    registry_identity: str | None = None
    registry_configuration_known: bool = False
    assignments: list[RoleAssignment] | None = None
    assignments_complete: bool = False
    tags: dict[str, str] | None = None
    probes: list[str] | None = None
    workspace: str | None = None
    monitoring_known: bool = False
    inline_secret_fields: list[str] | None = None
    approved: bool | None = None
    private_network: bool | None = None
    private_dns: bool | None = None
    target: ObservedTarget | None = None
    registry_diagnostics: RegistryDiagnostics = Field(default_factory=RegistryDiagnostics)
    federation: FederationEvidence | None = None


class Finding(Model):
    id: str
    name: str
    category: str
    status: Status
    severity: Literal["blocking", "advisory"]
    explanation: str
    evidence: dict[str, str]
    remediation: str
    privileged_approval: bool
    source: Source
    evidence_source: str
    diagnostic_code: str | None = None


class Report(Model):
    outcome: Literal["ready", "blocked", "review"]
    passed: int
    blocking: int
    warnings: int
    findings: list[Finding]


class Proposal(Model):
    role: str
    principal: str
    identity: str
    registry: str
    scope: str
    repository: str | None
    privileged_approval: bool = True
    expected_outcome: str
    bicep: str


class Revision(Model):
    name: str
    health: Literal["Healthy", "Unhealthy"]
    traffic: int


class Activity(Model):
    action: str
    detail: str
    request_id: str
    time: str
    simulated: bool
