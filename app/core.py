from __future__ import annotations

import json
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


class SharedIntegrationCore:
    """Compatibility core; Personal Notes remains authoritative for its grants."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        (db_path.parent / "feedback").mkdir(exist_ok=True)
        (db_path.parent / "backups").mkdir(exist_ok=True)
        (db_path.parent / "logs").mkdir(exist_ok=True)
        self._migrate()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _migrate(self) -> None:
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS modules(
                    module_id TEXT PRIMARY KEY, name TEXT NOT NULL, base_url TEXT NOT NULL,
                    health_path TEXT NOT NULL, launch_path TEXT NOT NULL, project_path TEXT,
                    python_path TEXT, entry_path TEXT, managed INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 1, authorization_domain TEXT,
                    capabilities TEXT NOT NULL DEFAULT '[]', updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS assets(
                    registration_id TEXT PRIMARY KEY, source_module TEXT NOT NULL,
                    source_asset_id TEXT NOT NULL, content_hash TEXT, privacy_level TEXT,
                    provenance TEXT NOT NULL, status TEXT NOT NULL, registered_at TEXT NOT NULL,
                    UNIQUE(source_module, source_asset_id)
                );
                CREATE TABLE IF NOT EXISTS audit_events(
                    event_id TEXT PRIMARY KEY, occurred_at TEXT NOT NULL, event_type TEXT NOT NULL,
                    module_id TEXT, correlation_id TEXT, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS feedback(
                    feedback_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, category TEXT NOT NULL,
                    status TEXT NOT NULL, content TEXT NOT NULL, context TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lifecycle(
                    module_id TEXT PRIMARY KEY, pid INTEGER, started_at TEXT, stopped_at TEXT,
                    last_status TEXT NOT NULL, last_error TEXT, last_log_path TEXT
                );
                """
            )
            columns = {row["name"] for row in db.execute("PRAGMA table_info(lifecycle)").fetchall()}
            if "last_log_path" not in columns:
                db.execute("ALTER TABLE lifecycle ADD COLUMN last_log_path TEXT")

    def seed_modules(self, items: list[dict[str, Any]]) -> None:
        with self._connect() as db:
            for item in items:
                db.execute(
                    """INSERT INTO modules(module_id,name,base_url,health_path,launch_path,project_path,python_path,entry_path,managed,enabled,authorization_domain,capabilities,updated_at)
                    VALUES(:module_id,:name,:base_url,:health_path,:launch_path,:project_path,:python_path,:entry_path,:managed,:enabled,:authorization_domain,:capabilities,:updated_at)
                    ON CONFLICT(module_id) DO UPDATE SET name=excluded.name,base_url=excluded.base_url,health_path=excluded.health_path,launch_path=excluded.launch_path,project_path=excluded.project_path,python_path=excluded.python_path,entry_path=excluded.entry_path,managed=excluded.managed,enabled=excluded.enabled,authorization_domain=excluded.authorization_domain,capabilities=excluded.capabilities,updated_at=excluded.updated_at""",
                    {**item, "capabilities": json.dumps(item["capabilities"], ensure_ascii=False), "updated_at": now()},
                )

    def modules(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM modules ORDER BY module_id").fetchall()
        return [{**dict(row), "managed": bool(row["managed"]), "enabled": bool(row["enabled"]), "capabilities": json.loads(row["capabilities"])} for row in rows]

    def module(self, module_id: str) -> dict[str, Any] | None:
        return next((item for item in self.modules() if item["module_id"] == module_id), None)

    def lifecycle(self, module_id: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute("SELECT * FROM lifecycle WHERE module_id=?", (module_id,)).fetchone()
        return dict(row) if row else None

    def set_lifecycle(
        self,
        module_id: str,
        *,
        pid: int | None,
        status: str,
        error: str | None = None,
        log_path: str | None = None,
        stopped: bool = False,
    ) -> None:
        with self._connect() as db:
            db.execute(
                """INSERT INTO lifecycle(module_id,pid,started_at,stopped_at,last_status,last_error,last_log_path) VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(module_id) DO UPDATE SET pid=excluded.pid,started_at=CASE WHEN excluded.pid IS NOT NULL THEN excluded.started_at ELSE lifecycle.started_at END,stopped_at=excluded.stopped_at,last_status=excluded.last_status,last_error=excluded.last_error,last_log_path=COALESCE(excluded.last_log_path,lifecycle.last_log_path)""",
                (module_id, pid, now() if pid else None, now() if stopped else None, status, error, log_path),
            )

    def audit(self, event_type: str, module_id: str | None, payload: dict[str, Any], correlation_id: str | None = None) -> str:
        event_id = uid("audit")
        with self._connect() as db:
            db.execute("INSERT INTO audit_events VALUES(?,?,?,?,?,?)", (event_id, now(), event_type, module_id, correlation_id, json.dumps(payload, ensure_ascii=False)))
        return event_id

    def audits(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM audit_events ORDER BY occurred_at DESC LIMIT ?", (limit,)).fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]

    def register_asset(self, *, source_module: str, source_asset_id: str, content_hash: str | None, privacy_level: str | None, provenance: dict[str, Any], status: str = "metadata_registered") -> dict[str, Any]:
        registration_id = uid("assetreg")
        with self._connect() as db:
            db.execute(
                """INSERT INTO assets VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(source_module,source_asset_id)
                DO UPDATE SET content_hash=excluded.content_hash,privacy_level=excluded.privacy_level,provenance=excluded.provenance,status=excluded.status,registered_at=excluded.registered_at""",
                (registration_id, source_module, source_asset_id, content_hash, privacy_level, json.dumps(provenance, ensure_ascii=False), status, now()),
            )
            row = db.execute("SELECT * FROM assets WHERE source_module=? AND source_asset_id=?", (source_module, source_asset_id)).fetchone()
        self.audit("shared.asset.registered", source_module, {"source_asset_id": source_asset_id, "status": status})
        return {**dict(row), "provenance": json.loads(row["provenance"])}

    def assets(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM assets ORDER BY registered_at DESC").fetchall()
        return [{**dict(row), "provenance": json.loads(row["provenance"])} for row in rows]

    def submit_feedback(self, category: str, content: str, context: dict[str, Any]) -> dict[str, Any]:
        item = {"feedback_id": uid("feedback"), "created_at": now(), "category": category, "status": "new", "content": content, "context": context}
        with self._connect() as db:
            db.execute("INSERT INTO feedback VALUES(:feedback_id,:created_at,:category,:status,:content,:context)", {**item, "context": json.dumps(context, ensure_ascii=False)})
        self.audit("desktop.feedback.submitted", "desktop", {"feedback_id": item["feedback_id"], "category": category})
        return item

    def feedback(self) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM feedback ORDER BY created_at DESC").fetchall()
        return [{**dict(row), "context": json.loads(row["context"])} for row in rows]

    def backup(self, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.db_path, destination)
        self.audit("desktop.backup.created", "desktop", {"path": str(destination)})
        return destination
