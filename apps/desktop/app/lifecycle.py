from __future__ import annotations

import subprocess
import threading
import time
from collections import defaultdict
from pathlib import Path

import httpx

from .core import SharedIntegrationCore


class ModuleLifecycleError(RuntimeError):
    def __init__(self, module_id: str, message: str, log_path: Path | None = None):
        super().__init__(message)
        self.module_id = module_id
        self.log_path = log_path


class ModuleLifecycle:
    def __init__(self, core: SharedIntegrationCore):
        self.core = core
        self._processes: dict[str, subprocess.Popen] = {}
        self._locks: defaultdict[str, threading.RLock] = defaultdict(threading.RLock)

    def diagnostics(self, module_id: str) -> dict:
        lifecycle = self.core.lifecycle(module_id) or {}
        return {
            "module_id": module_id,
            "status": lifecycle.get("last_status"),
            "reason": lifecycle.get("last_error"),
            "startup_log": lifecycle.get("last_log_path"),
        }

    def health(self, module: dict) -> dict:
        lifecycle = self.core.lifecycle(module["module_id"]) or {}
        try:
            response = httpx.get(module["base_url"] + module["health_path"], timeout=3, trust_env=False)
            if response.status_code == 200:
                try:
                    detail = response.json()
                except ValueError:
                    detail = {"http_status": response.status_code, "content_type": response.headers.get("content-type", "")}
                return {"module_id": module["module_id"], "state": "available", "detail": detail, "managed_pid": lifecycle.get("pid"), "diagnostics": self.diagnostics(module["module_id"])}
            return {"module_id": module["module_id"], "state": "failed", "detail": {"http_status": response.status_code}, "managed_pid": lifecycle.get("pid"), "diagnostics": self.diagnostics(module["module_id"])}
        except httpx.HTTPError as error:
            if module["module_id"] == "memos":
                return {"module_id": "memos", "state": "stopped", "detail": {"reason": str(error)}, "managed_pid": None, "diagnostics": self.diagnostics(module["module_id"])}
            if lifecycle.get("last_status") == "starting":
                return {"module_id": module["module_id"], "state": "starting", "detail": {"reason": str(error)}, "managed_pid": lifecycle.get("pid"), "diagnostics": self.diagnostics(module["module_id"])}
            if module.get("project_path"):
                return {"module_id": module["module_id"], "state": "stopped", "detail": {"reason": str(error)}, "managed_pid": lifecycle.get("pid"), "diagnostics": self.diagnostics(module["module_id"])}
            return {"module_id": module["module_id"], "state": "unavailable", "detail": {"reason": str(error)}, "managed_pid": lifecycle.get("pid"), "diagnostics": self.diagnostics(module["module_id"])}

    def all_health(self) -> list[dict]:
        return [self.health(module) for module in self.core.modules()]

    @staticmethod
    def _port_from_url(url: str) -> int:
        return int(url.rsplit(":", 1)[1])

    def _listener_pid(self, module: dict) -> int | None:
        port = self._port_from_url(module["base_url"])
        command = f"(Get-NetTCPConnection -State Listen -LocalPort {port} -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty OwningProcess)"
        output = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True).strip()
        return int(output) if output.isdigit() else None

    @staticmethod
    def _command_line(pid: int) -> str:
        command = f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"
        return subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True).strip()

    def _owned_persisted_pid(self, module: dict) -> int | None:
        lifecycle = self.core.lifecycle(module["module_id"]) or {}
        pid = lifecycle.get("pid")
        if not pid or not module.get("entry_path"):
            return None
        try:
            command_line = self._command_line(int(pid))
        except subprocess.CalledProcessError:
            return None
        return int(pid) if str(module["entry_path"]).lower() in command_line.lower() else None

    def start(self, module_id: str) -> dict:
        with self._locks[module_id]:
            module = self.core.module(module_id)
            if not module:
                raise KeyError("module not found")
            if not module.get("enabled", True):
                raise ModuleLifecycleError(module_id, "模块当前已禁用，PAW Desktop 不会启动它")
            current = self.health(module)
            if current["state"] == "available":
                return current
            if not module["managed"] or not module.get("python_path") or not module.get("entry_path"):
                raise ModuleLifecycleError(module_id, "该模块不能由 PAW Desktop 启动")
            python = Path(module["python_path"])
            entry = Path(module["entry_path"])
            log_path = Path(self.core.db_path).parent / "logs" / f"module-{module_id}-startup.log"
            if not python.is_file() or not entry.is_file():
                self.core.set_lifecycle(module_id, pid=None, status="failed", error="configured module runtime is unavailable", log_path=str(log_path), stopped=True)
                raise ModuleLifecycleError(module_id, "模块运行环境不可用", log_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            try:
                with log_path.open("a", encoding="utf-8") as startup_log:
                    startup_log.write(f"\n=== Starting {module_id} ===\n")
                    startup_log.flush()
                    process = subprocess.Popen(
                        [str(python), str(entry)],
                        cwd=module["project_path"],
                        stdout=startup_log,
                        stderr=startup_log,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
            except OSError as error:
                self.core.set_lifecycle(module_id, pid=None, status="failed", error=str(error), log_path=str(log_path), stopped=True)
                raise ModuleLifecycleError(module_id, "无法创建模块进程", log_path) from error
            self._processes[module_id] = process
            self.core.set_lifecycle(module_id, pid=process.pid, status="starting", log_path=str(log_path))
            for _ in range(20):
                time.sleep(0.25)
                result = self.health(module)
                if result["state"] == "available":
                    actual_pid = self._listener_pid(module) or process.pid
                    if actual_pid != process.pid:
                        process.terminate()
                        self._processes.pop(module_id, None)
                        self.core.set_lifecycle(module_id, pid=None, status="failed", error="configured module port is owned by another process", log_path=str(log_path), stopped=True)
                        raise ModuleLifecycleError(module_id, "模块端口已被其他进程占用", log_path)
                    self.core.set_lifecycle(module_id, pid=actual_pid, status="available", log_path=str(log_path))
                    self.core.audit("desktop.module.started", module_id, {"pid": actual_pid, "startup_log": str(log_path)})
                    return result
                if process.poll() is not None:
                    break
            if process.poll() is None:
                process.terminate()
            self._processes.pop(module_id, None)
            self.core.set_lifecycle(module_id, pid=None, status="failed", error="health check did not become available", log_path=str(log_path), stopped=True)
            raise ModuleLifecycleError(module_id, "模块启动后未能通过健康检查", log_path)

    def stop(self, module_id: str) -> dict:
        with self._locks[module_id]:
            module = self.core.module(module_id)
            if not module:
                raise ModuleLifecycleError(module_id, "模块不存在")
            process = self._processes.get(module_id)
            if process:
                if self._owned_persisted_pid(module) != process.pid:
                    self._processes.pop(module_id, None)
                    raise ModuleLifecycleError(module_id, "PAW Desktop 无法验证此进程的所有权")
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
            else:
                pid = self._owned_persisted_pid(module)
                if not pid:
                    raise ModuleLifecycleError(module_id, "PAW Desktop 不拥有此模块进程")
                subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"], check=True, capture_output=True, text=True)
            self._processes.pop(module_id, None)
            self.core.set_lifecycle(module_id, pid=None, status="stopped", stopped=True)
            self.core.audit("desktop.module.stopped", module_id, {})
            return {"module_id": module_id, "state": "stopped"}

    def shutdown_owned(self) -> None:
        for module_id in list(self._processes):
            try:
                self.stop(module_id)
            except RuntimeError:
                pass
