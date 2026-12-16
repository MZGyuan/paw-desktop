from __future__ import annotations

import hmac
from datetime import datetime, timedelta, timezone

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from app.adapters.memos import MemosAdapter
from app.services.archive import ArchiveService
from app.services.assets import AssetNotFoundError, AssetService
from app.services.authorization import AuthorizationError, AuthorizationLedger
from app.services.maintenance import MaintenanceService
from app.services.review import DeterministicReviewService
from app.settings import Settings

settings = Settings.from_env()
adapter = MemosAdapter(settings.memos_base_url, settings.memos_access_token, settings.memos_expected_version)
archive = ArchiveService(settings.data_dir)
assets = AssetService(settings.data_dir)
authorization = AuthorizationLedger(settings.data_dir)
maintenance = MaintenanceService(archive)
review_service = DeterministicReviewService()
app = FastAPI(title="Personal Notes Studio", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")


class CreateNoteRequest(BaseModel):
    content: str
    visibility: str = "PRIVATE"


class GrantRequest(BaseModel):
    asset_id: str
    grantee_module: str
    scope: str = "content"
    expires_at: datetime | None = None
    note: str | None = None


def require_owner_token(owner_token: str | None = Header(default=None, alias="X-PAW-Owner-Token")) -> None:
    if not settings.owner_token:
        raise HTTPException(status_code=503, detail="owner token is not configured")
    if not owner_token or not hmac.compare_digest(owner_token, settings.owner_token):
        raise HTTPException(status_code=403, detail="owner authorization required")


def bearer_grant_id(authorization_header: str | None = Header(default=None, alias="Authorization")) -> str:
    scheme, _, token = (authorization_header or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer authorization grant required")
    return token.strip()


def revocation_handle(value: str | None = Header(default=None, alias="X-Personal-Notes-Revocation-Handle")) -> str:
    if not value or not value.strip():
        raise HTTPException(status_code=401, detail="revocation status handle required")
    return value.strip()


@app.get("/")
def home() -> dict:
    return {"name": "个人笔记工作台", "memos_url": settings.memos_base_url, "message": "日常写作请使用 Memos；此服务提供归档、回顾和 PAW 接口。"}


@app.get("/health")
def health() -> dict:
    result = adapter.health_check()
    return {"status": "ok" if result.get("reachable") and result.get("compatible", True) else "degraded", "module_id": "personal_notes", "memos": result, "localhost_only": settings.host in {"127.0.0.1", "localhost"}}


@app.get("/api/v1/notes")
def list_notes(start: datetime | None = None, end: datetime | None = None, query: str | None = None) -> list[dict]:
    return [item.model_dump(mode="json") for item in adapter.list_notes(start=start, end=end, query=query)]


@app.get("/api/v1/notes/{note_id}")
def get_note(note_id: str) -> dict:
    try:
        return adapter.get_note(note_id).model_dump(mode="json")
    except RuntimeError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.post("/api/v1/notes")
def create_note(request: CreateNoteRequest) -> dict:
    if not request.content.strip():
        raise HTTPException(status_code=422, detail="content must not be empty")
    return adapter.create_note(request.content, visibility=request.visibility).model_dump(mode="json")


@app.post("/api/v1/archive/sync")
def sync_archive() -> dict:
    paths = archive.archive(adapter.list_notes())
    return {"created_or_updated": [str(path.relative_to(archive.data_dir)) for path in paths], "integrity": archive.integrity_check()}


@app.get("/api/v1/knowledge-assets")
def knowledge_assets() -> list[dict]:
    return [asset.model_dump(mode="json") for asset in assets.list_assets()]


@app.post("/api/v1/integration/grants")
def create_grant(request: GrantRequest, _: None = Depends(require_owner_token)) -> dict:
    try:
        assets.get_asset(request.asset_id)
        now = datetime.now(timezone.utc)
        if request.expires_at and request.expires_at.tzinfo is None:
            raise ValueError("expires_at must include a timezone offset")
        expires_at = request.expires_at or now + timedelta(seconds=settings.grant_default_ttl_seconds)
        if expires_at > now + timedelta(seconds=settings.grant_max_ttl_seconds):
            raise ValueError("expires_at exceeds configured maximum grant lifetime")
        return authorization.create_grant(
            asset_id=request.asset_id,
            grantee_module=request.grantee_module,
            scope=request.scope,
            expires_at=expires_at,
            note=request.note,
        )
    except (AssetNotFoundError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/api/v1/integration/grants/{grant_id}/revoke")
def revoke_grant(grant_id: str, _: None = Depends(require_owner_token)) -> dict:
    if not authorization.revoke(grant_id):
        raise HTTPException(status_code=404, detail="active grant not found")
    return {"grant_id": grant_id, "revoked": True}


@app.get("/api/v1/integration/grants/{grant_id}/audit")
def grant_audit(grant_id: str, _: None = Depends(require_owner_token)) -> list[dict]:
    return authorization.audit(grant_id)


@app.get("/api/v1/integration/assets/{asset_id}")
def authorized_asset(asset_id: str, consumer_module: str, scope: str = "content", grant_id: str = Depends(bearer_grant_id)) -> dict:
    try:
        grant = authorization.authorize(grant_id, asset_id=asset_id, consumer_module=consumer_module, required_scope=scope)
        payload = assets.authorized_payload(asset_id, include_content=scope == "content")
        payload["authorization"] = {"revocation_handle": grant["revocation_handle"]}
        return payload
    except AuthorizationError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except AssetNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.get("/api/v1/integration/revocation-status")
def integration_revocation_status(consumer_module: str, handle: str = Depends(revocation_handle)) -> dict:
    # Deliberately exposes only a status; it cannot reveal any grant or asset metadata.
    return {"status": authorization.revocation_status(handle, consumer_module)}


@app.post("/api/v1/reviews/weekly")
def weekly_review(end: datetime | None = None) -> dict:
    end = end or datetime.now(timezone.utc)
    start = end.replace(hour=0, minute=0, second=0, microsecond=0) - __import__("datetime").timedelta(days=7)
    report = review_service.generate(adapter.list_notes(start=start, end=end), start, end)
    reports = settings.data_dir / "reviews"; reports.mkdir(parents=True, exist_ok=True)
    path = reports / f"{report.report_id}.json"; path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return report.model_dump(mode="json")


@app.get("/api/v1/maintenance/status")
def maintenance_status() -> dict:
    return maintenance.status()


@app.post("/api/v1/maintenance/backup")
def backup() -> dict:
    return {"backup": str(maintenance.backup().relative_to(archive.data_dir))}


def run() -> None:
    if settings.host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("Refusing non-localhost binding without code/configuration review.")
    uvicorn.run(app, host=settings.host, port=settings.port)