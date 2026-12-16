from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.contracts import KnowledgeAsset, NoteRecord, PrivacyLevel


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


class ArchiveService:
    """One-way, incremental archive. Source remains the note engine; archive never syncs back."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.archive_dir = data_dir / "archive"
        self.notes_dir = self.archive_dir / "notes"
        self.assets_dir = self.archive_dir / "assets"
        self.attachments_dir = self.archive_dir / "attachments"
        self.db_path = data_dir / "archive_state.sqlite3"
        for directory in (self.notes_dir, self.assets_dir, self.attachments_dir):
            directory.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS archived_note (source_note_id TEXT PRIMARY KEY, content_hash TEXT NOT NULL, version INTEGER NOT NULL, status TEXT NOT NULL, updated_at TEXT NOT NULL)")

    @staticmethod
    def _slug(value: str) -> str:
        return re.sub(r"[^\w\-\u4e00-\u9fff]+", "-", value).strip("-")[:80] or "note"

    @staticmethod
    def _language(content: str) -> str:
        return "zh" if re.search(r"[\u4e00-\u9fff]", content) else "en" if re.search(r"[A-Za-z]", content) else "und"

    def archive(self, notes: list[NoteRecord]) -> list[Path]:
        created: list[Path] = []
        seen = {note.source_note_id for note in notes}
        with sqlite3.connect(self.db_path) as db:
            for note in notes:
                raw = note.content.encode("utf-8")
                digest = sha256_bytes(raw)
                row = db.execute("SELECT content_hash, version FROM archived_note WHERE source_note_id=?", (note.source_note_id,)).fetchone()
                if row and row[0] == digest:
                    continue
                version = (row[1] + 1) if row else 1
                safe_id = self._slug(note.source_note_id)
                markdown_path = self.notes_dir / f"{safe_id}.v{version}.md"
                metadata = {"source_note_id": note.source_note_id, "created_at": note.create_time.isoformat() if note.create_time else None, "updated_at": note.update_time.isoformat() if note.update_time else None, "tags": note.tags, "visibility": note.visibility, "content_hash": digest, "archive_version": version, "provenance": "memos_api_one_way_export"}
                markdown_path.write_text("---\n" + json.dumps(metadata, ensure_ascii=False, indent=2) + "\n---\n\n" + note.content, encoding="utf-8")
                asset = KnowledgeAsset(asset_id=f"personal_notes:{note.source_note_id}:v{version}", source_note_id=note.source_note_id, document_id=f"note:{note.source_note_id}", title=(note.content.strip().splitlines() or [note.source_note_id])[0][:120], created_at=note.create_time, updated_at=note.update_time, language=self._language(note.content), tags=note.tags, original_file_path=str(markdown_path.relative_to(self.data_dir)), content_hash=digest, privacy_level=PrivacyLevel.PRIVATE if note.visibility.upper() == "PRIVATE" else PrivacyLevel.RESTRICTED, version=version, provenance={"source": "memos", "source_note_name": note.raw.get("name"), "archived_at": datetime.now(timezone.utc).isoformat()})
                asset_path = self.assets_dir / f"{safe_id}.v{version}.json"
                asset_path.write_text(asset.model_dump_json(indent=2), encoding="utf-8")
                db.execute("INSERT INTO archived_note(source_note_id,content_hash,version,status,updated_at) VALUES(?,?,?,?,?) ON CONFLICT(source_note_id) DO UPDATE SET content_hash=excluded.content_hash,version=excluded.version,status='active',updated_at=excluded.updated_at", (note.source_note_id, digest, version, "active", datetime.now(timezone.utc).isoformat()))
                created.extend([markdown_path, asset_path])
            for source_note_id, in db.execute("SELECT source_note_id FROM archived_note WHERE status='active'"):
                if source_note_id not in seen:
                    db.execute("UPDATE archived_note SET status='missing_from_source', updated_at=? WHERE source_note_id=?", (datetime.now(timezone.utc).isoformat(), source_note_id))
        return created

    def store_attachment(self, source: Path) -> Path:
        digest = sha256_bytes(source.read_bytes())
        target = self.attachments_dir / f"{digest}{source.suffix.lower()}"
        if not target.exists():
            shutil.copy2(source, target)
        return target

    def integrity_check(self) -> dict:
        failures = []
        for asset_path in self.assets_dir.glob("*.json"):
            asset = KnowledgeAsset.model_validate_json(asset_path.read_text(encoding="utf-8"))
            note_path = self.data_dir / asset.original_file_path
            if not note_path.exists():
                failures.append({"asset": asset.asset_id, "reason": "missing_markdown"})
        return {"ok": not failures, "failures": failures}