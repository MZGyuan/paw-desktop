from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
import webbrowser
from pathlib import Path

import httpx

from .config import settings
from .main import run


STARTUP_TIMEOUT_SECONDS = 15.0
POLL_INTERVAL_SECONDS = 0.2
MUTEX_NAME = "Local\\PAW_V0_1_ALPHA_DESKTOP_HUB"


class HubStartupError(RuntimeError):
    """Raised when the local PAW Hub does not become ready."""


def _log_path() -> Path:
    return settings.data_dir / "logs" / "desktop-startup.log"


def configure_logging() -> logging.Logger:
    """Persist diagnostics for pythonw launches, where stderr is hidden."""
    logger = logging.getLogger("paw.desktop")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    log_path = _log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    resolved_path = str(log_path.resolve())
    if not any(isinstance(handler, logging.FileHandler) and handler.baseFilename == resolved_path for handler in logger.handlers):
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    return logger


def wait_for_hub(url: str, hub_thread: threading.Thread, startup_error: list[BaseException], logger: logging.Logger, timeout: float = STARTUP_TIMEOUT_SECONDS) -> None:
    """Wait for Hub health before opening the desktop window."""
    deadline = time.monotonic() + timeout
    health_url = f"{url.rstrip('/')}/health"
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        if startup_error:
            raise HubStartupError("PAW Hub 启动时发生异常。") from startup_error[0]
        try:
            response = httpx.get(health_url, timeout=1.0, trust_env=False)
            if response.status_code == 200 and response.json().get("status") == "ok":
                logger.info("Hub ready at %s", url)
                return
            last_error = RuntimeError(f"health endpoint returned HTTP {response.status_code}")
        except (httpx.HTTPError, ValueError) as error:
            last_error = error
        if not hub_thread.is_alive():
            raise HubStartupError("PAW Hub 在就绪前已退出。") from last_error
        time.sleep(POLL_INTERVAL_SECONDS)
    raise HubStartupError(f"PAW Hub 未能在 {timeout:.0f} 秒内就绪：{last_error}") from last_error


def show_startup_error(message: str, log_path: Path) -> None:
    """Show a visible error for pythonw launches and retain the detailed log."""
    detail = f"{message}\n\n请查看启动日志：\n{log_path}"
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, detail, "PAW V0.1 Alpha 启动失败", 0x10)
    except Exception:
        pass


def hub_is_ready(url: str) -> bool:
    try:
        response = httpx.get(f"{url.rstrip('/')}/health", timeout=1.0, trust_env=False)
        return response.status_code == 200 and response.json().get("module_id") == "paw_desktop"
    except (httpx.HTTPError, ValueError):
        return False


def acquire_instance_mutex() -> tuple[object | None, bool]:
    """Return a Windows named mutex handle and whether another launcher owns it."""
    if os.name != "nt":
        return None, False
    import ctypes

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    return handle, ctypes.get_last_error() == 183


def release_instance_mutex(handle: object | None) -> None:
    if handle and os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.CloseHandle(handle)


def open_desktop_window(url: str) -> bool:
    try:
        import webview  # Optional shell. Browser fallback remains supported.
    except ImportError:
        edge = next((candidate for candidate in [
            os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        ] if os.path.isfile(candidate)), None)
        if edge:
            subprocess.Popen([edge, f"--app={url}", "--new-window"])
        else:
            webbrowser.open(url)
        return False
    webview.create_window("PAW V0.1 Alpha", url, width=1360, height=860, min_size=(980, 650))
    webview.start()
    return True


def main() -> None:
    logger = configure_logging()
    url = f"http://{settings.host}:{settings.port}/"
    mutex_handle, already_running = acquire_instance_mutex()
    if hub_is_ready(url):
        logger.info("An existing PAW Hub is already ready at %s", url)
        open_desktop_window(url)
        release_instance_mutex(mutex_handle)
        return
    if already_running:
        logger.info("Another PAW launcher owns the startup mutex; waiting for its Hub.")
        try:
            wait_for_hub(url, threading.current_thread(), [], logger)
            open_desktop_window(url)
        except HubStartupError as error:
            logger.exception("Existing PAW launcher did not become ready: %s", error)
            show_startup_error("另一个 PAW 启动进程未能完成启动。", _log_path())
        finally:
            release_instance_mutex(mutex_handle)
        return
    startup_error: list[BaseException] = []

    def run_hub() -> None:
        try:
            run()
        except BaseException as error:
            startup_error.append(error)
            logger.exception("PAW Hub terminated with an exception before shutdown.")

    logger.info("Starting PAW Desktop Hub at %s", url)
    hub_thread = threading.Thread(target=run_hub, name="paw-hub", daemon=True)
    hub_thread.start()
    try:
        try:
            wait_for_hub(url, hub_thread, startup_error, logger)
            embedded_window = open_desktop_window(url)
        except HubStartupError as error:
            logger.exception("PAW Desktop startup failed: %s", error)
            show_startup_error("本地 PAW Hub 未能启动，因此没有打开应用窗口。", _log_path())
            return
        except Exception:
            logger.exception("PAW Desktop window could not be opened.")
            show_startup_error("PAW Hub 已启动，但应用窗口无法打开。", _log_path())
            return

        if not embedded_window:
            hub_thread.join()
    finally:
        release_instance_mutex(mutex_handle)


if __name__ == "__main__":
    main()
