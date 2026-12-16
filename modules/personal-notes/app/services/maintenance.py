from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.services.archive import ArchiveService


class MaintenanceService:
    def __init__(self, archive: ArchiveService):
        self.archive = archive

    def backup(self) -> Path:
        backup_dir = self.archive.data_dir / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        target = backup_dir / f"archive_state_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.sqlite3"
        shutil.copy2(self.archive.db_path, target)
        return target

    def status(self) -> dict:
        return {"archive_integrity": self.archive.integrity_check(), "scheduling": "not_registered", "overlap_policy": "external caller must serialize maintenance jobs; no Windows Task Scheduler registration is performed"}