from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse

from .adapters import SCENARIOS, EvidenceAdapter, SimulatedAzureAdapter, default_request
from .exports import deployment_parameters
from .models import Request
from .policy import POLICIES, RESPONSIBILITIES
from .service import Conflict, Workspace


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
