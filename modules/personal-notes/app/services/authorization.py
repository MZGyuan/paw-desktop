from __future__ import annotations

import json
import hashlib
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AuthorizationError(PermissionError):
    pass


class AuthorizationLedger:
    """Local V0.1 capability ledger, intentionally replaceable by PAW Secure Core."""

    def __init__(self, data_dir: Path):
        self.path = data_dir / "integration_authorization.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS grants (
                    grant_id TEXT PRIMARY KEY,
                    asset_id TEXT NOT NULL,
                    grantee_module TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT,
                    revoked_at TEXT,
                    note TEXT,
                    revocation_handle_hash TEXT
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    action TEXT NOT NULL,
                    grant_id TEXT,
                    actor_module TEXT,
                    payload TEXT NOT NULL
                );
                """
            )
            columns = {row[1] for row in db.execute("PRAGMA table_info(grants)")}
            if "revocation_handle_hash" not in columns:
                db.execute("ALTER TABLE grants ADD COLUMN revocation_handle_hash TEXT")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def _audit(self, action: str, grant_id: str | None, actor_module: str | None, payload: dict) -> None:
        with self._connect() as db:
            db.execute(
                "INSERT INTO audit_log(occurred_at,action,grant_id,actor_module,payload) VALUES(?,?,?,?,?)",
                (utc_now(), action, grant_id, actor_module, json.dumps(payload, ensure_ascii=False)),
            )

    @staticmethod
    def _revocation_handle(grant_id: str) -> str:
        # The grant is random and secret; this one-way derivative is only a
        # status capability and can never authorize a content read.
        return hashlib.sha256(f"personal-notes-revocation-v1:{grant_id}".encode("utf-8")).hexdigest()

    def create_grant(self, *, asset_id: str, grantee_module: str, scope: str, expires_at: datetime, note: str | None = None) -> dict:
        if grantee_module not in {"research", "blog", "podcast", "rag", "knowledge"}:
            raise ValueError("unsupported grantee_module")
        if scope not in {"metadata", "content"}:
            raise ValueError("scope must be metadata or content")
        if expires_at <= datetime.now(timezone.utc):
            raise ValueError("expires_at must be in the future")
        grant_id = secrets.token_urlsafe(32)
        revocation_handle = self._revocation_handle(grant_id)
        record = {
            "grant_id": grant_id,
            "asset_id": asset_id,
            "grantee_module": grantee_module,
            "scope": scope,
            "created_at": utc_now(),
            "expires_at": expires_at.isoformat(),
            "revoked_at": None,
            "note": note,
            "revocation_handle_hash": hashlib.sha256(revocation_handle.encode("utf-8")).hexdigest(),
        }
        with self._connect() as db:
            db.execute(
                """INSERT INTO grants(grant_id,asset_id,grantee_module,scope,created_at,expires_at,revoked_at,note,revocation_handle_hash)
                   VALUES(:grant_id,:asset_id,:grantee_module,:scope,:created_at,:expires_at,:revoked_at,:note,:revocation_handle_hash)""",
                record,
            )
        self._audit("grant.created", grant_id, "owner", {"asset_id": asset_id, "grantee_module": grantee_module, "scope": scope})
        return {**record, "revocation_handle": revocation_handle}

    def authorize(self, grant_id: str, *, asset_id: str, consumer_module: str, required_scope: str) -> dict:
        with self._connect() as db:
            row = db.execute("SELECT * FROM grants WHERE grant_id=?", (grant_id,)).fetchone()
        if not row:
            self._audit("grant.denied", grant_id, consumer_module, {"reason": "unknown_grant", "asset_id": asset_id})
            raise AuthorizationError("unknown grant")
        grant = dict(row)
        expired = grant["expires_at"] and datetime.fromisoformat(grant["expires_at"]) <= datetime.now(timezone.utc)
        valid_scope = grant["scope"] == "content" or grant["scope"] == required_scope
        if grant["revoked_at"] or expired or grant["asset_id"] != asset_id or grant["grantee_module"] != consumer_module or not valid_scope:
            self._audit("grant.denied", grant_id, consumer_module, {"reason": "grant_constraints", "asset_id": asset_id})
            raise AuthorizationError("grant is not valid for this asset, consumer, or scope")
        self._audit("grant.used", grant_id, consumer_module, {"asset_id": asset_id, "scope": required_scope})
        return {**grant, "revocation_handle": self._revocation_handle(grant_id)}

    def revocation_status(self, revocation_handle: str, consumer_module: str) -> str:
        if consumer_module != "knowledge":
            return "unknown"
        handle_hash = hashlib.sha256(revocation_handle.encode("utf-8")).hexdigest()
        with self._connect() as db:
            row = db.execute("SELECT * FROM grants WHERE revocation_handle_hash=?", (handle_hash,)).fetchone()
        if not row:
            return "unknown"
        grant = dict(row)
        expired = grant["expires_at"] and datetime.fromisoformat(grant["expires_at"]) <= datetime.now(timezone.utc)
        status = "revoked" if grant["revoked_at"] else "expired" if expired else "active"
        self._audit("grant.status_checked", grant["grant_id"], consumer_module, {"status": status})
        return status

    def revoke(self, grant_id: str) -> bool:
        with self._connect() as db:
            updated = db.execute("UPDATE grants SET revoked_at=? WHERE grant_id=? AND revoked_at IS NULL", (utc_now(), grant_id)).rowcount
        if updated:
            self._audit("grant.revoked", grant_id, "owner", {})
        return bool(updated)

    def audit(self, grant_id: str | None = None) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM audit_log " + ("WHERE grant_id=? " if grant_id else "") + "ORDER BY id", (grant_id,) if grant_id else ()).fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]