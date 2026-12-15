import logging
import threading

import httpx
import pytest

from app.desktop import HubStartupError, hub_is_ready, wait_for_hub


class ReadyResponse:
    status_code = 200

    @staticmethod
    def json():
        return {"status": "ok"}


class StoppedThread:
    @staticmethod
    def is_alive():
        return False


def test_wait_for_hub_returns_after_health_check(monkeypatch):
    request_options = {}

    def ready(*_args, **kwargs):
        request_options.update(kwargs)
        return ReadyResponse()

    monkeypatch.setattr("app.desktop.httpx.get", ready)

    wait_for_hub(
        "http://127.0.0.1:7870/",
        threading.current_thread(),
        [],
        logging.getLogger("test.desktop.ready"),
        timeout=0.1,
    )
    assert request_options["trust_env"] is False


def test_wait_for_hub_reports_early_hub_exit(monkeypatch):
    def unavailable(*_args, **_kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr("app.desktop.httpx.get", unavailable)

    with pytest.raises(HubStartupError, match="已退出"):
        wait_for_hub(
            "http://127.0.0.1:7870/",
            StoppedThread(),
            [],
            logging.getLogger("test.desktop.stopped"),
            timeout=0.1,
        )


def test_hub_is_ready_requires_paw_identity(monkeypatch):
    monkeypatch.setattr("app.desktop.httpx.get", lambda *_args, **_kwargs: ReadyResponse())
    assert hub_is_ready("http://127.0.0.1:7870") is False

    class PawResponse(ReadyResponse):
        @staticmethod
        def json():
            return {"status": "ok", "module_id": "paw_desktop"}

    monkeypatch.setattr("app.desktop.httpx.get", lambda *_args, **_kwargs: PawResponse())
    assert hub_is_ready("http://127.0.0.1:7870") is True