from fastapi.testclient import TestClient
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from app.contracts import NoteRecord
from app.main import app
from app.services.archive import ArchiveService
from app.services.assets import AssetService
from app.services.authorization import AuthorizationLedger


def test_health_and_archive_endpoint(monkeypatch, tmp_path):
    import app.main as main
    main.archive = __import__("app.services.archive", fromlist=["ArchiveService"]).ArchiveService(tmp_path)
    main.assets = AssetService(tmp_path)
    main.authorization = AuthorizationLedger(tmp_path)
    monkeypatch.setattr(main.adapter, "health_check", lambda: {"reachable": True, "compatible": True, "version": "26.11.3"})
    monkeypatch.setattr(main.adapter, "list_notes", lambda **kwargs: [NoteRecord(source_note_id="x", content="中文 Markdown **记录**")])
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "ok"
    result = client.post("/api/v1/archive/sync")
    assert result.status_code == 200
    assert len(result.json()["created_or_updated"]) == 2
    assert len(client.get("/api/v1/knowledge-assets").json()) == 1


def test_authorized_asset_api_rejects_wrong_consumer_and_allows_research(monkeypatch, tmp_path):
    import app.main as main
    archive = ArchiveService(tmp_path)
    archive.archive([NoteRecord(source_note_id="permitted", content="# 授权测试\n原始内容")])
    main.archive = archive
    main.assets = AssetService(tmp_path)
    main.authorization = AuthorizationLedger(tmp_path)
    monkeypatch.setattr(main, "settings", replace(main.settings, owner_token="owner-test-token", grant_default_ttl_seconds=900, grant_max_ttl_seconds=3600))
    client = TestClient(app)
    asset_id = client.get("/api/v1/knowledge-assets").json()[0]["asset_id"]
    assert client.post("/api/v1/integration/grants", json={"asset_id": asset_id, "grantee_module": "research", "scope": "content"}).status_code == 403
    grant_response = client.post("/api/v1/integration/grants", headers={"X-PAW-Owner-Token": "owner-test-token"}, json={"asset_id": asset_id, "grantee_module": "research", "scope": "content"})
    assert grant_response.status_code == 200
    grant = grant_response.json()
    expires_at = datetime.fromisoformat(grant["expires_at"])
    assert timedelta(seconds=850) < expires_at - datetime.now(timezone.utc) <= timedelta(seconds=900)
    assert client.get(f"/api/v1/integration/assets/{asset_id}", params={"grant_id": grant["grant_id"], "consumer_module": "research", "scope": "content"}).status_code == 401
    denied = client.get(f"/api/v1/integration/assets/{asset_id}", params={"consumer_module": "blog", "scope": "content"}, headers={"Authorization": f"Bearer {grant['grant_id']}"})
    assert denied.status_code == 403
    allowed = client.get(f"/api/v1/integration/assets/{asset_id}", params={"consumer_module": "research", "scope": "content"}, headers={"Authorization": f"Bearer {grant['grant_id']}"})
    assert allowed.status_code == 200
    assert allowed.json()["content"] == "# 授权测试\n原始内容"
    assert allowed.json()["content_sha256"] == allowed.json()["asset"]["content_hash"]
    too_long = client.post(
        "/api/v1/integration/grants",
        headers={"X-PAW-Owner-Token": "owner-test-token"},
        json={"asset_id": asset_id, "grantee_module": "research", "scope": "content", "expires_at": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()},
    )
    assert too_long.status_code == 422


def test_authorized_asset_api_allows_explicit_knowledge_consumer(monkeypatch, tmp_path):
    import app.main as main
    archive = ArchiveService(tmp_path)
    archive.archive([NoteRecord(source_note_id="knowledge-permitted", content="知识库授权正文")])
    main.archive = archive
    main.assets = AssetService(tmp_path)
    main.authorization = AuthorizationLedger(tmp_path)
    monkeypatch.setattr(main, "settings", replace(main.settings, owner_token="owner-test-token"))
    client = TestClient(app)
    asset_id = client.get("/api/v1/knowledge-assets").json()[0]["asset_id"]
    grant = client.post(
        "/api/v1/integration/grants",
        headers={"X-PAW-Owner-Token": "owner-test-token"},
        json={"asset_id": asset_id, "grantee_module": "knowledge", "scope": "content"},
    ).json()

    response = client.get(
        f"/api/v1/integration/assets/{asset_id}",
        params={"consumer_module": "knowledge", "scope": "content"},
        headers={"Authorization": f"Bearer {grant['grant_id']}"},
    )

    assert response.status_code == 200
    assert response.json()["content"] == "知识库授权正文"
    handle = response.json()["authorization"]["revocation_handle"]
    assert handle != grant["grant_id"]
    assert client.get(
        "/api/v1/integration/revocation-status",
        params={"consumer_module": "knowledge"},
        headers={"X-Personal-Notes-Revocation-Handle": handle},
    ).json() == {"status": "active"}

    revoked = client.post(
        f"/api/v1/integration/grants/{grant['grant_id']}/revoke",
        headers={"X-PAW-Owner-Token": "owner-test-token"},
    )
    assert revoked.status_code == 200
    denied_after_revoke = client.get(
        f"/api/v1/integration/assets/{asset_id}",
        params={"consumer_module": "knowledge", "scope": "content"},
        headers={"Authorization": f"Bearer {grant['grant_id']}"},
    )
    assert denied_after_revoke.status_code == 403
    assert client.get(
        "/api/v1/integration/revocation-status",
        params={"consumer_module": "knowledge"},
        headers={"X-Personal-Notes-Revocation-Handle": handle},
    ).json() == {"status": "revoked"}
    assert client.get(
        "/api/v1/integration/revocation-status",
        params={"consumer_module": "knowledge"},
        headers={"X-Personal-Notes-Revocation-Handle": "not-a-real-handle"},
    ).json() == {"status": "unknown"}