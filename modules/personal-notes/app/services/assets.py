from __future__ import annotations

import json
import hashlib
from pathlib import Path

from app.contracts import KnowledgeAsset


class AssetNotFoundError(LookupError):
    pass


class AssetService:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir.resolve()
        self.assets_dir = self.data_dir / "archive" / "assets"

    def list_assets(self) -> list[KnowledgeAsset]:
        return [KnowledgeAsset.model_validate_json(path.read_text(encoding="utf-8")) for path in sorted(self.assets_dir.glob("*.json"))]

    def get_asset(self, asset_id: str) -> KnowledgeAsset:
        for asset in self.list_assets():
            if asset.asset_id == asset_id:
                return asset
        raise AssetNotFoundError(asset_id)

    def content(self, asset: KnowledgeAsset) -> str:
        path = (self.data_dir / asset.original_file_path).resolve()
        if self.data_dir not in path.parents or not path.is_file():
            raise AssetNotFoundError(asset.asset_id)
        raw = path.read_text(encoding="utf-8")
        if raw.startswith("---\n"):
            _, _, raw = raw.split("---\n", 2)
        # ArchiveService adds exactly one separator newline before the original note.
        # Remove only that formatting byte; do not normalize user-authored leading newlines.
        return raw[1:] if raw.startswith("\n") else raw

    def authorized_payload(self, asset_id: str, include_content: bool) -> dict:
        asset = self.get_asset(asset_id)
        payload = {"asset": asset.model_dump(mode="json")}
        if include_content:
            content = self.content(asset)
            content_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
            if content_sha256 != asset.content_hash:
                raise AssetNotFoundError(f"asset integrity check failed: {asset.asset_id}")
            payload["content"] = content
            payload["content_sha256"] = content_sha256
        return payload