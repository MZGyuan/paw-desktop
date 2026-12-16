from __future__ import annotations

import hashlib

from app.adapters.personal_notes import PersonalNotesClient
from app.storage import Repository, now


class PersonalNotesImportService:
    def __init__(self, repo: Repository, client: PersonalNotesClient):
        self.repo = repo
        self.client = client

    def import_asset(self, topic_id: str, asset_id: str, grant_id: str) -> dict:
        if not self.repo.get_topic(topic_id):
            raise LookupError("topic not found")
        run = self.repo.create_run(topic_id, "personal_notes_import")
        self.repo.set_run(run["id"], status="running", stage="importing_personal_note")
        try:
            payload = self.client.fetch_authorized_asset(asset_id, grant_id)
            asset, content = payload["asset"], payload["content"]
            content_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
            declared_sha256 = payload["content_sha256"]
            asset_sha256 = asset.get("content_hash")
            if content_sha256 != declared_sha256 or asset_sha256 != content_sha256:
                raise ValueError("Personal Notes content integrity verification failed")
            document_id, deduplicated = self.repo.archive_document(
                url=f"personal_notes://asset/{asset['asset_id']}",
                title=asset["title"],
                content=content.encode("utf-8"),
                source_type="personal_notes_authorized",
                scope="local",
                language=asset.get("language"),
                topic_id=topic_id,
                run_id=run["id"],
                mime_type="text/markdown",
                dedupe_identity=f"personal_notes_asset:{asset['asset_id']}",
                metadata={
                    "source_module": "personal_notes",
                    "source_asset_id": asset["asset_id"],
                    "source_note_id": asset["source_note_id"],
                    "source_version": asset["version"],
                    "source_content_sha256": content_sha256,
                    "privacy_level": asset["privacy_level"],
                    "authorization_grant_present": True,
                    "authorization_scope": "content",
                    "import_mode": "explicit_user_authorization",
                },
            )
            self.repo.set_run(run["id"], status="completed", stage="completed", completed_at=now(), checkpoint={"document_id": document_id, "source_asset_id": asset_id, "deduplicated": deduplicated})
            self.repo.event("research.personal_notes.imported", run["id"], {"topic_id": topic_id, "document_id": document_id, "source_asset_id": asset_id})
            return {"run_id": run["id"], "document_id": document_id, "source_asset_id": asset_id, "deduplicated": deduplicated}
        except Exception as error:
            self.repo.set_run(run["id"], status="failed", stage="failed", completed_at=now(), errors=[str(error)])
            self.repo.event("research.personal_notes.import_failed", run["id"], {"topic_id": topic_id, "source_asset_id": asset_id, "error": str(error)})
            raise