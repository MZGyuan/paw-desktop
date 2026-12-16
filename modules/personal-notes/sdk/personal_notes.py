from __future__ import annotations

from datetime import datetime

import httpx


class PersonalNotesClient:
    def __init__(self, base_url: str = "http://127.0.0.1:7863"):
        self.base_url = base_url.rstrip("/")

    def health(self) -> dict:
        return httpx.get(f"{self.base_url}/health", timeout=15).json()

    def create_note(self, content: str, visibility: str = "PRIVATE") -> dict:
        return httpx.post(f"{self.base_url}/api/v1/notes", json={"content": content, "visibility": visibility}, timeout=15).json()

    def list_notes(self, start: datetime | None = None, end: datetime | None = None) -> list[dict]:
        params = {key: value.isoformat() for key, value in {"start": start, "end": end}.items() if value}
        return httpx.get(f"{self.base_url}/api/v1/notes", params=params, timeout=30).json()

    def sync_archive(self) -> dict:
        return httpx.post(f"{self.base_url}/api/v1/archive/sync", timeout=60).json()

    def weekly_review(self) -> dict:
        return httpx.post(f"{self.base_url}/api/v1/reviews/weekly", timeout=60).json()

    def list_knowledge_assets(self) -> list[dict]:
        return httpx.get(f"{self.base_url}/api/v1/knowledge-assets", timeout=30).json()

    def create_grant(self, asset_id: str, grantee_module: str, scope: str = "content", expires_at: datetime | None = None, note: str | None = None) -> dict:
        payload = {"asset_id": asset_id, "grantee_module": grantee_module, "scope": scope, "note": note}
        if expires_at:
            payload["expires_at"] = expires_at.isoformat()
        return httpx.post(f"{self.base_url}/api/v1/integration/grants", json=payload, timeout=30).json()

    def get_authorized_asset(self, asset_id: str, grant_id: str, consumer_module: str = "research", scope: str = "content") -> dict:
        return httpx.get(
            f"{self.base_url}/api/v1/integration/assets/{asset_id}",
            params={"grant_id": grant_id, "consumer_module": consumer_module, "scope": scope}, timeout=30,
        ).json()

    def revoke_grant(self, grant_id: str) -> dict:
        return httpx.post(f"{self.base_url}/api/v1/integration/grants/{grant_id}/revoke", timeout=30).json()