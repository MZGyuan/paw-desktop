from __future__ import annotations

import hashlib
import html
import json
import math
import re
import secrets
import shutil
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

SCHEMA_VERSION = "1.0"
VALID_PRIVACY = {"private", "restricted", "internal", "public"}
DEFAULT_FOLDER_EXTENSIONS = {".md", ".txt", ".pdf", ".docx", ".html", ".htm", ".json"}


def now() -> str:
    return datetime.now(UTC).isoformat()


def digest(value: bytes | str) -> str:
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def tokens(text: str) -> list[str]:
    # Keeps identifiers while supplying Chinese character n-grams for FTS fallback/vector hashing.
    # Separators are retained only inside a token: `PKS-2026-ALPHA.` becomes
    # `pks-2026-alpha`, while DOI/model-style identifiers remain searchable.
    latin = re.findall(r"[^\W_]+(?:[./:@-][^\W_]+)*", text.lower(), flags=re.UNICODE)
    chinese = "".join(re.findall(r"[\u4e00-\u9fff]", text))
    grams = [chinese[i:i + 2] for i in range(max(0, len(chinese) - 1))] + list(chinese)
    return latin + grams


def safe_path(root: Path, candidate: str | Path) -> Path:
    root = root.resolve()
    path = Path(candidate).resolve()
    if path != root and root not in path.parents:
        raise ValueError("Path escapes configured storage root")
    return path


@dataclass(frozen=True)
class ParsedDocument:
    text: str
    mime_type: str
    warnings: list[str]
    sections: list[tuple[str, str, int | None]]


class DocumentParser(Protocol):
    def parse(self, path: Path) -> ParsedDocument: ...


class LightweightParser:
    """Baseline parsers; failures are explicit and originals are always retained."""
    MIME = {".md": "text/markdown", ".txt": "text/plain", ".json": "application/json", ".html": "text/html", ".htm": "text/html", ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

    def parse(self, path: Path) -> ParsedDocument:
        suffix = path.suffix.lower()
        mime = self.MIME.get(suffix, "application/octet-stream")
        if suffix in {".md", ".txt"}:
            text = path.read_text(encoding="utf-8", errors="replace")
            return ParsedDocument(text, mime, [], self._sections(text))
        if suffix == ".json":
            raw = path.read_text(encoding="utf-8", errors="replace")
            try:
                obj = json.loads(raw)
                text = json.dumps(obj, ensure_ascii=False, indent=2)
                return ParsedDocument(text, mime, [], [("JSON", text, None)])
            except json.JSONDecodeError as exc:
                return ParsedDocument(raw, mime, [f"Invalid JSON: {exc.msg}"], [("Raw JSON", raw, None)])
        if suffix in {".html", ".htm"}:
            raw = path.read_text(encoding="utf-8", errors="replace")
            text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()
            return ParsedDocument(text, mime, ["HTML structure is baseline text extraction"], [("HTML", text, None)])
        if suffix == ".docx":
            try:
                from docx import Document
                doc = Document(path)
                text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
                return ParsedDocument(text, mime, [], self._sections(text))
            except Exception as exc:
                return ParsedDocument("", mime, [f"DOCX extraction failed: {exc}"], [])
        if suffix == ".pdf":
            try:
                from pypdf import PdfReader
                reader = PdfReader(str(path))
                pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
                text = "\n\n".join(value for _, value in pages).strip()
                warnings = [] if text else ["PDF has no extractable text; OCR required"]
                return ParsedDocument(text, mime, warnings, [(f"Page {p}", value, p) for p, value in pages if value])
            except Exception as exc:
                return ParsedDocument("", mime, [f"PDF extraction failed: {exc}"], [])
        return ParsedDocument("", mime, [f"Unsupported content type {suffix or '(none)'}; original retained only"], [])

    @staticmethod
    def _sections(text: str) -> list[tuple[str, str, int | None]]:
        parts = re.split(r"(?m)^(#{1,6}\s+.+)$", text)
        result: list[tuple[str, str, int | None]] = []
        title = "Document"
        for part in parts:
            if re.match(r"^#{1,6}\s+", part):
                title = re.sub(r"^#+\s*", "", part).strip()
            elif part.strip():
                result.append((title, part.strip(), None))
        return result or [("Document", text, None)]


def chunks(parsed: ParsedDocument, size: int = 380, overlap: int = 50) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for section, text, page in parsed.sections:
        words = re.findall(r"\S+", text)
        if not words:
            continue
        start = 0
        while start < len(words):
            end = min(len(words), start + size)
            value = " ".join(words[start:end])
            output.append({"text": value, "section": section, "page": page, "offset_start": start, "offset_end": end})
            if end == len(words):
                break
            start = max(start + 1, end - overlap)
    return output


class HashEmbeddingProvider:
    """No-download deterministic baseline. It is an explicit fallback, not a semantic model claim."""
    model_id = "pks-hash-multilingual-baseline"
    dimension = 256

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for term in tokens(text):
            index = int(hashlib.blake2b(term.encode("utf-8"), digest_size=8).hexdigest(), 16) % self.dimension
            vector[index] += 1.0
        magnitude = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / magnitude for x in vector]


def cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right))


class KnowledgeRepository:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir.resolve()
        self.originals = self.data_dir / "originals"
        self.derived = self.data_dir / "derived"
        self.backups = self.data_dir / "backups"
        for directory in (self.data_dir, self.originals, self.derived, self.backups):
            directory.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "metadata.sqlite3"
        self._init()
        self.recover_interrupted_jobs()

    def connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        return con

    def _init(self) -> None:
        with self.connect() as con:
            con.executescript("""
            CREATE TABLE IF NOT EXISTS assets (
              asset_id TEXT PRIMARY KEY, source_asset_id TEXT, document_id TEXT NOT NULL, schema_version TEXT NOT NULL,
              source_module TEXT NOT NULL, source_type TEXT NOT NULL, title TEXT NOT NULL, author_type TEXT,
              author TEXT, source_url TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, retrieved_at TEXT,
              language TEXT, topics_json TEXT NOT NULL DEFAULT '[]', tags_json TEXT NOT NULL DEFAULT '[]', project_ids_json TEXT NOT NULL DEFAULT '[]',
              original_file_uri TEXT, extracted_text_uri TEXT, content_hash TEXT, mime_type TEXT, file_size INTEGER,
              privacy_level TEXT NOT NULL, access_permissions_json TEXT NOT NULL DEFAULT '["owner"]', parent_asset_ids_json TEXT NOT NULL DEFAULT '[]',
              evidence_ids_json TEXT NOT NULL DEFAULT '[]', version TEXT NOT NULL DEFAULT '1', source_status TEXT NOT NULL DEFAULT 'active',
              index_status TEXT NOT NULL DEFAULT 'pending', provenance_json TEXT NOT NULL DEFAULT '{}', parse_warnings_json TEXT NOT NULL DEFAULT '[]',
              UNIQUE(source_module, source_asset_id, version)
            );
            CREATE TABLE IF NOT EXISTS chunks (chunk_id TEXT PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
              text TEXT NOT NULL, section_path TEXT, page INTEGER, offset_start INTEGER, offset_end INTEGER, content_hash TEXT NOT NULL,
              embedding_json TEXT NOT NULL, embedding_model TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(chunk_id UNINDEXED, title, text, source_module UNINDEXED, tokenize='unicode61');
            CREATE TABLE IF NOT EXISTS citations (citation_id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, chunk_id TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs (job_id TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, occurred_at TEXT NOT NULL, payload_json TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS reviews (review_id TEXT PRIMARY KEY, start_at TEXT NOT NULL, end_at TEXT NOT NULL, status TEXT NOT NULL, body TEXT NOT NULL, coverage_json TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sources (
              source_id TEXT PRIMARY KEY, base_url TEXT NOT NULL, status TEXT NOT NULL,
              last_checked_at TEXT, last_synced_at TEXT, last_cursor TEXT, asset_count INTEGER NOT NULL DEFAULT 0,
              last_snapshot_hash TEXT, last_error TEXT
            );
            CREATE TABLE IF NOT EXISTS source_metadata_snapshots (
              snapshot_id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES sources(source_id) ON DELETE CASCADE,
              captured_at TEXT NOT NULL, cursor TEXT, asset_count INTEGER NOT NULL, metadata_hash TEXT NOT NULL,
              assets_json TEXT NOT NULL, UNIQUE(source_id, metadata_hash)
            );
            CREATE TABLE IF NOT EXISTS folder_sources (
              folder_id TEXT PRIMARY KEY, root_path TEXT NOT NULL UNIQUE, recursive INTEGER NOT NULL,
              max_files INTEGER NOT NULL, max_file_size_bytes INTEGER NOT NULL, allowed_extensions_json TEXT NOT NULL,
              privacy_level TEXT NOT NULL, permissions_json TEXT NOT NULL, status TEXT NOT NULL,
              last_synced_at TEXT, last_cursor TEXT, last_error TEXT
            );
            CREATE TABLE IF NOT EXISTS folder_source_files (
              folder_id TEXT NOT NULL REFERENCES folder_sources(folder_id) ON DELETE CASCADE,
              relative_path TEXT NOT NULL, content_hash TEXT NOT NULL, size_bytes INTEGER NOT NULL,
              modified_ns INTEGER NOT NULL, asset_id TEXT NOT NULL, state TEXT NOT NULL, last_seen_at TEXT NOT NULL,
              PRIMARY KEY(folder_id, relative_path)
            );
            CREATE TABLE IF NOT EXISTS removal_requests (
              request_id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, status TEXT NOT NULL,
              confirmation_token_hash TEXT NOT NULL, impact_json TEXT NOT NULL,
              created_at TEXT NOT NULL, approved_at TEXT, completed_at TEXT, cancelled_at TEXT,
              detail TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_removal_requests_asset_status ON removal_requests(asset_id,status);
            CREATE TABLE IF NOT EXISTS personal_notes_authorizations (
              asset_id TEXT PRIMARY KEY REFERENCES assets(asset_id) ON DELETE CASCADE,
              revocation_handle TEXT NOT NULL, revocation_handle_hash TEXT NOT NULL,
              last_status TEXT NOT NULL, checked_at TEXT NOT NULL, quarantined_at TEXT
            );
            CREATE TABLE IF NOT EXISTS backup_records (
              backup_id TEXT PRIMARY KEY, backup_path TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL,
              personal_notes_asset_ids_json TEXT NOT NULL, status TEXT NOT NULL,
              invalidated_at TEXT, invalidation_reason TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_backup_records_status ON backup_records(status);
            """)
            columns = {row[1] for row in con.execute("PRAGMA table_info(folder_sources)")}
            if "last_sync_json" not in columns:
                con.execute("ALTER TABLE folder_sources ADD COLUMN last_sync_json TEXT NOT NULL DEFAULT '{}'")
            job_columns = {row[1] for row in con.execute("PRAGMA table_info(jobs)")}
            for name, definition in {
                "source_key": "TEXT",
                "progress_done": "INTEGER NOT NULL DEFAULT 0",
                "progress_total": "INTEGER NOT NULL DEFAULT 0",
                "result_json": "TEXT NOT NULL DEFAULT '{}'",
                "error": "TEXT",
                "cancel_requested": "INTEGER NOT NULL DEFAULT 0",
            }.items():
                if name not in job_columns:
                    con.execute(f"ALTER TABLE jobs ADD COLUMN {name} {definition}")
            con.execute("CREATE INDEX IF NOT EXISTS idx_jobs_source_status ON jobs(source_key,status)")

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        with self.connect() as con:
            con.execute("INSERT INTO events VALUES(?,?,?,?)", (str(uuid.uuid4()), event_type, now(), json.dumps(payload, ensure_ascii=False)))

    def update_source_status(self, source_id: str, base_url: str, status: str, *, error: str | None = None) -> dict[str, Any]:
        checked_at = now()
        with self.connect() as con:
            con.execute(
                """INSERT INTO sources(source_id,base_url,status,last_checked_at,last_error)
                VALUES(?,?,?,?,?)
                ON CONFLICT(source_id) DO UPDATE SET base_url=excluded.base_url,status=excluded.status,
                  last_checked_at=excluded.last_checked_at,last_error=excluded.last_error""",
                (source_id, base_url, status, checked_at, error),
            )
        return self.get_source_status(source_id) or {}

    def record_source_snapshot(self, source_id: str, base_url: str, assets: list[dict[str, Any]], cursor: str | None) -> dict[str, Any]:
        canonical = json.dumps(assets, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        metadata_hash = digest(canonical)
        captured_at = now()
        created = False
        with self.connect() as con:
            con.execute(
                """INSERT INTO sources(source_id,base_url,status,last_checked_at,last_synced_at,last_cursor,asset_count,last_snapshot_hash,last_error)
                VALUES(?,?,?,?,?,?,?,?,NULL)
                ON CONFLICT(source_id) DO UPDATE SET base_url=excluded.base_url,status=excluded.status,
                  last_checked_at=excluded.last_checked_at,last_synced_at=excluded.last_synced_at,
                  last_cursor=excluded.last_cursor,asset_count=excluded.asset_count,last_snapshot_hash=excluded.last_snapshot_hash,last_error=NULL""",
                (source_id, base_url, "metadata_discovered", captured_at, captured_at, cursor, len(assets), metadata_hash),
            )
            existing = con.execute(
                "SELECT snapshot_id,captured_at FROM source_metadata_snapshots WHERE source_id=? AND metadata_hash=?",
                (source_id, metadata_hash),
            ).fetchone()
            if not existing:
                snapshot_id = str(uuid.uuid4())
                con.execute(
                    "INSERT INTO source_metadata_snapshots VALUES(?,?,?,?,?,?,?)",
                    (snapshot_id, source_id, captured_at, cursor, len(assets), metadata_hash, canonical),
                )
                created = True
            else:
                snapshot_id = existing["snapshot_id"]
        self.emit("knowledge.source.synced", {
            "source_id": source_id, "asset_count": len(assets), "metadata_hash": metadata_hash,
            "snapshot_id": snapshot_id, "new_snapshot": created, "content_included": False,
        })
        return {"snapshot_id": snapshot_id, "new_snapshot": created, "metadata_hash": metadata_hash, "asset_count": len(assets), "cursor": cursor}

    def get_source_status(self, source_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM sources WHERE source_id=?", (source_id,)).fetchone()
        return dict(row) if row else None

    def list_source_statuses(self) -> list[dict[str, Any]]:
        with self.connect() as con:
            return [dict(row) for row in con.execute("SELECT * FROM sources ORDER BY source_id")]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return dict(row) if row else None

    def recover_interrupted_jobs(self) -> int:
        """Never resume daemon-thread work after a process restart automatically."""
        with self.connect() as con:
            updated = con.execute(
                """UPDATE jobs SET status='stale',updated_at=?,detail='Interrupted by application shutdown or restart; retry explicitly',
                   error='interrupted_job_requires_manual_retry'
                   WHERE kind='folder_sync' AND status IN ('pending','running')""",
                (now(),),
            ).rowcount
        return updated

    def list_jobs(self) -> list[dict[str, Any]]:
        with self.connect() as con:
            return [dict(row) for row in con.execute("SELECT * FROM jobs ORDER BY created_at DESC")]

    def request_job_cancel(self, job_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute("SELECT status FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row:
                return None
            if row["status"] in {"completed", "failed", "cancelled"}:
                return self.get_job(job_id)
            con.execute("UPDATE jobs SET cancel_requested=1,updated_at=?,detail='Cancellation requested' WHERE job_id=?", (now(), job_id))
        return self.get_job(job_id)

    def is_job_cancel_requested(self, job_id: str | None) -> bool:
        if not job_id:
            return False
        with self.connect() as con:
            row = con.execute("SELECT cancel_requested FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        return bool(row and row["cancel_requested"])

    def update_job_progress(self, job_id: str | None, done: int, total: int, detail: str) -> None:
        if not job_id:
            return
        with self.connect() as con:
            con.execute("UPDATE jobs SET progress_done=?,progress_total=?,detail=?,updated_at=? WHERE job_id=?", (done, total, detail, now(), job_id))

    def retry_job(self, job_id: str) -> dict[str, Any]:
        job = self.get_job(job_id)
        if not job:
            raise KeyError("Job not found")
        if job["kind"] != "folder_sync" or job["status"] not in {"failed", "cancelled", "stale"}:
            raise ValueError("Only failed, cancelled, or stale folder-sync jobs can be retried")
        source_key = job.get("source_key") or ""
        if not source_key.startswith("folder:"):
            raise ValueError("Folder sync job has no valid source key")
        return self.start_folder_sync_job(source_key.removeprefix("folder:"))

    def start_folder_sync_job(self, folder_id: str) -> dict[str, Any]:
        if not self.get_folder_source(folder_id):
            raise KeyError("Folder source not found")
        source_key = f"folder:{folder_id}"
        job_id = str(uuid.uuid4())
        timestamp = now()
        with self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            active = con.execute("SELECT job_id FROM jobs WHERE source_key=? AND status IN ('pending','running')", (source_key,)).fetchone()
            if active:
                raise RuntimeError(f"Folder source already has active job {active['job_id']}")
            con.execute("""INSERT INTO jobs(job_id,kind,status,created_at,updated_at,detail,source_key,progress_done,progress_total,result_json,error,cancel_requested)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (job_id, "folder_sync", "pending", timestamp, timestamp, "Queued", source_key, 0, 0, "{}", None, 0))
        self.emit("knowledge.index.started", {"job_id": job_id, "source_key": source_key, "kind": "folder_sync"})
        threading.Thread(target=self._run_folder_sync_job, args=(job_id, folder_id), daemon=True, name=f"pks-folder-sync-{job_id[:8]}").start()
        return self.get_job(job_id) or {}

    def _run_folder_sync_job(self, job_id: str, folder_id: str) -> None:
        try:
            with self.connect() as con:
                current = con.execute("SELECT cancel_requested FROM jobs WHERE job_id=?", (job_id,)).fetchone()
                if not current:
                    return
                if current["cancel_requested"]:
                    con.execute("UPDATE jobs SET status='cancelled',updated_at=?,detail='Cancelled before start' WHERE job_id=?", (now(), job_id))
                    return
                con.execute("UPDATE jobs SET status='running',updated_at=?,detail='Scanning and indexing folder' WHERE job_id=?", (now(), job_id))
            result = self.sync_folder_source(folder_id, job_id=job_id)
            with self.connect() as con:
                current = con.execute("SELECT cancel_requested FROM jobs WHERE job_id=?", (job_id,)).fetchone()
                if result.get("cancelled") or (current and current["cancel_requested"]):
                    con.execute("UPDATE jobs SET status='cancelled',updated_at=?,detail='Cancelled after current safe synchronization boundary',result_json=? WHERE job_id=?", (now(), json.dumps(result, ensure_ascii=False), job_id))
                else:
                    total = result["imported"] + result["updated"] + result["unchanged"] + result["removed"]
                    con.execute("UPDATE jobs SET status='completed',updated_at=?,detail='Folder synchronization completed',progress_done=?,progress_total=?,result_json=? WHERE job_id=?", (now(), total, total, json.dumps(result, ensure_ascii=False), job_id))
            if not result.get("cancelled"):
                self.emit("knowledge.index.completed", {"job_id": job_id, "source_key": f"folder:{folder_id}", "kind": "folder_sync"})
        except Exception as exc:
            with self.connect() as con:
                con.execute("UPDATE jobs SET status='failed',updated_at=?,detail='Folder synchronization failed',error=? WHERE job_id=?", (now(), str(exc), job_id))
            self.emit("knowledge.index.failed", {"job_id": job_id, "source_key": f"folder:{folder_id}", "kind": "folder_sync"})

    def register_folder_source(self, root_path: Path, *, recursive: bool = True, max_files: int = 1000,
                               max_file_size_bytes: int = 10 * 1024 * 1024,
                               allowed_extensions: list[str] | None = None, privacy_level: str = "private",
                               permissions: list[str] | None = None) -> dict[str, Any]:
        if privacy_level not in VALID_PRIVACY:
            raise ValueError("Invalid privacy level")
        if max_files < 1 or max_file_size_bytes < 1:
            raise ValueError("Folder limits must be positive")
        root = Path(root_path).resolve()
        if not root.is_dir():
            raise ValueError("Folder source root must be an existing directory")
        extensions = sorted({ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in (allowed_extensions or DEFAULT_FOLDER_EXTENSIONS)})
        if not extensions:
            raise ValueError("At least one allowed extension is required")
        folder_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"pks-folder:{root}"))
        with self.connect() as con:
            con.execute(
                """INSERT INTO folder_sources(folder_id,root_path,recursive,max_files,max_file_size_bytes,allowed_extensions_json,privacy_level,permissions_json,status,last_synced_at,last_cursor,last_error)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(root_path) DO UPDATE SET recursive=excluded.recursive,max_files=excluded.max_files,
                  max_file_size_bytes=excluded.max_file_size_bytes,allowed_extensions_json=excluded.allowed_extensions_json,
                  privacy_level=excluded.privacy_level,permissions_json=excluded.permissions_json,status='registered',last_error=NULL""",
                (folder_id, str(root), int(recursive), max_files, max_file_size_bytes, json.dumps(extensions), privacy_level,
                 json.dumps(permissions or ["owner"]), "registered", None, None, None),
            )
        self.emit("knowledge.source.registered", {"source_type": "folder", "folder_id": folder_id, "root_path": str(root)})
        return self.get_folder_source(folder_id) or {}

    def get_folder_source(self, folder_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM folder_sources WHERE folder_id=?", (folder_id,)).fetchone()
        return dict(row) if row else None

    def list_folder_sources(self) -> list[dict[str, Any]]:
        with self.connect() as con:
            return [dict(row) for row in con.execute("SELECT * FROM folder_sources ORDER BY root_path")]

    def list_folder_source_files(self, folder_id: str) -> list[dict[str, Any]]:
        if not self.get_folder_source(folder_id):
            raise KeyError("Folder source not found")
        with self.connect() as con:
            rows = con.execute("""SELECT relative_path,content_hash,size_bytes,modified_ns,asset_id,state,last_seen_at
                               FROM folder_source_files WHERE folder_id=? ORDER BY relative_path""", (folder_id,)).fetchall()
        return [dict(row) for row in rows]

    def set_folder_source_state(self, folder_id: str, action: str) -> dict[str, Any]:
        if action not in {"pause", "resume"}:
            raise ValueError("Invalid folder source action")
        status = "paused" if action == "pause" else "registered"
        with self.connect() as con:
            updated = con.execute("UPDATE folder_sources SET status=?,last_error=NULL WHERE folder_id=?", (status, folder_id)).rowcount
        if not updated:
            raise KeyError("Folder source not found")
        self.emit("knowledge.source.state_changed", {"source_type": "folder", "folder_id": folder_id, "status": status})
        return self.get_folder_source(folder_id) or {}

    def remove_folder_source(self, folder_id: str) -> None:
        # Deliberately only forgets scan configuration/mappings. Existing assets
        # and archival originals remain available and are never silently deleted.
        with self.connect() as con:
            deleted = con.execute("DELETE FROM folder_sources WHERE folder_id=?", (folder_id,)).rowcount
        if not deleted:
            raise KeyError("Folder source not found")
        self.emit("knowledge.source.removed", {"source_type": "folder", "folder_id": folder_id, "assets_deleted": False})

    def check_folder_source(self, folder_id: str) -> dict[str, Any]:
        config = self.get_folder_source(folder_id)
        if not config:
            raise KeyError("Folder source not found")
        issues: list[dict[str, Any]] = []
        root = Path(config["root_path"])
        if not root.is_dir():
            issues.append({"kind": "root_unavailable", "severity": "error"})
        for item in self.list_folder_source_files(folder_id):
            asset = self.get_asset(item["asset_id"])
            if not asset:
                issues.append({"kind": "asset_missing", "severity": "error", "relative_path": item["relative_path"], "asset_id": item["asset_id"]})
                continue
            if item["state"] == "active" and asset["source_status"] != "active":
                issues.append({"kind": "state_mismatch", "severity": "warning", "relative_path": item["relative_path"], "asset_id": item["asset_id"]})
            if item["state"] == "active" and asset["index_status"] != "indexed":
                issues.append({"kind": "index_not_current", "severity": "warning", "relative_path": item["relative_path"], "asset_id": item["asset_id"], "index_status": asset["index_status"]})
            original = Path(asset["original_file_uri"])
            if not original.is_file():
                issues.append({"kind": "archival_copy_missing", "severity": "error", "relative_path": item["relative_path"], "asset_id": item["asset_id"]})
        return {"folder_id": folder_id, "status": config["status"], "file_mappings": len(self.list_folder_source_files(folder_id)), "issue_count": len(issues), "issues": issues}

    def sync_folder_source(self, folder_id: str, job_id: str | None = None) -> dict[str, Any]:
        config = self.get_folder_source(folder_id)
        if not config:
            raise KeyError("Folder source not found")
        if config["status"] == "paused":
            raise ValueError("Folder source is paused")
        root = Path(config["root_path"])
        if not root.is_dir():
            self._set_folder_sync_error(folder_id, "Registered folder is unavailable")
            raise ValueError("Registered folder is unavailable")
        root = root.resolve()
        allowed = set(json.loads(config["allowed_extensions_json"]))
        iterator = root.rglob("*") if config["recursive"] else root.glob("*")
        files: list[tuple[Path, Path, int]] = []
        skipped: list[dict[str, str]] = []
        for candidate in iterator:
            try:
                resolved = candidate.resolve()
                safe_path(root, resolved)
                if not resolved.is_file():
                    continue
                if resolved.suffix.lower() not in allowed:
                    continue
                size = resolved.stat().st_size
                if size > config["max_file_size_bytes"]:
                    skipped.append({"path": str(candidate.relative_to(root)), "reason": "file_too_large"})
                    continue
                files.append((candidate, resolved, size))
                if len(files) > config["max_files"]:
                    raise ValueError(f"Folder exceeds configured max_files={config['max_files']}")
            except ValueError as exc:
                if "max_files" in str(exc):
                    self._set_folder_sync_error(folder_id, str(exc))
                    raise
                skipped.append({"path": str(candidate), "reason": "path_outside_root"})
        total_work = len(files) + len(known) if 'known' in locals() else len(files)
        self.update_job_progress(job_id, 0, total_work, f"Discovered {len(files)} eligible files")
        seen: set[str] = set()
        observed_hashes: dict[str, str] = {}
        imported = unchanged = updated = 0
        source_module = f"folder:{folder_id}"
        with self.connect() as con:
            known = {row["relative_path"]: dict(row) for row in con.execute("SELECT * FROM folder_source_files WHERE folder_id=?", (folder_id,))}
        total_work = len(files) + len([row for row in known.values() if row["state"] == "active"])
        self.update_job_progress(job_id, 0, total_work, f"Processing {len(files)} eligible files")
        processed = 0
        cancelled = False
        for _, resolved, size in files:
            if self.is_job_cancel_requested(job_id):
                cancelled = True
                break
            relative = resolved.relative_to(root).as_posix()
            seen.add(relative)
            content_hash = digest(resolved.read_bytes())
            observed_hashes[relative] = content_hash
            modified_ns = resolved.stat().st_mtime_ns
            previous = known.get(relative)
            if previous and previous["content_hash"] == content_hash and previous["state"] == "active":
                unchanged += 1
                with self.connect() as con:
                    con.execute("UPDATE folder_source_files SET modified_ns=?,size_bytes=?,last_seen_at=? WHERE folder_id=? AND relative_path=?", (modified_ns, size, now(), folder_id, relative))
                processed += 1
                self.update_job_progress(job_id, processed, total_work, f"Unchanged: {relative}")
                continue
            asset_id = self.register_file(resolved, source_module=source_module, source_asset_id=relative,
                                          privacy_level=config["privacy_level"], permissions=json.loads(config["permissions_json"]), archive_copy=True)
            self.index(asset_id)
            with self.connect() as con:
                con.execute("""INSERT INTO folder_source_files VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(folder_id,relative_path) DO UPDATE SET content_hash=excluded.content_hash,size_bytes=excluded.size_bytes,
                  modified_ns=excluded.modified_ns,asset_id=excluded.asset_id,state='active',last_seen_at=excluded.last_seen_at""",
                            (folder_id, relative, content_hash, size, modified_ns, asset_id, "active", now()))
            if previous:
                updated += 1
            else:
                imported += 1
            processed += 1
            self.update_job_progress(job_id, processed, total_work, f"Indexed: {relative}")
        removed = 0
        removed_asset_ids: list[str] = []
        missing = [row for key, row in known.items() if key not in seen and row["state"] == "active"] if not cancelled else []
        if missing and self.is_job_cancel_requested(job_id):
            cancelled = True
            missing = []
        with self.connect() as con:
            for row in missing:
                con.execute("UPDATE folder_source_files SET state='removed',last_seen_at=? WHERE folder_id=? AND relative_path=?", (now(), folder_id, row["relative_path"]))
                con.execute("UPDATE assets SET source_status='removed',index_status='stale',updated_at=? WHERE asset_id=?", (now(), row["asset_id"]))
                removed_asset_ids.append(row["asset_id"])
                removed += 1
                processed += 1
            cursor = digest(json.dumps(sorted(observed_hashes.items()), ensure_ascii=False))
            stats = {"imported": imported, "updated": updated, "unchanged": unchanged, "removed": removed, "skipped": len(skipped), "skipped_items": skipped[:50], "cancelled": cancelled}
            status = "registered" if cancelled else "synced"
            con.execute("UPDATE folder_sources SET status=?,last_synced_at=?,last_cursor=?,last_error=NULL,last_sync_json=? WHERE folder_id=?", (status, now(), cursor, json.dumps(stats, ensure_ascii=False), folder_id))
        for asset_id in removed_asset_ids:
            self.emit("knowledge.asset.removed", {"asset_id": asset_id, "source_module": source_module})
        if removed:
            self.update_job_progress(job_id, processed, total_work, f"Removed {removed} missing mappings")
        self.emit("knowledge.source.synced", {"source_type": "folder", "folder_id": folder_id, "imported": imported, "updated": updated, "unchanged": unchanged, "removed": removed, "content_included": True})
        self.update_job_progress(job_id, processed, total_work, "Cancelled" if cancelled else "Folder synchronization completed")
        return {"folder_id": folder_id, "status": "cancelled" if cancelled else "synced", "imported": imported, "updated": updated, "unchanged": unchanged, "removed": removed, "skipped": skipped, "cursor": cursor, "cancelled": cancelled}

    def _set_folder_sync_error(self, folder_id: str, message: str) -> None:
        with self.connect() as con:
            con.execute("UPDATE folder_sources SET status='failed',last_error=? WHERE folder_id=?", (message, folder_id))

    def register_file(self, path: Path, *, source_module: str = "manual", source_asset_id: str | None = None,
                      title: str | None = None, privacy_level: str = "private", permissions: list[str] | None = None,
                      archive_copy: bool = True, tags: list[str] | None = None) -> str:
        if privacy_level not in VALID_PRIVACY:
            raise ValueError("Invalid privacy level")
        source = path.resolve()
        if not source.is_file():
            raise ValueError("Only regular files can be registered")
        data = source.read_bytes()
        content_hash = digest(data)
        source_asset_id = source_asset_id or str(source)
        asset_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source_module}:{source_asset_id}:1"))
        destination = self.originals / f"{content_hash}{source.suffix.lower()}"
        if archive_copy and not destination.exists():
            shutil.copy2(source, destination)
        uri = str(destination if archive_copy else source)
        ts = now()
        with self.connect() as con:
            existing = con.execute("SELECT asset_id, content_hash FROM assets WHERE source_module=? AND source_asset_id=? AND version='1'", (source_module, source_asset_id)).fetchone()
            if existing and existing["content_hash"] == content_hash:
                return existing["asset_id"]
            if existing:
                con.execute("DELETE FROM assets WHERE asset_id=?", (existing["asset_id"],))
            con.execute("""INSERT INTO assets(asset_id,source_asset_id,document_id,schema_version,source_module,source_type,title,created_at,updated_at,language,tags_json,original_file_uri,content_hash,mime_type,file_size,privacy_level,access_permissions_json,provenance_json)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (asset_id, source_asset_id, asset_id, SCHEMA_VERSION, source_module, source.suffix.lower().lstrip('.') or 'binary', title or source.stem, ts, ts, 'und', json.dumps(tags or [], ensure_ascii=False), uri, content_hash, LightweightParser.MIME.get(source.suffix.lower(), 'application/octet-stream'), len(data), privacy_level, json.dumps(permissions or ['owner']), json.dumps({'registered_from': str(source), 'archival_copy': archive_copy}, ensure_ascii=False)))
        self.emit("knowledge.asset.registered", {"asset_id": asset_id, "source_module": source_module})
        return asset_id

    def register_authorized_personal_note(self, payload: dict[str, Any]) -> str:
        """Persist one integrity-checked Personal Notes asset without retaining its grant."""
        source_asset = payload.get("asset")
        content = payload.get("content")
        content_sha256 = payload.get("content_sha256")
        authorization = payload.get("authorization")
        revocation_handle = authorization.get("revocation_handle") if isinstance(authorization, dict) else None
        if not isinstance(source_asset, dict) or not isinstance(content, str) or not isinstance(content_sha256, str) or not isinstance(revocation_handle, str) or not revocation_handle:
            raise ValueError("Authorized Personal Notes payload is incomplete")
        source_asset_id = str(source_asset.get("asset_id") or "")
        if not source_asset_id or source_asset.get("source_module") != "personal_notes":
            raise ValueError("Authorized payload is not a Personal Notes asset")
        if digest(content) != content_sha256 or content_sha256 != source_asset.get("content_hash"):
            raise ValueError("Authorized Personal Notes content integrity check failed")
        staging = self.data_dir / "authorized_imports"
        staging.mkdir(parents=True, exist_ok=True)
        temporary = staging / f"{uuid.uuid4()}.md"
        try:
            temporary.write_text(content, encoding="utf-8")
            asset_id = self.register_file(
                temporary,
                source_module="personal_notes",
                source_asset_id=source_asset_id,
                title=str(source_asset.get("title") or source_asset_id),
                privacy_level=str(source_asset.get("privacy_level") or "private"),
                permissions=list(source_asset.get("access_permissions") or ["owner"]),
                archive_copy=True,
                tags=list(source_asset.get("tags") or []),
            )
            # A prior authorization reconciliation may have deliberately
            # removed this PKS-owned copy. Only a new verified Personal Notes
            # authorization can recreate it; ordinary restore remains blocked.
            existing = self.get_asset(asset_id)
            if existing and not Path(existing["original_file_uri"] or "").is_file():
                destination = self.originals / f"{content_sha256}.md"
                shutil.copy2(temporary, destination)
                with self.connect() as con:
                    con.execute(
                        "UPDATE assets SET original_file_uri=?,content_hash=?,mime_type=?,file_size=?,index_status='pending',updated_at=? WHERE asset_id=?",
                        (str(destination), content_sha256, "text/markdown", len(content.encode("utf-8")), now(), asset_id),
                    )
        finally:
            temporary.unlink(missing_ok=True)
        provenance = {
            "authorized_import": True,
            "source_module": "personal_notes",
            "source_asset_id": source_asset_id,
            "source_note_id": source_asset.get("source_note_id"),
            "source_version": source_asset.get("version"),
            "content_sha256": content_sha256,
            "grant_persisted": False,
        }
        with self.connect() as con:
            con.execute(
                "UPDATE assets SET source_status='active',provenance_json=?,updated_at=? WHERE asset_id=?",
                (json.dumps(provenance, ensure_ascii=False), now(), asset_id),
            )
            con.execute(
                """INSERT INTO personal_notes_authorizations(asset_id,revocation_handle,revocation_handle_hash,last_status,checked_at,quarantined_at)
                   VALUES(?,?,?,?,?,NULL)
                   ON CONFLICT(asset_id) DO UPDATE SET revocation_handle=excluded.revocation_handle,
                     revocation_handle_hash=excluded.revocation_handle_hash,last_status=excluded.last_status,
                     checked_at=excluded.checked_at,quarantined_at=NULL""",
                (asset_id, revocation_handle, digest(revocation_handle), "active", now()),
            )
        self.emit("knowledge.personal_notes.imported", {"asset_id": asset_id, "source_asset_id": source_asset_id, "content_included": False})
        return asset_id

    def _quarantine_personal_note(self, asset_id: str, status: str) -> dict[str, Any]:
        asset = self.get_asset(asset_id)
        if not asset:
            raise KeyError("Asset not found")
        with self.connect() as con:
            chunk_ids = [row[0] for row in con.execute("SELECT chunk_id FROM chunks WHERE asset_id=?", (asset_id,))]
            if chunk_ids:
                con.executemany("DELETE FROM chunks_fts WHERE chunk_id=?", [(chunk_id,) for chunk_id in chunk_ids])
            con.execute("DELETE FROM chunks WHERE asset_id=?", (asset_id,))
            con.execute("DELETE FROM citations WHERE asset_id=?", (asset_id,))
            # Reviews can include excerpts; delete every derived report whose immutable coverage includes this asset.
            con.execute("DELETE FROM reviews WHERE coverage_json LIKE ?", (f"%{asset_id}%",))
            con.execute("UPDATE assets SET source_status=?,index_status=?,original_file_uri=NULL,extracted_text_uri=NULL,updated_at=? WHERE asset_id=?",
                        (f"authorization_{status}", f"authorization_{status}", now(), asset_id))
            con.execute("UPDATE personal_notes_authorizations SET last_status=?,checked_at=?,quarantined_at=? WHERE asset_id=?",
                        (status, now(), now(), asset_id))
        for field, root in (("original_file_uri", self.originals), ("extracted_text_uri", self.derived)):
            path = Path(asset[field] or "")
            try:
                if path.is_file() and safe_path(root, path) == path:
                    path.unlink()
            except ValueError:
                pass
        invalidated_backups = self.invalidate_backups_for_personal_note(asset_id, status)
        self.emit("knowledge.personal_notes.quarantined", {"asset_id": asset_id, "authorization_status": status, "invalidated_backup_count": len(invalidated_backups), "content_included": False})
        return {"asset_id": asset_id, "status": status, "quarantined": True, "invalidated_backups": invalidated_backups}

    def _backup_contains_personal_note(self, path: Path, asset_id: str) -> bool:
        """Return true if a PKS backup contains this asset; reject unknown backup schemas."""
        try:
            con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
            try:
                table = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='assets'").fetchone()
                if not table:
                    return True
                row = con.execute("SELECT 1 FROM assets WHERE asset_id=? AND source_module='personal_notes'", (asset_id,)).fetchone()
                return bool(row)
            finally:
                con.close()
        except sqlite3.Error:
            return True

    def invalidate_backups_for_personal_note(self, asset_id: str, reason: str) -> list[str]:
        """Delete PKS-owned backups that contain, or cannot rule out, revoked note content."""
        with self.connect() as con:
            rows = con.execute("SELECT * FROM backup_records WHERE status='active'").fetchall()
        candidates: dict[Path, list[str]] = {}
        for row in rows:
            record = dict(row)
            try:
                covered = asset_id in json.loads(record["personal_notes_asset_ids_json"])
                path = safe_path(self.backups, record["backup_path"])
            except (ValueError, json.JSONDecodeError):
                covered, path = True, self.backups / "invalid-record.sqlite3"
            if covered:
                candidates.setdefault(path, []).append(record["backup_id"])
        # Legacy or interrupted backups may not have a manifest. Inspect every
        # PKS-owned SQLite backup and delete it whenever its contents cannot be
        # proven free of the revoked Personal Notes asset.
        for path in self.backups.glob("*.sqlite3"):
            try:
                safe = safe_path(self.backups, path)
            except ValueError:
                continue
            if self._backup_contains_personal_note(safe, asset_id):
                candidates.setdefault(safe, [])
        invalidated: list[str] = []
        for path, record_ids in candidates.items():
            deleted = not path.exists()
            if path.is_file():
                try:
                    path.unlink()
                    deleted = True
                except PermissionError:
                    deleted = False
            with self.connect() as con:
                for backup_id in record_ids:
                    state = "invalidated" if deleted else "pending_invalidation"
                    con.execute("UPDATE backup_records SET status=?,invalidated_at=?,invalidation_reason=? WHERE backup_id=?", (state, now() if deleted else None, f"personal_notes_{reason}:{asset_id}", backup_id))
            if deleted:
                invalidated.append(path.name)
        return sorted(invalidated)

    def retry_pending_backup_invalidations(self) -> list[str]:
        """Retry deletion of PKS backups that were locked during an earlier revocation."""
        with self.connect() as con:
            rows = con.execute("SELECT backup_id,backup_path FROM backup_records WHERE status='pending_invalidation'").fetchall()
        deleted: list[str] = []
        for row in rows:
            try:
                path = safe_path(self.backups, row["backup_path"])
                if path.exists():
                    path.unlink()
            except (PermissionError, ValueError):
                continue
            with self.connect() as con:
                con.execute("UPDATE backup_records SET status='invalidated',invalidated_at=? WHERE backup_id=?", (now(), row["backup_id"]))
            deleted.append(path.name)
        return sorted(deleted)

    def reconcile_personal_notes_authorizations(self, status_resolver) -> dict[str, Any]:
        retried_backups = self.retry_pending_backup_invalidations()
        with self.connect() as con:
            rows = con.execute("""SELECT a.asset_id,p.revocation_handle FROM assets a
                LEFT JOIN personal_notes_authorizations p ON p.asset_id=a.asset_id
                WHERE a.source_module='personal_notes' AND a.source_status='active'""").fetchall()
        result = {"checked": 0, "active": 0, "quarantined": [], "retried_invalidated_backups": retried_backups}
        for row in rows:
            asset_id, handle = row["asset_id"], row["revocation_handle"]
            result["checked"] += 1
            try:
                status = status_resolver(handle) if handle else "unverifiable"
            except Exception:
                status = "unverifiable"
            if status == "active":
                with self.connect() as con:
                    con.execute("UPDATE personal_notes_authorizations SET last_status='active',checked_at=? WHERE asset_id=?", (now(), asset_id))
                result["active"] += 1
            else:
                result["quarantined"].append(self._quarantine_personal_note(asset_id, status if status in {"revoked", "expired", "unknown"} else "unverifiable"))
        return result

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
        return dict(row) if row else None

    def restore_removed_asset(self, asset_id: str) -> dict[str, Any]:
        asset = self.get_asset(asset_id)
        if not asset:
            raise KeyError("Asset not found")
        if asset["source_status"] != "removed":
            raise ValueError("Only removed assets can be restored")
        with self.connect() as con:
            con.execute("UPDATE assets SET source_status='active',index_status=?,updated_at=? WHERE asset_id=?", ("indexed" if Path(asset["extracted_text_uri"] or "").is_file() else "pending", now(), asset_id))
            con.execute("UPDATE folder_source_files SET state='active',last_seen_at=? WHERE asset_id=? AND state='removed'", (now(), asset_id))
        self.emit("knowledge.asset.restored", {"asset_id": asset_id})
        return self.get_asset(asset_id) or {}

    def removal_impact(self, asset_id: str) -> dict[str, Any]:
        asset = self.get_asset(asset_id)
        if not asset:
            raise KeyError("Asset not found")
        with self.connect() as con:
            chunk_ids = [row[0] for row in con.execute("SELECT chunk_id FROM chunks WHERE asset_id=?", (asset_id,))]
            citations = con.execute("SELECT COUNT(*) FROM citations WHERE asset_id=?", (asset_id,)).fetchone()[0]
            mappings = [dict(row) for row in con.execute("SELECT folder_id,relative_path,state FROM folder_source_files WHERE asset_id=?", (asset_id,))]
            reviews = [row[0] for row in con.execute("SELECT review_id FROM reviews WHERE coverage_json LIKE ?", (f"%{asset_id}%",))]
        original = Path(asset["original_file_uri"] or "")
        try:
            archival_owned = original.is_file() and safe_path(self.originals, original) == original
        except ValueError:
            archival_owned = False
        derived = Path(asset["extracted_text_uri"] or "")
        try:
            derived_owned = derived.is_file() and safe_path(self.derived, derived) == derived
        except ValueError:
            derived_owned = False
        return {
            "asset_id": asset_id,
            "asset_title": asset["title"],
            "asset_source_module": asset["source_module"],
            "source_status": asset["source_status"],
            "chunk_count": len(chunk_ids),
            "citation_count": citations,
            "review_ids_with_historical_coverage": reviews,
            "folder_mappings": mappings,
            "archival_copy": {"owned_by_pks": archival_owned, "will_delete": archival_owned, "exists": original.is_file()},
            "derived_text": {"owned_by_pks": derived_owned, "will_delete": derived_owned, "exists": derived.is_file()},
            "external_source_will_not_be_deleted": not archival_owned,
        }

    def create_removal_request(self, asset_id: str) -> dict[str, Any]:
        asset = self.get_asset(asset_id)
        if not asset:
            raise KeyError("Asset not found")
        if asset["source_status"] != "removed":
            raise ValueError("Only removed assets may enter the permanent removal workflow")
        with self.connect() as con:
            active = con.execute("SELECT request_id FROM removal_requests WHERE asset_id=? AND status IN ('pending_removal','approved_removal')", (asset_id,)).fetchone()
            if active:
                raise RuntimeError(f"Active removal request already exists: {active['request_id']}")
        token = secrets.token_urlsafe(24)
        request_id = str(uuid.uuid4())
        impact = self.removal_impact(asset_id)
        with self.connect() as con:
            con.execute("INSERT INTO removal_requests(request_id,asset_id,status,confirmation_token_hash,impact_json,created_at,detail) VALUES(?,?,?,?,?,?,?)",
                        (request_id, asset_id, "pending_removal", digest(token), json.dumps(impact, ensure_ascii=False), now(), "Awaiting explicit confirmation token"))
            con.execute("UPDATE assets SET source_status='pending_removal',updated_at=? WHERE asset_id=?", (now(), asset_id))
        self.emit("knowledge.asset.removal_requested", {"request_id": request_id, "asset_id": asset_id, "content_included": False})
        return {"request_id": request_id, "status": "pending_removal", "confirmation_token": token, "impact": impact}

    def get_removal_request(self, request_id: str) -> dict[str, Any] | None:
        with self.connect() as con:
            row = con.execute("SELECT * FROM removal_requests WHERE request_id=?", (request_id,)).fetchone()
        return dict(row) if row else None

    def cancel_removal_request(self, request_id: str) -> dict[str, Any]:
        request = self.get_removal_request(request_id)
        if not request:
            raise KeyError("Removal request not found")
        if request["status"] != "pending_removal":
            raise ValueError("Only pending removal requests can be cancelled")
        with self.connect() as con:
            con.execute("UPDATE removal_requests SET status='cancelled',cancelled_at=?,detail='Cancelled by user' WHERE request_id=?", (now(), request_id))
            con.execute("UPDATE assets SET source_status='removed',updated_at=? WHERE asset_id=?", (now(), request["asset_id"]))
        self.emit("knowledge.asset.removal_cancelled", {"request_id": request_id, "asset_id": request["asset_id"]})
        return self.get_removal_request(request_id) or {}

    def approve_removal_request(self, request_id: str, confirmation_token: str) -> dict[str, Any]:
        request = self.get_removal_request(request_id)
        if not request:
            raise KeyError("Removal request not found")
        if request["status"] != "pending_removal":
            raise ValueError("Removal request is not pending")
        if not secrets.compare_digest(request["confirmation_token_hash"], digest(confirmation_token)):
            raise PermissionError("Invalid confirmation token")
        with self.connect() as con:
            con.execute("UPDATE removal_requests SET status='approved_removal',approved_at=?,detail='Approved; completing PKS-owned deletion' WHERE request_id=?", (now(), request_id))
        return self._complete_removal_request(request_id)

    def _complete_removal_request(self, request_id: str) -> dict[str, Any]:
        request = self.get_removal_request(request_id)
        if not request or request["status"] != "approved_removal":
            raise ValueError("Removal request is not approved")
        asset = self.get_asset(request["asset_id"])
        if not asset:
            raise ValueError("Asset already absent")
        impact = json.loads(request["impact_json"])
        with self.connect() as con:
            chunk_ids = [row[0] for row in con.execute("SELECT chunk_id FROM chunks WHERE asset_id=?", (asset["asset_id"],))]
            if chunk_ids:
                con.executemany("DELETE FROM chunks_fts WHERE chunk_id=?", [(chunk_id,) for chunk_id in chunk_ids])
            con.execute("DELETE FROM citations WHERE asset_id=?", (asset["asset_id"],))
            con.execute("DELETE FROM folder_source_files WHERE asset_id=?", (asset["asset_id"],))
            con.execute("DELETE FROM assets WHERE asset_id=?", (asset["asset_id"],))
            con.execute("UPDATE removal_requests SET status='completed',completed_at=?,detail='PKS-owned metadata and derived data deleted' WHERE request_id=?", (now(), request_id))
        for field in ("original_file_uri", "extracted_text_uri"):
            path = Path(asset[field] or "")
            root = self.originals if field == "original_file_uri" else self.derived
            try:
                if path.is_file() and safe_path(root, path) == path:
                    path.unlink()
            except ValueError:
                pass
        self.emit("knowledge.asset.removed_permanently", {"request_id": request_id, "asset_id": asset["asset_id"], "chunk_count": impact["chunk_count"], "citation_count": impact["citation_count"], "external_source_deleted": False})
        return self.get_removal_request(request_id) or {}

    def list_assets(self, principal: str = "owner") -> list[dict[str, Any]]:
        with self.connect() as con:
            rows = con.execute("SELECT * FROM assets WHERE source_status='active' ORDER BY updated_at DESC").fetchall()
        return [dict(row) for row in rows if principal in json.loads(row["access_permissions_json"])]

    def list_removed_assets(self, principal: str = "owner") -> list[dict[str, Any]]:
        with self.connect() as con:
            rows = con.execute("SELECT * FROM assets WHERE source_status IN ('removed','pending_removal') OR source_status LIKE 'authorization_%' ORDER BY updated_at DESC").fetchall()
        output = []
        for row in rows:
            asset = dict(row)
            if principal not in json.loads(asset["access_permissions_json"]):
                continue
            asset["archival_copy_retained"] = Path(asset["original_file_uri"] or "").is_file()
            output.append(asset)
        return output

    def index(self, asset_id: str, parser: DocumentParser | None = None, embedder: HashEmbeddingProvider | None = None) -> str:
        parser, embedder = parser or LightweightParser(), embedder or HashEmbeddingProvider()
        job_id, started = str(uuid.uuid4()), now()
        with self.connect() as con:
            con.execute("INSERT INTO jobs(job_id,kind,status,created_at,updated_at,detail) VALUES(?,?,?,?,?,?)", (job_id, "index", "running", started, started, asset_id))
        try:
            asset = self.get_asset(asset_id)
            if not asset:
                raise ValueError("Asset not found")
            if asset["source_status"] != "active":
                raise ValueError("Only active assets can be indexed")
            parsed = parser.parse(Path(asset["original_file_uri"]))
            derived_path = self.derived / f"{asset_id}.txt"
            derived_path.write_text(parsed.text, encoding="utf-8")
            prepared = chunks(parsed)
            with self.connect() as con:
                old_ids = [r[0] for r in con.execute("SELECT chunk_id FROM chunks WHERE asset_id=?", (asset_id,))]
                if old_ids:
                    con.executemany("DELETE FROM chunks_fts WHERE chunk_id=?", [(x,) for x in old_ids])
                con.execute("DELETE FROM chunks WHERE asset_id=?", (asset_id,))
                for item in prepared:
                    chunk_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{asset_id}:{item['offset_start']}:{digest(item['text'])}"))
                    embedding = embedder.embed(item["text"])
                    con.execute("INSERT INTO chunks VALUES(?,?,?,?,?,?,?,?,?,?,?)", (chunk_id, asset_id, item['text'], item['section'], item['page'], item['offset_start'], item['offset_end'], digest(item['text']), json.dumps(embedding), embedder.model_id, 1))
                    con.execute("INSERT INTO chunks_fts(chunk_id,title,text,source_module) VALUES(?,?,?,?)", (chunk_id, asset['title'], item['text'], asset['source_module']))
                con.execute("UPDATE assets SET extracted_text_uri=?,index_status=?,parse_warnings_json=?,updated_at=? WHERE asset_id=?", (str(derived_path), 'indexed' if prepared else 'requires_manual_review', json.dumps(parsed.warnings, ensure_ascii=False), now(), asset_id))
                con.execute("UPDATE jobs SET status='completed',updated_at=?,detail=? WHERE job_id=?", (now(), f'{len(prepared)} chunks', job_id))
            self.emit("knowledge.index.completed", {"asset_id": asset_id, "job_id": job_id, "chunks": len(prepared)})
        except Exception as exc:
            with self.connect() as con:
                con.execute("UPDATE jobs SET status='failed',updated_at=?,detail=? WHERE job_id=?", (now(), str(exc), job_id))
            self.emit("knowledge.index.failed", {"asset_id": asset_id, "job_id": job_id})
            raise
        return job_id

    def search(self, query: str, *, principal: str = "owner", mode: str = "hybrid", limit: int = 8, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        filters = filters or {}
        allowed = {a['asset_id']: a for a in self.list_assets(principal) if all(str(a.get(key)) == str(value) for key, value in filters.items() if value is not None)}
        if not allowed:
            return []
        with self.connect() as con:
            chunk_rows = con.execute("SELECT * FROM chunks WHERE active=1").fetchall()
            keyword_rows: list[sqlite3.Row] = []
            if mode in {"keyword", "hybrid"}:
                try:
                    keyword_rows = con.execute("SELECT chunk_id, bm25(chunks_fts) score FROM chunks_fts WHERE chunks_fts MATCH ? LIMIT 50", (" ".join(tokens(query)[:12]) or query,)).fetchall()
                except sqlite3.OperationalError:
                    keyword_rows = con.execute("SELECT chunk_id, 0 score FROM chunks_fts WHERE text LIKE ? LIMIT 50", (f"%{query}%",)).fetchall()
        # The no-download hash provider is a lexical/vector fallback, not a
        # semantic model. Require a real token intersection so hash collisions
        # cannot surface unrelated current chunks for a removed exact term.
        query_terms = set(tokens(query))
        vector = HashEmbeddingProvider().embed(query)
        dense = sorted(
            (
                (cosine(vector, json.loads(row['embedding_json'])), dict(row))
                for row in chunk_rows
                if row['asset_id'] in allowed and query_terms.intersection(tokens(row['text']))
            ),
            key=lambda x: x[0],
            reverse=True,
        )
        kw_rank = {row['chunk_id']: rank + 1 for rank, row in enumerate(keyword_rows) if any(c['chunk_id'] == row['chunk_id'] for _, c in dense)}
        dense_rank = {row['chunk_id']: rank + 1 for rank, (_, row) in enumerate(dense)}
        candidate_ids = set(dense_rank) | set(kw_rank)
        result = []
        for chunk_id in candidate_ids:
            if mode == 'keyword' and chunk_id not in kw_rank: continue
            if mode == 'vector' and chunk_id not in dense_rank: continue
            row = next((r for _, r in dense if r['chunk_id'] == chunk_id), None)
            if not row: continue
            score = (1 / (60 + dense_rank.get(chunk_id, 999)) if mode != 'keyword' else 0) + (1 / (60 + kw_rank.get(chunk_id, 999)) if mode != 'vector' else 0)
            asset = allowed[row['asset_id']]
            result.append({"asset_id": asset['asset_id'], "chunk_id": chunk_id, "title": asset['title'], "text": row['text'], "source_module": asset['source_module'], "source_type": asset['source_type'], "created_at": asset['created_at'], "section": row['section_path'], "page": row['page'], "original_file_uri": asset['original_file_uri'], "score": score, "dense_rank": dense_rank.get(chunk_id), "keyword_rank": kw_rank.get(chunk_id)})
        return sorted(result, key=lambda x: x['score'], reverse=True)[:limit]

    def citation(self, result: dict[str, Any]) -> dict[str, Any]:
        citation_id = str(uuid.uuid4())
        with self.connect() as con:
            con.execute("INSERT INTO citations VALUES(?,?,?,?)", (citation_id, result['asset_id'], result['chunk_id'], now()))
        return {"citation_id": citation_id, "asset_id": result['asset_id'], "chunk_id": result['chunk_id'], "title": result['title'], "section": result['section'], "page": result['page'], "original_file_uri": result['original_file_uri']}

    def review(self, start_at: str, end_at: str, principal: str = "owner") -> dict[str, Any]:
        assets = [a for a in self.list_assets(principal) if start_at <= a['created_at'] <= end_at]
        excerpts = []
        for asset in assets:
            matches = self.search(asset['title'], principal=principal, limit=1)
            if matches: excerpts.append(f"- {asset['title']}: {matches[0]['text'][:240]}")
        review_id = str(uuid.uuid4())
        body = "# 知识回顾\n\n## 覆盖范围\n" + ("\n".join(f"- {x['title']}" for x in assets) or "- 在该时间范围内没有获授权记录。") + "\n\n## 重要新知识\n" + ("\n".join(excerpts) or "证据不足，未生成推断。") + "\n\n## 待进一步反思的问题\n- 哪些原始记录需要补充标签、来源或授权范围？"
        with self.connect() as con:
            con.execute("INSERT INTO reviews VALUES(?,?,?,?,?,?,?)", (review_id, start_at, end_at, 'completed', body, json.dumps({'assets': [a['asset_id'] for a in assets]}), now()))
        self.emit('knowledge.review.completed', {'review_id': review_id, 'asset_count': len(assets)})
        return {'review_id': review_id, 'body': body, 'coverage': [a['asset_id'] for a in assets]}

    def backup(self) -> Path:
        destination = self.backups / f"metadata-{datetime.now().strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}.sqlite3"
        with self.connect() as con:
            personal_notes_asset_ids = [row[0] for row in con.execute("SELECT asset_id FROM assets WHERE source_module='personal_notes' AND source_status='active'")]
        source = self.connect()
        target = sqlite3.connect(destination)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        with self.connect() as con:
            con.execute(
                "INSERT INTO backup_records(backup_id,backup_path,created_at,personal_notes_asset_ids_json,status) VALUES(?,?,?,?,?)",
                (str(uuid.uuid4()), str(destination), now(), json.dumps(personal_notes_asset_ids), "active"),
            )
        return destination


class KnowledgeSourceAdapter(Protocol):
    def health_check(self) -> dict[str, Any]: ...
    def list_assets(self) -> list[dict[str, Any]]: ...
    def get_asset_metadata(self, source_asset_id: str) -> dict[str, Any]: ...
    def get_asset_content(self, source_asset_id: str) -> bytes: ...
    def list_changed_assets(self, cursor: str | None) -> list[dict[str, Any]]: ...
    def retrieve_asset_version(self, source_asset_id: str, version: str) -> dict[str, Any]: ...
    def export_asset(self, source_asset_id: str) -> dict[str, Any]: ...
    def get_sync_cursor(self) -> str | None: ...