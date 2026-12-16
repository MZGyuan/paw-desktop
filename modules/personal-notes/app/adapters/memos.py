from __future__ import annotations

import re
import time
import base64
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from app.adapters.base import NoteEngineAdapter
from app.contracts import NoteRecord


class MemosAdapter(NoteEngineAdapter):
    """Memos 26.11.3 REST adapter. It never reads or writes Memos SQLite files."""

    def __init__(self, base_url: str, token: str | None, expected_version: str = "26.11.3", timeout_seconds: float = 15, retries: int = 2, client: httpx.Client | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_url = f"{self.base_url}/api"
        self.expected_version = expected_version
        self.timeout_seconds, self.retries = timeout_seconds, retries
        self._client = client or httpx.Client(timeout=timeout_seconds)
        if token:
            self._client.headers["Authorization"] = f"Bearer {token}"
        else:
            self._client.headers.pop("Authorization", None)

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                response = self._client.request(method, f"{self.api_url}{path}", **kwargs)
                response.raise_for_status()
                return response.json() if response.content else {}
            except (httpx.HTTPError, ValueError) as error:
                last_error = error
                if attempt == self.retries:
                    raise RuntimeError(f"Memos request failed: {method} {path}: {error}") from error
                time.sleep(0.2 * (attempt + 1))
        raise RuntimeError("Unreachable") from last_error

    @staticmethod
    def _parse_time(value: str | None) -> datetime | None:
        if not value:
            return None
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    @staticmethod
    def _tags(content: str) -> list[str]:
        return sorted(set(re.findall(r"(?<!\w)#([\w\-\u4e00-\u9fff]+)", content)))

    def _record(self, memo: dict[str, Any]) -> NoteRecord:
        content = memo.get("content", "")
        return NoteRecord(
            source_note_id=memo.get("name", "").split("/")[-1], content=content,
            create_time=self._parse_time(memo.get("createTime")), update_time=self._parse_time(memo.get("updateTime")),
            visibility=memo.get("visibility", "PRIVATE"), tags=self._tags(content),
            attachments=[item if isinstance(item, str) else str(item.get("name", "")) for item in memo.get("attachments", [])], raw=memo,
        )

    def health_check(self) -> dict:
        try:
            payload = self._request("GET", "/instance/profile")
            version = payload.get("version") or payload.get("profile", {}).get("version")
            compatible = version in (None, self.expected_version)
            return {"reachable": True, "version": version, "expected_version": self.expected_version, "compatible": compatible}
        except RuntimeError as error:
            return {"reachable": False, "expected_version": self.expected_version, "error": str(error)}

    def list_notes(self, *, start: datetime | None = None, end: datetime | None = None, query: str | None = None) -> list[NoteRecord]:
        params: dict[str, str | int] = {"pageSize": 100}
        if query:
            params["filter"] = query
        records: list[NoteRecord] = []
        while True:
            payload = self._request("GET", "/memos", params=params)
            for memo in payload.get("memos", []):
                record = self._record(memo)
                stamp = record.create_time or record.update_time
                if (start is None or (stamp and stamp >= start)) and (end is None or (stamp and stamp <= end)):
                    records.append(record)
            token = payload.get("nextPageToken")
            if not token:
                return records
            params["pageToken"] = token

    def get_note(self, note_id: str) -> NoteRecord:
        return self._record(self._request("GET", f"/memos/{note_id}"))

    def create_note(self, content: str, **fields: object) -> NoteRecord:
        payload = {"content": content, **{k: v for k, v in fields.items() if v is not None}}
        return self._record(self._request("POST", "/memos", json=payload))

    def update_note(self, note_id: str, content: str, **fields: object) -> NoteRecord:
        payload = {"content": content, **{k: v for k, v in fields.items() if v is not None}}
        return self._record(self._request("PATCH", f"/memos/{note_id}", params={"updateMask": "content,visibility"}, json=payload))

    def list_attachments(self, note_id: str) -> list[dict]:
        return self._request("GET", f"/memos/{note_id}/attachments").get("attachments", [])

    def create_attachment(self, note_id: str, filename: str, content: bytes, mime_type: str = "text/plain") -> dict:
        """Create and associate a small inline attachment using Memos 26.11.3 CreateAttachment."""
        if not filename or Path(filename).name != filename:
            raise ValueError("filename must be a plain file name")
        payload = {
            "filename": filename,
            "type": mime_type,
            "content": base64.b64encode(content).decode("ascii"),
            "memo": f"memos/{note_id}",
        }
        return self._request("POST", "/attachments", json=payload)

    def download_attachment(self, attachment_name: str, destination: Path) -> Path:
        raise NotImplementedError(
            "Memos 26.11.3 GetAttachment returns metadata and its official download-byte route has not been verified."
        )

    def list_tags(self) -> list[str]:
        return sorted({tag for note in self.list_notes() for tag in note.tags})

    def export_notes(self, destination: Path) -> list[Path]:
        from app.services.archive import ArchiveService
        return ArchiveService(destination).archive(self.list_notes())