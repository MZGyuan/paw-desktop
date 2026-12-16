from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class NoteCategory(str, Enum):
    JOURNAL = "journal"
    IDEA = "idea"
    REFLECTION = "reflection"
    TECHNICAL = "technical"
    RESEARCH = "research"
    READING = "reading"
    DIALOGUE = "dialogue"
    DECISION = "decision"
    TASK_REFERENCE = "task_reference"
    GENERAL = "general"


class PrivacyLevel(str, Enum):
    PRIVATE = "private"
    RESTRICTED = "restricted"
    INTERNAL = "internal"


class NoteRecord(BaseModel):
    source_note_id: str
    content: str
    create_time: datetime | None = None
    update_time: datetime | None = None
    visibility: str = "PRIVATE"
    tags: list[str] = Field(default_factory=list)
    attachments: list[str] = Field(default_factory=list)
    raw: dict[str, Any] = Field(default_factory=dict)


class KnowledgeAsset(BaseModel):
    asset_id: str
    source_note_id: str
    document_id: str
    schema_version: str = "1.0"
    title: str
    source_module: str = "personal_notes"
    source_type: str = "human_authored_note"
    author_type: str = "human"
    created_at: datetime | None = None
    updated_at: datetime | None = None
    language: str = "und"
    tags: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    original_file_path: str
    content_hash: str
    privacy_level: PrivacyLevel = PrivacyLevel.PRIVATE
    access_permissions: list[str] = Field(default_factory=lambda: ["owner"])
    parent_asset_ids: list[str] = Field(default_factory=list)
    version: int = 1
    index_status: str = "pending"
    provenance: dict[str, Any] = Field(default_factory=dict)


class ReviewReport(BaseModel):
    report_id: str
    start_at: datetime
    end_at: datetime
    generated_at: datetime
    mode: str = "deterministic"
    source_note_ids: list[str]
    statistics: dict[str, Any]
    sections: dict[str, Any]


class EventEnvelope(BaseModel):
    event_id: str
    event_type: str
    occurred_at: datetime
    module_id: str = "personal_notes"
    payload: dict[str, Any]