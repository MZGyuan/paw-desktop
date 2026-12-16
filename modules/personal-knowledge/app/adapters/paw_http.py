from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import httpx


class PawHttpKnowledgeAdapter:
    """Read-only metadata adapter for an already-authorized local PAW module.

    This adapter deliberately does not fetch document bodies. The authoritative
    module owns its content and decides whether it exposes an explicit export.
    """

    assets_path = "/api/v1/knowledge/assets"

    def __init__(self, source_id: str, base_url: str, client: httpx.Client | None = None):
        parsed = urlparse(base_url)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
            raise ValueError("PAW HTTP adapters accept only local HTTP endpoints")
        self.source_id = source_id
        self.base_url = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=httpx.Timeout(3.0), follow_redirects=False, trust_env=False)

    def _get_json(self, path: str) -> Any:
        response = self.client.get(f"{self.base_url}{path}")
        response.raise_for_status()
        return response.json()

    def health_check(self) -> dict[str, Any]:
        try:
            payload = self._get_json("/health")
            return {"source_id": self.source_id, "status": "available", "detail": payload}
        except (httpx.HTTPError, ValueError) as exc:
            return {"source_id": self.source_id, "status": "unavailable", "reason": str(exc)}

    def list_assets(self) -> list[dict[str, Any]]:
        payload = self._get_json(self.assets_path)
        if not isinstance(payload, list):
            raise ValueError("Knowledge assets endpoint must return a JSON array")
        return [self._normalise_asset(item) for item in payload if isinstance(item, dict)]

    def get_asset_metadata(self, source_asset_id: str) -> dict[str, Any]:
        for asset in self.list_assets():
            if asset["source_asset_id"] == source_asset_id or asset["asset_id"] == source_asset_id:
                return asset
        raise KeyError(f"Source asset not found: {source_asset_id}")

    def get_asset_content(self, source_asset_id: str) -> bytes:
        raise PermissionError("Metadata-only adapter never fetches source content")

    def list_changed_assets(self, cursor: str | None) -> list[dict[str, Any]]:
        assets = self.list_assets()
        if not cursor:
            return assets
        # Sources that do not expose a stable update marker cannot safely claim
        # incremental change detection. They remain discoverable in full scans.
        return [asset for asset in assets if asset.get("updated_at") and asset["updated_at"] > cursor]

    def retrieve_asset_version(self, source_asset_id: str, version: str) -> dict[str, Any]:
        asset = self.get_asset_metadata(source_asset_id)
        if str(asset.get("version", "1")) != str(version):
            raise KeyError(f"Version {version} is not available from metadata-only adapter")
        return asset

    def export_asset(self, source_asset_id: str) -> dict[str, Any]:
        raise PermissionError("Source export requires a separately verified module contract")

    def get_sync_cursor(self) -> str | None:
        assets = self.list_assets()
        return max((asset["updated_at"] for asset in assets if asset.get("updated_at")), default=None)

    def _normalise_asset(self, value: dict[str, Any]) -> dict[str, Any]:
        asset_id = str(value.get("asset_id") or value.get("id") or "")
        if not asset_id:
            raise ValueError("Knowledge asset is missing asset_id")
        return {
            "asset_id": asset_id,
            "source_asset_id": str(value.get("source_asset_id") or asset_id),
            "schema_version": str(value.get("schema_version") or "1.0"),
            "source_module": str(value.get("source_module") or self.source_id),
            "source_type": str(value.get("source_type") or "unknown"),
            "title": str(value.get("title") or asset_id),
            "updated_at": str(value.get("updated_at") or value.get("created_at") or "") or None,
            "privacy_level": str(value.get("privacy_level") or "private"),
            "version": str(value.get("version") or "1"),
            "provenance": {"adapter": self.source_id, "base_url": self.base_url, "content_access": "not_requested"},
        }


class ResearchStudioAdapter(PawHttpKnowledgeAdapter):
    def __init__(self, base_url: str = "http://127.0.0.1:7861", client: httpx.Client | None = None):
        super().__init__("research", base_url, client)


class BlogStudioAdapter(PawHttpKnowledgeAdapter):
    def __init__(self, base_url: str = "http://127.0.0.1:7862", client: httpx.Client | None = None):
        super().__init__("blog", base_url, client)


class PersonalNotesAuthorizedAdapter:
    """Fetch exactly one Personal Notes asset under its existing Bearer grant."""

    def __init__(self, base_url: str = "http://127.0.0.1:7863", client: httpx.Client | None = None):
        parsed = urlparse(base_url)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
            raise ValueError("Personal Notes adapter accepts only local HTTP endpoints")
        self.base_url = base_url.rstrip("/")
        self.client = client or httpx.Client(timeout=httpx.Timeout(10.0), follow_redirects=False, trust_env=False)

    def fetch_authorized_asset(self, asset_id: str, grant_id: str) -> dict[str, Any]:
        response = self.client.get(
            f"{self.base_url}/api/v1/integration/assets/{asset_id}",
            params={"consumer_module": "knowledge", "scope": "content"},
            headers={"Authorization": f"Bearer {grant_id}"},
        )
        response.raise_for_status()
        payload = response.json()
        authorization = payload.get("authorization") if isinstance(payload, dict) else None
        if not isinstance(payload, dict) or not isinstance(payload.get("asset"), dict) or not isinstance(payload.get("content"), str) or not isinstance(authorization, dict) or not isinstance(authorization.get("revocation_handle"), str):
            raise ValueError("Personal Notes authorized asset response is incomplete")
        return payload

    def revocation_status(self, revocation_handle: str) -> str:
        response = self.client.get(
            f"{self.base_url}/api/v1/integration/revocation-status",
            params={"consumer_module": "knowledge"},
            headers={"X-Personal-Notes-Revocation-Handle": revocation_handle},
        )
        response.raise_for_status()
        payload = response.json()
        status = payload.get("status") if isinstance(payload, dict) else None
        if status not in {"active", "revoked", "expired", "unknown"}:
            raise ValueError("Personal Notes revocation status response is invalid")
        return status