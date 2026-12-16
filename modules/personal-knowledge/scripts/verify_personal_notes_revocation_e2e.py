from __future__ import annotations

import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[1]
NOTES_ROOT = ROOT.parent / "personal-notes"
PNS_PYTHON = NOTES_ROOT / ".venv" / "Scripts" / "python.exe"
PKS_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
PNS_URL = "http://127.0.0.1:17863"
PKS_URL = "http://127.0.0.1:17864"


def request(url: str, method: str = "GET", payload: dict | None = None, headers: dict[str, str] | None = None, expected: tuple[int, ...] = (200,)) -> tuple[int, object | None]:
    response = httpx.request(method, url, json=payload, headers=headers, timeout=5, trust_env=False)
    status, raw = response.status_code, response.content
    if status not in expected:
        raise AssertionError(f"{method} {url}: expected {expected}, got {status}: {raw!r}")
    return status, json.loads(raw.decode("utf-8")) if raw else None


def wait_health(url: str, module_id: str, process: subprocess.Popen, stderr_path: Path, require_ok: bool = True) -> None:
    deadline = time.monotonic() + 20
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            _, payload = request(url)
            if isinstance(payload, dict) and payload.get("module_id") == module_id and (not require_ok or payload.get("status") == "ok"):
                return
        except Exception as exc:
            last_error = exc
        time.sleep(0.2)
    if process.poll() is not None:
        detail = stderr_path.read_text(encoding="utf-8", errors="replace")[-4000:] if stderr_path.exists() else "no stderr captured"
        raise RuntimeError(f"Service exited before health check ({url}), exit={process.returncode}: {detail}")
    detail = stderr_path.read_text(encoding="utf-8", errors="replace")[-4000:] if stderr_path.exists() else "no stderr captured"
    raise RuntimeError(f"Timed out waiting for {url}; last HTTP error={last_error!r}: {detail}")


def wait_endpoint(url: str, process: subprocess.Popen, stderr_path: Path) -> None:
    deadline = time.monotonic() + 20
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            request(url)
            return
        except Exception as exc:
            last_error = exc
        time.sleep(0.2)
    detail = stderr_path.read_text(encoding="utf-8", errors="replace")[-4000:] if stderr_path.exists() else "no stderr captured"
    raise RuntimeError(f"Timed out waiting for {url}; last HTTP error={last_error!r}: {detail}")


def stop_process_tree(process: subprocess.Popen | None) -> None:
    if not process or process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    else:
        process.kill()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def wait_ports_released(ports: tuple[int, ...]) -> None:
    """Ensure killed Uvicorn process trees no longer own the E2E ports."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if all(not _port_is_listening(port) for port in ports):
            return
        time.sleep(0.2)
    listening = [port for port in ports if _port_is_listening(port)]
    raise RuntimeError(f"E2E service ports still listening after shutdown: {listening}")


def _port_is_listening(port: int) -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.2)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def remove_tree(root: Path) -> None:
    def clear_readonly(func, path, _exc_info):
        os.chmod(path, stat.S_IWRITE)
        func(path)

    last_error: OSError | None = None
    for _ in range(50):
        try:
            shutil.rmtree(root, onerror=clear_readonly)
        except OSError as exc:
            last_error = exc
        if not root.exists():
            return
        time.sleep(0.2)
    remaining = [str(path.relative_to(root)) for path in root.rglob("*")]
    raise RuntimeError(f"E2E temporary data cleanup failed: {last_error}; remaining={remaining}")


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="pks-pns-e2e-"))
    pns_data, pks_data = root / "pns-data", root / "pks-data"
    pns = pks = None
    pns_stderr = pks_stderr = None
    pns_log = root / "personal_notes.stderr.log"
    pks_log = root / "knowledge.stderr.log"
    try:
        pns_data.mkdir(parents=True)
        pks_data.mkdir(parents=True)
        sys.path.insert(0, str(NOTES_ROOT))
        from app.contracts import NoteRecord
        from app.services.archive import ArchiveService

        archive = ArchiveService(pns_data)
        archive.archive([NoteRecord(source_note_id="e2e-revocation-note", content="E2E 私密撤销证据 token-7842")])
        asset_id = json.loads((archive.assets_dir / "e2e-revocation-note.v1.json").read_text(encoding="utf-8"))["asset_id"]

        pns_env = os.environ | {
            "PNS_HOST": "127.0.0.1", "PNS_PORT": "17863", "PNS_DATA_DIR": str(pns_data),
            "PNS_OWNER_TOKEN": "e2e-owner-token", "MEMOS_BASE_URL": "http://127.0.0.1:59999",
        }
        pks_env = os.environ | {
            "PKS_HOST": "127.0.0.1", "PKS_PORT": "17864", "PKS_DATA_DIR": str(pks_data),
            "PKS_PERSONAL_NOTES_URL": PNS_URL, "PKS_PERSONAL_NOTES_RECONCILE_SECONDS": "300",
        }
        pns_stderr = pns_log.open("w", encoding="utf-8")
        pks_stderr = pks_log.open("w", encoding="utf-8")
        pns = subprocess.Popen([str(PNS_PYTHON), "run.py"], cwd=NOTES_ROOT, env=pns_env, stdout=subprocess.DEVNULL, stderr=pns_stderr)
        pks = subprocess.Popen([str(PKS_PYTHON), "run.py"], cwd=ROOT, env=pks_env, stdout=subprocess.DEVNULL, stderr=pks_stderr)
        # Avoid /health here: it deliberately probes Memos, which is absent in
        # this isolated test. The local archive endpoint is the authority used
        # by the grant workflow and proves the seeded asset service is ready.
        wait_endpoint(f"{PNS_URL}/api/v1/knowledge-assets", pns, pns_log)
        wait_health(f"{PKS_URL}/health", "knowledge", pks, pks_log)

        _, grant = request(f"{PNS_URL}/api/v1/integration/grants", "POST", {"asset_id": asset_id, "grantee_module": "knowledge", "scope": "content", "note": "isolated e2e"}, {"X-PAW-Owner-Token": "e2e-owner-token"})
        assert isinstance(grant, dict)
        _, imported = request(f"{PKS_URL}/api/v1/imports/personal-notes", "POST", {"asset_id": asset_id, "grant_id": grant["grant_id"]})
        assert isinstance(imported, dict)
        pks_asset_id = imported["asset_id"]
        _, before = request(f"{PKS_URL}/api/v1/search", "POST", {"query": "token-7842"})
        assert isinstance(before, list) and before and before[0]["asset_id"] == pks_asset_id
        _, query = request(f"{PKS_URL}/api/v1/query", "POST", {"query": "token-7842"})
        assert isinstance(query, dict) and query["citations"]
        citation_id = query["citations"][0]["citation_id"]
        _, review = request(f"{PKS_URL}/api/v1/reviews", "POST", {"start_at": "2000-01-01T00:00:00+00:00", "end_at": "2100-01-01T00:00:00+00:00"})
        assert isinstance(review, dict)

        request(f"{PNS_URL}/api/v1/integration/grants/{grant['grant_id']}/revoke", "POST", headers={"X-PAW-Owner-Token": "e2e-owner-token"})
        _, reconciliation = request(f"{PKS_URL}/api/v1/imports/personal-notes/reconcile", "POST")
        assert isinstance(reconciliation, dict)
        assert reconciliation["checked"] == 1 and reconciliation["active"] == 0
        assert reconciliation["retried_invalidated_backups"] == []
        assert reconciliation["quarantined"] == [{"asset_id": pks_asset_id, "status": "revoked", "quarantined": True, "invalidated_backups": []}]
        request(f"{PKS_URL}/api/v1/search", "POST", {"query": "token-7842"})[1] == []
        request(f"{PKS_URL}/api/v1/assets/{pks_asset_id}/content", expected=(404,))
        request(f"{PKS_URL}/api/v1/citations/{citation_id}", expected=(404,))
        _, reviews = request(f"{PKS_URL}/api/v1/reviews")
        assert isinstance(reviews, list) and all(item["review_id"] != review["review_id"] for item in reviews)
        con = sqlite3.connect(pks_data / "metadata.sqlite3")
        try:
            assert con.execute("SELECT source_status, original_file_uri, extracted_text_uri FROM assets WHERE asset_id=?", (pks_asset_id,)).fetchone() == ("authorization_revoked", None, None)
            assert con.execute("SELECT COUNT(*) FROM chunks WHERE asset_id=?", (pks_asset_id,)).fetchone()[0] == 0
            assert con.execute("SELECT COUNT(*) FROM reviews WHERE coverage_json LIKE ?", (f"%{pks_asset_id}%",)).fetchone()[0] == 0
            assert con.execute("SELECT COUNT(*) FROM citations WHERE asset_id=?", (pks_asset_id,)).fetchone()[0] == 0
        finally:
            con.close()
        for directory in (pks_data / "originals", pks_data / "derived"):
            assert not any("token-7842" in item.read_text(encoding="utf-8", errors="ignore") for item in directory.rglob("*") if item.is_file())
        print(json.dumps({"status": "E2E_PASS", "pns_port": 17863, "pks_port": 17864, "asset_id": asset_id, "pks_asset_id": pks_asset_id, "quarantine_status": "revoked"}))
    finally:
        for process in (pks, pns):
            stop_process_tree(process)
        wait_ports_released((17863, 17864))
        for handle in (pks_stderr, pns_stderr):
            if handle:
                handle.close()
        try:
            remove_tree(root)
        except RuntimeError as exc:
            print(f"E2E_CLEANUP_ROOT_REMAINS=True ROOT={root} ERROR={exc}")
            raise
        else:
            print("E2E_CLEANUP_ROOT_REMAINS=False")


if __name__ == "__main__":
    main()