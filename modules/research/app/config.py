from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

@dataclass(frozen=True)
class Settings:
    root_dir: Path = ROOT
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "7861"))
    data_dir_name: str = os.getenv("DATA_DIR", "data")
    enable_network_collection: bool = os.getenv("ENABLE_NETWORK_COLLECTION", "false").lower() == "true"
    enable_ai: bool = os.getenv("ENABLE_AI", "false").lower() == "true"
    max_results_per_query: int = int(os.getenv("MAX_RESULTS_PER_QUERY", "5"))
    max_download_bytes: int = int(os.getenv("MAX_DOWNLOAD_BYTES", "10485760"))
    max_parallel_collections: int = int(os.getenv("MAX_PARALLEL_COLLECTIONS", "3"))
    request_timeout_seconds: float = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "15"))
    allowed_source_adapters: tuple[str, ...] = tuple(
        item.strip() for item in os.getenv("SOURCE_ADAPTERS", "openalex,crossref,arxiv").split(",") if item.strip()
    )
    scheduler_enabled: bool = os.getenv("SCHEDULER_ENABLED", "false").lower() == "true"
    scheduler_poll_seconds: int = int(os.getenv("SCHEDULER_POLL_SECONDS", "30"))
    personal_notes_url: str = os.getenv("PERSONAL_NOTES_URL", "http://127.0.0.1:7863").rstrip("/")
    @property
    def data_dir(self) -> Path: return self.root_dir / self.data_dir_name
    @property
    def database_path(self) -> Path: return self.data_dir / "research_studio.sqlite3"
settings = Settings()
