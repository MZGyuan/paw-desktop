from app.services.personal_notes_import import PersonalNotesImportService
from app.storage import Repository
import hashlib
import pytest


class FakePersonalNotesClient:
    def fetch_authorized_asset(self, asset_id: str, grant_id: str) -> dict:
        assert asset_id == "personal_notes:note-1:v2"
        assert grant_id == "grant-123"
        content = "# 授权的个人想法\n\n仅用于本地研究上下文。"
        return {
            "asset": {
                "asset_id": asset_id,
                "source_note_id": "note-1",
                "title": "授权的个人想法",
                "version": 2,
                "privacy_level": "private",
                "language": "zh",
                "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            },
            "content": content,
            "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        }


def test_explicitly_authorized_personal_note_becomes_traceable_local_evidence(tmp_path):
    repo = Repository(tmp_path / "research.sqlite3")
    topic = repo.create_topic("授权导入测试", None, ["academic"])
    result = PersonalNotesImportService(repo, FakePersonalNotesClient()).import_asset(topic["id"], "personal_notes:note-1:v2", "grant-123")
    document = repo.search_documents("")[0]
    assert result["document_id"] == document["id"]
    assert document["source_type"] == "personal_notes_authorized"
    import json
    metadata = json.loads(document["metadata"])
    assert metadata["source_asset_id"] == "personal_notes:note-1:v2"
    assert metadata["authorization_grant_present"] is True
    assert "authorization_grant_id" not in metadata
    assert metadata["source_content_sha256"] == hashlib.sha256("# 授权的个人想法\n\n仅用于本地研究上下文。".encode("utf-8")).hexdigest()
    assert b"\xe6\x8e\x88" in (tmp_path / document["original_path"]).read_bytes()


def test_personal_notes_import_rejects_tampered_content_hash(tmp_path):
    class TamperedClient(FakePersonalNotesClient):
        def fetch_authorized_asset(self, asset_id: str, grant_id: str) -> dict:
            payload = super().fetch_authorized_asset(asset_id, grant_id)
            payload["content_sha256"] = "0" * 64
            return payload

    repo = Repository(tmp_path / "research.sqlite3")
    topic = repo.create_topic("授权导入完整性测试", None, ["academic"])
    with pytest.raises(ValueError, match="integrity"):
        PersonalNotesImportService(repo, TamperedClient()).import_asset(topic["id"], "personal_notes:note-1:v2", "grant-123")


def test_identical_content_from_distinct_assets_keeps_separate_provenance(tmp_path):
    class AlternateAssetClient(FakePersonalNotesClient):
        def fetch_authorized_asset(self, asset_id: str, grant_id: str) -> dict:
            payload = super().fetch_authorized_asset("personal_notes:note-1:v2", grant_id)
            payload["asset"] = {**payload["asset"], "asset_id": asset_id, "source_note_id": "note-2", "version": 1}
            return payload

    repo = Repository(tmp_path / "research.sqlite3")
    topic = repo.create_topic("授权来源隔离测试", None, ["academic"])
    service = PersonalNotesImportService(repo, AlternateAssetClient())
    first = service.import_asset(topic["id"], "personal_notes:note-1:v2", "grant-123")
    second = service.import_asset(topic["id"], "personal_notes:note-2:v1", "grant-123")
    assert first["document_id"] != second["document_id"]
    assert len(repo.documents_for_topic(topic["id"])) == 2