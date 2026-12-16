from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    host: str = os.getenv("PAW_HOST", "127.0.0.1")
    port: int = int(os.getenv("PAW_PORT", "7870"))
    data_dir: Path = Path(os.getenv("PAW_DATA_DIR", r"E:\Productivity\PAW_Desktop_Data"))
    personal_notes_url: str = os.getenv("PAW_PERSONAL_NOTES_URL", "http://127.0.0.1:7863").rstrip("/")
    research_url: str = os.getenv("PAW_RESEARCH_URL", "http://127.0.0.1:7861").rstrip("/")
    blog_url: str = os.getenv("PAW_BLOG_URL", "http://127.0.0.1:7862").rstrip("/")
    podcast_url: str = os.getenv("PAW_PODCAST_URL", "http://127.0.0.1:7860").rstrip("/")
    memos_url: str = os.getenv("MEMOS_URL", "http://127.0.0.1:5230").rstrip("/")
    owner_token: str | None = os.getenv("PAW_OWNER_TOKEN") or None

    @property
    def database_path(self) -> Path:
        return self.data_dir / "paw_desktop.sqlite3"


settings = Settings()
