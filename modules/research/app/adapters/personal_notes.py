from __future__ import annotations

import httpx


class PersonalNotesImportError(RuntimeError):
    pass


class PersonalNotesClient:
    """Consumer-side client: only retrieves assets protected by an explicit grant."""

    def __init__(self, base_url: str, timeout_seconds: float = 20):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def fetch_authorized_asset(self, asset_id: str, grant_id: str) -> dict:
        try:
            response = httpx.get(
                f"{self.base_url}/api/v1/integration/assets/{asset_id}",
                params={"consumer_module": "research", "scope": "content"},
                headers={"Authorization": f"Bearer {grant_id}"},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise PersonalNotesImportError(f"Personal Notes authorization/import request failed: {error}") from error
        if not isinstance(payload.get("asset"), dict) or not isinstance(payload.get("content"), str) or not isinstance(payload.get("content_sha256"), str):
            raise PersonalNotesImportError("Personal Notes response did not contain an authorized content asset")
        return payload