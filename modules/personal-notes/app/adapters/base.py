from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from app.contracts import NoteRecord


class NoteEngineAdapter(ABC):
    """Replaceable boundary: PAW never accesses a note-engine database directly."""

    @abstractmethod
    def health_check(self) -> dict: ...

    @abstractmethod
    def list_notes(self, *, start: datetime | None = None, end: datetime | None = None, query: str | None = None) -> list[NoteRecord]: ...

    @abstractmethod
    def get_note(self, note_id: str) -> NoteRecord: ...

    @abstractmethod
    def create_note(self, content: str, **fields: object) -> NoteRecord: ...

    @abstractmethod
    def update_note(self, note_id: str, content: str, **fields: object) -> NoteRecord: ...

    @abstractmethod
    def list_attachments(self, note_id: str) -> list[dict]: ...

    @abstractmethod
    def create_attachment(self, note_id: str, filename: str, content: bytes, mime_type: str = "text/plain") -> dict: ...

    @abstractmethod
    def download_attachment(self, attachment_name: str, destination: Path) -> Path: ...

    @abstractmethod
    def list_tags(self) -> list[str]: ...

    @abstractmethod
    def export_notes(self, destination: Path) -> list[Path]: ...