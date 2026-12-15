import threading

import pytest

from app.lifecycle import ModuleLifecycle, ModuleLifecycleError


class CoreStub:
    db_path = r"C:\temp\paw.sqlite3"

    @staticmethod
    def lifecycle(_module_id):
        return None


def test_health_bypasses_environment_proxy(monkeypatch):
    options = {}

    class Response:
        status_code = 200

        @staticmethod
        def json():
            return {"status": "ok"}

    def fake_get(*_args, **kwargs):
        options.update(kwargs)
        return Response()

    monkeypatch.setattr("app.lifecycle.httpx.get", fake_get)
    lifecycle = ModuleLifecycle(CoreStub())
    module = {"module_id": "research", "base_url": "http://127.0.0.1:7861", "health_path": "/health", "project_path": "E:\\Productivity\\AI_Research_Studio"}

    assert lifecycle.health(module)["state"] == "available"
    assert options["trust_env"] is False


def test_start_hides_windows_console(monkeypatch, tmp_path):
    class StartCore(CoreStub):
        db_path = tmp_path / "paw.sqlite3"

        @staticmethod
        def module(_module_id):
            return {
                "module_id": "blog",
                "base_url": "http://127.0.0.1:7862",
                "health_path": "/health",
                "managed": 1,
                "python_path": __file__,
                "entry_path": __file__,
                "project_path": str(tmp_path),
            }

        @staticmethod
        def set_lifecycle(*_args, **_kwargs):
            return None

        @staticmethod
        def audit(*_args):
            return None

    kwargs = {}

    class Process:
        pid = 1234

        @staticmethod
        def poll():
            return None

    monkeypatch.setattr("app.lifecycle.Path.is_file", lambda _path: True)
    monkeypatch.setattr("app.lifecycle.subprocess.Popen", lambda *_args, **options: kwargs.update(options) or Process())
    lifecycle = ModuleLifecycle(StartCore())
    health_states = iter(["stopped", "available"])
    monkeypatch.setattr(lifecycle, "health", lambda _module: {"module_id": "blog", "state": next(health_states)})
    monkeypatch.setattr(lifecycle, "_listener_pid", lambda _module: 1234)
    lifecycle.start("blog")

    assert kwargs["creationflags"] >= 0


def test_start_rejects_disabled_module():
    class DisabledCore(CoreStub):
        @staticmethod
        def module(_module_id):
            return {"module_id": "knowledge", "enabled": False}

    with pytest.raises(ModuleLifecycleError, match="已禁用"):
        ModuleLifecycle(DisabledCore()).start("knowledge")


def test_disabled_knowledge_is_rejected_before_process_or_port_checks(monkeypatch):
    class DisabledCore(CoreStub):
        @staticmethod
        def module(_module_id):
            return {
                "module_id": "knowledge", "enabled": False, "managed": False,
                "base_url": "http://127.0.0.1:7864", "health_path": "/health",
            }

    lifecycle = ModuleLifecycle(DisabledCore())
    monkeypatch.setattr("app.lifecycle.subprocess.Popen", lambda *_args, **_kwargs: pytest.fail("disabled Knowledge must not spawn a process"))
    monkeypatch.setattr(lifecycle, "health", lambda _module: pytest.fail("disabled Knowledge must not perform a health or port probe before rejection"))

    with pytest.raises(ModuleLifecycleError, match="已禁用"):
        lifecycle.start("knowledge")


def test_concurrent_start_spawns_one_process(monkeypatch, tmp_path):
    class StartCore(CoreStub):
        db_path = tmp_path / "paw.sqlite3"

        @staticmethod
        def module(_module_id):
            return {
                "module_id": "blog", "base_url": "http://127.0.0.1:7862", "health_path": "/health",
                "managed": True, "enabled": True, "python_path": __file__, "entry_path": __file__, "project_path": str(tmp_path),
            }

        @staticmethod
        def set_lifecycle(*_args, **_kwargs):
            return None

        @staticmethod
        def audit(*_args, **_kwargs):
            return None

    calls = []

    class Process:
        pid = 1234

        @staticmethod
        def poll():
            return None

    monkeypatch.setattr("app.lifecycle.Path.is_file", lambda _path: True)
    monkeypatch.setattr("app.lifecycle.subprocess.Popen", lambda *_args, **_kwargs: calls.append(True) or Process())
    lifecycle = ModuleLifecycle(StartCore())
    health_calls = 0

    def health(_module):
        nonlocal health_calls
        health_calls += 1
        return {"module_id": "blog", "state": "available" if health_calls > 1 else "stopped"}

    monkeypatch.setattr(lifecycle, "health", health)
    monkeypatch.setattr(lifecycle, "_listener_pid", lambda _module: 1234)
    threads = [threading.Thread(target=lambda: lifecycle.start("blog")) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(calls) == 1


def test_start_does_not_claim_port_owned_by_another_process(monkeypatch, tmp_path):
    class StartCore(CoreStub):
        db_path = tmp_path / "paw.sqlite3"
        recorded = []

        @staticmethod
        def module(_module_id):
            return {
                "module_id": "blog", "base_url": "http://127.0.0.1:7862", "health_path": "/health",
                "managed": True, "enabled": True, "python_path": __file__, "entry_path": __file__, "project_path": str(tmp_path),
            }

        @classmethod
        def set_lifecycle(cls, *_args, **kwargs):
            cls.recorded.append(kwargs)

        @staticmethod
        def audit(*_args, **_kwargs):
            return None

    class Process:
        pid = 1234
        terminated = False

        @staticmethod
        def poll():
            return None

        @classmethod
        def terminate(cls):
            cls.terminated = True

    monkeypatch.setattr("app.lifecycle.Path.is_file", lambda _path: True)
    monkeypatch.setattr("app.lifecycle.subprocess.Popen", lambda *_args, **_kwargs: Process())
    monkeypatch.setattr("app.lifecycle.time.sleep", lambda _seconds: None)
    lifecycle = ModuleLifecycle(StartCore())
    states = iter([{"state": "stopped"}, {"state": "available"}])
    monkeypatch.setattr(lifecycle, "health", lambda _module: {"module_id": "blog", **next(states)})
    monkeypatch.setattr(lifecycle, "_listener_pid", lambda _module: 9999)

    with pytest.raises(ModuleLifecycleError, match="端口已被其他进程占用"):
        lifecycle.start("blog")

    assert Process.terminated is True
    assert StartCore.recorded[-1]["error"] == "configured module port is owned by another process"