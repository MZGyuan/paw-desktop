from pathlib import Path

from app.core import SharedIntegrationCore


def test_register_assets_feedback_audit_and_backup(tmp_path: Path):
    core = SharedIntegrationCore(tmp_path / "paw.sqlite3")
    core.seed_modules([{"module_id": "personal_notes", "name": "Notes", "base_url": "http://127.0.0.1:7863", "health_path": "/health", "launch_path": "/", "project_path": None, "python_path": None, "entry_path": None, "managed": 0, "enabled": 1, "authorization_domain": "personal_notes", "capabilities": ["grants"]}])
    asset = core.register_asset(source_module="personal_notes", source_asset_id="personal_notes:n1:v1", content_hash="abc", privacy_level="private", provenance={"version": 1})
    assert asset["source_asset_id"] == "personal_notes:n1:v1"
    core.register_asset(source_module="personal_notes", source_asset_id="personal_notes:n1:v1", content_hash="abc", privacy_level="private", provenance={"version": 1, "updated": True})
    assert len(core.assets()) == 1
    feedback = core.submit_feedback("bug", "按钮不可用", {"module_states": []})
    assert feedback["status"] == "new"
    backup = core.backup(tmp_path / "backup.sqlite3")
    assert backup.is_file()
    assert any(item["event_type"] == "desktop.feedback.submitted" for item in core.audits())
