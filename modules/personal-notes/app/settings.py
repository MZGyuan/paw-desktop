from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    data_dir: Path
    memos_base_url: str
    memos_access_token: str | None
    memos_expected_version: str
    external_ai_enabled: bool
    owner_token: str | None
    grant_default_ttl_seconds: int
    grant_max_ttl_seconds: int

    @classmethod
    def from_env(cls, root: Path | None = None) -> "Settings":
        root = root or Path(__file__).resolve().parents[1]
        load_dotenv(root / ".env", override=False)
        data_dir = Path(os.getenv("PNS_DATA_DIR", str(root / "data")))
        if not data_dir.is_absolute():
            data_dir = root / data_dir
        return cls(
            host=os.getenv("PNS_HOST", "127.0.0.1"),
            port=int(os.getenv("PNS_PORT", "7863")),
            data_dir=data_dir,
            memos_base_url=os.getenv("MEMOS_BASE_URL", "http://127.0.0.1:5230").rstrip("/"),
            memos_access_token=os.getenv("MEMOS_ACCESS_TOKEN") or None,
            memos_expected_version=os.getenv("MEMOS_EXPECTED_VERSION", "26.11.3"),
            external_ai_enabled=os.getenv("PNS_EXTERNAL_AI_ENABLED", "false").lower() == "true",
            owner_token=os.getenv("PNS_OWNER_TOKEN") or None,
            grant_default_ttl_seconds=int(os.getenv("PNS_GRANT_DEFAULT_TTL_SECONDS", "900")),
            grant_max_ttl_seconds=int(os.getenv("PNS_GRANT_MAX_TTL_SECONDS", "3600")),
        )