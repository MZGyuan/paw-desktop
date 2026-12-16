from pathlib import Path

import httpx
import pytest

from app.core import SharedIntegrationCore
from app import main


def knowledge_module(*, enabled: int, managed: int) -> dict:
    return {
        "module_id": "knowledge", "name": "个人知识库", "base_url": "http://127.0.0.1:7864",
        "health_path": "/health", "launch_path": "/", "project_path": r"E:\Productivity\Personal_Knowledge_Studio",
        "python_path": r"E:\Productivity\Personal_Knowledge_Studio\.venv\Scripts\python.exe",
        "entry_path": r"E:\Productivity\Personal_Knowledge_Studio\run.py", "managed": managed,
        "enabled": enabled, "authorization_domain": None, "capabilities": ["local_hybrid_retrieval", "rag_fallback"],
    }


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


def test_seed_modules_reapplies_disabled_unmanaged_knowledge_configuration(tmp_path: Path):
    core = SharedIntegrationCore(tmp_path / "paw.sqlite3")
    core.seed_modules([knowledge_module(enabled=1, managed=1)])
    core.seed_modules([knowledge_module(enabled=0, managed=0)])

    knowledge = core.module("knowledge")

    assert knowledge is not None
    assert knowledge["enabled"] is False
    assert knowledge["managed"] is False
    assert knowledge["base_url"] == "http://127.0.0.1:7864"


def test_monorepo_module_runtime_paths_are_relative_to_repository_root():
    project_path, python_path, entry_path = main.module_runtime("modules/research")

    root = Path(main.MONOREPO_ROOT)
    assert Path(project_path) == root / "modules" / "research"
    assert Path(python_path) == root / "modules" / "research" / ".venv" / "Scripts" / "python.exe"
    assert Path(entry_path) == root / "modules" / "research" / "run.py"


def test_run_disables_uvicorn_console_logging(monkeypatch):
    options = {}

    def fake_run(*_args, **kwargs):
        options.update(kwargs)

    monkeypatch.setattr(main.uvicorn, "run", fake_run)
    main.run()

    assert options["log_config"] is None
    assert options["access_log"] is False


def test_request_json_bypasses_environment_proxy(monkeypatch):
    options = {}

    class Response:
        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return {"status": "ok"}

    def fake_request(*_args, **kwargs):
        options.update(kwargs)
        return Response()

    monkeypatch.setattr(main.httpx, "request", fake_request)

    assert main.request_json("GET", "http://127.0.0.1:7861/health") == {"status": "ok"}
    assert options["trust_env"] is False


def test_ensure_module_available_starts_stopped_research(monkeypatch):
    module = {"module_id": "research"}
    starts = []

    monkeypatch.setattr(main.core, "module", lambda module_id: module if module_id == "research" else None)
    monkeypatch.setattr(main.lifecycle, "health", lambda _module: {"state": "stopped"})
    monkeypatch.setattr(main.lifecycle, "start", lambda module_id: starts.append(module_id))

    main.ensure_module_available("research")

    assert starts == ["research"]


def test_start_module_api_rejects_disabled_knowledge_without_spawning(monkeypatch):
    from fastapi import HTTPException
    from app.lifecycle import ModuleLifecycleError

    starts = []

    def reject_start(module_id):
        starts.append(module_id)
        raise ModuleLifecycleError(module_id, "模块当前已禁用，PAW Desktop 不会启动它")

    monkeypatch.setattr(main.lifecycle, "start", reject_start)

    with pytest.raises(HTTPException) as error:
        main.start_module("knowledge")

    assert error.value.status_code == 409
    assert error.value.detail["module_id"] == "knowledge"
    assert starts == ["knowledge"]


def test_dashboard_html_defers_research_requests_until_research_page():
    refresh_start = main.HTML.index("async function refresh()")
    research_start = main.HTML.index("async function refreshResearch()")
    refresh_body = main.HTML[refresh_start:research_start]

    assert "/api/v1/research/topics" not in refresh_body
    assert "/api/v1/research/documents" not in refresh_body
    assert "if(id==='专题研究')await refreshResearch()" in main.HTML
