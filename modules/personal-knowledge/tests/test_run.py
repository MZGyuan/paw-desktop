import importlib.util
from pathlib import Path


RUN_PATH = Path(__file__).resolve().parents[1] / "run.py"


def load_run_module():
    spec = importlib.util.spec_from_file_location("pks_run", RUN_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_run_uses_dedicated_default_port(monkeypatch):
    module = load_run_module()
    options = {}
    monkeypatch.delenv("PKS_HOST", raising=False)
    monkeypatch.delenv("PKS_PORT", raising=False)
    monkeypatch.setattr(module.uvicorn, "run", lambda *_args, **kwargs: options.update(kwargs))

    module.run()

    assert options == {"host": "127.0.0.1", "port": 7864, "reload": False}


def test_run_allows_local_development_port_override(monkeypatch):
    module = load_run_module()
    options = {}
    monkeypatch.setenv("PKS_HOST", "localhost")
    monkeypatch.setenv("PKS_PORT", "17864")
    monkeypatch.setattr(module.uvicorn, "run", lambda *_args, **kwargs: options.update(kwargs))

    module.run()

    assert options == {"host": "localhost", "port": 17864, "reload": False}