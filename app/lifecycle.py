from __future__ import annotations

import subprocess
import time
from pathlib import Path

import httpx

from .core import SharedIntegrationCore


class ModuleLifecycle:
    def __init__(self, core: SharedIntegrationCore):
        self.core = core
        self._processes: dict[str, subprocess.Popen] = {}

    def health(self, module: dict) -> dict:
        lifecycle = self.core.lifecycle(module["module_id"]) or {}
        try:
            response = httpx.get(module["base_url"] + module["health_path"], timeout=3)
            if response.status_code == 200:
                try:
                    detail = response.json()
                except ValueError:
                    detail = {"http_status": response.status_code, "content_type": response.headers.get("content-type", "")}
                return {"module_id": module["module_id"], "state": "available", "detail": detail, "managed_pid": lifecycle.get("pid")}
            return {"module_id": module["module_id"], "state": "failed", "detail": {"http_status": response.status_code}, "managed_pid": lifecycle.get("pid")}
        except httpx.HTTPError as error:
            if module["module_id"] == "memos":
                return {"module_id": "memos", "state": "stopped", "detail": {"reason": str(error)}, "managed_pid": None}
            if module.get("project_path"):
                return {"module_id": module["module_id"], "state": "stopped", "detail": {"reason": str(error)}, "managed_pid": lifecycle.get("pid")}
            return {"module_id": module["module_id"], "state": "unavailable", "detail": {"reason": str(error)}, "managed_pid": lifecycle.get("pid")}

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
        module = self.core.module(module_id)
        if not module:
            raise KeyError("module not found")
        current = self.health(module)
        if current["state"] == "available":
            return current
        if not module["managed"] or not module.get("python_path") or not module.get("entry_path"):
            raise RuntimeError("module cannot be started by PAW Desktop")
        python = Path(module["python_path"])
        entry = Path(module["entry_path"])
        if not python.is_file() or not entry.is_file():
            raise RuntimeError("configured module runtime is unavailable")
        process = subprocess.Popen([str(python), str(entry)], cwd=module["project_path"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._processes[module_id] = process
        self.core.set_lifecycle(module_id, pid=process.pid, status="starting")
        for _ in range(20):
            time.sleep(0.25)
            result = self.health(module)
            if result["state"] == "available":
                actual_pid = self._listener_pid(module) or process.pid
                self.core.set_lifecycle(module_id, pid=actual_pid, status="available")
                self.core.audit("desktop.module.started", module_id, {"pid": actual_pid})
                return result
            if process.poll() is not None:
                break
        self.core.set_lifecycle(module_id, pid=None, status="failed", error="health check did not become available", stopped=True)
        raise RuntimeError("module failed to start or did not become healthy")

    def stop(self, module_id: str) -> dict:
        process = self._processes.get(module_id)
        if process:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
        else:
            module = self.core.module(module_id)
            if not module:
                raise RuntimeError("module not found")
            pid = self._owned_persisted_pid(module)
            if not pid:
                raise RuntimeError("PAW Desktop does not own this module process")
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
