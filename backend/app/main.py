from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi import Request as HttpRequest
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from pydantic import ValidationError

from .adapters import SCENARIOS, EvidenceAdapter, SimulatedAzureAdapter, default_request
from .exports import deployment_parameters
from .models import Request
from .policy import POLICIES, RESPONSIBILITIES
from .service import Conflict, Workspace
from .snapshots import MAX_SNAPSHOT_BYTES, SnapshotDocument, export_snapshot


def create_app(adapter: EvidenceAdapter | None = None) -> FastAPI:
    api = FastAPI(title="CloudBridge AI", version="0.1.0")
    workspace = Workspace(adapter or SimulatedAzureAdapter())

    def get_record(request_id):
        if request_id not in workspace.requests:
            raise HTTPException(404, "Deployment request not found")
        return workspace.requests[request_id]

    @api.get("/api/health")
    def health():
        return {"status": "ok", "mode": "simulation"}

    @api.get("/api/workspace")
    def overview():
        with workspace.lock:
            return jsonable_encoder(
                {
                    "scenarios": [asdict(scenario) for scenario in SCENARIOS],
                    "requests": [item.snapshot() for item in reversed(workspace.requests.values())],
                    "activity": workspace.activity,
                    "defaults": default_request(),
                    "policies": {name: asdict(policy) for name, policy in POLICIES.items()},
                    "responsibilities": RESPONSIBILITIES,
                }
            )

    @api.post("/api/requests", status_code=201)
    def create(request: Request):
        with workspace.lock:
            return workspace.create(request).id

    @api.post("/api/scenarios/{scenario_id}", status_code=201)
    def scenario(scenario_id: str):
        with workspace.lock:
            try:
                return workspace.load(scenario_id).id
            except KeyError as exc:
                raise HTTPException(404, "Unknown scenario") from exc

    @api.post("/api/demo", status_code=201)
    def start_demo():
        with workspace.lock:
            return workspace.start_demo().id

    @api.post("/api/demo/{request_id}/reset", status_code=201)
    def reset_demo(request_id: str):
        with workspace.lock:
            try:
                return workspace.start_demo(get_record(request_id)).id
            except Conflict as exc:
                raise HTTPException(409, str(exc)) from exc

    @api.put("/api/requests/{request_id}")
    def update(request_id: str, request: Request):
        with workspace.lock:
            record = get_record(request_id)
            try:
                workspace.edit(record, request)
            except Conflict as exc:
                raise HTTPException(409, str(exc)) from exc
            return record.id

    @api.post("/api/requests/{request_id}/{action}")
    def act(request_id: str, action: str):
        handler = {
            "validate": workspace.check,
            "remediate": workspace.remediate,
            "approve": workspace.approve,
            "deploy": workspace.deploy,
            "rollback": workspace.rollback,
        }.get(action)
        if handler is None:
            raise HTTPException(404, "Unknown deployment action")
        with workspace.lock:
            record = get_record(request_id)
            try:
                handler(record)
            except Conflict as exc:
                raise HTTPException(409, str(exc)) from exc
            return record.id

    @api.get("/api/requests/{request_id}/parameters")
    def parameters(request_id: str):
        with workspace.lock:
            record = get_record(request_id)
            try:
                return deployment_parameters(record.request)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc

    @api.get("/api/requests/{request_id}/snapshot")
    def evidence_snapshot(request_id: str):
        with workspace.lock:
            return export_snapshot(get_record(request_id).evidence)

    @api.put("/api/requests/{request_id}/snapshot")
    async def import_evidence(request_id: str, request: HttpRequest):
        payload = bytearray()
        async for chunk in request.stream():
            if len(payload) + len(chunk) > MAX_SNAPSHOT_BYTES:
                raise HTTPException(413, "Snapshot files must be at most 128 KiB")
            payload.extend(chunk)
        try:
            document = SnapshotDocument.model_validate_json(payload, strict=True)
        except ValidationError as exc:
            details = []
            for error in exc.errors(include_input=False, include_context=False, include_url=False)[:8]:
                location = error["loc"]
                if error["type"] == "extra_forbidden":
                    details.append("The snapshot contains an unsupported field")
                elif error["type"] == "json_invalid":
                    details.append("The file must contain valid JSON")
                else:
                    field = ".".join(str(component) for component in location) or "snapshot"
                    details.append(f"{field}: {error['msg']}")
            raise HTTPException(422, "Invalid synthetic snapshot. " + ". ".join(details)) from exc
        with workspace.lock:
            record = get_record(request_id)
            try:
                workspace.replace_evidence(record, document.evidence)
            except Conflict as exc:
                raise HTTPException(409, str(exc)) from exc
            return record.id

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"

    @api.get("/", include_in_schema=False)
    def frontend():
        if not (dist / "index.html").is_file():
            return {
                "name": "CloudBridge AI",
                "frontend": "Run Vite, or build frontend/dist to serve it here.",
            }
        return FileResponse(dist / "index.html")

    @api.get("/assets/{asset}", include_in_schema=False)
    def asset(asset: str):
        path = dist / "assets" / asset
        if path.parent != dist / "assets" or not path.is_file():
            raise HTTPException(404, "Asset not found")
        return FileResponse(path)

    return api


app = create_app()
