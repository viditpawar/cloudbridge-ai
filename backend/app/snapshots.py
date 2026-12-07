import re
from typing import Literal

from pydantic import model_validator

from .models import Model, ResourceEvidence, Source
from .policy import OWNERSHIP_TAGS
from .registry import DIGEST, REPOSITORY, TAG

MAX_SNAPSHOT_BYTES = 128 * 1024
REGISTRY_ID = re.compile(
    r"/subscriptions/[^/]+/resourceGroups/[^/]+/providers/Microsoft\.ContainerRegistry/registries/([a-z0-9]{5,50})",
    re.IGNORECASE,
)


class SnapshotDocument(Model):
    kind: Literal["cloudbridge.synthetic-snapshot"]
    version: Literal[1]
    evidence: ResourceEvidence

    @model_validator(mode="after")
    def synthetic_evidence(self):
        evidence = self.evidence
        if evidence.source != Source.simulated:
            raise ValueError("Only simulated resource evidence can be imported")
        if "approved" in evidence.model_fields_set:
            raise ValueError("Release approvals are recorded in the workspace and cannot be imported")
        if evidence.registry_id:
            match = REGISTRY_ID.fullmatch(evidence.registry_id.rstrip("/"))
            if not match or evidence.registry_login != f"{match[1].lower()}.azurecr.io":
                raise ValueError("Registry resource ID and login server must identify the same registry")
        if evidence.tags is not None and evidence.tags.keys() - {*OWNERSHIP_TAGS, "cost-center"}:
            raise ValueError("Only the workspace governance tags are supported in synthetic imports")
        inventory = evidence.registry_diagnostics.manifests
        if inventory is not None and any(
            not REPOSITORY.fullmatch(repository)
            or any(not (DIGEST.fullmatch(ref) or TAG.fullmatch(ref)) for ref in refs)
            for repository, refs in inventory.items()
        ):
            raise ValueError(
                "Manifest inventory requires valid OCI repository names and tags or SHA-256 digests"
            )
        return self


def export_snapshot(evidence: ResourceEvidence) -> dict:
    return {
        "kind": "cloudbridge.synthetic-snapshot",
        "version": 1,
        "evidence": evidence.model_dump(mode="json", exclude={"approved"}),
    }
