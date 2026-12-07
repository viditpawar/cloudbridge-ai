from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import RLock
from uuid import uuid4

from .adapters import (
    SCENARIO_BY_ID,
    EvidenceAdapter,
    Scenario,
    failed_revisions,
    scenario_request,
)
from .comparison import compare
from .models import Activity, Report, Request, ResourceEvidence, Revision
from .remediation import apply_proposal, proposal_for
from .topology import topology
from .validation import validate


class Conflict(ValueError):
    pass


@dataclass
class Deployment:
    id: str
    request: Request
    scenario: Scenario | None
    evidence: ResourceEvidence
    report: Report | None = None
    revisions: list[Revision] = field(default_factory=list)
    state: str = "Submitted"
    guided: bool = False
    approved: bool = False
    timeline: list[str] = field(default_factory=lambda: ["Configuration submitted"])

    def snapshot(self) -> dict:
        return {
            "id": self.id,
            "request": self.request,
            "scenario": self.scenario.id if self.scenario else None,
            "evidence": self.evidence,
            "report": self.report,
            "revisions": self.revisions,
            "state": self.state,
            "timeline": self.timeline,
            "simulation": True,
            "proposal": proposal_for(self.request, self.evidence) if self.report else None,
            "comparison": compare(self.request, self.evidence),
            "topology": topology(self.report),
            "guided": self.guided,
        }


class Workspace:
    def __init__(self, adapter: EvidenceAdapter):
        self.adapter = adapter
        self.lock = RLock()
        self.requests: dict[str, Deployment] = {}
        self.activity: list[Activity] = []
        self.reset()

    def reset(self) -> None:
        self.requests.clear()
        self.activity.clear()
        for key in ("healthy", "production", "rollback", "acr-pull"):
            record = self.load(key, key)
            self.check(record)
            if key == "rollback":
                record.state = "Deployment failed"

    def event(self, record: Deployment, action: str, detail: str, *, simulated: bool) -> None:
        self.activity.insert(
            0,
            Activity(
                action=action,
                detail=detail,
                request_id=record.id,
                time=datetime.now(UTC).isoformat(),
                simulated=simulated,
            ),
        )

    def create(
        self, request: Request, scenario: Scenario | None = None, key: str | None = None
    ) -> Deployment:
        record = Deployment(key or uuid4().hex, request, scenario, self.adapter.inspect(request, scenario))
        self.requests[record.id] = record
        if scenario and scenario.issue == "rollback":
            record.state = "Deployment failed"
            record.revisions = failed_revisions()
            record.timeline.extend(
                [
                    "Prior revision serving traffic",
                    "Candidate image published",
                    "Candidate deployed at 10% traffic",
                    "Health verification failed",
                ]
            )
            self.event(
                record,
                "Health verification failed",
                "The previous healthy revision is serving traffic.",
                simulated=True,
            )
        else:
            self.event(record, "Configuration submitted", request.display_name, simulated=False)
        return record

    def load(self, scenario_id: str, key: str | None = None) -> Deployment:
        scenario = SCENARIO_BY_ID[scenario_id]
        return self.create(scenario_request(scenario), scenario, key)

    def start_demo(self, previous: Deployment | None = None) -> Deployment:
        if previous and not previous.guided:
            raise Conflict("Only a guided demonstration can be reset")
        record = self.load("acr-pull")
        record.guided = True
        if previous:
            self.event(
                record,
                "Guided demo reset",
                "A fresh snapshot replaced the active demonstration.",
                simulated=True,
            )
        return record

    def edit(self, record: Deployment, request: Request) -> None:
        if record.request == request:
            return
        if record.state in {"Deployment failed", "Rolled back", "Deployed"}:
            raise Conflict("Create a new request for a different deployment revision")
        record.request = request
        record.approved = False
        record.report = None
        record.state = "Submitted"
        record.timeline.append("Configuration updated")
        self.event(record, "Configuration updated", request.display_name, simulated=False)

    def replace_evidence(self, record: Deployment, evidence: ResourceEvidence) -> None:
        if record.state in {"Deployment failed", "Rolled back", "Deployed"}:
            raise Conflict("Create a new request to inspect another snapshot after deployment")
        record.evidence = evidence.model_copy(update={"description": "Imported synthetic Azure snapshot"})
        record.approved = False
        record.report = None
        record.state = "Submitted"
        record.timeline.append("Synthetic snapshot imported")
        self.event(record, "Synthetic snapshot imported", record.request.display_name, simulated=True)

    def check(self, record: Deployment) -> None:
        observed = record.evidence.model_copy(update={"approved": record.approved})
        record.report = validate(record.request, observed)
        if record.state not in {"Deployment failed", "Rolled back", "Deployed"}:
            record.state = {
                "ready": "Ready for simulation",
                "review": "Awaiting approval",
                "blocked": "Blocked",
            }[record.report.outcome]
        record.timeline.append(f"Readiness validation: {record.report.outcome}")
        self.event(
            record,
            "Readiness validation",
            f"{record.request.display_name} · {record.report.outcome}",
            simulated=False,
        )

    def remediate(self, record: Deployment) -> None:
        proposal = proposal_for(record.request, record.evidence) if record.report else None
        if not proposal:
            raise Conflict("Run readiness validation before applying an outstanding pull assignment")
        apply_proposal(record.evidence, proposal)
        record.report = None
        record.state = "Needs revalidation"
        record.timeline.append("Simulated registry role assigned")
        self.event(
            record, "Simulated role assignment", f"{proposal.role} · {proposal.registry}", simulated=True
        )

    def approve(self, record: Deployment) -> None:
        if record.state != "Awaiting approval" or record.evidence.source != "simulated":
            raise Conflict("Production simulation requires a completed infrastructure review")
        record.approved = True
        record.timeline.append("Simulated Cloud Engineering approval")
        self.event(record, "Simulated production approval", record.request.display_name, simulated=True)
        self.check(record)

    def deploy(self, record: Deployment) -> None:
        if record.state != "Ready for simulation" or not record.report or record.report.outcome != "ready":
            raise Conflict("A current, ready validation report is required")
        record.state = "Deployed"
        record.revisions = [
            Revision(name=f"{record.request.app_name}--{record.id[:8]}", health="Healthy", traffic=100)
        ]
        record.timeline.extend(
            [
                "Infrastructure review complete",
                "Image publication simulated",
                "Application deployment simulated",
                "Health verification passed",
                "Deployment completed",
            ]
        )
        self.event(record, "Simulated deployment completed", record.revisions[0].name, simulated=True)

    def rollback(self, record: Deployment) -> None:
        target = next(
            (revision for revision in reversed(record.revisions) if revision.health == "Healthy"), None
        )
        if record.state != "Deployment failed" or target is None:
            raise Conflict("Rollback requires a failed candidate and a previous healthy revision")
        for revision in record.revisions:
            revision.traffic = 100 if revision is target else 0
        record.state = "Rolled back"
        record.timeline.append(f"Simulated rollback to {target.name}")
        self.event(record, "Simulated rollback completed", f"{target.name} · 100% traffic", simulated=True)
