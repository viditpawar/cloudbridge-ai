from .models import Report, Status

# The sequence describes dependencies. Only the centrally evaluated findings can color them.
NODES = (
    ("github", "GitHub Actions", "Delivery workflow", ("OIDC-001",)),
    ("oidc", "Microsoft Entra ID", "OIDC federation", ("OIDC-001",)),
    ("aca", "Azure Container Apps", "Application revision", ("DRIFT-001", "HEALTH-001")),
    ("identity", "Managed identity", "User-assigned identity", ("IDENTITY-001",)),
    ("acr", "Container Registry", "Private image", ("ACR-003", "ACR-004", "ACR-006", "ACR-007", "ACR-008")),
)
LINKS = (
    ("federation", "github", "oidc", "OIDC trust", ("OIDC-001",)),
    ("release", "oidc", "aca", "Release target", ("DRIFT-001",)),
    ("attachment", "aca", "identity", "Identity binding", ("IDENTITY-001", "IDENTITY-002", "ACR-001")),
    ("pull", "identity", "acr", "Pull authorization", ("ACR-002",)),
    (
        "access",
        "aca",
        "acr",
        "Token, network and manifest",
        ("ACR-003", "ACR-004", "ACR-005", "ACR-006", "ACR-007", "ACR-008"),
    ),
)


def topology(report: Report | None) -> dict:
    findings = {item.id: item.status for item in report.findings} if report else {}

    def status(rule_ids: tuple[str, ...]) -> Status:
        states = [findings.get(rule_id, Status.unknown) for rule_id in rule_ids]
        return next(
            state
            for state in (
                Status.failed,
                Status.unknown,
                Status.warning,
                Status.passed,
                Status.na,
            )
            if state in states
        )

    return {
        "nodes": [
            {"id": key, "label": label, "detail": detail, "status": status(rules), "rule_ids": rules}
            for key, label, detail, rules in NODES
        ],
        "links": [
            {
                "id": key,
                "from": source,
                "to": target,
                "label": label,
                "status": status(rules),
                "rule_ids": rules,
            }
            for key, source, target, label, rules in LINKS
        ],
    }
